"""The layout view of a placement: what you wrote, not what it draws.

``render.py`` shows the finished art, which is exactly the wrong thing when the
geometry is wrong -- a mis-typed coordinate or a missing wire shows up as a
validation message and nothing else. This draws the placement itself, on a
numbered grid: every wire by name, every component as a plain box with its pins
on it, every net tagged. A box and not the symbol, because what is being read
here is where the pins and the wires are.

* A wire you wrote is drawn strong and named in dark blue; one that was worked
  out for you -- an op-amp's own leads, a wire filled in -- is paler.
* A net has one tag for each connected piece it is drawn in, so a net tagged
  twice is a net in two pieces.
* A red ring is a loose end: something ends there that should meet something.
* Hovering over a point gives its coordinates.

It **never validates and never raises**. A placement that ``check()`` rejects is
precisely the one worth looking at, so anything :func:`validate.problems`
reports is captioned underneath rather than thrown.

Text here is plain SVG ``<text>`` in a system font, unlike the figures, which
typeset their labels to outlines so they carry no font dependency. This is a
working view, read on the machine that made it.
"""
from __future__ import annotations

import math
import textwrap

from .model import Circuit
from .part import UNIT
from .place import Placement, Point, is_wire, pin_points
from .render import escape, grid_step
from .style import GRID, GRID_NUMBER, OPAMP_SIZE, SWITCH_LIFT

#: Output pixels per grid unit.
SCALE = 64.0
#: Least blank space around the figure, in grid units.
MARGIN = 0.6
#: The strip outside the grid that holds its numbers, in pixels.
STRIP = 30.0

WIRE = "#1d5fa8"
GENERATED = "#93b3d3"
GENERATED_TEXT = "#6f8296"
COMPONENT = "#1f2933"
FILL = "#f3f0e6"
PIN_TEXT = "#8a6d1f"
NET = "#1c6b3c"
NET_FILL = "#dff2e5"
BAD = "#d12938"

FONT = "ui-monospace,Consolas,Menlo,monospace"
#: Width of a monospace character, in ems.
_EM = 0.6

Rect = tuple[float, float, float, float]


def _fmt(v: float) -> str:
    return f"{v:.6g}"


def _text(x: float, y: float, text: str, size: float, color: str,
          anchor: str = "middle", bold: bool = False) -> str:
    """Text centred on ``y``, with a white halo so a line behind it does not
    run through the letters."""
    weight = ' font-weight="600"' if bold else ""
    return (f'<text x="{_fmt(x)}" y="{_fmt(y + 0.35 * size)}" fill="{color}" '
            f'font-size="{_fmt(size)}" text-anchor="{anchor}"{weight} '
            f'stroke="#ffffff" stroke-width="3" stroke-linejoin="round" '
            f'paint-order="stroke">{escape(text)}</text>')


def _line(a, b, color: str, width: float, dash: str = "") -> str:
    dash = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{_fmt(a[0])}" y1="{_fmt(a[1])}" x2="{_fmt(b[0])}" '
            f'y2="{_fmt(b[1])}" stroke="{color}" stroke-width="{_fmt(width)}" '
            f'stroke-linecap="round"{dash}/>')


# --- what is on the drawing -------------------------------------------------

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
        if p.spec is not None:
            continue
        for pt in points:
            if _interior(pt, p.start, p.end):
                counts[pt.key()] = counts.get(pt.key(), 0) + 2
    return counts


def _ends_by_design(circuit: Circuit, placements, boxes) -> set[tuple[int, int]]:
    """Points that end in the air on purpose, so ringing them would cry wolf:
    a ground stub's far end, an open terminal, a network box's terminal, and
    anywhere on a net with a single pin -- a supply run out to its name -- which has nothing to meet."""
    out: set[tuple[int, int]] = set()
    for name, box in boxes.items():
        out |= {pt.key() for _side, pt in box.terminals(name)}
    for name, p in placements.items():
        comp = circuit.components.get(name)
        if comp is not None and (comp.type.open_terminal
                                 or comp.type.hang):
            out |= {pt.key() for pt in p.endpoints()}
    try:
        from .validate import _connectivity
        union, nets_at, _ = _connectivity(circuit, placements)
        for name, p in placements.items():
            for pt in _marked(name, p):
                nets = nets_at.get(union.find(union.add(pt)))
                if nets and all(circuit.nets[n].degree == 1 for n in nets):
                    out.add(pt.key())
    except Exception:                               # never let the view fail
        pass
    return out


class _Block:
    """A component's box, in grid units: its outline, and what to write on it.

    ``angle`` turns the outline for a component on a diagonal; its text stays
    upright.
    """

    def __init__(self, name: str, comp, placement: Placement) -> None:
        self.name = name
        self.placement = placement
        self.dashed = comp.type.open_terminal
        self.angle = 0.0
        self.pins: list[tuple[str, float, float]] = []      # name, x, y
        #: Name beside the box rather than in it, where the pins fill it.
        self.outside = False
        if placement.spec is not None:
            self._from_part(comp)
        else:
            self._from_segment(comp)

    def _from_segment(self, comp) -> None:
        p = self.placement
        dx, dy = p.end - p.start
        length = p.length
        ux, uy = (dx / length, dy / length) if length else (1.0, 0.0)
        text = len(self.name) * _EM * 15.0 / SCALE + 0.2
        level = abs(dy) < 1e-9
        upright = abs(dx) < 1e-9
        ground = len(comp.type.pins) == 1
        if ground:
            along = min(0.4, length * 0.7)
            at = length - along / 2.0
        else:
            along = min(max(0.9, 0.45 * length), 1.15, max(length - 0.3, 0.3))
            at = length / 2.0
        across = 0.5 if level else max(0.5, text)
        if level:
            along = max(along, min(text, length * 0.8))
        self.cx, self.cy = p.start.x + ux * at, p.start.y + uy * at
        self.w, self.h = (across, along) if upright else (along, across)
        if not (level or upright):
            self.w, self.h = along, 0.5
            self.angle = math.degrees(math.atan2(dy, dx))
        # Pin names inside the two ends, where there is room beside the name.
        reach = along / 2.0 - 0.12
        names = comp.connected_pins
        room = along - (text if level else 0.34) - (
            0.17 * max((len(n) for n in names), default=0) * (2 if level else 0))
        if not ground and room > (0.0 if level else 0.3) and len(names) == 2:
            for pin, side in zip(names, (-1, 1)):
                pull = (reach - 0.05 * (len(pin) - 1)) * side
                self.pins.append((pin, self.cx + ux * pull, self.cy + uy * pull))
        inner = along / 2.0
        a, b = p.start, p.end
        self.leads = [((a.x, a.y), (self.cx - ux * inner, self.cy - uy * inner))]
        if not ground:
            self.leads.append(((self.cx + ux * inner, self.cy + uy * inner),
                               (b.x, b.y)))

    def _from_part(self, comp) -> None:
        a, b = self.placement.endpoints()
        half = (comp.type.art.height * UNIT / 2.0 if comp.type.art is not None
                else OPAMP_SIZE / 2.0 if comp.type.name == "opamp"
                else SWITCH_LIFT + 0.2)
        self.outside = comp.type.name != "opamp"
        self.cx, self.cy = (a.x + b.x) / 2.0, (a.y + b.y) / 2.0
        long = self.placement.length
        flat = abs(a.y - b.y) < 1e-9
        self.w, self.h = (long, 2 * half) if flat else (2 * half, long)
        x0, y0, x1, y1 = self.rect()
        self.leads = []
        for pin, at in pin_points(comp, self.placement).items():
            ex, ey = min(max(at.x, x0), x1), min(max(at.y, y0), y1)
            self.leads.append(((at.x, at.y), (ex, ey)))
            gaps = {"l": ex - x0, "r": x1 - ex, "t": ey - y0, "b": y1 - ey}
            side = min(gaps, key=gaps.get)
            wide = 0.5 * len(pin) * _EM * 12.0 / SCALE + 0.09
            nx, ny = {"l": (wide, 0), "r": (-wide, 0),
                      "t": (0.1, 0.14), "b": (0.1, -0.14)}[side]
            self.pins.append((pin, ex + nx, ey + ny))

    def rect(self) -> Rect:
        """Its upright bounds."""
        t = math.radians(self.angle)
        c, s = abs(math.cos(t)), abs(math.sin(t))
        w, h = self.w * c + self.h * s, self.w * s + self.h * c
        return (self.cx - w / 2, self.cy - h / 2, self.cx + w / 2, self.cy + h / 2)


# --- putting names where they can be read -----------------------------------

class _Room:
    """The space already taken, in pixels, and the clearest spot for a name."""

    def __init__(self) -> None:
        self._taken: list[Rect] = []

    def add(self, x0, y0, x1, y1) -> None:
        self._taken.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))

    def add_line(self, a, b) -> None:
        # In short pieces, so that a diagonal does not claim its whole corner.
        n = 1 if a[0] == b[0] or a[1] == b[1] else 12
        for i in range(n):
            p = [a[k] + (b[k] - a[k]) * i / n for k in (0, 1)]
            q = [a[k] + (b[k] - a[k]) * (i + 1) / n for k in (0, 1)]
            self.add(min(p[0], q[0]) - 2, min(p[1], q[1]) - 2,
                     max(p[0], q[0]) + 2, max(p[1], q[1]) + 2)

    def _overlap(self, r: Rect) -> float:
        total = 0.0
        for t in self._taken:
            w = min(r[2], t[2]) - max(r[0], t[0])
            h = min(r[3], t[3]) - max(r[1], t[1])
            if w > 0 and h > 0:
                total += w * h
        return total

    def best(self, centres, w: float, h: float) -> tuple[float, float]:
        """The first of ``centres`` where a ``w`` x ``h`` name touches nothing,
        or the one that touches least. The spot is then taken."""
        def cost(c):
            return self._overlap((c[0] - w / 2, c[1] - h / 2,
                                  c[0] + w / 2, c[1] + h / 2))

        spot = None
        for c in centres:
            paid = cost(c)
            if spot is None or paid < spot[0] - 1e-9:
                spot = (paid, c)
            if paid == 0:
                break
        x, y = spot[1]
        self.add(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        return x, y


def _beside(a, b, w: float, h: float):
    """Centres for a name along the line ``ab``: its middle first, then toward
    either end, on one side and then the other."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy) or 1.0
    nx, ny = dy / length, -dx / length              # to its left on the page
    if ny > 1e-9 or (abs(ny) <= 1e-9 and nx < 0):
        nx, ny = -nx, -ny                           # above; right if upright
    off = abs(nx) * w / 2 + abs(ny) * h / 2 + 6
    for t in (0.5, 0.35, 0.65, 0.2, 0.8):
        for side in (1, -1):
            yield (a[0] + dx * t + nx * off * side,
                   a[1] + dy * t + ny * off * side)


# --- the view ---------------------------------------------------------------

def sketch(circuit: Circuit, placements: dict[str, Placement],
           title: str | None = None, scale: float = SCALE,
           boxes: dict | None = None, generated=()) -> str:
    """An SVG showing what ``placements`` says, with its problems marked.

    Never raises: a placement worth sketching is usually one that does not
    validate. Network ``boxes`` are outlined and named. ``generated`` names the
    wires that were filled in rather than written, which are drawn paler, as
    the leads an op-amp or a two-way switch makes for itself always are.
    """
    from .validate import Issue, pieces, problems

    rects = {}
    for name, box in (boxes or {}).items():
        try:
            rects[name] = box.rect(name)
        except Exception:                           # never let the view fail
            continue
    wires, blocks, taps = {}, [], {}
    for name, p in placements.items():
        comp = circuit.components.get(name)
        if p.virtual or is_wire(name, circuit):
            wires[name] = p
        elif p.is_point:
            taps[name] = p.start
        else:
            blocks.append(_Block(name, comp, p))
    try:
        issues = problems(circuit, placements, boxes)
    except Exception as exc:                       # never let the view fail
        issues = [Issue("error", f"{type(exc).__name__}: {exc}")]
    try:
        groups = pieces(circuit, placements)
    except Exception:
        groups = {}

    # The page: whole grid cells around everything, with a strip for numbers.
    xs = [pt.x for n, p in placements.items() for pt in _marked(n, p)]
    ys = [pt.y for n, p in placements.items() for pt in _marked(n, p)]
    for r in [b.rect() for b in blocks] + list(rects.values()):
        xs += [r[0], r[2]]
        ys += [r[1], r[3]]
    gx0, gx1 = _span(xs)
    gy0, gy1 = _span(ys)
    w = STRIP + (gx1 - gx0) * scale + STRIP / 2
    grid_h = STRIP + (gy1 - gy0) * scale + STRIP / 2
    # The messages run under the drawing, on as many lines as they need:
    # monospace at 13px is about 7.8px per character.
    if issues:
        w = max(w, 460.0)
    caption = [line for i in issues for line in textwrap.wrap(
        f"[{getattr(i, 'kind', '?')}] {i}", int((w - 20) / 7.8),
        subsequent_indent="    ")]
    h = grid_h + (18 * len(caption) + 8 if caption else 0)

    def px(x: float, y: float) -> tuple[float, float]:
        return STRIP + (x - gx0) * scale, STRIP + (y - gy0) * scale

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{_fmt(w)}" '
           f'height="{_fmt(h)}" viewBox="0 0 {_fmt(w)} {_fmt(h)}">']
    if title:
        out.append(f"<title>{escape(title)}</title>")
    out.append(f'<rect width="{_fmt(w)}" height="{_fmt(h)}" fill="#ffffff"/>')
    out.append(f'<g font-family="{FONT}">')
    out += _grid(gx0, gy0, gx1, gy1, px)

    room = _Room()
    for name, (bx0, by0, bx1, by1) in rects.items():
        (ax, ay), (bx, by) = px(bx0, by0), px(bx1, by1)
        out.append(f'<rect x="{_fmt(ax)}" y="{_fmt(ay)}" width="{_fmt(bx - ax)}" '
                   f'height="{_fmt(by - ay)}" fill="#ececec" stroke="#888888" '
                   f'stroke-width="1.5" stroke-dasharray="5 4"/>')
        out.append(_text((ax + bx) / 2, (ay + by) / 2, name, 15, "#666666",
                         bold=True))
        room.add(ax, ay, bx, by)

    made = {n for n in wires if "~" in n} | set(generated)
    for name, p in sorted(wires.items(), key=lambda kv: kv[0] not in made):
        a, b = px(p.start.x, p.start.y), px(p.end.x, p.end.y)
        out.append(_line(a, b, GENERATED if name in made else WIRE, 3.0))
        room.add_line(a, b)
    for block in blocks:
        out += _draw_block(block, px, room, scale)
    out += _points(circuit, placements, wires,
                   {n: boxes[n] for n in rects}, px, room)

    # Names go last, each where it is clearest: yours first, since they were
    # written to be read, then the nets, then the ones made up here.
    for block in blocks:
        if block.outside:
            x0, y0, x1, y1 = block.rect()
            (ax, ay), (bx, by) = px(x0, y0), px(x1, y1)
            size = (len(block.name) * _EM * 15, 15)
            mx, my = (ax + bx) / 2, (ay + by) / 2
            spot = room.best([(mx, ay - 11), (mx, by + 11),
                              (bx + size[0] / 2 + 5, my),
                              (ax - size[0] / 2 - 5, my)], *size)
            out.append(_text(*spot, block.name, 15, COMPONENT, bold=True))
    for name, at in taps.items():
        x, y = px(at.x, at.y)
        wide = len(name) * _EM * 15
        spot = room.best([(x + wide / 2 + 9, y), (x - wide / 2 - 9, y),
                          (x, y - 16), (x, y + 16)], wide, 15)
        out.append(_text(*spot, name, 15, COMPONENT, bold=True))
    out += _wire_names({n: p for n, p in wires.items() if n not in made},
                       px, room, 14, WIRE, True)
    out += _net_tags(groups, px, room)
    out += _wire_names({n: p for n, p in wires.items() if n in made},
                       px, room, 11.5, GENERATED_TEXT, False)

    for i, line in enumerate(caption):
        out.append(f'<text x="10" y="{_fmt(grid_h + 12 + 18 * i)}" '
                   f'font-size="13" fill="{BAD}" xml:space="preserve">'
                   f'{escape(line)}</text>')
    out.append("</g></svg>")
    return "\n".join(out)


def write_sketch(path, circuit: Circuit, placements: dict[str, Placement],
                 **kw) -> None:
    """Write :func:`sketch` to ``path``."""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(sketch(circuit, placements, **kw))


# --- the pieces -------------------------------------------------------------

def _span(values: list[float]) -> tuple[int, int]:
    """Whole grid lines with ``values`` between them, and ``MARGIN`` to spare."""
    if not values:
        return -1, 2
    return (math.floor(min(values) - MARGIN), math.ceil(max(values) + MARGIN))


def _grid(x0: int, y0: int, x1: int, y1: int, px) -> list[str]:
    """Every whole grid line, numbered along the top and the left."""
    out = ['<g id="grid">']
    step = grid_step(max(x1 - x0, y1 - y0))     # one line to a unit, usually
    for x in range(math.ceil(x0 / step) * step, x1 + 1, step):
        out.append(_line(px(x, y0), px(x, y1), GRID, 1.0))
        cx, cy = px(x, y0)
        out.append(_text(cx, cy - 13, str(x), 13, GRID_NUMBER))
    for y in range(math.ceil(y0 / step) * step, y1 + 1, step):
        out.append(_line(px(x0, y), px(x1, y), GRID, 1.0))
        cx, cy = px(x0, y)
        out.append(_text(cx - 7, cy, str(y), 13, GRID_NUMBER, "end"))
    out.append("</g>")
    return out


def _draw_block(block: _Block, px, room: _Room, scale: float) -> list[str]:
    out = []
    dash = "5 4" if block.dashed else ""
    for a, b in block.leads:
        a, b = px(*a), px(*b)
        out.append(_line(a, b, COMPONENT, 2.0, dash))
        room.add_line(a, b)
    cx, cy = px(block.cx, block.cy)
    w, h = block.w * scale, block.h * scale
    turn = (f' transform="rotate({_fmt(block.angle)} {_fmt(cx)} {_fmt(cy)})"'
            if block.angle else "")
    dash = f' stroke-dasharray="{dash}"' if dash else ""
    out.append(f'<rect x="{_fmt(cx - w / 2)}" y="{_fmt(cy - h / 2)}" '
               f'width="{_fmt(w)}" height="{_fmt(h)}" rx="3" fill="{FILL}" '
               f'stroke="{COMPONENT}" stroke-width="1.8"{dash}{turn}/>')
    x0, y0, x1, y1 = block.rect()
    room.add(*px(x0, y0), *px(x1, y1))
    for pin, x, y in block.pins:
        out.append(_plain(*px(x, y), pin, 12, PIN_TEXT))
    if not block.outside:
        out.append(_plain(cx, cy, block.name, 15, COMPONENT, True))
    return out


def _plain(x, y, text, size, color, bold=False) -> str:
    """Text on a filled box, which needs no halo."""
    weight = ' font-weight="600"' if bold else ""
    return (f'<text x="{_fmt(x)}" y="{_fmt(y + 0.35 * size)}" fill="{color}" '
            f'font-size="{_fmt(size)}" text-anchor="middle"{weight}>'
            f'{escape(text)}</text>')


def _points(circuit, placements, wires, boxes, px, room: _Room) -> list[str]:
    """Every point something ends at: a pin, a bend, a junction, a loose end."""
    counts = _ends(placements)
    fine = _ends_by_design(circuit, placements, boxes)
    points: dict[tuple[int, int], tuple[Point, bool, list[str]]] = {}
    for name, p in placements.items():
        comp = circuit.components.get(name)
        if name in wires or comp is None:
            here = [(None, pt) for pt in p.endpoints()]
        else:
            here = list(pin_points(comp, p).items())
        for pin, pt in here:
            _, was_pin, names = points.get(pt.key(), (pt, False, []))
            if pin is not None:
                names = [*names, f"{name}.{pin}"]
            points[pt.key()] = (pt, was_pin or pin is not None, names)

    out = ['<g id="points">']
    for key, (pt, is_pin, names) in sorted(points.items()):
        n = counts.get(key, 1)
        x, y = px(pt.x, pt.y)
        loose = n == 1 and key not in fine
        r = 6.0 if n >= 3 else 4.5 if is_pin else 3.5
        color = BAD if loose else COMPONENT if is_pin or n >= 3 else WIRE
        about = " ".join([str(pt), *names])
        out.append(f'<circle cx="{_fmt(x)}" cy="{_fmt(y)}" r="{_fmt(r)}" '
                   f'fill="{color}"><title>{escape(about)}</title></circle>')
        room.add(x - r, y - r, x + r, y + r)
        if loose:
            out.append(f'<circle cx="{_fmt(x)}" cy="{_fmt(y)}" r="13" '
                       f'fill="none" stroke="{BAD}" stroke-width="2"/>')
    out.append("</g>")
    return out


def _wire_names(wires, px, room: _Room, size: float, color: str,
                bold: bool) -> list[str]:
    out = []
    # Short wires have the fewest places for a name, so they choose first.
    for name, p in sorted(wires.items(), key=lambda kv: (kv[1].length, kv[0])):
        a, b = px(p.start.x, p.start.y), px(p.end.x, p.end.y)
        w = len(name) * _EM * size
        x, y = room.best(_beside(a, b, w, size), w + 4, size + 2)
        out.append(_text(x, y, name, size, color, bold=bold))
    return out


def _net_tags(groups, px, room: _Room) -> list[str]:
    """One tag for each connected piece of each net, beside one of its pins."""
    out = []
    for net, pieces in groups.items():
        for piece in pieces:
            w, h = len(net) * _EM * 13 + 10, 17.0
            spots = []
            for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                for pt in piece:
                    x, y = px(pt.x, pt.y)
                    spots.append((x + dx * (w / 2 + 7), y + dy * (h / 2 + 7)))
            x, y = room.best(spots, w, h)
            out.append(f'<rect x="{_fmt(x - w / 2)}" y="{_fmt(y - h / 2)}" '
                       f'width="{_fmt(w)}" height="{_fmt(h)}" rx="8" '
                       f'fill="{NET_FILL}" stroke="{NET}" stroke-width="1"/>')
            out.append(_plain(x, y, net, 13, NET, True))
    return out
