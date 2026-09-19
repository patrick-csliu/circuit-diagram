"""Round the corners where wires bend.

Purely cosmetic and opt-in: nothing here changes topology, validation, or any
symbol's own body geometry. It operates only on ``Placement``s (global
coordinates), never on rendered primitives, and reuses the existing topology
utilities in ``layout.py``/``validate.py`` rather than re-deriving them.

A "corner" is a point where exactly two drawn segment-ends meet at a genuine
bend -- not a 3+-way junction (those keep their dot, drawn elsewhere) and not
a near-collinear straight-through point (nothing to round). This covers
wire-to-wire, wire-to-lead, and lead-to-lead corners uniformly: the detection
never branches on "is this a wire," only on "does this endpoint have a body
length to trim against."
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .model import Circuit
from .place import Placement, Point
from .symbols import Path, lead_stop

#: Corners closer to straight-through than this (in radians) are left alone --
#: two collinear segments that happen to be split into separate placements.
ANGLE_TOL = math.radians(0.5)


@dataclass(frozen=True)
class Corner:
    """One detected bend: the two segment-ends that meet there, and by how
    much each may be trimmed before it starts eating into its own body."""

    point: Point
    #: (name, end) for each of the two segments, "end" is "start" or "end".
    a: tuple[str, str]
    b: tuple[str, str]
    theta: float          # interior angle, radians, in (0, pi)
    avail_a: float         # untrimmed length available on segment a's side
    avail_b: float


def _unit(dx: float, dy: float) -> tuple[float, float]:
    length = math.hypot(dx, dy)
    return (dx / length, dy / length) if length > 0 else (0.0, 0.0)


def _outward(placement: Placement, end: str) -> tuple[float, float]:
    """Unit vector at ``end``, pointing away from the corner, into the segment."""
    if end == "start":
        dx, dy = placement.end - placement.start
    else:
        dx, dy = placement.start - placement.end
    return _unit(dx, dy)


def _available(placement: Placement, comp, end: str) -> float | None:
    """How far a fillet may trim ``end`` before reaching the symbol body.

    ``None`` means no lead exists there (a port) or the type is unknown --
    the caller must leave that end, and so that whole corner, untouched.
    Each end may independently give up at most half its own untrimmed
    stub/line length, so two fillets on the same short segment can never
    overlap past its midpoint.
    """
    stops = lead_stop(comp)
    if stops is None:
        return None
    if not any(stops):
        stub = placement.length          # one continuous line, no body
    else:
        stub = placement.length / 2.0 - stops[0 if end == "start" else 1]
    return max(stub, 0.0) / 2.0


def find_corners(circuit: Circuit, placements: dict[str, Placement],
                 junctions: set[tuple[int, int]]) -> list[Corner]:
    """Every candidate corner: exactly 2 segment-ends at a point, genuine bend."""
    # (name, end) entries at each quantised point.
    at: dict[tuple[int, int], list[tuple[str, str]]] = {}
    for name, placement in placements.items():
        if placement.is_point:
            continue                   # a tap has no direction to round
        at.setdefault(placement.start.key(), []).append((name, "start"))
        at.setdefault(placement.end.key(), []).append((name, "end"))

    reps: dict[tuple[int, int], Point] = {}
    for placement in placements.values():
        reps.setdefault(placement.start.key(), placement.start)
        reps.setdefault(placement.end.key(), placement.end)

    corners: list[Corner] = []
    for key, entries in at.items():
        if key in junctions or len(entries) != 2:
            continue
        (name_a, end_a), (name_b, end_b) = entries
        pa, pb = placements[name_a], placements[name_b]
        ua = _outward(pa, end_a)
        ub = _outward(pb, end_b)
        dot = max(-1.0, min(1.0, ua[0] * ub[0] + ua[1] * ub[1]))
        theta = math.acos(dot)
        if theta >= math.pi - ANGLE_TOL:
            continue  # straight-through: nothing to round

        comp_a = circuit.components.get(name_a)
        comp_b = circuit.components.get(name_b)
        avail_a = _available(pa, comp_a, end_a)
        avail_b = _available(pb, comp_b, end_b)
        if avail_a is None or avail_b is None:
            continue  # a port or unknown type here: leave this corner sharp

        corners.append(Corner(reps[key], (name_a, end_a), (name_b, end_b),
                              theta, avail_a, avail_b))
    return corners


def fillet(corner: Corner, placements: dict[str, Placement],
          radius: float) -> tuple[dict[tuple[str, str], Point], Path | None]:
    """The trim point for each side, and the connecting arc (or ``None``).

    Returns ``{(name, end): trimmed_point}`` for whichever ends actually get
    trimmed (empty if the radius rounds to ~0 there), and the fillet arc.
    """
    pa = placements[corner.a[0]]
    pb = placements[corner.b[0]]
    ua = _outward(pa, corner.a[1])
    ub = _outward(pb, corner.b[1])
    half = corner.theta / 2.0
    tan_half = math.tan(half)
    if tan_half <= 0:
        return {}, None

    r_eff = min(radius, corner.avail_a * tan_half, corner.avail_b * tan_half)
    if r_eff < 1e-9:
        return {}, None

    t = r_eff / tan_half
    c = corner.point
    p_a = Point(c.x + ua[0] * t, c.y + ua[1] * t)
    p_b = Point(c.x + ub[0] * t, c.y + ub[1] * t)

    # Sweep direction. Pinned down empirically (SVG's endpoint-to-center arc
    # formula, appendix F.6.5), NOT trusted from a cross-product derivation
    # alone -- the derivation's obvious-looking sign was backwards and, left
    # uncaught, would have every fillet swing wide around the original sharp
    # corner (arc centred AT the corner) instead of tucking a small circle
    # into it. Checked on a concrete right-angle bend: cross < 0 needs
    # sweep=1, cross > 0 needs sweep=0. See tests/test_corners.py.
    cross = ua[0] * ub[1] - ua[1] * ub[0]
    sweep = 1 if cross < 0 else 0

    # Round caps, matching the trimmed segments this arc joins: the whole
    # wire chain is then round-capped end to end.
    arc = Path(
        f"M {p_a.x:g},{p_a.y:g} A {r_eff:g},{r_eff:g} 0 0,{sweep} "
        f"{p_b.x:g},{p_b.y:g}",
        "#000000", linecap="round",
    )
    return {corner.a: p_a, corner.b: p_b}, arc


def compute(circuit: Circuit, placements: dict[str, Placement],
           junction_points, radius: float
           ) -> tuple[dict[tuple[str, str], Point], list[Path]]:
    """All trims and fillet arcs for ``radius``, over every candidate corner.

    ``junction_points`` is the list of :class:`Point` from
    :func:`layout.junction_points` -- passed in rather than recomputed, so
    this can never disagree with where dots are actually drawn.
    """
    junctions = {p.key() for p in junction_points}
    trims: dict[tuple[str, str], Point] = {}
    arcs: list[Path] = []
    for corner in find_corners(circuit, placements, junctions):
        ends, arc = fillet(corner, placements, radius)
        if arc is not None:
            trims.update(ends)
            arcs.append(arc)
    return trims, arcs
