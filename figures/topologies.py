"""Many circuits, every one placed from its netlist alone.

This is the sweep that shows whether automatic placement is behaving. One
figure proves nothing -- the solver this replaced drew all six curated examples
and still failed half of a random corpus -- so the point here is breadth: chains
and bundles, ladders and bridges, grids, stars, trees, and circuits that are not
2-connected, side by side on one page.

Every circuit here is defined by its netlist and nothing else. If a figure looks
wrong, that is the layout engine, not a placement someone wrote.
"""
from __future__ import annotations

import itertools
import random

from circuit_diagram import Diagram

#: Reproducible: the random circuits must be the same ones every build.
SEED = 20260915


def _R(name, u, v, label=None):
    return ('R', name, (str(u), str(v)), label)


def series_chain(n=6):
    net = [_R(f'R{k}', k, k + 1) for k in range(1, n)]
    return net + [('V', 'V1', (str(n), '1'), None)]


def parallel_bundle(k):
    return [_R(f'R{i}', 'a', 'b') for i in range(1, k + 1)] + \
           [('V', 'V1', ('a', 'b'), None)]


def ladder(stages=5, bridges=()):
    net = [('V', 'V1', ('in', '0'), None), _R('Rs', 'in', 1)]
    net += [('L', f'L{k}', (str(k), str(k + 1)), None) for k in range(1, stages)]
    net += [('C', f'C{k}', (str(k), '0'), None) for k in range(1, stages + 1)]
    net += [_R('RL', stages, 0)]
    net += [_R(f'Rb{i}', u, v) for i, (u, v) in enumerate(bridges, start=1)]
    return net + [('gnd', 'G1', ('0',), None)]


def grid(rows, cols):
    net = []
    for r in range(rows):
        for c in range(cols):
            if c < cols - 1:
                net.append(_R(f'H{r}{c}', f'n{r}{c}', f'n{r}{c+1}'))
            if r < rows - 1:
                net.append(_R(f'V{r}{c}', f'n{r}{c}', f'n{r+1}{c}'))
    return net


def star(spokes=7):
    """A high-degree hub -- the case textbook orthogonal drawing cannot do,
    since it wants degree at most four."""
    return [_R(f'R{k}', 'hub', f'p{k}') for k in range(1, spokes + 1)] + \
           [_R(f'S{k}', f'p{k}', 'ring') for k in range(1, spokes + 1)]


def tree():
    """Not 2-connected anywhere: every edge is a bridge. Needs biconnectivity
    augmentation before it can be st-numbered at all."""
    edges = [(0, 1), (1, 2), (1, 3), (3, 4), (3, 5), (0, 6), (6, 7)]
    return [_R(f'R{i}', u, v) for i, (u, v) in enumerate(edges)]


def cut_edge():
    """Two loops joined by a single edge: one cut vertex, one bridge."""
    return [_R('A1', 1, 2), _R('A2', 2, 3), _R('A3', 3, 1),
            _R('Bridge', 3, 4),
            _R('B1', 4, 5), _R('B2', 5, 6), _R('B3', 6, 4)]


def wheatstone():
    return [('V', 'V1', ('t', 'b'), None),
            _R('R1', 't', 'l'), _R('R2', 't', 'r'),
            _R('R3', 'l', 'b'), _R('R4', 'r', 'b'),
            _R('Rg', 'l', 'r', 'R_g')]


def twin_t():
    net = [_R('Ra', 'in', 'm1'), _R('Rb', 'm1', 'out'),
           ('C', 'Cc', ('m1', '0'), None),
           ('C', 'Cd', ('in', 'm2'), None), ('C', 'Ce', ('m2', 'out'), None),
           _R('Rf', 'm2', '0'),
           ('V', 'V1', ('in', '0'), None), _R('RL', 'out', '0')]
    return net + [('gnd', 'G1', ('0',), None)]


def lattice():
    return [('V', 'V1', ('a', 'b'), None),
            ('L', 'L1', ('a', 'c'), None), ('L', 'L2', ('b', 'd'), None),
            ('C', 'C1', ('a', 'd'), None), ('C', 'C2', ('b', 'c'), None),
            _R('RL', 'c', 'd')]


def one_port():
    return [('port', 'P1', ('1', '0'), 'P'), _R('R1', 1, 0),
            ('C', 'C1', ('1', '2'), None), ('L', 'L1', ('2', '0'), None),
            ('gnd', 'G1', ('0',), None)]


def two_port():
    return [('port', 'P1', ('1', '0'), 'P_1'), ('port', 'P2', ('2', '0'), 'P_2'),
            _R('Rs', 1, 3), ('L', 'L1', ('3', '2'), None),
            ('C', 'C1', ('3', '0'), None), _R('RL', 2, 0),
            ('gnd', 'G1', ('0',), None)]


def many_sources():
    return [('V', 'V1', ('1', '0'), None), ('V', 'V2', ('2', '0'), None),
            ('I', 'I1', ('3', '0'), None),
            _R('R1', 1, 3), _R('R2', 2, 3), _R('R3', 3, 0),
            ('gnd', 'G1', ('0',), None)]


def every_type():
    """One circuit using every drawable two-terminal type, plus gnd and a port."""
    types = ['R', 'L', 'C', 'Cpol', 'V', 'I', 'v', 'i', 'amp', 'square', 'xbox']
    net = [(t, f'{t}1', (str(k), str(k + 1)), None)
           for k, t in enumerate(types, start=1)]
    net += [('port', 'P1', (str(len(types) + 1), '1'), 'P'),
            ('gnd', 'G1', ('1',), None)]
    return net


def random_planar(nets, extra, seed):
    """A seeded random connected planar circuit."""
    rng = random.Random(seed)
    names = [str(i) for i in range(nets)]
    every = list(itertools.combinations(names, 2))
    from circuit_diagram.topology import (PlanarityError, TopologyError, embed,
                                          net_graph)
    from circuit_diagram.model import parse_netlist
    for _ in range(400):
        pairs = rng.sample(every, min(len(every), nets - 1 + extra))
        seen = {pairs[0][0]}
        for _ in range(nets):
            for u, v in pairs:
                if u in seen or v in seen:
                    seen |= {u, v}
        if len(seen) != nets:
            continue
        net = [_R(f'R{i}', u, v) for i, (u, v) in enumerate(pairs)]
        try:
            embed(net_graph(parse_netlist(net)))
        except (PlanarityError, TopologyError):
            continue
        return net
    raise RuntimeError("no planar circuit found")


#: (filename stem, title, netlist). Order is the order they appear on the page.
def catalogue():
    return [
        ("series-chain", "Series chain, five components", series_chain()),
        ("parallel-2", "Two in parallel", parallel_bundle(2)),
        ("parallel-4", "Four in parallel", parallel_bundle(4)),
        ("parallel-8", "Eight in parallel", parallel_bundle(8)),
        ("ladder", "LC ladder, five stages", ladder()),
        ("ladder-1-bridge", "Ladder with one bridge", ladder(bridges=[(1, 3)])),
        ("ladder-2-bridges", "Ladder with two bridges",
         ladder(bridges=[(1, 3), (3, 5)])),
        ("grid-2x2", "2x2 grid", grid(2, 2)),
        ("grid-3x3", "3x3 grid", grid(3, 3)),
        ("grid-4x3", "4x3 grid", grid(4, 3)),
        ("star", "Seven-spoke hub (degree 7)", star()),
        ("tree", "A tree: every edge a bridge", tree()),
        ("cut-edge", "Two loops joined by one edge", cut_edge()),
        ("wheatstone", "Wheatstone bridge", wheatstone()),
        ("twin-t", "Twin-T notch", twin_t()),
        ("lattice", "Lattice (all-pass)", lattice()),
        ("one-port", "One port: left border", one_port()),
        ("two-port", "Two ports: left and right", two_port()),
        ("many-sources", "Three independent sources", many_sources()),
        ("every-type", "Every drawable component type", every_type()),
        ("random-5", "Random planar, 5 nets", random_planar(5, 2, SEED)),
        ("random-7", "Random planar, 7 nets", random_planar(7, 3, SEED + 1)),
        ("random-9", "Random planar, 9 nets", random_planar(9, 4, SEED + 2)),
        ("random-12", "Random planar, 12 nets", random_planar(12, 5, SEED + 3)),
    ]


def build(out) -> list[tuple[str, str, list]]:
    """Write every circuit under ``out``. Returns (filename, title, problems)."""
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for stem, title, netlist in catalogue():
        figure = Diagram(netlist, title=title)
        name = f"{stem}.svg"
        (out / name).write_text(figure.svg(), encoding="utf-8")
        written.append((name, title, figure.problems()))
    return written
