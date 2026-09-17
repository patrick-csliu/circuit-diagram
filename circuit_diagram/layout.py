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

from . import corners, symbols
from .model import Circuit, Component
from .place import EPS, Placement, Point, is_wire
from .style import (BLACK, BODY_LENGTH, BOX_TEXT_PAD, CORNER_RADIUS,
                    LABEL_GAP, LABEL_SIZE, STROKE)
from .symbols import Primitive, across_half, lead_stop
from .text import typeset

#: Which way a label sits relative to its component, in figure coordinates.
SIDES = ("left", "right", "above", "below")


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


def default_side(placement: Placement) -> str:
    """Where a label sits when the caller does not say.

    Vertical components take a label beside them, horizontal ones above -- which
    is what the book does wherever nothing else is competing for the space.
    """
    dx, dy = placement.end - placement.start
    return "right" if abs(dy) >= abs(dx) else "above"


def box_text_size(width: float, height: float, angle: float,
                  size: float = LABEL_SIZE) -> float:
    """The em size at which text measuring ``width`` x ``height`` at ``size``
    fits inside a ``square`` box turned by ``angle`` radians.

    The box never grows, so the text shrinks instead -- and never grows past
    ``size``. Text stays upright while the box turns with its component, so what
    has to fit is an upright rectangle inside a rotated square. In the square's
    own frame that rectangle measures ``w|cos| + h|sin|`` by ``w|sin| + h|cos|``,
    and both must be within the inner side. One rule then covers 0 and 90
    degrees, where the room is the whole inner square, and a 45-degree box,
    where it is less.
    """
    side = BODY_LENGTH - STROKE - 2.0 * BOX_TEXT_PAD
    c, s = abs(math.cos(angle)), abs(math.sin(angle))
    along = width * c + height * s
    across = width * s + height * c
    need = max(along, across)
    return size if need <= side else size * side / need


def place_inside(comp: Component, placement: Placement,
                 size: float = LABEL_SIZE) -> PlacedText | None:
    """Typeset a ``square``'s label upright and centred inside the box.

    A box's label is its content -- a transfer function, a block name -- so it
    goes in the box rather than beside it, and ``label_sides`` does not apply.
    """
    label = typeset(comp.label, size)
    if label.empty:
        return None
    fitted = box_text_size(label.width, label.height, placement.angle, size)
    if fitted != size:
        label = typeset(comp.label, fitted)
    cx = (placement.start.x + placement.end.x) / 2.0
    cy = (placement.start.y + placement.end.y) / 2.0
    x = cx - label.x0 - label.width / 2.0
    y = cy - label.y0 - label.height / 2.0
    return PlacedText(comp.name, label.d, x, y,
                      bx=x + label.x0, by=y + label.y0,
                      bw=label.width, bh=label.height)


def place_label(comp: Component, placement: Placement, side: str,
                size: float = LABEL_SIZE,
                gap: float = LABEL_GAP) -> PlacedText | None:
    """Typeset a component's label and position it clear of the symbol."""
    label = typeset(comp.label, size)
    if label.empty:
        return None
    if side not in SIDES:
        raise ValueError(
            f"{comp.name}: label side {side!r} must be one of {', '.join(SIDES)}")

    cx = (placement.start.x + placement.end.x) / 2.0
    cy = (placement.start.y + placement.end.y) / 2.0
    clear = across_half(comp) + gap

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

    return PlacedText(comp.name, label.d, x, y,
                      bx=x + label.x0, by=y + label.y0,
                      bw=label.width, bh=label.height)


def _add_annotations(drawing: Drawing, annotations,
                     placements: dict[str, Placement]) -> None:
    """Position each annotation against the component it names."""
    from .annotate import Voltage, glyphs, marks

    for ann in annotations:
        if not isinstance(ann, Voltage):
            raise TypeError(f"unsupported annotation {type(ann).__name__}")
        placement = placements.get(ann.component)
        if placement is None:
            raise KeyError(
                f"annotation names {ann.component!r}, which has no placement")

        plus, minus, at = marks(placement, ann.side)
        drawing.overlay.extend(glyphs(plus, minus))

        label = typeset(ann.label, LABEL_SIZE)
        if not label.empty:
            x = at[0] - label.x0 - label.width / 2.0
            y = at[1] - label.y0 - label.height / 2.0
            drawing.labels.append(PlacedText(
                f"{ann.component}-v", label.d, x, y,
                bx=x + label.x0, by=y + label.y0,
                bw=label.width, bh=label.height))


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


def build(circuit: Circuit, placements: dict[str, Placement],
          label_sides: dict[str, str] | None = None,
          annotations=(), corner_radius: float = CORNER_RADIUS) -> Drawing:
    """Turn a validated placement into positioned primitives.

    ``label_sides`` overrides where individual labels sit; anything unnamed
    falls back to :func:`default_side`. ``annotations`` are anchored by
    component name.

    ``corner_radius`` is **not a caller's choice** -- corner rounding is part
    of the art and ``style.CORNER_RADIUS`` is its one correct value. The
    parameter survives only as a test seam, so ``tests/test_corners.py`` can
    exercise the fillet math at radii a real figure never uses. Nothing
    user-facing passes it, and there is no "off".
    """
    label_sides = label_sides or {}
    drawing = Drawing()

    junctions = junction_points(circuit, placements)
    trims, arcs = corners.compute(circuit, placements, junctions, corner_radius)
    drawing.corners.extend(arcs)

    # Bare wires are collected separately and emitted first, so that every
    # component body paints over every wire -- the item-local `under` sort
    # cannot reach across items, and a wire ending on, say, a port's hollow
    # terminal would otherwise draw across it.
    wires: list[Placed] = []
    bodies: list[Placed] = []

    for name, placement, wire in _segments(circuit, placements):
        comp = circuit.components.get(name)
        if wire:
            prims = symbols.BUILDERS["wire"](None, placement.length)
        else:
            builder = symbols.BUILDERS.get(comp.type.name)
            if builder is None:
                drawing.skipped.append(f"{name} ({comp.type.name})")
                continue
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
            if comp.type.name == "square":
                text = place_inside(comp, placement)
            else:
                side = label_sides.get(name, default_side(placement))
                text = place_label(comp, placement, side)
            if text is not None:
                drawing.labels.append(text)

    drawing.items = wires + bodies

    # Relations have no placement, so the loop above never sees them. Report
    # them rather than letting them vanish from the drawing unremarked.
    for rel in circuit.relations:
        drawing.skipped.append(f"{rel.name} ({rel.type.name})")

    # A port's hollow terminal already marks the node, and a filled dot painted
    # on top of it would hide the port entirely -- so no dot is drawn there.
    # The point still counts as a junction for corner rounding above.
    terminals = {pt.key() for name, pl in placements.items()
                 if name in circuit.components
                 and circuit.components[name].type.name == "port"
                 for pt in pl.endpoints()}
    for p in junctions:
        if p.key() not in terminals:
            drawing.dots.append(symbols.node_dot(p.x, p.y))

    _add_annotations(drawing, annotations, placements)
    return drawing


def bounds(circuit: Circuit, placements: dict[str, Placement],
           drawing: Drawing | None = None
           ) -> tuple[float, float, float, float]:
    """Bounding box of the figure, before margin.

    Labels are included when a drawing is supplied: they sit outside the
    components they belong to, so sizing the page from endpoints alone clips
    them.
    """
    xs, ys = [], []
    for placement in placements.values():
        for p in placement.endpoints():
            xs.append(p.x)
            ys.append(p.y)
    if drawing is not None:
        for text in drawing.labels:
            bx0, by0, bx1, by1 = text.bounds()
            xs += [bx0, bx1]
            ys += [by0, by1]
    if not xs:
        return 0.0, 0.0, 1.0, 1.0
    return min(xs), min(ys), max(xs), max(ys)
