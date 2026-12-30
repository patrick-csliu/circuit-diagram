"""How a circuit is read (``reading.py``), and the drawings that come of it."""
import pytest

from circuit_diagram import Diagram
from circuit_diagram.model import parse_netlist
from circuit_diagram import reading
from circuit_diagram.topology import net_graph


def R(n, a, b='0'):
    return ('R', n, (a, b), None)


def C(n, a, b='0'):
    return ('C', n, (a, b), None)


def V(n, a, b='0'):
    return ('V', n, (a, b), None)


OUT = ('port', 'P1', ('out', '0'), None)
FILTER = [V('V1', 'in'), R('R1', 'in', 'm'), C('C1', 'm'), R('R2', 'm', 'out'),
          C('C2', 'out'), OUT]
TWIN_T = [V('V1', 'a'), R('R1', 'a', 'x'), R('R2', 'x', 'out'), C('C3', 'x'),
          C('C1', 'a', 'y'), C('C2', 'y', 'out'), R('R3', 'y'), OUT]


def _read(netlist):
    circuit = parse_netlist(netlist)
    return reading.read(circuit, net_graph(circuit))


@pytest.mark.parametrize("netlist, rail, start, end", [
    (FILTER, '0', 'V1', 'P1'),
    (FILTER[:-1], '0', 'V1', None),
    # No source: the first port is where it starts, a second where it ends.
    ([OUT, R('R1', 'out')], '0', 'P1', None),
    ([OUT, R('R1', 'out', 'b'), ('port', 'P2', ('b', '0'), None)], '0', 'P1', 'P2'),
    # Only a controlled source: it drives the circuit.
    ([R('R1', 'a'), ('v', 'E1', ('a', '0'), None)], '0', 'E1', None),
    # No ground: the net the output, or else the source, is measured from.
    ([V('V1', 'a', 'b'), R('R1', 'a', 'b')], 'b', 'V1', None),
    ([V('V1', 'a', 'b'), R('R1', 'a', 'c'), R('R2', 'c', 'b'),
      ('port', 'P1', ('a', 'c'), None)], 'c', 'V1', 'P1'),
    ([R('R1', 'a', 'b'), R('R2', 'a', 'b')], None, None, None),
])
def test_where_a_circuit_starts_and_ends(netlist, rail, start, end):
    assert _read(netlist) == reading.Reading(rail, start, end)


def _where(netlist):
    figure = Diagram(netlist)
    assert figure.problems() == []
    return figure.placements


def test_a_filter_is_a_ladder_from_its_source_to_its_output():
    at = _where(FILTER)
    assert [at[n].start.x for n in ('V1', 'C1', 'C2', 'P1')] == [0, 3, 6, 9]
    for name in ('V1', 'C1', 'C2', 'P1'):
        assert (at[name].start.y, at[name].end.y) == (0, 3)
    for name, x in (('R1', 0), ('R2', 3)):
        assert (at[name].start.x, at[name].end.x) == (x, x + 3)
        assert at[name].start.y == at[name].end.y == 0


@pytest.mark.parametrize("netlist", [
    [V('V1', 'a'), R('R1', 'a', 'm'), R('R3', 'm'), R('R2', 'm', 'b'), V('V2', 'b')],
    [V('V1', 'a'), R('R1', 'a', 'b'), V('V2', 'b', 'c'), R('R2', 'c'), R('R3', 'b')],
    FILTER, TWIN_T,
])
def test_nothing_lies_in_the_common_wire(netlist):
    at = _where(netlist)
    for _kind, name, nodes, _label in netlist:
        if '0' in nodes:
            assert at[name].start.x == at[name].end.x, name
            assert at[name].start.y < at[name].end.y, name      # and right way up


def test_a_circuit_that_makes_a_poor_ladder_is_not_forced_into_one():
    """The two branches of a twin-T shut one leg in: with the source at the left
    and the output at the right it is 5 x 5. The output keeps its side, half a
    square clear of the circuit."""
    at = _where(TWIN_T)
    xs = [x for p in at.values() for x in (p.start.x, p.end.x)]
    ys = [y for p in at.values() for y in (p.start.y, p.end.y)]
    assert (max(xs) - min(xs), max(ys) - min(ys)) == (10.5, 6)
    assert at['P1'].start.x == max(xs)


def test_parts_in_series_are_drawn_in_their_order_in_one_row():
    chain = [V('V1', 'n0'), *(R(f'R{i}', f'n{i - 1}', f'n{i}') for i in range(1, 6)),
             C('C1', 'n5')]
    at = _where(chain)
    xs = [at[f'R{i}'].start.x for i in range(1, 6)]
    assert xs == [0, 3, 6, 9, 12]


def test_the_ends_of_an_output_are_the_ends_of_its_wires():
    """On a figure two squares tall the output is as tall, with no wire coming
    down to it."""
    netlist = [('I', 'I1', ('b', '0'), None), ('I', 'I2', ('t', 'b'), None),
               R('R1', 'b', 'm'), R('R2', 't', 'm'), R('R3', 'm'),
               R('R4', 't', 'k'), V('V1', '0', 'k'), ('port', 'P1', ('t', '0'), None)]
    at = _where(netlist)
    port = at['P1']
    assert not [n for n, p in at.items() if n != 'P1' and p.start.x == p.end.x
                == port.start.x]
    ys = [y for p in at.values() for y in (p.start.y, p.end.y)]
    assert {port.start.y, port.end.y} == {min(ys), max(ys)}


def test_parts_hang_from_a_supply_as_they_stand_on_the_ground():
    from circuit_diagram import Part
    vcc = Part('vcc', pins={'p': (5, 10)}, path="M 5,10 V 2  M 2,5 L 5,2 L 8,5")
    figure = Diagram([('vcc', 'P1', ('s',), None), R('R1', 's', 'm'), R('R2', 'm'),
                      ('gnd', 'G1', ('0',), None)], parts=[vcc])
    at = figure.placements
    for name in ('R1', 'R2'):
        assert at[name].start.x == at[name].end.x
        assert at[name].start.y < at[name].end.y


@pytest.mark.parametrize("order", [(0, 1, 2, 3, 4), (4, 2, 0, 3, 1),
                                   (3, 0, 4, 1, 2), (1, 4, 3, 2, 0)])
def test_a_bridge_has_its_familiar_shape_however_it_is_written(order):
    """Two pairs, one part above the other, joined across the middle."""
    legs = [R('R1', 'a', 'b'), R('R2', 'a', 'c'), R('R3', 'b'), R('R4', 'c'),
            R('R5', 'b', 'c')]
    at = _where([V('V1', 'a'), *(legs[i] for i in order)])
    for upper, lower in (('R1', 'R3'), ('R2', 'R4')):
        assert at[upper].end == at[lower].start
        assert at[upper].start.x == at[lower].end.x
    assert at['R5'].start.y == at['R5'].end.y == at['R1'].end.y
    assert at['V1'].start.x == 0


def test_a_part_across_a_ladder_leaves_its_row_as_it_is():
    chain = [R(f'R{i}', f'n{i}', f'n{i + 1}') for i in range(4)]
    rungs = [C(f'C{i}', f'n{i}') for i in range(1, 5)]
    at = _where([V('V1', 'n0'), *chain, *rungs, R('Rx', 'n1', 'n3')])
    assert len({y for r in chain for y in (at[r[1]].start.y, at[r[1]].end.y)}) == 1


def test_a_partly_placed_circuit_is_read_from_the_left_too():
    """The legs are asked for in the order the layout would not have chosen."""
    legs = [R('R1', 'a', 'b'), R('R2', 'a', 'c'), R('R3', 'b'), R('R4', 'c'),
            R('R5', 'b', 'c')]
    for left, right in (('R1', 'R2'), ('R2', 'R1')):
        at = Diagram([V('V1', 'a'), *legs], arrange={left: '(3,0)-(3,3)',
                                             right: '(6,0)-(6,3)'}).placements
        assert at['V1'].start.x < at[left].start.x < at[right].start.x


# --- a partly placed circuit is read the same way ----------------------------------

BRIDGE = [R('R1', 'a', 'b'), R('R2', 'a', 'c'), R('R3', 'b'), R('R4', 'c'),
          R('R5', 'b', 'c')]


def test_what_is_not_placed_does_not_lie_in_the_ground_wire():
    at = Diagram([V('V1', 'a'), *BRIDGE],
                 arrange={'R1': '(3,0)-(3,3)', 'R2': '(6,0)-(6,3)'}).placements
    for name in ('V1', 'R1', 'R2', 'R3', 'R4'):
        assert at[name].start.x == at[name].end.x, name
    assert at['R1'].start.x < at['R2'].start.x


def test_what_is_asked_to_lie_there_does_and_makes_nothing_longer():
    """What is asked for has no price, so the figure does not grow to dodge it."""
    net = [V('V1', 'a'), R('R1', 'a'), R('R2', 'a')]
    figure = Diagram(net, arrange={'R1': '(0,0)-(3,0)'})
    at = figure.placements
    assert at['R1'].start.y == at['R1'].end.y
    xs = [p.x for q in at.values() for p in (q.start, q.end)]
    assert max(xs) - min(xs) == 6


# --- an output stands clear of the circuit -------------------------------------------

def _twin_t():
    return [V('V1', 'a'), R('R1', 'a', 'm'), R('R2', 'm', 'o'), C('C3', 'm'),
            ('C', 'C1', ('a', 'k'), None), ('C', 'C2', ('k', 'o'), None),
            R('R3', 'k'), ('port', 'P1', ('o', '0'), None)]


def test_an_output_whose_end_is_a_corner_is_led_out():
    figure = Diagram(_twin_t())
    assert figure.problems() == []
    port = figure.placements['P1']
    others = [p.x for n, q in figure.placements.items()
              if n != 'P1' and not n.startswith('W_P1_out')
              for p in (q.start, q.end)]
    assert port.start.x - max(others) == 1.5
    leads = [q for n, q in figure.placements.items() if n.startswith('W_P1_out')]
    assert {q.end.key() for q in leads} == {port.start.key(), port.end.key()}


def test_an_output_that_is_clear_already_stays():
    figure = Diagram([V('V1', 'a'), R('R1', 'a', 'b'), C('C1', 'b'),
                      ('port', 'P1', ('b', '0'), None)])
    assert not [n for n in figure.placements if n.startswith('W_P1_out')]
