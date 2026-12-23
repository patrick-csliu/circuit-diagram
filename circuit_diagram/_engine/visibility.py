"""
Visibility-representation layout for a circuit topology.

Why this and not classic orthogonal graph drawing: this project's model is
that a topology *node* is a connected region of grid points, and a
*component* is the single grid edge where two regions touch. A visibility
representation matches that model directly rather than approximately:

    node       -> a horizontal bar (a run of grid points in one row)
    component  -> a vertical segment between two bars
    shunt      -> several vertical segments between the same two bars,
                   i.e. a ladder, with no special-casing
    series     -> a single straight vertical column, likewise

Construction (Tamassia & Tollis 1986), all linear time and deterministic:

    1. planarity gate (caller's job - see orthogonal.py)
    2. augment the simple graph to biconnected while staying planar
    3. st-number it, orient every edge low->high: a planar st-graph
    4. Y(v) = longest path from s in the primal
       X(e) = longest path from s* in the dual (outer face split s*/t*)
    5. bar for v at row Y(v) spanning its incident columns; edge e is a
       vertical segment in column X(e)

Boundary constraints (ground / port conventions) are not a separate mechanism
bolted on top: the construction already decides all three borders, so pinning
a node to one is a choice *inside* it - see the Constraints docstring below.

Coordinates are doubled on both axes so that two regions never end up on
adjacent grid points without a component between them (in the plane a
visibility representation only needs segments not to *overlap*; on a grid,
merely *touching* would falsely imply a connection). A safe compaction pass
afterwards takes back the slack wherever removing a row or column provably
keeps every invariant.
"""

import random
from dataclasses import dataclass, field
from itertools import zip_longest

import networkx as nx


class LayoutError(Exception):
    """Raised only when a construction invariant fails - i.e. a bug."""


# Search budget. The outer face and the pole pair fix the left-to-right order
# of the whole drawing, and compact_x freezes that order, so a branch on the
# wrong side of a node can only be moved by laying out a different candidate.
# Searching them is therefore the single biggest lever on how tight a drawing
# comes out - measured over a 59-topology sample, widening this search cut
# total area by 29% and total drawn length by 19%.
#
# The budget is a *count*, never a time limit: topology files exist so that a
# drawing can be reproduced exactly, and a wall-clock cutoff would make the
# same topology draw differently on a busy machine.
SEARCH_EMBEDDINGS = 4          # biconnectivity augmentations to try
MAX_CANDIDATES = 1200          # total candidates laid out, across embeddings
# Path covers tried - see contracted.path_covers. Deliberately *not*
# part of the search level: unlike the two above it is a threshold rather than
# a quality dial. Below about ten whole cases are lost rather than drawn a
# little larger - a chorded chain comes out 4x6 instead of 4x3 - and above
# twelve nothing improves at all. Measured over ladders/ and grids/: 6 gives
# area 1058, 10 gives 1029, and 12 through 20 all give 1026, while the time
# keeps climbing (70s, 108s, 131s, 175s). So: twelve.
#
# Random topologies are insensitive to it either way, because they run out of
# *distinct* covers long before the cap; it is the small, regular ones that
# have many covers worth trying.
MAX_COVERS = 12

# Constraints get more augmentations than the search level allows, because
# finding one that puts the pinned nodes on a common face is a feasibility
# question, not a quality one - see build_layout.
MAX_AUGMENTATION_TRIES = 12

# The level in force, by name, for the stages that keep a budget of their own
# (compact.py). The defaults above are the thorough level's.
SEARCH_LEVEL = "thorough"

SEARCH_LEVELS = {
    "fast": (1, 48),
    "balanced": (2, 300),
    "thorough": (4, 1200),
}


def set_search_level(name):
    """fast / balanced / thorough - see SEARCH_LEVELS."""
    global SEARCH_EMBEDDINGS, MAX_CANDIDATES, SEARCH_LEVEL
    if name not in SEARCH_LEVELS:
        raise ValueError(
            f"unknown search level {name!r}; expected one of "
            f"{', '.join(sorted(SEARCH_LEVELS))}"
        )
    SEARCH_EMBEDDINGS, MAX_CANDIDATES = SEARCH_LEVELS[name]
    SEARCH_LEVEL = name


# --------------------------------------------------------------------------
# boundary constraints
#
# Pinning a node to a border is not a new mechanism bolted onto the layout -
# the visibility construction already decides all three borders, so each
# constraint is just a choice inside it:
#
#   bottom  Y is the longest path from s and every vertex has a path to t, so
#           Y(t) > Y(v) for every other v: the sink pole is alone on the
#           bottom row. "Pin to the bottom" means "be t".
#   left    col[i] = X[left face of i], and an edge whose left face is the
#           outer face gets s*, i.e. column 0. Every vertex on the outer
#           face's left path therefore has an incident component at column 0.
#   right   not symmetric - col keys off the *left* face, so a right-border
#           vertex has no guaranteed column. Its bar is widened to the right
#           border afterwards instead (see _apply_constraints).
# --------------------------------------------------------------------------

MAX_PER_SIDE = 2


@dataclass(frozen=True)
class Constraints:
    """bottom: at most one node, pinned to the bottom row. left/right: at most
    MAX_PER_SIDE nodes each, each of which need only reach its border at a
    single point.

    One node may hold several pins at once - a ground that is also the left
    and the right port is an ordinary circuit. It costs the construction
    nothing: the bottom node is the sink pole, and the sink lies on *both*
    arcs of the outer face, so the arc filter accepts it unchanged. Pinning a
    node to all three sides is what draws a full-width ground rail, and it is
    now drawn only when it was actually asked for."""

    bottom: int = None
    left: tuple = field(default_factory=tuple)
    right: tuple = field(default_factory=tuple)

    def is_empty(self):
        return self.bottom is None and not self.left and not self.right

    def items(self):
        """(side, node) in reporting order."""
        out = []
        if self.bottom is not None:
            out.append(("bottom", self.bottom))
        out.extend(("left", v) for v in self.left)
        out.extend(("right", v) for v in self.right)
        return out

    def nodes(self):
        """Distinct pinned nodes, in reporting order. items() keeps the
        repeats so the report prints one line per pin; this does not, because
        its callers - the co-facial virtual vertex and the warning text - want
        each node once."""
        return list(dict.fromkeys(v for _side, v in self.items()))

    def validate(self, n=None):
        """Raises ValueError on a mis-stated constraint. These are settings
        mistakes, not topology problems, so they fail loudly and early rather
        than turning into a warning about an undrawable request. n=None checks
        everything that does not depend on the node count, so a caller can
        reject a bad setting before generating a topology for it."""
        if len(self.left) > MAX_PER_SIDE or len(self.right) > MAX_PER_SIDE:
            raise ValueError(
                f"at most {MAX_PER_SIDE} nodes may be pinned to each side "
                f"(got left={list(self.left)}, right={list(self.right)})"
            )
        for side, v in self.items():
            if not isinstance(v, int) or v < 0:
                raise ValueError(f"{side} constraint names {v!r}, which is not a node index")
            if n is not None and v >= n:
                raise ValueError(f"{side} constraint names N{v}, outside 0..{n - 1}")
        # A node may hold pins on several sides; listing it twice on the *same*
        # side is just a typo, and would silently eat that side's budget.
        for side, listed in (("left", self.left), ("right", self.right)):
            for v in listed:
                if list(listed).count(v) > 1:
                    raise ValueError(f"N{v} is listed more than once on the {side}")

    def to_dict(self):
        d = {}
        if self.bottom is not None:
            d["bottom"] = self.bottom
        if self.left:
            d["left"] = list(self.left)
        if self.right:
            d["right"] = list(self.right)
        return d

    @classmethod
    def from_dict(cls, d):
        if not d:
            return cls()
        return cls(bottom=d.get("bottom"),
                   left=tuple(d.get("left", ())),
                   right=tuple(d.get("right", ())))


# --------------------------------------------------------------------------
# planar multigraph with an explicit rotation system
#
# networkx cannot embed multigraphs, so the rotation system is built here:
# take the embedding of the underlying simple graph and splice each parallel
# component in beside its representative. The copies of one bundle must
# appear in mirrored order at the two endpoints - any other interleaving is
# not a planar embedding (checked: with 3 parallel edges an unmirrored
# rotation traces a single face of size 6, so V-E+F = 0, not 2).
# --------------------------------------------------------------------------

class PlanarMultigraph:
    def __init__(self):
        self.edges = []       # list of (u, v, real_edge_id or None)
        self.rotation = {}    # vertex -> [half-edge, ...] in CCW order

    def origin(self, h):
        i, side = h
        u, v, _ = self.edges[i]
        return u if side == 0 else v

    def target(self, h):
        i, side = h
        u, v, _ = self.edges[i]
        return v if side == 0 else u

    @staticmethod
    def twin(h):
        i, side = h
        return (i, 1 - side)

    def trace_faces(self):
        """Returns (faces, face_of) where faces[i] is a list of half-edges
        and face_of maps each half-edge to its face index.

        Rule: the next half-edge of a face after h is the CCW successor of
        twin(h) in the rotation at its origin - the same convention
        networkx's own traverse_face uses.
        """
        pos = {}
        for v, hs in self.rotation.items():
            for k, h in enumerate(hs):
                pos[h] = k

        def ccw_succ(h):
            hs = self.rotation[self.origin(h)]
            return hs[(pos[h] + 1) % len(hs)]

        faces, face_of = [], {}
        for v, hs in self.rotation.items():
            for start in hs:
                if start in face_of:
                    continue
                idx = len(faces)
                face = []
                h = start
                while True:
                    face.append(h)
                    face_of[h] = idx
                    h = ccw_succ(self.twin(h))
                    if h == start:
                        break
                faces.append(face)
        return faces, face_of

    def mirror(self):
        """The reflected embedding: reverse every rotation list. This is the
        only way to swap which side of the drawing a node ends up on - once
        the poles are fixed, the outer face's two arcs are fixed with them,
        so satisfying a right-side constraint often needs the mirror."""
        m = PlanarMultigraph()
        m.edges = list(self.edges)
        m.rotation = {v: list(reversed(hs)) for v, hs in self.rotation.items()}
        return m

    def check_euler(self):
        """Returns (faces, face_of), having verified V-E+F=2."""
        faces, face_of = self.trace_faces()
        v = len(self.rotation)
        e = len(self.edges)
        f = len(faces)
        if v - e + f != 2:
            raise LayoutError(f"rotation system is not a planar embedding: V-E+F={v-e+f}")
        return faces, face_of


def build_multigraph(simple_graph, embedding, bundles):
    """bundles: {frozenset((u,v)): [real_edge_id or None, ...]} - one entry
    per parallel component between that pair (None marks an edge added only
    to make the graph biconnected)."""
    pmg = PlanarMultigraph()
    index_of_pair = {}
    for pair, ids in bundles.items():
        u, v = sorted(pair)
        idxs = []
        for rid in ids:
            idxs.append(len(pmg.edges))
            pmg.edges.append((u, v, rid))
        index_of_pair[pair] = idxs

    data = embedding.get_data()
    for v in simple_graph.nodes():
        rot = []
        for w in data[v]:
            pair = frozenset((v, w))
            if pair not in index_of_pair:
                # the embedding may cover a larger graph - notably the virtual
                # vertex used to force nodes onto a common face. Skipping its
                # half-edges here *is* deleting that vertex, and deleting a
                # vertex from a planar embedding leaves a planar embedding
                # (check_euler re-verifies that).
                continue
            idxs = index_of_pair[pair]
            if v > w:                      # mirror at the larger endpoint
                idxs = list(reversed(idxs))
            for i in idxs:
                a, _b, _r = pmg.edges[i]
                rot.append((i, 0 if a == v else 1))
        pmg.rotation[v] = rot
    return pmg


# --------------------------------------------------------------------------
# planar biconnectivity augmentation
#
# st-numbering needs a biconnected graph, and these topologies are a
# spanning tree plus a few extras, so cut vertices and bridges are the norm.
# Rather than hand-rolling face-chord insertion, add edges between different
# blocks and simply re-test planarity - the graphs here are small enough
# that this is free, and "still planar" is then true by construction rather
# than by argument.
# --------------------------------------------------------------------------

def _cofacial_star(G, cofacial):
    """G plus one virtual vertex joined to every node in `cofacial`."""
    H = G.copy()
    virtual = max(G.nodes()) + 1
    for v in cofacial:
        H.add_edge(virtual, v)
    return H, virtual


def cofacial_possible(G, cofacial):
    """Can some planar embedding of G put all of `cofacial` on one face?

    Yes exactly when G plus a virtual vertex joined to all of them is still
    planar: that vertex needs to reach all of them without crossings, which
    is possible iff they share a face. The same construction then *builds*
    the embedding - embed the augmented graph and delete the virtual vertex,
    and the faces around it merge into one face carrying all of them.
    """
    if len(cofacial) < 2:
        return True
    H, _virtual = _cofacial_star(G, cofacial)
    return nx.check_planarity(H)[0]


def augment_to_biconnected(simple_graph, rng=None, cofacial=()):
    """Returns (augmented_graph, added_pairs).

    rng, when given, shuffles the order the joins are tried in. Which edges
    get added decides the face structure, and therefore which nodes can reach
    a border - so a constrained layout re-rolls this rather than accepting the
    first augmentation's faces as final. rng=None keeps the deterministic
    order, which is what every unconstrained drawing uses.

    cofacial, when given, restricts the joins to ones that keep those nodes
    able to share a face. Without it the augmentation is free to wall a node
    off from the outside - a tree has a single face containing every node,
    and only the dummy edges can shut one out - which is what made most
    constraints unsatisfiable before.
    """
    G = simple_graph.copy()
    added = []
    if G.number_of_nodes() < 3:
        return G, added

    def order(items):
        items = sorted(items)
        if rng is not None:
            rng.shuffle(items)
        return items

    def join_two_blocks(keep_cofacial):
        """Add one edge between two different blocks - that strictly reduces
        the block count. Returns the pair added, or None."""
        blocks = [sorted(b) for b in nx.biconnected_components(G)]
        # A biconnected component needs an edge, so nx never reports a
        # degree-0 node and it would be left out of every join: the graph
        # never became biconnected, every embedding attempt raised, and a
        # topology with one isolated node alongside any edge failed to draw
        # at all. Each one is its own block.
        blocks += [[v] for v in sorted(G.nodes()) if G.degree(v) == 0]
        if rng is not None:
            rng.shuffle(blocks)
        for i in range(len(blocks)):
            for j in range(i + 1, len(blocks)):
                for a in order(blocks[i]):
                    for b in order(blocks[j]):
                        if a == b or G.has_edge(a, b):
                            continue
                        G.add_edge(a, b)
                        ok = nx.check_planarity(G)[0]
                        if ok and keep_cofacial:
                            ok = cofacial_possible(G, cofacial)
                        if ok:
                            return frozenset((a, b))
                        G.remove_edge(a, b)
        return None

    while not nx.is_biconnected(G):
        pair = join_two_blocks(bool(cofacial)) if cofacial else None
        if pair is None:
            # Nothing keeps the constrained nodes co-facial, so drop that
            # requirement for this join rather than fail to draw at all.
            pair = join_two_blocks(False)
        if pair is None:
            raise LayoutError("could not augment to biconnected while staying planar")
        added.append(pair)
    return G, added


# --------------------------------------------------------------------------
# st-numbering
#
# Greedy: grow a prefix S from s, always picking a vertex that keeps the
# unplaced remainder connected (so everything placed still has a later
# neighbour) and that itself still has a later neighbour. Every biconnected
# graph admits an st-numbering for any (s,t); this realises one. The result
# is validated by is_valid_st before use, so a bad pick surfaces loudly
# rather than silently producing a broken drawing.
# --------------------------------------------------------------------------

def st_numbering(G, s, t):
    nodes = set(G.nodes())
    order = [s]
    placed = {s}
    while len(order) < len(nodes) - 1:
        frontier = sorted({w for v in placed for w in G[v]} - placed - {t})
        chosen = None
        for v in frontier:
            rest = nodes - placed - {v}
            if not rest:
                continue
            if not any(w in rest for w in G[v]):
                continue
            if not nx.is_connected(G.subgraph(rest)):
                continue
            chosen = v
            break
        if chosen is None:
            return None
        order.append(chosen)
        placed.add(chosen)
    order.append(t)
    return {v: i for i, v in enumerate(order)}


def is_valid_st(G, num, s, t):
    for v in G:
        if v in (s, t):
            continue
        nbrs = list(G[v])
        if not any(num[w] < num[v] for w in nbrs):
            return False
        if not any(num[w] > num[v] for w in nbrs):
            return False
    return True


# --------------------------------------------------------------------------
# the visibility construction itself
# --------------------------------------------------------------------------

def _longest_paths(dag, sources):
    val = {v: 0 for v in dag}
    for v in nx.topological_sort(dag):
        for w in dag.successors(v):
            if val[v] + 1 > val[w]:
                val[w] = val[v] + 1
    return val


def compute_visibility(pmg, num, s, t, faces=None, face_of=None, outer=None):
    """Returns (Y, col) - Y[v] is the vertex's row, col[edge_index] its
    column, both before the x2 scaling.

    faces/face_of may be passed in when the caller has already traced them
    (the candidate search traces once per embedding, not once per pole pair).
    outer names which face to put on the outside; without it, the first face
    carrying both poles is used. Which face is outer is exactly what decides
    who ends up on the left and right borders, so a constrained search picks
    it deliberately.
    """
    if faces is None or face_of is None:
        faces, face_of = pmg.check_euler()

    # orient every edge low -> high by st-number
    oriented = []
    for i, (u, v, _rid) in enumerate(pmg.edges):
        a, b = (u, v) if num[u] < num[v] else (v, u)
        oriented.append((a, b))

    primal = nx.DiGraph()
    primal.add_nodes_from(pmg.rotation)
    for (a, b) in oriented:
        primal.add_edge(a, b)
    if not nx.is_directed_acyclic_graph(primal):
        raise LayoutError("st-orientation is not acyclic")
    Y = _longest_paths(primal, [s])

    # the outer face must carry both poles; splitting it into s* / t* is
    # what makes the dual acyclic (without the split the dual of a bundle
    # of parallel edges is a directed cycle).
    def carries_poles(idx):
        verts = {pmg.origin(h) for h in faces[idx]}
        return s in verts and t in verts

    if outer is None:
        outer = next((idx for idx in range(len(faces)) if carries_poles(idx)), None)
        if outer is None:
            raise LayoutError("no face carries both poles")
    elif not carries_poles(outer):
        raise LayoutError(f"chosen outer face {outer} does not carry both poles")

    S_STAR, T_STAR = ("s*",), ("t*",)

    def left_of(i):
        a, _b = oriented[i]
        h = (i, 0) if pmg.edges[i][0] == a else (i, 1)
        return face_of[h]

    def right_of(i):
        return face_of[pmg.twin((i, 0) if pmg.edges[i][0] == oriented[i][0] else (i, 1))]

    dual = nx.DiGraph()
    for idx in range(len(faces)):
        if idx != outer:
            dual.add_node(idx)
    dual.add_node(S_STAR)
    dual.add_node(T_STAR)

    edge_left = {}
    for i in range(len(pmg.edges)):
        lf, rf = left_of(i), right_of(i)
        lnode = S_STAR if lf == outer else lf
        rnode = T_STAR if rf == outer else rf
        edge_left[i] = lnode
        dual.add_edge(lnode, rnode)

    if not nx.is_directed_acyclic_graph(dual):
        raise LayoutError("dual of the st-graph is not acyclic")
    X = _longest_paths(dual, [S_STAR])

    col = {i: X[edge_left[i]] for i in range(len(pmg.edges))}
    return Y, col


# --------------------------------------------------------------------------
# emitting the grid model, and checking it
# --------------------------------------------------------------------------

def emit_geometry(pmg, Y, col, scale=1):
    """Place real components only (edges added purely for biconnectivity are
    dropped here, and each bar is trimmed to span just its real incident
    columns - shrinking a bar can never create an overlap, so the trim is
    safe and takes back the space the dummies used).

    Returns (bar_row, bar_span, segments) with segments a list of
    (real_edge_id, u, v, column, row_top, row_bottom).
    """
    segments = []
    incident_cols = {v: [] for v in pmg.rotation}
    for i, (u, v, rid) in enumerate(pmg.edges):
        if rid is None:
            continue
        a, b = (u, v) if Y[u] < Y[v] else (v, u)
        c = col[i] * scale
        segments.append((rid, a, b, c, Y[a] * scale, Y[b] * scale))
        incident_cols[a].append(c)
        incident_cols[b].append(c)

    bar_row, bar_span = {}, {}
    for v, cols in incident_cols.items():
        if not cols:
            continue
        bar_row[v] = Y[v] * scale
        bar_span[v] = (min(cols), max(cols))
    return bar_row, bar_span, segments


def materialize(bar_row, bar_span, segments):
    """Turn the geometry into the point-level model: each node's region, and
    each component's path with the one grid edge that carries its square."""
    regions = {v: set() for v in bar_row}
    bars = {}
    for v, (lo, hi) in bar_span.items():
        pts = [(x, bar_row[v]) for x in range(lo, hi + 1)]
        bars[v] = pts
        regions[v].update(pts)

    routed = []
    for (rid, a, b, c, y_top, y_bot) in segments:
        path = [(c, y) for y in range(y_top, y_bot + 1)]
        n_edges = len(path) - 1
        mid = n_edges // 2
        comp = (path[mid], path[mid + 1])
        for k, p in enumerate(path):
            regions[a if k <= mid else b].add(p)
        routed.append((rid, a, b, path, comp))
    return bars, regions, routed


def _arc_sides(cycle, s, t):
    """Split a face's vertex cycle at the two poles.

    In a planar st-graph every face has exactly one source and one sink on
    its boundary, so the outer face boundary is precisely two directed s->t
    paths. trace_faces already walks a face as a *directed* closed walk
    (origin of the next half-edge is the target of the previous), so the arc
    running forward from s to t is the left path and the arc running forward
    from t back to s is the right path - no geometry needed to know which is
    which. Both poles sit on both borders, so both are included in each side.
    """
    i, j = cycle.index(s), cycle.index(t)
    k = len(cycle)

    def walk(a, b):
        out, x = set(), a
        while x != b:
            out.add(cycle[x])
            x = (x + 1) % k
        out.add(cycle[b])
        return out

    return walk(i, j), walk(j, i)


def _candidates(base, cons, limit):
    """Every (embedding, outer face, s, t) worth laying out, as a list of
    (pmg, faces, face_of, s, t, outer).

    Which face is the outer one and which vertices are the poles is the whole
    degree of freedom in this construction - it fixes the left-to-right order
    of everything, and compact_x deliberately freezes that order. So a branch
    sitting on the wrong side of a node cannot be slid across afterwards; the
    only way to get it there is to lay out the candidate that puts it there.
    That is why this enumerates rather than picks.

    When constraints are given, the arc filter keeps only the tuples that
    provably satisfy them, which is far cheaper than laying them all out and
    measuring. Without constraints every tuple is a candidate.
    """
    out = []
    want_left, want_right = set(cons.left), set(cons.right)
    constrained = not cons.is_empty()
    for pmg in (base, base.mirror()):
        faces, face_of = pmg.check_euler()
        for fi, face in enumerate(faces):
            cycle = [pmg.origin(h) for h in face]
            if len(set(cycle)) != len(cycle):
                continue                        # not a simple cycle; skip
            verts = set(cycle)
            if constrained:
                if not (want_left | want_right) <= verts:
                    continue
                if cons.bottom is not None and cons.bottom not in verts:
                    continue
            sinks = [cons.bottom] if (constrained and cons.bottom is not None) else cycle
            for t in sinks:
                for s in cycle:
                    if s == t:
                        continue
                    if constrained:
                        left, right = _arc_sides(cycle, s, t)
                        if not (want_left <= left and want_right <= right):
                            continue
                    out.append((pmg, faces, face_of, s, t, fi))
                    if len(out) >= limit:
                        return out
    return out


def _build_embedding(simple, by_pair, rng=None, cofacial=()):
    """(augmented graph, planar multigraph with its rotation system).

    With `cofacial`, the embedding is taken from the graph plus a virtual
    vertex joined to all of those nodes, and that vertex is then deleted
    (build_multigraph skips half-edges it has no real edge for). Deleting it
    merges the faces around it into a single face carrying every one of them
    - so instead of hoping networkx's arbitrary embedding happens to put the
    constrained nodes on a common face, this constructs one that does.
    """
    augmented, added = augment_to_biconnected(simple, rng, cofacial)
    bundles = {pair: [e.id for e in es] for pair, es in by_pair.items()}
    for pair in added:
        bundles[pair] = [None]

    source = augmented
    if len(cofacial) >= 2:
        starred, _virtual = _cofacial_star(augmented, cofacial)
        if nx.check_planarity(starred)[0]:
            source = starred

    is_planar, embedding = nx.check_planarity(source)
    if not is_planar:
        raise LayoutError("augmented graph is not planar - should be impossible")
    pmg = build_multigraph(augmented, embedding, bundles)
    pmg.check_euler()
    return augmented, pmg


def _spec_key(spec):
    """Names a candidate by what it is rather than by object identity.

    A candidate's embedding may be the mirror of the base one, and the mirror
    is built fresh each time candidates are listed, so two listings of the
    same candidate hold different objects. The outer face's vertex cycle tells
    an embedding from its mirror - it runs the other way round - and together
    with the augmentation and the poles it fixes the candidate.
    """
    augmented, (pmg, faces, _face_of, s, t, outer) = spec
    return (id(augmented), s, t, tuple(pmg.origin(h) for h in faces[outer]))


def _collect(embeddings, cons):
    """Candidates from every embedding, interleaved and capped at
    MAX_CANDIDATES in total.

    Round-robin rather than concatenate-and-truncate: one embedding can easily
    offer more candidates than the whole budget, and taking them in order
    would spend it all on that embedding and never look at the others - which
    is exactly the narrowness this search exists to fix. The cap is a count so
    that a given topology always draws the same way.
    """
    per = [[(aug, spec) for spec in _candidates(pmg, cons, MAX_CANDIDATES)]
           for (aug, pmg) in embeddings]
    out = []
    for row in zip_longest(*per):
        for item in row:
            if item is not None:
                out.append(item)
                if len(out) >= MAX_CANDIDATES:
                    return out
    return out


def _score(bars, segments):
    """(area, total drawn length) for a finished drawing.

    Length is wire plus bar: it is what "this node runs too far across the
    sheet" actually measures, and it is what separates layouts that occupy
    the same grid. Area still comes first.
    """
    width = max(x for pts in bars.values() for (x, _y) in pts) + 1
    height = max(y for pts in bars.values() for (_x, y) in pts) + 1
    wire = sum(abs(yb - yt) for (_r, _a, _b, _c, yt, yb) in segments)
    bar = sum(len(pts) - 1 for pts in bars.values())
    return width * height, wire + bar


def _apply_constraints(geom, cons):
    """Widen the constrained nodes' bars out to their borders, keeping each
    widening only when the full model check still passes.

    This runs last, after compaction: compact_x re-derives every bar from its
    incident components and would simply undo it. It is also what covers the
    two cases the candidate filter cannot promise on its own - the right
    border (columns key off the *left* face, so there is no guaranteed
    rightmost column) and a left-arc node whose column-0 edges were all
    biconnectivity dummies that emit_geometry dropped.

    Widening a bar never grows the drawing: every target is already inside
    the existing extent. It can only fail by colliding with something, which
    check_model catches, and then the un-widened bar - already valid - stays.
    """
    bar_row, bar_span, segments = geom
    width = max(hi for (_lo, hi) in bar_span.values()) + 1

    # The bottom node is deliberately *not* widened. Being the sink pole it is
    # already alone on the bottom row, so the constraint is met without help,
    # and stretching it across the sheet only draws rail under parts of the
    # circuit it is not connected to. A rail should span what it serves.
    targets = []
    targets.extend((v, 0, None) for v in cons.left)
    targets.extend((v, None, width - 1) for v in cons.right)

    for (v, lo, hi) in targets:
        if v not in bar_span:
            continue
        cur_lo, cur_hi = bar_span[v]
        want = (cur_lo if lo is None else min(cur_lo, lo),
                cur_hi if hi is None else max(cur_hi, hi))
        if want == (cur_lo, cur_hi):
            continue
        trial = dict(bar_span)
        trial[v] = want
        bars, regions, routed = materialize(bar_row, trial, segments)
        if check_model(bars, regions, routed):
            continue                            # leave it; the report says so
        bar_span = trial
    return bar_row, bar_span, segments


def _constraint_report(cons, bars, width, height):
    """Measure the finished drawing against what was asked for, rather than
    asserting the construction worked. Returns (lines, unmet) where a line is
    (side, node, ok, detail)."""
    lines, unmet = [], []
    for side, v in cons.items():
        pts = bars.get(v)
        if not pts:
            lines.append((side, v, False, "node has no components, so no bar"))
            unmet.append((side, v))
            continue
        xs = [x for (x, _y) in pts]
        ys = [y for (_x, y) in pts]
        if side == "bottom":
            ok = max(ys) == height - 1
            detail = f"row {max(ys)} of {height - 1}, cols {min(xs)}-{max(xs)}"
        elif side == "left":
            ok = min(xs) == 0
            detail = f"col {min(xs)}, row {ys[0]}"
        else:
            ok = max(xs) == width - 1
            detail = f"col {max(xs)} of {width - 1}, row {ys[0]}"
        lines.append((side, v, ok, detail))
        if not ok:
            unmet.append((side, v))
    return lines, unmet


def build_layout(n, edges, constraints=None, order_hint=None, pin_hint=None):
    """Top-level entry. `edges` are objects with .id/.u/.v (see
    circuitdraw.topology.TopoEdge). Returns (bars, routed, width, height, report)
    where bars maps node -> list of grid points and routed is a list of
    (edge_id, u, v, path, component_edge), path running from u's side to
    v's side.

    Enumerates (embedding, outer face, s, t) - see _candidates for why that
    tuple is the whole degree of freedom - lays every one of them out, and
    keeps the best finished drawing by (constraints met, area, total length).

    Constraints never cost a drawing. If the arc filter finds nothing, or
    nothing it finds lays out, the search falls back to the unfiltered
    candidates and the report says what could not be honoured.

    `order_hint` is an optional {node: {edge_id: rank}} asking for a node's
    components to come out along its bar in rank order - see _order_cost. It
    only adds a term to the ranking, so it can steer the search but never cost
    a drawing. Callers that do not care leave it out and score exactly as
    before.

    `pin_hint` is an optional {node: [(side, rank, length), ...]}: pins that
    belong to one *member* of a node standing for a whole row, which the
    row-level pin in `constraints` cannot express - see row_direction.
    """
    cons = constraints or Constraints()
    cons.validate(n)
    warnings = []

    if not edges:
        bars = {v: [(v, 0)] for v in range(n)}
        lines, _unmet = _constraint_report(cons, bars, max(n, 1), 1)
        return bars, [], max(n, 1), 1, {"lines": lines, "warnings": warnings}

    simple = nx.Graph()
    simple.add_nodes_from(range(n))
    by_pair = {}
    for e in edges:
        by_pair.setdefault(frozenset((e.u, e.v)), []).append(e)
        simple.add_edge(e.u, e.v)

    cofacial = tuple(cons.nodes())
    edge_by_id = {e.id: e for e in edges}

    # Each augmentation is a different set of dummy edges, so a different face
    # structure and a different embedding - a second, independent source of
    # candidates on top of each embedding's own faces and its mirror. It also
    # matters for constraints: a badly chosen dummy edge can bury a node the
    # real topology has right on its boundary (a tree has a single face
    # containing every node, and only the augmentation can shut one out).
    embeddings = []
    for attempt in range(SEARCH_EMBEDDINGS):
        rng = None if attempt == 0 else random.Random(attempt)
        try:
            embeddings.append(_build_embedding(simple, by_pair, rng, cofacial))
        except LayoutError:
            continue
    if not embeddings:
        raise LayoutError("could not build any planar embedding")

    specs = _collect(embeddings, cons)

    # Keep re-rolling the augmentation while the constraints have nowhere to
    # go. This is a *feasibility* search, not a quality one, so it runs past
    # the search level's embedding count: which dummy edges get added decides
    # the face structure, and a single bad choice can wall a node off from the
    # outside that the real topology has right on its boundary. Capping this
    # at the search level cost a third of the satisfiable constrained cases.
    if not specs and not cons.is_empty():
        for attempt in range(SEARCH_EMBEDDINGS, MAX_AUGMENTATION_TRIES):
            try:
                extra = _build_embedding(simple, by_pair, random.Random(attempt), cofacial)
            except LayoutError:
                continue
            specs = _collect([extra], cons)
            if specs:
                embeddings.append(extra)
                break

    constrained = bool(specs) and not cons.is_empty()
    if not specs:
        warnings.append(
            "no outer face puts N" + ", N".join(str(v) for v in cons.nodes()) +
            " on the borders together, so the constraints were dropped. "
            f"({MAX_AUGMENTATION_TRIES} biconnectivity augmentations were tried, "
            "each with its embedding and that embedding's mirror - but not "
            "every planar embedding, so this is 'not found', not a proof that "
            "it is impossible.)"
        )
        specs = _collect(embeddings, Constraints())
    extras = []
    if specs and constrained:
        # The arc filter is a sufficient test, not a necessary one. It keeps the
        # candidates whose outer face *guarantees* a pinned node reaches its
        # border, but a node can reach it without that guarantee - a row that
        # spans the whole drawing touches both sides whichever face path it
        # lies on. Keeping only the filtered candidates threw such drawings
        # away: a 4x4 mesh with one node pinned left had exactly the pinned 4x4
        # drawing among the unfiltered candidates, and came out 42 cells.
        #
        # So the filtered candidates go first and the rest follow. Every one is
        # scored by the pins it actually meets, measured on the finished
        # drawing, so a candidate the filter would have refused can only win
        # by genuinely meeting them.
        #
        # The rest are always searched, not only when the filtered candidates
        # miss a pin. Searching them only then was tried, to save time, and it
        # lost a drawing: a filtered candidate can meet every pin and still be
        # larger than one the filter refused.
        have = {_spec_key(spec) for spec in specs}
        extras = [spec for spec in _collect(embeddings, Constraints())
                  if _spec_key(spec) not in have]

    # Compact *every* candidate and keep the best finished drawing. Ranking
    # candidates on their uncompacted size and compacting only the winner is
    # what this used to do, and it was throwing away the good layouts - the
    # uncompacted size turns out to be a poor predictor of the compacted one.
    # st_numbering is the expensive part and is cached per (graph, s, t),
    # which is what makes enumerating this many candidates affordable.
    num_cache = {}
    best = best_geom = best_key = None
    for batch in (specs, extras):
        for (augmented, (pm, faces, face_of, s, t, outer)) in batch:
            key = (id(augmented), s, t)
            if key not in num_cache:
                num = st_numbering(augmented, s, t)
                if num is not None and not is_valid_st(augmented, num, s, t):
                    num = None
                num_cache[key] = num
            num = num_cache[key]
            if num is None:
                continue
            try:
                Y, col = compute_visibility(pm, num, s, t, faces, face_of, outer)
                geom = emit_geometry(pm, Y, col)
            except LayoutError:
                continue

            geom = _tighten(geom, cons if constrained else None)
            cand_key, finished = _finish(geom, cons, constrained, order_hint, pin_hint)
            if cand_key is None:
                continue
            if best_key is None or cand_key < best_key:
                best_key, best_geom = cand_key, geom
                best = finished

    if best is not None:
        # The winner gets the settle pass - see _tighten's docstring for why
        # it is not run on every candidate. It can only improve or tie, and
        # the un-settled drawing is already valid, so it is kept if the
        # settled one somehow scores worse.
        geom = _tighten(best_geom, cons if constrained else None, settle=True)
        cand_key, finished = _finish(geom, cons, constrained, order_hint, pin_hint)
        if cand_key is not None and cand_key <= best_key:
            best, best_key = finished, cand_key

    if best is None and constrained:
        # Rule 1 outranks the constraints: retry with the unconstrained
        # candidates rather than fail to draw. The constraints are still
        # reported against the drawing that comes back, so the user sees
        # which ones the fallback happens to satisfy anyway.
        warnings.append("no constrained layout was valid; drew unconstrained instead")
        bars, routed, width, height, report = build_layout(n, edges, Constraints(),
                                                           order_hint, pin_hint)
        lines, unmet = _constraint_report(cons, bars, width, height)
        warnings.extend(f"could not pin N{v} to the {side} border" for side, v in unmet)
        return bars, routed, width, height, {"lines": lines,
                                             "warnings": warnings + report["warnings"]}

    if best is None:
        raise LayoutError("no pole pair produced a valid drawing")

    bars, routed_raw, width, height = best
    lines, unmet = _constraint_report(cons, bars, width, height)
    for side, v in unmet:
        warnings.append(f"could not pin N{v} to the {side} border")

    bars, width, height = _place_isolated(bars, routed_raw, n, width, height)

    routed = []
    for (rid, a, _b, path, comp) in routed_raw:
        e = edge_by_id[rid]
        pts = path if a == e.u else list(reversed(path))
        routed.append((e.id, e.u, e.v, pts, comp))
    return bars, routed, width, height, {"lines": lines, "warnings": warnings}


def _place_isolated(bars, routed, n, width, height):
    """Give every node with no components a point of its own.

    emit_geometry drops a node that no component touches, because it derives a
    bar from incident columns and there are none. The node then vanishes from
    its own drawing - no region, no label - which a topology with no edges at
    all does not do, so the behaviour was inconsistent as well as wrong.
    They go in free cells, extending the grid only if there is no room.
    """
    missing = [v for v in range(n) if v not in bars]
    if not missing:
        return bars, width, height
    taken = {p for pts in bars.values() for p in pts}
    taken |= {p for (_r, _a, _b, path, _c) in routed for p in path}

    free = (p for p in ((x, y) for y in range(height) for x in range(width))
            if p not in taken)
    bars = dict(bars)
    for v in missing:
        spot = next(free, None)
        if spot is None:
            spot = (width, 0)
            width += 1
        bars[v] = [spot]
        taken.add(spot)
    return bars, max(width, 1), max(height, 1)


def _finish(geom, cons, constrained, order_hint=None, pin_hint=None):
    """Apply the boundary extension, validate, and score. Returns
    ((out of order, unmet, area, length), (bars, routed, width, height)), or
    (None, None) if the drawing does not check out.

    `unmet` counts member pins a row's direction misses as well as the pins
    `constraints` can see - see row_direction for why they are different."""
    if constrained:
        geom = _apply_constraints(geom, cons)
    bars, regions, routed = materialize(*geom)
    if check_model(bars, regions, routed):
        return None, None
    area, length = _score(bars, geom[2])
    width = max(x for pts in bars.values() for (x, _y) in pts) + 1
    height = max(y for pts in bars.values() for (_x, y) in pts) + 1
    _lines, unmet = _constraint_report(cons, bars, width, height)
    missed = _member_pins_missed(order_hint, pin_hint, routed, set(unmet))
    return ((_order_cost(order_hint, routed), len(unmet) + missed, area, length),
            (bars, routed, width, height))


def row_ranks(ranks, node, routed):
    """The ranks of a row's components, read left to right along its bar.

    `ranks` is {edge_id: rank} for the components of one contracted node:
    the position, along its path, of the member each component belongs to.
    """
    seen = []
    for (rid, a, b, path, _comp) in routed:
        if rid not in ranks:
            continue
        if a == node:
            seen.append((path[0][0], ranks[rid]))
        if b == node:
            seen.append((path[-1][0], ranks[rid]))
    return [r for _x, r in sorted(seen)]


def row_direction(ranks_by_x, pins):
    """Which way a contracted row runs, and how many of its member pins that
    misses: (+1 or -1, missed), or (None, len(pins)) if the components are not
    grouped by member at all.

    A row laid out **ascending** has its path's first member at the left end
    and its last at the right; **descending** is the mirror. The components
    along the bar allow one direction, the other, or - when they do not decide
    it, as with a single component - both.

    Without pins either allowed direction is as good as the other, and that is
    what the rest of this pipeline assumed: "a bar has no inherent direction".
    A pin on one **member** breaks that. "N6 on the right" is met only if the
    row runs so that N6 is its right-hand end, and a row that merely reaches
    the right edge with N6 at its other end misses it. Lifting the pin onto the
    whole row - which is all `Constraints` can say about a contracted node -
    lost exactly that, so the search oriented rows without looking at their
    pins and the pinned member landed on the wrong end: a ladder with its
    source pinned left came out backwards, and a mesh with one node pinned
    right grew from 16 cells to 60.

    A pin on a member in the *middle* of a path can never be met, whichever way
    the row runs. That is correct rather than a special case.

    Both the layout search and the expansion that cuts the row back into its
    members use this one function, so the direction the search scored is the
    direction the expansion lays out. On a tie it prefers ascending, which is
    what both did before pins were considered, so an unpinned drawing is laid
    out exactly as it always was.
    """
    allowed = [d for d, order in ((1, ranks_by_x), (-1, ranks_by_x[::-1]))
               if _sorted(order)]
    if not allowed:
        return None, len(pins)
    best = min(allowed, key=lambda d: _pins_missed_running(d, pins))
    return best, _pins_missed_running(best, pins)


def _pins_missed_running(direction, pins):
    missed = 0
    for side, rank, length in pins:
        left_end, right_end = (0, length - 1) if direction > 0 else (length - 1, 0)
        if rank != (left_end if side == "left" else right_end):
            missed += 1
    return missed


def _member_pins_missed(order_hint, pin_hint, routed, unmet):
    """Member pins a candidate's row directions miss, counted only where the
    row itself reaches the edge - a row that does not is already an unmet pin
    in `constraints`, and counting it twice would rank candidates unfairly."""
    if not pin_hint:
        return 0
    missed = 0
    for node, pins in pin_hint.items():
        ranks = row_ranks((order_hint or {}).get(node, {}), node, routed)
        direction, _ = row_direction(ranks, pins)
        live = [p for p in pins if (p[0], node) not in unmet]
        missed += (len(live) if direction is None
                   else _pins_missed_running(direction, live))
    return missed


def _order_cost(order_hint, routed):
    """How many hinted nodes got their components in the wrong order.

    A caller that has contracted several nodes into one needs that node's
    components to arrive along its bar grouped by which original node they
    really belong to, in path order - otherwise the bar cannot be cut back up
    again. Which face is outer and which vertices are the poles is what fixes
    that order (see _candidates), so it is not something the caller can
    arrange afterwards or the construction can be asked for directly; the only
    way to get it is to lay out a candidate that has it. Hence a ranking term
    rather than a constraint: the search already enumerates the candidates, and
    this makes the ones with the right order win.

    A bar has no inherent direction, so either way round counts as ordered.
    """
    if not order_hint:
        return 0
    bad = 0
    for node, ranks in order_hint.items():
        order = row_ranks(ranks, node, routed)
        if not (_sorted(order) or _sorted(order[::-1])):
            bad += 1
    return bad


def _sorted(seq):
    return all(a <= b for a, b in zip(seq, seq[1:]))


def _unmet_count(geom, cons):
    """How many constraints the finished drawing would miss, measured after
    the boundary extension that would be applied anyway."""
    if cons is None or cons.is_empty():
        return 0
    bars, _regions, _routed = materialize(*_apply_constraints(geom, cons))
    width = max(x for pts in bars.values() for (x, _y) in pts) + 1
    height = max(y for pts in bars.values() for (_x, y) in pts) + 1
    _lines, unmet = _constraint_report(cons, bars, width, height)
    return len(unmet)


def _tighten(geom, cons=None, settle=False):
    """Alternate the per-component column compaction with whole-line removal
    until neither gains anything. Every step is only kept when the full model
    check still passes, so tightening can improve a drawing but never break
    one - the layout handed in is already valid and is the floor.

    `settle` adds settle_y to the steps. It is off while the search compares
    candidates and on only for the winner: settling shortens wires without
    shrinking the grid, so it hardly moves the ranking, and it is by far the
    most expensive step - running it per candidate instead of once took the
    slowest drawing in the sample from 6 seconds to 44.

    With constraints, a step must also not cost a border. Compaction is what
    takes them away: the candidate search puts a node on the boundary, then
    merging two rows to save height moves another node in beside it and the
    node is no longer on the edge of the sheet. A node the user pinned to
    ground or to a port is worth more than a row, so those steps are refused.
    """
    best = geom
    best_bars, _r, _ro = materialize(*best)
    best_score = _score(best_bars, best[2])
    best_unmet = _unmet_count(best, cons)
    steps = (compact_x, compact_y, lambda *g: compact(*g))
    if settle:
        steps = (compact_x, compact_y,
                 lambda *g: settle_y(*g, cons=cons), lambda *g: compact(*g))
    for _ in range(8):
        improved = False
        for step in steps:
            cand = step(*best)
            bars, regions, routed = materialize(*cand)
            if check_model(bars, regions, routed):
                continue
            unmet = _unmet_count(cand, cons)
            if unmet > best_unmet:
                continue
            score = _score(bars, cand[2])
            if score < best_score:
                best, best_score, best_unmet, improved = cand, score, unmet, True
        if not improved:
            break
    return best


def _solve_difference_constraints(n_vars, constraints):
    """constraints are (a, b, w) meaning x[b] - x[a] >= w. Returns the
    pointwise-minimal non-negative solution by longest path, or None if the
    system is infeasible.

    Zero-weight cycles are legitimate here (they just force two variables
    equal), so strongly connected components are condensed rather than
    treated as an error; only a *positive* cycle is genuinely infeasible.
    """
    g = nx.DiGraph()
    g.add_nodes_from(range(n_vars))
    for (a, b, w) in constraints:
        if a == b:
            if w > 0:
                return None
            continue
        if g.has_edge(a, b):
            g[a][b]["w"] = max(g[a][b]["w"], w)
        else:
            g.add_edge(a, b, w=w)

    if nx.is_directed_acyclic_graph(g):
        val = {i: 0 for i in range(n_vars)}
        for u in nx.topological_sort(g):
            for v in g.successors(u):
                val[v] = max(val[v], val[u] + g[u][v]["w"])
        return [val[i] for i in range(n_vars)]

    cond = nx.condensation(g)
    member = {}
    for cn, data in cond.nodes(data=True):
        for m in data["members"]:
            member[m] = cn
    for (a, b, d) in g.edges(data=True):
        if member[a] == member[b] and d["w"] > 0:
            return None

    cg = nx.DiGraph()
    cg.add_nodes_from(cond.nodes())
    for (a, b, d) in g.edges(data=True):
        ca, cb = member[a], member[b]
        if ca == cb:
            continue
        if cg.has_edge(ca, cb):
            cg[ca][cb]["w"] = max(cg[ca][cb]["w"], d["w"])
        else:
            cg.add_edge(ca, cb, w=d["w"])
    val = {c: 0 for c in cg}
    for c in nx.topological_sort(cg):
        for d2 in cg.successors(c):
            val[d2] = max(val[d2], val[c] + cg[c][d2]["w"])
    return [val[member[i]] for i in range(n_vars)]


def compact_x(bar_row, bar_span, segments):
    """One-dimensional compaction of the columns, by longest path on a
    constraint graph - the classical approach, and exact for the current
    left-to-right ordering.

    A component is a vertical segment, so its column is a single variable.
    Bars are derived, so their identity is pinned from the drawing we
    already have: for node v, its leftmost and rightmost incident components
    define the bar, and every other incident component is constrained to lie
    between them. Keeping the ordering fixed is deliberate - it preserves
    the embedding, and it is what turns "pass to the left of or the right of
    this bar" from a disjunction into a plain longest-path problem.
    """
    m = len(segments)
    if m == 0:
        return bar_row, bar_span, segments

    incident = {}
    for i, (_rid, a, b, _c, _yt, _yb) in enumerate(segments):
        incident.setdefault(a, []).append(i)
        incident.setdefault(b, []).append(i)
    lmin = {v: min(idxs, key=lambda i: segments[i][3]) for v, idxs in incident.items()}
    rmax = {v: max(idxs, key=lambda i: segments[i][3]) for v, idxs in incident.items()}

    cons = []
    for v, idxs in incident.items():
        for i in idxs:
            cons.append((lmin[v], i, 0))
            cons.append((i, rmax[v], 0))

    rows = {}
    for v, y in bar_row.items():
        rows.setdefault(y, []).append(("bar", v))
    for i, (_rid, _a, _b, _c, yt, yb) in enumerate(segments):
        lo, hi = min(yt, yb), max(yt, yb)
        for y in range(lo + 1, hi):            # strictly passing through
            rows.setdefault(y, []).append(("seg", i))

    def left_var(o):
        return lmin[o[1]] if o[0] == "bar" else o[1]

    def right_var(o):
        return rmax[o[1]] if o[0] == "bar" else o[1]

    def cur_left(o):
        return bar_span[o[1]][0] if o[0] == "bar" else segments[o[1]][3]

    for _y, objs in rows.items():
        objs.sort(key=cur_left)
        for k in range(len(objs) - 1):
            cons.append((right_var(objs[k]), left_var(objs[k + 1]), 1))

    # Components that would occupy the same grid edge must sit in different
    # columns. Two parallel components between neighbouring bars pass
    # through no interior row at all, so the row constraints above say
    # nothing about them - without this a whole bundle collapses onto one
    # edge, which is exactly how a K-component ladder degenerated to 1 wide.
    gaps = {}
    for i, (_rid, _a, _b, _c, yt, yb) in enumerate(segments):
        lo, hi = min(yt, yb), max(yt, yb)
        for y in range(lo, hi):                # the grid edge from y to y+1
            gaps.setdefault(y, []).append(i)
    for _y, idxs in gaps.items():
        idxs.sort(key=lambda i: segments[i][3])
        for k in range(len(idxs) - 1):
            cons.append((idxs[k], idxs[k + 1], 1))

    sol = _solve_difference_constraints(m, cons)
    if sol is None:
        return bar_row, bar_span, segments

    new_segments = [(rid, a, b, sol[i], yt, yb)
                    for i, (rid, a, b, _c, yt, yb) in enumerate(segments)]
    new_span = {v: (sol[lmin[v]], sol[rmax[v]]) for v in incident}
    return dict(bar_row), new_span, new_segments


def compact_y(bar_row, bar_span, segments):
    """The mirror image of compact_x: the variables are the bar rows, and
    objects are grouped per column instead of per row. Each component still
    needs one grid edge of its own, so its two bars stay at least one row
    apart. Two blocks that meet at a shared bar may touch (that shared point
    is the same node); otherwise they need a row between them."""
    nodes = sorted(bar_row)
    if not nodes or not segments:
        return bar_row, bar_span, segments
    idx = {v: i for i, v in enumerate(nodes)}

    cons = [(idx[a], idx[b], 1) for (_rid, a, b, _c, _yt, _yb) in segments]

    cols = {}
    for i, (_rid, _a, _b, c, _yt, _yb) in enumerate(segments):
        cols.setdefault(c, {"bars": [], "segs": []})["segs"].append(i)
    for v, (lo, hi) in bar_span.items():
        for x in range(lo, hi + 1):
            cols.setdefault(x, {"bars": [], "segs": []})["bars"].append(v)

    for _x, d in cols.items():
        endpoints = set()
        for i in d["segs"]:
            endpoints.add(segments[i][1])
            endpoints.add(segments[i][2])
        blocks = []
        for i in d["segs"]:
            _rid, a, b, _c, yt, yb = segments[i]
            blocks.append((yt, yb, a, b))
        for v in d["bars"]:
            if v in endpoints:
                continue                        # already inside a segment's block
            blocks.append((bar_row[v], bar_row[v], v, v))
        blocks.sort()
        for k in range(len(blocks) - 1):
            above, below = blocks[k], blocks[k + 1]
            shared = above[3] == below[2]
            cons.append((idx[above[3]], idx[below[2]], 0 if shared else 1))

    sol = _solve_difference_constraints(len(nodes), cons)
    if sol is None:
        return bar_row, bar_span, segments

    new_row = {v: sol[idx[v]] for v in nodes}
    new_segments = [(rid, a, b, c, new_row[a], new_row[b])
                    for (rid, a, b, c, _yt, _yb) in segments]
    return new_row, dict(bar_span), new_segments


def settle_y(bar_row, bar_span, segments, cons=None):
    """Pull each node to the row that makes its own wires shortest.

    compact_y solves for the *pointwise-minimal* row assignment, which pushes
    every node as far up as it will go. That is the wrong objective for
    anything hanging off a rail below it: the node ends up floating several
    rows above the only thing it connects to, with long wires reaching down.
    The gap is widest for nodes the augmentation gave dummy edges to, because
    emit_geometry drops those edges afterwards and leaves the node at a row
    only the vanished edge justified.

    Each node's feasible window falls straight out of its incident segments,
    and every row in it is tried. Moves are validated one at a time with
    check_model rather than expressed as constraints, which is what lets this
    notice a collision a row/column constraint system does not model - a bar
    that would land on top of another bar in the row it wants.

    Moves are also checked against `cons` one at a time. A node settling down
    can take the column another node needs to reach its border - so checking
    only at the end would throw away a whole sweep because one move in it cost
    a pin, losing the good moves along with the bad one.
    """
    if not segments:
        return bar_row, bar_span, segments
    base_unmet = _unmet_count((bar_row, bar_span, segments), cons)

    def move(rows, segs, v, y):
        rows = dict(rows)
        rows[v] = y
        return rows, [(rid, a, b, c, rows[a], rows[b])
                      for (rid, a, b, c, _yt, _yb) in segs]

    def wire(segs, v=None):
        return sum(abs(yb - yt) for (_r, a, b, _c, yt, yb) in segs
                   if v is None or v in (a, b))

    changed = True
    while changed:
        changed = False
        for v in sorted(bar_row):
            above = [bar_row[a] + 1 for (_r, a, b, _c, _t, _o) in segments if b == v]
            below = [bar_row[b] - 1 for (_r, a, b, _c, _t, _o) in segments if a == v]
            lo = max(above) if above else bar_row[v]
            hi = min(below) if below else bar_row[v]
            best = None
            for y in range(lo, hi + 1):
                if y == bar_row[v]:
                    continue
                rows, segs = move(bar_row, segments, v, y)
                bars, regions, routed = materialize(rows, bar_span, segs)
                if check_model(bars, regions, routed):
                    continue
                if _unmet_count((rows, bar_span, segs), cons) > base_unmet:
                    continue
                length = wire(segs, v)
                if length < wire(segments, v) and (best is None or length < best[0]):
                    best = (length, rows, segs)
            if best is not None:
                _l, bar_row, segments = best
                changed = True
    return bar_row, dict(bar_span), segments


def _remove_row(bar_row, bar_span, segments, y):
    br = {v: (r - 1 if r > y else r) for v, r in bar_row.items()}
    segs = [(rid, a, b, c,
             yt - 1 if yt > y else yt,
             yb - 1 if yb > y else yb)
            for (rid, a, b, c, yt, yb) in segments]
    return br, dict(bar_span), segs


def _remove_col(bar_row, bar_span, segments, x):
    bs = {v: (lo - 1 if lo > x else lo, hi - 1 if hi > x else hi)
          for v, (lo, hi) in bar_span.items()}
    segs = [(rid, a, b, c - 1 if c > x else c, yt, yb)
            for (rid, a, b, c, yt, yb) in segments]
    return dict(bar_row), bs, segs


def compact(bar_row, bar_span, segments):
    """Take back the slack the x2 scaling left, one row/column at a time,
    keeping a removal only when the full model check still passes. Validated
    rather than argued: whatever survives is provably still correct."""
    changed = True
    while changed:
        changed = False
        for remove, axis_values in (
            (_remove_row, sorted({y for (_r, _a, _b, _c, yt, yb) in segments
                                  for y in (yt, yb)} |
                                 {y for r in segments for y in range(r[4], r[5] + 1)},
                                 reverse=True)),
            (_remove_col, sorted({c for (_r, _a, _b, c, _yt, _yb) in segments} |
                                 {x for (lo, hi) in bar_span.values()
                                  for x in range(lo, hi + 1)}, reverse=True)),
        ):
            for val in axis_values:
                if remove is _remove_row and val in set(bar_row.values()):
                    continue
                if remove is _remove_col and val in {s[3] for s in segments}:
                    continue
                br, bs, segs = remove(bar_row, bar_span, segments, val)
                bars, regions, routed = materialize(br, bs, segs)
                if not check_model(bars, regions, routed):
                    bar_row, bar_span, segments = br, bs, segs
                    changed = True
                    break
            if changed:
                break
    return bar_row, bar_span, segments


def check_model(bars, regions, routed):
    """Full correctness check for this project's model. Returns a list of
    problem strings (empty means correct).

    The one hard requirement is that no grid point is claimed by two nodes.
    That also rules out crossings on its own: on a grid, two wires can only
    cross by sharing a point.

    Two different nodes running along *adjacent* grid lines is explicitly
    allowed. Nothing is drawn between them, so the picture stays unambiguous
    (different colours, a clear gap), and real schematics route adjacent nets
    like this constantly. Forbidding it was what forced every component onto
    every other column and made drawings twice as wide as they need to be.
    """
    problems = []

    owner = {}
    for v, pts in regions.items():
        for p in pts:
            if p in owner and owner[p] != v:
                problems.append(f"point {p} claimed by nodes {owner[p]} and {v}")
            owner[p] = v

    # No two components may share a grid edge. Without this, compaction is
    # free to stack every component of a bundle onto the same edge: the
    # region check alone still passes (all the upper points belong to one
    # node, all the lower ones to the other), but the picture would draw
    # every square on top of every other.
    used_edges = {}
    for (rid, _a, _b, path, _comp) in routed:
        for k in range(len(path) - 1):
            p, q = path[k], path[k + 1]
            key = (p, q) if p <= q else (q, p)
            if key in used_edges:
                problems.append(f"components {used_edges[key]} and {rid} share grid edge {key}")
            used_edges[key] = rid

    for (rid, a, b, path, comp) in routed:
        if path[0] not in bars.get(a, []):
            problems.append(f"component {rid} does not start on node {a}'s bar")
        if path[-1] not in bars.get(b, []):
            problems.append(f"component {rid} does not end on node {b}'s bar")
        if abs(comp[0][0] - comp[1][0]) + abs(comp[0][1] - comp[1][1]) != 1:
            problems.append(f"component {rid} does not sit on a single grid edge")
    return problems
