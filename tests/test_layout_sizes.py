"""How each automatic gallery figure comes out, written down.

A change in the layout engine is judged by looking at the gallery, and a figure
that grew or was rearranged is easy to miss among a hundred and sixty. So the
size of every figure the engine lays out is recorded here, in grid cells, and
a fingerprint of where everything in it was put, at the search level the
package ships with. A re-sync that changes one fails by name: look at that
figure, and if it is better, update the tables. ``_fingerprint`` prints the
new value in the failure.

These run the real search, so they are slow.
"""
import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from circuit_diagram import Diagram                         # noqa: E402
from figures import topologies                              # noqa: E402

#: (columns, rows) of grid points.
SIZES = {
    "series-chain": (5, 2),
    "parallel-2": (3, 2),
    "parallel-4": (5, 2),
    "parallel-8": (9, 2),
    "ladder": (7, 2),
    "ladder-1-bridge": (7, 3),
    "ladder-2-bridges": (7, 3),
    "grid-2x2": (2, 2),
    "grid-3x3": (3, 3),
    "grid-4x3": (3, 4),
    "star": (7, 3),
    "tree": (6, 2),
    "cut-edge": (4, 2),
    "wheatstone": (3, 3),
    "twin-t": (4, 3),
    "lattice": (3, 3),
    "one-port": (3, 2),
    "two-port": (4, 2),
    "many-sources": (4, 2),
    "every-type": (6, 3),
    "random-5": (4, 2),
    "random-7": (5, 2),
    "random-9": (3, 4),
    "random-12": (7, 3),
}

#: Where every component and wire was put, under the default. A figure can be
#: rearranged without changing size: the twin-T was.
ARRANGEMENTS = {
    "series-chain": "9a8b201f77",
    "parallel-2": "b3048f0d8d",
    "parallel-4": "1f82e1185b",
    "parallel-8": "89897b30c1",
    "ladder": "7d822fbca3",
    "ladder-1-bridge": "364c7b3ff7",
    "ladder-2-bridges": "576b48da83",
    "grid-2x2": "deeee75bf3",
    "grid-3x3": "5c92b37092",
    "grid-4x3": "e8198fade7",
    "star": "084cd089e0",
    "tree": "5eb7b54194",
    "cut-edge": "68a7ed56f5",
    "wheatstone": "9ab70fbd3b",
    "twin-t": "9330242163",
    "lattice": "b3b3a2ff80",
    "one-port": "05d9c5d832",
    "two-port": "4de7517a68",
    "many-sources": "40e6190ab9",
    "every-type": "38948d7c5d",
    "random-5": "0f293b8a61",
    "random-7": "a8fd3722fb",
    "random-9": "1e9bb6d7c8",
    "random-12": "1be72047b8",
}


def _cells(figure):
    xs = [v for p in figure.placements.values() for v in (p.start.x, p.end.x)]
    ys = [v for p in figure.placements.values() for v in (p.start.y, p.end.y)]
    return (round((max(xs) - min(xs)) / 3) + 1,
            round((max(ys) - min(ys)) / 3) + 1)


def _fingerprint(figure):
    text = ';'.join(
        f'{name}={p.start.x:g},{p.start.y:g},{p.end.x:g},{p.end.y:g}'
        for name, p in sorted(figure.placements.items()))
    return hashlib.sha1(text.encode()).hexdigest()[:10]


@pytest.fixture(scope="module")
def catalogue():
    return {stem: netlist for stem, _title, netlist in topologies.catalogue()}


def test_the_table_covers_every_automatic_figure(catalogue):
    assert set(SIZES) == set(ARRANGEMENTS) == set(catalogue)


@pytest.mark.parametrize("stem", sorted(SIZES))
def test_a_figure_is_as_it_was(catalogue, stem):
    figure = Diagram(catalogue[stem])
    assert figure.problems() == []
    assert _cells(figure) == SIZES[stem], (
        f"{stem} was {SIZES[stem]} grid points and is now {_cells(figure)}: "
        f"look at it in the gallery, then update SIZES")
    assert _fingerprint(figure) == ARRANGEMENTS[stem], (
        f"{stem} is the same size but arranged differently (now "
        f"{_fingerprint(figure)!r}): look at it in the gallery, then update "
        f"ARRANGEMENTS")


def test_the_twin_t_keeps_the_arrangement_the_construction_gave_it(catalogue):
    """The search once swapped it for another drawing of the same size: one
    bend fewer, and a capacitor lying in the ground row beside a long loop.
    The ground row holds the ground and nothing else."""
    figure = Diagram(catalogue["twin-t"])
    parts = {name: p for name, p in figure.placements.items()
             if name in figure.circuit.components
             and figure.circuit.components[name].type.name != "gnd"}
    bottom = max(max(p.start.y, p.end.y) for p in parts.values())
    lying = [name for name, p in parts.items()
             if p.start.y == p.end.y == bottom]
    assert lying == []
