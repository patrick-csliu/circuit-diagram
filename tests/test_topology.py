"""The planarity phase: can this circuit be drawn on a plane at all?"""
import itertools

import pytest

from circuit_diagram import parse_netlist
from circuit_diagram.topology import (
    PlanarityError, TopologyError, embed, net_graph,
)


def _graph(pairs):
    return net_graph(parse_netlist(
        [('R', f'R{i}', (u, v), None) for i, (u, v) in enumerate(pairs)]))


def _components(adj):
    seen, n = set(), 0
    for v in adj:
        if v in seen:
            continue
        n += 1
        stack = [v]
        seen.add(v)
        while stack:
            for w in adj[stack.pop()]:
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
    return n


def euler_holds(graph):
    """V - E + F == 1 + components, for any correct planar embedding.

    The single strongest check available: a rotation system that is not a
    planar embedding traces the wrong number of faces, and nothing else in the
    module would notice. It caught two real bugs while this was written -- a
    cycle finder that returned None for K4-minus-an-edge, and a path walk that
    re-embedded an edge it had already placed.
    """
    e = embed(graph)
    v, edges, f = len(e.rotation), len(graph.simple_edges()), len(e.faces)
    return v - edges + f == 1 + _components(graph.neighbours())


K5 = list(itertools.combinations('abcde', 2))
K33 = [(u, v) for u in 'abc' for v in 'xyz']
PETERSEN = ([(f"o{i}", f"o{(i + 1) % 5}") for i in range(5)]
            + [(f"o{i}", f"i{i}") for i in range(5)]
            + [(f"i{i}", f"i{(i + 2) % 5}") for i in range(5)])


# --- what must embed --------------------------------------------------------

@pytest.mark.parametrize("name", [
    'ladder', 'test13', 'test30', 'jpa', 'jpa_lumped', 'jpa_equivalent',
    'jpa_two_junction',
])
def test_every_example_embeds(name):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent / "circuits"))
    mod = __import__(name)
    assert euler_holds(net_graph(parse_netlist(mod.netlist)))


@pytest.mark.parametrize("label,pairs", [
    ("triangle", [('a', 'b'), ('b', 'c'), ('c', 'a')]),
    ("K4", list(itertools.combinations('abcd', 2))),
    ("K5 less an edge", K5[1:]),
    ("K3,3 less an edge", K33[1:]),
    ("a path", [('a', 'b'), ('b', 'c'), ('c', 'd')]),
    ("two blocks over a cut vertex",
     [('a', 'b'), ('b', 'c'), ('c', 'a'), ('c', 'd'), ('d', 'e'), ('e', 'c')]),
    ("a bridge between two cycles",
     [('a', 'b'), ('b', 'c'), ('c', 'a'), ('c', 'd'),
      ('d', 'e'), ('e', 'f'), ('f', 'd')]),
])
def test_planar_graphs_embed(label, pairs):
    assert euler_holds(_graph(pairs)), label


def test_parallel_components_do_not_affect_planarity():
    """Two components between the same pair of nets are one edge to the test;
    the layout puts the second branch beside the first."""
    net = [('R', 'R1', ('a', 'b'), None), ('C', 'C1', ('a', 'b'), None)]
    g = net_graph(parse_netlist(net))
    assert len(g.edges) == 2 and len(g.simple_edges()) == 1
    assert euler_holds(g)


# --- what must be refused ---------------------------------------------------

@pytest.mark.parametrize("label,pairs", [("K5", K5), ("K3,3", K33),
                                         ("Petersen", PETERSEN)])
def test_non_planar_is_refused(label, pairs):
    """Petersen earns its place: it is non-planar without containing a K5 or
    K3,3 *subgraph* -- only a minor -- so passing it is not a shallow check."""
    with pytest.raises(PlanarityError, match="without a crossing"):
        embed(_graph(pairs))


def test_the_refusal_names_real_components():
    with pytest.raises(PlanarityError) as exc:
        embed(_graph(K33))
    named = [w.strip(",") for w in str(exc.value).split() if w.startswith("R")]
    assert named and all(n.rstrip(",") in
                         {f"R{i}" for i in range(len(K33))} for n in named)


def test_a_multi_pin_component_is_refused_by_name():
    with pytest.raises(TopologyError, match="U1"):
        net_graph(parse_netlist([('opamp', 'U1', ('a', 'b', 'c'), None)]))


def test_a_gnd_is_a_pendant_not_an_edge():
    net = [('R', 'R1', ('a', 'b'), None), ('gnd', 'G1', ('b',), None)]
    g = net_graph(parse_netlist(net))
    assert g.pendants == [('G1', 'b')]
    assert [e[0] for e in g.edges] == ['R1']
