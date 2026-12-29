"""Can this circuit be drawn on a plane at all?

A netlist states topology; a drawing needs geometry. Between the two sits a
question with a yes/no answer: is the graph of nets and components **planar**?
If it is not, no placement exists that avoids a crossing, and crossings are not
implemented -- so it is worth saying so precisely rather than producing a mess.

Nets become vertices and two-terminal components become edges. What comes back
is not just a verdict but a **combinatorial embedding**: the cyclic order of
edges around each net, plus the faces that order implies. The placement phase
needs that ordering, not the verdict -- it is what stops a branch being routed
across a rail it does not touch.

The test is Demoucron's path-addition algorithm. It is quadratic where the
left-right test is linear, which is irrelevant at the size of a circuit, and it
hands back the faces as a by-product rather than needing a second pass.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .model import Circuit


class TopologyError(ValueError):
    """The netlist cannot be turned into a graph of nets and components."""


class PlanarityError(TopologyError):
    """The circuit cannot be drawn without a crossing."""


@dataclass
class NetGraph:
    """Nets as vertices, two-terminal components as edges."""

    #: Net names, in netlist order.
    vertices: list[str] = field(default_factory=list)
    #: ``(component name, net, net)``. Parallel entries and self-loops are kept.
    edges: list[tuple[str, str, str]] = field(default_factory=list)
    #: ``(component name, net)`` for one-pin components -- a ``gnd`` marker, or
    #: a labelled tap. Both hang off a net rather than joining two.
    pendants: list[tuple[str, str]] = field(default_factory=list)
    #: The subset of :attr:`pendants` that are actually grounds. Only these
    #: carry the reference-node convention; a tap marks a terminal and says
    #: nothing about which net belongs at the bottom of the drawing.
    grounds: list[tuple[str, str]] = field(default_factory=list)

    def neighbours(self) -> dict[str, set[str]]:
        adj: dict[str, set[str]] = {v: set() for v in self.vertices}
        for _, u, v in self.edges:
            if u != v:
                adj[u].add(v)
                adj[v].add(u)
        return adj

    def simple_edges(self) -> list[tuple[str, str]]:
        """One edge per adjacent pair: parallel components and self-loops never
        affect planarity, so the test runs on the simple graph."""
        seen: set[frozenset[str]] = set()
        out = []
        for _, u, v in self.edges:
            if u == v:
                continue
            k = frozenset((u, v))
            if k not in seen:
                seen.add(k)
                out.append((u, v))
        return out


def _check_room(comp) -> None:
    """Refuse a user's own part that the solvers' grid has no room for.

    Both put parts on a grid of ``autoplace.PITCH``: one lies along a single
    cell, with another possibly one cell to its side. Every built-in symbol fits.
    """
    from .autoplace import PITCH

    if comp.type.art is None:
        return
    if comp.type.art.placed_by_at and len(comp.type.pins) == 2:
        raise TopologyError(
            f"{comp.name}: a {comp.type.name} has two pins that are not opposite "
            f"each other, so automatic placement, which lays every part along a "
            f"line, cannot place it. Give an explicit placement for this circuit, "
            f"with an At(...) for {comp.name}.")
    if len(comp.type.pins) > 2:
        return
    # A one-pin part stands in the cell its net borders, clear of the far side.
    along = PITCH if len(comp.type.pins) == 2 else PITCH - 0.5
    across = PITCH - 0.5
    for what, size, room in (("long", comp.type.body, along),
                             ("across", 2 * comp.type.across, across)):
        if size > room + 1e-6:
            raise TopologyError(
                f"{comp.name}: a {comp.type.name} is {size:.3g} grid units "
                f"{what}, and automatic placement has room for {room:g}. Place "
                f"the whole circuit by hand, with more space around it, or make "
                f"the part smaller.")


def net_graph(circuit: Circuit) -> NetGraph:
    """Build the graph the planarity test and the layout both work on.

    Raises :class:`TopologyError` for a component with more than two connected
    pins: an op-amp is not an edge, and there is no symbol for one either.
    """
    graph = NetGraph(vertices=list(circuit.nets))
    for comp in circuit.placeable:
        _check_room(comp)
        nodes = [n for n in comp.nodes if n is not None]
        if len(nodes) == 1:
            graph.pendants.append((comp.name, nodes[0]))
            if comp.type.behaviour == "ground":
                graph.grounds.append((comp.name, nodes[0]))
        elif len(nodes) == 2:
            graph.edges.append((comp.name, nodes[0], nodes[1]))
        else:
            raise TopologyError(
                f"{comp.name} ({comp.type.name}) has {len(nodes)} connected "
                f"pins. Automatic placement models a component as an edge "
                f"between two nets, so it handles two-terminal components and "
                f"one-pin markers only. Give an explicit placement for this "
                f"circuit."
            )
    return graph


@dataclass
class Embedding:
    """A planar embedding: what order the edges leave each net, and the faces
    that order implies.

    ``rotation`` maps a net to its neighbours in cyclic order. ``faces`` are
    cycles of darts -- ``(u, v)`` pairs -- traced from that rotation, and
    ``outer`` indexes the one chosen to be the outside.
    """

    rotation: dict[str, list[str]] = field(default_factory=dict)
    faces: list[list[tuple[str, str]]] = field(default_factory=list)
    outer: int = 0


def _blocks(adj: dict[str, set[str]]) -> list[list[tuple[str, str]]]:
    """Biconnected components, as edge lists.

    Demoucron assumes 2-connectivity, and a circuit is rarely 2-connected -- a
    ground stub or a dangling branch is a bridge. Each block is embedded on its
    own and the results merged at the cut vertices they share.

    Iterative Hopcroft-Tarjan: recursion depth would otherwise track the net
    count.
    """
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    counter = 0
    stack: list[tuple[str, str]] = []
    out: list[list[tuple[str, str]]] = []

    for root in adj:
        if root in index:
            continue
        # (vertex, parent, iterator over neighbours)
        work = [(root, None, iter(sorted(adj[root])))]
        index[root] = low[root] = counter
        counter += 1
        while work:
            v, parent, it = work[-1]
            advanced = False
            for w in it:
                if w == parent:
                    continue
                if w not in index:
                    stack.append((v, w))
                    index[w] = low[w] = counter
                    counter += 1
                    work.append((w, v, iter(sorted(adj[w]))))
                    advanced = True
                    break
                if index[w] < index[v]:
                    stack.append((v, w))
                    low[v] = min(low[v], index[w])
            if advanced:
                continue
            work.pop()
            if work:
                u = work[-1][0]
                low[u] = min(low[u], low[v])
                if low[v] >= index[u]:
                    block = []
                    while stack:
                        edge = stack.pop()
                        block.append(edge)
                        if edge == (u, v):
                            break
                    out.append(block)
    return [b for b in out if b]


def _cycle_in(adj: dict[str, set[str]]) -> list[str] | None:
    """Any cycle, as a vertex list, or ``None`` if the graph is a forest.

    Strip vertices of degree 0 or 1 until none are left: what survives has
    minimum degree 2, so a walk that never immediately doubles back has to
    revisit a vertex it has already stepped on, and the revisit closes a cycle.
    Simple graph, so that cycle is at least a triangle.
    """
    deg = {v: len(adj[v]) for v in adj}
    alive = set(adj)
    peeling = True
    while peeling:
        peeling = False
        for v in [v for v in alive if deg[v] <= 1]:
            alive.discard(v)
            peeling = True
            for w in adj[v]:
                if w in alive:
                    deg[w] -= 1
    if not alive:
        return None

    path = [min(alive)]
    at = {path[0]: 0}
    while True:
        here = path[-1]
        step = next((w for w in sorted(adj[here] & alive)
                     if len(path) < 2 or w != path[-2]), None)
        if step is None:                           # cannot happen: min degree 2
            return None
        if step in at:
            return path[at[step]:]
        at[step] = len(path)
        path.append(step)


def _trace_faces(rotation: dict[str, list[str]]) -> list[list[tuple[str, str]]]:
    """Faces of an embedding, as cycles of darts.

    The rule: leaving ``v`` after arriving from ``u``, take the neighbour
    *preceding* ``u`` in ``v``'s rotation. Walking that consistently visits each
    dart exactly once, and the walks are the faces.
    """
    faces: list[list[tuple[str, str]]] = []
    seen: set[tuple[str, str]] = set()
    for u, ring in rotation.items():
        for v in ring:
            if (u, v) in seen:
                continue
            face, a, b = [], u, v
            while (a, b) not in seen:
                seen.add((a, b))
                face.append((a, b))
                ring_b = rotation[b]
                a, b = b, ring_b[ring_b.index(a) - 1]
            faces.append(face)
    return faces


def _corner_insert(rotation: dict[str, list[str]], v: str, incoming: str,
                   new: str) -> None:
    """Add ``new`` to ``v``'s rotation inside the face corner arrived at from
    ``incoming`` -- i.e. immediately before ``incoming``, which is where
    :func:`_trace_faces`'s rule puts that face."""
    rotation[v].insert(rotation[v].index(incoming), new)


def _split_face(face: list[tuple[str, str]], path: list[str]
                ) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Cut ``face`` along ``path``, whose ends both lie on it."""
    a0, a1 = path[0], path[-1]
    starts = {u: i for i, (u, _) in enumerate(face)}
    i, j = starts[a0], starts[a1]
    arc1 = [face[(i + k) % len(face)] for k in range((j - i) % len(face))]
    arc2 = [face[(j + k) % len(face)] for k in range((i - j) % len(face))]
    fwd = list(zip(path, path[1:]))
    back = [(b, a) for a, b in reversed(fwd)]
    return arc1 + back, arc2 + fwd


def _fragments(adj: dict[str, set[str]], placed: set[str],
               done: set[frozenset[str]]) -> list[tuple[set[str], set[str]]]:
    """The pieces still to embed, as ``(vertices, attachments)``.

    A fragment is either a single unplaced edge between two placed vertices, or
    a connected lump of unplaced vertices with every edge reaching back to the
    placed part.
    """
    out: list[tuple[set[str], set[str]]] = []
    # Sorted, because the first of equally good pieces is the one embedded next
    # and a set of names comes in a different order in every process.
    for u in sorted(placed):
        for w in sorted(adj[u]):
            if w in placed and frozenset((u, w)) not in done:
                out.append(({u, w}, {u, w}))
    seen: set[str] = set()
    for v in adj:
        if v in placed or v in seen:
            continue
        lump, attach, stack = set(), set(), [v]
        seen.add(v)
        while stack:
            x = stack.pop()
            lump.add(x)
            for w in adj[x]:
                if w in placed:
                    attach.add(w)
                elif w not in seen:
                    seen.add(w)
                    stack.append(w)
        out.append((lump | attach, attach))
    return out


def _path_through(adj: dict[str, set[str]], frag: set[str], attach: set[str],
                  placed: set[str], done: set[frozenset[str]]) -> list[str]:
    """A path across a fragment, from one attachment to another.

    Only edges that are not embedded yet count: stepping along one that is
    already in the drawing would "embed" it a second time and leave the outer
    loop with nothing new to do.
    """
    start = min(attach)
    prev: dict[str, str] = {start: start}
    stack = [start]
    while stack:
        v = stack.pop()
        for w in sorted(adj[v] & frag):
            if w in prev or frozenset((v, w)) in done:
                continue
            prev[w] = v
            if w in attach:
                path = [w]
                while path[-1] != start:
                    path.append(prev[path[-1]])
                return list(reversed(path))
            if w not in placed:
                stack.append(w)
    raise PlanarityError(
        f"cannot cross the piece attached at {', '.join(sorted(attach))}")


def _embed_block(edges: list[tuple[str, str]],
                 name_of: dict[frozenset[str], str]) -> dict[str, list[str]]:
    """Demoucron on one biconnected block. Raises if the block is not planar."""
    adj: dict[str, set[str]] = {}
    for u, v in edges:
        adj.setdefault(u, set()).add(v)
        adj.setdefault(v, set()).add(u)

    if len(edges) == 1:                            # a bridge embeds trivially
        u, v = edges[0]
        return {u: [v], v: [u]}

    cycle = _cycle_in(adj)
    if cycle is None:                              # no cycle: a path, so a tree
        rotation: dict[str, list[str]] = {v: [] for v in adj}
        for u, v in edges:
            rotation[u].append(v)
            rotation[v].append(u)
        return rotation

    rotation = {v: [] for v in adj}
    for a, b in zip(cycle, cycle[1:] + cycle[:1]):
        rotation[a].append(b)
        rotation[b].insert(0, a)
    for v in cycle:                                # exactly two neighbours each
        rotation[v] = rotation[v][:2]
    placed = set(cycle)
    done = {frozenset((a, b)) for a, b in zip(cycle, cycle[1:] + cycle[:1])}
    faces = _trace_faces(rotation)

    for _ in range(len(edges) + 1):
        if len(done) >= len(edges):
            break
        frags = _fragments(adj, placed, done)
        if not frags:
            break
        best = None
        for frag, attach in frags:
            fits = [i for i, f in enumerate(faces)
                    if attach <= {u for u, _ in f}]
            if not fits:
                # Name the components in this fragment -- the ones that still
                # have to be drawn -- not every pair of nets it touches.
                who = sorted({
                    name_of[frozenset((a, b))]
                    for a in frag for b in adj[a] & frag
                    if a < b and frozenset((a, b)) not in done
                    and frozenset((a, b)) in name_of
                })
                raise PlanarityError(
                    f"{', '.join(who) or 'this circuit'} cannot be drawn "
                    f"without a crossing: no region of the partial drawing has "
                    f"all of {', '.join(sorted(attach))} on its boundary. "
                    f"Crossings are not implemented -- give an explicit "
                    f"placement, or re-draw the circuit without the bridging "
                    f"connection."
                )
            if best is None or len(fits) < len(best[2]):
                best = (frag, attach, fits)

        frag, attach, fits = best
        path = _path_through(adj, frag, attach, placed, done)
        face = faces.pop(fits[0])
        a0, a1 = path[0], path[-1]
        incoming = {u: p for p, u in face}
        _corner_insert(rotation, a0, incoming[a0], path[1])
        _corner_insert(rotation, a1, incoming[a1], path[-2])
        for i, v in enumerate(path[1:-1], start=1):
            rotation.setdefault(v, [])
            rotation[v] = [path[i - 1], path[i + 1]]
        faces.extend(_split_face(face, path))
        placed |= set(path)
        before = len(done)
        done |= {frozenset(p) for p in zip(path, path[1:])}
        if len(done) == before:                 # no progress
            raise PlanarityError(
                f"stuck embedding the piece at "
                f"{', '.join(sorted(attach))}")
    return rotation


def embed(graph: NetGraph) -> Embedding:
    """A planar embedding of ``graph``, or :class:`PlanarityError`.

    Blocks are embedded separately and their rotations concatenated at the cut
    vertices they share -- any order there is planar, they just give different
    drawings. Faces are traced once at the end from the merged rotation, which
    is simpler and cannot disagree with it.
    """
    simple = graph.simple_edges()
    name_of = {frozenset((u, v)): name for name, u, v in graph.edges if u != v}

    adj: dict[str, set[str]] = {v: set() for v in graph.vertices}
    for u, v in simple:
        adj[u].add(v)
        adj[v].add(u)

    rotation: dict[str, list[str]] = {v: [] for v in graph.vertices}
    for block in _blocks(adj):
        part = _embed_block(block, name_of)
        for v, ring in part.items():
            rotation[v].extend(r for r in ring if r not in rotation[v])

    faces = _trace_faces(rotation)
    # The outer face is the one with the most darts: for these drawings it is
    # the boundary, and picking the largest is the usual choice.
    outer = max(range(len(faces)), key=lambda i: len(faces[i])) if faces else 0
    return Embedding(rotation=rotation, faces=faces, outer=outer)
