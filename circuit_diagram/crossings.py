"""Where two wires cross without being joined, and how that is drawn.

A crossing is two lines passing through one another. ``"plain"`` leaves it so,
and only the missing dot says the two are not connected. ``"gap"`` breaks one of
the lines, which then reads as passing behind, and ``"bump"`` carries it over the
other in a half circle.

It is always the flatter line that gives way, so every crossing of a figure
looks alike. Where there is no room -- a dot, a bend, a symbol or another
crossing is too near -- the crossing stays plain.
"""
from __future__ import annotations

import math
import re
from dataclasses import replace

from .style import CROSSING_BUMP, CROSSING_GAP, NODE_RADIUS, STROKE

#: The looks a crossing can have; the first is the default.
CROSSINGS = ("plain", "gap", "bump")

_LINE = re.compile(r"M ([-\d.e]+),([-\d.e]+) L ([-\d.e]+),([-\d.e]+)")
_EPS = 1e-6


def check_crossing(crossing) -> None:
    if crossing not in CROSSINGS:
        raise ValueError(f"crossing={crossing!r} must be one of "
                         f"{', '.join(map(repr, CROSSINGS))}")


class _Wire:
    """One straight run of wiring: where it is on the figure, and which
    primitive of which item draws it."""

    def __init__(self, item: int, prim: int, ends, placed) -> None:
        self.item, self.prim = item, prim
        c = math.cos(math.radians(placed.angle))
        s = math.sin(math.radians(placed.angle))
        x1, y1, x2, y2 = ends
        self.a = (placed.cx + c * x1 - s * y1, placed.cy + s * x1 + c * y1)
        self.b = (placed.cx + c * x2 - s * y2, placed.cy + s * x2 + c * y2)
        self.local = ends
        self.length = math.dist(self.a, self.b)
        #: Where it gives way, as distances from its first end.
        self.cuts: list[float] = []

    @property
    def way(self) -> tuple[float, float]:
        return ((self.b[0] - self.a[0]) / self.length,
                (self.b[1] - self.a[1]) / self.length)

    @property
    def steepness(self) -> float:
        return abs(self.way[1])


def _meeting(one: _Wire, two: _Wire) -> tuple[float, float] | None:
    """How far along each of the two they cross, inside both."""
    (ux, uy), (vx, vy) = one.way, two.way
    cross = ux * vy - uy * vx
    if abs(cross) < 1e-6:
        return None                             # side by side
    dx, dy = two.a[0] - one.a[0], two.a[1] - one.a[1]
    s, t = (dx * vy - dy * vx) / cross, (dx * uy - dy * ux) / cross
    if _EPS < s < one.length - _EPS and _EPS < t < two.length - _EPS:
        return s, t
    return None


def draw(items: list, joined: list, crossing: str) -> tuple[list, list]:
    """``items`` with their crossings drawn, and the boxes of what was added.

    ``joined`` are the points where wires are connected, each with its dot.
    """
    if crossing == "plain":
        return items, []
    wires = []
    for i, item in enumerate(items):
        for k, prim in enumerate(item.primitives):
            found = (_LINE.fullmatch(prim.d)
                     if prim.under and hasattr(prim, "d") else None)
            if found:
                wire = _Wire(i, k, tuple(map(float, found.groups())), item)
                if wire.length > _EPS:
                    wires.append(wire)

    reach = CROSSING_BUMP if crossing == "bump" else CROSSING_GAP
    room = reach + STROKE
    meetings = []
    for i, one in enumerate(wires):
        for two in wires[i + 1:]:
            if one.item == two.item:
                continue
            at = _meeting(one, two)
            if at is None:
                continue
            s, t = at
            here = (one.a[0] + one.way[0] * s, one.a[1] + one.way[1] * s)
            if any(math.dist(here, (p.x, p.y)) < room + NODE_RADIUS
                   for p in joined):
                continue                        # a dot is here, or too near
            if (min(s, one.length - s) < room or min(t, two.length - t) < room):
                continue
            meetings.append((here, *((one, s) if one.steepness <= two.steepness
                                     else (two, t))))

    boxes = []
    for n, (here, wire, along) in enumerate(meetings):
        if any(math.dist(here, other[0]) < 2 * room
               for m, other in enumerate(meetings) if m != n):
            continue
        wire.cuts.append(along)
        boxes.append((here[0] - reach, here[1] - reach,
                      here[0] + reach, here[1] + reach))

    out = list(items)
    for wire in wires:
        if wire.cuts:
            item = out[wire.item]
            prims = list(item.primitives)
            prims[wire.prim] = replace(prims[wire.prim],
                                       d=_path(wire, crossing, reach))
            out[wire.item] = replace(item, primitives=prims)
    return out, boxes


def _path(wire: _Wire, crossing: str, reach: float) -> str:
    """The wire's path in its item's own frame, giving way at each cut."""
    x1, y1, x2, y2 = wire.local
    ux, uy = (x2 - x1) / wire.length, (y2 - y1) / wire.length

    def at(along: float) -> str:
        return f"{x1 + ux * along:.6g},{y1 + uy * along:.6g}"

    # A bump stands up on the page: to the left of a line drawn rightward. An
    # upright line, which only gives way to another as steep, bows to the left.
    rightward = wire.way[0] > _EPS or (abs(wire.way[0]) <= _EPS
                                       and wire.way[1] < 0)
    sweep = 1 if rightward else 0
    out = [f"M {at(0.0)}"]
    for cut in sorted(wire.cuts):
        before, after = at(cut - reach), at(cut + reach)
        out.append(f"L {before}")
        out.append(f"M {after}" if crossing == "gap" else
                   f"A {reach:g},{reach:g} 0 0 {sweep} {after}")
    out.append(f"L {at(wire.length)}")
    return " ".join(out)


__all__ = ["CROSSINGS", "check_crossing", "draw"]
