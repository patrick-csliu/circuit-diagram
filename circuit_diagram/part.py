"""Components a user makes: a name, its pins, and a shape.

A :class:`Part` is drawn on a page of its own, at real size -- ten units of the
drawing are one unit of the grid -- and used like any built-in type::

    diode = Part("diode", pins={"p": (0, 5), "n": (10, 5)},
                 path="M 0,0 L 10,5 L 0,10 Z M 10,0 V 10")

    draw([("diode", "D1", ("a", "b"), "D_1"), ...], parts=[diode])

The shape is the user's. Everything a figure needs to look like one hand drew it
is not: line thickness, rounded joins, black wires, where a wire stops, how far
off the label stands. Those come from here, by the same rules our own symbols
follow (``symbols.py``), so a part is checked before it is used and each rule it
breaks is named.

What a part becomes is a :class:`~circuit_diagram.components.ComponentType`
like any other, carrying the part as its ``art``. The types belong to one
circuit: the registry in ``components.py`` is never changed.
"""
from __future__ import annotations

import keyword
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from functools import cached_property
from os import PathLike

from . import outline
from .components import TYPES, ComponentType
from .style import BLACK, STROKE

#: Grid units in one unit of a part's drawing.
UNIT = 0.1

#: The side of a part's page when it is not given.
SIZE = 10.0

#: How near, in drawing units, counts as touching a pin or lying on an edge.
NEAR = 0.1

#: ``like``, by how many pins the part has, and the behaviour each one is.
LIKE = {
    1: {"gnd": "ground", "supply": "supply"},
    2: {"V": "source"},
}

#: Built-in types whose shape a part may take over with ``replace=True``.
REPLACEABLE = ("R", "C", "Cpol", "D", "V", "I", "v", "i", "xbox", "amp", "gnd")

#: Why the others may not be.
_FIXED = {
    "L": "coupled coils are turned to face each other",
    "square": "its label is written inside it",
    "switch": "its contacts and blade are its own",
    "cswitch": "its contacts and blade are the open switch's",
    "opamp": "its five pins are its own",
    "K": "it is a link between two coils",
    "T": "it is a link between two coils",
    "wire": "it is only a line",
}

#: Names ``At(...)`` takes itself, so that the pins of a part it places cannot.
RESERVED_PINS = ("at", "facing", "flip", "self")

#: The way a pin's wire leaves, by the edge it is on.
OUTWARD = {"left": (-1, 0), "right": (1, 0), "top": (0, -1), "bottom": (0, 1)}


class PartError(ValueError):
    """A part that breaks one of the rules every component follows."""


@dataclass(frozen=True)
class Part:
    """A component type of the user's own.

    ``pins`` maps each pin's name to the point on the page where its wire
    touches, in the order the netlist row lists them. A part whose two pins are
    opposite each other, in the middle of the left and the right edge, lies
    along its wire and is placed by a segment; one with other pins, or more of
    them, is placed by an :class:`~circuit_diagram.At`. ``path`` is drawn as
    lines and ``solid`` is filled in; both are SVG path data. The page is
    ``width`` by ``height``, 10 by 10 unless given.

    ``upright`` is what has to be read, such as a letter or a sign: path data
    drawn as lines, or a list of them, each a mark of its own. The shape turns
    with its wire; a mark goes with it and is turned back about its own middle,
    so it always reads the way it was drawn. ``{"solid": "M ..."}`` in place of
    the text is a mark that is filled in.

    ``like`` gives it a built-in type's place in the layout, not its looks:
    ``"gnd"`` or ``"supply"`` for one pin, ``"V"`` for two.

    ``replace=True`` says the name is meant to be a built-in type's, whose shape
    this one takes over; what the type does stays as it was.

    Settings:

        name: the type name used in a netlist row, 'LED'
        pins: {'a': (0, 5), 'k': (10, 5)}, where the wires touch, in row order
        path: SVG path data drawn as lines
        solid: SVG path data that is filled in
        width: of the page it is drawn on
        height: of the page it is drawn on
        like: the built-in type it is laid out as: 'V', 'gnd' or 'supply'
        color: any SVG colour; None is black
        replace: True to take the place of the built-in type of that name
        upright: letters and signs that stay level when the part turns
    """

    name: str
    pins: Mapping[str, tuple[float, float]]
    path: str | None = None
    solid: str | None = None
    width: float = SIZE
    height: float = SIZE
    like: str | None = None
    color: str | None = None
    replace: bool = False
    upright: str | Mapping | list | tuple | None = None

    #: The shape, read: ``path`` and ``solid`` as ``outline`` segments.
    _lines: list = field(init=False, repr=False, compare=False)
    _solids: list = field(init=False, repr=False, compare=False)
    #: The upright marks, read: lines, solids and the middle of each.
    _marks: list = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        self._check_name()
        self._check_size()
        self._check_pins()
        self._check_like()
        self._check_color()
        self._check_shape()
        self._check_marks()

    def __getstate__(self) -> dict:
        """Only what was given and read; the rest is worked out again."""
        return {f.name: getattr(self, f.name) for f in fields(self)}

    def as_dict(self) -> dict:
        """The fields that are set, for a schematic file."""
        out = {"name": self.name,
               "pins": {pin: list(at) for pin, at in self.pins.items()}}
        for f in fields(self):
            value = getattr(self, f.name)
            if f.init and f.name not in out and value != f.default:
                out[f.name] = list(value) if f.name == "upright" else value
        return out

    # --- from a drawing, and back to one -------------------------------------

    @classmethod
    def load(cls, file, *, name: str | None = None, like: str | None = None,
             color: str | None = None, width: float | None = None,
             replace: bool | None = None) -> "Part":
        """A part drawn in an SVG file, named after the file unless ``name`` is
        given. :meth:`template` writes a file to start from.

        A small shape whose id is ``pin1-p`` marks the first pin, called ``p``.
        One unit of the drawing is one unit of the part; for a file in pixels or
        millimetres give the ``width`` it should have, and its height follows.
        """
        from .part_svg import load
        return load(file, name=name, like=like, color=color, width=width,
                    replace=replace)

    @classmethod
    def from_svg(cls, name: str, svg: str, *, like: str | None = None,
                 color: str | None = None, width: float | None = None,
                 replace: bool | None = None) -> "Part":
        """The same, from SVG code rather than a file."""
        from .part_svg import from_svg
        return from_svg(name, svg, like=like, color=color, width=width,
                        replace=replace)

    @staticmethod
    def template(file, pins: int = 2, width: float = SIZE,
                 height: float = SIZE):
        """Write an SVG file to draw a part in: its page, its pins, and a
        resistor and a voltage source at real size to draw next to. Returns the
        path. A file that is there already is left alone, with an error."""
        from .part_svg import template
        return template(file, pins, width, height)

    def _repr_svg_(self) -> str:
        from .part_svg import preview
        return preview(self)

    def show(self) -> None:
        """Show the part with its pins marked, next to our own symbols at the
        same scale: under a notebook cell, or in the web browser."""
        from .screen import show
        show(self._repr_svg_(), self.name)

    # --- the rules ----------------------------------------------------------

    def _fail(self, why: str):
        raise PartError(f"part {self.name!r}: {why}")

    def _check_name(self) -> None:
        if not isinstance(self.name, str) or not re.fullmatch(
                r"[A-Za-z][A-Za-z0-9_-]*", self.name):
            self._fail("a name starts with a letter and holds only letters, "
                       "digits, _ and -")
        ours = next((t for t in TYPES if t == self.name),
                    next((t for t in TYPES
                          if t.lower() == self.name.lower()), None))
        if not self.replace:
            if ours == self.name:
                hint = (f" To give {ours!r} this shape, say so with "
                        f"replace=True." if ours in REPLACEABLE else "")
                self._fail(f"{ours!r} is a built-in type. Pick another name."
                           + hint)
            if ours is not None:
                self._fail(f"the name differs from the built-in {ours!r} only "
                           f"in its capitals, and the two would be mixed up. "
                           f"Pick another name.")
        elif self.name in REPLACEABLE:
            pass
        elif self.name in TYPES:
            why = _FIXED.get(self.name, "it is a mark, not a shape")
            self._fail(f"{self.name!r} cannot be replaced: {why}. These can: "
                       f"{', '.join(REPLACEABLE)}.")
        else:
            self._fail(f"replace=True, but there is no built-in {self.name!r}. "
                       f"These can be replaced: {', '.join(REPLACEABLE)}.")

    def _check_size(self) -> None:
        for what in ("width", "height"):
            try:
                value = float(getattr(self, what))
            except (TypeError, ValueError):
                value = 0.0
            if not 0 < value < float("inf"):
                self._fail(f"{what} must be a number above zero, not "
                           f"{getattr(self, what)!r}")
            object.__setattr__(self, what, value)

    def _check_pins(self) -> None:
        if not isinstance(self.pins, Mapping):
            self._fail("pins maps each pin's name to its point, as "
                       "{'p': (0, 5), 'n': (10, 5)}")
        pins = {}
        for pin, at in self.pins.items():
            if not isinstance(pin, str) or not re.fullmatch(
                    r"[A-Za-z][A-Za-z0-9_]*", pin):
                self._fail(f"pin {pin!r}: a pin's name is a plain word, because "
                           f"a placement writes it after a dot, as Q1.c")
            try:
                x, y = at
                pins[pin] = (float(x), float(y))
            except (TypeError, ValueError):
                self._fail(f"pin {pin!r} needs the point its wire touches, as "
                           f"(0, 5), not {at!r}")
        if not pins:
            self._fail("a part has at least one pin")
        object.__setattr__(self, "pins", pins)
        for pin in pins:
            self.edge(pin)
        taken: dict = {}
        for pin, at in pins.items():
            if at in taken:
                self._fail(f"pins {taken[at]!r} and {pin!r} are both at "
                           f"{_pt(at)}")
            taken[at] = pin
        if len(pins) == 2 and self.placed_by_at:
            on = {self.edge(pin) for pin in pins}
            if on in ({"left", "right"}, {"top", "bottom"}):
                first, second = pins
                self._fail(f"pins {first!r} and {second!r} are opposite each "
                           f"other, so this part lies along its wire. Draw it "
                           f"lying flat: {first!r} belongs at "
                           f"{_pt((0, self.height / 2))}, the middle of the left "
                           f"edge, and {second!r} at "
                           f"{_pt((self.width, self.height / 2))}, the middle of "
                           f"the right")
        if self.placed_by_at:
            for pin in pins:
                if pin in RESERVED_PINS or keyword.iskeyword(pin):
                    self._fail(f"a part that is placed by At(...) cannot call a "
                               f"pin {pin!r}: it would be written "
                               f"At('(x,y)', {pin}=...), where that word is taken")
        if self.replace and self.placed_by_at and len(pins) == 2:
            self._fail(f"replacing {self.name!r} keeps its first pin in the "
                       f"middle of the left edge, at {_pt((0, self.height / 2))}, "
                       f"and its second in the middle of the right, at "
                       f"{_pt((self.width, self.height / 2))}")
        if self.replace:
            ours = TYPES[self.name].pins
            if tuple(pins) != ours:
                self._fail(f"replacing {self.name!r} keeps its pins, which are "
                           f"{', '.join(ours)} in that order, not "
                           f"{', '.join(pins)}")

    @property
    def placed_by_at(self) -> bool:
        """Is it placed by an ``At``, having no two ends to lay along a segment?

        One pin hangs from a point. Two that are opposite each other, in the
        middle of the left and the right edge, are the ends of a segment.
        """
        if len(self.pins) == 1:
            return False
        ends = ((0.0, self.height / 2), (self.width, self.height / 2))
        return len(self.pins) != 2 or any(
            max(abs(at[0] - x), abs(at[1] - y)) > 1e-6
            for at, (x, y) in zip(self.pins.values(), ends))

    def edge(self, pin: str) -> str:
        """The edge of the page a pin is on, which is the way its wire leaves."""
        x, y = self.pins[pin]
        on = [side for side, off in (("left", x), ("right", self.width - x),
                                     ("top", y), ("bottom", self.height - y))
              if abs(off) < 1e-6]
        inside = (-1e-6 <= x <= self.width + 1e-6
                  and -1e-6 <= y <= self.height + 1e-6)
        page = f"the {self.width:g} by {self.height:g} page"
        if not on or not inside:
            self._fail(f"pin {pin!r} is at {_pt((x, y))}, which is not on an "
                       f"edge of {page}")
        if len(on) > 1:
            self._fail(f"pin {pin!r} is at {_pt((x, y))}, a corner of {page}. "
                       f"Move it along an edge, so that it is clear which way "
                       f"its wire leaves")
        return on[0]

    def _check_like(self) -> None:
        if self.like is None:
            return
        if self.replace:
            self._fail(f"replacing {self.name!r} keeps what it does, so like= "
                       f"cannot be given as well")
        allowed = {} if self.placed_by_at else LIKE[len(self.pins)]
        if self.like not in allowed:
            count = len(self.pins)
            choice = (f"can be like {' or '.join(map(repr, allowed))}" if allowed
                      else "has no like= to choose")
            what = ("a part that is placed by At(...)" if self.placed_by_at else
                    f"a part with {count} pin{'s' * (count > 1)}")
            self._fail(f"like={self.like!r}: {what} {choice}")

    def _check_color(self) -> None:
        from .text import check_color
        try:
            check_color(self.color)
        except ValueError as error:
            self._fail(str(error))

    def _check_shape(self) -> None:
        if not self.path and not self.solid:
            self._fail("nothing is drawn: give path=, solid= or both")
        for given, kept in (("path", "_lines"), ("solid", "_solids")):
            text = getattr(self, given)
            try:
                read = outline.parse(text) if text else []
            except outline.PathError as error:
                self._fail(f"{given}: {error}")
            object.__setattr__(self, kept, read)
        runs = self._runs
        x0, y0, x1, y1 = outline.bounds(runs)
        if (min(x0, y0) < -NEAR or x1 > self.width + NEAR
                or y1 > self.height + NEAR):
            self._fail(f"the shape runs from {_pt((x0, y0))} to {_pt((x1, y1))},"
                       f" off its {self.width:g} by {self.height:g} page. Make "
                       f"the page bigger with width= and height=, or the shape "
                       f"smaller")
        for pin, at in self.pins.items():
            gap = outline.distance(at, runs)
            if gap > NEAR:
                self._fail(f"the shape does not touch pin {pin!r} at {_pt(at)}: "
                           f"its nearest part is {gap:.2g} away, and a wire "
                           f"would end in the air")

    def _check_marks(self) -> None:
        given = self.upright
        if given is None or isinstance(given, (str, Mapping)):
            given = [given] if given else []
        if not isinstance(given, (list, tuple)):
            self._fail(f"upright is path data, or a list of it with one entry "
                       f"for each mark, not {given!r}")
        kept, marks = [], []
        for i, mark in enumerate(given, 1):
            what = "the upright mark" if len(given) == 1 else f"upright mark {i}"
            if isinstance(mark, str):
                mark = {"path": mark}
            if (not isinstance(mark, Mapping) or not mark
                    or set(mark) - {"path", "solid"}
                    or not all(isinstance(v, str) for v in mark.values())):
                self._fail(f"{what} is path data such as 'M 3,3 L 5,7 L 7,3', "
                           f"or {{'solid': ...}} for a filled one, not {mark!r}")
            read = {}
            for kind, text in mark.items():
                try:
                    read[kind] = outline.parse(text) if text else []
                except outline.PathError as error:
                    self._fail(f"{what}: {error}")
            lines, solids = read.get("path", []), read.get("solid", [])
            runs = outline.lines(lines) + outline.lines(solids)
            if not runs:
                self._fail(f"{what} draws nothing")
            x0, y0, x1, y1 = outline.bounds(runs)
            middle = ((x0 + x1) / 2, (y0 + y1) / 2)
            self._check_room(what, middle, (x1 - x0) / 2, (y1 - y0) / 2)
            kept.append(mark["path"] if set(mark) == {"path"} else dict(mark))
            marks.append((lines, solids, middle))
        object.__setattr__(self, "upright", tuple(kept) or None)
        object.__setattr__(self, "_marks", marks)

    def _check_room(self, what: str, middle, wide: float, high: float) -> None:
        """A mark has to fit the page as it is drawn, and -- where the part can
        be stood on end -- across it."""
        x, y = middle
        ways = [(wide, high, "")]
        if len(self.pins) > 1:
            ways.append((high, wide, " when the part is stood on end, because "
                         "it stays level while the shape turns"))
        for w, h, when in ways:
            if (x - w < -NEAR or y - h < -NEAR or x + w > self.width + NEAR
                    or y + h > self.height + NEAR):
                self._fail(f"{what} does not fit its {self.width:g} by "
                           f"{self.height:g} page{when}. Make it smaller, or "
                           f"nearer the middle")

    # --- what it is to the rest of the package ------------------------------

    @cached_property
    def _runs(self) -> list:
        return outline.lines(self._lines) + outline.lines(self._solids)

    @cached_property
    def _to_local(self):
        """From the page to the symbol's own frame, in grid units.

        That frame has the wire running along ``x`` and, for one or two pins,
        the first pin at its negative end. A one-pin part is drawn hanging
        whichever way it faces, so the page is turned to lay it along ``x``.
        """
        if len(self.pins) != 1:
            cx, cy = self.width / 2, self.height / 2
            return lambda p: ((p[0] - cx) * UNIT, (p[1] - cy) * UNIT)
        (pin, at), = self.pins.items()
        ux, uy = (-v for v in OUTWARD[self.edge(pin)])
        half = self.reach / 2
        return lambda p: (
            ((p[0] - at[0]) * ux + (p[1] - at[1]) * uy) * UNIT - half,
            ((p[1] - at[1]) * ux - (p[0] - at[0]) * uy) * UNIT)

    def local(self, at: outline.Point) -> outline.Point:
        """A point of the page in the symbol's own frame."""
        return self._to_local(at)

    def outward(self, pin: str) -> tuple[int, int]:
        """The way a pin's wire leaves the page."""
        return OUTWARD[self.edge(pin)]

    @property
    def reach(self) -> float:
        """How long it is along its wire, in grid units."""
        upright = (len(self.pins) == 1
                   and self.edge(next(iter(self.pins))) in ("top", "bottom"))
        return (self.height if upright else self.width) * UNIT

    @cached_property
    def type(self) -> ComponentType:
        """The component type the rest of the package sees."""
        ours = TYPES[self.name] if self.replace else None
        across = max(abs(y) for run in self._runs
                     for _, y in map(self._to_local, run)) + STROKE / 2
        for quarter in (0.0, math.pi / 2):          # a mark, lying either way
            across = max([across, *(
                abs(y) + STROKE / 2 for lines, solids, middle in self._marks
                for run in outline.lines(lines) + outline.lines(solids)
                for _, y in map(self._level(middle, quarter), run))])
        stops = hang = None
        if len(self.pins) == 2 and not self.placed_by_at:
            stops = tuple(self.reach / 2 + (STROKE / 2 if self._flat(pin) else 0)
                          for pin in self.pins)
        elif len(self.pins) == 1:
            ux, uy = (-v for v in OUTWARD[self.edge(next(iter(self.pins)))])
            hang = (ux * self.reach, uy * self.reach)
        return ComponentType(
            name=self.name, pins=tuple(self.pins),
            color=self.color or (ours.color if ours else BLACK),
            behaviour=(ours.behaviour if ours else
                       LIKE.get(len(self.pins), {}).get(self.like, "plain")),
            stops=stops, across=across, body=self.reach, hang=hang, art=self)

    def _level(self, middle, angle: float, put=lambda p: p):
        """From the page to the symbol's frame, for an upright mark.

        Its middle goes where ``put`` takes that point of the shape. The rest
        is turned back by ``angle``, the way the symbol is turned on the
        figure, so that together the two leave it as it was drawn.
        """
        mx, my = put(self._to_local(middle))
        c, s = math.cos(angle), math.sin(angle)

        def level(p):
            x, y = (p[0] - middle[0]) * UNIT, (p[1] - middle[1]) * UNIT
            return mx + c * x + s * y, my - s * x + c * y
        return level

    def _flat(self, pin: str) -> bool:
        """Does the wire meet an edge here, square on, rather than a point?

        An edge has the wire held out by its cap's reach, so that none of it
        shows on the inside. A line's end or a corner's tip is round and as wide
        as the wire, so the two are centred on one another and merge. A solid
        has no outline to reach, and covers the cap: held out, it would show.
        """
        solids = outline.lines(self._solids)
        if solids and outline.distance(self.pins[pin], solids) <= NEAR:
            return False
        return outline.meets_flat(self.pins[pin], self._runs,
                                  OUTWARD[self.edge(pin)], NEAR)

    def bounds_at(self, placement) -> tuple[float, float, float, float]:
        """An upright box round the shape where a placement puts it, ink and
        all, leaving out its leads."""
        lines, solids = self.outlines_at(placement)
        x0, y0, x1, y1 = outline.bounds(lines + solids)
        ink = STROKE / 2
        return x0 - ink, y0 - ink, x1 + ink, y1 + ink

    def outlines_at(self, placement) -> tuple[list, list]:
        """The shape where a placement puts it, as strings of points: what is
        drawn as a line, and the edges of what is filled in."""
        shift, over = 0.0, 1
        if len(self.pins) == 1:
            shift = (placement.length - self.reach) / 2
        elif placement.spec is not None:
            over = -1 if placement.spec.mirrored else 1
        c, s = math.cos(placement.angle), math.sin(placement.angle)
        cx = (placement.start.x + placement.end.x) / 2
        cy = (placement.start.y + placement.end.y) / 2

        def moved(p):
            return p[0] + shift, over * p[1]

        def put(p):
            x, y = p
            return cx + c * x - s * y, cy + s * x + c * y

        def placed(segments, to):
            return [[put(to(p)) for p in run] for run in outline.lines(segments)]

        def turned(p):
            return moved(self._to_local(p))

        drawn = placed(self._lines, turned), placed(self._solids, turned)
        for lines, solids, middle in self._marks:
            level = self._level(middle, placement.angle, moved)
            drawn[0].extend(placed(lines, level))
            drawn[1].extend(placed(solids, level))
        return drawn

    def draw_at(self, comp, placement) -> list:
        """The symbol where its ``At`` puts it. Every wire reaching it is
        one of its own, so this draws no leads."""
        over = -1 if placement.spec.mirrored else 1
        return self._body(comp.type.color, lambda p: (p[0], over * p[1]),
                          placement.angle)

    def _body(self, color: str, turn, angle: float) -> list:
        """The shape in the symbol's frame, put through ``turn``, and its marks
        level on a figure where the symbol lies at ``angle``."""
        from .symbols import Path

        body = []
        whole = (self._lines, self._solids, lambda p: turn(self._to_local(p)))
        for lines, solids, to in [whole, *(
                (lines, solids, self._level(middle, angle, turn))
                for lines, solids, middle in self._marks)]:
            if solids:
                body.append(Path(outline.text(outline.moved(solids, to)),
                                 color, 0, fill=color))
            if lines:
                body.append(Path(outline.text(outline.moved(lines, to)),
                                 color, linejoin="round", linecap="round"))
        return body

    def draw(self, comp, length: float, angle: float = 0.0) -> list:
        """The symbol's primitives on a segment ``length`` long: the shape, then
        its leads, which every builder in ``symbols.py`` lists last. ``angle``
        is the way the segment runs, which the upright marks are told."""
        from .symbols import leads, line

        shift = 0.0
        wires = []
        if len(self.pins) == 1:
            # At the far end, on a stem that takes up whatever is left over.
            shift = (length - self.reach) / 2
            if shift > 1e-9:
                wires = [line(-length / 2, 0, length / 2 - self.reach, 0, BLACK,
                              linecap="round", under=True)]
        elif len(self.pins) == 2:
            wires = leads(length, comp.type.stops, BLACK)

        return [*self._body(comp.type.color, lambda p: (p[0] + shift, p[1]),
                            angle), *wires]


def _pt(at) -> str:
    return f"({at[0]:.4g},{at[1]:.4g})"


def _loaded(given) -> list:
    if not isinstance(given, (str, PathLike)):
        return [given]
    from pathlib import Path

    from .part_svg import load, load_folder
    path = Path(given)
    return load_folder(path) if path.is_dir() else [load(path)]


def types_of(parts) -> dict[str, ComponentType]:
    """The types a figure's ``parts=`` adds, by name.

    Takes parts in any iterable, or one on its own. A part may also be the path
    of its SVG file, or of a folder of them. A mapping of types that was already
    worked out is passed through.
    """
    if parts is None:
        return {}
    if isinstance(parts, Mapping):
        if not all(isinstance(t, ComponentType) for t in parts.values()):
            raise PartError("parts= takes a list of parts, as parts=[diode], "
                            "not a mapping: each one knows its own name")
        return dict(parts)
    if isinstance(parts, (Part, str, PathLike)):
        parts = [parts]
    if not hasattr(parts, "__iter__"):
        raise PartError(f"parts= takes a list of parts, as parts=[diode], not "
                        f"{parts!r}")
    parts = [p for given in parts for p in _loaded(given)]
    out: dict[str, ComponentType] = {}
    seen: dict[str, str] = {}
    for part in parts:
        if not isinstance(part, Part):
            raise PartError(f"parts= takes Part objects, not "
                            f"{type(part).__name__}: {part!r}")
        # ``V`` and ``v`` are both ours, and both may be replaced.
        key = part.name if part.replace else part.name.lower()
        if key in seen:
            raise PartError(f"two parts are called {part.name!r}"
                            if seen[key] == part.name else
                            f"the parts {seen[key]!r} and {part.name!r} differ "
                            f"only in their capitals")
        seen[key] = part.name
        out[part.name] = part.type
    return out
