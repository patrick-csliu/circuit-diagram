"""
Questions about a topology that are answered before any drawing exists.

    check_planar_topology - can this be drawn without crossings at all?
    find_rail             - which node behaves like a ladder's return rail?
    rail_excess           - how far from a bare chain the rest of it is

The planarity gate is the project's one hard refusal: a non-planar topology is
reported with the Kuratowski subdivision that proves it, and nothing is drawn.
Everything else in the project is best-effort by comparison.
"""

import networkx as nx

from .model import simple_pairs


def _simple_graph(n, edges):
    G = nx.Graph()
    G.add_nodes_from(range(n))
    G.add_edges_from(tuple(p) for p in simple_pairs(edges))
    return G


def check_planar_topology(n, edges):
    """Returns (is_planar, detail). detail is None when planar, otherwise the
    list of edges of a Kuratowski (K5/K3,3) subdivision proving non-planarity.

    Parallel components never affect planarity, so the test runs on the simple
    topology.
    """
    is_planar, cert = nx.check_planarity(_simple_graph(n, edges),
                                         counterexample=True)
    if is_planar:
        return True, None
    return False, list(cert.edges())


def rail_excess(n, edges, v):
    """How far from a bare chain the topology is once node `v` is removed.

    A ladder network is a series chain of junctions with shunt elements
    dropping to a shared rail, so removing the rail should leave (close to) a
    path. `sum(max(0, degree - 2))` is 0 for a clean ladder; a bridging
    (n, n+2) or two pushes it to 1 or 2.
    """
    G = _simple_graph(n, edges)
    if v not in G:
        return None
    G.remove_node(v)
    return sum(d - 2 for _u, d in G.degree() if d > 2)


def find_rail(n, edges):
    """The node most like a ladder network's return rail, and its excess.

    Deliberately structural rather than by label: the rail is whatever node
    plays that role, not node 0. Ties break on degree, then index - and short
    ladders really are ambiguous, since in a 3-section one a junction is every
    bit as rail-like as the rail, so callers should compare excess rather than
    expect a particular node back.
    """
    if n < 2:
        return (0 if n else None), 0
    degree = {v: 0 for v in range(n)}
    for pair in simple_pairs(edges):
        for v in pair:
            degree[v] += 1
    best = None
    for v in range(n):
        key = (rail_excess(n, edges, v), -degree[v], v)
        if best is None or key < best[0]:
            best = (key, v)
    return best[1], best[0][0]
