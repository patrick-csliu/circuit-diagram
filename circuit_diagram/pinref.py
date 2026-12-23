"""Pin names as coordinates: ``U1.inn`` wherever a placement takes a number.

An op-amp's pins, and a two-way switch's contacts, sit where the art puts them,
which is rarely a round number. Rather than have a caller work one out, a
placement may name it::

    'U1': OpAmp(at='(9,6)', flip=True, inp='(7.5,9)', out='(12,6)'),
    'R1': '(0,U1.inn)-(3,U1.inn)',      # level with the pin
    'W1': '(3,U1.inn)-U1.inn',          # and into it

In a coordinate's place a name is that pin's ``x`` or ``y``, whichever the slot
asks for; in a point's place it is the pin itself. Names are looked up again at
each ``component_scale``, where the grid shrinks and the art does not, so what
was level with a pin stays level with it.

Everything after this module sees plain numbers.
"""
from __future__ import annotations

import re
from dataclasses import replace

from .place import PlacementError, Point, spec_parts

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
    return any(names_pins(getattr(value, f))
               for f in getattr(value, "POINTS", ()))


class Resolver:
    """Turns pin names into numbers for one placement, at one scale.

    ``factor`` multiplies every number written, as ``component_scale`` does;
    a pin is then found from its part's scaled position and its fixed art.
    """

    def __init__(self, entries, factor: float = 1.0) -> None:
        self._entries = dict(entries or {})
        self._factor = factor
        self._pins: dict[str, dict[str, Point]] = {}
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
            return tuple(self.entry(v, where) for v in value)
        points = getattr(value, "POINTS", ())
        return replace(value, **{
            f: self.entry(getattr(value, f), f"{where}.{f}")
            for f in points if getattr(value, f) is not None})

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
        pins = self._pins_of(name, text, where)
        if pin not in pins:
            raise PlacementError(
                f"{where}: {name!r} has no pin {pin!r}; its pins are "
                f"{', '.join(pins)}")
        return pins[pin]

    def _pins_of(self, name: str, text: str, where: str) -> dict[str, Point]:
        if name in self._pins:
            return self._pins[name]
        part = self._entries.get(name)
        kinds = spec_parts()
        if not isinstance(part, tuple(kinds.values())):
            what = ("is not in the placement" if part is None
                    else "is not placed by one")
            raise PlacementError(
                f"{where}: {text!r} names a pin of {name!r}, which {what}. "
                f"Only a part placed by "
                f"{' or '.join(c.__name__ for c in kinds.values())} has pins "
                f"to name")
        if name in self._working:
            raise PlacementError(
                f"{name}.at depends on its own pins: "
                f"{' -> '.join([*self._working, name])}")
        self._working.append(name)
        # Its pins follow from where it is, never from where its wires go.
        bare = replace(part, **{f: None for f in part.POINTS if f != "at"},
                       at=self.entry(part.at, f"{name}.at"))
        bare.check(name)
        self._working.pop()
        self._pins[name] = bare.pins(name)
        return self._pins[name]


def resolved(entries) -> dict:
    """A placement with its pin names replaced by numbers. Entries that name
    none are passed through untouched."""
    if not entries or not any(names_pins(v) for v in entries.values()):
        return entries
    resolver = Resolver(entries)
    return {name: resolver.entry(value, str(name)) if names_pins(value)
            else value for name, value in entries.items()}
