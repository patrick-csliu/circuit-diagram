"""Parts read from SVG drawings, the starter file, and the preview."""
import re
from xml.etree import ElementTree

import pytest

from circuit_diagram import Diagram, Part, PartError, screen
from circuit_diagram.part_svg import REFERENCE

PATH = 'M 0,0 L 10,5 L 0,10 Z M 10,0 V 10'
PINS = '<circle id="pin1-p" cx="0" cy="5" r="1"/><circle id="pin2-n" cx="10" cy="5" r="1"/>'


def svg(body, head='viewBox="0 0 10 10"', pins=PINS):
    return f'<svg xmlns="http://www.w3.org/2000/svg" {head}>{pins}{body}</svg>'


LINES = f'<path d="{PATH}" fill="none" stroke="black"/>'
DIODE = svg(LINES)


def drawn(part):
    """The part in a figure: what it finally comes to."""
    ends = {'X': '(0,0)-(3,0)'}
    return Diagram([(part.name, 'X', ('a', 'b'), 'x')], ends, parts=[part]).svg()


def test_a_file_svg_code_and_a_path_make_the_same_part(tmp_path):
    (tmp_path / 'diode.svg').write_text(DIODE, encoding='utf-8')
    made = [Part.load(tmp_path / 'diode.svg'), Part.from_svg('diode', DIODE),
            Part('diode', pins={'p': (0, 5), 'n': (10, 5)}, path=PATH)]
    assert len({drawn(p) for p in made}) == 1
    assert all(p.pins == {'p': (0, 5), 'n': (10, 5)} for p in made)


@pytest.mark.parametrize('body', [
    '<line x1="0" y1="5" x2="10" y2="5" stroke="red"/>',
    '<polyline points="0,5 10,5" fill="none" stroke="red"/>',
    '<g stroke="blue"><line x2="10" transform="translate(0 5)"/></g>',
    '<g transform="translate(0,5) scale(10)"><path stroke="#000" d="M0 0h1"/></g>',
    '<path transform="rotate(90 5 5)" d="M 5,0 V 10" style="stroke:#000"/>',
    '<path transform="matrix(0 1 1 0 0 0)" d="M 5,0 V 10" stroke="#000"/>',
    '<style>.a, .b{fill:none;stroke:#123}</style><path class="b" d="M0 5H10"/>',
])
def test_every_way_of_drawing_a_line_reads_the_same(body):
    want = drawn(Part('x', {'p': (0, 5), 'n': (10, 5)}, path='M 0,5 L 10,5'))
    got = Part.from_svg('x', svg(body))
    assert got.solid is None or 'polyline' in body or 'path' in body
    xs = [p for run in got._runs for p in run]
    assert min(x for x, _ in xs) == pytest.approx(0)
    assert max(x for x, _ in xs) == pytest.approx(10)
    assert {round(y, 6) for _, y in xs} == {5}
    assert got.type.stops == Part.from_svg('x', svg(
        '<path d="M 0,5 H 10" fill="none" stroke="#000"/>')).type.stops
    assert want


@pytest.mark.parametrize('body, w, h', [
    ('<rect width="10" height="10" fill="none" stroke="#000"/>', 10, 10),
    ('<rect width="10" height="10" rx="2" fill="none" stroke="#000"/>', 10, 10),
    ('<circle cx="5" cy="5" r="5" fill="none" stroke="#000"/>', 10, 10),
    ('<ellipse cx="5" cy="5" rx="5" ry="2" fill="none" stroke="#000"/>', 10, 4),
    ('<polygon points="0 5 10 0 10 10" fill="none" stroke="#000"/>', 10, 10),
])
def test_closed_shapes(body, w, h):
    from circuit_diagram import outline
    part = Part.from_svg('x', svg(body))
    x0, y0, x1, y1 = outline.bounds(part._runs)
    assert (x1 - x0, y1 - y0) == pytest.approx((w, h), abs=1e-3)


@pytest.mark.parametrize('paint, lines, solid', [
    ('fill="none" stroke="black"', True, False),
    ('stroke="black"', True, True), ('', False, True),
    ('fill="white" stroke="black"', True, False),
    ('fill="#FFF" stroke="black"', True, False),
    ('fill="black" stroke="black" fill-opacity="0"', True, False),
    ('fill="black" stroke="black" stroke-width="0"', False, True),
    ('fill="black" stroke="black" style="fill:none"', True, False)])
def test_a_stroke_is_a_line_and_a_fill_is_solid(paint, lines, solid):
    part = Part.from_svg('x', svg(f'<rect width="10" height="10" {paint}/>'))
    assert (part.path is not None, part.solid is not None) == (lines, solid)


def test_what_is_hidden_or_not_a_shape_is_left_out():
    extra = ('<g display="none"><text>no</text></g><title>t</title>'
             '<defs><linearGradient id="q"/><path d="M 0,0 H 99"/></defs>'
             '<metadata><x xmlns="urn:x"/></metadata><script>alert(1)</script>'
             '<path d="M 0,0 H 99" visibility="hidden" stroke="red"/>'
             '<path d="M 0,0 H 99" fill="none" stroke="none"/>'
             f'<g id="{REFERENCE}"><path d="M 0,0 H 99" stroke="red"/></g>'
             '<e:thing xmlns:e="http://editor.example/ns"/>')
    part = Part.from_svg('diode', svg(LINES + extra))
    assert drawn(part) == drawn(Part.from_svg('diode', DIODE))
    assert 'alert' not in drawn(part)


# --- as drawing programs write them -----------------------------------------

INKSCAPE = '''<?xml version="1.0" encoding="UTF-8"?>
<svg width="10mm" height="10mm" viewBox="0 0 10 10" id="svg5"
   xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"
   xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
   xmlns="http://www.w3.org/2000/svg">
  <sodipodi:namedview id="namedview7" pagecolor="#ffffff"/><defs id="defs2"/>
  <g inkscape:label="Layer 1" id="layer1" transform="translate(-50,-40)">
    <g transform="matrix(2,0,0,2,50,40)" id="g3">
      <path style="fill:none;stroke:#000000;stroke-width:0.26;stroke-dasharray:none"
         d="m 0,0 5,2.5 -5,2.5 z" id="path1"/>
      <path style="fill:none;stroke:#000" d="M 5,0 V 5" id="path2"/>
    </g>
    <circle inkscape:label="pin1-p" id="path99" cx="50.1" cy="45.05" r=".4"
       style="fill:#ff0000"/>
    <circle id="pin2-n" cx="59.95" cy="45" r=".4"/>
  </g>
</svg>'''

FIGMA = '''<svg width="100" height="100" viewBox="0 0 100 100" fill="none"
 xmlns="http://www.w3.org/2000/svg">
<g clip-path="url(#clip0_1_2)"><g id="diode">
<rect width="100" height="100" fill="white"/>
<path id="Vector" d="M0 0L100 50L0 100V0Z" stroke="black" stroke-width="5"/>
<path id="Vector_2" d="M100 0V100" stroke="black" stroke-width="5"/>
<circle id="pin1-p" cx="0" cy="50" r="5" fill="#D9D9D9"/>
<g id="pin2-n"><rect x="97" y="47" width="6" height="6" fill="#D9D9D9"/></g>
</g></g>
<defs><clipPath id="clip0_1_2"><rect width="100" height="100" fill="white"/>
</clipPath></defs></svg>'''


@pytest.mark.parametrize('text, kw', [(INKSCAPE, {}), (FIGMA, {'width': 10})])
def test_files_from_drawing_programs(text, kw):
    part = Part.from_svg('diode', text, **kw)
    ours = Part.from_svg('diode', DIODE)
    assert part.pins == ours.pins                   # put exactly on the edge
    assert part.solid is None
    assert (part.width, part.height) == (10, 10)
    assert part.type.stops == ours.type.stops
    assert part.type.across == pytest.approx(ours.type.across)


def test_a_page_that_starts_elsewhere_or_has_no_viewbox():
    moved = svg('<path d="M 100,55 H 110" stroke="#000"/>',
                'viewBox="100 50 10 10"',
                PINS.replace('cx="0" cy="5"', 'cx="100" cy="55"')
                .replace('cx="10" cy="5"', 'cx="110" cy="55"'))
    assert Part.from_svg('x', moved).pins == {'p': (0, 5), 'n': (10, 5)}
    sized = svg(LINES, 'width="10px" height="10px"')
    assert drawn(Part.from_svg('x', sized)) == drawn(Part.from_svg('x', DIODE))


def test_width_scales_the_whole_drawing():
    part = Part.from_svg('x', DIODE, width=6)
    assert (part.width, part.height) == (6, 6)
    assert part.pins == {'p': (0, 3), 'n': (6, 3)}
    assert part.type.body == pytest.approx(0.6)


def test_one_and_three_pins():
    three = ('<circle id="pin3-e" cx="6.1" cy="9.8" r="1"/>'
             '<circle id="pin1-b" cx="0.1" cy="5" r="1"/>'
             '<circle id="pin2-c" cx="6" cy="0" r="1"/>')
    body = '<path d="M 0,5 H 6 V 0 M 6.1,10 V 5" stroke="#000" fill="none"/>'
    assert Part.from_svg('q', svg(body, pins=three)).pins == {
        'b': (0, 5), 'c': (6, 0), 'e': (6.1, 10)}
    one = svg('<path d="M 5,0 V 5" stroke="#000"/>',
              pins='<circle id="pin1-p" cx="5" cy="0" r="1"/>')
    assert Part.from_svg('g', one, like='gnd').type.behaviour == 'ground'


def test_settings_may_be_kept_in_the_file():
    one = svg('<path d="M 5,10 V 2" stroke="#000"/>',
              'viewBox="0 0 10 10" data-like="supply" data-color="#c00000"',
              '<circle id="pin1-p" cx="5" cy="10" r="1"/>')
    part = Part.from_svg('vcc', one)
    assert (part.like, part.color) == ('supply', '#c00000')
    assert Part.from_svg('vcc', one, like='gnd', color='red').like == 'gnd'
    box = svg('<rect width="10" height="10" fill="none" stroke="#000"/>',
              'viewBox="0 0 10 10" data-replace="true"')
    assert Part.from_svg('R', box).replace
    with pytest.raises(PartError, match='replace=True'):
        Part.from_svg('R', box, replace=False)


# --- refused ----------------------------------------------------------------

@pytest.mark.parametrize('text, says', [
    ('nonsense', 'not an SVG that can be read'),
    ('<svg', 'not an SVG that can be read'), ('<html/>', 'not <html>'),
    ('<!DOCTYPE svg [<!ENTITY a "b">]>' + DIODE, 'DOCTYPE'),
    (svg(LINES + '<text>D</text>'), 'turn the text into paths'),
    (svg(LINES + '<image href="x.png"/>'), 'trace it'),
    (svg(LINES + '<use href="#a"/>'), 'Unlink Clone'),
    (svg(LINES + '<path d="M 0,0 H 5" fill="url(#g)"/>'), 'gradient'),
    (svg(LINES + '<path d="M 0,0 H 5" stroke="#000" stroke-dasharray="1 2"/>'),
     'dashed line'),
    (svg(LINES + '<g filter="url(#f)"/>'), 'uses a filter'),
    (svg('<clipPath id="c"><rect width="4" height="4"/></clipPath>'
         f'<g clip-path="url(#c)">{LINES}</g>'), 'clip path'),
    (svg(LINES + '<path d="M 0,0 H 5" transform="spin(3)"/>'), 'transform='),
    (svg(LINES + '<rect width="50%" height="2"/>'), "length '50%'"),
    (svg(LINES + '<path d="M 0,0 Q" stroke="#000"/>'), 'expected a number'),
    (svg(LINES, 'viewBox="0 0 10"'), 'viewBox='),
    (svg(LINES, ''), 'needs a viewBox'), (svg(LINES, 'viewBox="0 0 0 9"'), 'no size'),
    (svg(LINES, pins=''), 'no pins are marked'),
    (svg(LINES, pins='<circle id="pin1" r="1"/>'), 'looks like a pin marker'),
    (svg(LINES, pins='<circle id="Pin 1" r="1"/>'), 'looks like a pin marker'),
    (svg(LINES, pins=PINS.replace('pin2', 'pin3')), 'numbered 1, 3'),
    (svg(LINES, pins=PINS.replace('pin2', 'pin1')), 'two markers'),
    (svg(LINES, pins=PINS.replace('-n', '-p')), "two pins are called 'p'"),
    (svg(LINES, pins=PINS.replace('cx="0"', 'cx="2"')), 'not on an edge'),
    (svg(''), 'nothing is drawn'),
])
def test_what_cannot_be_read_says_what_to_do(text, says):
    with pytest.raises(PartError, match=says):
        Part.from_svg('x', text)


@pytest.mark.parametrize('width', [0, -3, 'wide'])
def test_width_is_a_size(width):
    with pytest.raises(PartError, match='width must be'):
        Part.from_svg('x', DIODE, width=width)


# --- files and folders ------------------------------------------------------

def test_the_file_name_is_the_type_name(tmp_path):
    file = tmp_path / 'my diode.svg'
    file.write_text('\ufeff' + DIODE, encoding='utf-8')
    with pytest.raises(PartError, match='my diode.svg: part .*starts with a letter'):
        Part.load(file)
    assert Part.load(file, name='diode').name == 'diode'
    with pytest.raises(PartError, match='cannot read the part file'):
        Part.load(tmp_path / 'none.svg')
    (tmp_path / 'raw.svg').write_bytes(b'\xff\xfe\x00\x81')
    with pytest.raises(PartError, match='not text'):
        Part.load(tmp_path / 'raw.svg')


def test_a_folder_of_parts(tmp_path):
    net = [('a', 'X', ('1', '2'), None), ('b', 'Y', ('1', '2'), None)]
    with pytest.raises(PartError, match='no .svg files'):
        Diagram(net, parts=tmp_path)
    for name in 'ab':
        (tmp_path / f'{name}.svg').write_text(DIODE, encoding='utf-8')
    (tmp_path / 'notes.txt').write_text('not a part')
    assert Diagram(net, parts=tmp_path).problems() == []
    assert Diagram(net, parts=str(tmp_path)).problems() == []
    one, two = tmp_path / 'a.svg', Part.load(tmp_path / 'b.svg')
    assert Diagram(net, parts=[str(one), two]).problems() == []


@pytest.mark.parametrize('pins', [1, 2, 3])
def test_the_starter_file_only_needs_a_shape(tmp_path, pins):
    file = Part.template(tmp_path / 'x.svg', pins=pins, width=12, height=8)
    text = file.read_text(encoding='utf-8')
    ElementTree.fromstring(text)
    with pytest.raises(PartError, match='nothing is drawn'):
        Part.load(file)
    frame = '<rect width="12" height="8" fill="none" stroke="#000"/></svg>'
    file.write_text(text.replace('</svg>', frame), encoding='utf-8')
    part = Part.load(file)
    assert (len(part.pins), part.width, part.height) == (pins, 12, 8)
    assert part.solid is None                       # nothing of the reference


def test_the_starter_file_does_not_overwrite(tmp_path):
    file = Part.template(tmp_path / 'x.svg')
    with pytest.raises(PartError, match='there already'):
        Part.template(file)
    for args, says in ((('y.txt',), 'ends in .svg'), (('y.svg', 4), 'not 4'),
                       (('y.svg', 2, 0), 'above zero')):
        with pytest.raises(PartError, match=says):
            Part.template(tmp_path / args[0], *args[1:])


# --- the preview ------------------------------------------------------------

def test_the_preview_names_the_pins_and_shows_ours_beside_it(monkeypatch):
    part = Part.from_svg('diode', DIODE)
    shown = []
    monkeypatch.setattr(screen, 'show', lambda *a: shown.append(a))
    assert part.show() is None
    [(picture, title)] = shown
    assert title == 'diode' and picture == part._repr_svg_()
    words = [t.text for t in ElementTree.fromstring(picture).iter()
             if t.tag.endswith('text')]
    assert words == ['1 p', '2 n', 'diode', '10 × 10', 'R', 'C', 'V']


def test_the_sizes_given_for_our_symbols_are_the_real_ones():
    """In drawing units, rounded: what a user compares a part with."""
    from circuit_diagram.components import TYPES
    from circuit_diagram.part_svg import SIZES
    from circuit_diagram.style import STROKE
    from pathlib import Path
    for kind, size in SIZES.items():
        t = TYPES[kind]
        long = sum(t.stops) if kind not in ('square', 'amp') else t.body
        assert (round(long * 10), round(t.across * 20)) == size, kind
    assert round(STROKE * 10, 1) == 0.6
    page = (Path(__file__).parent.parent / 'docs/parts.md').read_text('utf-8')
    for kind, (w, h) in SIZES.items():
        assert any(f'`{kind}`' in line and f'{w} × {h}' in line
                   for line in page.splitlines() if line.startswith('|')), kind


def test_the_preview_shows_our_source_with_its_signs_level():
    from circuit_diagram.part_svg import _bodies
    _ring, _across, _down, minus = [p for p in _bodies("V") if not p.under]
    points = re.findall(r"(-?[\d.]+),(-?[\d.]+)", minus.d)
    assert float(points[0][1]) == pytest.approx(float(points[1][1]))
