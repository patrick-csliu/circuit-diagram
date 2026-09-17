"""
The test corpus, as builders: the circuit shapes worth drawing on purpose.

Random topologies prove that *something* is always drawn (rule 1). They do not
prove the drawing looks like the circuit, because a random multigraph has no
shape to recognise. These do: each family is a shape a real schematic has, with
a known right answer to measure a drawing against.

    ladder(...)     a series chain of junctions with shunt elements dropping
                    to a shared return rail - the shape of almost every
                    filter - and the ways real ones differ from the ideal
    mesh(...)       an R x C grid, which is what many ladders stacked is
    stack(...)      chains stacked over one rail: a second ladder on top of
                    the first
    bridged(...)    a ladder with chords across its chain
    end_railed(...) a chain returned to its rail at the two ends only
    bare_chain(...) chords on a chain with no rail at all

`relabel` exists because **the rail is not node 0**. Every case is emitted at
several rail positions, and anything that only passes at one labelling is
relying on the label rather than on the structure. That is not hypothetical:
it is how a stacked ladder was caught drawing 4x4 at one labelling and 8x9 at
the other two.

Both the tests and make_cases.py build from here, so a case is defined once.
"""

from .topology import TopoEdge


def edges_of(pairs):
    return [TopoEdge(i, u, v) for i, (u, v) in enumerate(pairs)]


def topology_of(spec):
    """(n, edges) from a case spec (n, pairs, pins) - where pins is the ground
    node for a grid case, or a dict of pins for a circuit or a pinned case.

    make_cases.py needs the third part to write the constraints. A caller that
    only wants to draw the topology says so with this.
    """
    n, pairs, _pins = spec
    return n, edges_of(pairs)


# --------------------------------------------------------------------------
# ladders
# --------------------------------------------------------------------------

def ladder(sections, rail=0, shunts=None, series=None, bridges=(),
           par_shunt=1, par_series=1):
    """(n, edges) for a ladder-like topology whose rail is `rail`.

    `shunts` and `series` index the junctions in order, ignoring the rail, so a
    case reads the same wherever the rail is placed.
    """
    n = sections + 1
    junctions = [j for j in range(n) if j != rail]
    picked = junctions if shunts is None else [junctions[i] for i in shunts]
    links = (range(len(junctions) - 1) if series is None else series)

    edges, i = [], 0
    for a in links:
        for _ in range(par_series):
            edges.append(TopoEdge(i, junctions[a], junctions[a + 1]))
            i += 1
    for j in picked:
        for _ in range(par_shunt):
            edges.append(TopoEdge(i, j, rail))
            i += 1
    for (a, b) in bridges:
        edges.append(TopoEdge(i, junctions[a], junctions[b]))
        i += 1
    return n, edges


LADDER_CASES = {
    "pure-3": dict(sections=3),
    "pure-5": dict(sections=5),
    "pure-8": dict(sections=8),
    # pi: shunt, series, shunt.  T: series, shunt, series.
    "pi-network": dict(sections=2),
    "t-network": dict(sections=3, shunts=[1]),
    "missing-shunt": dict(sections=6, shunts=[0, 1, 3, 4, 5]),
    "missing-series": dict(sections=6, series=[0, 1, 3, 4]),
    "one-bridge": dict(sections=6, bridges=[(0, 2)]),
    "two-bridges": dict(sections=7, bridges=[(0, 2), (3, 5)]),
    "parallel-shunts": dict(sections=5, par_shunt=2),
    "parallel-series": dict(sections=5, par_series=2),
    "shunts-only": dict(sections=5, series=[]),        # a star: no chain
    "series-only": dict(sections=5, shunts=[]),        # a chain: rail isolated
}


def ladder_rails(sections):
    """Rail positions per case: first, middle, last - enough to catch anything
    label-dependent without multiplying the suite by the node count."""
    return sorted({0, sections // 2, sections})


def series_edges(n, edges, rail):
    """The components joining two junctions - the ladder's rungs are the
    shunts, these are the chain."""
    return [e for e in edges if e.u != rail and e.v != rail]


# --------------------------------------------------------------------------
# grids: what a ladder generalises to
# --------------------------------------------------------------------------

def mesh(rows, cols):
    """An R x C mesh. Node r*cols + c sits at row r, column c."""
    at = lambda r, c: r * cols + c
    pairs = []
    for r in range(rows):
        for c in range(cols):
            if c + 1 < cols:
                pairs.append((at(r, c), at(r, c + 1)))
            if r + 1 < rows:
                pairs.append((at(r, c), at(r + 1, c)))
    return rows * cols, pairs, None


def stack(chains, length):
    """One rail with `chains` chains above it, each rung to the chain below.

    Node 0 is the rail; chain k occupies 1 + k*length .. length + k*length.
    """
    at = lambda k, i: 1 + k * length + i
    pairs = []
    for k in range(chains):
        for i in range(length):
            pairs.append((at(k - 1, i) if k else 0, at(k, i)))     # the rung
            if i + 1 < length:
                pairs.append((at(k, i), at(k, i + 1)))             # the chain
    return 1 + chains * length, pairs, 0


def bridged(length, chords):
    """A ladder of `length` chain nodes over rail 0, plus chords on the chain.

    Chords are given as 1-based positions along the chain, so (1, 3) is the
    bridging (n, n+2) a real filter has.
    """
    pairs = [(i, i + 1) for i in range(1, length)]
    pairs += [(0, i) for i in range(1, length + 1)]
    pairs += [(a, b) for a, b in chords]
    return length + 1, pairs, 0


def bare_chain(length, chords):
    """The same chords on a chain with no rail at all."""
    pairs = [(i, i + 1) for i in range(length - 1)]
    pairs += [(a, b) for a, b in chords]
    return length, pairs, None


def end_railed(length, chords):
    """A chain returned to a rail at its two ends only, plus chords.

    Crossing chords need this: a chain with a full rail and two crossing
    chords is not planar at all, so the only way to ask the question is to
    thin the rail out.
    """
    pairs = [(i, i + 1) for i in range(1, length)]
    pairs += [(0, 1), (0, length)]
    pairs += [(a, b) for a, b in chords]
    return length + 1, pairs, 0


GRID_CASES = {
    "mesh-2x4": mesh(2, 4),
    "mesh-3x3": mesh(3, 3),
    "mesh-3x4": mesh(3, 4),
    "mesh-4x4": mesh(4, 4),
    "stack-2x5": stack(2, 5),
    "stack-3x4": stack(3, 4),
    "one-bridge": bridged(6, [(1, 3)]),
    "two-bridges": bridged(7, [(1, 3), (4, 6)]),
    "three-bridges": bridged(8, [(1, 3), (4, 6), (6, 8)]),
    "nested-bridges": bridged(6, [(1, 5), (2, 4)]),
    "crossing-bridges": end_railed(6, [(1, 4), (2, 5)]),
    "bridge-no-rail": bare_chain(7, [(0, 2), (3, 5)]),
}

GRID_SHIFTS = (0, 1, 3)


# --------------------------------------------------------------------------
# named circuits: real schematics, written the way an engineer would
# --------------------------------------------------------------------------

# Wheatstone bridge with its source. Nodes: 0 = top (source +), 1 = left
# midpoint, 2 = right midpoint, 3 = bottom (source -, ground).
#
#     V1 0-3   R1 0-1   R2 1-3   R3 0-2   R4 2-3   Rg 1-2  (the bridge arm)
#
# It joins every pair of its four nodes, so it is K4 - which makes it the
# same topology as the lattice network, e.g. this netlist:
#
#     V1 a-b   L1 a-c   L2 b-d   C1 a-d   C2 b-c   RL c-d
#
# Only one is kept, since a second copy under other labels would test nothing
# the corpus's relabelled families do not already.
#
# Pinned: ground at the bottom, and both nodes of the bridge arm Rg (N1, N2) on
# the *same* side. That pairing is the hard one - a row has only one left end,
# so the two cannot share a contracted row, and the drawing has to find another
# way to bring both to the edge. It came out 4x4 with nothing flat before
# pins were carried through contraction; a 3x3 drawing meets all three.
WHEATSTONE_BRIDGE = (4, [(0, 3), (0, 1), (1, 3), (0, 2), (2, 3), (1, 2)],
                     dict(bottom=3, left=(1, 2)))

# The name is the file name: cases/circuits/<name>.json, drawn to
# out/svg/<name>.svg with the name in the drawing's title.
CIRCUIT_CASES = {
    "wheatstone-bridge": WHEATSTONE_BRIDGE,
}


# --------------------------------------------------------------------------
# pinned: the families above, with the pins a real schematic would have
# --------------------------------------------------------------------------

def _pairs(n_edges):
    n, edges = n_edges
    return n, [(e.u, e.v) for e in edges]


def _with(n_pairs, **pins):
    return (*n_pairs, pins)


# Each is an existing shape with the ports and ground a circuit designer would
# pin: a filter's input on the left and output on the right, or its source
# (input and return) both on the left. Every one of these is met by the shape's
# own best drawing, so pinning should cost nothing - which is the property
# these exist to check, at several labellings.
_stack = stack(2, 5)
PINNED_CASES = {
    # a 5-section ladder: junctions 1..5, rail 0
    "ladder-two-port": _with(_pairs(ladder(5)), bottom=0, left=(1,), right=(5,)),
    "ladder-source-left": _with(_pairs(ladder(5)), left=(1, 0)),
    # pi network: junctions 1, 2 over rail 0
    "pi-two-port": _with(_pairs(ladder(2)), bottom=0, left=(1,), right=(2,)),
    # two bridges across a 7-section chain
    "bridged-two-port": _with(_pairs(ladder(7, bridges=[(0, 2), (3, 5)])),
                              bottom=0, left=(1,), right=(7,)),
    # every series element doubled
    "parallel-series-source-left": _with(_pairs(ladder(5, par_series=2)),
                                         left=(1, 0)),
    # opposite corners of a mesh
    "mesh-3x3-corners": _with(mesh(3, 3)[:2], left=(0,), right=(8,)),
    # a ladder on a ladder: rail below, the top chain's two ends as ports
    "stack-2x5-ports": _with(_stack[:2], bottom=0, left=(6,), right=(10,)),
}

PINNED_SHIFTS = (0, 1, 3)


def relabel(n, pairs, ground, shift):
    """Rotate every label by `shift`, so the same topology arrives with its
    rail somewhere else entirely."""
    move = lambda v: (v + shift) % n
    return (n, [(move(u), move(v)) for u, v in pairs],
            None if ground is None else move(ground))


def relabel_pins(n, pins, shift):
    """The same rotation applied to a pins dict, so a relabelled case still
    pins the node it pinned before."""
    move = lambda v: (v + shift) % n
    out = {}
    for side, value in pins.items():
        if value is None:
            out[side] = None
        elif isinstance(value, int):
            out[side] = move(value)
        else:
            out[side] = tuple(move(v) for v in value)
    return out
