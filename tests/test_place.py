"""Placement parsing and the netlist/drawing cross-check."""
import pytest

from circuit_diagram.model import parse_netlist as parse
from circuit_diagram.place import PlacementError, Point
from circuit_diagram.place import parse_placement as place
from circuit_diagram.validate import ValidationError, check, problems


def loop():
    """test1.png: a source and a resistor, joined by two corner wires."""
    return parse([
        ('V', 'V1', ('a', 'b'), '12 V'),
        ('R', 'R1', ('a', 'b'), r'2\,k\Omega'),
    ])


# y grows downward, as in SVG. Net 'a' is the top rail, 'b' the bottom, so each
# component's p pin (its +) sits at the top and the two rails are the wires.
GOOD_LOOP = {
    'V1': '(0,0)-(0,3)',
    'R1': '(4,0)-(4,3)',
    'W1': '(0,0)-(4,0)',
    'W2': '(0,3)-(4,3)',
}


# --- parsing ---------------------------------------------------------------

def test_segment_forms_agree():
    c = loop()
    a = place({'V1': '(0,0)-(0,3)'}, c)['V1']
    b = place({'V1': ((0, 0), (0, 3))}, c)['V1']
    assert (a.start, a.end) == (b.start, b.end) == (Point(0, 0), Point(0, 3))


@pytest.mark.parametrize("text", [
    '(0,3)(0,0)', '0,3-0,0', '(0,3)-', 'nonsense', '(a,b)-(c,d)',
])
def test_malformed_segment(text):
    with pytest.raises(PlacementError, match="cannot read placement"):
        place({'V1': text}, loop())


def test_zero_length_rejected():
    with pytest.raises(PlacementError, match="zero-length"):
        place({'V1': '(1,1)-(1,1)'}, loop())


def test_segment_shorter_than_body_rejected():
    """Body length is fixed by the art; leads absorb slack, never the body."""
    with pytest.raises(PlacementError, match="shorter than"):
        place({'R1': '(0,0)-(0,0.5)'}, loop())


def test_reversed_component_shorts_the_rails():
    """Flipping V1 end-for-end wires the top rail to the bottom one."""
    c = loop()
    found = problems(c, place(dict(GOOD_LOOP, V1='(0,3)-(0,0)'), c))
    assert any(i.kind == 'short' for i in found)


def test_relation_has_no_placement():
    c = parse([
        ('L', 'L1', ('a', 'b'), None),
        ('L', 'L2', ('c', 'd'), None),
        ('K', 'M1', ('L1', 'L2'), 'M'),
    ])
    with pytest.raises(PlacementError, match="relation between components"):
        place({'M1': '(0,0)-(1,0)'}, c)


def test_unknown_name_is_a_wire():
    p = place(GOOD_LOOP, loop())
    assert p['W1'].virtual and not p['V1'].virtual


def test_diagonal_segments_are_ordinary():
    """test11.png: the diamond legs need no special handling."""
    c = parse([('R', 'R1', ('a', 'b'), None)])
    p = place({'R1': '(1,1)-(2,0)'}, c)['R1']
    assert p.length == pytest.approx(2 ** 0.5)


# --- the cross-check -------------------------------------------------------

def test_matching_drawing_is_clean():
    assert problems(loop(), place(GOOD_LOOP, loop())) == []
    check(loop(), place(GOOD_LOOP, loop()))


def test_no_placement_is_not_an_error():
    """Placement is optional; a netlist alone is a complete input."""
    assert problems(loop(), {}) == []


def test_missing_wire_splits_a_net():
    c = loop()
    entries = dict(GOOD_LOOP)
    del entries['W2']
    found = problems(c, place(entries, c))
    assert [i.kind for i in found] == ['split']
    assert "'b'" in str(found[0]) and "2 disconnected" in str(found[0])


def test_stray_wire_shorts_two_nets():
    c = loop()
    entries = dict(GOOD_LOOP, W3='(0,0)-(0,3)')  # ties net a to net b
    found = problems(c, place(entries, c))
    assert [i.kind for i in found] == ['short']
    assert "netlist keeps them separate" in str(found[0])


def test_partial_placement_reported_not_guessed():
    c = loop()
    found = problems(c, place({'V1': '(0,3)-(0,0)'}, c))
    assert [i.kind for i in found] == ['unplaced']
    assert 'R1' in str(found[0])


def test_dangling_wire():
    c = loop()
    entries = dict(GOOD_LOOP, W9='(9,9)-(10,9)')
    found = problems(c, place(entries, c))
    assert [i.kind for i in found] == ['dangling']


def test_check_reports_every_problem_at_once():
    c = loop()
    entries = dict(GOOD_LOOP, W9='(9,9)-(10,9)')
    del entries['W2']
    with pytest.raises(ValidationError) as exc:
        check(c, place(entries, c))
    assert "2 problem(s)" in str(exc.value)


def test_tee_junction_joins_branch_to_rail():
    """A branch top landing mid-rail connects, so rails need no splitting."""
    c = parse([
        ('R', 'R1', ('t', 'g'), None),
        ('R', 'R2', ('t', 'g'), None),
        ('R', 'R3', ('t', 'g'), None),
    ])
    assert problems(c, place({
        'R1': '(0,0)-(0,3)',
        'R2': '(3,0)-(3,3)',      # both ends land mid-rail
        'R3': '(6,0)-(6,3)',
        'W_top': '(0,0)-(6,0)',
        'W_bot': '(0,3)-(6,3)',
    }, c)) == []


def test_crossing_wires_do_not_connect():
    """Two segments crossing in an X are not joined -- only a T counts."""
    c = parse([
        ('R', 'R1', ('a', 'b'), None),
        ('R', 'R2', ('c', 'd'), None),
    ])
    found = problems(c, place({
        'R1': '(0,2)-(4,2)',      # horizontal, crosses R2 at (2,2)
        'R2': '(2,0)-(2,4)',      # vertical
    }, c))
    assert [i.kind for i in found] == []


def test_coincidence_joins_without_a_wire():
    """Two pins at the same point are connected, no wire needed."""
    c = parse([
        ('R', 'R1', ('a', 'b'), None),
        ('R', 'R2', ('b', 'c'), None),
    ])
    assert problems(c, place({
        'R1': '(0,0)-(2,0)',
        'R2': '(2,0)-(4,0)',
    }, c)) == []
