"""Physical-unit conversion, and the hand-set design values it feeds."""
import math
import pytest

from circuit_diagram import parse_netlist as parse
from circuit_diagram.layout import build
from circuit_diagram.place import parse_placement as place
from circuit_diagram.style import (
    CAP_BOW, CAP_GAP, CAP_GAP_STRAIGHT, CAP_STROKE, GROUND_BAR_1,
    GROUND_SHIFT, PX_PER_MM, SCALE, STROKE, mm,
)
from circuit_diagram.symbols import Circle, Path, lead_stop


def _prims(comp_type, name='X1', nodes=('a', 'b'), segment='(0,0)-(0,3)'):
    c = parse([(comp_type, name, nodes, None)])
    return build(c, place({name: segment}, c)).items[0].primitives


def _comp(comp_type, nodes=('a', 'b')):
    return parse([(comp_type, 'X1', nodes, None)])['X1']


def _prims_of_opamp():
    """An op-amp's primitives. It is placed by an OpAmp, not by a segment."""
    from circuit_diagram.opamp import OpAmp

    c = parse([('opamp', 'U1', ('a', 'b', 'c'), None)])
    return build(c, place({'U1': OpAmp(at='(0,0)')}, c)).items[0].primitives


def test_mm_round_trips_through_scale():
    """0.57mm must render as the same SVG px no matter how SCALE is chosen."""
    assert mm(0.57) * SCALE == pytest.approx(0.57 * 96.0 / 25.4)


def test_mm_is_the_css_definition():
    """1in = 96px = 25.4mm -- the same convention Inkscape uses for a
    unitless document, which is how elements_v1/elements_v2 were authored."""
    assert PX_PER_MM == pytest.approx(96.0 / 25.4)


@pytest.mark.parametrize("comp_type", ['I', 'i'])
def test_arrowhead_is_fill_only(comp_type):
    """A stroke on top of a fill grows outward from the centreline, worst at
    the miter corners, making the rendered base wider than its mathematical
    span. Fill-only (width=0) makes the rendered shape exactly its
    mathematical one; linejoin then has no visible effect either way."""
    head = next(p for p in _prims(comp_type)
                if isinstance(p, Path) and p.d.count("L") == 2)
    assert head.width == 0
    assert head.fill != "none"


def test_resistor_zigzag_peaks_are_round():
    """Overrides the earlier book-matching bevel joins, per explicit request
    that the zigzag's peaks be rounded rather than sharp."""
    zigzag = next(p for p in _prims('R')
                  if isinstance(p, Path) and p.d.count("L") > 2)
    assert zigzag.linejoin == "round"


# --- capacitor: gap, and where the bow attaches -----------------------------

def test_plain_capacitor_gap_wider_than_polarized():
    """A curved plate visually fills some of a gap, so two straight plates
    need the wider spacing to read the same."""
    plain_gap = float(_prims('C')[0].d.split()[1].split(',')[0])
    polar_gap = float(_prims('Cpol')[0].d.split()[1].split(',')[0])
    assert abs(plain_gap) == pytest.approx(CAP_GAP_STRAIGHT / 2.0)
    assert abs(polar_gap) == pytest.approx(CAP_GAP / 2.0)
    assert abs(plain_gap) > abs(polar_gap)


def test_both_capacitors_share_one_plate_stroke():
    plain = next(p for p in _prims('C') if isinstance(p, Path))
    polar = next(p for p in _prims('Cpol') if isinstance(p, Path))
    assert plain.width == pytest.approx(CAP_STROKE)
    assert polar.width == pytest.approx(CAP_STROKE)


def test_polarized_capacitor_bows_toward_the_straight_plate():
    """The control point sits inboard of the curve's endpoints, so the plate
    dips toward the gap rather than away from it."""
    curve = next(p for p in _prims('Cpol') if isinstance(p, Path) and "Q" in p.d)
    toks = curve.d.replace(",", " ").split()
    endpoint_x, control_x = float(toks[1]), float(toks[4])
    assert endpoint_x > 0             # sanity: this is the n-side (+gap) plate
    assert control_x < endpoint_x     # bows TOWARD the gap/straight plate
    # %g round-trips the path to 6 significant digits.
    assert endpoint_x - control_x == pytest.approx(CAP_BOW, rel=1e-5)


def test_polarized_capacitor_bow_meets_its_lead_at_the_plate_line():
    """The bow is centred on the nominal plate line, so its vertex -- the only
    point a lead can attach to -- lands exactly where the lead ends. Before
    this, the vertex sat CAP_BOW/2 inboard of the lead, leaving a hole."""
    prims = _prims('Cpol')
    curve = next(p for p in prims if isinstance(p, Path) and "Q" in p.d)
    toks = curve.d.replace(",", " ").split()
    p0x, cx, p2x = float(toks[1]), float(toks[4]), float(toks[6])
    vertex = 0.25 * p0x + 0.5 * cx + 0.25 * p2x   # the Q curve at t = 0.5
    assert vertex == pytest.approx(CAP_GAP / 2.0)
    # The lead stops STROKE/2 short of the vertex, so its round cap's ink tip
    # lands on the curve's own centreline -- see the edge-joint tests.
    lead_inner = float(prims[-1].d.split()[1].split(',')[0])
    assert lead_inner == pytest.approx(vertex + STROKE / 2.0, rel=1e-4)


# --- inductor: single merged path -------------------------------------------

def test_inductor_body_is_one_primitive():
    """Jog + coil + jog is one continuous path, so there is no internal seam
    between the jog and the coil. Leads are still their own two Paths."""
    prims = _prims('L')
    assert len(prims) == 3  # body + 2 leads
    assert "A" in prims[0].d and prims[0].d.count("L") == 2
    assert all("A" not in p.d and p.d.count("L") == 1 for p in prims[1:])


# --- ground: stub stops at the first bar ------------------------------------

def test_ground_stub_stops_at_first_bar_not_past_it():
    """GROUND_SHIFT moved the bars away from the circuit; the connecting stub
    must track that move, not still run the segment's full length -- otherwise
    the wire visibly continues past bar1 (and bar2)."""
    length = 0.8
    prims = _prims('gnd', name='G1', nodes=('a',), segment=f'(0,0)-(0,{length})')
    stub = prims[0]
    stub_end = float(stub.d.replace(",", " ").split()[4])

    def bar_length(p):
        # "M x,-h L x,h" -- tokens [M, x, -h, L, x, h]; length is h - (-h).
        toks = p.d.replace(",", " ").split()
        return float(toks[5]) - float(toks[2])

    # %g round-trips to 6 significant digits; doubling (h - (-h)) doubles that
    # rounding error, so the default (tighter) approx tolerance is too strict.
    bar1 = next(p for p in prims[1:]
                if bar_length(p) == pytest.approx(GROUND_BAR_1, rel=1e-4))
    bar1_x = float(bar1.d.replace(",", " ").split()[1])
    assert stub_end == pytest.approx(bar1_x)
    assert stub_end < length / 2.0   # stops short of the nominal segment end
    # Every line end is round now, the stub included: its outer end is a wire
    # terminus, and its inner end lands on bar 1, whose own STROKE band covers
    # the cap's STROKE/2 reach exactly.
    assert bar1.linecap == "round"
    assert stub.linecap == "round"
    assert GROUND_SHIFT > 0


# --- the joint contract ------------------------------------------------------

ALL_TYPES = ['R', 'L', 'C', 'Cpol', 'V', 'I', 'v', 'i', 'square', 'xbox',
             'amp', 'switch']


@pytest.mark.parametrize("comp_type", ['R', 'L'])
def test_resistor_and_inductor_ends_are_round(comp_type):
    """Both leads round-capped, and the body path too, so the degenerate
    segment-length == body-length case (no leads at all) still reads right."""
    assert all(p.linecap == "round" for p in _prims(comp_type))


@pytest.mark.parametrize("comp_type", ['R', 'L'])
def test_body_and_lead_round_caps_are_concentric(comp_type):
    """The rule: the centre of the component's round end and the centre of the
    wire's round end are the same point. Exact here because the wire and both
    body paths are stroked at the same STROKE, so the two caps are identical
    discs -- no seam to hide and no overshoot into the body. This replaced a
    STROKE/2 `overlap` that pushed the lead half a stroke past the body."""
    prims = _prims(comp_type)
    body, start_lead, end_lead = prims[0], prims[-2], prims[-1]
    body_start = float(body.d.split()[1].split(',')[0])
    body_end = float(body.d.split()[-1].split(',')[0])
    assert float(start_lead.d.split()[3].split(',')[0]) == pytest.approx(
        body_start, rel=1e-5)
    assert float(end_lead.d.split()[1].split(',')[0]) == pytest.approx(
        body_end, rel=1e-5)
    assert lead_stop(_comp(comp_type)) == pytest.approx((-body_start, body_end),
                                                        rel=1e-5)
    assert body.linecap == start_lead.linecap == end_lead.linecap == "round"
    assert body.width == start_lead.width == STROKE


@pytest.mark.parametrize("comp_type", ALL_TYPES)
def test_every_lead_is_round_capped(comp_type):
    leads = [p for p in _prims(comp_type) if p.under]
    assert len(leads) == 2
    assert all(p.linecap == "round" for p in leads)


# --- the edge-joint margin --------------------------------------------------

#: (type, the outline's own centreline offset, the outline's stroke width).
EDGE_JOINTS = [
    ('V', 'SOURCE_RADIUS', 'STROKE'),
    ('I', 'SOURCE_RADIUS', 'STROKE'),
    ('square', None, 'STROKE'),
    ('xbox', None, 'STROKE'),
    ('amp', None, 'STROKE_AMP'),          # the back edge; the apex differs
    ('C', 'CAP_GAP_STRAIGHT_HALF', 'CAP_STROKE'),
    ('Cpol', 'CAP_GAP_HALF', 'CAP_STROKE'),
]


def _boundary(name):
    """Where the body's own outline runs, in the local frame."""
    import circuit_diagram.style as st
    if name is None:
        return st.BODY_LENGTH / 2.0
    return {
        'SOURCE_RADIUS': st.SOURCE_RADIUS,
        'CAP_GAP_STRAIGHT_HALF': st.CAP_GAP_STRAIGHT / 2.0,
        'CAP_GAP_HALF': st.CAP_GAP / 2.0,
    }[name]


@pytest.mark.parametrize("comp_type,boundary_name,stroke_name", EDGE_JOINTS)
def test_edge_joint_leaves_half_the_body_stroke_as_cover(
        comp_type, boundary_name, stroke_name):
    """A round cap carries ink STROKE/2 past its own endpoint. That has to land
    on the outline's CENTRELINE, not on its far face.

    Every one of these bodies is fill="none", so past the far face is bare
    background: a cap landing there shows the wire poking through into the
    component's interior. That is exactly the regression this pins -- the leads
    were round-capped without being held out, which spent the whole margin the
    earlier butt cap used to leave.

    Only joints that are genuinely a flat edge, only `body_stroke` thick,
    belong here. See test_deep_joints_need_no_hold_out for the ones that do
    not -- misclassifying one of those is how the diamond got pulled short of
    its own point."""
    import circuit_diagram.style as st
    boundary = _boundary(boundary_name)
    body_stroke = getattr(st, stroke_name)

    tip = lead_stop(_comp(comp_type))[0] - STROKE / 2.0
    assert tip == pytest.approx(boundary)                  # on the centreline
    assert tip - (boundary - body_stroke / 2.0) == pytest.approx(
        body_stroke / 2.0)                                 # cover to the far face
    assert tip > boundary - body_stroke / 2.0              # never past it


def test_deep_joints_need_no_hold_out():
    """A diamond vertex and a switch contact are not flat edges, and holding
    their leads out makes them worse, not better.

    At a 90 deg vertex the two arms' bands overlap, so the ink runs `t/sin 45`
    = 1.41 t deep instead of a flat edge's t -- the cap is covered with room to
    spare where it is. A switch lead ends at the middle of a filled contact.
    Held out, the diamond's wire visibly stops short of its own point and the
    switch's margin drops from 0.0150 to 0.0026."""
    import math
    from circuit_diagram.style import DIAMOND_HALF
    from circuit_diagram.symbols import SWITCH_CONTACT, SWITCH_HALF

    r = STROKE / 2.0
    assert lead_stop(_comp('v'))[0] == pytest.approx(DIAMOND_HALF)
    assert lead_stop(_comp('switch'))[0] == pytest.approx(SWITCH_HALF)

    # Diamond: at the vertex the cap is r tall and the arms cover r/cos 45.
    arms = r / math.cos(math.pi / 4)
    assert r < arms                       # covered, with 0.0124 to spare

    # Switch: the cap's furthest corner from the contact centre, against the
    # radius of the white fill.
    assert math.hypot(0.0, r) < SWITCH_CONTACT - r


@pytest.mark.parametrize("comp_type", ['R', 'L'])
def test_round_ended_bodies_are_exempt_from_the_hold_out(comp_type):
    """R and L end in their own round cap, stroked at the same STROKE as the
    wire, so the two caps are concentric and merge into one disc. Holding these
    out "for consistency" would break the joint that rule exists to make."""
    prims = _prims(comp_type)
    body_end = float(prims[0].d.split()[-1].split(',')[0])
    assert lead_stop(_comp(comp_type)) == pytest.approx((body_end, body_end),
                                                        rel=1e-5)


def test_amplifier_treats_its_two_ends_differently():
    """A triangle is not symmetric. The back edge is a plain perpendicular
    joint and holds its lead out like any other edge; the apex is an angled
    joint and takes the opposite remedy."""
    from circuit_diagram.style import BODY_LENGTH
    from circuit_diagram.symbols import _AMP_APEX_INSET

    back, apex = lead_stop(_comp('amp'))
    assert back == pytest.approx(BODY_LENGTH / 2.0 + STROKE / 2.0)
    assert apex == pytest.approx(BODY_LENGTH / 2.0 - _AMP_APEX_INSET)
    assert back > BODY_LENGTH / 2.0 > apex


def test_amplifier_apex_inset_stays_inside_its_safe_window():
    """Too little and the wire is still wider than the arms at the apex, so the
    notch survives; too much and the cap's ink runs past where the arms' inner
    edges converge and black leaks into the open notch. Bounds recomputed here
    from the constants, not hard-coded."""
    import math
    from circuit_diagram.style import BODY_LENGTH, STROKE_AMP
    from circuit_diagram.symbols import _AMP_APEX_INSET

    a = math.atan2(BODY_LENGTH / 2.0, BODY_LENGTH)   # apex half-angle
    hw, t = STROKE / 2.0, STROKE_AMP / 2.0
    lower = (hw - t / math.cos(a)) / math.tan(a)
    upper = t / math.sin(a) - hw
    assert lower < _AMP_APEX_INSET < upper
    assert _AMP_APEX_INSET == pytest.approx((lower + upper) / 2.0, rel=1e-3)


# --- amplifier ---------------------------------------------------------------

def test_op_amp_outline_is_stroked_like_the_wire_it_covers():
    """The op-amp parts company with the amplifier here. Its inputs are held
    out by half a stroke, so each wire's round cap stops on the outline's
    centreline -- which only covers the cap if the outline is at least as thick
    as the wire. The amplifier keeps op.svg's thinner outline, so the two
    cannot share a constant."""
    from circuit_diagram.opamp import OpAmp, geometry
    from circuit_diagram.style import OPAMP_SIZE, STROKE_AMP

    triangle = next(p for p in _prims_of_opamp() if p.d.endswith("Z"))
    assert triangle.width == pytest.approx(STROKE)
    assert triangle.linejoin == "round"              # the apex covers its cap
    assert STROKE_AMP < STROKE                       # the amplifier's, untouched

    inp = geometry(OpAmp(at='(0,0)'))['inp'][0]
    assert inp == pytest.approx(-(OPAMP_SIZE / 2.0 + STROKE / 2.0))


def test_amplifier_triangle_corners_are_round():
    """linejoin rounds all three corners by half a stroke width without moving
    the path, so the apex stays exactly where the output lead attaches."""
    triangle = next(p for p in _prims('amp')
                    if isinstance(p, Path) and p.d.endswith("Z"))
    assert triangle.linejoin == "round"


# --- switch ------------------------------------------------------------------

def test_switch_contacts_are_solid_white_and_painted_last():
    """Contacts must come after the blade in the list and after the leads in
    paint order, or the black ink runs into the middle of the white circle."""
    prims = _prims('switch')
    contacts = [p for p in prims if isinstance(p, Circle)]
    assert len(contacts) == 2
    assert all(p.fill == "#ffffff" for p in contacts)
    body = [p for p in prims if not p.under]
    assert body[1:] == contacts          # blade first, then the contacts


def test_switch_blade_is_anchored_at_the_contact_centre():
    from circuit_diagram.symbols import SWITCH_HALF
    blade = next(p for p in _prims('switch')
                 if isinstance(p, Path) and not p.under)
    assert float(blade.d.split()[1].split(',')[0]) == pytest.approx(-SWITCH_HALF)
    # Free tip, so it gets a round end like any other exposed line.
    assert blade.linecap == "round"


def test_lead_stop_is_the_only_definition_of_a_leads_inner_end():
    """Every builder passes lead_stop(comp) to leads(), so the value corner
    rounding recomputes from cannot drift from what was drawn."""
    for comp_type in ALL_TYPES:
        prims = _prims(comp_type)
        stops = lead_stop(_comp(comp_type))
        start_inner = -float(prims[-2].d.split()[3].split(',')[0])
        end_inner = float(prims[-1].d.split()[1].split(',')[0])
        assert (start_inner, end_inner) == pytest.approx(stops, rel=1e-5),             comp_type


# --- diagonal components ----------------------------------------------------

def test_a_diagonal_edge_is_one_grid_cell_each_way():
    """The rule: a diagonal spans one orthogonal grid cell in each axis, so the
    edge is grid x sqrt(2) and lands on grid points; the body does not change."""
    from circuit_diagram import Diagram
    from circuit_diagram.autoplace import PITCH as G

    figure = Diagram([('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('b', 'a'), None)],
                     {'R1': f'(0,0)-({G:g},{G:g})', 'R2': f'({G:g},{G:g})-(0,-9)'})
    assert figure.placements['R1'].length == pytest.approx(G * math.sqrt(2.0))


def test_a_diagonal_component_is_drawn_at_the_same_size_as_an_orthogonal_one():
    """The body never scales with its segment, at any angle -- a longer edge
    only means more wire either side."""
    from circuit_diagram import Diagram
    from circuit_diagram.autoplace import PITCH as G

    def body(segment, other):
        figure = Diagram([('R', 'R1', ('a', 'b'), None),
                          ('R', 'R2', ('b', 'a'), None)],
                         {'R1': segment, 'R2': other})
        item = next(i for i in figure.build().items if i.name == 'R1')
        zig = next(p for p in item.primitives if not p.under)
        xs = [float(t.split(',')[0]) for t in zig.d.split() if ',' in t]
        ys = [float(t.split(',')[1]) for t in zig.d.split() if ',' in t]
        return max(xs) - min(xs), max(ys) - min(ys)

    flat = body(f'(0,0)-({G:g},0)', f'({G:g},0)-(0,-9)')
    diagonal = body(f'(0,0)-({G:g},{G:g})', f'({G:g},{G:g})-(0,-9)')
    assert flat == pytest.approx(diagonal)
