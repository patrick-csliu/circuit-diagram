"""Pin names as coordinates: ``R1.n`` wherever a placement takes a number.

Writing where one part goes usually means repeating where another one ended. A
placement may name that point instead::

    'V1': '(0,0)-(0,3)',
    'R1': 'V1.p-(3,V1.p)',              # from V1's first pin, level with it
    'C1': 'R1.n-(R1.n,V1.n)',           # from R1's end, down to V1's other pin
    'W1': 'V1.n-C1.n',

and then move ``V1`` and have the rest follow. For an op-amp or a two-way switch
it is more than a convenience: their pins sit where the art puts them, which is
rarely a round number.

In a coordinate's place a name is that pin's ``x`` or ``y``, whichever the slot
asks for; in a point's place it is the pin itself. A component's pins are the
ones its type declares, and a wire's two ends are ``p`` and ``n``, as they are
for a ``Current``. Names are looked up again at each ``component_scale``, where
the grid shrinks and the art does not, so what was level with a pin stays level
with it.

Everything after this module sees plain numbers.
"""
from __future__ import annotations

import re
from dataclasses import replace

from .place import (PlacementError, Point, parse_point, parse_segment,
                    spec_kinds)

_NAME = r"[^\s(),.]+\.[A-Za-z]\w*"
_COORD = r"[^\s(),]+"
_POINT = rf"(?:\(\s*{_COORD}\s*,\s*{_COORD}\s*\)|{_NAME})"
_IS_NAME = re.compile(_NAME)
_IS_POINT = re.compile(rf"\s*({_POINT})\s*")
_IS_SEGMENT = re.compile(rf"\s*({_POINT})\s*-\s*({_POINT})\s*")
_PAIR = re.compile(rf"\(\s*({_COORD})\s*,\s*({_COORD})\s*\)")


def _number(token) -> float | None:
    try:
        return float(token)
    except (TypeError, ValueError):
        return None


def _is_name(token) -> bool:
    return (isinstance(token, str) and _number(token) is None
            and _IS_NAME.fullmatch(token.strip()) is not None)


def names_pins(value) -> bool:
    """Does a placement entry, or any point inside one, name a pin?"""
    if isinstance(value, str):
        match = _IS_POINT.fullmatch(value) or _IS_SEGMENT.fullmatch(value)
        if match is None:
            return False
        for point in match.groups():
            pair = _PAIR.fullmatch(point)
            if any(_is_name(t) for t in (pair.groups() if pair else (point,))):
                return True
        return False
    if isinstance(value, (tuple, list)):
        return any(names_pins(v) or _is_name(v) for v in value)
    return any(names_pins(_field(value, f))
               for f in getattr(value, "POINTS", ()))


def _field(value, name: str):
    """One of the points an object holds. Those of an ``At`` are named after its
    part's pins, which may be called anything, also what an ``At`` has itself."""
    from .at import At
    if isinstance(value, At) and name != "at":
        return value.wires.get(name)
    return getattr(value, name)


def _replaced(value, **points):
    """``value`` with some of its points changed."""
    if hasattr(value, "replaced"):          # an At, whose pins are its part's
        return value.replaced(**points)
    return replace(value, **points)


class Resolver:
    """Turns pin names into numbers for one placement, at one scale.

    ``factor`` multiplies every number written, as ``component_scale`` does;
    a pin is then found from where its component is at that scale. ``circuit``
    says what each component's pins are called.
    """

    def __init__(self, entries, circuit, factor: float = 1.0) -> None:
        self._entries = dict(entries or {})
        self._circuit = circuit
        self._factor = factor
        self._parts: dict[str, dict[str, Point]] = {}
        self._ends: dict[tuple[str, int], Point] = {}
        self._working: list[str] = []

    def entry(self, value, where: str):
        """``value`` with every point in it as plain, scaled numbers."""
        if isinstance(value, str):
            for shape in (_IS_POINT, _IS_SEGMENT):
                match = shape.fullmatch(value)
                if match:
                    return "-".join(self._write(self._point(p, where))
                                    for p in match.groups())
            return value                    # not a placement: parsing says so
        if isinstance(value, (tuple, list)):
            if len(value) == 2 and not any(
                    isinstance(v, (tuple, list)) for v in value):
                return (self._coord(value[0], 0, where),
                        self._coord(value[1], 1, where))
            # A pair of points, either of which may be a pin by name alone.
            return tuple(self._point(v.strip(), where) if _is_name(v)
                         else self.entry(v, where) for v in value)
        points = getattr(value, "POINTS", ())
        return _replaced(value, **{
            f: self.entry(_field(value, f), f"{where}.{f}")
            for f in points if _field(value, f) is not None})

    @staticmethod
    def _write(point: tuple[float, float]) -> str:
        # repr, so the number read back is the pin's own to the last digit.
        return f"({point[0]!r},{point[1]!r})"

    def _point(self, text: str, where: str) -> tuple[float, float]:
        pair = _PAIR.fullmatch(text)
        if pair:
            return (self._coord(pair.group(1), 0, where),
                    self._coord(pair.group(2), 1, where))
        pin = self._pin(text, where)
        return pin.x, pin.y

    def _coord(self, token, axis: int, where: str) -> float:
        number = _number(token)
        if number is not None:
            return number * self._factor
        if not _is_name(token):
            raise PlacementError(
                f"{where}: cannot read the coordinate {token!r}; write a "
                f"number, or a pin such as 'U1.inn'")
        pin = self._pin(token.strip(), where)
        return pin.y if axis else pin.x

    def _pin(self, text: str, where: str) -> Point:
        name, pin = text.split(".")
        entry = self._entries.get(name)
        if entry is None:
            raise PlacementError(
                f"{where}: {text!r} names a pin of {name!r}, which is not in "
                f"the placement")
        if isinstance(entry, tuple(spec_kinds().values())):
            pins = list(getattr(entry, "pin_names", entry.POINTS[1:]))
        elif hasattr(entry, "POINTS"):
            raise PlacementError(
                f"{where}: {text!r} names a pin of {name!r}, which is a "
                f"network box and has none")
        else:
            comp = self._circuit.components.get(name)
            pins = list(comp.connected_pins if comp else ("p", "n"))
        if pin not in pins:
            raise PlacementError(
                f"{where}: {name!r} has no pin {pin!r}; its pins are "
                f"{', '.join(pins)}")
        if hasattr(entry, "POINTS"):
            return self._spec_pins(name, entry)[pin]
        return self._end(name, entry, pins.index(pin), pin)

    def _enter(self, what: str) -> None:
        if what in self._working:
            raise PlacementError(
                f"{what} is placed by itself: "
                f"{' -> '.join([*self._working, what])}")
        self._working.append(what)

    def _spec_pins(self, name: str, part) -> dict[str, Point]:
        """The pins of an op-amp or a two-way switch, which follow from where
        it is and never from where its wires go."""
        if name not in self._parts:
            self._enter(name)
            bare = _replaced(part, **{f: None for f in part.POINTS if f != "at"},
                             at=self.entry(part.at, f"{name}.at"))
            bare.check(name)
            self._working.pop()
            self._parts[name] = bare.pins(name)
        return self._parts[name]

    def _end(self, name: str, entry, index: int, pin: str) -> Point:
        """One end of a component or a wire placed along a segment.

        One end, not the segment: ``'R1': '(0,3)-(3,R1.p)'`` is level with its
        own start, which is only a circle if the whole of it is asked for."""
        if (name, index) not in self._ends:
            self._enter(f"{name}.{pin}")
            self._ends[name, index] = parse_point(
                self.entry(self._written(name, entry, index), name), name)
            self._working.pop()
        return self._ends[name, index]

    @staticmethod
    def _written(name: str, entry, index: int):
        """The point at one end of a placement entry, as it was written."""
        if isinstance(entry, str):
            match = _IS_SEGMENT.fullmatch(entry) or _IS_POINT.fullmatch(entry)
            points = match.groups() if match else ()
        elif any(isinstance(v, (tuple, list)) for v in entry):
            points = entry
        else:
            points = (entry,)
        if index < len(points):
            return points[index]
        parse_segment(entry, name)              # says what is wrong with it
        raise PlacementError(f"{name}: cannot read placement {entry!r}")


def resolved(entries, circuit) -> dict:
    """A placement with its pin names replaced by numbers. Entries that name
    none are passed through untouched."""
    if not entries or not any(names_pins(v) for v in entries.values()):
        return entries
    resolver = Resolver(entries, circuit)
    return {name: resolver.entry(value, str(name)) if names_pins(value)
            else value for name, value in entries.items()}
