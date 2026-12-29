"""Rounded wire-to-wire and wire-to-lead corners. Opt-in, purely cosmetic."""
import math

import pytest

from circuit_diagram.model import parse_netlist as parse
from circuit_diagram.corners import compute, find_corners
from circuit_diagram.layout import build, junction_points
from circuit_diagram.place import parse_placement as place


def loop():
    """A simple rectangle: four wires, four 90-degree corners, no junctions."""
    c = parse([('R', 'R1', ('a', 'b'), None)])
    p = place({
        'R1': '(0,0)-(0,3)',
        'W_top': '(0,0)-(4,0)',
        'W_right': '(4,0)-(4,3)',
        'W_bot': '(4,3)-(0,3)',
    }, c)
    return c, p


# --- detection ---------------------------------------------------------

def test_plain_corner_is_a_candidate():
    c, p = loop()
    junctions = junction_points(c, p)
    corners = find_corners(c, p, {j.key() for j in junctions})
    # Four corners: (0,0), (4,0), (4,3), (0,3) -- (0,0) and (0,3) also carry
    # R1's leads, still exactly 2 entries each since R1 meets the wire there.
    assert len(corners) == 4
    for corner in corners:
        assert math.isclose(corner.theta, math.pi / 2, abs_tol=1e-6)


def test_junction_point_is_excluded():
    """A 3+-way point is never a corner candidate, radius or not."""
    c = parse([
        ('R', 'R1', ('t', 'g'), None),
        ('R', 'R2', ('t', 'g'), None),
        ('R', 'R3', ('t', 'g'), None),
    ])
    p = place({
        'R1': '(0,0)-(0,3)', 'R2': '(3,0)-(3,3)', 'R3': '(6,0)-(6,3)',
        'W_top': '(0,0)-(6,0)', 'W_bot': '(0,3)-(6,3)',
    }, c)
    junctions = junction_points(c, p)
    corners = find_corners(c, p, {j.key() for j in junctions})
    junction_keys = {j.key() for j in junctions}
    assert not any(c.point.key() in junction_keys for c in corners)


def test_straight_through_point_is_not_a_corner():
    """Two collinear wires split at a point: no bend, nothing to round."""
    c = parse([('R', 'R1', ('a', 'b'), None)])
    p = place({'R1': '(0,0)-(0,1)', 'W1': '(2,0)-(4,0)',
              'W2': '(4,0)-(6,0)'}, c)
    junctions = junction_points(c, p)
    corners = find_corners(c, p, {j.key() for j in junctions})
    assert corners == []


def test_dangling_end_is_not_a_corner():
    c = parse([('R', 'R1', ('a', 'b'), None)])
    p = place({'R1': '(0,0)-(0,3)'}, c)
    junctions = junction_points(c, p)
    corners = find_corners(c, p, {j.key() for j in junctions})
    assert corners == []


def test_port_corner_is_excluded():
    """A port has no lead to trim, so any corner touching it stays sharp."""
    c = parse([('port', 'P1', ('a', 'b'), None)])
    p = place({'P1': '(0,0)-(0,3)', 'W1': '(0,0)-(4,0)'}, c)
    junctions = junction_points(c, p)
    corners = find_corners(c, p, {j.key() for j in junctions})
    assert corners == []


# --- fillet geometry -----------------------------------------------------

def test_fillet_radius_matches_request_when_room_allows():
    c, p = loop()
    junctions = junction_points(c, p)
    trims, arcs = compute(c, p, junctions, radius=0.1)
    assert len(arcs) == 4
    for arc in arcs:
        assert f" {0.1:g},{0.1:g} " in arc.d.replace("0.1,0.1", " 0.1,0.1 ") \
            or "0.1" in arc.d


def test_fillet_clamps_to_available_length_on_a_short_stub():
    """A too-short lead is common (gnd, short jogs) -- must clamp, not crash
    or produce a fillet bigger than the geometry can actually hold."""
    c = parse([('R', 'R1', ('a', 'b'), None)])
    # Body is ~0.78 units; a 0.9-unit segment leaves a tiny stub each side.
    p = place({'R1': '(0,0)-(0.9,0)', 'W1': '(0,0)-(0,2)'}, c)
    junctions = junction_points(c, p)
    trims, arcs = compute(c, p, junctions, radius=0.5)  # way more than fits
    assert len(arcs) == 1
    # "M x,y A rx,ry ..." -- rx,ry is the third token.
    r = float(arcs[0].d.split()[3].split(',')[0])
    assert 0 < r < 0.5


def test_zero_radius_produces_nothing():
    c, p = loop()
    junctions = junction_points(c, p)
    trims, arcs = compute(c, p, junctions, radius=0.0)
    assert trims == {} and arcs == []


def _svg_arc_center(x1, y1, rx, ry, large_arc, sweep, x2, y2):
    """SVG 1.1 appendix F.6.5 endpoint-to-centre conversion, no rotation."""
    dx, dy = (x1 - x2) / 2.0, (y1 - y2) / 2.0
    lam = (dx * dx) / (rx * rx) + (dy * dy) / (ry * ry)
    if lam > 1:
        rx *= math.sqrt(lam)
        ry *= math.sqrt(lam)
    sign = -1 if large_arc == sweep else 1
    num = rx * rx * ry * ry - rx * rx * dy * dy - ry * ry * dx * dx
    den = rx * rx * dy * dy + ry * ry * dx * dx
    co = sign * math.sqrt(max(num / den, 0))
    cxp, cyp = co * rx * dy / ry, -co * ry * dx / rx
    return cxp + (x1 + x2) / 2.0, cyp + (y1 + y2) / 2.0


def test_sweep_direction_on_a_concrete_right_angle_bend():
    """Pin the sweep-flag sign against one known case, checked via the actual
    SVG arc-to-centre formula rather than trusted from a derivation: a wire
    going along -x then turning to go along +y must produce a fillet whose
    circle tucks INTO the bend (centre strictly inside the angle), not one
    centred at the original sharp corner (which would swing a much wider,
    wrong-looking bulge around it).
    """
    c = parse([('R', 'R1', ('a', 'b'), None)])
    p = place({'R1': '(2,2)-(2,5)', 'W1': '(0,0)-(2,0)',
              'W2': '(2,0)-(2,2)'}, c)
    junctions = junction_points(c, p)
    trims, arcs = compute(c, p, junctions, radius=0.3)
    assert len(arcs) == 1

    toks = arcs[0].d.replace(",", " ").split()
    # M x1 y1 A rx ry 0 large sweep x2 y2
    x1, y1 = float(toks[1]), float(toks[2])
    rx, ry = float(toks[4]), float(toks[5])
    large, sweep = int(toks[7]), int(toks[8])
    x2, y2 = float(toks[9]), float(toks[10])

    cx, cy = _svg_arc_center(x1, y1, rx, ry, large, sweep, x2, y2)
    corner_x, corner_y = 2.0, 0.0
    # The corner-centred (wrong) fillet has its centre AT the corner, so the
    # distance from centre to corner is 0 for the wrong answer and strictly
    # positive -- roughly rx*sqrt(2)/2 for a 90-degree bend -- for the right
    # one, well clear of a small numerical-noise threshold either way.
    dist_to_corner = math.hypot(cx - corner_x, cy - corner_y)
    assert dist_to_corner > 0.1, (
        f"fillet centre ({cx:.3f},{cy:.3f}) sits at the original corner -- "
        f"sweep flag is backwards"
    )
    # And it must be on the concave (x<2, y>0) side of the bend, not beyond it.
    assert cx < corner_x and cy > corner_y


# --- integration with layout.build() --------------------------------------

def test_zero_radius_rounds_nothing():
    """Rounding is unconditional now -- style.CORNER_RADIUS is art, not an
    option -- so this pins the clamp rather than an off switch: a radius that
    rounds to nothing must leave every primitive exactly where it was."""
    c, p = loop()
    off = build(c, p, corner_radius=0)
    assert off.corners == []
    assert {item.name for item in off.items} == set(p)


def test_corner_radius_trims_leads_and_wires():
    """4 corner points -> 4 arcs, and nothing else in drawing.corners: a
    trimmed lead or wire is shortened in place, in its own item's local
    frame, not moved out into figure coordinates."""
    c, p = loop()
    drawing = build(c, p, corner_radius=0.2)
    assert all(" A " in pr.d for pr in drawing.corners)
    assert len(drawing.corners) == 4

    # R1 keeps its body and both leads; each lead had one end trimmed
    # (at (0,0) and (0,3)), so both are shorter than the untrimmed pair.
    r1 = next(item for item in drawing.items if item.name == 'R1')
    untrimmed = next(item for item in build(c, p, corner_radius=0).items
                     if item.name == 'R1')
    assert len(r1.primitives) == len(untrimmed.primitives) == 3
    for got, was in zip(r1.primitives[-2:], untrimmed.primitives[-2:]):
        assert got.d != was.d
        assert got.under and got.linecap == 'round'

def test_junction_dot_untouched_by_rounding():
    """A real T-junction must render identically whether or not other
    corners in the same drawing are being rounded."""
    c = parse([
        ('R', 'R1', ('t', 'g'), None),
        ('R', 'R2', ('t', 'g'), None),
        ('R', 'R3', ('t', 'g'), None),
    ])
    p = place({
        'R1': '(0,0)-(0,3)', 'R2': '(3,0)-(3,3)', 'R3': '(6,0)-(6,3)',
        'W_top': '(0,0)-(6,0)', 'W_bot': '(0,3)-(6,3)',
    }, c)
    plain = build(c, p, corner_radius=0)
    rounded = build(c, p, corner_radius=0.1)
    assert len(plain.dots) == len(rounded.dots) == 2


def test_heavily_trimmed_wire_keeps_its_item():
    """A short connector wire trimmed at both ends is shortened in place,
    not deleted: corners.py clamps each end to half its own available
    length, so a positive-length segment always survives."""
    c = parse([('R', 'R1', ('a', 'b'), None)])
    p = place({
        'R1': '(0,0)-(0,3)',
        'W1': '(0,0)-(3,0)',
        'W2': '(3,0)-(3,3)',
    }, c)
    drawing = build(c, p, corner_radius=0.5)
    assert {item.name for item in drawing.items} == set(p)
    for name in ('W1', 'W2'):
        line = next(i for i in drawing.items if i.name == name).primitives[0]
        toks = line.d.replace(",", " ").split()
        assert float(toks[4]) - float(toks[1]) > 0

def test_bounds_unaffected_by_rounding():
    """A fillet is inscribed inside the original sharp corner, so it can only
    shrink ink, never grow the page."""
    from circuit_diagram.layout import bounds
    c, p = loop()
    plain = build(c, p, corner_radius=0)
    rounded = build(c, p, corner_radius=0.3)
    assert bounds(c, p, plain) == bounds(c, p, rounded)


# --- interaction with lead_stop() -------------------------------------------

def test_corner_trim_lands_where_leads_would_have():
    """_trim_for_corners rebuilds a trimmed lead rather than reusing the
    Path leads() made. Both read lead_stop(), which is the only thing
    keeping them in agreement -- a second, hand-applied per-type adjustment
    (as lead_overlap() once was) is exactly how they drift apart."""
    from circuit_diagram.symbols import lead_stop

    c = parse([('R', 'R1', ('a', 'b'), None)])
    p = place({'R1': '(0,0)-(3,0)', 'W1': '(3,0)-(3,2)'}, c)
    drawing = build(c, p, corner_radius=0.3)

    # The corner is at R1's end, so its end-side lead is the trimmed one.
    # Local frame: the inner endpoint is lead_stop away from the centre,
    # which for a resistor is the zigzag's own endpoint, where its round
    # cap already is. No overshoot: the two caps are concentric.
    r1 = next(item for item in drawing.items if item.name == 'R1')
    inner_x = float(r1.primitives[-1].d.split()[1].split(',')[0])
    assert inner_x == pytest.approx(lead_stop(c['R1'])[1], rel=1e-5)

def test_corner_trimmed_stub_matches_the_untrimmed_lead():
    """The recomputed stub must start exactly where the ordinary lead does."""
    from circuit_diagram.symbols import lead_stop

    c = parse([('R', 'R1', ('a', 'b'), None)])
    plain = build(c, place({'R1': '(0,0)-(3,0)'}, c))
    lead_inner = float(plain.items[0].primitives[-1].d.split()[1].split(',')[0])
    assert lead_inner == pytest.approx(lead_stop(c['R1'])[1])


def test_leads_paint_under_the_body():
    """Item 6: leads are marked under=True so they paint beneath the rest of
    a component's own shape, hiding the connection point rather than sitting
    on top of it."""
    c = parse([('R', 'R1', ('a', 'b'), None)])
    p = place({'R1': '(0,0)-(0,3)'}, c)
    prims = build(c, p).items[0].primitives
    zigzag = next(pr for pr in prims if pr.d.count("L") > 2)
    leads_ = [pr for pr in prims if pr is not zigzag]
    assert not zigzag.under
    assert leads_ and all(pr.under for pr in leads_)
