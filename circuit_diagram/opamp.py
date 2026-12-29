"""The op-amp: a five-pin triangle placed by where its wires run.

An op-amp has more pins than a segment has ends, so it is not placed like a
two-terminal part. Instead the placement holds an :class:`OpAmp`, which says
where the triangle goes and, for each pin, **the point that pin's wire runs
to**::

    ('opamp', 'U1', ('in', 'fb', 'out'), None),          # the netlist row
    'U1': OpAmp(at='(6,1.5)', inp='(3,0)', inn='(3,3)', out='(9,1.5)')

You never write the pins' own coordinates: the triangle's size is fixed art, so
they are worked out. Each lead is emitted as an ordinary wire from the pin to
the point you gave, which is what lets validation, junction dots and corner
rounding treat an op-amp like anything else.

Like a network box, an op-amp says nothing about where the rest of the circuit
goes, so a figure with one has to be placed in full.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, fields
from typing import ClassVar

from .place import EPS, PlacementError, Point, corner_along, parse_point
from .style import (OPAMP_GLYPH_INSET, OPAMP_GLYPH_OFFSET,
                    OPAMP_INPUT_OFFSET, OPAMP_SIZE, OPAMP_SUPPLY_AT,
                    OPAMP_SUPPLY_STUB, STROKE)

#: The pins, in netlist order. ``cc``/``ee`` are the supply rails.
PINS = ("inp", "inn", "out", "cc", "ee")

#: Which way the output points.
FACINGS = ("right", "left")


@dataclass(frozen=True)
class OpAmp:
    """Where an op-amp sits, and where each of its wires runs to.

    ``at`` is the triangle's centre. Every other field is the point that pin's
    wire ends at -- a component's pin, a wire's end, wherever that net is drawn
    -- or ``None`` to leave the pin as it comes out of the symbol: the back
    edge for an input, the apex for the output, the end of its stub for a
    supply.

    Settings:

        at: the middle of the triangle, '(6,1)'
        inp: where the wire of the + input ends
        inn: where the wire of the - input ends
        out: where the wire of the output ends
        cc: where the wire of the upper supply ends
        ee: where the wire of the lower supply ends
        flip: True puts the - input on top
        facing: where the output points, 'right' or 'left'
    """

    at: str | tuple[float, float]
    inp: str | tuple[float, float] | None = None
    inn: str | tuple[float, float] | None = None
    out: str | tuple[float, float] | None = None
    cc: str | tuple[float, float] | None = None
    ee: str | tuple[float, float] | None = None
    #: ``False`` puts the ``+`` input on top, as the book draws it.
    flip: bool = False
    #: Which side the output is on: ``"right"`` (default) or ``"left"``.
    facing: str = "right"

    #: The fields that hold a point, which may name a pin (``pinref``).
    POINTS: ClassVar[tuple[str, ...]] = ("at", *PINS)

    def centre(self, name: str = "opamp") -> Point:
        return parse_point(self.at, f"{name}.at")

    def target(self, pin: str, name: str = "opamp") -> Point | None:
        """The point this pin's wire runs to, if one was given."""
        text = getattr(self, pin)
        return None if text is None else parse_point(text, f"{name}.{pin}")

    def axis(self, name: str = "opamp") -> tuple[Point, Point]:
        """Back edge centre to apex: the segment the symbol is drawn along."""
        centre = self.centre(name)
        half = OPAMP_SIZE / 2.0
        step = half if self.facing == "right" else -half
        return Point(centre.x - step, centre.y), Point(centre.x + step, centre.y)

    def check(self, name: str = "opamp") -> None:
        if self.facing not in FACINGS:
            raise PlacementError(
                f"{name}: facing {self.facing!r} must be one of "
                f"{', '.join(FACINGS)}")
        self.centre(name)
        for pin in PINS:
            self.target(pin, name)

    def scaled(self, factor: float) -> "OpAmp":
        """The same op-amp with every point multiplied by ``factor``."""
        from dataclasses import replace

        def move(text):
            if text is None:
                return None
            p = parse_point(text, "opamp")
            return (p.x * factor, p.y * factor)

        return replace(self, at=move(self.at),
                       **{pin: move(getattr(self, pin)) for pin in PINS})

    def pins(self, name: str = "opamp") -> dict[str, Point]:
        """Where each pin is drawn, in figure coordinates."""
        return pins(self, name)

    def leads(self, name: str, connected: tuple[str, ...]
              ) -> dict[str, tuple[Point, Point]]:
        """The wires from the pins to the points the caller gave."""
        return leads(self, name, connected)

    def as_dict(self) -> dict:
        """The fields that are set, for a schematic file."""
        out = {}
        for f in fields(self):
            value = getattr(self, f.name)
            if value == f.default:
                continue
            out[f.name] = list(value) if isinstance(value, tuple) else value
        out["at"] = (list(self.at) if isinstance(self.at, tuple) else self.at)
        return out


def _local_up(spec: OpAmp) -> float:
    """Which local ``y`` the ``+`` input sits on.

    The symbol is drawn along its axis, so a left-facing op-amp is the same
    triangle turned by 180 degrees -- and that alone would carry the ``+``
    input to the bottom. This gives the builder the sign that keeps ``flip``
    meaning what it says on the page.
    """
    up = -1.0 if not spec.flip else 1.0
    return up if spec.facing == "right" else -up


def geometry(spec: OpAmp) -> dict[str, tuple[float, float]]:
    """Every pin's place in the symbol's own frame, plus the supply stubs.

    The frame runs along the axis: ``x`` from ``-half`` at the back edge to
    ``+half`` at the apex, ``y`` across it.

    **A pin is where its wire ends, not where the outline is.** Each lead is a
    real wire whose endpoint is the pin, so the two have to be the same point
    or the drawing and the netlist would disagree -- which is why the hold-out
    that keeps a wire out of the body lives here rather than at draw time:

    - an **input** ends half a stroke OUTSIDE the back edge, so its round cap
      stops on the outline's centreline and the outline's own stroke covers it.
      That is ``symbols.lead_stop``'s rule for any body met square on;
    - the **output** ends ON the apex. It needs no hold-out either way: the
      outline is stroked like the wire and its apex is a round join, so the
      blue disc there is the same size as the wire's own cap and covers it,
      and the wire's body runs away from the triangle rather than into it.
      (The amplifier's apex takes an inset instead -- ``_AMP_APEX_INSET`` --
      because its outline is thinner than the wire it meets.)
    """
    half = OPAMP_SIZE / 2.0
    up = _local_up(spec)
    # The supplies do not follow `flip`: it exchanges the inputs, and the
    # positive supply stays on the page's upper side.
    top = -1.0 if spec.facing == "right" else 1.0
    # The edge the supply stub leaves, and how far the outline is from the
    # axis there: the arms run from the back corners to the apex.
    sx = -half + OPAMP_SUPPLY_AT
    edge = half * (1.0 - (sx + half) / OPAMP_SIZE)
    back = -(half + STROKE / 2.0)
    return {
        "inp": (back, up * OPAMP_INPUT_OFFSET),
        "inn": (back, -up * OPAMP_INPUT_OFFSET),
        "out": (half, 0.0),
        "cc": (sx, top * (edge + OPAMP_SUPPLY_STUB)),
        "ee": (sx, -top * (edge + OPAMP_SUPPLY_STUB)),
        "cc_edge": (sx, top * edge),
        "ee_edge": (sx, -top * edge),
        "glyph_plus": (-half + OPAMP_GLYPH_INSET, up * OPAMP_GLYPH_OFFSET),
        "glyph_minus": (-half + OPAMP_GLYPH_INSET, -up * OPAMP_GLYPH_OFFSET),
    }


def _to_world(local: tuple[float, float], spec: OpAmp, name: str) -> Point:
    """A point in the symbol's frame, placed on the figure."""
    centre = spec.centre(name)
    x, y = local
    if spec.facing == "right":
        return Point(centre.x + x, centre.y + y)
    return Point(centre.x - x, centre.y - y)       # the same triangle, turned


def pins(spec: OpAmp, name: str = "opamp") -> dict[str, Point]:
    """Where each pin is drawn, in figure coordinates."""
    local = geometry(spec)
    return {pin: _to_world(local[pin], spec, name) for pin in PINS}


def leads(spec: OpAmp, name: str,
          connected: tuple[str, ...]) -> dict[str, tuple[Point, Point]]:
    """The wires from the pins to the points the caller gave.

    A pin leaves the symbol the way its side faces -- an input or the output
    across the figure, a supply up or down -- so a lead that has to turn does
    it once, at the far point's own line.
    """
    out: dict[str, tuple[Point, Point]] = {}
    here, centre = pins(spec, name), spec.centre(name)
    for pin in PINS:
        target = spec.target(pin, name)
        if target is None:
            continue
        if pin not in connected:
            raise PlacementError(
                f"{name}: {pin}= says where that pin's wire runs, but its "
                f"netlist row gives {pin} no net. The row lists "
                f"{', '.join(PINS)} in that order")
        start = here[pin]
        if start.distance(target) < EPS:
            continue
        dx, dy = start - centre                 # supplies leave vertically
        way = ((0.0, math.copysign(1.0, dy)) if pin in ("cc", "ee")
               else (math.copysign(1.0, dx), 0.0))
        to = target - start
        # A line's width back is not seen, and a pin is rarely a round number.
        if to[0] * way[0] + to[1] * way[1] < -STROKE:
            out_to = {(1, 0): "to the right", (-1, 0): "to the left",
                      (0, 1): "downward", (0, -1): "upward"}[way]
            raise PlacementError(
                f"{name}.{pin}: the wire to {target} would run back through "
                f"the triangle, whose pin {pin!r} is at {start} and leaves "
                f"{out_to}. Move the point out past the pin, or turn the "
                f"op-amp with facing= or flip=")
        corner = corner_along(start, way, target)
        for i, (a, b) in enumerate([(start, corner), (corner, target)]):
            if a.distance(b) >= EPS:
                out[f"{name}~{pin}{i or ''}"] = (a, b)
    return out
