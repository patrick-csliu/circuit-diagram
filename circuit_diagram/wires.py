"""Fill in the wires when every component is already placed.

Giving every component's coordinates and leaving the wiring out is a normal way
to draw a circuit: the components are where you want them, and the rails between
them are bookkeeping. This works that bookkeeping out.

Nothing here moves a component. The coordinates you gave are kept exactly; all
that is added is wire between pins that the netlist says are the same net and the
drawing has left apart. Supply all the wires yourself and nothing is added.

What it will route:

* pins that share a ``y`` (or share an ``x``) -- a straight run between
  consecutive ones, which is the ordinary rail;
* a net with exactly two pins that are not in line -- an L through one corner,
  taking whichever corner crosses nothing.

Anything else is refused by name rather than guessed at. Three scattered pins
need a judgement about where the wire should run that belongs to you.
"""
from __future__ import annotations

import math

from .model import Circuit
from .place import EPS, Placement, Point, fresh, is_wire

Seg = tuple[float, float, float, float]


class RoutingError(ValueError):
    """The wires cannot be filled in automatically."""


def _orient(v: float) -> float:
    return 0.0 if abs(v) < EPS else (1.0 if v > 0 else -1.0)


def _crosses(a: Seg, b: Seg) -> bool:
    """Do two segments meet anywhere but a shared endpoint or a T-junction?

    The same rule the drawing is held to everywhere else: touching end to end is
    a connection, an endpoint landing on another segment's interior is a
    T-junction, and anything else is a crossing.
    """
    def side(px, py, qx, qy, rx, ry):
        return _orient((qx - px) * (ry - py) - (qy - py) * (rx - px))

    def on(px, py, ax, ay, bx, by):
        if side(ax, ay, bx, by, px, py):
            return False
        dot = (px - ax) * (bx - ax) + (py - ay) * (by - ay)
        return -EPS <= dot <= (bx - ax) ** 2 + (by - ay) ** 2 + EPS

    ax, ay, bx, by = a
    cx, cy, dx, dy = b
    o = [side(ax, ay, bx, by, cx, cy), side(ax, ay, bx, by, dx, dy),
         side(cx, cy, dx, dy, ax, ay), side(cx, cy, dx, dy, bx, by)]
    hit = (o[0] != o[1] and o[2] != o[3]) or any(
        [o[0] == 0 and on(cx, cy, ax, ay, bx, by),
         o[1] == 0 and on(dx, dy, ax, ay, bx, by),
         o[2] == 0 and on(ax, ay, cx, cy, dx, dy),
         o[3] == 0 and on(bx, by, cx, cy, dx, dy)])
    if not hit:
        return False
    ends_a = {(ax, ay), (bx, by)}
    ends_b = {(cx, cy), (dx, dy)}
    if ends_a & ends_b:
        return False
    tee = (any(on(px, py, cx, cy, dx, dy) for px, py in ends_a)
           or any(on(px, py, ax, ay, bx, by) for px, py in ends_b))
    return not tee


def crossings(segments: dict[str, Seg]) -> list[tuple[str, str]]:
    """Every pair of segments that genuinely crosses."""
    items = sorted(segments.items())
    return [(n1, n2) for i, (n1, s1) in enumerate(items)
            for n2, s2 in items[i + 1:] if _crosses(s1, s2)]


def _covers(a: Seg, b: Seg) -> bool:
    """Do two segments lie on top of one another, for more than a point?"""
    ux, uy = a[2] - a[0], a[3] - a[1]
    size = math.hypot(ux, uy)
    if size < EPS:
        return False
    ux, uy = ux / size, uy / size
    if any(abs((x - a[0]) * uy - (y - a[1]) * ux) > EPS
           for x, y in (b[:2], b[2:])):
        return False
    lo, hi = sorted((x - a[0]) * ux + (y - a[1]) * uy
                    for x, y in (b[:2], b[2:]))
    return min(hi, size) - max(lo, 0.0) > EPS


def _uncovered(seg: Seg, wires: list[Seg]) -> list[Seg]:
    """What is left of ``seg`` where no wire is drawn yet.

    A wire laid over a shorter one would end twice on one line, and be drawn
    with a dot at each end of the shorter, where nothing branches.
    """
    dx, dy = seg[2] - seg[0], seg[3] - seg[1]
    size = math.hypot(dx, dy)
    ux, uy = dx / size, dy / size
    left = [(0.0, size)]
    for w in wires:
        if not _covers(seg, w):
            continue
        lo, hi = sorted((x - seg[0]) * ux + (y - seg[1]) * uy
                        for x, y in (w[:2], w[2:]))
        left = [(a, b) for start, end in left
                for a, b in ((start, min(end, lo)), (max(start, hi), end))
                if b - a > EPS]

    def at(t: float) -> tuple[float, float]:
        if t <= 0.0:
            return seg[0], seg[1]
        if t >= size:
            return seg[2], seg[3]
        return seg[0] + ux * t, seg[1] + uy * t

    return [(*at(a), *at(b)) for a, b in left]


def _segments(placements: dict[str, Placement]) -> dict[str, Seg]:
    return {n: (p.start.x, p.start.y, p.end.x, p.end.y)
            for n, p in placements.items()}


def _piece_of(groups: list[list[Point]]) -> dict[tuple[float, float], int]:
    return {(p.x, p.y): i for i, g in enumerate(groups) for p in g}


def _straight_run(points: list[tuple[float, float]], groups) -> list[Seg]:
    """Consecutive points along a rail, joined where they are not joined yet."""
    piece = _piece_of(groups)
    joined = {i: i for i in range(len(groups))}

    def root(i):
        while joined[i] != i:
            joined[i] = joined[joined[i]]
            i = joined[i]
        return i

    out: list[Seg] = []
    for a, b in zip(points, points[1:]):
        if abs(a[0] - b[0]) < EPS and abs(a[1] - b[1]) < EPS:
            continue                                    # two pins on one spot
        ra, rb = root(piece[a]), root(piece[b])
        if ra == rb:
            continue                                    # already connected
        joined[rb] = ra
        out.append((a[0], a[1], b[0], b[1]))
    return out


def _elbow(a: tuple[float, float], b: tuple[float, float],
           through: tuple[float, float]) -> list[Seg]:
    return [(a[0], a[1], through[0], through[1]),
            (through[0], through[1], b[0], b[1])]


def complete(circuit: Circuit, placements: dict[str, Placement]
             ) -> dict[str, str]:
    """Wires to add so every net is drawn in one piece.

    Returns ``{name: "(x1,y1)-(x2,y2)"}``, empty when nothing is missing.
    Raises :class:`RoutingError` for a net it will not guess at.
    """
    from .validate import pieces, shorts

    existing = _segments(placements)
    bodies = [existing[n] for n, p in placements.items()
              if not (p.virtual or is_wire(n, circuit))]
    before = len(shorts(circuit, placements))
    added: dict[str, Seg] = {}

    for net, groups in sorted(pieces(circuit, placements).items()):
        if len(groups) < 2:
            continue                                    # already in one piece
        points = sorted({(p.x, p.y) for g in groups for p in g})
        # Within EPS, as everywhere: 0.1+0.2 is level with 0.3.
        across, down = ([q[i] for q in points] for i in (0, 1))
        flat = max(down) - min(down) < EPS
        upright = max(across) - min(across) < EPS

        if flat or upright:
            runs = _straight_run(
                sorted(points, key=lambda q: (q[1], q[0]) if upright else q),
                groups)
        elif len(points) == 2:
            (a, b) = points
            runs = poor = None
            for corner in ((b[0], a[1]), (a[0], b[1])):
                trial = _elbow(a, b, corner)
                busy = [*existing.values(), *added.values()]
                if any(_crosses(t, s) for t in trial for s in busy):
                    continue
                # Kept in case the other corner is no better: a figure that
                # comes out wrong can still be looked at, and says why.
                poor = poor or trial
                if any(_covers(t, s) for t in trial for s in bodies):
                    continue
                # Clear of everything, and still wrong if it would touch a pin
                # or a wire of another net on its way.
                drawn = dict(placements)
                for i, s in enumerate([*added.values(), *trial]):
                    drawn[f"~{i}"] = Placement(f"~{i}", Point(*s[:2]),
                                               Point(*s[2:]), virtual=True)
                if len(shorts(circuit, drawn)) <= before:
                    runs = trial
                    break
            runs = runs or poor
            if runs is None:
                raise RoutingError(
                    f"net {net!r} needs a wire that turns a corner, and both "
                    f"corners cross something already drawn. Add that wire in "
                    f"the placement yourself.")
        else:
            raise RoutingError(
                f"net {net!r} is drawn in {len(groups)} pieces whose pins are "
                f"not in one line ({', '.join(f'({x:g},{y:g})' for x, y in points)}), "
                f"so where the wire should run is a judgement call. Add that "
                f"wire in the placement yourself, or leave the placement out entirely "
                f"and let the whole circuit be laid out.")

        rails = [existing[n] for n in placements if is_wire(n, circuit)]
        runs = [part for seg in runs for part in _uncovered(seg, rails)]
        for i, seg in enumerate(runs):
            added[fresh(f"W_{net}_{i}", placements, circuit.components,
                        added)] = seg

    clashes = crossings(existing | added)
    over = [c for c in clashes if c[0] in added or c[1] in added]
    if over:
        raise RoutingError(
            "the wires needed here would cross the drawing: "
            + ", ".join(f"{a} over {b}" for a, b in over)
            + ". Add them in the placement yourself.")

    # repr, not six figures: an op-amp's pin is rarely a round number, and a
    # wire rounded short of it would not be joined to it.
    return {n: f"({s[0]!r},{s[1]!r})-({s[2]!r},{s[3]!r})"
            for n, s in added.items()}
