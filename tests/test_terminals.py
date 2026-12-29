"""Open terminals: ports, taps, and the grey run-out that reaches them."""
import pytest

from circuit_diagram.components import TYPES as COMPONENT_TYPES
from circuit_diagram.model import parse_netlist as parse
from circuit_diagram.layout import build
from circuit_diagram.network_layout import solve
from circuit_diagram.place import PlacementError, parse_placement as place
from circuit_diagram.style import (BLACK, GREY, GREY_TERMINAL_STROKE,
                                   NODE_RADIUS, PAPER, TERMINAL_RADIUS)

TERMINALS = ("port", "gport", "oport", "tap", "gtap", "otap")


def _figure(netlist, placement):
    circuit = parse(netlist)
    return circuit, place(placement, circuit)


# --- the types --------------------------------------------------------------

@pytest.mark.parametrize("name", TERMINALS)
def test_every_terminal_type_is_marked_as_one(name):
    """The flag, not the type name, is what the drawing code branches on."""
    assert COMPONENT_TYPES[name].open_terminal


@pytest.mark.parametrize("name,pins", [("port", 2), ("gport", 2),
                                       ("oport", 2), ("tap", 1), ("gtap", 1),
                                       ("otap", 1)])
def test_terminal_arity(name, pins):
    assert len(COMPONENT_TYPES[name].pins) == pins


@pytest.mark.parametrize("name,color", [("port", BLACK), ("gport", GREY),
                                        ("tap", BLACK), ("gtap", GREY),
                                        ("oport", BLACK), ("otap", BLACK)])
def test_terminal_colour(name, color):
    assert COMPONENT_TYPES[name].color == color


def _terminal(kind, pins):
    nodes = ('a',) if pins == 1 else ('a', 'b')
    seg = '(0,0)' if pins == 1 else '(0,0)-(3,0)'
    c, p = _figure([('R', 'R1', ('a', 'b'), None), (kind, 'T1', nodes, 'x')],
                   {'R1': '(0,0)-(3,0)', 'T1': seg})
    return [i for i in build(c, p).items if i.name == 'T1'][0].primitives


@pytest.mark.parametrize("kind,pins", [("port", 2), ("tap", 1)])
def test_a_black_terminal_is_a_junction_dot(kind, pins):
    """test20 and test21 mark their terminals with filled dots the same size as
    the junction dots in those figures -- and no lead."""
    prims = _terminal(kind, pins)
    assert len(prims) == pins
    assert all(c.r == NODE_RADIUS and c.fill == BLACK for c in prims)


@pytest.mark.parametrize("kind,pins,color", [
    ("gport", 2, GREY), ("gtap", 1, GREY), ("oport", 2, BLACK), ("otap", 1, BLACK)])
def test_an_open_terminal_is_a_hollow_ring(kind, pins, color):
    """test15's held-back port, and the same in black, filled as the page is."""
    prims = _terminal(kind, pins)
    assert len(prims) == pins
    assert all(c.r == TERMINAL_RADIUS and c.fill == PAPER
               and c.stroke == color and c.width == GREY_TERMINAL_STROKE
               for c in prims)


@pytest.mark.parametrize("kind", ["tap", "gtap", "otap"])
def test_a_tap_sits_exactly_at_its_point(kind):
    """No stub and no lead: the circle is drawn on the point itself."""
    c, p = _figure([('R', 'R1', ('a', 'b'), None), (kind, 'T1', ('a',), None)],
                   {'R1': '(0,0)-(3,0)', 'W': '(3,0)-(3,-2)', 'T1': '(3,-2)'})
    assert p['T1'].is_point
    item = [i for i in build(c, p).items if i.name == 'T1'][0]
    (ring,) = item.primitives
    assert (item.cx, item.cy) == pytest.approx((3.0, -2.0))
    assert (ring.cx, ring.cy) == pytest.approx((0.0, 0.0))


def test_a_tap_given_a_segment_is_refused():
    c = parse([('R', 'R1', ('a', 'b'), None), ('tap', 'T1', ('a',), None)])
    with pytest.raises(PlacementError, match="single point"):
        place({'R1': '(0,0)-(3,0)', 'T1': '(0,0)-(0,-1)'}, c)


def test_a_resistor_given_a_point_is_refused():
    c = parse([('R', 'R1', ('a', 'b'), None)])
    with pytest.raises(PlacementError, match="needs a segment"):
        place({'R1': '(0,0)'}, c)


def test_the_junction_a_tap_hangs_off_keeps_its_dot():
    """test12's V_o tap: the dot where its wire leaves the resistor column is
    drawn; only the tap's own point is left to the ring."""
    netlist = [('V', 'V1', ('t', 'g'), None), ('R', 'R1', ('t', 'm'), None),
               ('R', 'R2', ('m', 'g'), None), ('tap', 'T1', ('m',), None)]
    c, p = _figure(netlist, {'V1': '(0,0)-(0,6)', 'R1': '(3,0)-(3,3)',
                             'R2': '(3,3)-(3,6)', 'W_t': '(0,0)-(3,0)',
                             'W_b': '(0,6)-(3,6)', 'W_T': '(3,3)-(4,3)',
                             'T1': '(4,3)'})
    dots = {(round(d.cx, 6), round(d.cy, 6)) for d in build(c, p).dots}
    assert (3.0, 3.0) in dots
    assert (4.0, 3.0) not in dots


def test_no_junction_dot_is_painted_over_a_terminal():
    """A dot on top would hide the ring entirely."""
    netlist = [('V', 'V1', ('t', 'g'), None), ('R', 'R1', ('t', 'g'), None),
               ('port', 'P1', ('t', 'g'), None)]
    c, p = _figure(netlist, {'V1': '(0,0)-(0,6)', 'R1': '(3,0)-(3,6)',
                             'P1': '(6,0)-(6,6)',
                             'W_t': '(0,0)-(6,0)', 'W_b': '(0,6)-(6,6)'})
    drawing = build(c, p)
    corners = {(round(d.cx, 6), round(d.cy, 6)) for d in drawing.dots}
    assert (6.0, 0.0) not in corners and (6.0, 6.0) not in corners


# --- the grey run-out -------------------------------------------------------

def _strokes(drawing, name):
    return {prim.stroke for item in drawing.items if item.name == name
            for prim in item.primitives}


def test_grey_reaches_from_the_terminal_to_the_intersection():
    """test15 holds its port back and greys the whole run-out, no further."""
    netlist = [('V', 'V1', ('t', 'g'), None), ('R', 'R1', ('t', 'g'), None),
               ('gport', 'P1', ('t', 'g'), None)]
    c, p = _figure(netlist, {
        'V1': '(0,0)-(0,6)', 'R1': '(3,0)-(3,6)', 'P1': '(7,0)-(7,6)',
        'W_left': '(0,0)-(3,0)', 'W_out': '(3,0)-(7,0)',
        'W_bl': '(0,6)-(3,6)', 'W_bout': '(3,6)-(7,6)',
    })
    drawing = build(c, p)
    assert _strokes(drawing, 'W_out') == {GREY}        # terminal -> junction
    assert _strokes(drawing, 'W_bout') == {GREY}
    assert _strokes(drawing, 'W_left') == {BLACK}      # past it, still black
    assert _strokes(drawing, 'W_bl') == {BLACK}


def test_a_black_port_greys_nothing():
    netlist = [('V', 'V1', ('t', 'g'), None), ('R', 'R1', ('t', 'g'), None),
               ('port', 'P1', ('t', 'g'), None)]
    c, p = _figure(netlist, {
        'V1': '(0,0)-(0,6)', 'R1': '(3,0)-(3,6)', 'P1': '(7,0)-(7,6)',
        'W_out': '(3,0)-(7,0)', 'W_bout': '(3,6)-(7,6)',
        'W_left': '(0,0)-(3,0)', 'W_bl': '(0,6)-(3,6)',
    })
    drawing = build(c, p)
    assert _strokes(drawing, 'W_out') == {BLACK}


def test_a_grey_tap_leaves_its_wire_black():
    """Only a two-pin gport greys a run-out; a gtap is a ring on a black wire."""
    netlist = [('V', 'V1', ('t', 'g'), None), ('gtap', 'T1', ('t',), None)]
    c, p = _figure(netlist, {
        'V1': '(0,0)-(0,6)',
        'W_up': '(0,0)-(0,-3)', 'W_over': '(0,-3)-(4,-3)', 'T1': '(4,-3)',
    })
    drawing = build(c, p)
    assert _strokes(drawing, 'W_over') == {BLACK}
    assert _strokes(drawing, 'W_up') == {BLACK}


def test_grey_runs_through_a_corner_but_stops_at_a_component():
    """A degree-2 bend is still the same run; a component ends it."""
    netlist = [('V', 'V1', ('t', 'g'), None), ('gport', 'P1', ('t', 'g'), None)]
    c, p = _figure(netlist, {
        'V1': '(0,0)-(0,6)', 'P1': '(4,-3)-(4,6)',
        'W_up': '(0,0)-(0,-3)', 'W_over': '(0,-3)-(4,-3)',
        'W_b': '(0,6)-(4,6)',
    })
    drawing = build(c, p)
    assert _strokes(drawing, 'W_over') == {GREY}
    assert _strokes(drawing, 'W_up') == {GREY}       # carried round the bend
    assert _strokes(drawing, 'V1') != {GREY}         # the source is not


def test_grey_stops_at_the_first_junction_along_a_single_rail():
    """test12: each rail is one wire with branches meeting it mid-way. Only
    the stretch from the last branch out to the port is grey."""
    netlist = [('V', 'V1', ('t', 'g'), None), ('R', 'R1', ('t', 'g'), None),
               ('gport', 'P1', ('t', 'g'), None)]
    c, p = _figure(netlist, {
        'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)', 'P1': '(6,0)-(6,3)',
        'W_top': '(0,0)-(6,0)', 'W_bot': '(0,3)-(6,3)',
    })
    drawing = build(c, p)
    assert _strokes(drawing, 'W_top') == {BLACK}
    assert _strokes(drawing, 'W_bot') == {BLACK}
    assert _strokes(drawing, 'W_top~out') == {GREY}
    assert _strokes(drawing, 'W_bot~out') == {GREY}


# --- automatic placement ----------------------------------------------------

def test_a_tap_does_not_drag_its_net_to_the_ground_rail():
    """Only a gnd marks the reference node. A tap marks a terminal and says
    nothing about which way up the figure goes."""
    netlist = [('V', 'V1', ('t', 'g'), None), ('R', 'R1', ('t', 'g'), None),
               ('gnd', 'G1', ('g',), None), ('tap', 'T1', ('t',), 'a')]
    circuit = parse(netlist)
    placements = place(solve(circuit), circuit)
    ground = placements['G1'].start
    tap = placements['T1'].start
    assert ground.y > tap.y, "the ground should sit below the tap, not beside it"
