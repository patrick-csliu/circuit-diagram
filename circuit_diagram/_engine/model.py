"""
What a finished drawing is made of.

    Grid        how big the sheet is
    Blob        one node's region: the grid points it occupies, in walk order
    RoutedEdge  one component: the wire between two regions, and the single
                grid edge its square sits on

These say nothing about *how* a drawing is found - every stage produces them
and circuitdraw.svg renders them - so they live on their own, below every
layout module. That is not tidiness for its own sake: they used to sit in
orthogonal.py alongside the entry point that calls the other stages, which
made those stages import the module that imports them, and the cycle had to
be broken by importing inside a function.

`edge_key` and `simple_pairs` are here for the same reason - everything needs
them and they depend on nothing.
"""

from dataclasses import dataclass, field


def edge_key(p, q):
    """A grid edge named the same way whichever end you start from."""
    return (p, q) if p <= q else (q, p)


def simple_pairs(edges):
    """The topology's node pairs, ignoring multiplicity and self-loops.

    Parallel components never affect planarity or degree-shape questions, so
    most structural tests want the simple graph rather than the multigraph.
    """
    pairs = set()
    for e in edges:
        if e.u != e.v:
            pairs.add(frozenset((e.u, e.v)))
    return pairs


@dataclass
class Blob:
    node: int
    points: list = field(default_factory=list)  # in path order (as connected)


@dataclass
class RoutedEdge:
    id: int
    u: int
    v: int
    path: list             # grid points, from u's region to v's region
    component_edge: tuple  # (p, q) grid edge holding the component square


@dataclass
class Grid:
    width: int
    height: int
