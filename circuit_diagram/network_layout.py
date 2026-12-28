"""Automatic placement from a netlist alone.

The layout engine is a verbatim copy of the ``circuitdraw`` package from the
separate project ``circuit-diagram-network``, vendored at :mod:`._engine` --
see the README there. That project solves the problem this one only needs the
answer to: given a planar topology, produce a crossing-free orthogonal drawing,
always. The guarantee is unconditional -- every planar topology draws -- because
it carries the pieces this package never had: biconnectivity augmentation,
compaction, a search over embeddings, outer faces and pole pairs, and a
contraction pass that lets a component be drawn *horizontally*.

Its model is already ours. A topology *node* is a connected region of grid
points and a *component* is the one grid edge where two regions touch, which is
exactly "a net is a rail, a component hangs between two rails". So what happens
here is a transcription, not a translation:

    a node's bar          -> that net's wires, one per straight run
    a component's edge    -> the component's segment
    the rest of its path  -> the lead wires either side of it
    the bottom pin        -> the ground convention
    the left/right pins   -> the port convention

The construction's drawing is then squeezed by the engine's compact search,
which keeps it unless it finds a smaller one. There a net may be any connected
shape - an L, a T - so :func:`_region_runs` turns a region into wires, and a
component may be asked for by name to stand on a border.

**The engine is never modified**, and ``octilinear`` is never called, so no
segment in a figure is ever diagonal.

This runs when a caller gives *no* placement at all. A partial placement still
goes to :mod:`circuit_diagram.autoplace`, which reads pinned components as
relations; a complete one is honoured as written. See ``docs/placement.md``.
"""
from __future__ import annotations

from dataclasses import dataclass

from ._engine import (Constraints, build_compact_layout,
                      check_planar_topology, set_search_level,
                      verify_drawing)
from .autoplace import GND_STUB, PITCH, LayoutError
from .model import Circuit
from .place import ends, fresh
from .topology import NetGraph, PlanarityError, net_graph

#: The engine's search budget: ``fast`` / ``balanced`` / ``thorough``. Fixed here
#: rather than exposed, for the reason ``corner_radius`` is fixed -- how hard
#: the layout looks for a tight drawing is the figure's craft, not a caller's
#: parameter. The budget is a *count*, never a clock, so one netlist always
#: draws one figure.
SEARCH = "balanced"

#: How many cyclic rotations of the component order to try when a convention
#: comes out unsatisfied. The engine's constraints pin *nets*, but a convention
#: like "the port on the left" is about a *component*, and which component of a
#: pinned net reaches the border follows the order they are handed in. Rotating
#: is the cheapest lever, and it needs no change to the engine. Only paid for
#: when the first attempt leaves something unmet.
ROTATIONS = 8

_TUNED = False


class _Edge:
    """Their ``TopoEdge`` shape: ``id`` indexes back into our own edge list."""

    __slots__ = ("id", "u", "v")

    def __init__(self, ident: int, u: int, v: int) -> None:
        self.id, self.u, self.v = ident, u, v


# --- the circuit, as a topology they accept ---------------------------------

def _tune() -> None:
    """Set the engine's search level, once.

    ``set_search_level`` rebinds globals inside the engine, so it is a process-
    wide setting rather than a per-call argument -- which is why this is done
    here rather than threaded through ``solve``.
    """
    global _TUNED
    if not _TUNED:
        set_search_level(SEARCH)
        _TUNED = True


def _topology(graph: NetGraph) -> tuple[list[str], dict[str, int]]:
    """Net names in netlist order, and the index each takes."""
    nets = list(graph.vertices)
    return nets, {net: i for i, net in enumerate(nets)}


def refuse_self_loops(graph: NetGraph) -> None:
    """A component with both pins on one net is a short across nothing.

    Caught here because their layout does not check for it and fails deep
    inside with an unpackable value instead.
    """
    looped = [name for name, u, v in graph.edges if u == v]
    if looped:
        raise LayoutError(
            f"{', '.join(sorted(looped))}: both pins are on the same net, so "
            f"the component shorts itself out and has nowhere to be drawn. Fix "
            f"the netlist, or place it yourself."
        )


def _check_planar(circuit: Circuit, graph: NetGraph,
                  nets: list[str], edges: list[_Edge]) -> None:
    """The engine's Boyer-Myrvold gate, certificate named in our terms."""
    planar, cert = check_planar_topology(len(nets), edges)
    if planar:
        return
    pairs = {frozenset((nets[a], nets[b])) for a, b in cert}
    blame = sorted(name for name, u, v in graph.edges
                   if frozenset((u, v)) in pairs)
    raise PlanarityError(
        f"this circuit cannot be drawn without a crossing, and crossings are "
        f"not implemented. The tangle is among: {', '.join(blame)}. Place it "
        f"yourself, or redraw it with one of those components moved."
    )


# --- conventions ------------------------------------------------------------

def _ground(graph: NetGraph) -> str | None:
    """Which net belongs at the bottom, or ``None`` to leave it to the layout.

    A ``gnd`` symbol says so outright; failing that the usual reference names.
    Unlike :mod:`circuit_diagram.autoplace` there is no "busiest net" fallback:
    a circuit with no ground has no bottom row worth forcing, and leaving it
    free lets the layout pick a tighter drawing.

    Only a real ground counts. Other one-pin markers -- a labelled tap -- hang
    off a net without saying anything about which way up the figure goes.
    """
    marked = sorted(net for _, net in graph.grounds)
    if marked:
        return marked[0]
    named = [n for n in graph.vertices if n in ("0", "gnd", "GND")]
    return named[0] if named else None


def _bordered(circuit: Circuit) -> list[str]:
    """Which components want the left and right borders, and why.

    Ports first: they are the circuit's external interface, so a single port
    goes left, two go left and right, and more spread first-to-last. A single
    independent source takes the left only when no port is competing for it --
    at most two nets may be pinned per side, and one component's two nets fill
    a side exactly.
    """
    ports = circuit.behaving("port")
    if ports:
        if len(ports) == 1:
            return [ports[0].name]
        return [ports[0].name, ports[-1].name]
    sources = circuit.behaving("source")
    return [sources[0].name] if len(sources) == 1 else []


def _constraints(circuit: Circuit, graph: NetGraph,
                 index: dict[str, int], hold: dict[str, str] | None = None):
    """The engine's ``Constraints``, and which component each border is for.

    ``hold`` asks for a component at the ``"left"`` or ``"right"`` border --
    a coil that faces its partner in the next circuit -- and is given a side
    only where the circuit's own conventions leave it free.
    """
    ends = {name: (u, v) for name, u, v in graph.edges}
    ground = _ground(graph)
    names = [n for n in _bordered(circuit) if n in ends]
    wanted = dict(zip(("left", "right"), names))
    for side, name in (hold or {}).items():
        if name in ends and name not in wanted.values():
            wanted.setdefault(side, name)

    def pins(side):
        if side not in wanted:
            return ()
        u, v = ends[wanted[side]]
        return (index[u], index[v])

    cons = Constraints(
        bottom=index[ground] if ground is not None else None,
        left=pins("left"), right=pins("right"))
    return cons, wanted


def _unmet(wanted: dict[str, str], columns: dict[str, int], grid) -> int:
    """How far a drawing is from the border conventions. Zero is ideal.

    Their constraints pin *nets*, and a pinned net only guarantees that *some*
    component of it reaches the border -- so whether the port itself got there
    is measured here, after the fact, rather than assumed.
    """
    missed = 0
    if "left" in wanted and columns.get(wanted["left"]) != 0:
        missed += 1
    if "right" in wanted and columns.get(wanted["right"]) != grid.width - 1:
        missed += 1
    return missed


# --- their drawing, as our placement ----------------------------------------

def _prefix(circuit: Circuit) -> str:
    """A wire-name prefix no component has taken.

    ``place`` reads any name absent from the netlist as a wire, so a component
    actually called ``W_0`` would otherwise swallow a generated one.
    """
    prefix = "W_"
    while any(name.startswith(prefix) for name in circuit.components):
        prefix += "_"
    return prefix


def _placement(circuit: Circuit, graph: NetGraph, nets: list[str],
               order: list[int], blobs, routed, grid) -> dict[str, str]:
    """Transcribe one of their drawings into a placement mapping."""
    index = {net: i for i, net in enumerate(nets)}
    out: dict[str, str] = {}
    wire = _prefix(circuit)
    taps = {c.name for c in circuit.components.values()
            if c.type.behaviour == "tap"}

    def add(name: str, value: str) -> None:
        """Keep a wire: nets and components may share names, so may these."""
        out[fresh(name, out)] = value

    def seg(a, b) -> str:
        return (f"({a[0] * PITCH:g},{a[1] * PITCH:g})-"
                f"({b[0] * PITCH:g},{b[1] * PITCH:g})")

    # Where a wire meets each net, and every grid segment drawn -- both needed
    # to hang a ground symbol from a real junction without running it over a
    # wire. See _spot.
    attached: dict[str, set[tuple[int, int]]] = {net: set() for net in nets}
    drawn: list[tuple[tuple[int, int], tuple[int, int]]] = []

    for edge in routed:
        name, u, v = graph.edges[order[edge.id]]
        a, b = edge.component_edge
        path = edge.path
        # The path runs from u's region to v's region and the component sits on
        # one segment *along* it -- not necessarily touching either bar. So the
        # end nearer the start of the path is u's. Ordering by row instead is
        # wrong whenever the component has a lead, and silently mislabels which
        # pin is which.
        near, far = (a, b) if path.index(a) < path.index(b) else (b, a)
        ends = {nets[edge.u]: near, nets[edge.v]: far}
        first, second = [n for n in circuit.components[name].nodes
                         if n is not None]
        out[name] = seg(ends[first], ends[second])

        for i in range(len(path) - 1):
            p, q = path[i], path[i + 1]
            drawn.append((p, q))
            if {p, q} != {a, b}:
                add(f"{wire}{name}_{i}", seg(p, q))
        attached[nets[edge.u]].add(tuple(path[0]))
        attached[nets[edge.v]].add(tuple(path[-1]))

    for node, blob in blobs.items():
        for i, (a, b) in enumerate(_region_runs(blob.points)):
            drawn.append((a, b))
            add(f"{wire}net{nets[node]}_{i}", seg(a, b))

    centre = (grid.width - 1) / 2.0
    taken: set = set()
    for name, net in graph.pendants:
        if circuit.components[name].type.art is not None:
            dx, dy = circuit.components[name].type.hang
            way = ((dx > 0) - (dx < 0), (dy > 0) - (dy < 0))
            (x, y), lead = _spot(name, blobs[index[net]].points, attached[net],
                                 drawn, centre, way, taken)
            if lead is not None:
                add(f"{wire}{name}_side", seg(lead, (x, y)))
            out[name] = f"({x * PITCH:g},{y * PITCH:g})"
            continue
        # Ours always find a place: at worst a tap marks the net where wires
        # meet, and a ground hangs over the lead below it.
        spot = _spot(name, blobs[index[net]].points, attached[net], drawn,
                     centre, (0, 1), taken, must=False)
        if spot is None and name in taps:
            x, y = min(attached[net] or blobs[index[net]].points,
                       key=lambda p: ((p, "at") in taken, -p[1],
                                      abs(p[0] - centre), -p[0]))
            taken.add(((x, y), "at"))
            out[name] = f"({x * PITCH:g},{y * PITCH:g})"
            continue
        if spot is None:
            # Something on every other side: up is the one way left.
            above = _spot(name, blobs[index[net]].points, attached[net], drawn,
                          centre, (0, -1), taken, must=False)
            if above is not None:
                top, lead = above
                if lead is not None:
                    add(f"{wire}{name}_side", seg(lead, top))
                out[name] = seg(top, (top[0], top[1] - GND_STUB / PITCH))
                continue
            top = max(attached[net] or blobs[index[net]].points,
                      key=lambda p: (p[1], -abs(p[0] - centre), p[0]))
        else:
            top, lead = spot
            if lead is not None:
                add(f"{wire}{name}_side", seg(lead, top))
        drop = (top[0], top[1] + GND_STUB / PITCH)
        if name in taps:
            # A tap is a point: the same drop a ground takes, as a wire, with
            # the tap at its end.
            add(f"{wire}{name}_lead", seg(top, drop))
            out[name] = f"({drop[0] * PITCH:g},{drop[1] * PITCH:g})"
        else:
            out[name] = seg(top, drop)

    return out


def _region_runs(points: list[tuple[int, int]]):
    """A node's region as the straight wires it is made of.

    The engine lists a region's points as a walk: each next to the one before.
    A bar is a single run. A region may also be an L, a T or a comb -- the
    compact search makes any connected shape -- and then the walk turns, and
    comes back through points it has passed. So the walk's steps are taken as a
    set of unit edges, and those are joined into the longest straight wires:
    every flat run whole, and every upright run cut where a flat one passes
    through it. A wire that only *crosses* another is not joined to it, so one
    of the two has to end there.
    """
    steps = {(min(p, q), max(p, q)) for p, q in zip(points, points[1:]) if p != q}
    flat = sorted((p, q) for p, q in steps if p[1] == q[1])
    upright = sorted(((p[1], p[0]), (q[1], q[0])) for p, q in steps
                     if p[0] == q[0])

    def joined(pieces, cut=()):
        runs = []
        for a, b in pieces:                     # sorted: a run's pieces follow on
            if runs and runs[-1][1] == a and a not in cut:
                runs[-1][1] = b
            else:
                runs.append([a, b])
        return runs

    across = joined(sorted(flat, key=lambda s: (s[0][1], s[0][0])))
    inside = {(x, a[1]) for a, b in across for x in range(a[0] + 1, b[0])}
    # Upright pieces are sorted by column then row, as (row, column) pairs
    # swapped, so that the same joining works on them.
    down = joined(sorted(upright, key=lambda s: (s[0][1], s[0][0])),
                  cut={(y, x) for x, y in inside})
    return ([(tuple(a), tuple(b)) for a, b in across]
            + [((a[1], a[0]), (b[1], b[0])) for a, b in down])


def _leaves(point, drawn, way) -> bool:
    """Does any drawn segment run from ``point``, or through it, that way?"""
    x, y = point
    ux, uy = way
    for a, b in drawn:
        for (x1, y1), (x2, y2) in ((a, b), (b, a)):
            along = (x2 - x) * ux + (y2 - y) * uy
            start = (x1 - x) * ux + (y1 - y) * uy
            if (along > 0 and start <= 0
                    and (x2 - x) * uy == (y2 - y) * ux
                    and (x1 - x) * uy == (y1 - y) * ux):
                return True
    return False


def _spot(name: str, points, junctions, drawn, centre: float, way, taken,
          must: bool = True):
    """Where a one-pin symbol goes, facing ``way``: down for a ground or a tap.

    A place where wires meet the net and nothing already runs that way: the
    furthest that way -- a ground belongs at the bottom -- and of those the
    nearest the centre of the *whole* figure, a tie going right. A bare stretch
    of the net's wire comes second, midway along it, because a symbol there
    reads as a stray wire; and failing that, a short lead to one side.

    Returns the spot, and the point its lead starts from if it has one. With
    nowhere left it raises, or returns ``None`` if it need not find one.
    """
    ux, uy = way
    bare = {((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
            for a, b in zip(points, points[1:])
            if (b[0] - a[0]) * ux + (b[1] - a[1]) * uy == 0}
    for spots in (junctions or set(points), bare):
        free = [p for p in spots
                if (p, way) not in taken and not _leaves(p, drawn, way)]
        if free:
            spot = min(free, key=lambda p: (-(p[0] * ux + p[1] * uy),
                                            abs(p[0] - centre), -p[0], p[1]))
            taken.add((spot, way))
            return spot, None
    for aside in ((-uy, -ux), (uy, ux)):
        for x, y in sorted(set(points)):
            spot = (x + aside[0] / 2.0, y + aside[1] / 2.0)
            if (spot, way) not in taken and not _leaves((x, y), drawn, aside):
                taken.add((spot, way))
                return spot, (x, y)
    if not must:
        return None
    raise LayoutError(
        f"{name} has nowhere to go: every place on its net already has "
        f"something running the way it faces. Place the circuit by hand.")


# --- the front door ---------------------------------------------------------

@dataclass
class _Drawn:
    """One finished layout, and the inputs needed to check it.

    ``solve`` returns only the placement, but the engine ships an independent
    verifier that works on its own output, and it can only be trusted on the
    drawing that was actually used -- not on a fresh one built with the same
    topology, which the rotation search may well have rejected. So the pieces
    are kept together and :func:`verified` hands them to it.
    """

    placement: dict[str, str]
    nodes: int
    edges: list
    grid: object
    blobs: dict
    routed: list


def _draw(circuit: Circuit,
          hold: dict[str, str] | None = None) -> _Drawn:
    """The layout, chosen and transcribed. See :func:`solve`.

    ``hold`` names a component to stand at the left or the right border,
    where nothing else has a claim on it.
    """
    graph = net_graph(circuit)          # also refuses anything over two pins
    refuse_self_loops(graph)
    if not graph.edges:
        raise LayoutError(
            "nothing to lay out: no component in this netlist joins two nets. "
            "Automatic placement arranges components between nets, so a "
            "netlist of markers alone has no geometry to solve."
        )

    _tune()
    nets, index = _topology(graph)
    base = [_Edge(i, index[u], index[v])
            for i, (_, u, v) in enumerate(graph.edges)]
    _check_planar(circuit, graph, nets, base)

    cons, wanted = _constraints(circuit, graph, index, hold)

    # One layout is usually the answer. Rotating the component order only buys
    # anything when a border convention came out unmet, so it is only paid for
    # then -- and the rotation is deterministic, so a netlist still draws one
    # figure. See ROTATIONS.
    best = None
    for turn in range(min(len(base), ROTATIONS)):
        order = list(range(turn, len(base))) + list(range(turn))
        edges = [_Edge(i, base[j].u, base[j].v) for i, j in enumerate(order)]
        # The engine pins nets, and a border wants a *component*: the port
        # itself, upright at the edge. The compact search can be asked for
        # exactly that.
        at = {graph.edges[j][0]: i for i, j in enumerate(order)}
        border = {side: [at[name]] for side, name in wanted.items()}
        grid, blobs, routed, report = build_compact_layout(
            len(nets), edges, cons, border)
        columns = {graph.edges[order[e.id]][0]: e.component_edge[0][0]
                   for e in routed}
        score = (_unmet(wanted, columns, grid) + len(report.get("warnings", ())),
                 grid.width * grid.height)
        if best is None or score < best[0]:
            best = (score, order, edges, grid, blobs, routed)
        if score[0] == 0:
            break

    _score, order, edges, grid, blobs, routed = best
    return _Drawn(
        placement=_placement(circuit, graph, nets, order, blobs, routed, grid),
        nodes=len(nets), edges=edges, grid=grid, blobs=blobs, routed=routed)


def solve_asked(circuit: Circuit, placement: dict
                ) -> dict[str, str] | None:
    """A drawing in which single components stand as ``placement`` asks, or
    ``None``. See :mod:`circuit_diagram.partial` for what that means.

    The engine's search is asked for it together with the usual conventions,
    and then with fewer of them: the ports or the source at the borders are
    given up first, then the way along the page a flat part runs, and last the
    ground along the bottom.
    """
    from . import partial

    graph = net_graph(circuit)
    refuse_self_loops(graph)
    if not graph.edges:
        return None
    _tune()
    nets, index = _topology(graph)
    edges = [_Edge(i, index[u], index[v])
             for i, (_, u, v) in enumerate(graph.edges)]
    _check_planar(circuit, graph, nets, edges)
    number = {name: i for i, (name, _u, _v) in enumerate(graph.edges)}
    order = list(range(len(edges)))
    ground = _ground(graph)
    sides = partial.words(placement)

    usual = dict(zip(("left", "right"),
                     (n for n in _bordered(circuit)
                      if n in number and n not in placement)))
    usual = {s: n for s, n in usual.items() if s not in sides} | sides
    tries = [(True, usual, True), (True, sides, True), (True, sides, False),
             (False, sides, True), (False, sides, False)]
    done = set()
    set_search_level("fast")
    try:
        for grounded, border, along in tries:
            asks = partial.engine_asks(circuit, placement, graph.edges, index,
                                       along)
            what = (grounded and ground is not None, tuple(sorted(border.items())),
                    tuple((a.edge, a.first) for a in asks))
            if what in done:
                continue
            done.add(what)
            held = {s: (edges[number[n]].u, edges[number[n]].v)
                    for s, n in border.items()}
            cons = Constraints(
                bottom=index[ground] if what[0] else None,
                left=held.get("left", ()), right=held.get("right", ()))
            grid, blobs, routed, report = build_compact_layout(
                len(nets), edges, cons,
                {s: [number[n]] for s, n in border.items()}, asks=asks)
            if report.get("unasked") or report.get("warnings"):
                continue
            columns = {graph.edges[e.id][0]: e.component_edge[0][0]
                       for e in routed}
            if any(columns[n] != (0 if s == "left" else grid.width - 1)
                   for s, n in sides.items()):
                continue
            try:
                return _placement(circuit, graph, nets, order, blobs, routed,
                                  grid)
            except LayoutError:
                continue
    finally:
        set_search_level(SEARCH)
    return None


def verified(circuit: Circuit) -> tuple[dict[str, str], list[str]]:
    """``(placement, problems)`` -- the drawing, and the engine's own verdict.

    ``verify_drawing`` re-derives the model's rules from its definition rather
    than calling the layout's own checker, so it is evidence in a way a
    self-check is not. Kept out of :func:`solve` because it is a second full
    pass over the drawing and the drawing is already guaranteed; the tests run
    it over the whole corpus, where it is worth the time.
    """
    drawn = _draw(circuit)
    return drawn.placement, verify_drawing(
        drawn.nodes, drawn.edges, drawn.grid, drawn.blobs, drawn.routed)


#: Gap between two separately drawn circuits, in grid units: one cell.
FIGURE_GAP = PITCH

#: The gap instead, where two coupled coils face each other across it: close
#: enough that they read as a pair, as the book sets them.
COUPLED_GAP = 1.0


def pieces(circuit: Circuit) -> list[list[str]]:
    """The circuit's separate circuits, each as a list of component names.

    Two components belong together when they share a net. A *ground* net is the
    exception: several ``gnd`` symbols on one net is how a figure says "two
    circuits, one reference", so a net that only holds them together is cut --
    one ``gnd`` to each piece, in netlist order. It is cut only if every piece
    then has a symbol of its own on every net it lost.
    """
    if circuit.behaving("supply") or len(circuit.behaving("ground")) > 1:
        apart = _apart_at_marks(circuit)
        if apart is not None:
            return apart
    parts = [c for c in circuit.placeable if c.type.behaviour != "ground"]
    grounds = circuit.behaving("ground")

    def group() -> list[list[str]]:
        """``parts`` grouped by shared nets."""
        root = {c.name: c.name for c in parts}

        def find(a):
            while root[a] != a:
                root[a] = root[root[a]]
                a = root[a]
            return a

        by_net: dict[str, list[str]] = {}
        for comp in parts:
            for net in comp.nodes:
                if net is not None:
                    by_net.setdefault(net, []).append(comp.name)
        for names in by_net.values():
            for other in names[1:]:
                root[find(other)] = find(names[0])
        out: dict[str, list[str]] = {}
        for comp in parts:
            out.setdefault(find(comp.name), []).append(comp.name)
        order = {c.name: i for i, c in enumerate(parts)}
        return sorted(out.values(), key=lambda names: min(order[n] for n in names))

    def nets_of(names: list[str]) -> set[str]:
        chosen = set(names)
        return {n for c in parts if c.name in chosen
                for n in c.nodes if n is not None}

    def attach(pieces: list[list[str]]) -> list[list[str]] | None:
        """Give every ground to the one piece that shares its net."""
        out = [list(names) for names in pieces]
        nets = [nets_of(names) for names in pieces]
        for ground in grounds:
            home = [i for i, ns in enumerate(nets)
                    if any(n in ns for n in ground.nodes if n is not None)]
            if len(home) != 1:
                return None             # shared by several pieces, or nowhere
            out[home[0]].append(ground.name)
        return out

    whole = group()
    settled = attach(whole)
    return settled if settled is not None else whole


def _apart_at_marks(circuit: Circuit) -> list[list[str]] | None:
    """The circuits a netlist with supply symbols falls into, or ``None``.

    A supply is a mark like a ground: several on one net say it is one net with
    no wire between. So every marked net is cut, and if that leaves separate
    circuits with exactly one mark for each of them on every net they share,
    that is what the figure shows.
    """
    marks = circuit.behaving("ground", "supply")
    marked = {n for c in marks for n in c.nodes if n is not None}
    parts = [c for c in circuit.placeable if c not in marks]
    pieces: list[tuple[list[str], set[str]]] = []       # names, nets inside
    for comp in parts:
        nets = {n for n in comp.nodes if n is not None} - marked
        joined = [p for p in pieces if p[1] & nets]
        merged = ([n for p in joined for n in p[0]] + [comp.name],
                  set().union(nets, *(p[1] for p in joined)))
        pieces = [p for p in pieces if p not in joined] + [merged]
    if len(pieces) < 2:
        return None
    order = {c.name: i for i, c in enumerate(circuit.placeable)}
    out = sorted((sorted(names, key=order.get) for names, _ in pieces),
                 key=lambda names: order[names[0]])
    for net in marked:
        here = [names for names in out
                if any(net in circuit[n].nodes for n in names)]
        on = [c.name for c in marks if net in c.nodes]
        if len(here) == 1:
            here[0].extend(on)
        elif len(here) == len(on):
            for names, name in zip(here, on):
                names.append(name)
        else:
            return None
    return out


def _sub_circuit(circuit: Circuit, names: list[str]) -> Circuit:
    from .model import parse_netlist
    chosen = set(names)
    return parse_netlist([[c.type.name, c.name, list(c.nodes), c.label]
                          for c in circuit.components.values()
                          if c.name in chosen], circuit.types)


def _shift(placement: dict[str, str], dx: float, tag: str,
           components: set[str]) -> tuple[dict[str, str], float]:
    """A solved placement moved right by ``dx``; also its right-hand edge.

    Generated wire names carry their net's name, and two circuits may well use
    the same net names, so anything that is not a component is tagged.
    """
    import re

    out: dict[str, str] = {}
    right = dx
    for name, text in placement.items():
        def move(m):
            nonlocal right
            x = float(m.group(1)) + dx
            right = max(right, x)
            return f"({x:g},{m.group(2)})"

        out[name if name in components else f"{name}{tag}"] = re.sub(
            r"\(([-\d.]+),([-\d.]+)\)", move, text)
    return out, right


def _turned(placement: dict[str, str], across: bool, over: bool
            ) -> dict[str, str]:
    """A solved placement mirrored left for right, top for bottom, or both,
    within the space it already takes."""
    import re

    pattern = r"\(([-\d.]+),([-\d.]+)\)"
    points = [(float(x), float(y)) for text in placement.values()
              for x, y in re.findall(pattern, text)]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    wide, tall = min(xs) + max(xs), min(ys) + max(ys)

    def move(m):
        x, y = float(m.group(1)), float(m.group(2))
        return (f"({wide - x if across else x:g},"
                f"{tall - y if over else y:g})")

    return {name: re.sub(pattern, move, text)
            for name, text in placement.items()}


def _plus_up(circuit: Circuit, placement: dict[str, str]) -> dict[str, str]:
    """``placement``, top for bottom where that stands the first source the
    right way up. Only in a circuit with no ground, which nothing else holds:
    a ground says which way is down, and then the source follows it."""
    from .partial import may_mirror
    from .place import parse_segment

    sources = circuit.behaving("source")
    if (not sources or circuit.behaving("port", "grey port", "tap")
            or not may_mirror(circuit)
            or _ground(net_graph(circuit)) is not None):
        return placement
    a, b = parse_segment(placement[sources[0].name], sources[0].name)
    if a.x == b.x and a.y > b.y:
        return _turned(placement, False, True)
    return placement


def _coupled_to(circuit: Circuit, names: list[str], others: set[str]
                ) -> str | None:
    """The first coil among ``names`` that a ``K`` couples to one of ``others``."""
    for rel in circuit.relations:
        if rel.type.name == "K":
            for n, other in (rel.nodes, rel.nodes[::-1]):
                if n in names and other in others:
                    return n
    return None


def _facing_partner(circuit: Circuit, names: list[str], placement,
                    earlier: set[str]):
    """``placement`` turned so that a coil coupled to an earlier circuit stands
    at its left edge, first pin up; and whether one now does.

    Only what no convention holds in place is turned: a circuit with a source
    or a port keeps its left and right, and one with a ground its top and
    bottom.
    """
    from .place import parse_segment

    coils = [n for rel in circuit.relations if rel.type.name == "K"
             for n, other in (rel.nodes, rel.nodes[::-1])
             if n in names and other in earlier]
    if not coils:
        return placement, False
    kinds = {circuit[n].type.behaviour for n in names}
    nets = {net for n in names for net in circuit[n].nodes}
    sideways = not kinds & {"source", "port", "grey port"}
    if any(circuit[n].type.art and circuit[n].type.hang for n in names):
        return placement, False             # drawn to face one way only
    upside = "ground" not in kinds and not nets & {"0", "gnd", "GND"}

    def score(turn) -> tuple:
        a, b = parse_segment(_turned(placement, *turn)[coils[0]], coils[0])
        return (a.x + b.x, a.y > b.y, turn)

    turn = min(((across, over) for across in {False, sideways}
                for over in {False, upside}), key=score)
    if any(turn):
        placement = _turned(placement, *turn)
    a, b = parse_segment(placement[coils[0]], coils[0])
    return placement, a.x == b.x == 0.0


def _at_right_edge(circuit: Circuit, placement, right: float,
                   later: list[str]) -> bool:
    """Does a coil coupled to the ``later`` circuit stand at ``right``?"""
    from .place import parse_segment

    for rel in circuit.relations:
        if rel.type.name == "K":
            for n, other in (rel.nodes, rel.nodes[::-1]):
                if n in placement and other in later:
                    a, b = parse_segment(placement[n], n)
                    if a.x == b.x == right:
                        return True
    return False


def _as_placed(pieces: list[list[str]], placement: dict) -> list[list[str]]:
    """The circuits in the left-to-right order they were placed in, those with
    nothing placed staying where they are in the row."""
    def left(names) -> float:
        return min(p.x for n in names if n in placement
                   for p in ends(placement[n], n))

    held = [i for i, names in enumerate(pieces)
            if any(n in placement for n in names)]
    out = list(pieces)
    for i, names in zip(held, sorted((pieces[i] for i in held), key=left)):
        out[i] = names
    return out


def solve(circuit: Circuit, placement: dict | None = None
          ) -> dict[str, str]:
    """Place every component in ``circuit`` from its topology alone.

    Returns the mapping :func:`circuit_diagram.parse_placement` wants, with
    generated wires alongside the components. Every planar circuit succeeds;
    a non-planar one raises :class:`~circuit_diagram.topology.PlanarityError`
    naming the components involved.

    A netlist holding **several separate circuits** is laid out one circuit at
    a time, each with its own conventions, and the results are set side by side
    one cell apart -- so two circuits in one figure come out the way each would
    alone. The exception is a pair of **coupled coils** in neighbouring
    circuits: the second is turned to bring its coil to the near side where no
    convention forbids it, and the two are set closer when both coils face the
    gap.

    ``placement`` holds what a caller placed by hand in a figure of several
    circuits: a circuit with something in it is worked out around that, by
    :mod:`circuit_diagram.autoplace`, and is not turned.
    """
    from . import partial

    parts = pieces(circuit)
    placement = placement or {}
    if len(parts) < 2:
        return _plus_up(circuit, _draw(circuit).placement)
    if placement:
        parts = _as_placed(parts, placement)

    out: dict[str, str] = {}
    right = None
    for i, names in enumerate(parts):
        sub = _sub_circuit(circuit, names)
        given = {n: placement[n] for n in names if n in placement}
        if given:
            from .autoplace import solve as around
            drawn, facing = around(sub, given), False
            turned, faces = _facing_partner(circuit, names, drawn, set(out))
            if faces and not partial.missed(sub, given, turned)[0]:
                drawn, facing = turned, True
        else:
            # A coil coupled to a neighbouring circuit stands at the border
            # next to it, where the circuit's own conventions allow.
            hold = {}
            for side, others in (("left", set(out)),
                                 ("right", {n for later in parts[i + 1:]
                                            for n in later})):
                coil = _coupled_to(circuit, names, others)
                if coil is not None and coil not in hold.values():
                    hold[side] = coil
            drawn = _plus_up(sub, _draw(sub, hold).placement)
            drawn, facing = _facing_partner(circuit, names, drawn, set(out))
        if right is None:
            left = 0.0
        elif facing and _at_right_edge(circuit, out, right, names):
            left = right + COUPLED_GAP
        else:
            left = right + FIGURE_GAP
        # A short lead to a mark, or a circuit placed by hand, may reach out to
        # the left of where the figure starts.
        reach = min(p.x for n, text in drawn.items() for p in ends(text, n))
        moved, right = _shift(drawn, left - min(reach, 0.0), f"_c{i + 1}",
                              set(names))
        out.update(moved)
    return out
