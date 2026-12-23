"""A debug view of a placement: what you wrote, not what it draws.

``render.py`` shows the finished art, which is exactly the wrong thing when the
geometry is wrong -- a mis-typed coordinate or a missing wire shows up as a
validation message and nothing else. This draws the placement itself: every
segment labelled with the component it belongs to, every endpoint marked, the
grid visible so ``(3,0)-(3,3)`` can be read straight off the picture.

It **never validates and never raises**. A placement that ``check()`` rejects is
precisely the one worth looking at, so anything :func:`validate.problems`
reports is drawn on top and captioned rather than thrown.

Labels here are plain SVG ``<text>`` in a system font, unlike the figures, which
typeset their labels to outlines so they carry no font dependency. This is a
developer tool that is read on the machine that made it, so the tradeoff runs
the other way.
"""
from __future__ import annotations

from xml.sax.saxutils import escape

from .model import Circuit
from .place import Placement, is_wire

#: Output pixels per grid unit.
SCALE = 64.0
#: Blank space around the figure, in grid units.
MARGIN = 1.2

WIRE = "#8899aa"
COMPONENT = "#111111"
GRID = "#e4e8ec"
AXIS = "#b8c0c8"
NET = "#2f7f4f"
BAD = "#d12938"


def _fmt(v: float) -> str:
    return f"{v:g}"


def _bounds(placements: dict[str, Placement]) -> tuple[float, float, float, float]:
    xs, ys = [], []
    for p in placements.values():
        for pt in p.endpoints():
            xs.append(pt.x)
            ys.append(pt.y)
    if not xs:
        return 0.0, 0.0, 1.0, 1.0
    return min(xs), min(ys), max(xs), max(ys)


def _marked(name: str, placement: Placement):
    """The points a placement entry connects at: its two ends, or the pins of
    a part placed by an object, whose segment only says where its art goes."""
    if placement.spec is None:
        return placement.endpoints()
    return tuple(placement.spec.pins(name).values())


def _ends(placements: dict[str, Placement]) -> dict[tuple[int, int], int]:
    """How many drawn segment-ends meet at each point.

    A segment passing *through* a point contributes two, matching
    ``layout.junction_points``: a branch landing on a rail's interior is a
    T-junction and connects, so it must not read as a loose end.
    """
    from .validate import _interior

    counts: dict[tuple[int, int], int] = {}
    points = []
    for name, p in placements.items():
        for pt in _marked(name, p):
            counts[pt.key()] = counts.get(pt.key(), 0) + 1
            points.append(pt)
    for p in placements.values():
        for pt in points:
            if _interior(pt, p.start, p.end):
                counts[pt.key()] = counts.get(pt.key(), 0) + 2
    return counts


def _net_at(circuit: Circuit, name: str,
            placement: Placement) -> dict[tuple[int, int], str]:
    """Which net each endpoint of a placed component carries."""
    from .place import pin_points

    comp = circuit.components.get(name)
    if comp is None:
        return {}
    out: dict[tuple[int, int], str] = {}
    for pin, point in pin_points(comp, placement).items():
        try:
            out[point.key()] = comp.net_of(pin)
        except KeyError:
            pass
    return out


def sketch(circuit: Circuit, placements: dict[str, Placement],
           title: str | None = None, scale: float = SCALE,
           boxes: dict | None = None) -> str:
    """An SVG showing what ``placements`` says, with its problems marked.

    Never raises: a placement worth sketching is usually one that does not
    validate. Network ``boxes`` are outlined and named.
    """
    rects = {}
    for name, box in (boxes or {}).items():
        try:
            rects[name] = box.rect(name)
        except Exception:                           # never let the view fail
            continue
    x0, y0, x1, y1 = _bounds(placements)
    for bx0, by0, bx1, by1 in rects.values():
        x0, y0 = min(x0, bx0), min(y0, by0)
        x1, y1 = max(x1, bx1), max(y1, by1)
    x0, y0 = x0 - MARGIN, y0 - MARGIN
    x1, y1 = x1 + MARGIN, y1 + MARGIN

    from .validate import Issue, problems
    try:
        issues = problems(circuit, placements, boxes)
    except Exception as exc:                       # never let the view fail
        issues = [Issue("error", f"{type(exc).__name__}: {exc}")]

    w = (x1 - x0) * scale
    h = (y1 - y0) * scale + (28 + 18 * len(issues) if issues else 0)
    if issues:
        # Monospace at 13px is about 7.8px per character; widen rather than
        # clip, since the message is the point.
        w = max(w, 20 + 7.8 * max(len(f"[{i.kind}] {i}") for i in issues))

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{_fmt(w)}" '
           f'height="{_fmt(h)}" viewBox="0 0 {_fmt(w)} {_fmt(h)}">',
           f'<rect width="{_fmt(w)}" height="{_fmt(h)}" fill="#ffffff"/>',
           f'<g transform="scale({_fmt(scale)}) '
           f'translate({_fmt(-x0)},{_fmt(-y0)})">']
    if title:
        out.insert(1, f"<title>{escape(title)}</title>")

    out += _grid(x0, y0, x1, y1, scale)
    for name, (bx0, by0, bx1, by1) in rects.items():
        out.append(f'<rect x="{_fmt(bx0)}" y="{_fmt(by0)}" '
                   f'width="{_fmt(bx1 - bx0)}" height="{_fmt(by1 - by0)}" '
                   f'fill="none" stroke="#888888" '
                   f'stroke-dasharray="{_fmt(4 / scale)}" '
                   f'stroke-width="{_fmt(1.5 / scale)}"/>')
        out.append(f'<text x="{_fmt((bx0 + bx1) / 2)}" '
                   f'y="{_fmt((by0 + by1) / 2)}" font-size="{_fmt(12 / scale)}" '
                   f'text-anchor="middle" fill="#888888">{escape(name)}</text>')
    out += _segments(circuit, placements, scale)
    out += _endpoints(circuit, placements, scale)
    out.append("</g>")
    out += _caption(issues, (y1 - y0) * scale)
    out.append("</svg>")
    return "\n".join(out)


def write_sketch(path, circuit: Circuit, placements: dict[str, Placement],
                 **kw) -> None:
    """Write :func:`sketch` to ``path``."""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(sketch(circuit, placements, **kw))


# --- the pieces -------------------------------------------------------------

def _grid(x0: float, y0: float, x1: float, y1: float,
          scale: float) -> list[str]:
    """Integer gridlines, with the axes picked out and numbered."""
    import math
    out = [f'<g stroke="{GRID}" stroke-width="{_fmt(1.0 / scale)}">']
    for x in range(math.ceil(x0), math.floor(x1) + 1):
        out.append(f'<line x1="{x}" y1="{_fmt(y0)}" x2="{x}" y2="{_fmt(y1)}"/>')
    for y in range(math.ceil(y0), math.floor(y1) + 1):
        out.append(f'<line x1="{_fmt(x0)}" y1="{y}" x2="{_fmt(x1)}" y2="{y}"/>')
    out.append("</g>")

    out.append(f'<g stroke="{AXIS}" stroke-width="{_fmt(1.6 / scale)}">')
    if x0 <= 0 <= x1:
        out.append(f'<line x1="0" y1="{_fmt(y0)}" x2="0" y2="{_fmt(y1)}"/>')
    if y0 <= 0 <= y1:
        out.append(f'<line x1="{_fmt(x0)}" y1="0" x2="{_fmt(x1)}" y2="0"/>')
    out.append("</g>")

    size = _fmt(11.0 / scale)
    out.append(f'<g fill="{AXIS}" font-family="monospace" font-size="{size}">')
    for x in range(math.ceil(x0), math.floor(x1) + 1):
        out.append(f'<text x="{x}" y="{_fmt(y0 + 0.34)}" '
                   f'text-anchor="middle">{x}</text>')
    for y in range(math.ceil(y0), math.floor(y1) + 1):
        out.append(f'<text x="{_fmt(x0 + 0.14)}" y="{_fmt(y + 0.06)}" '
                   f'>{y}</text>')
    out.append("</g>")
    return out


def _segments(circuit: Circuit, placements: dict[str, Placement],
              scale: float) -> list[str]:
    """One line per placement entry, named at its midpoint."""
    out: list[str] = []
    size = 15.0 / scale
    for name, p in sorted(placements.items()):
        wire = is_wire(name, circuit) or p.virtual
        color = WIRE if wire else COMPONENT
        width = 2.0 / scale if wire else 3.0 / scale
        out.append(f'<line x1="{_fmt(p.start.x)}" y1="{_fmt(p.start.y)}" '
                   f'x2="{_fmt(p.end.x)}" y2="{_fmt(p.end.y)}" '
                   f'stroke="{color}" stroke-width="{_fmt(width)}" '
                   f'stroke-linecap="round"/>')

        # Name at the midpoint, nudged off the line so it stays readable.
        mx = (p.start.x + p.end.x) / 2.0
        my = (p.start.y + p.end.y) / 2.0
        dx, dy = p.end - p.start
        vertical = abs(dy) >= abs(dx)
        tx, ty = (mx + 0.16, my) if vertical else (mx, my - 0.16)
        anchor = "start" if vertical else "middle"
        out.append(f'<text x="{_fmt(tx)}" y="{_fmt(ty)}" fill="{color}" '
                   f'font-family="monospace" font-size="{_fmt(size)}" '
                   f'text-anchor="{anchor}">{escape(name)}</text>')
    return out


def _endpoints(circuit: Circuit, placements: dict[str, Placement],
               scale: float) -> list[str]:
    """Mark every endpoint, name the net there, and ring the loose ones.

    A point carrying one segment end is loose -- nothing else reaches it. That
    is usually the missing wire, so it is worth seeing rather than reading
    about.
    """
    from .place import pin_points

    counts = _ends(placements)
    nets: dict[tuple[int, int], str] = {}
    points: dict[tuple[int, int], tuple[float, float]] = {}
    #: Points that terminate in the air on purpose: a ground stub's far end and
    #: a port's open terminals. Ringing those red would cry wolf on a drawing
    #: that is perfectly correct.
    by_design: set[tuple[int, int]] = set()
    for name, p in placements.items():
        nets.update(_net_at(circuit, name, p))
        comp = circuit.components.get(name)
        if p.spec is not None and comp is not None:
            # Only the pins the netlist connects are there to be wired, and a
            # net with a single pin has nothing to reach it.
            for pin, pt in pin_points(comp, p).items():
                points[pt.key()] = (pt.x, pt.y)
                if circuit.nets[comp.net_of(pin)].degree == 1:
                    by_design.add(pt.key())
            continue
        for pt in p.endpoints():
            points[pt.key()] = (pt.x, pt.y)
            if comp is not None and (comp.type.open_terminal
                                     or comp.type.name == "gnd"):
                by_design.add(pt.key())

    out: list[str] = []
    size = 13.0 / scale
    for key, (x, y) in sorted(points.items()):
        n = counts[key]
        loose = n == 1 and key not in by_design
        r = 5.0 / scale
        color = BAD if loose else COMPONENT
        out.append(f'<circle cx="{_fmt(x)}" cy="{_fmt(y)}" r="{_fmt(r)}" '
                   f'fill="{color}"/>')
        if loose:
            out.append(f'<circle cx="{_fmt(x)}" cy="{_fmt(y)}" '
                       f'r="{_fmt(3.2 * r)}" fill="none" stroke="{BAD}" '
                       f'stroke-width="{_fmt(1.6 / scale)}"/>')
        elif n >= 3:
            out.append(f'<circle cx="{_fmt(x)}" cy="{_fmt(y)}" '
                       f'r="{_fmt(2.0 * r)}" fill="none" stroke="{COMPONENT}" '
                       f'stroke-width="{_fmt(1.4 / scale)}"/>')
        net = nets.get(key)
        if net is not None:
            out.append(f'<text x="{_fmt(x - 0.12)}" y="{_fmt(y - 0.14)}" '
                       f'fill="{NET}" font-family="monospace" '
                       f'font-size="{_fmt(size)}" text-anchor="end">'
                       f'{escape(net)}</text>')
    return out


def _caption(issues, figure_h: float) -> list[str]:
    """List what validation found, in output pixels under the figure."""
    if not issues:
        return []
    out = [f'<g font-family="monospace" font-size="13" fill="{BAD}">']
    for i, issue in enumerate(issues):
        y = figure_h + 20 + i * 18
        kind = escape(str(getattr(issue, "kind", "?")))
        out.append(f'<text x="10" y="{_fmt(y)}">[{kind}] '
                   f'{escape(str(issue))}</text>')
    out.append("</g>")
    return out
