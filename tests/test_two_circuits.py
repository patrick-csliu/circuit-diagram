"""Several separate circuits in one figure.

A netlist may hold more than one circuit. Nets are joined by name, so each
circuit needs its own -- except the reference: every ground symbol is the same
node, so two circuits may share it and still be drawn apart.
"""
import pytest

from circuit_diagram import Diagram

A = [('V', 'V1', ('ina', '0a'), r'V_1'), ('R', 'R1', ('ina', 'outa'), r'R_1'),
     ('R', 'R2', ('outa', '0a'), r'R_2'), ('gnd', 'G1', ('0a',), None)]
B = [('V', 'V2', ('inb', '0b'), r'V_2'), ('R', 'R3', ('inb', 'outb'), r'R_3'),
     ('C', 'C1', ('outb', '0b'), r'C_1'), ('gnd', 'G2', ('0b',), None)]


def shared(rows):
    """The same rows with both circuits calling their reference '0'."""
    return [(t, n, tuple('0' if x in ('0a', '0b') else x for x in nodes), label)
            for t, n, nodes, label in rows]


def test_two_circuits_are_laid_out_side_by_side():
    figure = Diagram(A + B)
    assert figure.problems() == []
    left = max(figure.placements[n].end.x for n in ('V1', 'R1', 'R2'))
    right = min(figure.placements[n].start.x for n in ('V2', 'R3', 'C1'))
    assert right > left                       # the second circuit is clear


def test_each_circuit_keeps_its_own_conventions():
    """Alone, each is drawn with its ground at the bottom; together, still."""
    figure = Diagram(A + B)
    for ground, parts in (('G1', A), ('G2', B)):
        stub = figure.placements[ground]
        bottom = max(figure.placements[row[1]].end.y for row in parts
                     if row[0] != 'gnd')
        assert stub.start.y == pytest.approx(bottom)
        assert stub.end.y > stub.start.y      # hanging downward


def test_circuits_may_share_the_ground_net():
    """Every ground is the same node, so no wire is drawn between them."""
    figure = Diagram(shared(A + B))
    assert figure.problems() == []
    joined = [n for n, p in figure.placements.items()
              if n.startswith('W') and p.start.x < 3 < p.end.x]
    assert not joined


def test_a_shared_ground_is_not_wired_across_by_hand_either():
    placement = {
        'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'R2': '(3,0)-(3,3)',
        'Wa': '(0,3)-(3,3)', 'G1': '(1.5,3)-(1.5,3.8)',
        'V2': '(6,0)-(6,3)', 'R3': '(6,0)-(9,0)', 'C1': '(9,0)-(9,3)',
        'Wb': '(6,3)-(9,3)', 'G2': '(7.5,3)-(7.5,3.8)'}
    figure = Diagram(shared(A + B), placement)
    assert figure.problems() == []
    assert set(figure.placements) == set(placement)      # nothing added


def test_a_shared_ordinary_net_still_joins_two_circuits():
    """Only a ground means "the same node, drawn apart"."""
    both = [(t, n, tuple('top' if x in ('ina', 'inb') else x for x in nodes), l)
            for t, n, nodes, l in A + B]
    figure = Diagram(both)
    assert figure.problems() == []
    assert len(figure.circuit.nets['top'].connections) == 4


def test_one_circuit_with_two_ground_symbols_is_not_split():
    one = [('V', 'V1', ('a', '0'), r'V_s'), ('R', 'R1', ('a', 'b'), r'R_1'),
           ('R', 'R2', ('b', '0'), r'R_2'), ('gnd', 'G1', ('0',), None),
           ('gnd', 'G2', ('0',), None)]
    figure = Diagram(one)
    assert figure.problems() == []
    xs = [p.start.x for p in figure.placements.values()]
    assert max(xs) - min(xs) < 9              # one circuit's worth of width
