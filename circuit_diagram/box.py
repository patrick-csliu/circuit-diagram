"""The network box: a rectangle standing for a circuit that is not drawn.

A one-port or two-port "network" in the book is a labelled box with wires
running up to its sides. It is not a component -- it has no netlist row and
joins no nets -- so, like a wire, it lives only in the placement::

    placement = {
        ...,
        'N': Box(left='(4,0)-(4,3)', right='(5.5,0)-(5.5,3)', label='N'),
    }

Each side given is one port: the segment between its two terminal points. The
box is sized from them -- it spans exactly between opposite ports, stands
``BOX_DEPTH`` off a lone one, and overhangs the terminals by ``BOX_MARGIN`` --
so a port one grid cell tall gives a box taller than a cell and narrower than
one.

Because nothing in the netlist says where a box goes, a figure with one has to
be placed in full, wires included.
"""
from __future__ import annotations

from dataclasses import dataclass, fields, replace
from typing import ClassVar

from .place import Placement, PlacementError, Point, parse_segment
from .style import BOX_DEPTH, BOX_MARGIN
from .text import check_color

SIDES = ("left", "right", "top", "bottom")


@dataclass(frozen=True)
class Box:
    """A labelled rectangle whose sides carry ports. See the module docstring.

    ``left``/``right`` ports are vertical segments, ``top``/``bottom`` ones
    horizontal: each runs between the port's two terminal points.

    Settings:

        left: the two ends of the port on the left, '(4,0)-(4,3)'
        right: the same on the right
        top: the same on top, '(4,0)-(7,0)'
        bottom: the same at the bottom
        label: LaTeX, or a tuple with one entry per line
        style: a TextStyle for the label
        fill: the colour inside; None is white
        depth: how deep the box is behind a port with none opposite
    """

    left: str | None = None
    right: str | None = None
    top: str | None = None
    bottom: str | None = None
    label: str | tuple[str, ...] | None = None
    style: object = None
    #: Fill colour; ``None`` is white. The book fills its boxes a flat grey --
    #: ``style.BOX_GREY``.
    fill: str | None = None
    #: How far a one-port box stands off its port, in place of ``BOX_DEPTH``.
    depth: float | None = None

    #: The fields that hold points, which may name a pin (``pinref``).
    POINTS: ClassVar[tuple[str, ...]] = SIDES

    def __post_init__(self) -> None:
        check_color(self.fill, "box fill")

    def ports(self, name: str = "box") -> dict[str, tuple[Point, Point]]:
        """Each port's two terminals, by side, checked for orientation."""
        out = {}
        for side in SIDES:
            text = getattr(self, side)
            if text is None:
                continue
            a, b = parse_segment(text, f"{name}.{side}")
            upright = abs(a.x - b.x) < 1e-9
            flat = abs(a.y - b.y) < 1e-9
            if side in ("left", "right") and not upright:
                raise PlacementError(
                    f"{name}: a {side} port runs up and down, so its two "
                    f"terminals share an x -- got {text!r}")
            if side in ("top", "bottom") and not flat:
                raise PlacementError(
                    f"{name}: a {side} port runs across, so its two terminals "
                    f"share a y -- got {text!r}")
            out[side] = (a, b)
        if not out:
            raise PlacementError(
                f"{name}: a box needs at least one port -- give left, right, "
                f"top or bottom")
        return out

    def terminals(self, name: str = "box") -> list[tuple[str, Point]]:
        return [(side, p) for side, pair in self.ports(name).items()
                for p in pair]

    def rect(self, name: str = "box") -> tuple[float, float, float, float]:
        """``(x0, y0, x1, y1)`` of the box, from its ports."""
        ports = self.ports(name)
        depth = BOX_DEPTH if self.depth is None else self.depth
        x0, x1 = _span(ports, "left", "right", 0, depth)
        y0, y1 = _span(ports, "top", "bottom", 1, depth)
        if x1 - x0 <= 1e-9 or y1 - y0 <= 1e-9:
            raise PlacementError(
                f"{name}: its ports leave the box no width or height -- a "
                f"left port must sit left of a right one, a top above a bottom")
        return x0, y0, x1, y1

    def scaled(self, factor: float) -> "Box":
        """The same box with every port coordinate multiplied by ``factor``."""
        changes = {}
        for side in SIDES:
            text = getattr(self, side)
            if text is not None:
                a, b = parse_segment(text, side)
                # repr, not six figures: the wires that end here are not
                # rounded, and would miss it.
                changes[side] = (f"({a.x * factor!r},{a.y * factor!r})-"
                                 f"({b.x * factor!r},{b.y * factor!r})")
        return replace(self, **changes)

    def as_dict(self) -> dict:
        """The fields that are set, for a schematic file."""
        out = {}
        for f in fields(self):
            value = getattr(self, f.name)
            if value is None:
                continue
            if f.name == "style":
                value = value.as_dict()
            elif isinstance(value, tuple):
                value = list(value)
            out[f.name] = value
        return out


def _span(ports, low: str, high: str, axis: int,
          depth: float) -> tuple[float, float]:
    """One axis of the box: between opposite ports, off a lone one, or around
    the ports on the other axis."""
    coord = (lambda p: p.x) if axis == 0 else (lambda p: p.y)
    lo = coord(ports[low][0]) if low in ports else None
    hi = coord(ports[high][0]) if high in ports else None
    if lo is not None and hi is not None:
        return lo, hi
    if lo is not None:
        return lo, lo + depth
    if hi is not None:
        return hi - depth, hi
    # Neither side on this axis: wrap the terminals of the other axis's ports.
    along = [coord(p) for pair in ports.values() for p in pair]
    return min(along) - BOX_MARGIN, max(along) + BOX_MARGIN


def split(entries) -> tuple[dict, dict[str, Box]]:
    """Separate the boxes from the segments of a placement mapping."""
    if not entries:
        return entries, {}
    boxes = {name: value for name, value in entries.items()
             if isinstance(value, Box)}
    if not boxes:
        return entries, {}
    rest = {name: value for name, value in entries.items()
            if name not in boxes}
    for name, box in boxes.items():
        box.rect(name)                                  # fail early, by name
    return rest, boxes


def unattached(boxes: dict[str, Box],
               placements: dict[str, Placement]) -> list[str]:
    """One message per box terminal that nothing in the placement reaches."""
    ends = {p.key() for pl in placements.values() for p in pl.endpoints()}
    out = []
    for name, box in boxes.items():
        for side, point in box.terminals(name):
            if point.key() not in ends:
                out.append(f"box {name!r}'s {side} port terminal at {point} "
                           f"has no wire or component ending on it")
    return out
