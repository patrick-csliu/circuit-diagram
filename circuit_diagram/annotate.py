"""Annotations: everything drawn alongside the circuit.

An annotation is anchored to a component *name* wherever it can be, never to
coordinates, so moving a component carries its annotations with it.
:class:`Mesh` is the exception that proves the rule: a mesh current belongs to a *face* of the drawing, which
is not any one component, so it takes a point.

Five kinds are implemented: :class:`Voltage` across a component, :class:`Mesh`
around a loop, :class:`Current` along a wire, :class:`Coupling` between two
coils, and :class:`Note`, free text at a point -- a node's name, say. Like a mesh, a note takes a point, because the
thing it names need not be any one component.

Each kind carries its own geometry and returns a :class:`Mark`, so adding
another is a new class here and one line in the table at the bottom --
``layout`` never learns what any of them look like.
"""
from __future__ import annotations

import math
from dataclasses import KW_ONLY, dataclass, field, replace

from .place import EPS, Placement, did_you_mean
from .style import (ANNOTATION_STROKE, BLACK, BODY_LENGTH, CORE_GAP,
                    CORE_LENGTH,
                    COUPLING_ARC_GAP, COUPLING_ARC_REACH, COUPLING_ARC_RISE,
                    COUPLING_DOT_ACROSS, COUPLING_DOT_ALONG,
                    COUPLING_DOT_RADIUS, COUPLING_FAN_GAP,
                    COUPLING_HEAD_LENGTH, COUPLING_HEAD_WIDTH,
                    COUPLING_LABEL_GAP, CURRENT_MARK_LENGTH,
                    INDUCTOR_LENGTH, STROKE,
                    CURRENT_MARK_WIDTH, GLYPH_WIDTH, LABEL_GAP, LABEL_SIZE,
                    MESH,
                    MESH_RADIUS, NODE_RADIUS)

#: Where the +/- marks sit, as ratios of the body length: how far along the axis
#: from the centre, and how far out to the side. Provisional -- read off test13,
#: where the marks clear the resistor ends by about a third of a body.
POLARITY_ALONG = 0.83
POLARITY_ACROSS = 0.52

#: With ``span="ends"``, the marks sit this far in from each end -- nearly on
#: the terminals. test12 puts V_S's + and - about 32 px from its port rings'
#: centres against a 75.3 px grid unit.
POLARITY_ENDS_INSET = 0.43

#: The sides a label can take beside a part.
SIDES = ("left", "right", "above", "below")
_OPPOSITE = {"left": "right", "right": "left",
             "above": "below", "below": "above"}

#: The spans a Voltage mark can take.
SPANS = ("body", "ends")


@dataclass(frozen=True)
class Mark:
    """What one annotation contributes to a drawing.

    Geometry only: ``strokes`` are primitives in figure coordinates, and the
    label -- if there is one -- is placed by ``layout`` against the point ``at``,
    on the ``side`` of it named here. ``"center"`` centres the box on the point;
    the four sides put that edge of the box against it, the same way a
    component's own label sits beside its symbol.
    """

    strokes: list = field(default_factory=list)
    label: str | tuple[str, ...] | None = None
    at: tuple[float, float] = (0.0, 0.0)
    side: str = "center"
    #: What to call the label in the SVG. An annotation that hangs off a named
    #: component says so; one that does not is numbered by ``layout``.
    name: str | None = None
    #: The ink the marks cover, as ``(x0, y0, x1, y1)`` boxes. ``layout`` keeps
    #: component labels off them and sizes the page to include them.
    boxes: list = field(default_factory=list)
    #: How the label is set, already resolved over the figure's own style.
    style: object = None
    #: How far the label is moved by hand, ``(dx, dy)`` in grid units. One that
    #: is stays there, whatever is in the way.
    offset: tuple[float, float] | None = None
    #: More of the same annotation, for one with a second label.
    also: tuple = ()


def _style_of(ann, text):
    """The annotation's own style laid over the figure's."""
    from .text import resolve
    return resolve(text, getattr(ann, "style", None))


def _box(x: float, y: float, half: float) -> tuple[float, float, float, float]:
    return x - half, y - half, x + half, y + half


class AnnotationError(ValueError, KeyError):
    """An annotation that names something it cannot be drawn on."""

    __str__ = Exception.__str__             # a KeyError would put it in quotes


def _by_name(first: str, second: str, example: str, **renamed: str):
    """A mark's class decorator: its first two arguments are written in order,
    every option by name. ``renamed`` maps an option's old name to what to
    write now."""
    def wrap(cls):
        plain = cls.__init__

        def __init__(self, *args, **options):
            for old, now in renamed.items():
                if old in options:
                    raise TypeError(f"{cls.__name__} has no {old!r}: write {now}")
            lead = next(iter(cls.__dataclass_fields__))
            if args and lead in options:
                raise TypeError(f"{cls.__name__} takes {first} first and then "
                                f"{second}, as {example}")
            if len(args) > 2:
                raise TypeError(
                    f"{cls.__name__} takes {first} and {second}, and then every "
                    f"option by its name, as {example}")
            plain(self, *args, **options)

        __init__.__doc__ = plain.__doc__
        __init__.__wrapped__ = plain            # what help() shows
        cls.__init__ = __init__
        return cls
    return wrap


def check_side(name: str, placement: Placement | None, side: str) -> None:
    """Raise :class:`ValueError` unless ``side`` is one beside this part.

    The one rule every label has, a part's own and a mark's: beside an upright
    part are its left and its right, beside a flat one above and below it. A
    slanted one, and one that is not placed along a line, has all four.
    """
    if side not in SIDES:
        raise ValueError(f"{name}: side {side!r} must be one of "
                         f"{', '.join(SIDES)}")
    if placement is None or placement.spec is not None or placement.is_point \
            or placement.hung:
        return
    dx, dy = placement.end - placement.start
    if abs(dx) > EPS and abs(dy) > EPS:
        return
    upright = abs(dy) > EPS
    if upright != (side in ("left", "right")):
        how, sides = (("stands upright", "'left' or 'right'") if upright
                      else ("lies flat", "'above' or 'below'"))
        raise ValueError(f"{name} {how}: use {sides}, not {side!r}")


def beside(name: str, placement: Placement, side: str | None,
           taken: dict[str, str]) -> str:
    """The side a mark's label takes: the one asked for, or else the one the
    part's own label (``taken``) leaves free."""
    if side is not None:
        check_side(name, placement, side)
        return side
    dx, dy = placement.end - placement.start
    free = _OPPOSITE.get(taken.get(name))
    if free is not None and (free in ("left", "right")) == (abs(dy) >= abs(dx)):
        return free
    return _clear_side(placement)


def _short(name, segment: str, what: str):
    """A pin's name on its own, from ``"n"`` or in full as ``"R1.n"``."""
    if not isinstance(name, str) or "." not in name:
        return name
    part, _, pin = name.rpartition(".")
    if part != segment:
        raise ValueError(f"{what} {name!r} is a pin of {part!r}, and this mark is "
                         f"on {segment!r}")
    return pin


def _pin(comp, name, what: str, segment: str) -> int:
    """Which end of a two-pin part, 0 or 1, a pin's name means: one of its own
    names, or ``"p"`` for the first and ``"n"`` for the second."""
    name = _short(name, segment, what)
    own = comp.type.pins[:2] if comp is not None else ()
    if name in own:
        return own.index(name)
    if name in ("p", "n"):
        return ("p", "n").index(name)
    known = dict.fromkeys((*own, "p", "n"))
    raise ValueError(f"{what} {name!r}: {segment!r} has no pin {name!r}; its "
                     f"pins are {', '.join(repr(k) for k in known)}")


def _placement_of(name: str, placements: dict[str, Placement],
                  kind: str) -> Placement:
    placement = placements.get(name)
    part, _, pin = name.rpartition(".") if isinstance(name, str) else ("", "", "")
    if placement is None and part in placements:
        raise AnnotationError(
            f"{name!r} is a pin, and a {kind.capitalize()} takes the part first. "
            + (f"Write Current({part!r}, ..., spot={pin!r})" if kind == "current"
               else f"Write Voltage({part!r}, ...), with plus={pin!r} to have the "
                    f"+ at that pin"))
    if placement is None:
        raise AnnotationError(
            f"{kind} annotation names {name!r}, which is not in the figure"
            + did_you_mean(name, placements))
    if placement.is_point:
        raise AnnotationError(
            f"{kind} annotation names {name!r}, which is drawn at a single "
            f"point and has no two ends to go between")
    return placement


@_by_name("the part", "the label", "Voltage('R1', 'v', side='above')")
@dataclass(frozen=True)
class Voltage:
    """A voltage across a component, with its ``+`` and ``−`` marks.

    ``+`` goes at the component's first pin by default, which is the reference
    direction the netlist already fixed, so the marks cannot disagree with the
    topology. ``plus="n"`` turns the marks round without touching the netlist.

    Settings:

        component: the name of a part with two pins, 'R1'
        label: LaTeX without the dollar signs, 'v_o'
        side: 'left', 'right', 'above' or 'below'; None picks a clear one
        span: 'body' for marks beside the symbol, 'ends' for marks at its ends
        distance: how far the marks stand from the part, in grid units
        plus: the pin the + is at: 'n', 'R1.n' or the part's own name for it
        offset: (dx, dy) in grid units, moves the label by hand
        style: a TextStyle for this label
    """

    component: str
    label: str
    _: KW_ONLY
    #: ``"left"`` or ``"right"`` of an upright part, ``"above"`` or ``"below"`` a
    #: flat one. ``None`` is the side its own label leaves free.
    side: str | None = None
    #: ``"body"`` puts the marks either side of the symbol; ``"ends"`` puts
    #: them almost on the segment's terminals, as test12 draws V_S.
    span: str = "body"
    #: How far the column of marks sits from the component's centreline,
    #: toward ``side``, in grid units. Left unset it is worked out: clear of
    #: the symbol, or -- on a port -- right on the line through its rings. Set
    #: it to put the column anywhere else, as test10 centres V_b in a square.
    distance: float | None = None
    #: The pin the ``+`` goes at: ``"p"``, the first (the default), or ``"n"``,
    #: or a pin's own name. In full it is ``"R1.n"``.
    plus: str = "p"
    #: Moves the label by hand, ``(dx, dy)`` in grid units.
    offset: tuple[float, float] | None = None
    #: A ``TextStyle`` for the label.
    style: object = None

    def _clear_of(self, placements, taken):
        """This mark with its side settled: see :func:`beside`."""
        placement = _placement_of(self.component, placements, "voltage")
        if placement.spec is not None:
            return self                             # refused when it is drawn
        return replace(self, side=beside(self.component, placement, self.side,
                                         taken))

    def draw(self, placements, circuit, text=None) -> Mark:
        from .symbols import across_half
        from .text import typeset

        if self.span not in SPANS:
            raise ValueError(
                f"voltage span {self.span!r} must be one of {', '.join(SPANS)}")
        placement = _placement_of(self.component, placements, "voltage")
        comp = circuit.components.get(self.component)
        if placement.spec is not None:
            count = len(comp.connected_pins)
            why = (f"has {count} pins, so a voltage across it does not say "
                   f"between which two" if count > 2 else
                   "has its two pins not opposite each other, so there is no line "
                   "to put the + and the - along")
            raise ValueError(f"{self.component} {why}. Put a port between the two "
                             f"nodes, and mark that")
        second = _pin(comp, self.plus, "voltage plus", self.component) == 1
        side = beside(self.component, placement, self.side, {})
        style = _style_of(self, text)

        # Keep the column of marks clear of the component's own ink: a source's
        # circle is wider than the fixed offset, and a wide label is too. The
        # clearance is the one a component's own label gets, so the two sit
        # symmetrically either side of the symbol, as test8 sets them.
        label = typeset(self.label, style.size, font=style.font,
                        italic=style.italic)
        arm = GLYPH_WIDTH * BODY_LENGTH / 2.0
        upright = side in ("left", "right")
        half_label = (label.width if upright else label.height) / 2.0
        if self.distance is not None:
            across = self.distance
        elif (comp is not None and comp.type.open_terminal
              and len(comp.type.pins) == 2):
            # A port has nothing drawn between its rings, and the book sets
            # the marks and the label on the line through them (test12's V_S,
            # test15's V_o).
            across = 0.0
        else:
            body = across_half(comp) if comp is not None else 0.0
            across = max(POLARITY_ACROSS * BODY_LENGTH,
                         body + max(arm, half_label) + LABEL_GAP)

        along = POLARITY_ALONG * BODY_LENGTH
        if self.span == "ends":
            along = max(along, placement.length / 2.0 - POLARITY_ENDS_INSET)
        plus, minus, at = marks(placement, side, along, across)
        if second:
            plus, minus = minus, plus
        return Mark(glyphs(plus, minus), self.label, at,
                    name=f"{self.component}-v",
                    boxes=[_box(*plus, arm), _box(*minus, arm)], style=style,
                    offset=self.offset)


def _axes(placement: Placement, side: str) -> tuple[tuple[float, float],
                                                    tuple[float, float]]:
    """Unit vectors along the segment and out toward ``side``."""
    dx, dy = placement.end - placement.start
    length = math.hypot(dx, dy)
    u = (dx / length, dy / length)

    check_side(placement.name, placement, side)
    return u, _side_vector(side)


def marks(placement: Placement, side: str, along: float | None = None,
          across: float | None = None):
    """``(plus_xy, minus_xy, label_xy)`` in figure coordinates.

    ``+`` sits toward the first pin, which is at the segment's start. ``along``
    is how far either side of centre the marks sit, ``across`` how far out;
    both default to the measured offsets.
    """
    u, v = _axes(placement, side)
    cx = (placement.start.x + placement.end.x) / 2.0
    cy = (placement.start.y + placement.end.y) / 2.0

    a = POLARITY_ALONG * BODY_LENGTH if along is None else along
    o = POLARITY_ACROSS * BODY_LENGTH if across is None else across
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
    w = ANNOTATION_STROKE
    return [
        Path(f"M {px - arm:g},{py:g} L {px + arm:g},{py:g}", color, w),
        Path(f"M {px:g},{py - arm:g} L {px:g},{py + arm:g}", color, w),
        Path(f"M {mx - arm:g},{my:g} L {mx + arm:g},{my:g}", color, w),
    ]


@_by_name("the centre", "the label", "Mesh((1.5, 1.5), 'i_1', radius=0.5)")
@dataclass(frozen=True)
class Mesh:
    """A mesh current: a circular arrow with its label inside.

    ``centre`` is a point, not a name, because a mesh is a face of the drawing
    rather than any one component -- see the module docstring. ``direction`` is
    ``"cw"`` or ``"ccw"``; ``radius`` defaults to the measured art size.

    Settings:

        centre: a point, '(1.5,1.5)'
        label: LaTeX without the dollar signs, 'i_1'
        direction: 'cw' or 'ccw'
        radius: of the circle, in grid units
        offset: (dx, dy) in grid units, moves the label by hand
        style: a TextStyle for this label
    """

    centre: tuple[float, float] | str
    label: str
    _: KW_ONLY
    #: ``"cw"``, clockwise, or ``"ccw"``.
    direction: str = "cw"
    #: The loop's radius in grid units.
    radius: float | None = None
    #: Moves the label by hand, ``(dx, dy)`` in grid units.
    offset: tuple[float, float] | None = None
    #: A ``TextStyle`` for the label.
    style: object = None

    def draw(self, placements, circuit, text=None) -> Mark:
        from .symbols import mesh_loop

        if self.direction not in ("cw", "ccw"):
            raise ValueError(
                f"mesh direction {self.direction!r} must be 'cw' or 'ccw'")
        cx, cy = self.centre
        radius = MESH_RADIUS if self.radius is None else self.radius
        loop = mesh_loop(cx, cy, radius, MESH, self.direction == "cw")
        return Mark([loop], self.label, (cx, cy),
                    boxes=[_box(cx, cy, radius)],
                    style=_style_of(self, text), offset=self.offset)


#: Where along a segment a current arrow may sit. ``1``/``2``/``3`` are places
#: on the drawing: a measured inset in from the upper (or, on a flat segment,
#: the left) end, the midpoint, and the same inset in from the lower or right
#: end -- whichever way round the segment was written. On a diagonal the upper
#: end is first: from top-right to bottom-left, ``1`` is the top-right.
#: ``"p"``/``"n"`` name a component's two leads by pin.
CURRENT_SPOTS = (1, 2, 3, "p", "n")

#: How far in from an endpoint spots 1 and 3 sit. One arrow length clears a
#: corner fillet and a junction dot with room to spare.
CURRENT_INSET = 2.0 * CURRENT_MARK_LENGTH


@_by_name("the part or wire", "the label", "Current('R1', 'i', spot=1)",
          at="spot=")
@dataclass(frozen=True)
class Current:
    """A current's direction along a segment: a small filled triangle.

    ``segment`` is any placement name -- a wire, or a component. The arrow points
    at the ``toward`` pin, so it runs ``p`` -> ``n`` unless told otherwise, the
    same pin order the netlist declares and :class:`Voltage` already follows. A
    wire has no netlist row, but its two ends are ``p`` and ``n`` too: the first
    and second point of its placement.

    A current source is the exception: its own arrow points at its first pin,
    and a mark on it that pointed the other way would contradict it. So there
    the arrow runs toward ``p`` unless told otherwise.

    On a part with three or more pins, ``spot`` names the pin, and the arrow is
    drawn on the wire there.

    ``spot`` picks the place (see :data:`CURRENT_SPOTS`): ``1`` is always toward
    the upper or left end and ``3`` the lower or right one, so a spot does not
    move when a segment is written the other way round. On a diagonal the upper
    end wins: from top-right to bottom-left, ``1`` is the top-right. Left unset it is the
    midpoint of a wire, or, on a component, the lead the arrow points at -- so
    an arrow never points back into the body it has just left.

    Settings:

        segment: the name of a part or a wire, 'R1'
        label: LaTeX without the dollar signs, 'i_1'
        spot: 1, 2 or 3 along it, or a pin, 'n' or 'R1.n'; None picks one
        toward: the pin the arrow points at: 'n', 'R1.n' or the part's own name
        side: 'left', 'right', 'above' or 'below'; None picks a clear one
        offset: (dx, dy) in grid units, moves the label by hand
        style: a TextStyle for this label
    """

    segment: str
    label: str
    _: KW_ONLY
    #: ``1``, ``2``, ``3``, ``"p"``, ``"n"``, or a pin's own name.
    spot: int | str | None = None
    #: The pin the arrow points at: ``"p"``, ``"n"``, or a pin's own name.
    toward: str | None = None
    #: ``"left"`` or ``"right"`` of an upright part or wire, ``"above"`` or
    #: ``"below"`` a flat one. ``None`` is the side the part's own label leaves free.
    side: str | None = None
    #: Moves the label by hand, ``(dx, dy)`` in grid units.
    offset: tuple[float, float] | None = None
    #: A ``TextStyle`` for the label.
    style: object = None

    def _toward(self, comp) -> str:
        """The end the arrow points at: the pin named, or the usual one."""
        if self.toward is not None:
            return "pn"[_pin(comp, self.toward, "current toward", self.segment)]
        return "p" if comp is not None and comp.type.name in ("I", "i") else "n"

    def _clear_of(self, placements, taken):
        """This mark with its side settled: see :func:`beside`."""
        placement = _placement_of(self.segment, placements, "current")
        if placement.spec is not None:
            return self                             # its wire has no label
        return replace(self, side=beside(self.segment, placement, self.side,
                                         taken))

    def _at_pin(self, placements, circuit) -> "Current":
        """This mark on the wire at one pin of a part that has several."""
        from .place import pin_points
        comp = circuit[self.segment]
        pins = pin_points(comp, placements[self.segment])
        if self.spot not in pins:
            raise ValueError(
                f"{self.segment} has {len(pins)} pins, so a current at it needs "
                f"spot= to say which: {', '.join(repr(p) for p in pins)}")
        point = pins[self.spot].key()
        for name, p in placements.items():
            if name in circuit.components or p.length <= EPS:
                continue
            ends = [e.key() for e in p.endpoints()]
            if point in ends:
                into = "pn"[ends.index(point)]
                if self.toward not in (None, self.spot):
                    raise ValueError(
                        f"current toward {self.toward!r}: at a pin of "
                        f"{self.segment} it is {self.spot!r}, into the part, or "
                        f"left out, away from it")
                away = "n" if into == "p" else "p"
                # Through a part with two pins it runs from first to second.
                inward = self.toward is not None or (
                    len(pins) == 2 and self.spot == comp.connected_pins[0])
                return replace(self, segment=name, spot=None,
                               toward=into if inward else away)
        raise ValueError(f"no wire ends at {self.segment}.{self.spot}, so there "
                         f"is nowhere to draw its current")

    def draw(self, placements, circuit, text=None) -> Mark:
        from .symbols import arrow_head

        placement = _placement_of(self.segment, placements, "current")
        full = {what: _short(getattr(self, what), self.segment, f"current {what}")
                for what in ("spot", "toward")}
        if full != {what: getattr(self, what) for what in full}:
            return replace(self, **full).draw(placements, circuit, text)
        if placement.spec is not None:
            # Its segment only says where the art goes, so an arrow there
            # would land on the symbol -- and could mean any of its pins.
            return self._at_pin(placements, circuit).draw(placements, circuit,
                                                          text)
        comp = circuit.components.get(self.segment)
        length = placement.length
        dx, dy = placement.end - placement.start
        ux, uy = dx / length, dy / length

        spot = self._spot(comp, length, _starts_first(placement))
        # Distance along the segment from its p end to the arrow's centre.
        cx = placement.start.x + ux * spot
        cy = placement.start.y + uy * spot
        if self._toward(comp) == "p":
            ux, uy = -ux, -uy

        tip = (cx + ux * CURRENT_MARK_LENGTH / 2.0,
               cy + uy * CURRENT_MARK_LENGTH / 2.0)
        head = arrow_head(tip[0], tip[1], ux, uy,
                          CURRENT_MARK_LENGTH, CURRENT_MARK_WIDTH, BLACK)

        side = beside(self.segment, placement, self.side, {})
        clear = CURRENT_MARK_WIDTH / 2.0 + LABEL_GAP
        way = _side_vector(side)
        ox, oy = way[0] * clear, way[1] * clear
        reach = max(CURRENT_MARK_LENGTH, CURRENT_MARK_WIDTH) / 2.0
        return Mark([head], self.label, (cx + ox, cy + oy), side,
                    name=f"{self.segment}-i", boxes=[_box(cx, cy, reach)],
                    style=_style_of(self, text), offset=self.offset)

    def _spot(self, comp, length: float, starts_first: bool) -> float:
        """How far along the segment, from its p end, the arrow's centre sits.

        ``starts_first`` says whether the segment's p end is its upper/left
        one; when it is not, spots 1 and 3 trade ends.
        """
        at = self.spot
        if at is not None and not isinstance(at, str) and at not in (1, 2, 3):
            raise ValueError(f"current spot {at!r} must be one of 1, 2, 3, or the "
                             f"name of a pin")
        if isinstance(at, str):
            if comp is None:
                raise ValueError(
                    f"current spot {at!r} names a pin, but {self.segment!r} is "
                    f"a wire, which has none. Use 1, 2 or 3: near its upper or "
                    f"left end, the middle, near the other end")
            at = "pn"[_pin(comp, at, "current spot", self.segment)]
        if not starts_first and at in (1, 3):
            at = 4 - at
        if comp is None:                                   # a wire
            at = 2 if at is None else at
            inset = min(CURRENT_INSET, length / 2.0)
            return {1: inset, 2: length / 2.0, 3: length - inset}[at]

        from .symbols import lead_stop

        stops = lead_stop(comp)
        half = length / 2.0
        # Where each lead runs, measured from the p end.
        body_p = half - (stops[0] if stops and stops[0] else 0.0)
        body_n = half + (stops[1] if stops and stops[1] else 0.0)
        if at == 2:
            raise ValueError(
                f"current spot 2 is the middle of {self.segment!r}, where its "
                f"{comp.type.name} body is drawn. Use 'p' or 'n' for its leads, "
                f"or 1 and 3 for the ends of the segment.")
        if at is None:
            at = self._toward(comp)
        if at == "p":
            return body_p / 2.0
        if at == "n":
            return body_n + (length - body_n) / 2.0
        inset = min(CURRENT_INSET, body_p / 2.0 or CURRENT_INSET)
        return inset if at == 1 else length - inset


def _starts_first(placement: Placement) -> bool:
    """Is a segment's start its upper end -- or, on a flat one, its left?

    The upper end wins on a diagonal too: a wire from top-right to bottom-left
    starts first when written from the top-right.
    """
    a, b = placement.start, placement.end
    if abs(a.y - b.y) > 1e-9:
        return a.y < b.y
    return a.x <= b.x


def _clear_side(placement: Placement) -> str:
    """Which side of a segment a current's label takes when unasked.

    The opposite of where a component's own label goes, so the two do not land
    on top of each other.
    """
    dx, dy = placement.end - placement.start
    return "left" if abs(dy) >= abs(dx) else "below"


#: The sides a coupling's mark can take, by the coils' own direction.
COUPLING_SIDES = ("above", "below", "left", "right")


def _coil_frame(placement: Placement, facing: float = -1.0
                ) -> tuple[tuple[float, float], tuple[float, float]]:
    """A coil's unit vectors: along its axis, and across it away from the
    bumps.

    ``symbols.inductor`` puts its bumps on the local ``facing`` side -- ``-y``
    unless :func:`coil_facing` mirrored the coil -- which is this much of the
    figure's own axes once the coil is turned onto its segment. The dot goes
    on the other side, which is where the book puts it.
    """
    dx, dy = placement.end - placement.start
    length = math.hypot(dx, dy) or 1.0
    u = (dx / length, dy / length)
    free = -facing                     # the side the bumps leave free
    return u, (-u[1] * free, u[0] * free)


def coil_facing(circuit, placements: dict[str, Placement]) -> dict[str, float]:
    """Which local side each coupled coil's bumps stand on.

    The book draws a coupled pair with its bumps turned toward each other.
    ``symbols.inductor`` puts them on local ``-y`` whichever way the segment
    was written, so a coil whose bumps would point away from its partner is
    mirrored across its own axis (``+1.0``) instead. Mirroring moves no pin, so
    the dots, and with them the sign of M, are untouched. A pair lying on one
    line has no side facing the other, and keeps the default.

    Returns only the coils that are mirrored; one linked by several rows
    takes the first.
    """
    out: dict[str, float] = {}
    seen: set[str] = set()
    for rel in circuit.relations:
        if len(rel.nodes) != 2:
            continue
        coils = [placements.get(n) for n in rel.nodes]
        if any(c is None for c in coils):
            continue
        centres = [_centre(c) for c in coils]
        for i, name in enumerate(rel.nodes):
            if name in seen:
                continue
            seen.add(name)
            _, free = _coil_frame(coils[i])
            to = (centres[1 - i][0] - centres[i][0],
                  centres[1 - i][1] - centres[i][1])
            # The bumps stand opposite ``free``: away from the partner when
            # ``free`` points toward it.
            if free[0] * to[0] + free[1] * to[1] > EPS:
                out[name] = 1.0
    return out


def coil_label_sides(circuit, placements: dict[str, Placement],
                     facing: dict[str, float]) -> dict[str, str]:
    """Where each coupled coil's own label goes when nobody said: on the side
    its bumps leave free, which is away from its partner -- between the two
    there is the coupling, and rarely room. A coil on a diagonal is left out."""
    out: dict[str, str] = {}
    for rel in circuit.relations:
        for name in rel.nodes:
            coil = placements.get(name)
            if coil is None or name in out:
                continue
            _, (x, y) = _coil_frame(coil, facing.get(name, -1.0))
            if abs(x) < 1e-6:
                out[name] = "below" if y > 0 else "above"
            elif abs(y) < 1e-6:
                out[name] = "right" if x > 0 else "left"
    return out


def _coil_end(placement: Placement, pin_is_first: bool, out: float
              ) -> tuple[float, float]:
    """A point ``out`` beyond one end of the coil body, along its axis."""
    u, _ = _coil_frame(placement)
    cx = (placement.start.x + placement.end.x) / 2.0
    cy = (placement.start.y + placement.end.y) / 2.0
    body = INDUCTOR_LENGTH * BODY_LENGTH / 2.0
    step = -(body + out) if pin_is_first else (body + out)
    return cx + u[0] * step, cy + u[1] * step


@_by_name("the row", "the label", "Coupling('K1', dots=('p', 'n'))")
@dataclass(frozen=True)
class Coupling:
    """How a link between two coils is drawn: the dots, the mark and its label.

    A ``K`` row, a mutual inductance, and a ``T`` row, an ideal transformer, draw
    themselves, so this is only needed to override what they work out: which end
    of each coil carries its dot (which is what sets the sign of M, or of the
    turns ratio), what the mark is, and which side of the coils its label takes.

    Settings:

        relation: the name of a K or T row, 'M1'
        label: LaTeX in place of the row's own; None keeps that
        dots: the pin with the dot on each coil, ('p', 'n') or ('L1.p', 'L2.n')
        mark: 'arc', 'arrows' or 'core'; None picks one
        side: 'above' or 'below' the coils; None picks a clear one
        word: the word at a transformer's core; '' for none
        offset: (dx, dy) in grid units, moves the label by hand
        style: a TextStyle for this label
    """

    relation: str
    #: Overrides the row's own label.
    label: str | None = None
    _: KW_ONLY
    #: The pin each coil's dot sits at: ``"p"`` (the first) or ``"n"``. The
    #: default, ``None``, draws no dots at all: which ends they sit at is the
    #: sign of M, which a ``K`` row does not say, so the drawing does not
    #: either until you do.
    dots: tuple[str, str] | None = None
    #: ``"arc"``, ``"arrows"`` or ``"core"``. ``None`` is the core for a ``T``, and
    #: for a ``K`` picks by how far apart the coils are.
    mark: str | None = None
    #: ``"above"``, ``"below"``, ``"left"`` or ``"right"``; ``None`` picks the
    #: coils' own upper (or left) ends.
    side: str | None = None
    #: The word at the other end of a core: ``None`` is "Ideal" for a ``T``, and
    #: ``""`` leaves it out.
    word: str | None = None
    #: Moves the label by hand, ``(dx, dy)`` in grid units.
    offset: tuple[float, float] | None = None
    #: A ``TextStyle`` for the label.
    style: object = None

    def __post_init__(self) -> None:
        if (isinstance(self.label, (tuple, list)) and len(self.label) == 2
                and all(str(x).rpartition(".")[2] in ("p", "n")
                        for x in self.label)):
            raise TypeError(f"Coupling takes the dots by name: "
                            f"Coupling({self.relation!r}, dots={self.label!r})")

    def _dots(self, coils) -> tuple[str, ...]:
        """The dotted pin of each of ``coils``, in their order. A pin in full, as
        ``"L2.n"``, says itself which coil it is on."""
        if self.dots is None:
            return ()
        one, two = coils
        wrong = ValueError(
            f"coupling dots {self.dots!r}: write one pin for each coil, as "
            f"('p', 'n') or ('{one}.p', '{two}.n')")
        if len(self.dots) != 2:
            raise wrong
        out = {}
        for coil, dot in zip(coils, self.dots):
            part, _, pin = dot.rpartition(".") if isinstance(dot, str) else ("",) * 3
            part = part or coil
            if part not in coils or part in out or pin not in ("p", "n"):
                raise wrong
            out[part] = pin
        return out[one], out[two]

    def draw(self, placements, circuit, text=None) -> Mark:
        from .symbols import Circle, Path, across_half

        rel = circuit.components.get(self.relation)
        if rel is None or not rel.is_relation:
            raise ValueError(
                f"coupling {self.relation!r} must name a K or a T row, "
                f"which links two inductors")
        dots = self._dots(rel.nodes)
        if self.mark is not None and self.mark not in ("arc", "arrows", "core"):
            raise ValueError(
                f"coupling mark {self.mark!r} must be 'arc', 'arrows' or 'core'")
        if self.side is not None and self.side not in COUPLING_SIDES:
            raise ValueError(
                f"coupling side {self.side!r} must be one of "
                f"{', '.join(COUPLING_SIDES)}")

        coils = [_placement_of(n, placements, "coupling") for n in rel.nodes]
        style = _style_of(self, text)
        label = self.label if self.label is not None else rel.label

        strokes = []
        boxes = []
        facing = coil_facing(circuit, placements)
        for name, coil, pin in zip(rel.nodes, coils, dots):
            u, across = _coil_frame(coil, facing.get(name, -1.0))
            at = _coil_end(coil, pin == "p", COUPLING_DOT_ALONG)
            cx = at[0] + across[0] * COUPLING_DOT_ACROSS
            cy = at[1] + across[1] * COUPLING_DOT_ACROSS
            strokes.append(Circle(cx, cy, COUPLING_DOT_RADIUS, BLACK, 0.0,
                                  fill=BLACK))
            boxes.append(_box(cx, cy, COUPLING_DOT_RADIUS))

        side = self.side or _default_side(coils)
        across = [across_half(circuit.components[n]) for n in rel.nodes]
        ends = [_mark_end(coil, side, half)
                for coil, half in zip(coils, across)]
        span = math.dist(ends[0], ends[1])
        out = _side_vector(side)
        if self.mark == "core" or (self.mark is None and rel.type.core):
            core = _core(coils, across)
            if core is not None:
                return self._around_core(core, coils, out, strokes, boxes, label,
                                         style, rel.type.core, placements)
        mark = self.mark if self.mark in ("arc", "arrows") else (
            "arc" if span <= COUPLING_ARC_REACH else "arrows")

        # Both marks end in an arrowhead whose tip is the path's own last
        # point, pointing the way the path arrives there, so the triangle
        # continues the line instead of sitting beside it. The stroke stops at
        # the head's base: a head tapers to nothing at its tip while the stroke
        # keeps its width, so a stroke carried under the tip shows either side
        # of it and blunts the point. Butt caps, for the same reason.
        if mark == "arc":
            rise = max(COUPLING_ARC_RISE * span, 0.18)
            a = (ends[0][0] + out[0] * COUPLING_ARC_GAP,
                 ends[0][1] + out[1] * COUPLING_ARC_GAP)
            b = (ends[1][0] + out[0] * COUPLING_ARC_GAP,
                 ends[1][1] + out[1] * COUPLING_ARC_GAP)
            # A quadratic crests at half its control point's offset, so the
            # control goes twice the rise out to put the crest at `rise`.
            mid = ((a[0] + b[0]) / 2.0 + out[0] * 2.0 * rise,
                   (a[1] + b[1]) / 2.0 + out[1] * 2.0 * rise)
            p0, p1, p2 = _quad_between(
                a, mid, b, _quad_reach(a, mid, b, _HEAD_CUT),
                _quad_reach(a, mid, b, _HEAD_CUT, far=True))
            strokes.append(Path(
                f"M {p0[0]:g},{p0[1]:g} Q {p1[0]:g},{p1[1]:g} {p2[0]:g},{p2[1]:g}",
                MESH, STROKE, fill="none", linecap="butt"))
            # Each head lies along the curve, from the point a whole head
            # back to the end the arc used to have. Measuring that direction
            # at the head's OWN length -- not at the nearer point where the
            # stroke stops -- puts the base's centre on the curve itself, so
            # the stroke runs into the middle of the base rather than off to
            # one side of it. The heads are appended after the path, so they
            # paint over the stretch of stroke that runs on inside them.
            for tip, far in ((a, False), (b, True)):
                t = _quad_reach(a, mid, b, COUPLING_HEAD_LENGTH, far=far)
                strokes.append(_head(tip, _unit(tip, _quad_at(a, mid, b, t))))
            crest = ((a[0] + b[0]) / 2.0 + out[0] * rise,
                     (a[1] + b[1]) / 2.0 + out[1] * rise)
            # The label stands a gap clear of the crest's outer ink, not on its
            # centreline, where the text's own edge would sit on the stroke.
            clear = STROKE / 2.0 + COUPLING_LABEL_GAP
            at = (crest[0] + out[0] * clear, crest[1] + out[1] * clear)
            # The ink to keep other labels off is the arc itself, from tip to
            # tip, and not the room inside it.
            boxes += [_box(*_quad_at(a, mid, b, i / 12.0),
                           _MARK_CLEAR) for i in range(13)]
        else:
            reach = min(max(span * 0.25, 0.9), 2.0)
            # Measured from whichever end stands further out, not from the
            # midpoint: where the two ends are not level along ``out`` -- side
            # by side with the mark to one side -- the midpoint would put the
            # label nearer the outer tip than the arrows' own fan gap, and
            # that arrow would run back through the label.
            mid = ((ends[0][0] + ends[1][0]) / 2.0,
                   (ends[0][1] + ends[1][1]) / 2.0)
            lead = max(e[0] * out[0] + e[1] * out[1] for e in ends) \
                - (mid[0] * out[0] + mid[1] * out[1])
            at = (mid[0] + out[0] * (lead + reach),
                  mid[1] + out[1] * (lead + reach))
            for end in ends:
                tip = (end[0] + out[0] * COUPLING_ARC_GAP,
                       end[1] + out[1] * COUPLING_ARC_GAP)
                # One direction for the line and its head: the label to the tip.
                ux, uy = _unit(tip, at)
                start = (at[0] + ux * COUPLING_FAN_GAP,
                         at[1] + uy * COUPLING_FAN_GAP)
                stop = (tip[0] - ux * _HEAD_CUT, tip[1] - uy * _HEAD_CUT)
                strokes.append(Path(
                    f"M {start[0]:g},{start[1]:g} L {stop[0]:g},{stop[1]:g}",
                    MESH, STROKE, linecap="butt"))
                strokes.append(_head(tip, (ux, uy)))
                boxes += [_box(start[0] + (tip[0] - start[0]) * i / 10.0,
                               start[1] + (tip[1] - start[1]) * i / 10.0,
                               _MARK_CLEAR) for i in range(11)]

        return Mark(strokes, label, at, _label_side(out),
                    name=f"{self.relation}-k", boxes=boxes, style=style,
                    offset=self.offset)


    def _around_core(self, core, coils, out, strokes, boxes, label, style,
                     ideal, placements) -> Mark:
        """The core's two lines, the label past one end of the windings and the
        word past the other -- beside a wire that runs on from there, or with
        the label where both do."""
        middle, lines = core
        ends = [(p.x, p.y) for c in coils for p in (c.start, c.end)]

        def past(way, clear):
            far = max((x - middle[0]) * way[0] + (y - middle[1]) * way[1]
                      for x, y in ends) + clear
            return middle[0] + way[0] * far, middle[1] + way[1] * far

        back = (-out[0], -out[1])
        word = self.word if self.word is not None else (
            r"\mathrm{Ideal}" if ideal else "")
        on = [_runs_on(c, back, placements) for c in coils]
        also = ()
        if word and all(on):
            label = (word, label) if isinstance(label, str) else (
                word, *(label or ()))
        elif word:
            x, y = past(back, LABEL_GAP)
            side = _label_side(back)
            if any(on):
                here = _centre(coils[on.index(True)])
                way = (middle[0] - here[0], middle[1] - here[1])
                far = math.hypot(*way)
                way = (way[0] / far, way[1] / far)
                # Level with where it was, from just past the wire outward.
                x = (here[0] if way[0] else x) + way[0] * LABEL_GAP / 2.0
                y = (here[1] if way[1] else y) + way[1] * LABEL_GAP / 2.0
                x += back[0] * LABEL_SIZE / 2.0
                y += back[1] * LABEL_SIZE / 2.0
                side = _label_side((float(round(way[0])), float(round(way[1]))))
            also = (Mark([], word, (x, y), side, name=f"{self.relation}-word",
                         style=style),)
        return Mark([*strokes, *lines], label, past(out, STROKE),
                    _label_side(out), name=f"{self.relation}-k",
                    boxes=[*boxes, _around(lines)], style=style, also=also,
                    offset=self.offset)


def _core(coils, across):
    """The middle of the core between two windings and its two lines, or
    ``None`` where they do not stand side by side with room for it."""
    from .symbols import line

    a, b = _centre(coils[0]), _centre(coils[1])
    u, _ = _coil_frame(coils[0])
    v, _ = _coil_frame(coils[1])
    apart = (b[0] - a[0], b[1] - a[1])
    along = apart[0] * u[0] + apart[1] * u[1]
    gap = math.hypot(*apart)
    if (abs(u[0] * v[1] - u[1] * v[0]) > 1e-6 or abs(along) > 1e-6
            or gap < sum(across) + CORE_GAP + 2 * STROKE):
        return None
    middle = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    n, half = (apart[0] / gap, apart[1] / gap), CORE_LENGTH / 2.0
    lines = []
    for k in (-CORE_GAP / 2.0, CORE_GAP / 2.0):
        x, y = middle[0] + n[0] * k, middle[1] + n[1] * k
        lines.append(line(x - u[0] * half, y - u[1] * half,
                          x + u[0] * half, y + u[1] * half, BLACK))
    return middle, lines


def _runs_on(coil: Placement, way, placements) -> bool:
    """Does anything drawn go on from the end of ``coil`` that lies ``way``?"""
    ends = [(p.x, p.y) for p in (coil.start, coil.end)]
    x, y = max(ends, key=lambda p: p[0] * way[0] + p[1] * way[1])
    for other in placements.values():
        if other is coil or other.spec is not None:
            continue
        a, b = other.start, other.end
        for p, q in ((a, b), (b, a)):
            if (abs(p.x - x) < EPS and abs(p.y - y) < EPS
                    and (q.x - x) * way[0] + (q.y - y) * way[1] > EPS
                    and abs((q.x - x) * way[1] - (q.y - y) * way[0]) < EPS):
                return True
    return False


def _around(lines) -> tuple[float, float, float, float]:
    """The box that holds straight lines, their thickness with them."""
    at = [float(v) for p in lines
          for v in p.d.replace("M ", "").replace(" L ", ",").split(",")]
    xs, ys, t = at[::2], at[1::2], STROKE / 2.0
    return min(xs) - t, min(ys) - t, max(xs) + t, max(ys) + t


def _side_vector(side: str) -> tuple[float, float]:
    return {"above": (0.0, -1.0), "below": (0.0, 1.0),
            "left": (-1.0, 0.0), "right": (1.0, 0.0)}[side]


def _label_side(out: tuple[float, float]) -> str:
    return {(0.0, -1.0): "above", (0.0, 1.0): "below",
            (-1.0, 0.0): "left", (1.0, 0.0): "right"}[out]


def _centre(placement: Placement) -> tuple[float, float]:
    return ((placement.start.x + placement.end.x) / 2.0,
            (placement.start.y + placement.end.y) / 2.0)


def _default_side(coils) -> str:
    """Where the mark goes when nobody said.

    Clear of the line between the two coils, not of either coil's own
    direction: above them where they stand side by side, and to their left
    where one is above the other. That is what keeps the mark in the gap the
    pair leaves rather than off the end of the figure -- which is where the
    coils' own direction would send it for a flat pair.
    """
    (ax, ay), (bx, by) = _centre(coils[0]), _centre(coils[1])
    return "above" if abs(bx - ax) >= abs(by - ay) else "left"


def _mark_end(placement: Placement, side: str, across: float = 0.0
              ) -> tuple[float, float]:
    """Where the mark meets one coil: its segment's end facing ``side``.

    The segment, not the coil body: the book runs the arc over the wires above
    the two coils, clear of the circuits themselves.

    A coil lying square to that side has no end facing it -- both do equally,
    as a flat coil does when the mark goes above. There the mark meets the
    middle of the coil instead, held ``across`` clear of it, which is the
    coil's own half-width: the bumps stand off the segment and the arrow would
    otherwise land on them.
    """
    out = _side_vector(side)
    ends = [(placement.start.x, placement.start.y),
            (placement.end.x, placement.end.y)]
    reach = [p[0] * out[0] + p[1] * out[1] for p in ends]
    if abs(reach[0] - reach[1]) < EPS:
        mid = _centre(placement)
        return mid[0] + out[0] * across, mid[1] + out[1] * across
    return ends[0] if reach[0] > reach[1] else ends[1]


def _unit(to: tuple[float, float], frm: tuple[float, float]
          ) -> tuple[float, float]:
    """The unit vector pointing from ``frm`` to ``to``."""
    dx, dy = to[0] - frm[0], to[1] - frm[1]
    length = math.hypot(dx, dy) or 1.0
    return dx / length, dy / length


#: How far from the middle of an arc or an arrow another label keeps: half the
#: arrowhead's width, and a little air so that the two do not read as touching.
_MARK_CLEAR = COUPLING_HEAD_WIDTH / 2.0 + 0.06

#: How far short of its head's tip a coupling's stroke stops.
#:
#: Not at the head's base: a base is square to the head's own axis while a
#: stroke's butt end is square to the path's direction, and on a curve those
#: are never quite parallel -- so two abutting edges leave a hairline slit
#: down one side, at every zoom, because this is vector art. The stroke runs
#: on INTO the head instead, and the head covers it. A head is exactly as wide
#: as the stroke at ``STROKE / COUPLING_HEAD_WIDTH`` of its length; stopping
#: halfway between there and the base keeps cover either side of the stroke
#: without ever reaching the tip, where a head has no width to hide anything.
_HEAD_CUT = COUPLING_HEAD_LENGTH * (1.0 + STROKE / COUPLING_HEAD_WIDTH) / 2.0


def _quad_at(a, c, b, t: float) -> tuple[float, float]:
    """The point at ``t`` on the quadratic from ``a`` to ``b`` through ``c``."""
    s = 1.0 - t
    return (s * s * a[0] + 2.0 * s * t * c[0] + t * t * b[0],
            s * s * a[1] + 2.0 * s * t * c[1] + t * t * b[1])


def _quad_reach(a, c, b, span: float, far: bool = False) -> float:
    """The parameter whose point is ``span`` from one end, in a straight line.

    Straight-line, not arc length: what has to fit is the head, which is a
    straight triangle laid along the curve.
    """
    end = b if far else a
    lo, hi = 0.0, 0.5
    for _ in range(40):
        half = (lo + hi) / 2.0
        t = 1.0 - half if far else half
        if math.dist(_quad_at(a, c, b, t), end) < span:
            lo = half
        else:
            hi = half
    half = (lo + hi) / 2.0
    return 1.0 - half if far else half


def _quad_between(a, c, b, t0: float, t1: float):
    """The piece of the curve between two parameters, as control points.

    An exact de Casteljau split, so the shortened arc still lies on the
    original one rather than near it.
    """
    if t1 <= t0:                       # too short to trim: leave it be
        return a, c, b
    both = (1.0 - t0) * t1 + (1.0 - t1) * t0
    return (_quad_at(a, c, b, t0),
            ((1.0 - t0) * (1.0 - t1) * a[0] + both * c[0] + t0 * t1 * b[0],
             (1.0 - t0) * (1.0 - t1) * a[1] + both * c[1] + t0 * t1 * b[1]),
            _quad_at(a, c, b, t1))


def _head(tip: tuple[float, float], u: tuple[float, float]):
    """A coupling's arrowhead: its tip on the path's own end, pointing along
    ``u``, so the triangle carries on where the stroke stops."""
    from .symbols import arrow_head

    return arrow_head(tip[0], tip[1], u[0], u[1],
                      COUPLING_HEAD_LENGTH, COUPLING_HEAD_WIDTH, MESH)


#: How far a note's text stands off its point: clear of a junction dot drawn
#: there, then half a label gap more. The book sets a node's name about 0.2
#: grid units off its dot, which is where this lands.
NOTE_GAP = NODE_RADIUS + 0.5 * LABEL_GAP

#: The sides a note's text can take against its point.
NOTE_SIDES = ("center", "above", "below", "left", "right")


@_by_name("the point", "the text", "Note('R1.p', 'a', side='above')")
@dataclass(frozen=True)
class Note:
    """Free text at a point: a node's name, or anything else the book writes.

    ``at`` is a grid point, like a mesh centre. ``side`` puts that edge of the
    text against it -- ``"above"`` sets the text above the point -- with a
    small gap; ``"center"`` centres it on the point. Nothing is drawn but the
    text, and component labels slide clear of it like any annotation's.

    Settings:

        at: a point, '(3,0)'
        label: LaTeX without the dollar signs, 'a'
        side: 'above', 'below', 'left', 'right' or 'center' of the point
        offset: (dx, dy) in grid units, moves the label by hand
        style: a TextStyle for this label
    """

    at: tuple[float, float] | str
    label: str
    _: KW_ONLY
    #: ``"center"``, ``"above"``, ``"below"``, ``"left"`` or ``"right"`` of the point.
    side: str = "center"
    #: Moves the text by hand, ``(dx, dy)`` in grid units.
    offset: tuple[float, float] | None = None
    #: A ``TextStyle`` for the text.
    style: object = None

    def __post_init__(self) -> None:
        lines = self.label if isinstance(self.label, (tuple, list)) else (
            self.label,)
        if not all(isinstance(t, str) for t in lines):
            raise TypeError(f"Note takes the point first and then the text, as "
                            f"Note('R1.p', 'a'), not Note({self.at!r}, "
                            f"{self.label!r})")

    def draw(self, placements, circuit, text=None) -> Mark:
        if self.side not in NOTE_SIDES:
            raise ValueError(
                f"note side {self.side!r} must be one of "
                f"{', '.join(NOTE_SIDES)}")
        x, y = self.at
        dx, dy = {"center": (0.0, 0.0), "above": (0.0, -NOTE_GAP),
                  "below": (0.0, NOTE_GAP), "left": (-NOTE_GAP, 0.0),
                  "right": (NOTE_GAP, 0.0)}[self.side]
        return Mark([], self.label, (x + dx, y + dy), self.side,
                    style=_style_of(self, text), offset=self.offset)


#: Every annotation kind, by the name a schematic file stores it under. A new
#: kind is added here and nowhere else.
KINDS = {"voltage": Voltage, "mesh": Mesh, "current": Current, "note": Note,
         "coupling": Coupling}
