"""How a circuit is read, as wishes for its layout.

A schematic is read like a line of text: it starts at a source on the left, runs
along the top to an output on the right, and everything hangs down to a common
wire along the bottom. This module finds those in a netlist -- the rail, the
start and the end -- and says, component by component, what it is worth to draw
it that way. The prices are grid points, a grid point being one square of the
figure: the layout engine adds them to the size and the bends of a drawing and
takes the cheapest (``_engine/wishes.py``).

So nothing here is a rule that a circuit can break. Where the usual look would
make a figure larger or more crooked than it is worth, another one wins, and
there is no list of exceptions to keep.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from ._engine.wishes import Wish
from .model import GROUND_NAMES, Circuit
from .topology import NetGraph

#: Something lies in a rail -- the common wire below, or a supply above --
#: instead of standing on it or hanging from it.
IN_RAIL = 10
#: A component between two upper nets runs against the way the circuit is read:
#: from the start, on to the right and down. Whether it lies or stands is left to
#: size and bends: a price on standing moved figures away from the textbook's.
BACKWARD, UPWARD = 1, 0.5
#: The start is not at the left border; the end is not at the right one.
START, END = 2, 3
#: A coil that faces its partner in the next circuit is not on that side. Less
#: than where a circuit starts: a source keeps its place. But a transformer's
#: winding that is not there has no core to share, which is worth any place.
FACING, WINDING = 1, 20
#: Hanging upside down from the rail: never worth it.
NEVER = 50


@dataclass(frozen=True)
class Reading:
    """The net along the bottom, and the components the circuit starts and
    ends at. Any of them may be missing."""

    rail: str | None
    start: str | None
    end: str | None


def _sources(circuit: Circuit) -> list:
    """Independent sources, or the controlled ones where there are no others."""
    return circuit.behaving("source") or [
        c for c in circuit.placeable if c.type.name in ("v", "i")]


def _ports(circuit: Circuit) -> list:
    return circuit.behaving("port") + circuit.behaving("grey port")


def rail(circuit: Circuit, fed: str | None = None) -> str | None:
    """The net along the bottom: a ``gnd`` symbol's, or one with the usual name.
    With neither it is the net the end, or else the start, is measured from."""
    marked = sorted(c.nodes[0] for c in circuit.behaving("ground"))
    named = [n for n in circuit.nets if n in GROUND_NAMES]
    driven = [circuit[fed]] if fed else []
    measured = [c.nodes[1] for c in (*_ports(circuit), *_sources(circuit), *driven)]
    return (marked or named or measured or [None])[0]


def read(circuit: Circuit, graph: NetGraph, fed: str | None = None) -> Reading:
    """Where the circuit starts and ends, and what it stands on.

    What it stands on is its :func:`rail`. The circuit starts at its first source. Without one it starts at ``fed``, a
    coil that another circuit drives, or at its first port. It ends at its last
    port, if that is not where it starts.
    """
    sources, ports = _sources(circuit), _ports(circuit)
    bottom = rail(circuit, fed)
    # One that stands on it can stand at the border; another cannot.
    standing = [c for c in sources if bottom in c.nodes] or sources
    start = (standing[0].name if standing else
             fed or (ports[0].name if ports else None))
    end = next((c.name for c in ports[::-1] if c.name != start), None)
    return Reading(bottom, start, end)


def _along(circuit: Circuit, graph: NetGraph, reading: Reading) -> dict[str, int]:
    """How far along the way from the start to the end each net is: its
    distance from the start less its distance from the end."""
    near: dict[str, list[str]] = {}
    ends = {name: (u, v) for name, u, v in graph.edges}
    for name, (u, v) in ends.items():
        if reading.rail not in (u, v) and name not in (reading.end,):
            near.setdefault(u, []).append(v)
            near.setdefault(v, []).append(u)

    def distance(name) -> dict[str, int]:
        far = {n: 0 for n in ends.get(name, ()) if n != reading.rail}
        queue = deque(far)
        while queue:
            net = queue.popleft()
            for other in near.get(net, ()):
                if other not in far:
                    far[other] = far[net] + 1
                    queue.append(other)
        return far

    out, back = distance(reading.start), distance(reading.end)
    return {net: out.get(net, 0) - back.get(net, 0) for net in graph.vertices}


def order(circuit: Circuit, graph: NetGraph, reading: Reading) -> list[int]:
    """The components in the order they are read. Those between the same two
    nets could change places, and take them from the left in this order."""
    drives = {c.name for c in circuit.placeable
              if c.type.name in ("V", "I", "v", "i")}
    names = [name for name, _u, _v in graph.edges]
    return sorted(range(len(names)), key=lambda i: (
        names[i] == reading.end, names[i] != reading.start,
        names[i] not in drives, i))


def wishes(circuit: Circuit, graph: NetGraph, reading: Reading,
           hold: dict[str, tuple[str, float]] | None = None) -> dict[str, Wish]:
    """What each component is worth drawn each way, by its name.

    ``hold`` names a component for the ``"left"`` or the ``"right"`` border, with
    what it is worth to have it there.
    """
    along = _along(circuit, graph, reading)
    # A mark drawn pointing up, as a supply's arrow is, has its net above.
    above = {net for name, net in graph.pendants
             if (circuit[name].type.hang or (0, 0))[1] < 0} - {reading.rail}
    out = {}
    for name, u, v in graph.edges:
        if v == reading.rail or u in above:
            wish = Wish(name, (0, NEVER, IN_RAIL, IN_RAIL))
        elif u == reading.rail or v in above:
            wish = Wish(name, (NEVER, 0, IN_RAIL, IN_RAIL))
        else:
            step = along[v] - along[u]
            wish = Wish(name, (UPWARD * (step < 0), UPWARD * (step > 0),
                               BACKWARD * (step < 0), BACKWARD * (step > 0)))
        if name == reading.start:
            wish.left = START
        if name == reading.end:
            wish.right = END
        out[name] = wish
    for side, (name, worth) in (hold or {}).items():
        if name in out:
            setattr(out[name], side, max(worth, getattr(out[name], side)))
    return out
