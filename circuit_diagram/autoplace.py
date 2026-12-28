"""Find a placement for a circuit that has none.

The shape of a schematic is not arbitrary: nets are **rails** -- horizontal
lines -- and components are **branches** hanging between them. That is exactly a
*visibility representation* of a planar graph, which is why this builds one
(Tamassia-Tollis) rather than reaching for general orthogonal graph drawing. It
also has no degree limit, and one is needed: the test suite's ``ladder`` sample
(``tests/sample_circuits.py``) has a net with thirteen connections, where the
textbook orthogonal algorithms want four.

Four steps:

1. **Contract** chosen components into rails, *in the embedding*. A component
   inside a rail is drawn along it, horizontally -- which is what makes a ladder
   look like a ladder rather than a staircase. Everything else stays a vertical
   branch.
2. **st-number** the contracted graph from ground: an acyclic orientation with
   one source and one sink.
3. **Lay out**: a rail's ``y`` is its longest path from the source; a branch's
   ``x`` comes from the same argument on the *dual*. The dual is what stops a
   branch crossing a rail it does not touch, and is why a real embedding is
   needed rather than a guess at the ordering.
4. **Expand** the rails back into their nets and emit segments.

What comes back is an ordinary placement mapping, checked by ``validate`` like
any hand-written one.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product

from .model import Circuit
from .style import GROUND_STEM
from .topology import NetGraph, TopologyError, embed, net_graph

#: Grid units between adjacent rails, and between adjacent branches. Well over
#: ``style.BODY_LENGTH``, which ``place`` requires of every segment.
PITCH = 3.0

#: How far a ground symbol's stub hangs below its rail.
GND_STUB = GROUND_STEM


#: What a smaller figure is worth: the choices ``Diagram(prefer=...)`` takes.
#: The engine has a third, ``"shape"``, which this package does not offer.
PREFERENCES = ("balanced", "compact")


def check_preference(prefer: str) -> None:
    if prefer not in PREFERENCES:
        raise ValueError(f"prefer={prefer!r} must be one of "
                         f"{', '.join(map(repr, PREFERENCES))}")


class LayoutError(TopologyError):
    """The circuit is planar, but this layout cannot draw it yet."""


@dataclass
class Multi:
    """A multigraph with a rotation system, keyed by component name.

    ``topology`` works on the simple graph, because parallel components never
    change whether a circuit is planar. The layout needs them back: four
    components between the same two rails are four separate columns, and they
    are also what makes most contracted circuits 2-connected.
    """

    rot: dict[str, list[str]] = field(default_factory=dict)
    ends: dict[str, tuple[str, str]] = field(default_factory=dict)

    def other(self, edge: str, v: str) -> str:
        a, b = self.ends[edge]
        return b if a == v else a

    def faces(self) -> list[list[tuple[str, str]]]:
        """Faces as cycles of darts, a dart being ``(vertex, edge)``.

        Leaving ``v`` along the edge *preceding* the one arrived on: the same
        rule ``topology`` traces with, so the two cannot disagree.
        """
        out: list[list[tuple[str, str]]] = []
        seen: set[tuple[str, str]] = set()
        for v, ring in self.rot.items():
            for e in ring:
                if (v, e) in seen:
                    continue
                face, at, along = [], v, e
                while (at, along) not in seen:
                    seen.add((at, along))
                    face.append((at, along))
                    nxt = self.other(along, at)
                    ring2 = self.rot[nxt]
                    at, along = nxt, ring2[ring2.index(along) - 1]
                out.append(face)
        return out


def _multigraph(graph: NetGraph, simple_rot: dict[str, list[str]]) -> Multi:
    """Expand the simple rotation into one entry per component.

    Parallel components go next to their partner, and in *opposite* order at
    the two ends -- that is what keeps the embedding planar instead of braided.
    """
    between: dict[frozenset, list[str]] = {}
    for name, u, v in graph.edges:
        between.setdefault(frozenset((u, v)), []).append(name)

    m = Multi(ends={n: (u, v) for n, u, v in graph.edges})
    for net, ring in simple_rot.items():
        out: list[str] = []
        for nbr in ring:
            group = sorted(between[frozenset((net, nbr))])
            out.extend(group if net < nbr else list(reversed(group)))
        m.rot[net] = out
    return m


# --- reading a partial placement --------------------------------------------

@dataclass
class Pins:
    """What a partial placement asks for, as relations rather than coordinates.

    A pinned entry gives exact numbers, but the layout works in layers and
    columns, so the numbers are read for what they *constrain*: which way a
    component runs, which of its nets is the upper one, and how the pinned
    components sit left to right. Those survive being re-solved; the exact
    coordinates do not, and a pinned component may well move.
    """

    horizontal: set[str] = field(default_factory=set)
    vertical: set[str] = field(default_factory=set)
    #: ``(net, net)`` -- the first is drawn above the second.
    above: list[tuple[str, str]] = field(default_factory=list)
    #: ``(component, component)`` -- the first is drawn left of the second.
    left: list[tuple[str, str]] = field(default_factory=list)
    #: ``(component, component)`` -- the two share a column.
    same_x: list[tuple[str, str]] = field(default_factory=list)
    #: The net the pins put lowest, which should end up on the bottom rail
    #: unless the circuit has a ground they say nothing about.
    bottom: str | None = None
    #: The height of every net the pins mention: its lowest point, y downward.
    depth: dict[str, float] = field(default_factory=dict)

    def __bool__(self) -> bool:
        return bool(self.horizontal or self.vertical or self.above
                    or self.left or self.same_x or self.bottom)


def read_pins(circuit: Circuit, placement: dict) -> Pins:
    """Turn a partial placement into the relations the solver can act on."""
    from .place import PlacementError, ends, parse_segment

    pins = Pins()
    spans: dict[str, tuple[float, float, float, float]] = {}
    for name, text in placement.items():
        comp = circuit.components.get(name)
        if comp is None:
            raise LayoutError(
                f"{name!r} is not in the netlist, so it is a placement-only "
                f"wire. Automatic placement runs its own wires and cannot "
                f"honour a pinned one -- pin the components instead.")
        if comp.is_relation:
            raise PlacementError(
                f"{name}: a {comp.type.name} joins two components and has no "
                f"placement of its own")
        nets = [n for n in comp.nodes if n is not None]
        if len(nets) != 2:
            ends(text, name)      # a gnd stub or a tap point constrains nothing
            continue
        start, end = parse_segment(text, name)
        spans[name] = (start.x, start.y, end.x, end.y)
        for net, point in zip(nets, (start, end)):
            pins.depth[net] = max(point.y, pins.depth.get(net, point.y))

        if abs(end.y - start.y) >= abs(end.x - start.x):
            pins.vertical.add(name)
            # y grows downward, so the smaller y is the upper net.
            upper, lower = ((nets[0], nets[1]) if start.y < end.y
                            else (nets[1], nets[0]))
            pins.above.append((upper, lower))
        else:
            pins.horizontal.add(name)

    deepest = max(((max(v[1], v[3]), n) for n, v in spans.items()), default=None)
    if deepest is not None:
        name = deepest[1]
        _, y1, _, y2 = spans[name]
        nets = [n for n in circuit[name].nodes if n is not None]
        pins.bottom = nets[0] if y1 >= y2 else nets[1]

    upright = sorted(pins.vertical)
    for i, a in enumerate(upright):
        for b in upright[i + 1:]:
            xa = (spans[a][0] + spans[a][2]) / 2.0
            xb = (spans[b][0] + spans[b][2]) / 2.0
            if abs(xa - xb) < 1e-9:
                pins.same_x.append((a, b))
            else:
                pins.left.append((a, b) if xa < xb else (b, a))
    return pins


# --- rails ------------------------------------------------------------------

@dataclass
class Rails:
    """The contraction. ``nets`` lists each rail's nets in the order they run
    along it; ``of`` is the reverse; ``inside`` names the components lying in a
    rail rather than bridging two."""

    nets: dict[str, list[str]] = field(default_factory=dict)
    of: dict[str, str] = field(default_factory=dict)
    inside: set[str] = field(default_factory=set)


def _choose_inside(graph: NetGraph, grounds: set[str],
                   pins: "Pins | None" = None) -> set[str]:
    """Which components lie *in* a rail rather than bridging two.

    Greedy, preferring to join the two lowest-degree nets: a high-degree net is
    already a rail in its own right and should not swallow its neighbours. Four
    things disqualify a component:

    * it touches ground -- ground is the reference rail and stays its own;
    * it has a parallel partner, or both ends are already on one rail:
      contracting it would turn its partner into a self-loop;
    * an end already carries two in-rail components -- a rail is a line, so a
      net on one has a left neighbour and a right neighbour and no more.
    """
    degree: dict[str, int] = {v: 0 for v in graph.vertices}
    for _, u, v in graph.edges:
        degree[u] += 1
        degree[v] += 1

    parent = {v: v for v in graph.vertices}

    def root(v: str) -> str:
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v

    arms = {v: 0 for v in graph.vertices}
    chosen: set[str] = set()
    pins = pins or Pins()

    def admits(name: str, u: str, v: str) -> bool:
        if u == v or root(u) == root(v) or arms[u] >= 2 or arms[v] >= 2:
            return False
        return not any(other != name and {root(a), root(b)} == {root(u), root(v)}
                       for other, a, b in graph.edges)

    def take(name: str, u: str, v: str) -> None:
        chosen.add(name)
        arms[u] += 1
        arms[v] += 1
        parent[root(u)] = root(v)

    # A pin asking for a horizontal component is asking for it to lie in a rail.
    # Take those first, so the greedy pass works around them.
    for name, u, v in graph.edges:
        if name not in pins.horizontal:
            continue
        if not admits(name, u, v):
            raise LayoutError(
                f"{name} is pinned horizontal, which means putting it inside a "
                f"rail, and it cannot go in one: it either joins a net to "
                f"itself, runs beside another component between the same two "
                f"nets, or meets a net that already has two components along "
                f"its rail.")
        take(name, u, v)

    for name, u, v in sorted(graph.edges,
                             key=lambda e: sorted((degree[e[1]], degree[e[2]]))):
        if name in chosen or name in pins.vertical:
            continue
        if u in grounds or v in grounds or not admits(name, u, v):
            continue
        take(name, u, v)
    return chosen


def _chains(inside: set[str], orig: dict[str, tuple[str, str]]
            ) -> list[list[str]]:
    """Group the in-rail components into the paths they form, each returned as
    the sequence of nets along it."""
    link: dict[str, list[str]] = {}
    for name in inside:
        u, v = orig[name]
        link.setdefault(u, []).append(v)
        link.setdefault(v, []).append(u)

    seen: set[str] = set()
    out: list[list[str]] = []
    for net in sorted(link):
        if net in seen or len(link[net]) > 1:
            continue                            # start from an end of the path
        walk = [net]
        seen.add(net)
        while True:
            nxt = [w for w in link[walk[-1]] if w not in seen]
            if not nxt:
                break
            walk.append(nxt[0])
            seen.add(nxt[0])
        out.append(walk)
    for net in sorted(link):                    # a closed loop has no end
        if net not in seen:
            raise LayoutError(
                f"the components grouped into a rail around {net!r} form a "
                f"loop, not a line")
    return out


def _contract(m: Multi, inside: set[str],
              orig: dict[str, tuple[str, str]]) -> tuple[Multi, Rails]:
    """Contract the chosen components **in the rotation**.

    Merging two vertices means splicing their rotations at the edge that joins
    them::

        rot[uv] = rot[u][i+1:] + rot[u][:i] + rot[v][j+1:] + rot[v][:j]

    which keeps the cyclic order the drawing depends on. Contracting the graph
    and embedding it afresh instead loses exactly that: a rail carrying nets
    ``u-v-w`` reads ``u v w | w v u`` around its boundary -- each net's branches
    form two arcs, one above the rail and one below -- and a fresh embedding has
    no idea which branch belongs to which net.

    Each rail is built by walking its chain from one end, merging one net at a
    time. Merging in any other order interleaves the two rotations and the
    columns come out scrambled -- a net lands at the far end of the rail it
    belongs in the middle of.
    """
    rot = {v: list(r) for v, r in m.rot.items()}
    ends = dict(m.ends)
    nets = {v: [v] for v in rot}

    for chain in _chains(inside, orig):
        head = chain[0]
        for net in chain[1:]:
            edge = next(n for n in inside
                        if set(orig[n]) == {nets[head][-1], net})
            u, v = ends[edge]
            if u == v:
                raise LayoutError(f"{edge} would join a rail to itself")
            if u != head:
                u, v = v, u
            i, j = rot[u].index(edge), rot[v].index(edge)
            rot[u] = rot[u][i + 1:] + rot[u][:i] + rot[v][j + 1:] + rot[v][:j]
            nets[u] = nets[u] + nets[v]
            del rot[v], nets[v], ends[edge]
            for name, (a, b) in list(ends.items()):
                if a == v or b == v:
                    ends[name] = (u if a == v else a, u if b == v else b)
            head = u

    rails = Rails(nets=nets, inside=set(inside))
    for rail, members in nets.items():
        for net in members:
            rails.of[net] = rail
    return Multi(rot=rot, ends=ends), rails


# --- orientation and layering -----------------------------------------------

def _adjacency(m: Multi) -> dict[str, list[tuple[str, str]]]:
    adj: dict[str, list[tuple[str, str]]] = {v: [] for v in m.rot}
    for name, (a, b) in m.ends.items():
        adj[a].append((b, name))
        adj[b].append((a, name))
    return adj


def _st_number(m: Multi, source: str, first: str) -> dict[str, int]:
    """An st-numbering: every rail but the first and last has a neighbour below
    it and one above.

    Built by ear decomposition -- start from one branch, then repeatedly find a
    path that leaves the numbered part and returns to it, and slot its interior
    between its two ends. Each new rail then has a lower-numbered and a
    higher-numbered neighbour by construction, which is exactly the property the
    layering needs.
    """
    adj = _adjacency(m)
    if not adj.get(source):
        raise LayoutError("the circuit has a rail with nothing attached to it")

    # The first ear is the branch joining source and sink. Everything after is
    # inserted strictly between two existing entries, so those two stay at the
    # ends -- which is what puts them both on the outer face.
    order = [source, m.other(first, source)]
    placed = set(order)
    used = {first}

    while len(used) < len(m.ends):
        ear = _find_ear(adj, placed, used)
        if ear is None:
            missing = sorted(set(m.ends) - used)
            raise LayoutError(
                f"this circuit is planar, but automatic placement can only lay "
                f"out a network whose branches all lie on some loop. "
                f"{', '.join(missing)} hangs off the rest of it, which needs a "
                f"bend to draw. Give an explicit placement for this one.")
        path, edges = ear
        if len(path) > 2:
            at = min(order.index(path[0]), order.index(path[-1]))
            for offset, v in enumerate(path[1:-1]):
                order.insert(at + 1 + offset, v)
                placed.add(v)
        used |= set(edges)
    return {v: i for i, v in enumerate(order)}


def _find_ear(adj, placed: set[str], used: set[str]):
    """A path from the placed part back to it over unused branches.

    An unused branch between two rails that are both placed already is an ear
    with no interior -- that is how parallel branches get consumed.
    """
    for v in sorted(placed):
        for w, name in sorted(adj[v], key=lambda e: e[1]):
            if name not in used and w in placed:
                return [v, w], [name]

    for start in sorted(placed):
        stack = [(start, [start], [])]
        seen = {start}
        while stack:
            v, path, edges = stack.pop()
            for w, name in sorted(adj[v], key=lambda e: e[1]):
                if name in used or name in edges:
                    continue
                if w in placed:
                    return path + [w], edges + [name]
                if w not in seen:
                    seen.add(w)
                    stack.append((w, path + [w], edges + [name]))
    return None


def _layers(m: Multi, st: dict[str, int]) -> dict[str, int]:
    """A rail's layer: the longest path to it, following branches upward in
    st-order. Longest rather than shortest so every branch spans at least one
    layer and no component is drawn with zero length."""
    layer = {v: 0 for v in m.rot}
    for v in sorted(m.rot, key=lambda x: st[x]):
        for name, (a, b) in m.ends.items():
            lo, hi = (a, b) if st[a] < st[b] else (b, a)
            if hi == v:
                layer[v] = max(layer[v], layer[lo] + 1)
    return layer


# --- columns, from the dual -------------------------------------------------

LEFT, RIGHT = "<outer-left>", "<outer-right>"


def _outer_faces(m: Multi, source: str) -> list[list[tuple[str, str]]]:
    """Every face carrying the source rail, largest first.

    Any of them can be the outside -- each gives a valid drawing of the
    contracted graph. They are not equally useful here: the choice decides
    which branches land on the left and right extremes, and so whether a rail's
    nets can be split apart again. ``solve`` tries them in turn.
    """
    faces = [f for f in m.faces() if any(v == source for v, _ in f)]
    if not faces:
        raise LayoutError(f"the source rail {source!r} is on no face")
    return sorted(faces, key=len, reverse=True)


def _columns(m: Multi, st: dict[str, int], source: str, sink: str,
             outer: list[tuple[str, str]]) -> dict[str, int]:
    """A column per branch, from longest paths in the **dual**.

    Each branch separates two faces. Order the faces left to right -- an arc per
    branch, from the face on its left to the face on its right -- and the
    longest path from the leftmost gives each face an ``x``; a branch takes the
    ``x`` of the face on its left. This is what keeps a branch clear of every
    rail it does not touch, and it is the whole reason a real planar embedding
    was needed rather than a guess at the ordering.

    The outer face is split in two at the source and the sink, so that the dual
    is a DAG with one source and one sink rather than a graph with a cycle
    running round the outside.
    """
    faces = m.faces()
    face_of = {dart: i for i, f in enumerate(faces) for dart in f}

    # Split the outer face at the source and the sink: one arc becomes the left
    # of the drawing, the other the right.
    at_source = next(i for i, (v, _) in enumerate(outer) if v == source)
    ring = outer[at_source:] + outer[:at_source]
    at_sink = next((i for i, (v, _) in enumerate(ring) if v == sink), None)
    if at_sink is None:
        raise LayoutError(f"the sink rail {sink!r} is not on the outer face")
    side = {}
    for i, dart in enumerate(ring):
        side[dart] = LEFT if i < at_sink else RIGHT

    def node(dart):
        return side.get(dart, face_of[dart])

    arcs: set[tuple[object, object]] = set()
    for name, (a, b) in m.ends.items():
        lo, hi = (a, b) if st[a] < st[b] else (b, a)
        arcs.add((node((lo, name)), node((hi, name))))

    order = _topological(arcs)
    if order is None:                      # the other convention, mirrored
        arcs = {(b, a) for a, b in arcs}
        order = _topological(arcs)
    if order is None:
        # The dual has a cycle: the embedding is not st-planar.
        raise LayoutError("this circuit cannot be worked out around the parts "
                          "that are placed. Place all of it, or none of it")

    x = {n: 0 for n in order}
    for n in order:
        for a, b in arcs:
            if b == n:
                x[n] = max(x[n], x[a] + 1)

    out: dict[str, int] = {}
    for name, (a, b) in m.ends.items():
        lo, hi = (a, b) if st[a] < st[b] else (b, a)
        left = node((lo, name)) if (node((lo, name)), node((hi, name))) in arcs \
            else node((hi, name))
        out[name] = x[left]
    return out


def _topological(arcs: set[tuple[object, object]]) -> list[object] | None:
    """A topological order, or ``None`` if the arcs contain a cycle."""
    nodes = {a for a, _ in arcs} | {b for _, b in arcs}
    incoming = {n: 0 for n in nodes}
    for _, b in arcs:
        incoming[b] += 1
    ready = sorted((n for n in nodes if not incoming[n]), key=str)
    out = []
    while ready:
        n = ready.pop(0)
        out.append(n)
        for a, b in sorted(arcs, key=str):
            if a == n:
                incoming[b] -= 1
                if not incoming[b]:
                    ready.append(b)
        ready.sort(key=str)
    return out if len(out) == len(nodes) else None


def _bottom_nets(graph: NetGraph, pins: Pins) -> list[str]:
    """The nets to try at the bottom, best first.

    The reference net belongs there. Pins that mention it say for themselves
    where it goes, so then the lowest net they name is the bottom. Pins that do
    not mention it leave it where it belongs, and their own lowest net is only
    the second choice, for when the two cannot both be had.
    """
    reference = _reference(graph)
    if pins.bottom is None:
        return [reference] if reference else []
    if reference is None:
        return [pins.bottom]
    if reference in pins.depth:
        lowest = max(pins.depth.values())
        level = pins.depth[reference] >= lowest - 1e-9
        return [reference if level else pins.bottom]
    return [reference, pins.bottom]


def _reference(graph: NetGraph) -> str | None:
    """The circuit's ground net, if it has one.

    A ``gnd`` symbol says so outright. Failing that a net called ``0`` or
    ``gnd`` is the usual convention for a reference node.
    """
    # Only a real ground, not any one-pin marker: a tap says which net carries a
    # terminal, not which net belongs at the bottom.
    marked = [n for _, n in graph.grounds]
    if marked:
        return sorted(marked)[0]
    named = [n for n in sorted(graph.vertices) if n in ("0", "gnd", "GND")]
    return named[0] if named else None


# --- assembling the placement -----------------------------------------------

def _rail_layout(m: Multi, rails: Rails, cols: dict[str, int],
                 orig: dict[str, tuple[str, str]]
                 ) -> tuple[dict[str, list[str]], dict[str, dict[str, list[float]]]]:
    """Where each net sits along its rail, as the columns of its own branches.

    The chain from contraction fixes the *order* of nets along a rail but not
    which way round it runs, so it is turned to agree with the columns. The nets
    then have to occupy separate stretches of the rail: if one straddles
    another, this arrangement cannot be drawn and the caller tries the next.

    Returns the per-rail order rather than editing ``rails``, because ``solve``
    tries several arrangements and one must not leave marks on the next.
    """
    order_of: dict[str, list[str]] = {}
    at: dict[str, dict[str, list[float]]] = {}
    for rail, members in rails.nets.items():
        by_net: dict[str, list[float]] = {n: [] for n in members}
        for name in m.rot[rail]:
            u, v = orig[name]
            net = u if rails.of[u] == rail and u in by_net else v
            by_net[net].append(cols[name] * PITCH)
        for net in by_net:
            by_net[net].sort()

        anchored = [n for n in members if by_net[n]]
        if len(anchored) >= 2 and by_net[anchored[0]][0] > by_net[anchored[-1]][0]:
            members = list(reversed(members))

        seen: list[tuple[float, float]] = []
        for net in members:
            if by_net[net]:
                seen.append((by_net[net][0], by_net[net][-1]))
        for (_, before), (after, _) in zip(seen, seen[1:]):
            if after <= before:
                raise LayoutError(
                    f"the nets {', '.join(members)} share a rail and their "
                    f"branches come out interleaved along it. A net occupies "
                    f"one stretch of a rail, so its branches cannot be "
                    f"separated by another net's. If you pinned an order, it "
                    f"interleaves two nets and no drawing satisfies it; "
                    f"otherwise this circuit has more than one planar "
                    f"embedding and choosing between them is not implemented, "
                    f"so give an explicit placement.")
        order_of[rail] = members
        at[rail] = {n: by_net[n] for n in members}
    return order_of, at


def _positions(order: list[str], at: dict[str, list[float]]
               ) -> dict[str, tuple[float, float]]:
    """Each net's span along its rail. A net with no branch of its own sits
    midway between its neighbours -- it is a junction between two in-rail
    components and nothing else."""
    span: dict[str, tuple[float, float]] = {}
    for net in order:
        xs = at[net]
        if xs:
            span[net] = (xs[0], xs[-1])
    for i, net in enumerate(order):
        if net in span:
            continue
        before = next((span[order[j]][1] for j in range(i - 1, -1, -1)
                       if order[j] in span), None)
        after = next((span[order[j]][0] for j in range(i + 1, len(order))
                      if order[j] in span), None)
        if before is None and after is None:
            here = 0.0
        elif before is None:
            here = after - PITCH
        elif after is None:
            here = before + PITCH
        else:
            here = (before + after) / 2.0
        span[net] = (here, here)
    return span


def _segment(a: tuple[float, float], b: tuple[float, float]) -> str:
    return f"({a[0]:g},{a[1]:g})-({b[0]:g},{b[1]:g})"


def _spans(circuit: Circuit, placement: dict) -> dict:
    """Each two-pin component of ``placement``, as its two end points."""
    from .place import parse_segment

    out = {}
    for name, text in placement.items():
        comp = circuit.components.get(name)
        if (comp is not None and isinstance(text, str) and "-" in text
                and len([n for n in comp.nodes if n is not None]) == 2):
            out[name] = parse_segment(text, name)
    return out


def _may_mirror(circuit: Circuit) -> bool:
    """A part of the user's own that hangs from one point is drawn to face
    one way only, so a figure with one has no mirror image."""
    return not any(c.type.art is not None and c.type.hang
                   for c in circuit.components.values())


def _honours(circuit: Circuit, placement: dict, solved: dict) -> bool:
    """Does the drawing ``solved`` keep what ``placement`` asks for?

    The same reading as :func:`read_pins`: which way each pinned component
    runs, which of its ends is uppermost, and how the upright ones sit from
    left to right.
    """
    asked, drawn = _spans(circuit, placement), _spans(circuit, solved)
    middle = {}
    for name, (a, b) in asked.items():
        if name not in drawn:
            return False
        c, d = drawn[name]
        upright = abs(b.y - a.y) >= abs(b.x - a.x)
        if upright != (abs(d.y - c.y) >= abs(d.x - c.x)):
            return False
        if upright:
            if (a.y < b.y) != (c.y < d.y):
                return False
            middle[name] = ((a.x + b.x) / 2.0, (c.x + d.x) / 2.0)
    names = sorted(middle)
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            was = middle[first][0] - middle[second][0]
            now = middle[first][1] - middle[second][1]
            if abs(was) < 1e-9:
                if abs(now) > 1e-9:
                    return False
            elif was * now <= 0:
                return False
    return True


def _as_written(circuit: Circuit, placement: dict, solved: dict) -> dict:
    """``solved``, or its mirror image where that is what was written.

    Left and right are a free choice to the solver: a drawing and its mirror
    image honour the same relations. To whoever wrote the placement they are
    not, so the one whose pinned components run left to right in the written
    order is kept. Where their order does not say, it is the one that leaves
    them nearer the columns they were written in; and failing that, a single
    source goes to the left, as it does in a figure with nothing pinned.
    """
    from .network_layout import _turned

    asked = _spans(circuit, placement)
    if not asked or not _may_mirror(circuit):
        return solved
    other = _turned(solved, True, False)
    if not _honours(circuit, placement, other):
        return solved

    def agreement(drawing) -> int:
        drawn = _spans(circuit, drawing)
        at = {n: ((asked[n][0].x + asked[n][1].x) / 2.0,
                  (drawn[n][0].x + drawn[n][1].x) / 2.0) for n in asked}
        names, score = sorted(at), 0
        for i, first in enumerate(names):
            for second in names[i + 1:]:
                was = at[first][0] - at[second][0]
                now = at[first][1] - at[second][1]
                if abs(was) > 1e-9 and abs(now) > 1e-9:
                    score += 1 if was * now > 0 else -1
        return score

    def source_at(drawing) -> float:
        sources = circuit.behaving("source")
        if len(sources) != 1 or circuit.behaving("port"):
            return 0.0
        a, b = _spans(circuit, drawing)[sources[0].name]
        return (a.x + b.x) / 2.0

    def moved(drawing) -> float:
        drawn = _spans(circuit, drawing)
        return sum(abs((asked[n][0].x + asked[n][1].x)
                       - (drawn[n][0].x + drawn[n][1].x)) / 2.0 for n in asked)

    def rank(drawing) -> tuple:
        return (-agreement(drawing), round(moved(drawing), 6),
                source_at(drawing))

    return other if rank(other) < rank(solved) else solved


def _automatic(circuit: Circuit, placement: dict, prefer: str) -> dict | None:
    """The drawing made with nothing pinned, if it keeps the pins anyway."""
    from . import network_layout
    from .topology import PlanarityError

    try:
        drawn = network_layout.solve(circuit, prefer=prefer)
    except (LayoutError, PlanarityError):
        return None
    if _honours(circuit, placement, drawn):
        return drawn
    if _may_mirror(circuit):
        other = network_layout._turned(drawn, True, False)
        if _honours(circuit, placement, other):
            return other
    return None


def solve(circuit: Circuit, placement: dict | None = None,
          prefer: str = "balanced") -> dict[str, str]:
    """A placement for ``circuit``, in the form ``parse_placement`` takes.

    Where the pins are beyond the solver that works around them, the drawing
    made with nothing pinned is used if it keeps them as it stands: a part
    pinned where it would have stood anyway asks for nothing.
    """
    from . import network_layout

    if not placement or len(network_layout.pieces(circuit)) > 1:
        return _solve(circuit, placement, prefer)
    try:
        solved = _solve(circuit, placement, prefer)
    except LayoutError as error:
        if "placement-only wire" in str(error):
            raise
        solved = _automatic(circuit, placement, prefer)
        if solved is None:
            raise
        return solved
    return _as_written(circuit, placement, solved)


def _solve(circuit: Circuit, placement: dict | None = None,
           prefer: str = "balanced") -> dict[str, str]:
    """A placement for ``circuit``, in the form ``parse_placement`` takes.

    ``placement`` may name only some of the components. Those are read as
    *relations* rather than coordinates -- which way each runs, which of its
    nets is uppermost, how they sit left to right -- and the rest is worked out
    around them. A pinned component keeps its relative arrangement but may move.

    Raises :class:`topology.PlanarityError` if the circuit needs a crossing, and
    :class:`LayoutError` if it is planar but beyond what this can draw, or if
    the pins contradict one another.
    """
    from . import network_layout

    graph = net_graph(circuit)
    if not graph.edges:
        raise LayoutError("this netlist has no two-terminal component to place")
    network_layout.refuse_self_loops(graph)

    pins = read_pins(circuit, placement) if placement else Pins()
    if len(network_layout.pieces(circuit)) > 1:
        return network_layout.solve(circuit, placement, prefer)
    orig = {name: (u, v) for name, u, v in graph.edges}
    grounds = {n for _, n in graph.pendants}
    inside = _choose_inside(graph, grounds, pins)
    pinned = pins.vertical | pins.horizontal

    def contracted():
        """A fresh contracted graph -- _reorder edits the rotation in place."""
        m = _multigraph(graph, embed(graph).rotation)
        return _contract(m, inside, orig)

    # A branch's left-to-right place is decided by the embedding, not by the x
    # numbers, so an ordering pin is honoured by permuting the embedding.
    beyond = _unorderable(contracted()[0], pins.left)
    if beyond is not None:
        raise LayoutError(
            f"{beyond[0]} cannot be put left of {beyond[1]}: they hang from "
            f"different rails, so honouring that needs a different planar "
            f"embedding, which is not implemented. Pin their orientation and "
            f"heights instead, or place the circuit by hand.")

    failures: list[LayoutError] = []
    # For each net that may sit at the bottom, the first pass asks for the port
    # convention as well; if nothing comes of it, the second drops it. The
    # convention never costs a drawing. ``None`` is the busiest rail: whatever
    # everything else hangs from is the reference in practice.
    for bottom, want_ports in product(_bottom_nets(graph, pins) or [None],
                                      (True, False)):
        rail_m, rails = contracted()
        extra = _port_arcs(circuit, rail_m, pinned) if want_ports else []
        try:
            _reorder(rail_m, list(pins.left) + extra,
                     {n: orig[n] for n in rail_m.ends})
        except LayoutError as exc:
            failures.append(exc)
            continue
        source = (rails.of[bottom] if bottom is not None else
                  max(sorted(rail_m.rot), key=lambda r: len(rail_m.rot[r])))

        best: tuple[int, dict[str, str]] | None = None
        for outer in _outer_faces(rail_m, source):
            for first in [e for v, e in outer if v == source]:
                # Negating every column mirrors a valid drawing into another
                # valid one, so handedness is a free choice rather than a fact
                # about the embedding. Both are candidates.
                for mirror in (False, True):
                    try:
                        out = _attempt(circuit, graph, orig, rail_m, rails,
                                       source, outer, first, pins, mirror)
                    except LayoutError as exc:
                        failures.append(exc)
                        continue
                    penalty = _port_penalty(circuit, out, pinned)
                    if penalty == 0:
                        return out
                    if best is None or penalty < best[0]:
                        best = (penalty, out)
        if best is not None:
            return best[1]

    if not failures:
        raise LayoutError("no arrangement of this circuit worked out")
    conflicts = [e for e in failures if "did not come out" in str(e)]
    if conflicts:
        raise LayoutError(
            "these pins cannot all hold at once: "
            + "; ".join(sorted({str(e) for e in conflicts}))
            + ". Relax one of them, or place the circuit by hand.")
    raise failures[0]


def _attempt(circuit: Circuit, graph: NetGraph, orig, m: Multi, rails: Rails,
             source: str, outer, first: str, pins: Pins,
             mirror: bool = False) -> dict[str, str]:
    """One candidate arrangement: an outside, a top rail, and a handedness."""
    sink = m.other(first, source)
    st = _st_number(m, source, first)
    layer = _layers(m, st)
    cols = _columns(m, st, source, sink, outer)
    if mirror:
        widest = max(cols.values())
        cols = {name: widest - col for name, col in cols.items()}

    # y grows downward in SVG, so the source -- ground -- takes the largest y
    # and ends up at the bottom, which is where a reference rail belongs.
    deepest = max(layer.values())
    y_of = {rail: (deepest - n) * PITCH for rail, n in layer.items()}

    order_of, at = _rail_layout(m, rails, cols, orig)
    span = {rail: _positions(order_of[rail], at[rail]) for rail in order_of}

    from .place import fresh

    out: dict[str, str] = {}

    def add(name: str, value: str) -> None:
        """Keep a wire under a name nothing else has."""
        out[fresh(name, out, circuit.components)] = value

    def place(comp_name: str, ends: dict[str, tuple[float, float]]) -> None:
        """Emit a component with its first pin's net at the first endpoint --
        the convention ``place`` and ``validate`` both rely on."""
        comp = circuit.components[comp_name]
        nets = [n for n in comp.nodes if n is not None]
        out[comp_name] = _segment(ends[nets[0]], ends[nets[1]])

    for name, (u, v) in orig.items():
        if name in rails.inside:
            continue
        x = cols[name] * PITCH
        place(name, {u: (x, y_of[rails.of[u]]), v: (x, y_of[rails.of[v]])})

    for rail, order in order_of.items():
        y = y_of[rail]
        # A net spans its own branches; wire the gaps between them.
        for net in order:
            xs = at[rail][net]
            for i, (p, q) in enumerate(zip(xs, xs[1:])):
                if q - p > 1e-9:
                    add(f"W_{net}_{i}", _segment((p, y), (q, y)))
        # In-rail components bridge one net's right end to the next one's left.
        for left, right in zip(order, order[1:]):
            for name, (a, b) in orig.items():
                if name in rails.inside and {a, b} == {left, right}:
                    lo, hi = span[rail][left][1], span[rail][right][0]
                    if hi - lo < circuit.components[name].type.body:
                        raise LayoutError(
                            f"{name} has no room between {left} and {right}")
                    place(name, {left: (lo, y), right: (hi, y)})

    # A ground hangs from a junction on its rail -- the one nearest the centre
    # of the whole figure, a tie going right -- and never from one where a
    # branch already runs downward. Same rule as network_layout._spot. Where
    # every junction has one, which takes pins that hold the ground up, it hangs
    # between two of them, or off a lead to the side if there is only one. With
    # a component on either side as well, only the space above is left.
    everywhere = [cols[n] * PITCH for n in orig if n not in rails.inside]
    everywhere += [x for rail in span.values() for lo_hi in rail.values()
                   for x in lo_hi]
    centre = (min(everywhere) + max(everywhere)) / 2.0 if everywhere else 0.0
    taken: set = set()
    for name, net in graph.pendants:
        rail = rails.of[net]
        y = y_of[rail]
        comp = circuit.components[name]
        own = comp.type.art is not None             # faces a way of its own
        dx, dy = comp.type.hang if own else (0.0, GND_STUB)
        xs = at[rail][net] or [span[rail][net][0]]
        first, last = order_of[rail][0], order_of[rail][-1]
        if dx:                                      # out past the rail's end
            x = xs[-1] if dx > 0 else xs[0]
            if net != (last if dx > 0 else first) or (x, dx > 0) in taken:
                raise LayoutError(
                    f"{name} has nowhere to go: its net has something on that "
                    f"side already. Place the circuit by hand.")
            taken.add((x, dx > 0))
            out[name] = f"({x:g},{y:g})"
            continue
        # The columns where something already leaves the way it hangs.
        side = 1.0 if dy > 0 else -1.0
        blocked = {cols[n] * PITCH for n, (u, v) in orig.items()
                   if n not in rails.inside and net in (u, v)
                   and (y_of[rails.of[v if u == net else u]] - y) * side > 0}
        blocked |= {x for x, way in taken if way == (net, side)}
        spots = [x for x in xs if x not in blocked] \
            or [(p + q) / 2.0 for p, q in zip(xs, xs[1:])
                if q - p > 1e-9 and (p + q) / 2.0 not in blocked]
        drop = GND_STUB
        if not spots:
            aside = [(xs[-1], xs[-1] + PITCH / 2.0)] * (net == last)
            aside += [(xs[0], xs[0] - PITCH / 2.0)] * (net == first)
            aside = [(a, b) for a, b in aside if b not in blocked]
            if aside:
                start, spot = aside[0]
                spots = [spot]
                add(f"W_{name}_side", _segment((start, y), (spot, y)))
            elif own:
                raise LayoutError(
                    f"{name} has nowhere to go: something already runs the way "
                    f"it faces. Place the circuit by hand.")
            else:
                spots, drop = xs, -GND_STUB
        x = min(spots, key=lambda q: (abs(q - centre), -q))
        taken.add((x, (net, side)))
        if own:
            out[name] = f"({x:g},{y:g})"
        elif comp.type.behaviour == "tap":
            # A tap is a point: the ground's drop as a wire, the tap at its end.
            add(f"W_{name}_lead", _segment((x, y), (x, y + drop)))
            out[name] = f"({x:g},{y + drop:g})"
        else:
            out[name] = _segment((x, y), (x, y + drop))

    _check_clear(orig, out)
    _check_pins(pins, out, rails, y_of)
    return out


def _check_clear(orig, out: dict[str, str]) -> None:
    """No component may end partway along another, which would join the two.

    A net at the end of a rail with nothing hanging from it is put a cell
    further out, where a branch that spans several rails may already run."""
    from .place import parse_segment
    from .validate import _interior

    placed = {name: parse_segment(out[name], name) for name in orig}
    for name, (a, b) in placed.items():
        for other, ends in placed.items():
            if other != name and any(_interior(p, a, b) for p in ends):
                raise LayoutError(
                    f"{other} would end on {name}. Place more of the circuit, "
                    f"or none of it")


def _check_pins(pins: Pins, out: dict[str, str], rails: Rails,
                y_of: dict[str, float]) -> None:
    """Did this arrangement actually honour the pins?

    The orientation and bottom-rail pins are built in earlier, so what is left
    to check is the ordering. A candidate that breaks one is rejected and
    ``solve`` tries the next; only when every candidate fails does the caller
    see an error.
    """
    if not pins:
        return
    from .place import parse_segment

    mid: dict[str, float] = {}
    for name in pins.vertical | pins.horizontal:
        if name in out:
            a, b = parse_segment(out[name], name)
            mid[name] = (a.x + b.x) / 2.0

    for a, b in pins.left:
        if a in mid and b in mid and not mid[a] < mid[b] - 1e-9:
            raise LayoutError(f"{a} did not come out left of {b}")
    for a, b in pins.same_x:
        if a in mid and b in mid and abs(mid[a] - mid[b]) > 1e-9:
            raise LayoutError(f"{a} and {b} did not come out in one column")
    for upper, lower in pins.above:
        ru, rl = rails.of.get(upper), rails.of.get(lower)
        if ru in y_of and rl in y_of and not y_of[ru] < y_of[rl] - 1e-9:
            raise LayoutError(f"net {upper} did not come out above net {lower}")


# --- honouring an order -----------------------------------------------------

def _port_arcs(circuit: Circuit, m: Multi,
               pinned: set[str]) -> list[tuple[str, str]]:
    """Ordering arcs pushing ports to the ends of their own bundle.

    Kept within a bundle on purpose: an arc between branches on different rails
    is one no reordering can satisfy. Advisory -- ``solve`` drops these wholesale
    if the drawing does not work out with them.
    """
    names = {c.name for c in circuit.behaving("port")} - pinned
    arcs: list[tuple[str, str]] = []
    for members in _bundles(m).values():
        ports = sorted(n for n in members if n in names)
        others = sorted(n for n in members if n not in names)
        if not ports or not others:
            continue
        arcs += [(ports[0], n) for n in others]
        if len(ports) > 1:
            arcs += [(n, ports[-1]) for n in others]
            arcs += [(ports[i], ports[i + 1]) for i in range(len(ports) - 1)]
    return arcs


def _port_penalty(circuit: Circuit, out: dict[str, str],
                  pinned: set[str]) -> int:
    """How far this drawing is from the port convention. Zero is ideal.

    One port belongs on the left; two at the left and right; more spread out
    with the first leftmost and the last rightmost. This scores candidates
    rather than constraining them: forcing ports to the edges can make a
    drawable circuit undrawable, because the nets sharing a rail each need one
    unbroken stretch of it. A port you pinned yourself is left out -- yours
    wins.
    """
    from .place import _is_point_text, parse_segment

    ports = sorted(c.name for c in circuit.behaving("port")
                   if c.name in out and c.name not in pinned)
    if not ports:
        return 0
    middle: dict[str, float] = {}
    for name in out:
        if name in circuit.components and not _is_point_text(out[name]):
            a, b = parse_segment(out[name], name)
            middle[name] = (a.x + b.x) / 2.0
    order = sorted(middle, key=lambda n: middle[n])
    penalty = order.index(ports[0])
    if len(ports) > 1:
        penalty += len(order) - 1 - order.index(ports[-1])
    return penalty


def _bundles(m: Multi) -> dict[frozenset, list[str]]:
    """Branches grouped by the pair of rails they run between."""
    out: dict[frozenset, list[str]] = {}
    for name, (a, b) in m.ends.items():
        out.setdefault(frozenset((a, b)), []).append(name)
    return out


def _freely_ordered(m: Multi, rails_pair: frozenset, members: list[str]) -> bool:
    """Can this bundle be permuted without breaking planarity?

    Yes when its branches are contiguous in both rails' rotations and the
    pockets between consecutive ones are empty -- a face of just two darts. Then
    swapping neighbours is planar, and any permutation is a chain of swaps. A
    pocket with something inside it is a different embedding, not a reordering.
    """
    if len(members) < 2:
        return False
    a, b = sorted(rails_pair)
    pockets = {frozenset(d[1] for d in f) for f in m.faces() if len(f) == 2}
    for rail in (a, b):
        ring = m.rot[rail]
        spots = sorted(ring.index(e) for e in members)
        wrapped = [(spots[i] + 1) % len(ring) == spots[(i + 1) % len(spots)]
                   for i in range(len(spots))]
        if sum(wrapped) < len(spots) - 1:
            return False                      # not one contiguous run
    order = [e for e in m.rot[a] if e in members]
    return all(frozenset((x, y)) in pockets for x, y in zip(order, order[1:]))


def _sort_within(items: list[str], arcs: set[tuple[str, str]]
                 ) -> list[str] | None:
    """``items`` in an order satisfying ``arcs``, keeping the given order where
    it is free. ``None`` if the arcs contradict one another."""
    rank = {e: i for i, e in enumerate(items)}
    live = {(a, b) for a, b in arcs if a in rank and b in rank and a != b}
    blocked = {e: sum(1 for _, b in live if b == e) for e in items}
    ready = sorted((e for e in items if not blocked[e]), key=rank.get)
    out: list[str] = []
    while ready:
        e = ready.pop(0)
        out.append(e)
        for a, b in live:
            if a == e:
                blocked[b] -= 1
                if not blocked[b]:
                    ready.append(b)
        ready.sort(key=rank.get)
    return out if len(out) == len(items) else None


def _wanted_order(members: list[str], before: list[tuple[str, str]],
                  group: dict[str, str]) -> list[str] | None:
    """The bundle's members in the order the pins ask for, or ``None`` if the
    pins contradict one another.

    Ordered in two levels: the groups first, then the members inside each. A
    group is the set of branches hanging from one net, and a net occupies one
    unbroken stretch of its rail -- so an order that splits a group is
    undrawable, and sorting members flat would produce exactly that. Where the
    order is free, the existing arrangement is kept.
    """
    arcs = {(a, b) for a, b in before if a in group and b in group}
    blocks: dict[str, list[str]] = {}
    for e in members:
        blocks.setdefault(group[e], []).append(e)

    between = {(group[a], group[b]) for a, b in arcs if group[a] != group[b]}
    order = _sort_within(list(blocks), between)
    if order is None:
        return None

    out: list[str] = []
    for key in order:
        inner = _sort_within(blocks[key], arcs)
        if inner is None:
            return None
        out += inner
    return out


def _reorder(m: Multi, before: list[tuple[str, str]],
             group: dict[str, tuple[str, str]] | None = None) -> None:
    """Permute each freely-ordered bundle to match the pins, in place.

    The permutation is applied at one rail and reversed at the other, which is
    what keeps the embedding planar rather than braided.
    """
    for pair, members in _bundles(m).items():
        if not _freely_ordered(m, pair, members):
            continue
        a, b = sorted(pair)
        current = [e for e in _run(m.rot[a], set(members)) if e in members]
        # Group by the branch's own pair of nets. Both rails matter: each net
        # on either of them needs one unbroken stretch, and keying on a single
        # rail silently puts every branch in one group whenever that rail is
        # ground.
        here = ({e: "|".join(sorted(group[e])) for e in members} if group
                else {e: e for e in members})
        wanted = _wanted_order(current, before, here)
        if wanted is None:
            raise LayoutError(
                f"the pins put {', '.join(sorted(members))} in an order that "
                f"contradicts itself")
        if wanted == current:
            continue
        for rail, sequence in ((a, wanted), (b, list(reversed(wanted)))):
            ring = _run(m.rot[rail], set(members))
            slot = iter(sequence)
            m.rot[rail] = [next(slot) if e in members else e for e in ring]


def _run(ring: list[str], members: set[str]) -> list[str]:
    """``ring`` rotated so the bundle is a contiguous *linear* run.

    A rotation is cyclic, so a bundle can straddle the end of the list. Reading
    or writing it positionally without rotating first silently reverses part of
    the order.
    """
    if all(e in members for e in ring):
        return list(ring)
    start = next(i for i, e in enumerate(ring)
                 if e in members and ring[i - 1] not in members)
    return ring[start:] + ring[:start]


def _unorderable(m: Multi, before: list[tuple[str, str]]) -> tuple[str, str] | None:
    """The first ordering pin that no bundle can satisfy."""
    home = {}
    for pair, members in _bundles(m).items():
        for e in members:
            home[e] = pair
    for a, b in before:
        if a in home and b in home and home[a] != home[b]:
            return a, b
    return None
