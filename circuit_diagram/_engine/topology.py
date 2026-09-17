"""
The topology itself: what one is, how a random one is made, and how one is
written to and read back from a file.

A topology is a multigraph - `n` nodes and a list of TopoEdge, with any number
of parallel components between the same two nodes. It says who is connected to
whom and nothing about where anything goes; every question about shape belongs
to a layout module.

Saving and loading sit here beside the generator because that is what makes a
generated topology reproducible independently of the generator's own
randomness: `--seed` reproduces a run, a topology file reproduces a *drawing*
even after the generator changes.
"""

import json
from dataclasses import dataclass

from .visibility import Constraints

import json
from dataclasses import dataclass




@dataclass
class TopoEdge:
    id: int
    u: int
    v: int


def generate_topology(node_range, total_edge_range, mult_range, rng):
    """Build a random connected multigraph with directly controllable size.

    node_range       - (min, max) inclusive: number of topology nodes.
    total_edge_range - (min, max) inclusive: target total component count.
        Best-effort: a connected topology needs at least one component per
        spanning-tree pair, and every connected pair's own component count
        is bounded by mult_range - so the achievable total is clamped
        between (n-1)*mult_range[0] and C(n,2)*mult_range[1]. The actual
        achieved total is whatever generate_topology() returns via
        len(edges); it won't always match the request exactly.
    mult_range        - (min, max) inclusive: number of parallel components
        ("shunt" group) allowed between any two connected nodes.
    Returns (n_nodes, list[TopoEdge]).
    """
    n = rng.randint(*node_range)
    n = max(n, 1)

    m_lo, m_hi = mult_range
    m_lo = max(m_lo, 1)
    m_hi = max(m_hi, m_lo)

    target_total = rng.randint(*total_edge_range)

    # Random spanning tree -> guarantees the topology is connected.
    order = list(range(n))
    rng.shuffle(order)
    tree_pairs = []
    tree_set = set()
    for i in range(1, n):
        j = order[rng.randrange(i)]
        pair = frozenset((order[i], j))
        tree_pairs.append(pair)
        tree_set.add(pair)

    mult = {pair: rng.randint(m_lo, m_hi) for pair in tree_pairs}
    running_total = sum(mult.values())

    # Extra (non-tree) pairs, added in random order, until the requested
    # total is reached or every possible pair is used up.
    extra_candidates = [
        frozenset((a, b)) for a in range(n) for b in range(a + 1, n)
        if frozenset((a, b)) not in tree_set
    ]
    rng.shuffle(extra_candidates)
    for pair in extra_candidates:
        if running_total >= target_total:
            break
        mult[pair] = rng.randint(m_lo, m_hi)
        running_total += mult[pair]

    edges = []
    eid = 0
    for pair, count in mult.items():
        u, v = tuple(pair)
        for _ in range(count):
            edges.append(TopoEdge(eid, u, v))
            eid += 1
    return n, edges


# ---- saving and loading -------------------------------------------------
#
# A seed alone only reproduces a run for as long as generate_topology stays
# byte-for-byte identical. A topology file is the topology itself, so a case
# worth keeping - a bug, an awkward shape, a hand-written test - survives any
# change to the generator. Edge ids are implicit in list order, which makes
# the round trip exact.
# --------------------------------------------------------------------------

TOPOLOGY_FORMAT_VERSION = 1


def save_topology(path, n, edges, seed=None, constraints=None):
    ordered = sorted(edges, key=lambda e: e.id)
    placeholder = "\x00edges\x00"
    doc = {
        "version": TOPOLOGY_FORMAT_VERSION,
        "seed": seed,
        "nodes": n,
        "edges": placeholder,
    }
    if constraints is not None and not constraints.is_empty():
        doc["constraints"] = constraints.to_dict()

    # One component per line. json.dump(indent=2) would spread every [u, v]
    # over four lines, and this file is meant to be read and hand-edited.
    text = json.dumps(doc, indent=2)
    compact = "[\n" + ",\n".join(f"    [{e.u}, {e.v}]" for e in ordered) + "\n  ]"
    text = text.replace(json.dumps(placeholder), compact)

    with open(path, "w", encoding="utf-8") as f:
        f.write(text + "\n")


def load_topology(path):
    """Returns (n, edges, seed, constraints). Raises ValueError with a
    pointed message on anything malformed - a topology file is meant to be
    hand-editable, so it has to say what is wrong with it."""
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)

    version = doc.get("version")
    if version != TOPOLOGY_FORMAT_VERSION:
        raise ValueError(
            f"{path}: unsupported topology format version {version!r} "
            f"(this build writes version {TOPOLOGY_FORMAT_VERSION})"
        )

    n = doc.get("nodes")
    if not isinstance(n, int) or n < 1:
        raise ValueError(f"{path}: 'nodes' must be a positive integer, got {n!r}")

    raw = doc.get("edges")
    if not isinstance(raw, list):
        raise ValueError(f"{path}: 'edges' must be a list of [u, v] pairs")

    edges = []
    for i, pair in enumerate(raw):
        if not (isinstance(pair, list) and len(pair) == 2):
            raise ValueError(f"{path}: edge {i} is {pair!r}, expected a [u, v] pair")
        u, v = pair
        for label, x in (("u", u), ("v", v)):
            if not isinstance(x, int) or not (0 <= x < n):
                raise ValueError(f"{path}: edge {i} has {label}={x!r}, outside 0..{n - 1}")
        if u == v:
            raise ValueError(f"{path}: edge {i} is a self-loop ({u}-{v}); not part of this model")
        edges.append(TopoEdge(i, u, v))

    constraints = Constraints.from_dict(doc.get("constraints"))
    return n, edges, doc.get("seed"), constraints


