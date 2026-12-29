"""The two-way switch: three contacts placed by where their wires run.

A switch with a second throw (SPDT) has more pins than a segment has ends, so,
like an op-amp, it is placed by an object rather than a segment. A
:class:`Switch` says where the symbol goes and, for each pin, **the point that
pin's wire runs to**::

    ('switch', 'S1', ('in', 'a', 'b'), r'S_1'),      # the netlist row
    'S1': Switch(at='(3,0)', p='(0,0)', a='(9,3)', b='(6,3)', to='a')

The contacts' own coordinates are never written: the symbol's size is fixed
art, so they are worked out. Each lead is emitted as an ordinary wire, which is
what lets validation, junction dots and corner rounding see all three pins.

A two-pin switch (SPST) fits on a segment and is still placed along one.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, replace
from typing import ClassVar

from .place import EPS, PlacementError, Point, corner_along, parse_point
from .style import SWITCH_HALF, SWITCH_LIFT

#: The pins, in netlist order: the common contact, then the two throws.
PINS = ("p", "a", "b")

#: Which contacts the blade can rest on.
THROWS = ("a", "b")

#: Which way the throws point from the common contact, as the unit vector of
#: the symbol's own ``x`` axis on the page.
FACINGS = {"right": (1, 0), "down": (0, 1), "left": (-1, 0), "up": (0, -1)}


@dataclass(frozen=True)
class Switch:
    """Where a two-way switch sits, and where each of its wires runs to.

    ``at`` is the symbol's centre. ``p``, ``a`` and ``b`` are the points those
    pins' wires end at, or ``None`` to leave the contact as it is and draw to
    it yourself.

    Settings:

        at: the middle of the symbol, '(3,0)'
        p: where the wire of the common contact ends
        a: where the wire of contact a ends
        b: where the wire of contact b ends
        to: the contact it stands on, 'a' or 'b'
        facing: where a and b point: 'right', 'left', 'up' or 'down'
    """

    at: str | tuple[float, float]
    p: str | tuple[float, float] | None = None
    a: str | tuple[float, float] | None = None
    b: str | tuple[float, float] | None = None
    #: Which throw the blade rests on. Only the drawing: the netlist keeps the
    #: three nets apart whichever way the switch is thrown.
    to: str = "a"
    #: Which way the throws point: ``"right"``, ``"left"``, ``"up"``, ``"down"``.
    facing: str = "right"

    #: The fields that hold a point, which may name a pin (``pinref``).
    POINTS: ClassVar[tuple[str, ...]] = ("at", *PINS)

    def centre(self, name: str = "switch") -> Point:
        return parse_point(self.at, f"{name}.at")

    def target(self, pin: str, name: str = "switch") -> Point | None:
        """The point this pin's wire runs to, if one was given."""
        text = getattr(self, pin)
        return None if text is None else parse_point(text, f"{name}.{pin}")

    def axis(self, name: str = "switch") -> tuple[Point, Point]:
        """Common contact to midway between the throws: the segment the symbol
        is drawn along."""
        return (_to_world((-SWITCH_HALF, 0.0), self, name),
                _to_world((SWITCH_HALF, 0.0), self, name))

    def check(self, name: str = "switch") -> None:
        if self.facing not in FACINGS:
            raise PlacementError(
                f"{name}: facing {self.facing!r} must be one of "
                f"{', '.join(FACINGS)}")
        if self.to not in THROWS:
            raise PlacementError(
                f"{name}: to {self.to!r} must be one of {', '.join(THROWS)} -- "
                f"the throw the blade rests on")
        self.centre(name)
        for pin in PINS:
            self.target(pin, name)

    def scaled(self, factor: float) -> "Switch":
        """The same switch with every point multiplied by ``factor``."""
        def move(text):
            if text is None:
                return None
            p = parse_point(text, "switch")
            return (p.x * factor, p.y * factor)

        return replace(self, at=move(self.at),
                       **{pin: move(getattr(self, pin)) for pin in PINS})

    def as_dict(self) -> dict:
        """The fields that are set, for a schematic file."""
        out = {}
        for f in fields(self):
            value = getattr(self, f.name)
            if value != f.default:
                out[f.name] = list(value) if isinstance(value, tuple) else value
        return out

    def pins(self, name: str = "switch") -> dict[str, Point]:
        """Where each contact is drawn, in figure coordinates."""
        return {pin: _to_world(xy, self, name)
                for pin, xy in geometry(self).items()}

    def leads(self, name: str, connected: tuple[str, ...]
              ) -> dict[str, tuple[Point, Point]]:
        """The wires from the contacts to the points the caller gave.

        A wire leaves along the symbol -- the common's backward, a throw's
        forward -- and turns once onto its point. A point on the other side of
        the contact would send it back across the symbol, so that one leaves
        sideways instead and turns the other way.
        """
        ux, uy = FACINGS[self.facing]
        out: dict[str, tuple[Point, Point]] = {}
        here = self.pins(name)
        for pin in PINS:
            target = self.target(pin, name)
            if pin not in connected or target is None:
                continue
            start = here[pin]
            if start.distance(target) < EPS:
                continue
            dx, dy = target - start
            onward = (dx * ux + dy * uy) * (-1 if pin == "p" else 1)
            sideways = abs(dx * uy - dy * ux)
            if onward < -EPS and sideways < EPS:
                raise PlacementError(
                    f"{name}.{pin}: the wire to {target} would run back "
                    f"through the switch, whose {pin!r} contact is at {start} "
                    f"facing {self.facing}. Move the point, or turn the switch "
                    f"with facing=...")
            # The corner is level with the start along the axis, or across it.
            along = (uy == 0) == (onward >= -EPS)
            corner = corner_along(start, (along, not along), target)
            for i, (a, b) in enumerate([(start, corner), (corner, target)]):
                if a.distance(b) >= EPS:
                    out[f"{name}~{pin}{i or ''}"] = (a, b)
        return out


def geometry(spec: Switch) -> dict[str, tuple[float, float]]:
    """Each contact's centre in the symbol's own frame.

    A lead ends at the *centre* of its contact, whose solid white fill covers
    the end -- the rule every switch contact follows (``symbols.lead_stop``).
    ``a`` is the upper throw, or the left one when the switch faces up or down;
    the sign undoes the half turn that facing left or down would give it.
    """
    up = -1.0 if spec.facing in ("right", "up") else 1.0
    return {
        "p": (-SWITCH_HALF, 0.0),
        "a": (SWITCH_HALF, up * SWITCH_LIFT),
        "b": (SWITCH_HALF, -up * SWITCH_LIFT),
    }


def _to_world(local: tuple[float, float], spec: Switch, name: str) -> Point:
    """A point in the symbol's frame, turned and placed on the figure."""
    centre = spec.centre(name)
    ux, uy = FACINGS[spec.facing]
    x, y = local
    return Point(centre.x + ux * x - uy * y, centre.y + uy * x + ux * y)


def contacts(placements) -> list[Point]:
    """Every contact of every two-way switch in a placement.

    The contact is the mark for its point, so nothing else is drawn there: no
    junction dot over it, and no corner rounded away from it.
    """
    return [point for name, placement in placements.items()
            if isinstance(placement.spec, Switch)
            for point in placement.spec.pins(name).values()]
