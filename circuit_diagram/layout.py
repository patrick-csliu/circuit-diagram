"""Resolve placements into positioned drawing primitives.

Each placed component is built in its own local frame and then rotated and
translated onto its segment. Junction dots are decided here too, because that
is a property of the drawing -- how many segments meet at a point -- rather
than of the netlist.

``Drawing.items`` comes out in paint order, bare wires first, so that every
component body covers the wires running into it, and carries one entry per
placed segment. See the joint contract in ``symbols.py``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from . import corners, crossings, symbols
from .model import Circuit, Component
from .place import EPS, Placement, Point, did_you_mean, is_wire
from .style import (BLACK, BODY_LENGTH, BOX_TEXT_PAD, CORNER_RADIUS,
                    LABEL_GAP, LABEL_SIZE, PAPER, STROKE)
from .symbols import Primitive, across_half, lead_stop
from .text import DEFAULT_TEXT, Label, LabelError, TextStyle, resolve, typeset

#: The edge a multi-line label's lines line up on, per side: the one facing the
#: component, so the block grows away from the symbol rather than across it.
_ALIGN_FOR_SIDE = {"right": "left", "left": "right",
                   "above": "center", "below": "center"}


_OPPOSITE = {"left": "right", "right": "left",
             "above": "below", "below": "above"}


@dataclass
class Placed:
    """One component's primitives, with the transform that positions them."""

    name: str
    primitives: list[Primitive]
    cx: float
    cy: float
    #: Rotation in degrees, clockwise, matching SVG's ``rotate()``.
    angle: float


@dataclass
class PlacedText:
    """A typeset label, positioned in figure coordinates.

    Labels never rotate with their component -- the book always sets them
    upright -- so they carry a translation only.
    """

    name: str
    d: str
    x: float
    y: float
    color: str = BLACK
    #: Ink box in figure coordinates, so the page can be sized to include it.
    bx: float = 0.0
    by: float = 0.0
    bw: float = 0.0
    bh: float = 0.0

    def bounds(self) -> tuple[float, float, float, float]:
        return self.bx, self.by, self.bx + self.bw, self.by + self.bh


@dataclass(frozen=True)
class Crowded:
    """A label that is drawn over something, and what it is over."""

    name: str
    over: str
    #: Where the label is, and the side of its component it is on.
    box: tuple[float, float, float, float]
    side: str = ""

    @property
    def message(self) -> str:
        """What to tell whoever wrote the label."""
        long = self.side and self.box[2] - self.box[0] > _LONG
        why = ("is too long for the space beside it, so it" if long else
               "has no clear space beside it, so it" if self.side else "")
        return (f"the label of {self.name} {why + ' ' if why else ''}is drawn "
                f"over {self.over}. "
                + ("Shorten it, or move it with labels="
                   if self.side else "Give it another side or an offset, or "
                   "shorten it"))


#: A label wider than this is the reason it does not fit: it is what one cell
#: leaves between two symbols.
_LONG = 2.0


@dataclass
class Drawing:
    #: One entry per placed segment, wires first (see :func:`build`). Corner
    #: rounding shortens a trimmed lead in place rather than moving it out, so
    #: this stays complete; the only way a segment goes missing is a type with
    #: no builder yet, which lands in :attr:`skipped` instead.
    items: list[Placed] = field(default_factory=list)
    dots: list[Primitive] = field(default_factory=list)
    labels: list[PlacedText] = field(default_factory=list)
    #: Annotation strokes, already in figure coordinates and never rotated.
    overlay: list[Primitive] = field(default_factory=list)
    #: Rounded-corner fillet arcs, already in figure coordinates and never
    #: rotated. Only the arcs: the shortened stubs they join stay in their own
    #: item, in its local frame (see :func:`_trim_for_corners`).
    corners: list[Primitive] = field(default_factory=list)
    #: Component types encountered with no symbol builder yet.
    skipped: list[str] = field(default_factory=list)
    #: Labels drawn over something, with nowhere clear to go.
    crowded: list["Crowded"] = field(default_factory=list)
    #: Ink boxes ``(x0, y0, x1, y1)`` of the annotations and network boxes --
    #: what component labels keep clear of, and part of the page's extent.
    marks: list[tuple[float, float, float, float]] = field(default_factory=list)


def _segments(circuit: Circuit, placements: dict[str, Placement]):
    for name, placement in placements.items():
        yield name, placement, is_wire(name, circuit) or placement.virtual


def junction_points(circuit: Circuit,
                    placements: dict[str, Placement]) -> list[Point]:
    """Points where three or more drawn segment-ends meet.

    A segment passing *through* a point contributes two ends to it, which is
    what makes a branch meeting a rail a junction while a plain corner is not.
    """
    from .validate import _interior

    counts: dict[tuple[int, int], int] = {}
    rep: dict[tuple[int, int], Point] = {}

    def bump(p: Point, n: int) -> None:
        k = p.key()
        counts[k] = counts.get(k, 0) + n
        rep.setdefault(k, p)

    all_points = [p for pl in placements.values() for p in pl.endpoints()]
    for _, placement, _wire in _segments(circuit, placements):
        bump(placement.start, 1)
        bump(placement.end, 1)
    for _, placement, _wire in _segments(circuit, placements):
        for p in all_points:
            if _interior(p, placement.start, placement.end):
                bump(p, 2)

    return [rep[k] for k, n in counts.items() if n >= 3]


def default_side(placement: Placement, comp: Component | None = None) -> str:
    """Where a label sits when the caller does not say.

    Vertical components take a label beside them, horizontal ones above -- which
    is what the book does wherever nothing else is competing for the space. A
    one-pin part of the user's own has nothing beyond it, so its label goes on
    the way it points: over a supply arrow. A three-pin one has it on a side no
    wire leaves by.
    """
    dx, dy = placement.end - placement.start
    if comp is not None and comp.type.art is not None and placement.spec:
        return placement.spec.free_side()
    if comp is not None and comp.type.art is not None and comp.type.hang:
        if abs(dy) >= abs(dx):
            return "above" if dy < 0 else "below"
        return "left" if dx < 0 else "right"
    return "right" if abs(dy) >= abs(dx) else "above"


def box_text_size(width: float, height: float, angle: float,
                  size: float = LABEL_SIZE,
                  room: tuple[float, float] | None = None) -> float:
    """The em size at which text measuring ``width`` x ``height`` at ``size``
    fits inside a ``square`` box turned by ``angle`` radians.

    The box never grows, so the text shrinks instead -- and never grows past
    ``size``. Text stays upright while the box turns with its component, so what
    has to fit is an upright rectangle inside a rotated square. In the square's
    own frame that rectangle measures ``w|cos| + h|sin|`` by ``w|sin| + h|cos|``,
    and both must be within the inner side. One rule then covers 0 and 90
    degrees, where the room is the whole inner square, and a 45-degree box,
    where it is less.

    ``room`` is the inner width and height of an upright rectangle instead --
    a network box, which never turns.
    """
    if room is not None:
        w, h = room
        need = max(width / w, height / h) if w > 0 and h > 0 else float("inf")
        return size if need <= 1.0 else size / need
    side = BODY_LENGTH - STROKE - 2.0 * BOX_TEXT_PAD
    c, s = abs(math.cos(angle)), abs(math.sin(angle))
    along = width * c + height * s
    across = width * s + height * c
    need = max(along, across)
    return size if need <= side else size * side / need


def place_inside(comp: Component, placement: Placement,
                 style: TextStyle = DEFAULT_TEXT) -> PlacedText | None:
    """Typeset a ``square``'s label upright and centred inside the box.

    A box's label is its content -- a transfer function, a block name -- so it
    goes in the box rather than beside it, and has no side.
    """
    size = style.size
    label = _set(comp.label, style, size, "center")
    if label.empty:
        return None
    fitted = box_text_size(label.width, label.height, placement.angle, size)
    if fitted != size:
        label = _set(comp.label, style, fitted, "center")
    cx = (placement.start.x + placement.end.x) / 2.0
    cy = (placement.start.y + placement.end.y) / 2.0
    x = cx - label.x0 - label.width / 2.0
    y = cy - label.y0 - label.height / 2.0
    return PlacedText(comp.name, label.d, x, y, style.color,
                      bx=x + label.x0, by=y + label.y0,
                      bw=label.width, bh=label.height)


def _set(latex, style: TextStyle, size: float, align: str):
    return typeset(latex, size, align=align, font=style.font,
                   italic=style.italic)


def place_label(comp: Component, placement: Placement, side: str,
                style: TextStyle = DEFAULT_TEXT,
                gap: float = LABEL_GAP) -> PlacedText | None:
    """Typeset a component's label and position it clear of the symbol."""
    # A label's lines stack flush on the edge facing the component, so a label
    # to its right reads left-aligned and one above it reads centred.
    label = _set(comp.label, style, style.size, _ALIGN_FOR_SIDE[side])
    if label.empty:
        return None

    cx = (placement.start.x + placement.end.x) / 2.0
    cy = (placement.start.y + placement.end.y) / 2.0
    clear = across_half(comp) + gap
    if comp.type.art is not None:
        # Not ours, so not the same on every side: go by the shape itself.
        x0, y0, x1, y1 = comp.type.art.bounds_at(placement)
        clear = gap + {"right": x1 - cx, "left": cx - x0,
                       "below": y1 - cy, "above": cy - y0}[side]
    if side == "right":
        ax, ay = cx + clear, cy
        x, y = ax - label.x0, ay - label.y0 - label.height / 2.0
    elif side == "left":
        ax, ay = cx - clear, cy
        x, y = ax - label.x0 - label.width, ay - label.y0 - label.height / 2.0
    elif side == "above":
        ax, ay = cx, cy - clear
        x, y = ax - label.x0 - label.width / 2.0, ay - label.y0 - label.height
    else:  # below
        ax, ay = cx, cy + clear
        x, y = ax - label.x0 - label.width / 2.0, ay - label.y0

    return PlacedText(comp.name, label.d, x, y, style.color,
                      bx=x + label.x0, by=y + label.y0,
                      bw=label.width, bh=label.height)


def _anchor(label, at: tuple[float, float], side: str) -> tuple[float, float]:
    """Top-left corner of a label box put against ``at`` on ``side``."""
    ax, ay = at
    if side == "right":
        return ax - label.x0, ay - label.y0 - label.height / 2.0
    if side == "left":
        return ax - label.x0 - label.width, ay - label.y0 - label.height / 2.0
    if side == "above":
        return ax - label.x0 - label.width / 2.0, ay - label.y0 - label.height
    if side == "below":
        return ax - label.x0 - label.width / 2.0, ay - label.y0
    return ax - label.x0 - label.width / 2.0, ay - label.y0 - label.height / 2.0


def _add_annotations(drawing: Drawing, annotations,
                     placements: dict[str, Placement],
                     circuit: Circuit,
                     text: TextStyle | None = None,
                     taken: dict[str, str] | None = None,
                     by_hand: set | None = None) -> list[PlacedText]:
    """Ask each annotation for its geometry and put it on the drawing.

    Every kind answers with a :class:`~circuit_diagram.annotate.Mark`, so this
    knows nothing about what any of them look like -- a new kind needs no change
    here. Strokes and ink boxes go straight on; the labels are returned, so the
    caller decides the order they are written in. ``taken`` is the side each
    part's own label is on, and ``by_hand`` is given the name of every label that
    was moved by hand.
    """
    from .annotate import Mark

    by_hand = set() if by_hand is None else by_hand
    labels: list[PlacedText] = []
    for index, ann in enumerate(annotations):
        draw = getattr(ann, "draw", None)
        if draw is None:
            raise TypeError(f"unsupported annotation {type(ann).__name__}")
        settled = getattr(ann, "_clear_of", None)
        if settled is not None:
            draw = settled(placements, taken or {}).draw
        mark = draw(placements, circuit, text)
        if not isinstance(mark, Mark):
            raise TypeError(
                f"{type(ann).__name__}.draw returned {type(mark).__name__}, "
                f"not a Mark")
        drawing.overlay.extend(mark.strokes)
        drawing.marks.extend(mark.boxes)

        for part in (mark, *mark.also):
            style = part.style or resolve(text)
            align = _ALIGN_FOR_SIDE.get(part.side, "center")
            label = _set(part.label, style, style.size, align)
            name = part.name or f"{type(ann).__name__.lower()}-{index}"
            if not label.empty:
                x, y = _anchor(label, part.at, part.side)
                put = PlacedText(name, label.d, x, y, style.color,
                                 bx=x + label.x0, by=y + label.y0,
                                 bw=label.width, bh=label.height)
                if part.offset is not None:
                    put = _moved(put, *_shift(name, part.offset))
                    by_hand.add(name)
                labels.append(put)
    return labels


def _trim_for_corners(name: str, comp: Component | None,
                      placement: Placement, prims: list[Primitive],
                      trims: dict[tuple[str, str], Point]) -> list[Primitive]:
    """Shorten whichever lead-stub / whole-line primitive belongs to a trimmed
    end, in place and in the symbol's own local frame.

    A trim point sits a known distance along the segment from its endpoint --
    ``corners.fillet`` builds it as ``endpoint + unit_into_segment * t`` -- so
    the surviving local x is just ``-half + t`` (start side) or ``half - t``
    (end side). ``dataclasses.replace`` carries stroke, width, linecap and
    ``under`` across untouched, so a trimmed resistor lead still paints beneath
    its own zigzag.

    Keeping the segment here rather than emitting a global one into
    ``drawing.corners`` is what makes ``Drawing.items`` complete: one item per
    placement, wires included. The symbol body itself is never touched.
    """
    has_start = (name, "start") in trims
    has_end = (name, "end") in trims
    if not has_start and not has_end:
        return prims

    stops = lead_stop(comp)
    half = placement.length / 2.0
    a = -half + (placement.start.distance(trims[(name, "start")])
                 if has_start else 0.0)
    b = half - (placement.end.distance(trims[(name, "end")])
                if has_end else 0.0)

    out: list[Primitive] = list(prims)
    if not any(stops):
        # One continuous line (a wire, or gnd's connecting stub) -- always
        # prims[0]. Anything after it (e.g. ground's bars) is untouched.
        if b - a < EPS:
            # Two fillets met in the middle and consumed the whole segment.
            # Only reachable at a radius no real figure uses -- corners.py
            # clamps each end to half its own available length.
            return prims[1:]
        if comp is not None and comp.type.behaviour == "ground":
            # Its stem stops at the first bar, short of the segment's end, so
            # only the end that was trimmed is moved.
            tail = prims[0].d.split(" L ")[1]
            out[0] = replace(prims[0], d=f"M {a:g},0 L {tail}")
            return out
        out[0] = replace(prims[0], d=f"M {a:g},0 L {b:g},0")
        return out

    # Split-stub type: leads() appends 0 or 2 stubs, always last -- start-side
    # then end-side. If the segment is exactly the body length no stub exists,
    # but corners.py's available-length clamp guarantees no trim was computed
    # for that end either, so this is never reached for a nonexistent stub.
    if has_start:
        out[-2] = replace(prims[-2], d=f"M {a:g},0 L {-stops[0]:g},0")
    if has_end:
        out[-1] = replace(prims[-1], d=f"M {stops[1]:g},0 L {b:g},0")
    return out


def _run_out(circuit: Circuit, placements: dict[str, Placement],
             junctions: list[Point]
             ) -> tuple[dict[str, Placement], dict[str, str]]:
    """Wires that take a grey port's colour, and the placement to draw them from.

    test15 holds its output port back from the circuit and draws the whole
    run-out grey -- the ring *and* the wire reaching it. The wire is a placement
    entry of its own, so the colour has to travel: start at the port's pins and
    walk the wires leading away, stopping at the first intersection or
    component. That is exactly as far as the grey goes in the book.

    "First intersection" means along the wire, not only at its ends: a rail
    drawn as one wire with branches meeting it mid-way (test12) greys only up to
    the nearest branch. That wire is drawn as two pieces -- the grey run-out and
    the black rest -- so the second value names what is grey, and the first is
    the placement with such wires split. Only a two-pin port greys a run-out; a
    lone ``gtap`` is a grey ring on a black wire.
    """
    from .validate import _interior

    touching: dict[tuple[int, int], list[str]] = {}
    for name, placement in placements.items():
        for point in placement.endpoints():
            touching.setdefault(point.key(), []).append(name)

    stop = {p.key() for p in junctions}
    drawn = dict(placements)
    coloured: dict[str, str] = {}
    for name, placement in placements.items():
        comp = circuit.components.get(name)
        if (comp is None or not comp.type.open_terminal
                or len(comp.type.pins) != 2 or comp.type.color == BLACK):
            continue
        frontier = [p.key() for p in placement.endpoints()]
        while frontier:
            key = frontier.pop()
            if key in stop:
                continue
            for other in touching.get(key, ()):
                if other in coloured or other in circuit.components:
                    continue            # done already, or a component: stop
                wire = placements[other]
                near, far = ((wire.start, wire.end)
                             if wire.start.key() == key
                             else (wire.end, wire.start))
                inside = [j for j in junctions if _interior(j, near, far)]
                if inside:
                    cut = min(inside, key=near.distance)
                    grey = f"{other}~out"
                    drawn[grey] = Placement(grey, near, cut, virtual=True)
                    drawn[other] = Placement(other, cut, far, virtual=True)
                    coloured[grey] = comp.type.color
                    coloured[other] = BLACK     # walked, and kept black
                    continue
                coloured[other] = comp.type.color
                frontier.append(far.key())
    return drawn, {n: c for n, c in coloured.items() if c != BLACK}


Box_ = tuple[float, float, float, float]

#: How far a label slides per try, when it has to move clear of something.
_SLIDE_STEP = 0.05


def _hits(a: Box_, b: Box_, eps: float = 1e-6) -> bool:
    """Do two boxes overlap by more than a hair? Touching does not count."""
    return (a[0] < b[2] - eps and b[0] < a[2] - eps
            and a[1] < b[3] - eps and b[1] < a[3] - eps)


def _body_box(comp: Component, placement: Placement) -> Box_:
    """An upright box around a component's symbol, leads excluded."""
    if comp.type.art is not None:
        return comp.type.art.bounds_at(placement)
    stops = lead_stop(comp)
    along = max(stops) if stops and any(stops) else across_half(comp)
    across = across_half(comp)
    ux = math.cos(placement.angle)
    uy = math.sin(placement.angle)
    cx = (placement.start.x + placement.end.x) / 2.0
    cy = (placement.start.y + placement.end.y) / 2.0
    xs, ys = [], []
    for a in (-along, along):
        for c in (-across, across):
            xs.append(cx + ux * a - uy * c)
            ys.append(cy + uy * a + ux * c)
    return min(xs), min(ys), max(xs), max(ys)


def _on_ink(box: Box_, comp: Component, placement: Placement) -> bool:
    """Is ``box`` on what a symbol draws, and not only in the room it takes?

    Two leave enough of it empty to matter. A letter beside a contact of a
    two-way switch is where it belongs, and so is a name inside the outline of a
    part of the user's own, as a chip has at each pin.
    """
    if comp.type.art is not None:
        from .outline import _inside
        lines, solids = comp.type.art.outlines_at(placement)
        w = STROKE / 2.0
        grown = (box[0] - w, box[1] - w, box[2] + w, box[3] + w)
        middle = ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0)
        return (any(_crosses(grown, (*p, *q)) for run in lines + solids
                    for p, q in zip(run, run[1:]))
                or any(_inside(middle, run) for run in solids))
    from .style import SWITCH_CONTACT
    from .switch import Switch

    if not isinstance(placement.spec, Switch):
        return True
    pins = placement.spec.pins(comp.name)
    r = SWITCH_CONTACT + STROKE / 2.0
    to = pins[placement.spec.to]
    return (any(_hits(box, (p.x - r, p.y - r, p.x + r, p.y + r))
                for p in pins.values())
            or _crosses(box, (pins["p"].x, pins["p"].y, to.x, to.y)))


def _shift(name: str, offset) -> tuple[float, float]:
    """An offset given by hand, checked."""
    try:
        dx, dy = (float(v) for v in offset)
        if math.isfinite(dx) and math.isfinite(dy):
            return dx, dy
    except (TypeError, ValueError):
        pass
    raise ValueError(f"{name}: a label's offset is how far it moves right and "
                     f"down, as offset=(0.2, -0.3), not {offset!r}")


def _moved(text: PlacedText, dx: float, dy: float) -> PlacedText:
    return replace(text, x=text.x + dx, y=text.y + dy,
                   bx=text.bx + dx, by=text.by + dy)


#: The room a label that has to move keeps from what it moved for. One left
#: where it was put keeps whatever it had; one that moves should not come to
#: rest against the thing, which reads as part of it.
_CLEARANCE = 0.1
#: How far a label may be pushed straight out from its component.
_OUT_LIMIT = 1.5
#: What each way of clearing a label costs, in the grid units of a slide: a
#: slide costs its own length, so a short one is always the first choice.
_OUT_COST = 0.2
_FLIP_COST = 1.2
#: The furthest a label slides once it has changed sides.
_FLIP_SLIDE = 0.5
_OUTWARD = {"right": (1.0, 0.0), "left": (-1.0, 0.0),
            "above": (0.0, -1.0), "below": (0.0, 1.0)}
#: The sides across from a part that hangs from one point, in the order tried.
_ACROSS = {"left": ("above", "below"), "right": ("above", "below"),
           "above": ("right", "left"), "below": ("right", "left")}

Line_ = tuple[float, float, float, float]


def _crosses(box: Box_, seg: Line_) -> bool:
    """Does the segment pass through the box? (Liang-Barsky clipping.)"""
    x0, y0, x1, y1 = seg
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0 - box[0]), (dx, box[2] - x0),
                 (-dy, y0 - box[1]), (dy, box[3] - y0)):
        if abs(p) < 1e-12:
            if q <= 0:
                return False
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 >= t1:
            return False
    return True


def _meet(a: Line_, b: Line_) -> bool:
    """Do two upright or level segments cross or touch?"""
    return (min(a[0], a[2]) <= max(b[0], b[2]) + 1e-9
            and min(b[0], b[2]) <= max(a[0], a[2]) + 1e-9
            and min(a[1], a[3]) <= max(b[1], b[3]) + 1e-9
            and min(b[1], b[3]) <= max(a[1], a[3]) + 1e-9)


@dataclass
class _Around:
    """What a label keeps clear of: boxes of ink, and the lines of wires."""

    boxes: list[Box_]
    lines: list[Line_]

    def blocks(self, text: PlacedText, margin: float = 0.0) -> bool:
        """Is ``text`` on any of it, or within ``margin`` of it?"""
        x0, y0, x1, y1 = text.bounds()
        grown = (x0 - margin, y0 - margin, x1 + margin, y1 + margin)
        if any(_hits(grown, o) for o in self.boxes):
            return True
        # A wire has a width of its own, and half of it lies on each side.
        w = STROKE / 2.0 + margin / 2.0
        grown = (x0 - w, y0 - w, x1 + w, y1 + w)
        return any(_crosses(grown, s) for s in self.lines)


def _shift_clear(text: PlacedText, ux: float, uy: float, limit: float,
                 around: _Around, both: bool
                 ) -> tuple[float, PlacedText] | None:
    """The smallest move along ``(ux, uy)`` that clears, and how far it is."""
    k = 1
    x0, y0, x1, y1 = text.bounds()
    middle = ((x0 + x1) / 2.0, (y0 + y1) / 2.0)
    while k * _SLIDE_STEP <= limit + 1e-9:
        d = k * _SLIDE_STEP
        if not both and any(
                _meet((*middle, middle[0] + ux * d, middle[1] + uy * d), s)
                for s in around.lines):
            return None         # past a wire it would read as something else's
        for s in ((d, -d) if both else (d,)):
            moved = _moved(text, ux * s, uy * s)
            if not around.blocks(moved, _CLEARANCE):
                return d, moved
        k += 1
    return None


def _settle(text: PlacedText, placement: Placement, side: str,
            around: _Around, others=()) -> PlacedText | None:
    """Put a component's label where it is clear, or say it cannot be.

    A label already clear never moves. One that is not is kept beside its
    component and slid along it, which is what the book does when a label
    would land on a mesh loop or a neighbour's label. Where no short slide
    clears it, it may instead step straight out past whatever is in the way,
    or go to another side -- ``others``, the same label set there -- and the
    least of those moves wins. ``None`` when nothing does.
    """
    if not around.blocks(text):
        return text
    ux, uy = math.cos(placement.angle), math.sin(placement.angle)
    room = placement.length / 2.0
    if placement.spec is not None:
        # A part with pins on several sides has no line to slide along: its
        # label goes along the side it is on, past the wire that leaves there.
        ux, uy = (0.0, 1.0) if side in ("left", "right") else (1.0, 0.0)
        x0, y0, x1, y1 = text.bounds()
        room = max(room, (y1 - y0 if uy else x1 - x0) / 2.0 + _OUT_LIMIT / 2.0)
    found: list[tuple[float, PlacedText]] = []
    slid = _shift_clear(text, ux, uy, room, around, True)
    if slid is not None:
        found.append(slid)
    if slid is None or slid[0] > _OUT_COST:
        out = _shift_clear(text, *_OUTWARD[side], _OUT_LIMIT, around, False)
        if out is not None:
            found.append((_OUT_COST + out[0], out[1]))
        for other in others:
            if not around.blocks(other, _CLEARANCE):
                found.append((_FLIP_COST, other))
                continue
            again = _shift_clear(other, ux, uy,
                                 min(_FLIP_SLIDE, placement.length / 2.0),
                                 around, True)
            if again is not None:
                found.append((_FLIP_COST + again[0], again[1]))
    return min(found, key=lambda f: f[0])[1] if found else None


def _draw_box(name: str, box, text: TextStyle | None,
              drawing: Drawing) -> tuple[Placed, PlacedText | None]:
    """A network box: a filled outline, its label fitted inside."""
    from .symbols import Path

    x0, y0, x1, y1 = box.rect(name)
    w, h = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    outline = Path(f"M {-w / 2:g},{-h / 2:g} H {w / 2:g} V {h / 2:g} "
                   f"H {-w / 2:g} Z", BLACK, STROKE,
                   fill=box.fill or PAPER)
    drawing.marks.append((x0, y0, x1, y1))

    style = resolve(text, box.style)
    label = _set(box.label, style, style.size, "center")
    if label.empty:
        return Placed(name, [outline], cx, cy, 0.0), None
    room = (w - STROKE - 2.0 * BOX_TEXT_PAD, h - STROKE - 2.0 * BOX_TEXT_PAD)
    fitted = box_text_size(label.width, label.height, 0.0, style.size, room)
    if fitted != style.size:
        label = _set(box.label, style, fitted, "center")
    x = cx - label.x0 - label.width / 2.0
    y = cy - label.y0 - label.height / 2.0
    return (Placed(name, [outline], cx, cy, 0.0),
            PlacedText(name, label.d, x, y, style.color,
                       bx=x + label.x0, by=y + label.y0,
                       bw=label.width, bh=label.height))


def build(circuit: Circuit, placements: dict[str, Placement],
          labels: dict[str, str | Label] | None = None,
          annotations=(), corner_radius: float = CORNER_RADIUS, *,
          text: TextStyle | None = None,
          boxes: dict | None = None, crossing: str = "plain") -> Drawing:
    """Turn a validated placement into positioned primitives.

    ``labels`` says how single parts' labels are placed and set, as a side or a
    :class:`~circuit_diagram.text.Label`; anything unnamed falls back to
    :func:`default_side`. ``annotations`` are anchored by component name.

    ``corner_radius`` is **not a caller's choice** -- corner rounding is part
    of the art and ``style.CORNER_RADIUS`` is its one correct value. The
    parameter survives only as a test seam, so ``tests/test_corners.py`` can
    exercise the fillet math at radii a real figure never uses. Nothing
    user-facing passes it, and there is no "off".

    ``text`` is the figure's text style, under a label's own. A component label
    that lands on another label, an annotation or a neighbour's symbol slides
    along its component until it is clear; one with an ``offset`` is moved by
    hand instead. ``boxes``
    are network boxes, drawn over the wires that end on them. ``crossing`` is how
    two wires that cross unjoined are drawn: see :mod:`.crossings`.
    """
    crossings.check_crossing(crossing)
    asked = {n: Label.of(n, v) for n, v in (labels or {}).items()}
    label_sides = {n: v.side for n, v in asked.items() if v.side is not None}
    known = {*circuit.components, *placements, *(boxes or {})}
    for name in asked:
        if name not in known:
            raise ValueError(f"labels names {name!r}, which is not in the "
                             f"figure{did_you_mean(name, known)}")
    drawing = Drawing()

    # A grey port's run-out may split a wire where it meets the circuit, so
    # the wires are drawn from their own copy of the placement. Labels and
    # annotations keep the placement as written.
    drawn, run_out = _run_out(circuit, placements,
                              junction_points(circuit, placements))
    junctions = junction_points(circuit, drawn)
    # A switch contact marks its own point: no corner is rounded away from it,
    # and no dot drawn over it (below).
    from .switch import contacts
    switch_contacts = contacts(placements)
    trims, arcs = corners.compute(circuit, drawn, junctions + switch_contacts,
                                  corner_radius)
    drawing.corners.extend(arcs)

    # Bare wires are collected separately and emitted first, so that every
    # component body paints over every wire -- the item-local `under` sort
    # cannot reach across items, and a wire ending on, say, a port's hollow
    # terminal would otherwise draw across it.
    wires: list[Placed] = []
    bodies: list[Placed] = []
    component_labels: list[tuple[PlacedText, str, Placement, bool]] = []
    from .annotate import check_side, coil_facing, coil_label_sides
    facing = coil_facing(circuit, placements)
    coil_sides = coil_label_sides(circuit, placements, facing)
    # The same label on a coupled coil's other side, for when the coupling's
    # own mark takes the side it would have had.
    turned: dict[str, PlacedText] = {}
    #: Each label's side, and the same label set on the sides it may move to.
    label_side: dict[str, str] = {}
    elsewhere: dict[str, list[PlacedText]] = {}

    for name, placement, wire in _segments(circuit, drawn):
        comp = circuit.components.get(name)
        if wire:
            prims = symbols.BUILDERS["wire"](None, placement.length)
            if name in run_out:
                prims = [replace(p, stroke=run_out[name]) for p in prims]
        else:
            # A type of the user's own, or a built-in one they gave a new shape.
            builder = (comp.type.art.draw if comp.type.art is not None
                       else symbols.BUILDERS.get(comp.type.name))
            if builder is None:
                drawing.skipped.append(f"{name} ({comp.type.name})")
                continue
            # A part whose pins are not its two ends reads them off the
            # placement itself -- see symbols.SPEC_BUILDERS. A coupled coil is
            # mirrored when that turns its bumps toward its partner.
            if placement.spec is not None:
                prims = (symbols.SPEC_BUILDERS[comp.type.name]
                         if comp.type.art is None else comp.type.art.draw_at
                         )(comp, placement)
            elif name in facing:
                prims = builder(comp, placement.length, facing=facing[name])
            elif comp.type.art is not None or builder in symbols.TOLD_ANGLE:
                prims = builder(comp, placement.length, angle=placement.angle)
            else:
                prims = builder(comp, placement.length)

        if trims:
            prims = _trim_for_corners(name, comp, placement, prims,
                                      trims)

        mx = (placement.start.x + placement.end.x) / 2.0
        my = (placement.start.y + placement.end.y) / 2.0
        if prims:
            (wires if wire else bodies).append(Placed(
                name, list(prims), mx, my, math.degrees(placement.angle)))

        if comp is not None and comp.label:
            style = resolve(text, asked[name].style if name in asked else None)
            try:
                _set(comp.label, style, style.size, "left")
            except LabelError as error:
                raise LabelError(f"{name}: {error}") from None
            if comp.type.name == "square":
                placed = place_inside(comp, placement, style)
                fixed = True
            else:
                side = label_sides.get(
                    name, coil_sides.get(name, default_side(placement, comp)))
                if name in label_sides:
                    check_side(name, placement, side)
                if name in coil_sides and name not in label_sides:
                    turned[name] = place_label(comp, placement,
                                               _OPPOSITE[side], style)
                placed = place_label(comp, placement, side, style)
                fixed = False
                if placed is not None and name not in label_sides:
                    # Where else it could go, if that side turns out taken.
                    sides = ((_OPPOSITE[side],) if placement.length > EPS
                             else (_OPPOSITE[side], *_ACROSS[side]))
                    elsewhere[name] = [place_label(comp, placement, s, style)
                                       for s in sides]
            if placed is not None:
                component_labels.append((placed, name, placement, fixed))
                label_side[name] = side if not fixed else "right"

    box_labels: list[PlacedText] = []
    for name, box in (boxes or {}).items():
        item, label = _draw_box(name, box, text, drawing)
        bodies.append(item)
        if label is not None:
            box_labels.append(label)

    drawing.items, given_way = crossings.draw(wires + bodies, junctions,
                                              crossing)

    # Relations have no placement, so the loop above never sees them. One draws
    # itself as a mark between the coils it links -- unless the caller passed a
    # Coupling for it, which says how.
    from .annotate import Coupling
    spoken_for = {a.relation for a in annotations if isinstance(a, Coupling)}
    annotations = tuple(annotations) + tuple(
        Coupling(rel.name) for rel in circuit.relations
        if rel.name not in spoken_for)

    # An open terminal's own art already marks the node, and a filled dot
    # painted on top would hide it entirely -- so no dot is drawn there. The
    # point still counts as a junction for corner rounding above.
    terminals = {pt.key() for name, pl in placements.items()
                 if name in circuit.components
                 and circuit.components[name].type.open_terminal
                 for pt in pl.endpoints()}
    terminals |= {pt.key() for pt in switch_contacts}
    for p in junctions:
        if p.key() not in terminals:
            drawing.dots.append(symbols.node_dot(p.x, p.y))

    by_hand = {n for n, v in asked.items() if v.offset is not None}
    note_labels = _add_annotations(drawing, annotations, placements, circuit,
                                   text, label_side, by_hand)

    # Component labels go last, around everything that cannot move: the
    # annotations, the box labels, and every symbol but their own.
    bodies_at = {name: _body_box(circuit.components[name], pl)
                 for name, pl in placements.items()
                 if name in circuit.components}
    fixed_boxes = (given_way + list(drawing.marks)
                   + [t.bounds() for t in note_labels + box_labels])
    # Every wire, and every other component from end to end: a label is no
    # better across a lead than across the symbol on it.
    lines_at = {name: (pl.start.x, pl.start.y, pl.end.x, pl.end.y)
                for name, pl in placements.items()
                if pl.spec is None and pl.length > EPS}
    settled: list[PlacedText] = []
    crowded: list[Crowded] = []

    def under(text: PlacedText, own: str) -> str | None:
        """What a label lies over, by name."""
        box = text.bounds()
        for n, b in bodies_at.items():
            if n != own and _hits(box, b) and _on_ink(
                    box, circuit.components[n], placements[n]):
                return n
        for t in settled:
            if t.name != own and _hits(box, t.bounds()):
                return f"the label of {t.name}"
        for n, line in lines_at.items():
            if n != own and _crosses(box, line):
                return n if n in circuit.components else "a wire"
        return None
    for placed, name, placement, fixed in component_labels:
        if name in by_hand:
            placed = _moved(placed, *_shift(name, asked[name].offset))
        elif not fixed:
            others = [b for n, b in bodies_at.items() if n != name]
            if name in turned:
                taken = fixed_boxes + others + [t.bounds() for t in settled]
                if (any(_hits(placed.bounds(), o) for o in taken) and
                        not any(_hits(turned[name].bounds(), o) for o in taken)):
                    placed = turned[name]
            around = _Around(
                fixed_boxes + others + [t.bounds() for t in settled],
                [line for n, line in lines_at.items() if n != name])
            clear = _settle(placed, placement, label_side[name], around,
                            [t for t in elsewhere.get(name, ()) if t])
            if clear is None:
                crowded.append(Crowded(name, under(placed, name) or "a mark",
                                       placed.bounds(), label_side[name]))
            else:
                placed = clear
        settled.append(placed)
    drawing.crowded = crowded

    for group in (box_labels, note_labels):
        for label in group:
            if group is box_labels and label.name in by_hand:
                label = _moved(label, *_shift(label.name,
                                              asked[label.name].offset))
            elif group is note_labels and label.name not in by_hand:
                # An annotation stays where it was asked for, and says so
                # when that is on top of a symbol or another label.
                own = label.name.rsplit("-", 1)[0]
                over = under(label, own)
                if over is not None:
                    crowded.append(Crowded(label.name, over, label.bounds()))
            settled.append(label)
    drawing.labels = settled
    return drawing


def bounds(circuit: Circuit, placements: dict[str, Placement],
           drawing: Drawing | None = None
           ) -> tuple[float, float, float, float]:
    """Bounding box of the figure, before margin.

    Labels are included when a drawing is supplied: they sit outside the
    components they belong to, so sizing the page from endpoints alone clips
    them. The shape of a user's own part may reach out as far as it likes; ours
    never pass the margin.
    """
    xs, ys = [], []
    for name, placement in placements.items():
        comp = circuit.components.get(name)
        if comp is not None and comp.type.art is not None:
            x0, y0, x1, y1 = comp.type.art.bounds_at(placement)
            xs += [x0, x1]
            ys += [y0, y1]
        for p in placement.endpoints():
            xs.append(p.x)
            ys.append(p.y)
    if drawing is not None:
        for text in drawing.labels:
            bx0, by0, bx1, by1 = text.bounds()
            xs += [bx0, bx1]
            ys += [by0, by1]
        for bx0, by0, bx1, by1 in drawing.marks:
            xs += [bx0, bx1]
            ys += [by0, by1]
    if not xs:
        return 0.0, 0.0, 1.0, 1.0
    return min(xs), min(ys), max(xs), max(ys)
