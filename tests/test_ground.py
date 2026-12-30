"""A ground is placed at the point it connects to; its stem is art."""
import pytest

from circuit_diagram import Diagram, PlacementError
from circuit_diagram.model import parse_netlist
from circuit_diagram.schematic import load_schematic, to_schematic
from circuit_diagram.style import GROUND_STEM

NET = [('V', 'V1', ('a', '0'), None), ('R', 'R1', ('a', '0'), None),
       ('gnd', 'G1', ('0',), None)]
AROUND = {'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)', 'W1': '(0,0)-(3,0)',
          'W2': '(0,3)-(3,3)'}


def grounded(g1, **kw):
    return Diagram(NET, dict(AROUND, G1=g1), **kw)


def stem(figure):
    p = figure._drawn()[0]['G1']
    return (p.start.x, p.start.y), (p.end.x, p.end.y)


@pytest.mark.parametrize('g1', ['(3,3)', (3, 3), [3, 3], 'R1.n', '(R1.n,W2.p)',
                                (3, 'V1.n')])
def test_a_point_is_enough(g1):
    figure = grounded(g1)
    assert figure.problems() == []
    assert stem(figure) == ((3, 3), (3, pytest.approx(3 + GROUND_STEM)))


def test_a_point_draws_what_the_old_segment_did():
    assert grounded('(1.5,3)').svg() == grounded('(1.5,3)-(1.5,3.8)').svg()


@pytest.mark.parametrize('g1', ['(1.5,3)', '(1.5,W2.p)'])
@pytest.mark.parametrize('scale', [1.0, 1.5, 2.0, 3.0])
def test_the_stem_keeps_its_length_at_any_scale(g1, scale):
    (x0, y0), (x1, y1) = stem(grounded(g1, component_scale=scale))
    assert (x0, y0) == pytest.approx((1.5 / scale, 3 / scale))
    assert x1 == x0 and y1 - y0 == pytest.approx(GROUND_STEM)


def test_a_segment_still_says_how_long_and_which_way():
    assert stem(grounded('(3,3)-(3,5)')) == ((3, 3), (3, 5))
    assert stem(grounded('(3,3)-(4,3)')) == ((3, 3), (4, 3))
    # A length that was written is on the grid, so it shrinks with it.
    assert stem(grounded('(3,3)-(3,5)', component_scale=2)) == (
        (1.5, 1.5), (1.5, 2.5))


@pytest.mark.parametrize('scale', [1.0, 2.0])
@pytest.mark.parametrize('g1', ['(3,3)', 'R1.n', '(3,3)-(3,5)'])
def test_a_file_holds_what_was_written(g1, scale):
    figure = grounded(g1, component_scale=scale)
    data = to_schematic(figure)
    assert data['placement']['G1'] == g1
    parts = load_schematic(data)
    again = Diagram(parts['netlist'], parts['placement'], component_scale=scale)
    assert again.svg() == figure.svg()


@pytest.mark.parametrize('place', [None, {'V1': '(0,0)-(0,3)'}])
def test_a_worked_out_ground_is_a_point_too(place):
    """So a saved file has no stem in it, and scaling leaves the stem alone."""
    data = to_schematic(Diagram(NET, arrange=place))
    assert data['placement']['G1'].count('(') == 1
    (_, y0), (_, y1) = stem(Diagram(NET, arrange=place, component_scale=2))
    assert y1 - y0 == pytest.approx(GROUND_STEM)


def test_only_a_ground_or_a_tap_takes_a_point():
    with pytest.raises(PlacementError, match='only a ground or a tap'):
        Diagram(NET, dict(AROUND, G1='(3,3)', R1='(3,0)'))
    with pytest.raises(PlacementError, match='a wire needs a segment'):
        Diagram(NET, dict(AROUND, G1='(3,3)', W1='(3,0)'))
    assert parse_netlist(NET)['G1'].connected_pins == ('p',)


def test_the_stem_stops_at_the_first_bar_when_it_turns_a_corner():
    """Where a ground hangs from the end of a wire the bend is rounded, which
    redraws the stem -- and it used to run on through all three bars."""
    def stem_and_bar(place):
        item = next(i for i in Diagram(NET, place).build().items
                    if i.name == 'G1')
        line, bar = item.primitives[:2]
        return (line.d.split(' L ')[0], float(line.d.split(' L ')[1].split(',')[0]),
                float(bar.d.split()[1].split(',')[0]))

    straight, end, bar = stem_and_bar(dict(AROUND, G1='(1.5,3)'))
    assert end == bar
    corner, end, bar = stem_and_bar(dict(AROUND, W3='(3,3)-(5,3)', G1='(5,3)'))
    assert corner != straight                       # it was trimmed
    assert end == bar
