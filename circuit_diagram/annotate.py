"""Annotations: everything drawn alongside the circuit.

An annotation is anchored to a component *name* wherever it can be, never to
coordinates, so moving a component carries its annotations with it. This is the
thing the previous project could not do -- its labels held raw grid positions,
and moving an element silently orphaned them. :class:`Mesh` is the exception
that proves the rule: a mesh current belongs to a *face* of the drawing, which
is not any one component, so it takes a point.

Four kinds are implemented: :class:`Voltage` across a component, :class:`Mesh`
around a loop, :class:`Current` along a wire, and :class:`Note`, free text at a
point -- a node's name, say. Like a mesh, a note takes a point, because the
thing it names need not be any one component.

Each kind carries its own geometry and returns a :class:`Mark`, so adding
another is a new class here and one line in the table at the bottom --
``layout`` never learns what any of them look like.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .place import Placement
from .style import (ANNOTATION_STROKE, BLACK, BODY_LENGTH,
                    CURRENT_MARK_LENGTH,
                    CURRENT_MARK_WIDTH, GLYPH_WIDTH, LABEL_GAP, MESH,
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


def _style_of(ann, text):
    """The annotation's own style laid over the figure's."""
    from .text import resolve
    return resolve(text, getattr(ann, "style", None))


def _box(x: float, y: float, half: float) -> tuple[float, float, float, float]:
    return x - half, y - half, x + half, y + half


def _placement_of(name: str, placements: dict[str, Placement],
                  kind: str) -> Placement:
    placement = placements.get(name)
    if placement is None:
        raise KeyError(
            f"{kind} annotation names {name!r}, which has no placement")
    return placement


@dataclass(frozen=True)
class Voltage:
    """A voltage across a component, with its ``+`` and ``−`` marks.

    ``+`` goes at the component's first pin by default, which is the reference
    direction the netlist already fixed, so the marks cannot disagree with the
    topology. ``plus="n"`` turns the marks round without touching the netlist.
    """

    component: str
    label: str
    side: str = "left"
    #: ``"body"`` puts the marks either side of the symbol; ``"ends"`` puts
    #: them almost on the segment's terminals, as test12 draws V_S.
    span: str = "body"
    style: object = None
    #: How far the column of marks sits from the component's centreline,
    #: toward ``side``, in grid units. Left unset it is worked out: clear of
    #: the symbol, or -- on a port -- right on the line through its rings. Set
    #: it to put the column anywhere else, as test10 centres V_b in a square.
    offset: float | None = None
    #: The pin the ``+`` goes at: ``"p"``, the first (the default), or ``"n"``.
    plus: str = "p"

    def draw(self, placements, circuit, text=None) -> Mark:
        from .symbols import across_half
        from .text import typeset

        if self.span not in SPANS:
            raise ValueError(
                f"voltage span {self.span!r} must be one of {', '.join(SPANS)}")
        if self.plus not in ("p", "n"):
            raise ValueError(
                f"voltage plus {self.plus!r} must be 'p' or 'n'")
        placement = _placement_of(self.component, placements, "voltage")
        style = _style_of(self, text)

        # Keep the column of marks clear of the component's own ink: a source's
        # circle is wider than the fixed offset, and a wide label is too. The
        # clearance is the one a component's own label gets, so the two sit
        # symmetrically either side of the symbol, as test8 sets them.
        label = typeset(self.label, style.size, font=style.font,
                        italic=style.italic)
        arm = GLYPH_WIDTH * BODY_LENGTH / 2.0
        upright = self.side in ("left", "right")
        half_label = (label.width if upright else label.height) / 2.0
        comp = circuit.components.get(self.component)
        if self.offset is not None:
            across = self.offset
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
        plus, minus, at = marks(placement, self.side, along, across)
        if self.plus == "n":
            plus, minus = minus, plus
        return Mark(glyphs(plus, minus), self.label, at,
                    name=f"{self.component}-v",
                    boxes=[_box(*plus, arm), _box(*minus, arm)], style=style)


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


@dataclass(frozen=True)
class Mesh:
    """A mesh current: a circular arrow with its label inside.

    ``centre`` is a point, not a name, because a mesh is a face of the drawing
    rather than any one component -- see the module docstring. ``direction`` is
    ``"cw"`` or ``"ccw"``; ``radius`` defaults to the measured art size.
    """

    centre: tuple[float, float]
    label: str
    direction: str = "cw"
    radius: float | None = None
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
                    style=_style_of(self, text))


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


@dataclass(frozen=True)
class Current:
    """A current's direction along a segment: a small filled triangle.

    ``segment`` is any placement name -- a wire, or a component. The arrow points
    at the ``toward`` pin, so it runs ``p`` -> ``n`` unless told otherwise, the
    same pin order the netlist declares and :class:`Voltage` already follows. A
    wire has no netlist row, but its two ends are ``p`` and ``n`` too: the first
    and second point of its placement.

    ``at`` picks the spot (see :data:`CURRENT_SPOTS`): ``1`` is always toward
    the upper or left end and ``3`` the lower or right one, so a spot does not
    move when a segment is written the other way round. On a diagonal the upper
    end wins: from top-right to bottom-left, ``1`` is the top-right. Left unset it is the
    midpoint of a wire, or, on a component, the lead the arrow points at -- so
    an arrow never points back into the body it has just left.
    """

    segment: str
    label: str
    at: int | str | None = None
    toward: str = "n"
    side: str | None = None
    style: object = None

    def draw(self, placements, circuit, text=None) -> Mark:
        from .symbols import arrow_head

        if self.toward not in ("p", "n"):
            raise ValueError(
                f"current toward {self.toward!r} must be 'p' or 'n'")
        if self.at is not None and self.at not in CURRENT_SPOTS:
            raise ValueError(
                f"current at {self.at!r} must be one of "
                f"{', '.join(repr(s) for s in CURRENT_SPOTS)}")

        placement = _placement_of(self.segment, placements, "current")
        comp = circuit.components.get(self.segment)
        length = placement.length
        dx, dy = placement.end - placement.start
        ux, uy = dx / length, dy / length

        spot = self._spot(comp, length, _starts_first(placement))
        # Distance along the segment from its p end to the arrow's centre.
        cx = placement.start.x + ux * spot
        cy = placement.start.y + uy * spot
        if self.toward == "p":
            ux, uy = -ux, -uy

        tip = (cx + ux * CURRENT_MARK_LENGTH / 2.0,
               cy + uy * CURRENT_MARK_LENGTH / 2.0)
        head = arrow_head(tip[0], tip[1], ux, uy,
                          CURRENT_MARK_LENGTH, CURRENT_MARK_WIDTH, BLACK)

        side = self.side or _clear_side(placement)
        clear = CURRENT_MARK_WIDTH / 2.0 + LABEL_GAP
        offset = {"left": (-clear, 0.0), "right": (clear, 0.0),
                  "above": (0.0, -clear), "below": (0.0, clear)}
        if side not in offset:
            raise ValueError(
                f"current side {side!r} must be one of {', '.join(offset)}")
        ox, oy = offset[side]
        reach = max(CURRENT_MARK_LENGTH, CURRENT_MARK_WIDTH) / 2.0
        return Mark([head], self.label, (cx + ox, cy + oy), side,
                    name=f"{self.segment}-i", boxes=[_box(cx, cy, reach)],
                    style=_style_of(self, text))

    def _spot(self, comp, length: float, starts_first: bool) -> float:
        """How far along the segment, from its p end, the arrow's centre sits.

        ``starts_first`` says whether the segment's p end is its upper/left
        one; when it is not, spots 1 and 3 trade ends.
        """
        at = self.at
        if not starts_first and at in (1, 3):
            at = 4 - at
        if comp is None:                                   # a wire
            if at in ("p", "n"):
                raise ValueError(
                    f"current at {at!r} names a component's lead, but "
                    f"{self.segment!r} is a wire, which has no pins. Use 1 or 3 "
                    f"for its two ends.")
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
                f"current at 2 is the middle of {self.segment!r}, where its "
                f"{comp.type.name} body is drawn. Use 'p' or 'n' for its leads, "
                f"or 1 and 3 for the ends of the segment.")
        if at is None:
            at = "n" if self.toward == "n" else "p"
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


#: How far a note's text stands off its point: clear of a junction dot drawn
#: there, then half a label gap more. The book sets a node's name about 0.2
#: grid units off its dot, which is where this lands.
NOTE_GAP = NODE_RADIUS + 0.5 * LABEL_GAP

#: The sides a note's text can take against its point.
NOTE_SIDES = ("center", "above", "below", "left", "right")


@dataclass(frozen=True)
class Note:
    """Free text at a point: a node's name, or anything else the book writes.

    ``at`` is a grid point, like a mesh centre. ``side`` puts that edge of the
    text against it -- ``"above"`` sets the text above the point -- with a
    small gap; ``"center"`` centres it on the point. Nothing is drawn but the
    text, and component labels slide clear of it like any annotation's.
    """

    label: str
    at: tuple[float, float]
    side: str = "center"
    style: object = None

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
                    style=_style_of(self, text))


#: Every annotation kind, by the name a schematic file stores it under. A new
#: kind is added here and nowhere else.
KINDS = {"voltage": Voltage, "mesh": Mesh, "current": Current, "note": Note}
