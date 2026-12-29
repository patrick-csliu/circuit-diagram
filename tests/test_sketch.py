"""The placement debug view."""
import xml.etree.ElementTree as ET

from circuit_diagram import Diagram
from circuit_diagram.model import parse_netlist
from circuit_diagram.place import parse_placement
from circuit_diagram.sketch import sketch

NETLIST = [
    ('V', 'V1', ('a', 'b'), '12 V'),
    ('R', 'R1', ('a', 'b'), None),
]
GOOD = {
    'V1': '(0,0)-(0,3)', 'R1': '(4,0)-(4,3)',
    'W1': '(0,0)-(4,0)', 'W2': '(0,3)-(4,3)',
}
#: W2 missing, so net 'b' is drawn in two pieces.
BROKEN = {k: v for k, v in GOOD.items() if k != 'W2'}


def _svg(placement):
    c = parse_netlist(NETLIST)
    return sketch(c, parse_placement(placement, c))


def test_renders_valid_xml():
    assert ET.fromstring(_svg(GOOD)).tag.endswith("svg")


def test_names_every_segment():
    out = _svg(GOOD)
    for name in GOOD:
        assert f">{name}<" in out


def test_labels_the_nets_at_the_endpoints():
    out = _svg(GOOD)
    assert ">a<" in out and ">b<" in out


def test_a_broken_placement_renders_rather_than_raising():
    """The whole point: the placement worth looking at is the one that fails
    validation, so this must never validate or raise."""
    out = _svg(BROKEN)
    assert ET.fromstring(out).tag.endswith("svg")


def test_problems_are_captioned():
    c = parse_netlist(NETLIST)
    p = parse_placement(BROKEN, c)
    out = sketch(c, p)
    from circuit_diagram.validate import problems
    found = problems(c, p)
    assert found
    for issue in found:
        assert f"[{issue.kind}]" in out


def test_loose_ends_are_ringed_and_sound_ones_are_not():
    assert _svg(GOOD).count('stroke="#d12938"') == 0
    assert _svg(BROKEN).count('stroke="#d12938"') > 0


def test_a_ground_stub_is_not_a_loose_end():
    """A gnd stub's far end terminates in the air by design -- ringing it red
    would cry wolf on a correct drawing."""
    net = NETLIST + [('gnd', 'G1', ('b',), None)]
    c = parse_netlist(net)
    p = parse_placement(dict(GOOD, G1='(2,3)-(2,3.8)'), c)
    assert sketch(c, p).count('stroke="#d12938"') == 0


def test_a_t_junction_is_not_a_loose_end():
    """A branch landing on a rail's interior connects, so it must not read as
    a loose end -- the first cut of this got that wrong."""
    net = NETLIST + [('R', 'R2', ('a', 'b'), None)]
    c = parse_netlist(net)
    p = parse_placement({
        'V1': '(0,0)-(0,3)', 'R1': '(4,0)-(4,3)', 'R2': '(2,0)-(2,3)',
        'W1': '(0,0)-(4,0)', 'W2': '(0,3)-(4,3)',
    }, c)
    assert sketch(c, p).count('stroke="#d12938"') == 0


def test_diagram_sketch_writes_a_file(tmp_path):
    out = tmp_path / "sketch.svg"
    Diagram(NETLIST, GOOD, title="x").sketch(out)
    assert out.read_text(encoding="utf-8").startswith("<svg")


def test_sketch_needs_no_placement_to_be_useful():
    """An empty placement still draws (an empty grid), rather than raising the
    way svg() does."""
    c = parse_netlist(NETLIST)
    assert sketch(c, {}).startswith("<svg")


# --- the layout view ----------------------------------------------------------

RED = 'stroke="#d12938"'


def _opamp(**kw):
    from circuit_diagram import OpAmp
    net = [('V', 'V1', ('in', '0'), None),
           ('opamp', 'U1', ('in', 'o', 'o', 'cc'), None),
           ('R', 'RL', ('o', '0'), None)]
    place = {'U1': OpAmp(at='(3,2)', inp='(0,U1.inp)', inn='(1.5,3.5)',
                         out='(4.5,2)', cc='(U1.cc,0)'),
             'V1': '(0,U1.inp)-(0,5)', 'W_fb': '(1.5,3.5)-(4.5,3.5)',
             'W_o': '(4.5,3.5)-(4.5,2)', 'W_l': '(4.5,2)-(6,2)',
             'RL': '(6,2)-(6,5)', 'W_g': '(0,5)-(6,5)'}
    return Diagram(net, place, **kw)


def test_components_are_boxes_and_not_their_art():
    out = _svg(GOOD)
    # The page, two components and two net tags.
    assert out.count('<rect') == 1 + 2 + 2
    assert '<path' not in out


def test_every_connected_pin_of_a_part_is_named():
    out = _opamp().sketch()
    for pin in ('inp', 'inn', 'out', 'cc'):
        assert f'>{pin}</text>' in out
    assert '>ee</text>' not in out                   # not in the netlist


def test_a_supply_run_out_to_nothing_is_not_a_loose_end():
    """Its net has one pin, so there is nothing for the wire to meet."""
    figure = _opamp()
    assert figure.problems() == []
    assert RED not in figure.sketch()


def test_wires_made_for_you_are_paler_than_the_ones_you_wrote():
    from circuit_diagram.sketch import GENERATED, WIRE
    out = _opamp().sketch()
    leads = [n for n in _opamp().placements if '~' in n]
    assert out.count(f'stroke="{GENERATED}"') == len(leads)
    assert out.count(f'stroke="{WIRE}"') == 4        # W_fb, W_o, W_l, W_g
    filled = Diagram(NETLIST, {'V1': '(0,0)-(0,3)', 'R1': '(4,0)-(4,3)'})
    assert filled.sketch().count(f'stroke="{GENERATED}"') == 2


def test_a_net_in_two_pieces_has_two_tags():
    assert _svg(GOOD).count('>b</text>') == 1
    assert _svg(BROKEN).count('>b</text>') == 2


def test_the_grid_is_numbered_past_everything_drawn():
    out = _svg(GOOD)
    for n in range(-1, 6):                           # x runs from 0 to 4
        assert f'>{n}</text>' in out


def test_every_kind_of_figure_sketches():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from figures import annotations, book, opamps
    figures = [make() for make in annotations.FIGURES.values()]
    figures += [make() for make, _ in opamps.FIGURES.values()]
    figures += [book.figure(name) for name in book.names()]
    for figure in figures:
        out = figure.sketch()
        assert ET.fromstring(out).tag.endswith('svg')
        assert RED not in out, figure.title


# --- the finished figure on a grid --------------------------------------------

def _grid_group(svg):
    space = '{http://www.w3.org/2000/svg}'
    return next((g for g in ET.fromstring(svg).iter(f'{space}g')
                 if g.get('id') == 'grid'), None)


def test_a_grid_is_only_there_when_asked_for():
    figure = Diagram(NETLIST, GOOD)
    assert _grid_group(figure.svg()) is None
    assert figure.svg() == figure.svg(grid=False)
    assert _grid_group(figure.svg(grid=True)) is not None


def test_a_grid_adds_only_the_background():
    """The figure in front of it is drawn exactly as it is without one."""
    figure = Diagram(NETLIST, GOOD)
    plain, grid = figure.svg(), figure.svg(grid=True)
    assert plain[plain.index('<g id="V1'):] == grid[grid.index('<g id="V1'):]
    assert '<text' not in grid                       # outlines: no font needed


def _grid_lines(figure):
    """Where the vertical lines are, in the drawing's own units."""
    path = _grid_group(figure.svg(grid=True))[0].get('d')
    parts = path.replace('M ', '').split()
    return [float(a.split(',')[0]) for a, b in zip(parts, parts[1:]) if b == 'V']


def test_the_grid_is_in_the_coordinates_that_were_written():
    """At component_scale 2 the drawing is half the size, and so is a cell."""
    import pytest
    one, two = (_grid_lines(Diagram(NETLIST, GOOD, component_scale=k))
                for k in (1.0, 2.0))
    assert [b - a for a, b in zip(one, one[1:])] == pytest.approx(
        [1.0] * (len(one) - 1))
    assert [b - a for a, b in zip(two, two[1:])] == pytest.approx(
        [0.5] * (len(two) - 1))
    assert 0.0 in one and 0.0 in two


def test_draw_takes_a_grid(tmp_path):
    from circuit_diagram import draw
    figure = draw(NETLIST, GOOD, tmp_path / 'g.svg', grid=True)
    assert (tmp_path / 'g.svg').read_text(encoding='utf-8') == figure.svg(grid=True)
