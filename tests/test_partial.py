"""Some of the parts placed: whatever is asked for is what is drawn.

The rules, as a user reads them: a coordinate says how a part stands, and how
it sits to the others -- upright ones from left to right, flat ones from top
to bottom. ``'left'`` and ``'right'`` are an edge of the figure.
"""
import pytest

from circuit_diagram import Diagram, PlacementError

FLAT, BACK, UP, DOWN = '(0,0)-(3,0)', '(3,0)-(0,0)', '(0,0)-(0,3)', '(0,3)-(0,0)'


def two(kind, name, a, b):
    return (kind, name, (a, b), None)


GROUND = ('gnd', 'G', ('0',), None)
PARALLEL = [two('V', 'V1', 'a', '0'), two('R', 'R1', 'a', '0'),
            two('R', 'R2', 'a', '0'), GROUND]
FILTER = [two('V', 'V1', 'a', '0'), two('R', 'R1', 'a', 'b'),
          two('C', 'C1', 'b', '0'), two('R', 'R2', 'b', 'c'),
          two('C', 'C2', 'c', '0'), GROUND]
BRIDGE = [two('V', 'V1', 't', '0'), two('R', 'R1', 't', 'l'),
          two('R', 'R2', 't', 'r'), two('R', 'R3', 'l', '0'),
          two('R', 'R4', 'r', '0'), two('R', 'R5', 'l', 'r')]


def drawn(netlist, placement, **kw):
    figure = Diagram(netlist, placement, **kw)
    assert figure.problems() == []
    return figure.placements


def x(at, name):
    return (at[name].start.x + at[name].end.x) / 2


def y(at, name):
    return (at[name].start.y + at[name].end.y) / 2


def edges(at, netlist):
    xs = [p.x for row in netlist if len(row[2]) == 2
          for p in (at[row[1]].start, at[row[1]].end)]
    return min(xs), max(xs)


# --- one part ----------------------------------------------------------------

@pytest.mark.parametrize('way', [FLAT, BACK, UP, DOWN])
@pytest.mark.parametrize('netlist, name', [
    (PARALLEL, 'V1'), (PARALLEL, 'R1'), (FILTER, 'C1'), (FILTER, 'R2'),
    (BRIDGE, 'V1'), (BRIDGE, 'R1'), (BRIDGE, 'R4'), (BRIDGE, 'R5')])
def test_one_part_stands_as_it_is_written(netlist, name, way):
    p = drawn(netlist, {name: way})[name]
    if way in (UP, DOWN):
        assert p.start.x == p.end.x
        assert (p.start.y < p.end.y) == (way == UP)
    else:
        assert p.start.y == p.end.y
        assert (p.start.x < p.end.x) == (way == FLAT)


def test_the_numbers_of_one_part_choose_no_side():
    figures = [drawn(FILTER, {'V1': f'({at},0)-({at},3)'})
               for at in (-9, 0, 3, 100)]
    assert all(f == figures[0] for f in figures)
    assert x(figures[0], 'V1') == edges(figures[0], FILTER)[0]


# --- edges -------------------------------------------------------------------

@pytest.mark.parametrize('netlist', [PARALLEL, FILTER, BRIDGE])
def test_left_and_right_are_the_edges(netlist):
    at = drawn(netlist, {'V1': 'left'})
    assert x(at, 'V1') == edges(at, netlist)[0]
    at = drawn(netlist, {'V1': 'right'})
    assert x(at, 'V1') == edges(at, netlist)[1]


def test_two_parts_may_have_an_edge_each():
    at = drawn(FILTER, {'V1': 'right', 'C2': 'left'})
    assert (x(at, 'C2'), x(at, 'V1')) == edges(at, FILTER)


def test_words_may_place_every_part_there_is():
    net = [two('V', 'V1', 'a', '0'), two('R', 'R1', 'a', '0')]
    at = drawn(net, {'V1': 'right', 'R1': 'left'})
    assert x(at, 'R1') < x(at, 'V1')


@pytest.mark.parametrize('placement, says', [
    ({'V1': 'left', 'C2': 'left'}, 'one part can stand at each edge'),
    ({'V1': 'left', 'C2': '(3,0)-(3,3)'}, 'by a word'),
    ({'V1': 'left', 'C2': 'right', 'C1': 'left'}, 'one part can stand'),
    ({'G': 'left'}, 'two pins'),
    ({'V9': 'left'}, 'not in the netlist'),
    ({'V1': 'top'}, 'cannot read placement'),
])
def test_a_word_used_wrongly_says_what_to_write(placement, says):
    with pytest.raises(PlacementError, match=says):
        Diagram(FILTER, placement)


# --- several parts -------------------------------------------------------------

@pytest.mark.parametrize('k', [2, 3, 5])
def test_parts_in_a_row_have_a_cell_each(k):
    nets = [f'n{i}' for i in range(k + 1)]
    net = [two('V', 'V1', 'n0', '0'), two('C', 'C1', nets[-1], '0'), GROUND]
    net += [two('R', f'R{i}', nets[i], nets[i + 1]) for i in range(k)]
    row = {f'R{i}': f'({3 * i},0)-({3 * i + 3},0)' for i in range(k)}
    at = drawn(net, row | {'C1': f'({3 * k},0)-({3 * k},3)'})
    for i in range(k):
        p = at[f'R{i}']
        assert (p.start.x, p.end.x, p.start.y) == (3 * i, 3 * i + 3, 0)
    assert x(at, 'C1') == 3 * k


def test_upright_parts_keep_their_order():
    at = drawn(FILTER, {'C1': UP, 'V1': '(3,0)-(3,3)', 'C2': '(6,0)-(6,3)'})
    assert x(at, 'C1') < x(at, 'V1') < x(at, 'C2')


def test_flat_parts_keep_theirs_from_the_top():
    at = drawn(BRIDGE, {'R1': FLAT, 'R3': '(3,0)-(6,0)',
                        'R2': '(0,3)-(3,3)', 'R4': '(3,3)-(6,3)'})
    assert max(y(at, 'R1'), y(at, 'R3')) < min(y(at, 'R2'), y(at, 'R4'))


def test_a_bridge_may_be_asked_for_as_one():
    at = drawn(BRIDGE, {'R1': '(3,0)-(3,3)', 'R2': '(6,0)-(6,3)',
                        'R3': '(3,3)-(3,6)', 'R4': '(6,3)-(6,6)',
                        'R5': '(3,3)-(6,3)'})
    assert x(at, 'R1') == x(at, 'R3') < x(at, 'R2') == x(at, 'R4')
    assert y(at, 'R5') == at['R1'].end.y


def test_two_parts_cannot_have_one_place():
    with pytest.raises(PlacementError, match='R1 and V1 are given the same place'):
        Diagram(PARALLEL, {'V1': UP, 'R1': UP})


# --- and with other things ------------------------------------------------------

def test_a_coil_still_faces_its_partner():
    net = [two('V', 'V1', 'a', '0'), two('R', 'R1', 'a', 'b'),
           two('L', 'L1', 'b', '0'), two('L', 'L2', 'c', 'd'),
           two('R', 'R2', 'c', 'd'), ('K', 'M', ('L1', 'L2'), 'M')]
    at = drawn(net, {'R2': '(9,0)-(12,0)'})
    assert at['R2'].start.y == at['R2'].end.y
    assert x(at, 'L1') < x(at, 'L2') <= min(at['R2'].start.x, at['R2'].end.x)


def test_every_circuit_of_a_figure_keeps_its_own():
    net = PARALLEL + [two('V', 'V2', 'x', 'y'), two('R', 'R3', 'x', 'z'),
                      two('R', 'R4', 'z', 'y')]
    at = drawn(net, {'V1': UP, 'V2': '(9,0)-(12,0)'})
    assert at['V1'].start.x == at['V1'].end.x
    assert at['V2'].start.y == at['V2'].end.y


def test_no_part_is_ever_drawn_at_an_angle():
    for p in drawn(BRIDGE, {'R1': '(0,0)-(3,3)'}).values():
        assert p.start.x == p.end.x or p.start.y == p.end.y
