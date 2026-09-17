"""
Horizontal components, by contracting them before layout.

A ladder network - a series chain of junctions with shunt elements dropping to
a shared rail - is one of the commonest shapes in circuits, and the visibility
representation cannot draw one. It gives every node a row from the
st-numbering and orients every component from a strictly lower row to a
strictly higher one, so two nodes joined by a component can never share a row:
a k-section chain costs k rows, and the rail, adjacent to all of them, ends up
stranded with long multi-row wires. The drawing is vertical by construction; a
ladder is horizontal by nature.

The model already allows what is needed - a component only has to occupy one
grid edge, and a horizontal one passes both checkers. It is purely the
construction that never produces one.

So: choose a set of components to draw horizontally, **contract** them,
run the existing construction unchanged on the contracted topology, then
**expand** each supernode's bar into consecutive sub-bars, one per original
node, with those components on the horizontal edges between them.

    chain of 5 contracted  ->  rail + supernode with 5 parallel shunts
                           ->  the engine already draws that 5x2
                           ->  expand into 5 one-cell sub-bars
                           ->  4 internal edges = the 4 series components

Nothing here recognises a ladder. The rule is "any set of vertex-disjoint
paths may lie flat", applied to every topology; chains benefit most because
they are chains. And the empty set is always a candidate, so the drawing this
would otherwise have produced is always available - rule 1 stays free.

That rule generalises on its own, and further than it looks. A contracted
path is a row, so *several* contracted paths are stacked rows - which is a
second ladder on top of the first, and, taken to its conclusion, a grid-like
layout, since a mesh is many ladders stacked. An R x C mesh comes out R x C
with every row component flat, from the same construction, with nothing in it
that knows what a mesh is.

What that needed was not new machinery but three things this module was
getting wrong about its own idea:

  * **which paths.** A cover decides the rows, and no local rule picks the
    right one - see path_covers. It offers several and the best drawing wins.
  * **what the construction is asked for.** A supernode's components have to
    arrive along its bar grouped by member; that is fixed by the embedding and
    the poles, so it is asked for (order_hint) rather than hoped for, and the
    bundles are ordered for both bars at once (order_bundles).
  * **components inside a row.** A chord of a contracted path used to have the
    cover refused. It is drawn over the row instead - see chords.py.
"""

from collections import deque

import networkx as nx

from .chords import add_chords
from .topology import TopoEdge
from .model import Blob, Grid, RoutedEdge, edge_key, simple_pairs
from .planarity import find_rail
from . import visibility               # for MAX_COVERS, which the search level rebinds
from .visibility import (Constraints, _constraint_report, check_model,
                         row_direction)

MAX_FACES = 3                  # faces offering sides - see _face_sides


def _multiplicity(edges):
    mult = {}
    for e in edges:
        mult[edge_key(e.u, e.v)] = mult.get(edge_key(e.u, e.v), 0) + 1
    return mult


def _cover(n, mult, order, chords_ok=False, cap=None, pinned=None):
    """Take the candidate pairs in `order`, keeping the ones that leave a set
    of vertex-disjoint paths worth contracting. Two rules:

      * degree at most 2 among the chosen, so each component stays a path.
      * no *unchosen* component may become a self-loop, i.e. have both its
        endpoints land in one supernode.

    The second rule is what keeps a hub out of a chain, structurally rather
    than by recognising one: contracting a shunt would pull the rail into the
    chain's supernode, which turns every other shunt into a self-loop, so it
    is refused. Only unchosen components count - contracted ones are internal
    by design.

    Multiplicity used to be a third rule - a doubled component could never be
    chosen. Only half of that was true: two touching cells have one grid edge,
    so a doubled element cannot have *both* of its components flat, but one of
    them lies flat and the other arcs over the row like any chord, with a span
    of zero. Refusing the pair outright is why a ladder built from doubled
    series elements could not be drawn as a ladder at all.

    With `chords_ok` that last rule is relaxed for a single component: one
    internal to a path is a chord, and chords.py can draw it as an arc over
    the row. A *bundle* internal to a path is still refused - two arcs over the
    same span would have to share a grid edge. Relaxing it is what lets a chain
    span a bridge instead of being broken into pieces around it; the rule
    still does its real job, because pulling a rail into a chain leaves every
    other shunt a chord, which then has to pay for its own level.

    `cap` limits how many members a path may reach. Without it every generator
    extends a path as far as it will go, and the whole search then rests on
    "a longer row is better" - which is not true and was never checked. A
    short row can be strictly better: `crossing-bridges` draws 4x6 with the
    maximal cover and 5x3 with a capped one, same engine. A cap is only ever
    an extra candidate, never a replacement - it makes `pure-8` worse (8x2 to
    8x4) and `mesh-4x4` impossible - so the caller offers both and scores them.

    `pinned` is {node: {"left", "right"}} for nodes pinned to a side, and adds
    the two rules a flat row imposes on them. A row meets the left and right
    edges only at its two end members, so a pinned node may be contracted into
    a path only as one of its **ends** - at most one of its components chosen.
    And a row has one left end, so two nodes pinned to the **same side** may not
    share a path. Without these the search built rows with a pinned node in the
    middle, which no direction of the row can bring to the edge.

    Everything above is a question of *validity*, and every generator shares
    it; what separates the generators is the order they offer pairs in and how
    long they are allowed to grow.
    """
    group = {v: v for v in range(n)}
    size = {v: 1 for v in range(n)}
    pinned = pinned or {}
    sides = {v: set(pinned.get(v, ())) for v in range(n)}
    most = {v: (1 if v in pinned else 2) for v in range(n)}

    def root(x):
        while group[x] != x:
            x = group[x]
        return x

    ends, chosen = {v: 0 for v in range(n)}, []
    for (u, v) in order:
        if (u, v) not in mult or ends[u] >= most[u] or ends[v] >= most[v]:
            continue
        ru, rv = root(u), root(v)
        if ru == rv:
            continue
        if cap is not None and size[ru] + size[rv] > cap:
            continue
        if sides[ru] & sides[rv]:
            continue                   # two pins on one side cannot share a row
        side = {x: root(x) for x in range(n)}
        merged = {x for x in side if side[x] in (ru, rv)}
        taken = set(chosen) | {(u, v)}
        internal = [p for p in mult if p not in taken
                    and p[0] in merged and p[1] in merged]
        if internal and not (chords_ok and _affordable(internal, mult, side)):
            continue
        chosen.append((u, v))
        ends[u] += 1
        ends[v] += 1
        group[ru] = rv
        size[rv] = size[ru] + size[rv]
        sides[rv] = sides[ru] | sides[rv]
    return chosen


def _affordable(internal, mult, side):
    """Whether joining two paths is worth what it leaves behind.

    Joining them saves exactly one row, so it may cost at most one - and a
    chord costs a level, which is a row. So one new chord is affordable and
    two are not. Chords that were already internal to one of the two sides are
    not new and are already paid for.

    This is what keeps a hub out of a chain now that the plain veto is lifted:
    contracting a shunt pulls the rail in and leaves every *other* shunt a
    chord at once, which is refused here by counting rather than by any rule
    about rails. A bridged chain leaves exactly one, and is allowed.

    A bundle can never be a chord whatever the count: two arcs over the same
    span would have to share a grid edge.
    """
    if any(mult[p] > 1 for p in internal):
        return False
    fresh = [p for p in internal if side[p[0]] != side[p[1]]]
    return len(fresh) <= 1


def path_covers(n, edges, limit, constraints=None):
    """Several vertex-disjoint path covers worth trying, most promising first.

    A cover decides the whole shape of the drawing: each contracted path
    becomes one row, so the cover *is* the choice of rows. There is no local
    rule that picks the right one - on a mesh nearly every component ties on
    degree-sum, and a single greedy walks a snake folded across the graph,
    which is a perfectly legal cover and a terrible one. So this offers
    several and the caller lays each out and keeps the best, the same way
    visibility._candidates handles the choice of outer face and poles.

    Three generators, and they are complementary rather than redundant:

      * **degree-sum greedy**, which takes the components whose endpoints are
        least busy first. A series chain is exactly that, so this is what
        finds ladders, and it is the cover this module has always used.
      * **layered**, which seeds a row along one side of a face and then takes
        the rest by distance from it. Distance from a single node is no use -
        on a mesh those layers are diagonals - but distance from a whole side
        gives the rows, which is what draws a grid-like topology as a grid.
        The sides are the arcs of a face between its degree-2 vertices: a
        degree-2 vertex has nothing leading inward, so it is where the
        boundary turns a corner.
      * **capped**, the same orders with the rows kept short. Every other
        generator extends a path as far as it will go, so the search rested on
        "a longer row is better" without ever testing it. It is false:
        `crossing-bridges` draws 4x6 with the maximal cover and 5x3 with a
        capped one, and `bridge-no-rail` passes at two labellings only because
        the maximal cover happens to land well at those two.

    Every cover is offered maximal-first, so a small budget still spends itself
    on the long rows that ladders and meshes need, and the short ones are what
    it reaches when there is budget left.

    **Pins.** A node pinned to the left or right edge constrains which covers
    can work, and none of the generators above knew it. So when there are such
    pins, pin-respecting covers are offered *first*, under a budget of their
    own - see _cover's `pinned` - each followed by the covers made of just one
    of its paths. That second part is another assumption the search was making
    without saying so: that contracting *more* paths is better. A pin needs
    room that contraction takes away, and sometimes the answer is to contract
    less - a Wheatstone bridge with the two nodes of its top component pinned
    left draws 3x3 only from a cover of a single two-member path. The ordinary
    covers follow unchanged, so a pin that cannot be met costs nothing it did
    not cost before; and without pins nothing here changes at all.
    """
    mult = _multiplicity(edges)
    degree = {v: 0 for v in range(n)}
    for pair in simple_pairs(edges):
        for v in pair:
            degree[v] += 1

    pairs = sorted(mult)
    orders = [sorted(pairs, key=lambda p: (degree[p[0]] + degree[p[1]], p))]
    orders += _spine_orders(n, edges, pairs, degree)
    orders += _layered_orders(n, edges, pairs)

    seen, out = set(), []

    def offer(chosen):
        key = tuple(sorted(chosen))
        if chosen and key not in seen:
            seen.add(key)
            out.append(chosen)

    pinned = _side_pins(constraints)
    if pinned:
        for cap in _caps(n):
            for order in orders:
                for chords_ok in (False, True):
                    chosen = _cover(n, mult, order, chords_ok, cap, pinned)
                    offer(chosen)
                    paths = paths_of(n, chosen)
                    if len(paths) > 1:
                        for p in paths:
                            offer([edge_key(a, b) for a, b in zip(p, p[1:])])
        del out[limit:]
        seen.clear()                   # what was cut must stay reachable below
        seen.update(tuple(sorted(c)) for c in out)
        limit += len(out)

    for cap in _caps(n):
        for order in orders:
            for chords_ok in (False, True):
                offer(_cover(n, mult, order, chords_ok, cap))
                if len(out) >= limit:
                    return out
    return out


def _side_pins(constraints):
    """{node: {"left", "right"}} for the nodes pinned to a side."""
    if constraints is None:
        return {}
    out = {}
    for side, v in constraints.items():
        if side in ("left", "right"):
            out.setdefault(v, set()).add(side)
    return out


def _caps(n):
    """Path lengths to try, longest first: uncapped, then short.

    The short ones are near `sqrt(n)` and below, because a cover of k paths of
    m members each draws roughly m by k - so the squarest drawing comes from
    rows about `sqrt(n)` long, and anything shorter than 2 contracts nothing.
    """
    root = max(2, round(n ** 0.5))
    return [None] + sorted({root, 3, 2}, reverse=True)


def _spine_orders(n, edges, pairs, degree):
    """An order that tells a chain component apart from a chord across it.

    On a ladder every component has the same degree-sum, so the plain greedy
    breaks the tie on node label and can take a chord as a flat component. That
    is not a near miss: the chord is then a *long* step along the row, and the
    components it skipped become chords themselves, several at once, which
    costs a level each and is refused. The chain never gets contracted at all.

    What separates them is how far apart the two nodes are without that
    component. Take the rail out - find_rail names it structurally, and with
    it in place everything is two hops from everything - and a chain
    component's endpoints are still neighbours-but-one, while a chord's are as
    far apart as the run it skips. So: shortest way round, with the rail out
    of the picture.
    """
    rail, _excess = find_rail(n, edges)
    G = nx.Graph()
    G.add_nodes_from(range(n))
    G.add_edges_from(tuple(p) for p in simple_pairs(edges))
    if rail is not None and G.degree(rail) > 2:
        G.remove_node(rail)

    detour = {}
    for (u, v) in pairs:
        if not (G.has_node(u) and G.has_node(v) and G.has_edge(u, v)):
            continue
        G.remove_edge(u, v)
        try:
            detour[(u, v)] = nx.shortest_path_length(G, u, v)
        except nx.NetworkXNoPath:
            detour[(u, v)] = n
        G.add_edge(u, v)
    if not detour:
        return []
    return [sorted(pairs, key=lambda p: (degree[p[0]] + degree[p[1]],
                                         detour.get(p, n), p))]


def _layered_orders(n, edges, pairs):
    """Candidate pair orders that lay the topology out in layers.

    One per seed side: the seed's own components first, in the order they run
    along it, then everything else grouped by layer. Components between layers
    never pass the degree rule in _cover once the layers are taken, so the
    layers come out as the rows and the components between them as the rungs.
    """
    G = nx.Graph()
    G.add_nodes_from(range(n))
    G.add_edges_from(tuple(p) for p in simple_pairs(edges))
    out = []
    for seed in _face_sides(G):
        depth = _distance_from(G, seed)
        rank = {v: i for i, v in enumerate(seed)}
        spine = [edge_key(a, b) for a, b in zip(seed, seed[1:])]

        def key(p, depth=depth, rank=rank, spine=spine):
            a, b = p
            return (p not in spine, spine.index(p) if p in spine else 0,
                    max(depth.get(a, n), depth.get(b, n)),
                    abs(depth.get(a, n) - depth.get(b, n)),
                    rank.get(a, 0) + rank.get(b, 0), p)

        out.append(sorted(pairs, key=key))
    return out


def _face_sides(G):
    """The arcs of a face between consecutive degree-2 vertices.

    A degree-2 vertex on a face has nothing leading inward, so it is where the
    boundary turns a corner. A face with fewer than two of them has no corners
    to cut at, so the whole face is offered as one side. Only the largest few
    faces are used: a small face is a mesh cell or a shunt triangle, whose
    sides are one component long and say nothing about the shape of the
    drawing.

    Degree 1 looks like it belongs here too - a loose end is a corner in the
    same sense - but admitting it was measured to change nothing: same covers,
    same builds, same area to the cell across the whole corpus. The narrower
    rule is kept for being the simpler one, not because the wider one costs
    anything.
    """
    ok, emb = nx.check_planarity(G)
    if not ok:
        return []
    seen, faces = set(), []
    for u in emb:
        for v in emb[u]:
            if (u, v) in seen:
                continue
            face = emb.traverse_face(u, v, mark_half_edges=seen)
            if len(face) >= 3 and len(set(face)) == len(face):
                faces.append(face)
    faces.sort(key=lambda f: (-len(f), f))

    out = []
    for face in faces[:MAX_FACES]:
        corners = [i for i, v in enumerate(face) if G.degree(v) == 2]
        k = len(face)
        if len(corners) < 2:
            out.append(list(face))
            continue
        for a, b in zip(corners, corners[1:] + [corners[0] + k]):
            arc = [face[i % k] for i in range(a, b + 1)]
            if len(arc) >= 2 and len(set(arc)) == len(arc):
                out.append(arc)
    return out


def _distance_from(G, seed):
    """Hops from the seed set to every node it can reach."""
    depth = {v: 0 for v in seed}
    queue = deque(seed)
    while queue:
        x = queue.popleft()
        for y in G[x]:
            if y not in depth:
                depth[y] = depth[x] + 1
                queue.append(y)
    return depth


def paths_of(n, chosen):
    """The chosen edges as ordered node sequences - the left-to-right order
    each supernode's sub-bars will take."""
    adj = {}
    for (u, v) in chosen:
        adj.setdefault(u, []).append(v)
        adj.setdefault(v, []).append(u)
    seen, out = set(), []
    for start in sorted(adj):
        if start in seen or len(adj[start]) != 1:
            continue                       # walk from an end of the path
        path, prev, cur = [start], None, start
        seen.add(start)
        while True:
            nxt = [w for w in adj[cur] if w != prev]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            path.append(cur)
            seen.add(cur)
        out.append(path)
    return out


def contract(n, edges, paths):
    """The contracted topology, plus the maps needed to expand it again.

    Returns (m, contracted_edges, chords, super_of, members) where `super_of`
    sends an original node to its supernode index and `members` is each
    supernode's node sequence in path order. Component ids are preserved, so
    every component can be put back on the sub-bar of the node it really
    belongs to.

    `chords` are the components with both nodes in one supernode that do not
    get the grid edge between two neighbouring members. They are held back
    rather than handed to the construction, which has no way to express a
    self-loop, and arced over the row afterwards - see chords.py.

    The split is per *component*, not per node pair, and that distinction is
    the whole of it. Two touching cells have exactly one grid edge between
    them, so when a doubled series element is contracted only one of its two
    components can lie flat - but the other is an ordinary arc of span zero,
    not something to discard. Splitting on the pair discarded it, and the
    drawing that came back was of the wrong circuit; _expand's topology check
    caught that and refused, which is why a `parallel-series` ladder could not
    be drawn at all, at any labelling, under any cover.
    """
    super_of, members = {}, []
    for path in paths:
        for v in path:
            super_of[v] = len(members)
        members.append(list(path))
    for v in range(n):
        if v not in super_of:
            super_of[v] = len(members)
            members.append([v])

    lying_flat = set(horizontal_components(edges, paths).values())
    rest = [e for e in edges if e.id not in lying_flat]
    kept = [e for e in rest if super_of[e.u] != super_of[e.v]]
    chords = [e for e in rest if super_of[e.u] == super_of[e.v]]
    return len(members), kept, chords, super_of, members


def order_bundles(kept, super_of, members, flipped=()):
    """The contracted components in the order their bundles must be drawn.

    Within a bundle the layout lays parallel components out in list order, and
    once contracted they are just "n parallel edges" whose order would
    otherwise follow component id - which has nothing to do with the path, so
    the bar comes out with its members interleaved and unsplittable.

    The order has to work for **both** bars at once. Both endpoints of a
    parallel component sit in the same column, so the two bars see the bundle
    in the same left-to-right order: sorting a bundle by (rank along the lower
    path, rank along the upper path) groups the attachments by member on both
    of them simultaneously. Sorting by the *sum* of the two ranks, as this
    did, is only unambiguous when one side is a single node - a shunt bundle
    from a chain down to a rail. Two contracted paths facing each other, which
    is what stacked rows are, tie everywhere: (a0,b2), (a1,b1) and (a2,b0) all
    sum to 2, so the bundle came out interleaved and every such cover was
    rejected.

    Sorting is stable and the key leads with the supernode pair, so each
    bundle is ordered among itself and bundles keep their relative order.

    `flipped` names bundles to list back to front. A bar carries bundles on
    *both* sides, and the rotation runs round the node - up one side and back
    down the other - so two bundles meeting at one bar do not in general want
    the same list order. Listing them all forwards is right when a bar has one
    bundle, which is every ladder, and wrong for the middle row of a stack:
    there the row's rail bundle came out ascending and its bundle to the row
    above descending, so column 0 carried member 1 from below and member 5
    from above, and no candidate the construction offered could reconcile them.

    Which bundles to reverse is *not* a two-colouring, which is the obvious
    guess and is wrong: in a stack of three chains the two bundles at one bar
    have to be opposite and the two at the next bar the same, because a
    bundle's order is taken from the rank along its lower-numbered supernode,
    which is that bar for one of them and the other bar for the other. It
    depends on the drawing, so it is read off the drawing - see _build_one.
    """
    rank = _ranks(members)
    flipped = set(flipped)

    def key(e):
        a, b = super_of[e.u], super_of[e.v]
        ra, rb = rank.get(e.u, 0), rank.get(e.v, 0)
        if a > b:
            a, b, ra, rb = b, a, rb, ra
        if (a, b) in flipped:
            ra, rb = -ra, -rb
        return (a, b, ra, rb, e.id)

    return sorted(kept, key=key)


def _bundles_of(kept, super_of):
    """The supernode pairs that carry components, in a stable order."""
    out = []
    for e in kept:
        a, b = super_of[e.u], super_of[e.v]
        pair = (a, b) if a <= b else (b, a)
        if pair not in out:
            out.append(pair)
    return out


def _touching(bundles, sup):
    """How many bundles meet at this supernode."""
    return sum(1 for pair in bundles if sup in pair)


def _ungrouped(blobs, routed, edges, members):
    """The supernodes whose bar cannot be cut back up, as a set.

    Two ways it fails, and both mean the same thing: one column claims two
    different members, or the members do not come in path order along the bar.
    Reading this off the finished drawing is what makes the bundle orientation
    repairable - see _build_one.
    """
    bad = set()
    for sup, blob in blobs.items():
        group = members[sup]
        if len(group) == 1 or len({y for (_x, y) in blob.points}) > 1:
            continue
        attach = _attachments(sup, blob, routed, edges, group)
        if attach is None or _member_order(group, attach) is None:
            bad.add(sup)
    return bad


def _ranks(members):
    """{original node: its position along its supernode's path}."""
    return {v: j for group in members for j, v in enumerate(group)}


def order_hint(kept, super_of, members):
    """What each contracted supernode needs of the layout, as
    {supernode: {component id: rank along the path}}.

    Ordering the bundles is not enough on its own. A supernode with several
    bundles - which is every row but the outermost once more than one path is
    contracted - has their columns interleaved by the layout, and where a
    bundle lands relative to another is decided by the embedding and the poles,
    not by any list order. So the requirement is handed to the layout as a
    ranking term instead of hoped for: see visibility._order_cost.

    Before this, the only covers that survived expansion were the ones whose
    supernodes each had a single multi-member bundle - a lone ladder. Any two
    contracted paths facing each other, which is what a grid-like topology is,
    were rejected whatever their quality.
    """
    rank = _ranks(members)
    hint = {}
    for e in kept:
        for node in (e.u, e.v):
            sup = super_of[node]
            if len(members[sup]) > 1:
                hint.setdefault(sup, {})[e.id] = rank[node]
    return hint


def split_bar(points, members, attachments, pins=()):
    """Cut a supernode's bar into one sub-run per member, in path order.

    Returns [(node, [point, ...]), ...] or None if it cannot be done.

    The geometry of everything already drawn is untouched: a component's
    endpoint stays exactly where the layout put it, and all that changes is
    which member now owns that cell. So the only real question is whether the
    attachments fall in path order along the bar - which the embedding should
    guarantee, since contracting a path inherits its rotation and the edges
    come round grouped by member. That is checked here rather than trusted.
    """
    row = points[0][1]
    lo = min(x for (x, _y) in points)
    hi = max(x for (x, _y) in points)
    if hi - lo + 1 < len(members):
        return None                        # too narrow; caller may widen

    # Without pins a path has no inherent direction: the embedding may lay it
    # out either way round, so accept whichever it chose and flip the members
    # to match - only insisting on one rejected every chain but the shortest.
    # With a pin on a member it does have one, and the layout search already
    # chose a drawing on the strength of it, so ask the same rule it used.
    members = _member_order(members, attachments, pins)
    if members is None:
        return None                        # not grouped in path order at all
    order = {v: i for i, v in enumerate(members)}

    cuts, prev_end = [], lo - 1
    for i, v in enumerate(members):
        cols = [c for c, node in attachments.items() if node == v]
        start = prev_end + 1
        end = max(cols) if cols else start
        end = max(end, start)
        if i == len(members) - 1:
            end = hi
        else:
            # leave at least one cell for each member still to come
            end = min(end, hi - (len(members) - 1 - i))
        if end < start or (cols and min(cols) < start):
            return None
        cuts.append((v, [(x, row) for x in range(start, end + 1)]))
        prev_end = end
    if cuts[-1][1][-1][0] != hi:
        return None

    # Every member must end up owning its own attachments. Clamping a range to
    # leave room for the members after it can cut one off, and it then lands
    # inside the next member's range - so the component quietly attached to
    # the wrong node instead of the drawing being rejected.
    span = {v: (pts[0][0], pts[-1][0]) for v, pts in cuts}
    for col, node in attachments.items():
        lo_v, hi_v = span[node]
        if not lo_v <= col <= hi_v:
            return None
    return cuts


def horizontal_components(edges, paths):
    """The components that become horizontal, as {(a, b): component id}."""
    wanted = {}
    for path in paths:
        for a, b in zip(path, path[1:]):
            wanted[edge_key(a, b)] = None
    for e in edges:
        key = edge_key(e.u, e.v)
        if key in wanted and wanted[key] is None:
            wanted[key] = e.id
    return {k: v for k, v in wanted.items() if v is not None}


def build_flat_layout(n, edges, constraints, build, score):
    """Lay the topology out with some components drawn horizontally.

    `build` is the ordinary layout function, run unchanged on the contracted
    topology - this module never touches the construction itself - and `score`
    ranks two finished drawings.

    Every cover path_covers offers is laid out and the best drawing kept. A
    cover cannot be judged before it is drawn: on a bridged ladder the cover
    that estimates cheapest (three short rows, no chord) comes out at 35 cells
    and the one that estimates dearest (one row and a chord over it) at 18. So
    they are all built, capped by the search level.

    Returns (Grid, blobs, routed, report) or None when there is nothing to
    contract or no cover's expansion checks out, in which case the caller
    keeps the drawing it already had.
    """
    best = best_key = None
    for chosen in path_covers(n, edges, visibility.MAX_COVERS, constraints):
        result = _build_one(n, edges, constraints, build, chosen)
        if result is None:
            continue
        key = score(result)
        if best_key is None or key < best_key:
            best, best_key = result, key
    return best


def _build_one(n, edges, constraints, build, chosen):
    """One cover: contracted, laid out, expanded - retrying the bundle
    orientation while the drawing says which bars it got wrong.

    Which bundles have to be listed back to front is decided by the embedding,
    so it cannot be worked out beforehand (order_bundles says why the obvious
    two-colouring is not it). It can be *read off*: a bar that came out
    unsplittable names a bundle to reverse, and the next drawing is built with
    it reversed. No bundle is reversed twice and a reversal that does not leave
    fewer bad bars ends it, so a cover that already works - every ladder, and
    any topology with one contracted path - is built exactly once, and a cover
    that can never work costs one extra build rather than one per bundle.
    """
    paths = paths_of(n, chosen)
    if not paths:
        return None

    m, kept, chords, super_of, members = contract(n, edges, paths)
    horizontal = horizontal_components(edges, paths)
    bundles = _bundles_of(kept, super_of)
    cons = _lift_constraints(constraints, super_of)
    pins = pin_hint(constraints, super_of, members)

    flipped, best, fewest = set(), None, None
    for _attempt in range(len(bundles) + 1):
        ordered = order_bundles(kept, super_of, members, flipped)
        sub = [TopoEdge(e.id, super_of[e.u], super_of[e.v]) for e in ordered]
        drawing = build(m, sub, cons, order_hint(ordered, super_of, members),
                        pins)
        bad = _ungrouped(drawing[1], drawing[2], edges, members)
        if fewest is not None and len(bad) >= len(fewest):
            break        # the reversal did not help; keep the drawing before it
        best, fewest = drawing, bad
        if not bad:
            break
        # Only a bar carrying two bundles is worth reversing one of. With a
        # single bundle, reversing it just mirrors the bar, and _member_order
        # accepts a bar either way round - so the drawing would come back
        # identical. Skipping those is what keeps this from costing a build
        # per bundle on a topology it was never going to fix.
        spoiler = next((b for b in bundles
                        if b not in flipped
                        and any(sup in bad and _touching(bundles, sup) > 1
                                for sup in b)), None)
        if spoiler is None:
            break                          # nothing left worth reversing
        flipped.add(spoiler)

    return _expand(n, edges, *best, members, horizontal, chords, constraints,
                   pins)


def pin_hint(constraints, super_of, members):
    """The pins that belong to one member of a contracted row, as
    {supernode: [(side, rank along the path, path length), ...]}.

    _lift_constraints can only say "this row reaches the left edge", which a
    row meets with either end. Which end is what these say, and it is the half
    that was being lost - see visibility.row_direction. Bottom pins are not
    here because a row has one row: every member of it is on the bottom or
    none is.
    """
    if constraints is None or constraints.is_empty():
        return {}
    out = {}
    for side, v in constraints.items():
        if side == "bottom":
            continue
        group = members[super_of[v]]
        if len(group) > 1:
            out.setdefault(super_of[v], []).append((side, group.index(v), len(group)))
    return out


def _row_pins(pins, sup):
    return pins.get(sup, []) if pins else []


def _lift_constraints(constraints, super_of):
    """A pin on a node becomes a pin on its supernode while the contracted
    topology is laid out; the real one is re-measured after expansion, where
    only the right sub-bar counts. Which *end* of the row a pin wants is
    carried separately, by pin_hint, because a Constraints cannot say it."""
    if constraints is None or constraints.is_empty():
        return constraints
    return Constraints(
        bottom=None if constraints.bottom is None else super_of[constraints.bottom],
        left=tuple(dict.fromkeys(super_of[v] for v in constraints.left)),
        right=tuple(dict.fromkeys(super_of[v] for v in constraints.right)))


def _expand(n, edges, grid, blobs, routed, report, members, horizontal,
            chords, cons, pins=None):
    """Put the original nodes back: split each supernode's bar into sub-bars,
    hang the horizontal components between them, and arc the chords over.

    Nothing already drawn moves, except that a chord's levels push whatever is
    beyond them aside. A component's endpoint stays where the layout put it;
    only the label of the node owning that cell changes.
    """
    # Make room in two steps, in this order. Inserting first opens a gap in
    # the middle for a member whose neighbours' attachments are packed solid
    # against each other; widening afterwards covers whatever is still short,
    # which is the case a one-cell bar hits - nothing of it spans an
    # insertion, so only growing the ends can help it. Widening first instead
    # double-counts, and cost a column on every bar that needed both.
    spare = []
    for sup, blob in blobs.items():
        if len(members[sup]) == 1 or len({y for (_x, y) in blob.points}) > 1:
            continue
        attach = _attachments(sup, blob, routed, edges, members[sup])
        if attach is None:
            return None
        need = _spare_columns(blob.points, members[sup], attach,
                              _row_pins(pins, sup))
        if need is None:
            return None
        spare += need
    if spare:
        blobs, routed = _insert_columns(blobs, routed, sorted(spare))
        if blobs is None:
            return None

    owner, bars = {}, {}
    for sup, blob in blobs.items():
        group = members[sup]
        if len(group) == 1:
            bars[group[0]] = list(blob.points)
            for p in blob.points:
                owner[p] = group[0]
            continue
        if len({y for (_x, y) in blob.points}) > 1:
            return None                    # not a flat bar; cannot split it
        attach = _attachments(sup, blob, routed, edges, group)
        if attach is None:
            return None
        points = _widen(blob.points, group, attach, blobs, routed, sup,
                        _row_pins(pins, sup))
        if points is None:
            return None
        pieces = split_bar(points, group, attach, _row_pins(pins, sup))
        if pieces is None:
            return None
        for node, pts in pieces:
            bars[node] = pts
            for p in pts:
                owner[p] = node

    new_routed = []
    for re in routed:
        u, v = owner.get(re.path[0]), owner.get(re.path[-1])
        if u is None or v is None:
            return None
        new_routed.append(RoutedEdge(id=re.id, u=u, v=v, path=list(re.path),
                                     component_edge=re.component_edge))
    for (a, b), eid in sorted(horizontal.items(), key=lambda kv: kv[1]):
        pa, pb = bars.get(a), bars.get(b)
        if not pa or not pb:
            return None
        p, q = max(pa, key=lambda t: t[0]), min(pb, key=lambda t: t[0])
        if p[1] != q[1] or q[0] - p[0] != 1:
            p, q = max(pb, key=lambda t: t[0]), min(pa, key=lambda t: t[0])
            if p[1] != q[1] or q[0] - p[0] != 1:
                return None                # the two sub-bars are not adjacent
        # Take the ends from whoever owns those cells, not from (a, b): the
        # pair above may have been swapped to find the adjacency, and naming
        # the wrong end makes the component claim its neighbour's cell.
        new_routed.append(RoutedEdge(id=eid, u=owner[p], v=owner[q],
                                     path=[p, q], component_edge=edge_key(p, q)))

    arced = add_chords(bars, new_routed, chords)
    if arced is None:
        return None
    bars, new_routed = arced
    bars, new_routed = _normalise(bars, new_routed)

    # The expanded drawing must be of the topology that was asked for. Cheap
    # to check, and it is the invariant an expansion bug breaks first - a
    # component attaching one cell along is otherwise a perfectly valid
    # drawing of the wrong circuit.
    wanted = {e.id: {e.u, e.v} for e in edges}
    if len(new_routed) != len(edges) or \
            any(wanted.get(r.id) != {r.u, r.v} for r in new_routed):
        return None

    # A wire belongs to the node on its side of the *square*, not of its
    # midpoint. The two coincide for a straight vertical component, which is
    # all this used to see; a chord's arc is long and its square sits on the
    # flat run, so splitting at the midpoint would hand cells to the wrong node
    # and the model check would reject a perfectly good drawing.
    regions = {node: set(pts) for node, pts in bars.items()}
    for re in new_routed:
        cut = _square_index(re)
        for k, p in enumerate(re.path):
            regions.setdefault(re.u if k <= cut else re.v, set()).add(p)
    if check_model(bars, regions, [(r.id, r.u, r.v, r.path, r.component_edge)
                                   for r in new_routed]):
        return None

    width = max(x for pts in bars.values() for (x, _y) in pts) + 1
    height = max(y for pts in bars.values() for (_x, y) in pts) + 1
    lines, unmet = _constraint_report(cons or Constraints(), bars, width, height)
    warnings = [w for w in report.get("warnings", []) if "could not pin" not in w]
    warnings += [f"could not pin N{v} to the {side} border" for side, v in unmet]
    return (Grid(width=width, height=height),
            {node: Blob(node=node, points=pts) for node, pts in bars.items()},
            new_routed, {"lines": lines, "warnings": warnings})


def _square_index(re):
    """The index of the first of the two path cells the square sits between."""
    want = re.component_edge
    for k in range(len(re.path) - 1):
        if edge_key(re.path[k], re.path[k + 1]) == want:
            return k
    return (len(re.path) - 1) // 2


def _spare_columns(points, members, attachments, pins=()):
    """Where a supernode needs an empty column inserted, in current columns.

    A member with no component of its own still needs a cell, and the layout
    had no reason to leave one: a chain of six junctions carrying five shunts
    gets a five-cell bar with the attachments packed solid, so the junction
    without a shunt has nowhere to sit. Widening the ends cannot help - the
    gap is needed in the middle - so a column gets inserted there instead.
    """
    order = _member_order(members, attachments, pins)
    if order is None:
        return None
    cursor, spare = min(x for (x, _y) in points), []
    for v in order:
        cols = sorted(c for c, node in attachments.items() if node == v)
        if not cols:
            spare.append(cursor)
        elif cols[0] < cursor:
            return None                    # attachments overlap; cannot split
        else:
            cursor = cols[-1] + 1
    return spare


def _member_order(members, attachments, pins=()):
    """The members in the left-to-right order the row is laid out in, or None
    if the attachments are not grouped by member at all.

    The direction comes from visibility.row_direction - the same rule the
    layout search scored the drawing with - so the row is cut up the way the
    search assumed. Choosing it here independently is what used to put a
    pinned member on the wrong end: the search picked a drawing that met the
    pin, and the expansion then laid the row out the other way round.
    """
    rank = {v: i for i, v in enumerate(members)}
    ranks_by_x = [rank[node] for _col, node in sorted(attachments.items())]
    direction, _missed = row_direction(ranks_by_x, list(pins))
    if direction is None:
        return None
    return list(members) if direction > 0 else list(members)[::-1]


def _insert_columns(blobs, routed, inserts):
    """Insert empty columns, stretching whatever spans them.

    Every path in an orthogonal drawing runs in a single column, so a path
    only ever shifts whole. A bar that spans the insertion point has to grow
    to stay contiguous, which is what makes the new column free for exactly
    the node that needs it.
    """
    if not inserts:
        return blobs, routed

    def shift(x):
        return x + sum(1 for c in inserts if c <= x)

    new_blobs = {}
    for node, blob in blobs.items():
        rows = {y for (_x, y) in blob.points}
        if len(rows) > 1:
            return None, None
        row = rows.pop()
        xs = [shift(x) for (x, _y) in blob.points]
        new_blobs[node] = Blob(node=node,
                               points=[(x, row) for x in range(min(xs), max(xs) + 1)])

    new_routed = []
    for re in routed:
        if len({x for (x, _y) in re.path}) > 1:
            return None, None              # not a single column; cannot shift
        path = [(shift(x), y) for (x, y) in re.path]
        mid = (len(path) - 1) // 2
        new_routed.append(RoutedEdge(id=re.id, u=re.u, v=re.v, path=path,
                                     component_edge=edge_key(path[mid], path[mid + 1])))
    return new_blobs, new_routed


def _widen(points, group, attachments, blobs, routed, sup, pins=()):
    """Grow a supernode's bar until every member has a cell to sit in.

    A chain of six junctions with only five shunts contracts to a supernode
    with five attachments, so the layout gives it a five-cell bar - one short
    of the six sub-bars it has to split into.

    **Which side the cells go on is not free.** Every attachment stays exactly
    where the layout put it, so a member owning one is pinned to that column;
    only the members with no attachment of their own can be placed, and they
    have to go outside the attachments they are outside of. A T network is the
    smallest case: it contracts to a one-cell bar whose single attachment
    belongs to the *middle* member, so it needs one cell to the left and one to
    the right. Growing into whatever space happened to be free put both on the
    right, the leading member took the attachment's column, and split_bar threw
    the drawing out - which is why a T could never be drawn as a T.
    """
    row = points[0][1]
    lo = min(x for (x, _y) in points)
    hi = max(x for (x, _y) in points)

    order = _member_order(group, attachments, pins)
    if order is None:
        return None
    owners = [v for v in order if v in set(attachments.values())]
    before = order.index(owners[0]) if owners else 0
    after = len(order) - 1 - order.index(owners[-1]) if owners else 0

    # Where the attachments force the bar to reach. A member owning one is
    # pinned to its column, so the members ahead of the first owner need that
    # many cells to its left and the ones past the last owner that many to its
    # right. Anything still missing is slack, and slack may go on either side.
    left_end = min([lo] + list(attachments)) - before
    right_end = max([hi] + list(attachments)) + after
    if left_end == lo and right_end == hi and len(points) >= len(group):
        return points

    taken = {p for s, blob in blobs.items() if s != sup for p in blob.points}
    taken |= {p for re in routed for p in re.path if p not in points}
    slack = max(0, len(group) - (right_end - left_end + 1))
    for to_the_right in range(slack + 1):
        left = left_end - (slack - to_the_right)
        right = right_end + to_the_right
        if not any((x, row) in taken for x in range(left, right + 1)):
            return [(x, row) for x in range(left, right + 1)]
    return None


def _normalise(bars, routed):
    """Slide the drawing back to the origin.

    _widen may take a bar left of column 0, because which side a member's cell
    has to go on is decided by the attachments and not by where the origin
    happens to be. Translating the whole drawing cannot invalidate anything -
    every distance in it is unchanged - so the cheap answer is to let the bar
    go where it must and move everything afterwards.
    """
    xs = [x for pts in bars.values() for (x, _y) in pts]
    ys = [y for pts in bars.values() for (_x, y) in pts]
    dx, dy = min(xs + [0]), min(ys + [0])
    if not dx and not dy:
        return bars, routed
    move = lambda p: (p[0] - dx, p[1] - dy)
    return ({node: [move(p) for p in pts] for node, pts in bars.items()},
            [RoutedEdge(id=re.id, u=re.u, v=re.v,
                        path=[move(p) for p in re.path],
                        component_edge=edge_key(move(re.component_edge[0]),
                                                move(re.component_edge[1])))
             for re in routed])


def _attachments(sup, blob, routed, edges, group):
    """{column on the bar: which member that component really belongs to}, or
    None if one column is claimed by two different members.

    A bar carries components on both sides, so one column can hold two of them
    - one going up and one going down - and the bar can still be cut up, as
    long as they belong to the same member. When they do not, there is no cut
    that gives each its own node. This used to keep the last one it saw, which
    silently produced a valid drawing of the wrong circuit: on a stacked
    ladder the middle row's column 0 carried its rail component (member 1) and
    its component to the row above (member 5), and the split named one of them.
    """
    out = {}
    for re in routed:
        for end, node in ((re.path[0], re.u), (re.path[-1], re.v)):
            if node != sup or end not in blob.points:
                continue
            member = _member_of(end[0], group, edges, re.id)
            if out.setdefault(end[0], member) != member:
                return None
    return out


def _member_of(column, group, edges, eid):
    """Which member of a supernode a component really belongs to."""
    for e in edges:
        if e.id == eid:
            for v in (e.u, e.v):
                if v in group:
                    return v
    return group[0]
