"""Reading and measuring the outline of a shape somebody else drew.

Our own symbols are built from numbers in ``style.py``, so their size is known.
A :class:`~circuit_diagram.part.Part` arrives as SVG path data, and has to be
read before it can be checked, measured or turned.

A path is held as a list of absolute segments, and only four kinds of them::

    ("M", (x, y))    ("L", (x, y))    ("C", (x1, y1), (x2, y2), (x, y))    ("Z",)

Every other SVG command is one of these written another way: ``H`` and ``V`` are
lines, ``Q``, ``S``, ``T`` and ``A`` are cubic curves. Being only points, a path
in this form can be moved, scaled and turned by doing so to each point.
"""
from __future__ import annotations

import math
import re

Point = tuple[float, float]
Segments = list[tuple]

#: How many numbers each command takes at a time.
_TAKES = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2,
          "A": 7, "Z": 0}

_NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_SPACE = re.compile(r"[\s,]*")

#: Straight pieces a curve is measured with.
_STEPS = 24


class PathError(ValueError):
    """Path data that is not an SVG path."""


def parse(d: str) -> Segments:
    """Read SVG path data. Raises :class:`PathError` if it cannot be read."""
    out: Segments = []
    at: Point = (0.0, 0.0)
    start: Point = at
    #: The last curve's control point, which ``S`` and ``T`` carry on from.
    control: Point | None = None
    previous = ""
    pos, command = 0, ""

    def number(flag: bool = False) -> float:
        nonlocal pos
        pos = _SPACE.match(d, pos).end()
        if flag:                        # an arc's flags may be written "01"
            if pos < len(d) and d[pos] in "01":
                pos += 1
                return float(d[pos - 1])
            raise PathError(f"expected 0 or 1 at character {pos} of {d!r}")
        match = _NUMBER.match(d, pos)
        if match is None:
            raise PathError(f"expected a number at character {pos} of {d!r}")
        pos = match.end()
        value = float(match.group())
        if not abs(value) < 1e12:
            raise PathError(f"the number {match.group()} is too big, in {d!r}")
        return value

    while True:
        pos = _SPACE.match(d, pos).end()
        if pos >= len(d):
            break
        if d[pos].isalpha():
            command = d[pos]
            pos += 1
            if command.upper() not in _TAKES:
                raise PathError(f"{command!r} is not a path command, in {d!r}")
        elif not command or command in "Zz":
            raise PathError(f"expected a command at character {pos} of {d!r}")
        kind = command.upper()
        if not out and kind != "M":
            raise PathError(f"a path starts with M, not {command!r}: {d!r}")
        if out and out[-1][0] == "Z" and kind not in "MZ":
            out.append(("M", at))       # drawing goes on from the closed point
        ox, oy = at if command.islower() else (0.0, 0.0)

        def point() -> Point:
            x = number()
            return x + ox, number() + oy

        if kind == "Z":
            out.append(("Z",))
            at = start
        elif kind == "M":
            at = start = point()
            out.append(("M", at))
            command = "l" if command == "m" else "L"    # more points are lines
        elif kind in "LHV":
            at = (point() if kind == "L" else
                  (number() + ox, at[1]) if kind == "H" else
                  (at[0], number() + oy))
            out.append(("L", at))
        elif kind in "CS":
            first = (point() if kind == "C" else
                     _mirrored(control, at) if previous in "CS" else at)
            control, end = point(), point()
            out.append(("C", first, control, end))
            at = end
        elif kind in "QT":
            control = (point() if kind == "Q" else
                       _mirrored(control, at) if previous in "QT" else at)
            end = point()
            out.append(("C", _toward(at, control), _toward(end, control), end))
            at = end
        else:
            rx, ry, turn = number(), number(), number()
            large, sweep = number(flag=True), number(flag=True)
            end = point()
            try:
                out += _arc(at, rx, ry, turn, bool(large), bool(sweep), end)
            except (OverflowError, ZeroDivisionError):
                raise PathError(f"cannot work out the arc to ({end[0]:g},"
                                f"{end[1]:g}), in {d!r}") from None
            at = end
        previous = kind
    if not any(s[0] in "LC" for s in out):
        raise PathError(f"nothing is drawn by {d!r}")
    return out


def _mirrored(control: Point | None, at: Point) -> Point:
    if control is None:
        return at
    return 2 * at[0] - control[0], 2 * at[1] - control[1]


def _toward(p: Point, q: Point) -> Point:
    """Two thirds of the way: a quadratic curve's control point as a cubic's."""
    return p[0] + (q[0] - p[0]) * 2 / 3, p[1] + (q[1] - p[1]) * 2 / 3


def _arc(p: Point, rx: float, ry: float, turn: float, large: bool, sweep: bool,
         q: Point) -> Segments:
    """An elliptical arc as cubic curves, a quarter turn or less in each.

    The centre is found as the SVG specification does it (implementation notes,
    "conversion from endpoint to center parameterization").
    """
    rx, ry = abs(rx), abs(ry)
    if p == q:
        return []
    if not rx or not ry:
        return [("L", q)]
    phi = math.radians(turn)
    c, s = math.cos(phi), math.sin(phi)
    hx, hy = (p[0] - q[0]) / 2, (p[1] - q[1]) / 2
    x, y = c * hx + s * hy, -s * hx + c * hy
    grow = (x / rx) ** 2 + (y / ry) ** 2
    if grow > 1:                        # too small to reach: just big enough
        rx, ry = rx * math.sqrt(grow), ry * math.sqrt(grow)
    below = (rx * y) ** 2 + (ry * x) ** 2
    k = math.sqrt(max(0.0, (rx * ry) ** 2 / below - 1))
    if large == sweep:
        k = -k
    mx, my = k * rx * y / ry, -k * ry * x / rx
    cx = c * mx - s * my + (p[0] + q[0]) / 2
    cy = s * mx + c * my + (p[1] + q[1]) / 2
    a = math.atan2((y - my) / ry, (x - mx) / rx)
    b = math.atan2((-y - my) / ry, (-x - mx) / rx)
    sweep_by = (b - a) % (2 * math.pi)
    if not sweep:
        sweep_by -= 2 * math.pi
    n = max(1, math.ceil(abs(sweep_by) / (math.pi / 2) - 1e-9))
    step = sweep_by / n
    t = 4 / 3 * math.tan(step / 4)

    def on(u: float, v: float) -> Point:
        return cx + c * rx * u - s * ry * v, cy + s * rx * u + c * ry * v

    out: Segments = []
    for i in range(n):
        a0, a1 = a + i * step, a + (i + 1) * step
        c0, s0, c1, s1 = math.cos(a0), math.sin(a0), math.cos(a1), math.sin(a1)
        out.append(("C", on(c0 - t * s0, s0 + t * c0),
                    on(c1 + t * s1, s1 - t * c1),
                    q if i == n - 1 else on(c1, s1)))
    return out


def moved(segments: Segments, to) -> Segments:
    """Every point put through ``to``, which must keep straight lines straight."""
    return [(s[0], *(to(p) for p in s[1:])) for s in segments]


def text(segments: Segments) -> str:
    """Back to path data."""
    return " ".join(s[0] + (" " if len(s) > 1 else "")
                    + " ".join(f"{x + 0.0:.6g},{y + 0.0:.6g}" for x, y in s[1:])
                    for s in segments)


def wound(segments: Segments, evenodd: bool) -> Segments:
    """A filled shape's outlines, turned so that it can share a path with others.

    Solids are drawn as one path, filled where outlines wind round a point more
    one way than the other. Two shapes drawn opposite ways would cancel where
    they overlap, so each is turned to wind the same way. One with the
    ``evenodd`` rule has holes however its outlines wind; here every second one,
    counted from the outside, is turned back to make them.
    """
    subs: list[Segments] = []
    for s in segments:
        if s[0] == "M":
            subs.append([])
        subs[-1].append(s)
    drawn = [(sub, run[0]) for sub in subs if (run := lines(sub))]
    if not drawn:
        return segments
    areas = [_area(run) for _, run in drawn]
    if not evenodd:
        if max(areas, key=abs) >= 0:
            return segments
        return [s for sub, _ in drawn for s in _backward(sub)]
    out: Segments = []
    for i, (sub, run) in enumerate(drawn):
        depth = sum(_inside(run[0], other) for j, (_, other) in enumerate(drawn)
                    if j != i)
        out += sub if (areas[i] >= 0) == (depth % 2 == 0) else _backward(sub)
    return out


def _area(run: list[Point]) -> float:
    return sum(p[0] * q[1] - q[0] * p[1]
               for p, q in zip(run, run[1:] + run[:1])) / 2


def _inside(at: Point, run: list[Point]) -> bool:
    x, y = at
    odd = False
    for p, q in zip(run, run[1:] + run[:1]):
        if (p[1] > y) != (q[1] > y) and x < (
                p[0] + (y - p[1]) * (q[0] - p[0]) / (q[1] - p[1])):
            odd = not odd
    return odd


def _backward(sub: Segments) -> Segments:
    """One outline, drawn from its end to its start."""
    closed = sub[-1][0] == "Z"
    body = sub[:-1] if closed else sub
    ends = [s[-1] for s in body]
    out: Segments = [("M", ends[-1])]
    for i in range(len(body) - 1, 0, -1):
        s = body[i]
        out.append(("L", ends[i - 1]) if s[0] == "L"
                   else ("C", s[2], s[1], ends[i - 1]))
    return out + [("Z",)] * closed


def lines(segments: Segments) -> list[list[Point]]:
    """The path as strings of straight pieces, near enough to measure."""
    out: list[list[Point]] = []
    for s in segments:
        if s[0] == "M":
            out.append([s[1]])
        elif s[0] == "L":
            out[-1].append(s[1])
        elif s[0] == "Z":
            out[-1].append(out[-1][0])
        else:
            p, (a, b, q) = out[-1][-1], s[1:]
            for i in range(1, _STEPS + 1):
                t = i / _STEPS
                u = 1 - t
                w = (u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t)
                out[-1].append(tuple(
                    w[0] * p[k] + w[1] * a[k] + w[2] * b[k] + w[3] * q[k]
                    for k in (0, 1)))
    return [run for run in out if len(run) > 1]


def bounds(runs: list[list[Point]]) -> tuple[float, float, float, float]:
    xs = [x for run in runs for x, _ in run]
    ys = [y for run in runs for _, y in run]
    return min(xs), min(ys), max(xs), max(ys)


def distance(at: Point, runs: list[list[Point]]) -> float:
    """From a point to the nearest part of the outline."""
    return min(_to_piece(at, p, q) for run in runs for p, q in zip(run, run[1:]))


def _to_piece(at: Point, p: Point, q: Point) -> float:
    dx, dy = q[0] - p[0], q[1] - p[1]
    size = dx * dx + dy * dy
    t = 0.0 if not size else max(0.0, min(1.0, (
        (at[0] - p[0]) * dx + (at[1] - p[1]) * dy) / size))
    return math.hypot(at[0] - p[0] - t * dx, at[1] - p[1] - t * dy)


def meets_flat(at: Point, runs: list[list[Point]], along: Point,
               near: float) -> bool:
    """Does the outline cross ``at`` square to ``along``, as an edge does?

    Otherwise something points at ``at``: a line's end, or the tip of a corner.
    """
    found = False
    for run in runs:
        for p, q in zip(run, run[1:]):
            size = math.hypot(q[0] - p[0], q[1] - p[1])
            if size < 1e-9 or _to_piece(at, p, q) > near:
                continue
            if abs((q[0] - p[0]) * along[0] + (q[1] - p[1]) * along[1]) > 0.35 * size:
                return False
            found = True
    return found
