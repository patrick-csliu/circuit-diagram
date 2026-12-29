"""Placing a part of the user's own that has no two ends to lie between.

Three pins do not fit on a segment's two ends, and neither do two on one side, as
a speaker's are. Such a part is placed as an
op-amp or a two-way switch is: by where the symbol goes and, for each pin, **the
point that pin's wire runs to**::

    ("npn", "Q1", ("b", "c", "0"), "Q_1"),              # the netlist row
    "Q1": At("(6,3)", b="(3,3)", c="(6,0)", e="(6,6)")

The pins' own coordinates are never written: they follow from the drawing. A pin
left out draws no wire, and is reached by naming it, as ``Q1.c``.

An ``At`` as written knows nothing of the shape it places. :func:`bind` gives it
the part, once the netlist has said which one that is.
"""
from __future__ import annotations

from .place import EPS, PlacementError, Point, corner_along, parse_point
from .style import STROKE

#: Where the drawing's right-hand side and its foot end up, by ``facing``. Its
#: top stays at the top, or goes to the left when it faces up or down -- the
#: rule a two-way switch follows, so facing left mirrors rather than turns over.
FACINGS = {
    "right": ((1, 0), (0, 1)),
    "left": ((-1, 0), (0, 1)),
    "up": ((0, -1), (1, 0)),
    "down": ((0, 1), (1, 0)),
}

#: Which side of the figure a direction is.
_SIDES = {(1, 0): "right", (-1, 0): "left", (0, -1): "above", (0, 1): "below"}


class At:
    """Where a part of the user's own sits, and where each of its wires runs to.

    ``at`` is the middle of its drawing. The part's own pin names are keywords,
    each the point that pin's wire ends at. ``facing`` is where the drawing's
    right-hand side points, and ``flip`` swaps its top and bottom.

    Settings:

        at: the middle of the part, '(6,1)'
        facing: where its right side points: 'right', 'left', 'up' or 'down'
        flip: True swaps its top and bottom
        wires: each pin's name, and the point its wire ends at, c='(6,0)'
    """

    #: The part this places, once it is known.
    part = None

    def __init__(self, at, *, facing: str = "right", flip: bool = False,
                 **wires) -> None:
        self.at = at
        self.facing = facing
        self.flip = flip
        self.wires = {pin: to for pin, to in wires.items() if to is not None}

    def __repr__(self) -> str:
        extra = [f"{k}={v!r}" for k, v in self.as_dict().items() if k != "at"]
        return f"At({', '.join([repr(self.at), *extra])})"

    def __eq__(self, other) -> bool:
        return isinstance(other, At) and self.as_dict() == other.as_dict()

    __hash__ = None

    # --- what a placement asks of any part placed by an object ---------------

    @property
    def POINTS(self) -> tuple[str, ...]:
        """The fields that hold a point, which may name a pin (``pinref``)."""
        return ("at", *self.wires)

    @property
    def pin_names(self) -> tuple[str, ...]:
        return tuple(self.part.pins)

    def __getattr__(self, name: str):
        try:
            return self.__dict__["wires"][name]
        except KeyError:
            raise AttributeError(name) from None

    def replaced(self, **points) -> "At":
        """The same, with some of its points changed; ``None`` drops a wire."""
        out = At(points.pop("at", self.at), facing=self.facing, flip=self.flip,
                 **{**self.wires, **points})
        out.part = self.part
        return out

    def as_dict(self) -> dict:
        """The fields that are set, for a schematic file."""
        out = {"at": self.at, **self.wires}
        out = {k: list(v) if isinstance(v, tuple) else v for k, v in out.items()}
        if self.facing != "right":
            out["facing"] = self.facing
        if self.flip:
            out["flip"] = True
        return out

    def centre(self, name: str = "part") -> Point:
        return parse_point(self.at, f"{name}.at")

    def check(self, name: str = "part") -> None:
        if self.facing not in FACINGS:
            raise PlacementError(
                f"{name}: facing {self.facing!r} must be one of "
                f"{', '.join(FACINGS)}")
        self.centre(name)
        for pin, to in self.wires.items():
            parse_point(to, f"{name}.{pin}")

    def scaled(self, factor: float) -> "At":
        """The same placement with every point multiplied by ``factor``."""
        def move(text):
            p = parse_point(text, "part")
            return (p.x * factor, p.y * factor)

        return self.replaced(at=move(self.at),
                             **{pin: move(to) for pin, to in self.wires.items()})

    # --- geometry ------------------------------------------------------------

    def _axes(self) -> tuple[tuple[int, int], tuple[int, int]]:
        right, foot = FACINGS[self.facing]
        return right, ((-foot[0], -foot[1]) if self.flip else foot)

    @property
    def mirrored(self) -> bool:
        """Is the drawing turned over, rather than only turned round?"""
        (a, b), (c, d) = self._axes()
        return a * d - b * c < 0

    def _turned(self, way: tuple[float, float]) -> tuple[float, float]:
        (a, b), (c, d) = self._axes()
        return a * way[0] + c * way[1], b * way[0] + d * way[1]

    def axis(self, name: str = "part") -> tuple[Point, Point]:
        """The drawing's left edge to its right, through the middle: the segment
        the symbol is drawn along."""
        centre, half = self.centre(name), self.part.reach / 2
        (a, b), _ = self._axes()
        return (Point(centre.x - a * half, centre.y - b * half),
                Point(centre.x + a * half, centre.y + b * half))

    def pins(self, name: str = "part") -> dict[str, Point]:
        """Where each pin is on the figure."""
        centre = self.centre(name)
        out = {}
        for pin, at in self.part.pins.items():
            x, y = self._turned(self.part.local(at))
            out[pin] = Point(centre.x + x, centre.y + y)
        return out

    def way(self, pin: str) -> tuple[int, int]:
        """The way a pin's wire leaves, on the figure."""
        return self._turned(self.part.outward(pin))

    def free_side(self) -> str:
        """The side to put a label on: one no wire leaves by, beside the symbol
        rather than over it where there is a choice."""
        taken = {_SIDES[self.way(pin)] for pin in self.part.pins}
        sides = ("right", "left", "above", "below")
        free = next((s for s in sides if s not in taken), None)
        if free is not None:
            return free
        ways = [_SIDES[self.way(pin)] for pin in self.part.pins]
        return min(sides, key=ways.count)       # a chip with pins all round

    def leads(self, name: str, connected: tuple[str, ...]
              ) -> dict[str, tuple[Point, Point]]:
        """The wires from the pins to the points the caller gave: out the way
        the pin faces, and one turn onto the point."""
        out: dict[str, tuple[Point, Point]] = {}
        here = self.pins(name)
        for pin, to in self.wires.items():
            start, target = here[pin], parse_point(to, f"{name}.{pin}")
            if start.distance(target) < EPS:
                continue
            way = self.way(pin)
            dx, dy = target - start
            if dx * way[0] + dy * way[1] < -STROKE:
                raise PlacementError(
                    f"{name}.{pin}: the wire to {target} would run back through "
                    f"the part, whose pin {pin!r} is at {start} and leaves "
                    f"{_OUT[_SIDES[way]]}. Move the point out past the pin, or "
                    f"turn the part with facing= or flip=")
            corner = corner_along(start, way, target)
            for i, (a, b) in enumerate([(start, corner), (corner, target)]):
                if a.distance(b) >= EPS:
                    out[f"{name}~{pin}{i or ''}"] = (a, b)
        return out


_OUT = {"right": "to the right", "left": "to the left", "above": "upward",
        "below": "downward"}


def bind(entries, circuit):
    """A placement whose ``At`` entries know the part each one places.

    Everything else is passed through, and so is a placement with none.
    """
    if not entries or not any(isinstance(v, At) for v in entries.values()):
        return entries
    return {name: _bound(name, value, circuit) if isinstance(value, At)
            else value for name, value in entries.items()}


def _bound(name: str, spec: At, circuit) -> At:
    if spec.part is not None:
        return spec
    comp = circuit.components.get(name)
    if comp is None:
        raise PlacementError(
            f"{name}: At(...) places a part, but {name!r} is not in the netlist")
    part = comp.type.art
    if part is None or not part.placed_by_at:
        how = {"opamp": "an OpAmp(...)", "switch": "a Switch(...)"}.get(
            comp.type.name, "a point, as '(3,3)'" if len(comp.type.pins) == 1
            else "a segment, as '(0,0)-(3,0)'")
        raise PlacementError(
            f"{name}: At(...) places a part of your own that has more than two "
            f"pins, or two that are not opposite each other. A "
            f"{comp.type.name} is placed by {how}")
    unknown = [pin for pin in spec.wires if pin not in part.pins]
    if unknown:
        raise PlacementError(
            f"{name}: a {comp.type.name} has no pin {unknown[0]!r}; its pins "
            f"are {', '.join(part.pins)}")
    out = spec.replaced()
    out.part = part
    return out


__all__ = ["At", "bind"]
