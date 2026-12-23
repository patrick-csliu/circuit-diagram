"""Placing a circuit that came with no geometry."""

import pytest

from circuit_diagram import (
    Diagram, parse_netlist, parse_placement, problems,
)
from circuit_diagram.autoplace import LayoutError, solve
from circuit_diagram.topology import PlanarityError
import sample_circuits

#: Everything the solver handles today. `ladder` is excluded on purpose -- see
#: test_a_second_embedding_is_refused_not_botched.
PLACEABLE = ['test13', 'test30', 'jpa', 'jpa_lumped', 'jpa_equivalent',
             'jpa_two_junction']


def _auto(name):
    circuit = parse_netlist(sample_circuits.get(name).netlist)
    return circuit, parse_placement(solve(circuit), circuit)


# --- the invariant that matters ---------------------------------------------

def _crosses(placements):
    """Every pair of segments that meets anywhere but a shared endpoint or a
    T-junction on one's interior."""
    def ends(p):
        return (p.start.x, p.start.y), (p.end.x, p.end.y)

    def side(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)

    def touches(p, a, b):
        if side(a, b, p):
            return False
        dot = (p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])
        return -1e-9 <= dot <= (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 + 1e-9

    items = list(placements.items())
    bad = []
    for i, (n1, p1) in enumerate(items):
        for n2, p2 in items[i + 1:]:
            (a, b), (c, d) = ends(p1), ends(p2)
            o = [side(a, b, c), side(a, b, d), side(c, d, a), side(c, d, b)]
            hit = (o[0] != o[1] and o[2] != o[3]) or any(
                [o[0] == 0 and touches(c, a, b), o[1] == 0 and touches(d, a, b),
                 o[2] == 0 and touches(a, c, d), o[3] == 0 and touches(b, c, d)])
            if not hit or {a, b} & {c, d}:
                continue
            tee = (any(touches(e, c, d) for e in (a, b))
                   or any(touches(e, a, b) for e in (c, d)))
            if not tee:
                bad.append((n1, n2))
    return bad


@pytest.mark.parametrize("name", PLACEABLE)
def test_auto_placement_never_crosses(name):
    """Checked geometrically, on the emitted coordinates, rather than by
    trusting the embedding that produced them. This is the property the whole
    planar-embedding machinery exists to deliver."""
    assert _crosses(_auto(name)[1]) == []


@pytest.mark.parametrize("name", PLACEABLE)
def test_auto_placement_satisfies_the_validator(name):
    """Held to exactly the standard a hand-written placement is."""
    circuit, placed = _auto(name)
    assert problems(circuit, placed) == []


@pytest.mark.parametrize("name", PLACEABLE)
def test_every_component_is_placed(name):
    circuit, placed = _auto(name)
    assert {c.name for c in circuit.placeable} <= set(placed)


def test_the_bridge_circuit_places():
    """test13 is not series-parallel -- its R3 bridges the two middle branches,
    the classic K4 case. Collapsing series and parallel pairs cannot lay it
    out, which is why a real planar embedding is needed."""
    circuit, placed = _auto('test13')
    assert problems(circuit, placed) == []
    assert _crosses(placed) == []


# --- what it refuses --------------------------------------------------------

def test_a_circuit_needing_a_crossing_is_refused():
    k33 = [('R', f'R{i}', (u, v), None)
           for i, (u, v) in enumerate((u, v) for u in 'abc' for v in 'xyz')]
    with pytest.raises(PlanarityError, match="without a crossing"):
        solve(parse_netlist(k33))


def test_a_second_embedding_is_refused_not_botched():
    """`ladder` is planar but has more than one planar embedding, because
    net 1 sits on a separation pair. The one found puts a net's branches on the
    wrong side of its rail, and choosing between embeddings is not implemented
    -- so it must say so rather than draw a mess."""
    from sample_circuits import ladder
    with pytest.raises(LayoutError, match="more than one planar embedding"):
        solve(parse_netlist(ladder.netlist))


def test_a_multi_pin_component_is_refused():
    from circuit_diagram.topology import TopologyError
    with pytest.raises(TopologyError, match="U1"):
        solve(parse_netlist([('opamp', 'U1', ('a', 'b', 'c'), None)]))


# --- where the ground goes when only some of the circuit is pinned ----------

GROUNDED = [
    ('V', 'V1', ('a', '0'), None), ('R', 'R1', ('a', 'b'), None),
    ('R', 'R2', ('b', '0'), None), ('C', 'C1', ('b', '0'), None),
    ('gnd', 'G1', ('0',), None),
]
RING = [
    ('V', 'V1', ('a', '0'), None), ('R', 'R1', ('a', 'b'), None),
    ('R', 'R2', ('b', 'c'), None), ('R', 'R3', ('c', '0'), None),
    ('gnd', 'G1', ('0',), None),
]


def _under_the_ground(placed, name='G1'):
    """What else is drawn along the ground symbol's stem."""
    stem = placed[name]
    x, top, foot = stem.start.x, *sorted((stem.start.y, stem.end.y))
    return [n for n, p in placed.items() if n != name
            and p.start.x == p.end.x == x
            and min(p.start.y, p.end.y) < foot
            and max(p.start.y, p.end.y) > top]


def _completed(netlist, pins):
    circuit = parse_netlist(netlist)
    placed = parse_placement(solve(circuit, pins), circuit)
    assert problems(circuit, placed) == []
    assert _crosses(placed) == []
    return placed


@pytest.mark.parametrize('r1', ['(0,0)-(0,3)', '(0,3)-(0,0)', '(0,0)-(3,0)'])
def test_pins_that_leave_the_ground_out_leave_it_at_the_bottom(r1):
    """R1 does not touch the ground, so where it goes says nothing about it."""
    placed = _completed(GROUNDED, {'R1': r1})
    rail = placed['G1'].start.y
    assert rail == max(max(p.start.y, p.end.y)
                       for n, p in placed.items() if n != 'G1')
    assert _under_the_ground(placed) == []


def test_pins_may_still_hold_the_ground_up():
    """The source upside down puts net 0 above net a, and that is kept. Every
    junction on the ground then has a part below it, so it hangs between two."""
    placed = _completed(GROUNDED, {'V1': '(0,3)-(0,0)'})
    assert placed['V1'].end.y < placed['V1'].start.y
    assert _under_the_ground(placed) == []


@pytest.mark.parametrize('netlist', [GROUNDED, RING])
def test_nothing_is_ever_drawn_under_the_ground(netlist):
    """Every pair of parts, each pinned every way round."""
    from itertools import combinations, product
    parts = [row[1] for row in netlist if row[0] != 'gnd']
    ways = ('(0,0)-(0,3)', '(0,3)-(0,0)', '(0,0)-(3,0)')
    drawn = 0
    for (a, b), (p, q) in product(combinations(parts, 2),
                                  product(ways, ways)):
        try:
            placed = _completed(netlist, {a: p, b: q})
        except LayoutError:
            continue                # pins that cannot all hold are refused
        drawn += 1
        assert _under_the_ground(placed) == [], (a, p, b, q)
    assert drawn > 10


# --- through Diagram --------------------------------------------------------

def test_diagram_places_a_bare_netlist():
    from sample_circuits import jpa
    d = Diagram(jpa.netlist, title="auto")
    assert d.auto and d.placements
    assert d.svg().startswith("<svg")


def test_a_given_placement_still_wins():
    from sample_circuits import jpa
    d = Diagram(jpa.netlist, jpa.placement)
    assert not d.auto
    assert {k: f"{v.start}-{v.end}" for k, v in d.placements.items()
            if not (v.is_point or v.hung)} == {
        k: v for k, v in jpa.placement.items() if ")-(" in v}
    assert set(d.placements) == set(jpa.placement)


def test_the_auto_example_runs(tmp_path):
    from sample_circuits import auto_bridge
    d = Diagram(auto_bridge.netlist)
    out = tmp_path / "auto.svg"
    d.save(out)
    assert out.read_text(encoding="utf-8").startswith("<svg")


# --- a partial placement ----------------------------------------------------

def _shape(placed, name):
    p = placed[name]
    flat = abs(p.end.y - p.start.y) < abs(p.end.x - p.start.x)
    return "horizontal" if flat else "vertical"


def _mid_x(placed, name):
    p = placed[name]
    return (p.start.x + p.end.x) / 2.0


def _solved(name, pinned):
    circuit = parse_netlist(sample_circuits.get(name).netlist)
    mod = sample_circuits.get(name)
    pins = {k: (mod.placement[k] if k in mod.placement else v)
            for k, v in pinned.items()}
    return circuit, parse_placement(solve(circuit, pins), circuit)


def test_a_partial_placement_is_completed():
    from sample_circuits import jpa
    circuit = parse_netlist(jpa.netlist)
    placed = parse_placement(solve(circuit, {'C1': jpa.placement['C1']}), circuit)
    assert {c.name for c in circuit.placeable} <= set(placed)
    assert problems(circuit, placed) == []
    assert _crosses(placed) == []


def test_a_pinned_component_keeps_its_orientation():
    from sample_circuits import jpa
    circuit = parse_netlist(jpa.netlist)
    flat = parse_placement(solve(circuit, {'C1': jpa.placement['C1']}), circuit)
    upright = parse_placement(solve(circuit, {'C1': '(0,0)-(0,3)'}), circuit)
    assert _shape(flat, 'C1') == "horizontal"
    assert _shape(upright, 'C1') == "vertical"


def test_a_same_column_pin_holds():
    """The case worth having: two components stacked in one column, in a given
    height order. R4 sits above V1 on test13's right-hand leg."""
    from sample_circuits import test13
    circuit = parse_netlist(test13.netlist)
    pinned = {k: test13.placement[k] for k in ('R4', 'V1')}
    placed = parse_placement(solve(circuit, pinned), circuit)
    assert _mid_x(placed, 'R4') == pytest.approx(_mid_x(placed, 'V1'))
    r4_low = max(placed['R4'].start.y, placed['R4'].end.y)
    v1_high = min(placed['V1'].start.y, placed['V1'].end.y)
    assert r4_low <= v1_high                    # R4 above V1, y grows downward
    assert problems(circuit, placed) == []


def test_pins_still_produce_a_crossing_free_drawing():
    from sample_circuits import test13
    circuit = parse_netlist(test13.netlist)
    pinned = {k: test13.placement[k] for k in ('R3', 'R4', 'V1')}
    placed = parse_placement(solve(circuit, pinned), circuit)
    assert _crosses(placed) == []


def test_a_pin_that_cannot_be_honoured_says_why():
    """R1 runs between net 1 and ground, and ground never joins a rail, so it
    cannot be drawn horizontal."""
    from sample_circuits import jpa
    with pytest.raises(LayoutError, match="pinned horizontal"):
        solve(parse_netlist(jpa.netlist), {'R1': '(0,0)-(3,0)'})


def test_pinning_a_wire_is_refused():
    """The solver runs its own wires, so it cannot honour a pinned one."""
    from sample_circuits import jpa
    with pytest.raises(LayoutError, match="placement-only wire"):
        solve(parse_netlist(jpa.netlist), {'W_in': '(0,0)-(3,0)'})


# --- through Diagram --------------------------------------------------------

def test_diagram_completes_a_partial_placement():
    from sample_circuits import jpa
    d = Diagram(jpa.netlist, {'C1': jpa.placement['C1']})
    assert d.auto                                # the solver ran
    assert {c.name for c in d.circuit.placeable} <= set(d.placements)
    assert d.problems() == []


def test_diagram_still_honours_a_complete_placement():
    from sample_circuits import jpa
    d = Diagram(jpa.netlist, jpa.placement)
    assert not d.auto
    assert set(d.placements) == set(jpa.placement)


# --- the contraction heuristic, pinned --------------------------------------

def _structure(name):
    """(number of rails, the components drawn inside one)."""
    from circuit_diagram.topology import embed, net_graph
    from circuit_diagram.autoplace import _choose_inside, _contract, _multigraph

    circuit = parse_netlist(sample_circuits.get(name).netlist)
    graph = net_graph(circuit)
    orig = {n: (u, v) for n, u, v in graph.edges}
    m = _multigraph(graph, embed(graph).rotation)
    grounds = {n for _, n in graph.pendants}
    _, rails = _contract(m, _choose_inside(graph, grounds), orig)
    return len(rails.nets), sorted(rails.inside)


@pytest.mark.parametrize("name,count,inside", [
    ('jpa', 2, ['C1']),
    ('jpa_lumped', 2, ['Cc']),
    ('jpa_two_junction', 2, ['C1', 'L1']),
    ('test13', 3, ['R3', 'R4']),
])
def test_the_contraction_heuristic_holds(name, count, inside):
    """What makes a ladder look like a ladder: which components lie *along* a
    rail instead of hanging between two. Nothing else pins this, so a tweak to
    the heuristic could quietly flatten every figure.

    `test13`'s `R3` is the bridge, and the book draws it horizontal too.
    """
    assert _structure(name) == (count, inside)


# --- ordering pins and the port convention ----------------------------------

def test_every_drawable_ordering_is_honoured():
    """A branch's left-to-right place comes from the planar embedding, not from
    the x numbers, so ordering pins are honoured by permuting the embedding.

    Of the 24 orderings of jpa's four branches only 8 are drawable: `C1` lies
    inside the rail, so nets 1 and 2 each own one unbroken stretch of it and an
    order interleaving their branches has no drawing at all.
    """
    import itertools

    from sample_circuits import jpa
    circuit = parse_netlist(jpa.netlist)
    net1, net2 = {'P1', 'R1'}, {'Lj1', 'C2'}

    def unbroken(order, group):
        at = [i for i, n in enumerate(order) if n in group]
        return at == list(range(min(at), max(at) + 1))

    honoured = drawn_anyway = 0
    for order in itertools.permutations(['P1', 'R1', 'Lj1', 'C2']):
        pinned = {n: f"({3 * i},0)-({3 * i},3)" for i, n in enumerate(order)}
        try:
            placed = parse_placement(solve(circuit, pinned), circuit)
            got = sorted(pinned, key=lambda n: _mid_x(placed, n))
            ok = got == list(order)
        except LayoutError:
            ok = False
        if unbroken(order, net1) and unbroken(order, net2):
            honoured += ok
        else:
            drawn_anyway += ok
    assert honoured == 8
    assert drawn_anyway == 0


def test_a_cross_rail_ordering_pin_is_refused():
    from sample_circuits import test13
    with pytest.raises(LayoutError, match="different rails"):
        solve(parse_netlist(test13.netlist),
              {'R1': '(0,3)-(0,6)', 'R4': '(9,0)-(9,3)',
               'I1': '(3,0)-(3,6)'})


def test_one_port_goes_on_the_left():
    from sample_circuits import jpa
    circuit = parse_netlist(jpa.netlist)
    placed = parse_placement(solve(circuit), circuit)
    xs = {n: _mid_x(placed, n) for n in circuit.components}
    assert xs['P1'] == min(xs.values())


def test_two_ports_go_to_both_ends():
    netlist = [('port', 'P1', ('1', '0'), None),
               ('port', 'P2', ('2', '0'), None),
               ('R', 'R1', ('1', '0'), None),
               ('C', 'C1', ('1', '2'), None),
               ('R', 'R2', ('2', '0'), None)]
    circuit = parse_netlist(netlist)
    placed = parse_placement(solve(circuit), circuit)
    xs = {n: _mid_x(placed, n) for n in circuit.components}
    assert {xs['P1'], xs['P2']} == {min(xs.values()), max(xs.values())}


def test_a_pinned_port_beats_the_convention():
    """The convention is a default. Pin a port and yours wins."""
    from sample_circuits import jpa
    circuit = parse_netlist(jpa.netlist)
    pinned = {'P1': '(9,0)-(9,3)', 'R1': '(0,0)-(0,3)'}
    placed = parse_placement(solve(circuit, pinned), circuit)
    assert _mid_x(placed, 'R1') < _mid_x(placed, 'P1')
