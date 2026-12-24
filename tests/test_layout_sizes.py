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

#: (columns, rows) of grid points under the default, prefer="balanced".
SIZES = {
    "series-chain": (2, 3),
    "parallel-2": (3, 2),
    "parallel-4": (5, 2),
    "parallel-8": (5, 3),
    "ladder": (7, 2),
    "ladder-1-bridge": (7, 3),
    "ladder-2-bridges": (7, 3),
    "grid-2x2": (2, 2),
    "grid-3x3": (3, 3),
    "grid-4x3": (3, 4),
    "star": (7, 3),
    "tree": (4, 2),
    "cut-edge": (4, 2),
    "wheatstone": (3, 3),
    "twin-t": (4, 3),
    "lattice": (3, 3),
    "one-port": (3, 2),
    "two-port": (4, 2),
    "many-sources": (4, 2),
    "every-type": (2, 7),
    "random-5": (4, 2),
    "random-7": (5, 2),
    "random-9": (4, 3),
    "random-12": (4, 5),
}

#: Where every component and wire was put, under the default. A figure can be
#: rearranged without changing size: the twin-T was.
ARRANGEMENTS = {
    "series-chain": "5c84a69e96",
    "parallel-2": "c7a0b608a1",
    "parallel-4": "9354f1cd1c",
    "parallel-8": "3e8a9bc60b",
    "ladder": "7d822fbca3",
    "ladder-1-bridge": "e08b770328",
    "ladder-2-bridges": "713c6a670a",
    "grid-2x2": "deeee75bf3",
    "grid-3x3": "5c92b37092",
    "grid-4x3": "e8198fade7",
    "star": "084cd089e0",
    "tree": "96ab4b2a10",
    "cut-edge": "fc1ba3fdb2",
    "wheatstone": "d81e1a9d39",
    "twin-t": "507ce234d5",
    "lattice": "683c2ab3ee",
    "one-port": "05d9c5d832",
    "two-port": "4de7517a68",
    "many-sources": "cf35bf46f8",
    "every-type": "c1964d84bb",
    "random-5": "2e9871212b",
    "random-7": "7227b7b33c",
    "random-9": "ffb73fde66",
    "random-12": "32f5335083",
}

#: Where prefer="compact" comes out different. Everywhere else it is the same.
COMPACT = {"parallel-4": (3, 3)}

#: The figures "compact" is drawn for as well: one of each kind.
BOTH = ("parallel-4", "ladder", "wheatstone", "twin-t", "two-port", "random-9")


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
    assert set(COMPACT) <= set(BOTH) <= set(SIZES)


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


@pytest.mark.parametrize("stem", BOTH)
def test_compact_is_never_larger_than_the_default(catalogue, stem):
    figure = Diagram(catalogue[stem], prefer="compact")
    assert figure.problems() == []
    columns, rows = _cells(figure)
    assert (columns, rows) == COMPACT.get(stem, SIZES[stem])
    assert columns * rows <= SIZES[stem][0] * SIZES[stem][1]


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
