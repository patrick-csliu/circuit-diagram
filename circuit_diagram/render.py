"""Emit SVG.

Everything upstream works in grid units; the single ``scale`` on the root group
is the only place output size is decided.
"""
from __future__ import annotations

import math
import re
from xml.sax.saxutils import escape as _escape

from .crossings import stopped
from .layout import Drawing, bounds, build
from .look import OF_THE_LOOK, Paint
from .model import Circuit
from .place import Placement
from .style import GRID, GRID_NUMBER, GRID_NUMBER_SIZE, PAPER, SCALE
from .symbols import Circle, Path, Primitive
from .text import LabelWarning, typeset
from .validate import check

#: Blank space around the circuit, in grid units.
MARGIN = 0.9

#: What a coordinate grid adds to the left and the top, for its numbers.
GRID_STRIP = 0.5


#: At most this many grid lines each way; a bigger figure has them further apart.
GRID_LINES = 200


def _fmt(v: float) -> str:
    return f"{v:g}"


def escape(text) -> str:
    """Text for an SVG document, inside a tag or between two of them."""
    return _escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", "",
                          str(text)),
                   {'"': "&quot;"})


def grid_step(count: float, least: int = 1) -> int:
    """How many units apart ``count`` units of grid are ruled: 1, 2, 5, 10 ...,
    the first that is ``least`` or more and makes few enough lines."""
    step = 1
    while step < least or count / step > GRID_LINES:
        step = step * 5 // 2 if str(step)[0] == "2" else step * 2
    return step


def _primitive(p: Primitive, paint: Paint) -> str:
    # Filled in the colour of its outline it is ink; otherwise it has an inside.
    fill = paint.ink(p.fill) if p.fill == p.stroke else paint.area(p.fill)
    if isinstance(p, Path):
        return (
            f'<path d="{p.d}" fill="{escape(fill)}" '
            f'stroke="{escape(paint.ink(p.stroke))}" '
            f'stroke-width="{_fmt(p.width)}" stroke-linejoin="{p.linejoin}" '
            f'stroke-linecap="{p.linecap}"/>'
        )
    if isinstance(p, Circle):
        return (
            f'<circle cx="{_fmt(p.cx)}" cy="{_fmt(p.cy)}" r="{_fmt(p.r)}" '
            f'fill="{escape(fill)}" stroke="{escape(paint.ink(p.stroke))}" '
            f'stroke-width="{_fmt(p.width)}"/>'
        )
    raise TypeError(f"cannot render {type(p).__name__}")


def _grid(x0: float, y0: float, x1: float, y1: float,
          per_unit: float, paint: Paint) -> list[str]:
    """Every whole placement coordinate as a line, numbered along the top and
    the left. The numbers are outlines, like every other label, so the figure
    still needs no font."""
    left, top = x0 + GRID_STRIP, y0 + GRID_STRIP
    # Numbered every 1, 2, 5 ... units, whichever leaves them room.
    apart = grid_step(max(x1 - x0, y1 - y0) * per_unit)
    step = grid_step(0, max(apart, math.ceil(0.42 * per_unit)))

    def ticks(lo: float, hi: float) -> range:
        return range(math.ceil((lo * per_unit - 1e-9) / apart) * apart,
                     math.floor(hi * per_unit + 1e-9) + 1, apart)

    lines, numbers = [], []

    def number(value: int, x: float, y: float) -> None:
        """``value`` set with its middle at ``(x, y)``."""
        if value % step:
            return
        text = typeset(rf"\mathrm{{{value}}}", GRID_NUMBER_SIZE)
        if x + text.width / 2 > x1 or y + text.height / 2 > y1:
            return                              # it would run off the page
        numbers.append(
            f'<path transform="translate({_fmt(x - text.x0 - text.width / 2)},'
            f'{_fmt(y - text.y0 - text.height / 2)})" d="{text.d}" '
            f'fill="{paint.ink(GRID_NUMBER)}"/>')

    for i in ticks(left, x1):
        x = i / per_unit
        lines.append(f"M {_fmt(x)},{_fmt(top)} V {_fmt(y1)}")
        number(i, x, y0 + GRID_STRIP / 2)
    for i in ticks(top, y1):
        y = i / per_unit
        lines.append(f"M {_fmt(left)},{_fmt(y)} H {_fmt(x1)}")
        number(i, x0 + GRID_STRIP / 2, y)
    return ['<g id="grid">',
            f'<path d="{" ".join(lines)}" fill="none" stroke="{paint.area(GRID)}" '
            f'stroke-width="0.02"/>', *numbers, "</g>"]


def page(circuit: Circuit, placements: dict[str, Placement], drawing: Drawing,
         grid=None) -> tuple[float, float, float, float]:
    """The corners of the sheet a drawing takes, its margin with it."""
    x0, y0, x1, y1 = bounds(circuit, placements, drawing)
    edge = MARGIN + (GRID_STRIP if grid else 0.0)
    return x0 - edge, y0 - edge, x1 + MARGIN, y1 + MARGIN


def _rings(items) -> list[tuple[float, float, float]]:
    """The middle and the radius of every hollow ring, on the figure."""
    found = []
    for item in items:
        c = math.cos(math.radians(item.angle))
        s = math.sin(math.radians(item.angle))
        found += [(item.cx + c * p.cx - s * p.cy, item.cy + s * p.cx + c * p.cy, p.r)
                  for p in item.primitives
                  if isinstance(p, Circle) and p.fill == PAPER]
    return found


def to_svg(circuit: Circuit, placements: dict[str, Placement],
           scale: float = SCALE, title: str | None = None,
           validate: bool = True, background: str | None = OF_THE_LOOK,
           labels: dict | None = None,
           annotations=(), grid: float | None = None,
           sheet: tuple[float, float, float, float] | None = None,
           look: str = "color", **dress) -> str:
    """Render a placed circuit to an SVG document.

    ``look`` is laid over the art's own colours (:mod:`.look`), and brings its
    page with it: white, or dark grey. ``background`` is another colour for the
    page, or ``None`` for a transparent document.

    Corner rounding is not a parameter: it is art, always on, at
    ``style.CORNER_RADIUS``. See ``layout.build``.

    ``grid`` draws the coordinate grid behind the figure. It is how many
    placement units make one unit of the drawing -- the ``component_scale`` the
    placement was shrunk by -- so the numbers are the ones that were written.

    ``sheet`` is the corners of the page, for one larger than the figure takes
    (:func:`page`).

    ``dress`` is passed on to ``layout.build``: ``text``, ``boxes`` and
    ``crossing``.
    """
    paint = Paint(look, background)
    if validate:
        check(circuit, placements, dress.get("boxes"))

    drawing: Drawing = build(circuit, placements, labels, annotations,
                             **dress)
    if drawing.crowded:
        import warnings
        for label in drawing.crowded:
            warnings.warn(label.message, LabelWarning, stacklevel=4)
    items = drawing.items
    if paint.page is None:
        items = stopped(items, _rings(items))
    x0, y0, x1, y1 = sheet or page(circuit, placements, drawing, grid)
    w, h = (x1 - x0) * scale, (y1 - y0) * scale

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{_fmt(w)}" '
        f'height="{_fmt(h)}" viewBox="0 0 {_fmt(w)} {_fmt(h)}">'
    ]
    if title:
        out.append(f"<title>{escape(title)}</title>")
    if paint.page:
        out.append(
            f'<rect width="{_fmt(w)}" height="{_fmt(h)}" fill="{escape(paint.page)}"/>')
    out.append(
        f'<g transform="scale({_fmt(scale)}) '
        f'translate({_fmt(-x0)},{_fmt(-y0)})">'
    )

    if grid:
        out += _grid(x0, y0, x1, y1, grid, paint)

    # Corner fillets first. They sit at bends, where nothing else is drawn, so
    # the order is not load-bearing -- but under is the safe side, and the
    # shortened stubs these arcs join are ordered inside their own item.
    if drawing.corners:
        out.append('<g id="corners">')
        out.extend(_primitive(p, paint) for p in drawing.corners)
        out.append("</g>")

    # Two layers, not one pass per component. Every wire and every lead
    # (under=True) is painted before any component body, so a body always sits
    # over whatever wire ends on it -- including a wire or lead belonging to a
    # *different* component painted later. Ordering only inside each component
    # missed that: a port has no leads of its own, its terminals sit exactly
    # where other components' leads end, and those leads painted over it.
    # Primitive order within each layer is item.primitives' own, which
    # corner-rounding and several tests rely on positionally.
    for layer, suffix in ((True, "-leads"), (False, "")):
        for item in items:
            prims = [p for p in item.primitives if p.under == layer]
            if not prims:
                continue
            # A bare wire is all wiring, so it keeps its own name; a
            # component's body keeps the plain id and its leads get a suffix.
            has_body = any(not p.under for p in item.primitives)
            name = item.name + (suffix if has_body else "")
            out.append(
                f'<g id="{escape(name)}" transform="translate('
                f'{_fmt(item.cx)},{_fmt(item.cy)}) rotate({_fmt(item.angle)})">'
            )
            out.extend(_primitive(p, paint) for p in prims)
            out.append("</g>")

    if drawing.dots:
        out.append('<g id="junctions">')
        out.extend(_primitive(d, paint) for d in drawing.dots)
        out.append("</g>")

    if drawing.overlay:
        out.append('<g id="annotations">')
        out.extend(_primitive(p, paint) for p in drawing.overlay)
        out.append("</g>")

    for text in drawing.labels:
        out.append(
            f'<g id="label-{escape(text.name)}" transform="translate('
            f'{_fmt(text.x)},{_fmt(text.y)})">'
            f'<path d="{text.d}" fill="{escape(paint.ink(text.color))}" stroke="none"/></g>'
        )

    out.append("</g></svg>")
    return "\n".join(out)
