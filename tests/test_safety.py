"""Files from somebody else, and names and colours with markup in them.

A schematic or a part file may come from a stranger, and a figure may be opened
in a browser, where an SVG can run scripts. Nothing a file says may reach the
drawing as anything but text, a number or a colour.
"""
import json
from xml.etree import ElementTree

import pytest

from circuit_diagram import (Box, Diagram, Note, Part, SchematicError,
                             TextStyle, load_schematic)
from circuit_diagram.text import check_color

NET = [('R', 'R1', ('a', 'b'), 'R')]
PLACE = {'R1': '(0,0)-(3,0)'}
SCRIPT = '"/><script>alert(1)</script><g a="'
SQUARE = {'pins': {'p': (0, 5), 'n': (10, 5)}, 'path': 'M 0,0 H 10 V 10 H 0 Z'}


@pytest.mark.parametrize('color', ['#123', '#1234', '#a1b2c3', '#a1b2c3d4',
                                   'red', 'none', 'rgb(1, 2, 3)',
                                   'rgba(1,2,3,.5)', 'hsl(10, 5%, 5%)', None])
def test_what_a_colour_may_be(color):
    check_color(color)


@pytest.mark.parametrize('color', [SCRIPT, '#12', '#ggg', 'red;', 'url(#x)',
                                   'rgb(1,2,3)"', '', 'a b', 7])
def test_what_a_colour_may_not_be(color):
    with pytest.raises(ValueError, match='not a colour'):
        check_color(color)
    with pytest.raises(ValueError, match='not a colour'):
        TextStyle(color=color)
    with pytest.raises(ValueError, match='not a colour'):
        Box(left='(0,0)-(0,3)', fill=color)
    with pytest.raises(ValueError, match='not a colour'):
        Part('sq', **SQUARE, color=color)
    if color:                                   # an empty one is no background
        with pytest.raises(ValueError, match='not a colour'):
            Diagram(NET, PLACE).svg(background=color)


def test_a_part_file_cannot_bring_a_script():
    svg = ('<svg viewBox="0 0 10 10" data-color="{}"><circle id="pin1-p" cx="0" '
           'cy="5" r="1"/><circle id="pin2-n" cx="10" cy="5" r="1"/><path '
           'd="M 0,5 H 10" stroke="black" fill="none"/></svg>')
    assert Part.from_svg('ok', svg.format('#123456')).color == '#123456'
    with pytest.raises(ValueError, match='not a colour'):
        Part.from_svg('bad', svg.format('#000&quot;/&gt;&lt;script&gt;'))


@pytest.mark.parametrize('name', ['x" onload="alert(1)" y="', '<script>', 'a&b',
                                  "it's", 'a\x01b'])
def test_names_and_titles_are_only_text(name):
    net = [('R', name, ('a', 'b'), 'R')]
    figure = Diagram(net, {name: '(0,0)-(3,0)'}, title=name,
                     annotations=[Note('n', at='(1,1)')])
    for svg in (figure.svg(), figure.sketch()):
        tree = ElementTree.fromstring(svg)              # well formed
        assert all('onload' not in e.attrib and not e.tag.endswith('script')
                   for e in tree.iter())
        [title] = [e.text for e in tree if e.tag.endswith('title')]
        assert title == name.replace('\x01', '')


@pytest.mark.parametrize('change', [
    {'text': {'color': SCRIPT}},
    {'parts': [{'name': 'sq', 'pins': {'p': [0, 5], 'n': [10, 5]},
                'path': 'M 0,0 H 10 V 10 H 0 Z', 'color': SCRIPT}]},
    {'placement': {**PLACE, 'N': {'box': {'left': '(0,0)-(0,3)',
                                          'fill': SCRIPT}}}},
])
def test_a_schematic_cannot_bring_a_script(change):
    with pytest.raises(SchematicError, match='not a colour'):
        load_schematic({'version': 1, 'netlist': NET, 'placement': PLACE,
                        **change})


GOOD = {'version': 1, 'netlist': [['R', 'R1', ['a', 'b'], None]],
        'placement': PLACE}


@pytest.mark.parametrize('change, says', [
    ({'netlist': None}, "'netlist' must be a list"),
    ({'placement': []}, "'placement' must be an object"),
    ({'placement': None}, "'placement' must be an object"),
    ({'placement': {'U1': {'opamp': 5}}}, "opamp 'U1' must be an object"),
    ({'placement': {'N': {'box': 5}}}, "box 'N' must be an object"),
    ({'parts': None}, "'parts' must be a list"),
    ({'parts': ['x']}, "each of 'parts' must be an object"),
    ({'annotations': ['x']}, "each of 'annotations' must be an object"),
    ({'annotations': [{'kind': 'nope'}]}, 'unknown annotation kind'),
    ({'annotations': [{'kind': ['x']}]}, "'kind' must be text"),
    ({'annotations': [{'kind': 'note', 'colour': 1}]}, 'no field'),
    ({'label_sides': []}, "'label_sides' must be an object"),
    ({'label_offsets': {'R1': 3}}, 'must be two numbers'),
    ({'text': 'big'}, 'must be an object'),
    ({'title': 7}, "'title' must be text"),
    ({'titel': 'x'}, "no key 'titel'.*Did you mean 'title'"),
])
def test_a_broken_schematic_says_what_is_wrong_and_where(tmp_path, change, says):
    path = tmp_path / 'broken.json'
    path.write_text(json.dumps({**GOOD, **change}), encoding='utf-8')
    with pytest.raises(SchematicError, match=says) as error:
        load_schematic(str(path))
    assert str(path) in str(error.value)


def test_a_file_that_is_not_text_or_too_deep_is_refused(tmp_path):
    path = tmp_path / 'x.json'
    path.write_bytes(b'\xff\xfe\x00{')
    with pytest.raises(SchematicError, match='UTF-8'):
        load_schematic(str(path))
    path.write_text('{"a":' + '[' * 200_000, encoding='utf-8')
    with pytest.raises(SchematicError):
        load_schematic(str(path))


@pytest.mark.parametrize('place', ['(1e999,0)-(3,0)', ((float('nan'), 0), (3, 0)),
                                   ((0, 0), (float('inf'), 0))])
def test_a_coordinate_is_an_ordinary_number(place):
    with pytest.raises(ValueError, match='ordinary number'):
        Diagram(NET, {'R1': place})


@pytest.mark.parametrize('scale', ['2', None, True, 0, -1, float('nan'),
                                   float('inf')])
def test_component_scale_is_a_positive_number(scale):
    with pytest.raises(ValueError, match='positive number'):
        Diagram(NET, PLACE, component_scale=scale)


def test_a_huge_figure_does_not_make_a_huge_grid():
    figure = Diagram(NET, {'R1': '(0,0)-(3000,0)'})
    assert len(figure.svg(grid=True)) < 500_000
    assert len(figure.sketch()) < 200_000
