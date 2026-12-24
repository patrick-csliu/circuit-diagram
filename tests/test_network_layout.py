"""Drawing a circuit from its netlist alone, via circuit-diagram-network.

The claim this file exists to hold is rule 1: **every planar circuit draws**.
`test_every_planar_circuit_draws` is that claim, measured over a generated
corpus rather than over a handful of chosen examples, because the failure this
replaced was one the chosen examples did not show -- the old solver drew all six
of them and still only managed 49% of the corpus.
"""
import itertools
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # figures

from circuit_diagram import (                                  # noqa: E402
    Diagram, parse_netlist, parse_placement, problems,
)
from circuit_diagram.autoplace import LayoutError              # noqa: E402
from circuit_diagram.network_layout import solve               # noqa: E402
from circuit_diagram.topology import (                         # noqa: E402
    PlanarityError, TopologyError, embed, net_graph,
)
import sample_circuits  # noqa: E402

#: Fixed so the corpus is the same one every run -- the 49%-vs-100% measurement
#: was taken on this seed and must stay comparable.
SEED = 7
CASES = 336


def _netlist(pairs):
    return [('R', f'R{i}', (u, v), None) for i, (u, v) in enumerate(pairs)]


def _connected(pairs, n):
    seen = {pairs[0][0]}
    for _ in range(n):
        for u, v in pairs:
            if u in seen or v in seen:
                seen |= {u, v}
    return len(seen) == n


@pytest.fixture
def quick():
    """Run the corpus-scale tests at the engine's cheapest search level.

    These ask whether a drawing is *correct*, never whether it is tight, and
    `fast` draws all 336 just as `balanced` does -- at a twentieth of the cost.
    The package default stays `balanced`, which is the right trade for drawing
    one figure (19 ms for the JPA, 276 ms for a five-stage ladder).
    """
    import circuit_diagram.network_layout as mod
    from circuit_diagram._engine import set_search_level
    set_search_level("fast")
    mod._TUNED = True
    yield
    set_search_level(mod.SEARCH)


@pytest.fixture(scope="module")
def corpus():
    """Random connected planar circuits, 3-7 nets."""
    rng = random.Random(SEED)
    out = []
    for _ in range(400):
        n = rng.randint(3, 7)
        nodes = [str(i) for i in range(n)]
        every = list(itertools.combinations(nodes, 2))
        pairs = rng.sample(every, rng.randint(n - 1, min(len(every), n + 3)))
        if not _connected(pairs, n):
            continue
        try:
            embed(net_graph(parse_netlist(_netlist(pairs))))
        except (PlanarityError, TopologyError):
            continue
        out.append(pairs)
    return out


# --- rule 1 -----------------------------------------------------------------

def test_the_corpus_is_the_one_the_measurement_used(corpus):
    assert len(corpus) == CASES


def test_every_planar_circuit_draws(corpus, quick):
    """Rule 1, checked two independent ways in one pass.

    `problems()` is *our* validator: a drawing only counts when this package
    agrees it matches the circuit. `verify_drawing()` is the engine's, and it
    re-derives the model's rules rather than calling the layout's own checker --
    so it catches a transcription error on our side that `problems()` cannot
    see. `verified()` hands it the drawing that was actually chosen, not a
    fresh one, because the rotation search may have rejected that fresh one.
    """
    from circuit_diagram.network_layout import verified

    failed = []
    for pairs in corpus:
        circuit = parse_netlist(_netlist(pairs))
        try:
            placement, wrong = verified(circuit)
            found = problems(circuit, parse_placement(placement, circuit))
        except Exception as exc:                    # noqa: BLE001 - reporting
            failed.append((pairs, f"{type(exc).__name__}: {exc}"))
            continue
        if found:
            failed.append((pairs, found[0].message))
        elif wrong:
            failed.append((pairs, f"verify_drawing: {wrong[0]}"))
        else:
            # Automatic placement never produces a diagonal -- a diagonal is
            # something you put there yourself. Checked here because this loop
            # already has all 336 placements in hand.
            slanted = [n for n, p in parse_placement(placement, circuit).items()
                       if p.start.x != p.end.x and p.start.y != p.end.y]
            if slanted:
                failed.append((pairs, f"diagonal segments: {slanted}"))
    assert not failed, f"{len(failed)} of {len(corpus)} failed: {failed[:3]}"


def test_the_examples_that_have_no_placement_draw():
    for name in ("auto_jpa", "auto_bridge", "auto_ladder"):
        module = sample_circuits.get(name)
        figure = Diagram(module.netlist)
        assert not figure.problems(), name
        assert figure.build().items, name


def test_a_ladder_draws_which_the_old_solver_refused():
    """The case that motivated the engine swap."""
    from circuit_diagram.autoplace import solve as old
    netlist = ([('R', f'S{k}', (str(k), str(k + 1)), None) for k in range(1, 6)]
               + [('R', f'P{k}', (str(k), '0'), None) for k in range(1, 7)])
    circuit = parse_netlist(netlist)
    with pytest.raises(LayoutError):
        old(circuit)
    assert not problems(circuit, parse_placement(solve(circuit), circuit))


def test_the_same_netlist_always_draws_the_same_figure():
    """Their search budget is a count, never a clock."""
    circuit = parse_netlist(sample_circuits.get("auto_bridge").netlist)
    assert solve(circuit) == solve(circuit)


# --- conventions ------------------------------------------------------------

JPA = [('port', 'P1', ('1', '0'), 'P'), ('R', 'R1', ('1', '0'), 'R'),
       ('C', 'C1', ('1', '2'), 'C_c'), ('xbox', 'Lj1', ('2', '0'), 'L_j'),
       ('C', 'C2', ('2', '0'), 'C_j')]


def _placed(netlist):
    circuit = parse_netlist(netlist)
    placed = parse_placement(solve(circuit), circuit)
    assert not problems(circuit, placed)
    return circuit, placed


def _xs(placed, name):
    return (placed[name].start.x, placed[name].end.x)


def test_ground_is_the_bottom_rail():
    """y grows downward, so the ground net holds the largest y in the figure."""
    _, placed = _placed(JPA)
    lowest = max(max(p.start.y, p.end.y) for p in placed.values())
    on_ground = {'P1', 'R1', 'Lj1', 'C2'}
    for name in on_ground:
        assert lowest in (placed[name].start.y, placed[name].end.y), name


def test_a_single_port_goes_to_the_left():
    _, placed = _placed(JPA)
    leftmost = min(min(p.start.x, p.end.x) for p in placed.values())
    assert _xs(placed, 'P1') == (leftmost, leftmost)


def test_two_ports_take_the_two_borders():
    netlist = [('port', 'P1', ('1', '0'), None),
               ('R', 'R1', ('1', '2'), None),
               ('R', 'R2', ('2', '0'), None),
               ('port', 'P2', ('2', '0'), None)]
    _, placed = _placed(netlist)
    xs = [min(p.start.x, p.end.x) for p in placed.values()]
    assert _xs(placed, 'P1')[0] == min(xs)
    assert _xs(placed, 'P2')[0] == max(xs)


def test_a_lone_independent_source_goes_to_the_left():
    netlist = [('V', 'V1', ('1', '0'), None), ('R', 'R1', ('1', '0'), None),
               ('R', 'R2', ('1', '2'), None), ('R', 'R3', ('2', '0'), None)]
    _, placed = _placed(netlist)
    leftmost = min(min(p.start.x, p.end.x) for p in placed.values())
    assert _xs(placed, 'V1') == (leftmost, leftmost)


def test_a_port_outranks_a_source_for_the_left_border():
    """Both conventions want the one border; the port is the interface."""
    netlist = JPA + [('V', 'V1', ('2', '0'), None)]
    _, placed = _placed(netlist)
    leftmost = min(min(p.start.x, p.end.x) for p in placed.values())
    assert _xs(placed, 'P1') == (leftmost, leftmost)
    assert _xs(placed, 'V1') != (leftmost, leftmost)


def test_two_sources_carry_no_left_preference():
    """'if more than one, it doesn't matter' -- so it must still draw."""
    netlist = [('V', 'V1', ('1', '0'), None), ('V', 'V2', ('2', '0'), None),
               ('R', 'R1', ('1', '2'), None), ('R', 'R2', ('2', '0'), None)]
    _placed(netlist)


def _ground_junctions(circuit, placed, ground):
    """Where a component's pin meets the ground net -- a real wire junction."""
    out = set()
    for comp in circuit.components.values():
        if comp.type.name == 'gnd' or comp.name not in placed:
            continue
        pins = [n for n in comp.nodes if n is not None]
        seg = placed[comp.name]
        for net, point in zip(pins, (seg.start, seg.end)):
            if net == ground:
                out.add((point.x, point.y))
    return out


def test_the_ground_symbol_hangs_from_a_junction_not_between_two():
    """A stub dropped from a bare stretch of rail reads as a stray wire. It
    hangs from a place wires actually meet the rail."""
    circuit, placed = _placed(__import__("figures.topologies",
                                         fromlist=["twin_t"]).twin_t())
    stub = placed['G1']
    assert (stub.start.x, stub.start.y) in _ground_junctions(circuit, placed, '0')
    assert stub.end.y > stub.start.y, "and hangs below it"


def test_of_the_junctions_the_ground_takes_the_one_nearest_the_centre():
    """Nearest the centre of the whole figure, not of its own rail; a tie goes
    right. The twin-T's rail meets wires at 0, 3, 6 and 9 around a centre of
    4.5 -- the old rule hung it at 4.5, between two of them."""
    circuit, placed = _placed(__import__("figures.topologies",
                                         fromlist=["twin_t"]).twin_t())
    xs = [v for p in placed.values() for v in (p.start.x, p.end.x)]
    centre = (min(xs) + max(xs)) / 2
    stub = placed['G1']
    junctions = _ground_junctions(circuit, placed, '0')
    low = max(y for _x, y in junctions)
    best = min((x for x, y in junctions if y == low),
               key=lambda x: (abs(x - centre), -x))
    assert stub.start.x == best
    assert stub.start.x != centre, "the centre itself is not a junction here"


def test_the_ground_never_hangs_over_a_wire():
    """No other segment may run downward out of the point the stub hangs from."""
    for build in ("ladder", "twin_t", "one_port", "two_port", "many_sources"):
        netlist = getattr(__import__("figures.topologies", fromlist=[build]),
                          build)()
        circuit, placed = _placed(netlist)
        stub = placed['G1']
        for name, p in placed.items():
            if name == 'G1':
                continue
            for here, there in ((p.start, p.end), (p.end, p.start)):
                if (here.x, here.y) == (stub.start.x, stub.start.y):
                    assert there.y <= here.y, f"{build}: {name} runs under the stub"


def test_a_conventionless_circuit_still_draws():
    """No ground, no port, no lone source: nothing to pin, and that is fine."""
    _placed([('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('b', 'c'), None),
             ('R', 'R3', ('c', 'a'), None)])


# --- refusals ---------------------------------------------------------------

def test_a_self_loop_is_named_not_crashed():
    """Their layout fails deep inside on this; we catch it at the door."""
    circuit = parse_netlist([('R', 'R1', ('1', '1'), None),
                             ('R', 'R2', ('1', '0'), None)])
    with pytest.raises(LayoutError, match="R1"):
        solve(circuit)


def test_a_non_planar_circuit_names_the_components():
    """K5: no planar drawing exists, and crossings are not implemented."""
    nodes = "abcde"
    circuit = parse_netlist(
        [('R', f'R{i}', pair, None)
         for i, pair in enumerate(itertools.combinations(nodes, 2))])
    with pytest.raises(PlanarityError, match=r"R\d"):
        solve(circuit)


def test_a_netlist_of_markers_alone_has_no_geometry():
    with pytest.raises(LayoutError, match="nothing to lay out"):
        solve(parse_netlist([('gnd', 'G1', ('0',), None)]))


def test_more_than_two_pins_is_still_refused_by_name():
    circuit = parse_netlist([('switch', 'S1', ('1', '2', '3'), None),
                             ('R', 'R1', ('1', '0'), None)])
    with pytest.raises(TopologyError, match="S1"):
        solve(circuit)


# --- the engine is vendored, not reached for ----------------------------------

def test_nothing_reaches_outside_the_package_for_the_engine():
    """The sibling project was restructured once and broke every drawing here.
    The copy under _engine is what stops that recurring, so reaching out again
    -- by env var, by its package name, or by loading a file by path -- is the
    regression to fail on. Prose naming where the copy came from is fine and is
    why this looks for mechanisms rather than for the words."""
    root = Path(__file__).resolve().parent.parent / "circuit_diagram"
    for path in root.rglob("*.py"):
        if "_engine" in path.parts:
            continue                       # vendored; not ours to constrain
        text = path.read_text(encoding="utf-8")
        for banned in ("CIRCUIT_DIAGRAM_NETWORK", "import circuitdraw",
                       "from circuitdraw", "spec_from_file_location"):
            assert banned not in text, f"{path.name} reaches out: {banned}"


def test_a_hand_written_placement_never_runs_the_engine(monkeypatch):
    """Rendering what you wrote must not depend on the layout engine at all."""
    import circuit_diagram.network_layout as mod

    def refuse(*a, **k):
        raise AssertionError("the engine ran for a complete placement")

    monkeypatch.setattr(mod, "solve", refuse)
    module = sample_circuits.get("jpa")
    figure = Diagram(module.netlist, module.placement)
    assert not figure.auto and not figure.problems()


# --- the shapes the new engine can draw ---------------------------------------

def _rows(placed):
    return sorted({round(p.start.y, 6) for p in placed.values()}
                  | {round(p.end.y, 6) for p in placed.values()})


def test_a_ladder_comes_out_flat():
    """The whole point of the contraction pass: a series chain lies along one
    row with its shunts hanging off it, instead of climbing a staircase."""
    netlist = ([('R', f'S{k}', (str(k), str(k + 1)), None) for k in range(1, 6)]
               + [('R', f'P{k}', (str(k), '0'), None) for k in range(1, 7)])
    circuit, placed = _placed(netlist)
    assert _rows(placed) == [0.0, 3.0], "a flat ladder uses exactly two rows"
    flat = {n for n, p in placed.items()
            if p.start.y == p.end.y and not p.virtual}
    assert flat == {f'S{k}' for k in range(1, 6)}, "every series part is horizontal"


def test_a_grid_network_draws_as_a_grid():
    netlist = []
    for r in range(3):
        for c in range(3):
            if c < 2:
                netlist.append(('R', f'H{r}{c}', (f'n{r}{c}', f'n{r}{c+1}'), None))
            if r < 2:
                netlist.append(('R', f'V{r}{c}', (f'n{r}{c}', f'n{r+1}{c}'), None))
    _circuit, placed = _placed(netlist)
    assert len(_rows(placed)) == 3, "three rows of nodes, three rows in the figure"


def test_a_bent_bar_never_becomes_a_diagonal(quick):
    """A node's region can be an L now. Every emitted segment must still be
    axis-aligned -- the art has no diagonals."""
    rng = random.Random(11)
    for _ in range(60):
        n = rng.randint(3, 8)
        pairs = [(str(i), str(rng.randrange(i))) for i in range(1, n)]
        for _ in range(rng.randint(0, n)):
            a, b = rng.sample(range(n), 2)
            pairs.append((str(a), str(b)))
        circuit = parse_netlist(_netlist(pairs))
        try:
            placed = parse_placement(solve(circuit), circuit)
        except (PlanarityError, LayoutError):
            continue
        for name, p in placed.items():
            assert p.start.x == p.end.x or p.start.y == p.end.y, f"{name} is diagonal"


# --- pinned sources and ladders (the K4 regression) -------------------------

@pytest.mark.parametrize("build", ["wheatstone", "lattice"])
def test_a_k4_with_its_source_pinned_left_is_still_a_ladder(build):
    """Both are K4 with a single source, so the source is pinned to the left.
    The engine used to offer only maximal flattenings, none of which could keep
    the source on the left, and fell back to a 9x9 drawing with nothing flat.
    A single-path cover satisfies the pin and is a ladder."""
    netlist = getattr(__import__("figures.topologies", fromlist=[build]), build)()
    circuit, placed = _placed(netlist)
    source = next(c for c in circuit.components.values() if c.type.name == 'V')
    s = placed[source.name]
    xs = [v for p in placed.values() for v in (p.start.x, p.end.x)]
    ys = [v for p in placed.values() for v in (p.start.y, p.end.y)]
    assert s.start.x == s.end.x == min(xs), "source vertical on the left edge"
    flat = [n for n, p in placed.items()
            if n in circuit.components and p.start.y == p.end.y]
    assert flat, "at least one component lies flat: a ladder, not a staircase"
    assert max(xs) - min(xs) <= 6 and max(ys) - min(ys) <= 6


# --- regions of any shape (the compact search) --------------------------------

def test_a_region_becomes_the_wires_it_is_made_of():
    """The compact search makes a net any connected shape, and lists its points
    as a walk that comes back on itself. Each straight stretch is one wire."""
    from circuit_diagram.network_layout import _region_runs
    assert _region_runs([(0, 0)]) == []
    assert _region_runs([(0, 0), (1, 0), (2, 0)]) == [((0, 0), (2, 0))]
    assert _region_runs([(2, 0), (2, 1), (3, 1)]) == [((2, 1), (3, 1)),
                                                      ((2, 0), (2, 1))]
    # A T, walked out along the bar and back to go down the stem.
    tee = [(0, 0), (1, 0), (2, 0), (1, 0), (1, 1), (1, 2)]
    assert _region_runs(tee) == [((0, 0), (2, 0)), ((1, 0), (1, 2))]
    # A cross: wires that only cross are not joined, so the upright one is cut
    # where the flat one passes through.
    cross = [(0, 1), (1, 1), (2, 1), (1, 1), (1, 0), (1, 1), (1, 2)]
    assert _region_runs(cross) == [((0, 1), (2, 1)), ((1, 0), (1, 1)),
                                   ((1, 1), (1, 2))]


def test_an_irregular_circuit_is_drawn_smaller_and_still_right():
    """Seven nets and ten parts with no pattern to them: the construction's
    drawing is 7 x 3, and the compact search fits it in 5 x 3."""
    pairs = [(1, 6), (1, 6), (0, 6), (1, 5), (3, 5), (3, 5), (4, 6), (2, 4),
             (3, 6), (3, 6)]
    circuit = parse_netlist(_netlist([(f'n{u}', f'n{v}') for u, v in pairs]))
    placed = parse_placement(solve(circuit), circuit)
    assert not problems(circuit, placed)
    xs = [v for p in placed.values() for v in (p.start.x, p.end.x)]
    ys = [v for p in placed.values() for v in (p.start.y, p.end.y)]
    assert (max(xs) - min(xs) + 3) * (max(ys) - min(ys) + 3) <= 15 * 9
    for name, p in placed.items():
        assert p.start.x == p.end.x or p.start.y == p.end.y, name


def test_parts_in_parallel_stay_side_by_side():
    netlist = [('V', 'V1', ('a', 'b'), None)] + [
        ('R', f'R{k}', ('a', 'b'), None) for k in range(4)]
    _circuit, placed = _placed(netlist)
    assert _rows(placed) == [0.0, 3.0]
    assert all(p.start.x == p.end.x for n, p in placed.items() if n[0] in 'VR')


# --- what a smaller figure is worth -----------------------------------------

BANK = [('V', 'V1', ('a', 'b'), None)] + [
    ('R', f'R{k}', ('a', 'b'), None) for k in range(8)]


def _cells(figure):
    xs = [v for p in figure.placements.values() for v in (p.start.x, p.end.x)]
    ys = [v for p in figure.placements.values() for v in (p.start.y, p.end.y)]
    return (max(xs) - min(xs)) / 3 + 1, (max(ys) - min(ys)) / 3 + 1


def test_prefer_says_what_a_smaller_figure_is_worth():
    """Four parts in parallel are a row of five. The default keeps the row;
    `compact` folds it, which is smaller."""
    bank = BANK[:5]
    balanced, compact = (Diagram(bank, prefer=p)
                         for p in ("balanced", "compact"))
    for figure in (balanced, compact):
        assert figure.problems() == []
    assert _cells(balanced) == (5, 2)
    area = lambda f: _cells(f)[0] * _cells(f)[1]
    assert area(compact) < area(balanced)
    assert Diagram(bank).svg() == balanced.svg()


def test_the_engine_s_shape_preference_is_not_offered():
    with pytest.raises(ValueError, match="'balanced', 'compact'"):
        Diagram(BANK, prefer="shape")


def test_prefer_is_checked_even_where_it_is_not_used():
    with pytest.raises(ValueError, match="'balanced', 'compact'"):
        Diagram(BANK, prefer="tidy")
    placed = {'V1': '(0,0)-(0,3)', **{f'R{k}': f'({3 * k + 3},0)-({3 * k + 3},3)'
                                      for k in range(8)}}
    with pytest.raises(ValueError, match="prefer"):
        Diagram(BANK, placed, prefer="tidy")
    assert Diagram(BANK, placed, prefer="compact").problems() == []
