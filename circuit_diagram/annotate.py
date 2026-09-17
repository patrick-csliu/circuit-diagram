"""Annotations: everything drawn alongside the circuit.

Annotations are anchored to component *names*, never to coordinates, so moving a
component carries its annotations with it. This is the thing the previous
project could not do -- its labels held raw grid positions, and moving an element
silently orphaned them.

Only the voltage annotation is implemented so far. Current arrows, mesh loops,
node numbers, boxes and the rest are still to come; the shapes here are sized
from a reading of test13 and are marked provisional in docs/art.md.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .place import Placement
from .style import BLACK, BODY_LENGTH, GLYPH_WIDTH, STROKE

#: Where the +/- marks sit, as ratios of the body length: how far along the axis
#: from the centre, and how far out to the side. Provisional -- read off test13,
#: where the marks clear the resistor ends by about a third of a body.
POLARITY_ALONG = 0.83
POLARITY_ACROSS = 0.52


@dataclass(frozen=True)
class Voltage:
    """A voltage across a component, with its ``+`` and ``−`` marks.

    ``+`` goes at the component's first pin, which is the reference direction
    the netlist already fixed, so the marks cannot disagree with the topology.
    """

    component: str
    label: str
    side: str = "left"


def _axes(placement: Placement, side: str) -> tuple[tuple[float, float],
                                                    tuple[float, float]]:
    """Unit vectors along the segment and out toward ``side``."""
    dx, dy = placement.end - placement.start
    length = math.hypot(dx, dy)
    u = (dx / length, dy / length)

    vertical = abs(dy) >= abs(dx)
    if side in ("left", "right"):
        if not vertical:
            raise ValueError(
                f"side {side!r} needs a vertical component; use 'above' or "
                f"'below' for a horizontal one")
        v = (-1.0, 0.0) if side == "left" else (1.0, 0.0)
    elif side in ("above", "below"):
        if vertical:
            raise ValueError(
                f"side {side!r} needs a horizontal component; use 'left' or "
                f"'right' for a vertical one")
        v = (0.0, -1.0) if side == "above" else (0.0, 1.0)
    else:
        raise ValueError(f"unknown side {side!r}")
    return u, v


def marks(placement: Placement, side: str):
    """``(plus_xy, minus_xy, label_xy)`` in figure coordinates.

    ``+`` sits toward the first pin, which is at the segment's start.
    """
    u, v = _axes(placement, side)
    cx = (placement.start.x + placement.end.x) / 2.0
    cy = (placement.start.y + placement.end.y) / 2.0

    a = POLARITY_ALONG * BODY_LENGTH
    o = POLARITY_ACROSS * BODY_LENGTH
    ox, oy = v[0] * o, v[1] * o

    plus = (cx - u[0] * a + ox, cy - u[1] * a + oy)
    minus = (cx + u[0] * a + ox, cy + u[1] * a + oy)
    return plus, minus, (cx + ox, cy + oy)


def glyphs(plus_xy, minus_xy, color: str = BLACK):
    """The ``+`` and ``−`` strokes, upright in figure coordinates."""
    from .symbols import Path

    arm = GLYPH_WIDTH * BODY_LENGTH / 2.0
    px, py = plus_xy
    mx, my = minus_xy
    return [
        Path(f"M {px - arm:g},{py:g} L {px + arm:g},{py:g}", color, STROKE),
        Path(f"M {px:g},{py - arm:g} L {px:g},{py + arm:g}", color, STROKE),
        Path(f"M {mx - arm:g},{my:g} L {mx + arm:g},{my:g}", color, STROKE),
    ]
