"""Mesh-current loops and wire-current arrows."""
import pytest

from circuit_diagram import Current, Mesh, Voltage
from circuit_diagram.model import parse_netlist as parse
from circuit_diagram.annotate import CURRENT_SPOTS
from circuit_diagram.layout import build
from circuit_diagram.place import parse_placement as place
from circuit_diagram.style import (CURRENT_MARK_LENGTH, MESH, MESH_RADIUS)

NETLIST = [('R', 'R1', ('a', 'b'), None), ('V', 'V1', ('a', 'b'), None)]
PLACEMENT = {'R1': '(0,0)-(6,0)', 'V1': '(0,4)-(6,4)',
             'W1': '(0,0)-(0,4)', 'W2': '(6,0)-(6,4)'}


def figure(annotations):
    circuit = parse(NETLIST)
    return build(circuit, place(PLACEMENT, circuit), annotations=annotations)


def head(drawing):
    """The one filled triangle an arrow contributes."""
    return [s for s in drawing.overlay if s.fill and s.fill != "none"][0]


def tip_of(path_d):
    """The first point of an arrowhead path is its tip."""
    first = path_d.split()[1]
    return tuple(float(v) for v in first.split(","))


# --- mesh loops -------------------------------------------------------------

def test_a_mesh_loop_is_drawn_at_its_centre_with_the_label_inside():
    drawing = figure([Mesh((3.0, 2.0), 'I_1')])
    assert len(drawing.overlay) == 1
    loop = drawing.overlay[0]
    assert loop.fill == MESH and loop.stroke == MESH
    label = drawing.labels[-1]
    # The label's box straddles the centre it was given.
    assert label.bx < 3.0 < label.bx + label.bw
    assert label.by < 2.0 < label.by + label.bh


def _span(d):
    xs = [float(t.split(",")[0]) for t in d.split() if "," in t]
    return max(xs) - min(xs)


def test_a_mesh_loop_scales_with_its_radius():
    """The art is one drawn shape, not a circle, so it is near enough two radii
    across rather than exactly -- but it scales exactly."""
    small = _span(figure([Mesh((3.0, 2.0), 'I_1', radius=0.5)]).overlay[0].d)
    big = _span(figure([Mesh((3.0, 2.0), 'I_1', radius=1.0)]).overlay[0].d)
    assert big == pytest.approx(2.0 * small)
    assert 0.9 <= big / 2.0 <= 1.0


def test_turning_the_other_way_mirrors_the_loop():
    cw = figure([Mesh((3.0, 2.0), 'I_1')]).overlay[0].d
    ccw = figure([Mesh((3.0, 2.0), 'I_1', direction='ccw')]).overlay[0].d
    assert cw != ccw
    # Mirrored in x about the centre, so the two spans match.
    span = lambda d: sorted(float(t.split(",")[0]) for t in d.split() if "," in t)
    assert span(cw)[0] == pytest.approx(6.0 - span(ccw)[-1], abs=1e-6)


def test_the_default_radius_is_the_measured_one():
    default = figure([Mesh((3.0, 2.0), 'I_1')]).overlay[0].d
    spelt_out = figure([Mesh((3.0, 2.0), 'I_1', radius=MESH_RADIUS)]).overlay[0].d
    assert default == spelt_out


def test_a_mesh_direction_must_be_cw_or_ccw():
    with pytest.raises(ValueError, match="'cw' or 'ccw'"):
        figure([Mesh((3.0, 2.0), 'I_1', direction='widdershins')])


# --- current arrows ---------------------------------------------------------

def test_an_arrow_points_from_p_to_n_by_default():
    """The netlist's own pin order, as Voltage already follows."""
    forward = figure([Current('R1', 'i')])
    backward = figure([Current('R1', 'i', toward='p')])
    assert tip_of(head(forward).d)[0] > tip_of(head(backward).d)[0]


def test_an_arrow_is_filled_not_stroked():
    """A stroke on a fill widens the base past the measurement."""
    arrow = head(figure([Current('W1', 'i')]))
    assert arrow.width == 0
    assert arrow.fill == arrow.stroke


def test_the_arrow_is_the_measured_size():
    arrow = head(figure([Current('W1', 'i')]))
    ys = [float(t.split(",")[1]) for t in arrow.d.split() if "," in t]
    assert max(ys) - min(ys) == pytest.approx(CURRENT_MARK_LENGTH, abs=1e-9)


@pytest.mark.parametrize("at", [1, 2, 3])
def test_a_wire_takes_all_three_spots(at):
    drawing = figure([Current('W1', 'i', spot=at)])
    assert head(drawing)


def test_the_three_spots_run_p_to_n_along_the_wire():
    ys = [tip_of(head(figure([Current('W1', 'i', spot=at)])).d)[1]
          for at in (1, 2, 3)]
    assert ys[0] < ys[1] < ys[2]        # W1 runs (0,0) -> (0,4), downward


@pytest.mark.parametrize("at", ['p', 'n'])
def test_a_component_takes_its_two_leads(at):
    drawing = figure([Current('R1', 'i', spot=at)])
    assert head(drawing)


def test_a_leads_arrow_clears_the_body():
    """R1 runs (0,0)-(6,0); a 0.78 body sits over 2.61..3.39."""
    p_tip = tip_of(head(figure([Current('R1', 'i', spot='p')])).d)[0]
    n_tip = tip_of(head(figure([Current('R1', 'i', spot='n')])).d)[0]
    assert p_tip < 2.61
    assert n_tip > 3.39


def test_the_default_spot_is_the_lead_the_arrow_points_at():
    """So an arrow never points back into the body it has just left."""
    assert (tip_of(head(figure([Current('R1', 'i')])).d)
            == tip_of(head(figure([Current('R1', 'i', spot='n')])).d))
    assert (tip_of(head(figure([Current('R1', 'i', toward='p')])).d)
            == tip_of(head(figure([Current('R1', 'i', spot='p', toward='p')])).d))


def test_the_middle_of_a_component_is_refused():
    with pytest.raises(ValueError, match="where its R body is drawn"):
        figure([Current('R1', 'i', spot=2)])


def test_a_wire_has_no_leads_to_name():
    with pytest.raises(ValueError, match="is a wire, which has none"):
        figure([Current('W1', 'i', spot='p')])


def test_an_unknown_spot_is_refused():
    with pytest.raises(ValueError, match="must be one of"):
        figure([Current('W1', 'i', spot=4)])


def test_an_unknown_direction_is_refused():
    with pytest.raises(ValueError, match="has no pin 'x'; its pins are 'p', 'n'"):
        figure([Current('W1', 'i', toward='x')])


def test_an_arrow_must_name_something_placed():
    with pytest.raises(KeyError, match="not in the figure"):
        figure([Current('nope', 'i')])


def test_every_listed_spot_works_somewhere():
    """CURRENT_SPOTS is the documented vocabulary; none of it is dead."""
    for spot in CURRENT_SPOTS:
        target = 'W1' if spot in (1, 2, 3) else 'R1'
        assert head(figure([Current(target, 'i', spot=spot)]))


# --- the three kinds together -----------------------------------------------

def test_annotations_of_every_kind_share_one_drawing():
    drawing = figure([Voltage('R1', 'v', side='above'),
                      Mesh((3.0, 2.0), 'I_1'),
                      Current('W1', 'i')])
    assert len(drawing.overlay) == 3 + 1 + 1      # marks, loop, arrow
    names = {t.name for t in drawing.labels}
    assert {'R1-v', 'W1-i'} <= names


def test_an_object_that_is_not_an_annotation_is_refused():
    with pytest.raises(TypeError, match="unsupported annotation"):
        figure(["not an annotation"])


# --- a voltage column placed by hand, and on a port ----------------------------

TALL = [('V', 'V1', ('t', 'g'), None), ('R', 'R1', ('t', 'g'), None),
        ('gport', 'P1', ('t', 'g'), None)]
TALL_AT = {'V1': '(0,0)-(0,4)', 'R1': '(3,0)-(3,4)', 'P1': '(6,0)-(6,4)',
           'W_t': '(0,0)-(6,0)', 'W_b': '(0,4)-(6,4)'}


def _plus_x(drawing):
    """x of the + mark's upright stroke: ``M x,y0 L x,y1``."""
    d = drawing.overlay[1].d
    return float(d.split()[1].split(",")[0])


def _tall(*annotations, scale=1.0):
    from circuit_diagram import Diagram
    return Diagram(TALL, TALL_AT, annotations=annotations,
                   component_scale=scale)


def test_an_offset_puts_the_column_that_far_from_the_axis():
    """test10 centres V_b in a square by naming the distance outright."""
    right = _tall(Voltage('R1', 'v', side='right', distance=1.5)).build()
    left = _tall(Voltage('R1', 'v', side='left', distance=1.5)).build()
    assert _plus_x(right) == pytest.approx(4.5)
    assert _plus_x(left) == pytest.approx(1.5)


def test_a_port_column_sits_on_the_line_through_its_rings():
    """test12 and test15 set a port's marks and label right on the rings."""
    drawing = _tall(Voltage('P1', 'V_o', side='right')).build()
    assert _plus_x(drawing) == pytest.approx(6.0)
    label = next(t for t in drawing.labels if t.name == 'P1-v')
    x0, _, x1, _ = label.bounds()
    assert (x0 + x1) / 2 == pytest.approx(6.0, abs=1e-6)


def test_an_offset_overrides_the_port_rule_too():
    drawing = _tall(Voltage('P1', 'V_o', side='right', distance=0.8)).build()
    assert _plus_x(drawing) == pytest.approx(6.8)


def test_an_offset_moves_with_the_grid():
    drawing = _tall(Voltage('R1', 'v', side='right', distance=1.5),
                    scale=1.5).build()
    assert _plus_x(drawing) == pytest.approx(4.5 / 1.5)


# --- Note: free text at a point ------------------------------------------------

def _note_box(side, at=(3.0, 0.0), scale=1.0):
    from circuit_diagram import Note
    drawing = _tall(Note(at, 'x', side=side), scale=scale).build()
    return next(t for t in drawing.labels if t.name.startswith('note')).bounds()


def test_a_note_draws_only_its_text():
    from circuit_diagram import Note
    drawing = _tall(Note((3.0, 0.0), 'x')).build()
    assert drawing.overlay == []
    assert any(t.name.startswith('note') for t in drawing.labels)


@pytest.mark.parametrize("side", ["above", "below", "left", "right"])
def test_a_note_stands_off_its_point_on_its_side(side):
    from circuit_diagram.annotate import NOTE_GAP
    x0, y0, x1, y1 = _note_box(side)
    edge = {"above": -y1, "below": y0, "left": 3.0 - x1, "right": x0 - 3.0}
    assert edge[side] == pytest.approx(NOTE_GAP)


def test_a_centred_note_is_centred_on_its_point():
    x0, y0, x1, y1 = _note_box("center", at=(3.0, 2.0))
    assert ((x0 + x1) / 2, (y0 + y1) / 2) == pytest.approx((3.0, 2.0))


def test_an_unknown_note_side_is_refused():
    with pytest.raises(ValueError, match="note side"):
        _note_box("under")


def test_a_note_moves_with_the_grid():
    x0, y0, x1, y1 = _note_box("center", at=(3.0, 3.0), scale=1.5)
    assert ((x0 + x1) / 2, (y0 + y1) / 2) == pytest.approx((2.0, 2.0))


def test_a_note_and_an_offset_survive_a_schematic_round_trip():
    from circuit_diagram import Note
    from circuit_diagram.schematic import load_schematic, to_schematic
    fig = _tall(Voltage('R1', 'v', side='right', distance=1.5),
                Note((3.0, 0.0), ('x', 'node'), side='above'))
    notes = load_schematic(to_schematic(fig))["annotations"]
    assert notes == fig.annotations


# --- which end the + goes at ---------------------------------------------------

def _plus_y(drawing):
    """y of the + mark's upright stroke midpoint: ``M x,y0 L x,y1``."""
    parts = drawing.overlay[1].d.split()
    return (float(parts[1].split(",")[1]) + float(parts[3].split(",")[1])) / 2


def _minus_y(drawing):
    return float(drawing.overlay[2].d.split()[1].split(",")[1])


def test_the_plus_goes_at_the_first_pin_by_default():
    drawing = _tall(Voltage('R1', 'v', side='right')).build()
    assert _plus_y(drawing) < _minus_y(drawing)      # R1 runs (3,0) -> (3,4)


def test_plus_n_puts_the_plus_at_the_second_pin():
    default = _tall(Voltage('R1', 'v', side='right')).build()
    turned = _tall(Voltage('R1', 'v', side='right', plus='n')).build()
    assert _plus_y(turned) > _minus_y(turned)
    assert _plus_y(turned) == pytest.approx(_minus_y(default))
    label = [t for t in turned.labels if t.name == 'R1-v'][0]
    same = [t for t in default.labels if t.name == 'R1-v'][0]
    assert label.bounds() == pytest.approx(same.bounds())


def test_an_unknown_plus_is_refused():
    with pytest.raises(ValueError, match="voltage plus"):
        _tall(Voltage('R1', 'v', plus='x')).build()


def test_plus_survives_a_schematic_round_trip():
    from circuit_diagram.schematic import load_schematic, to_schematic
    fig = _tall(Voltage('R1', 'v', side='right', plus='n'))
    data = to_schematic(fig)
    assert data["annotations"][0]["plus"] == "n"
    assert load_schematic(data)["annotations"] == fig.annotations


# --- at=1/2/3 are places on the drawing, not pins --------------------------------
#
# 1 is the upper end of a segment (the left, on a flat one), 3 the lower or
# right, whichever way round the segment was written. The circuits below are
# only drawn, not validated, so each is just enough to carry the segment.

def _arrow_centre(placement, current):
    netlist = [('V', 'V1', ('a', 'b'), None), ('R', 'R1', ('a', 'b'), None)]
    circuit = parse(netlist)
    drawing = build(circuit, place(placement, circuit), annotations=[current])
    d = [s for s in drawing.overlay if s.fill and s.fill != "none"][0].d
    pts = [tuple(float(v) for v in tok.split(",")) for tok in d.split()
           if "," in tok]
    xs, ys = zip(*pts)
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def _spots(placement, name):
    return (_arrow_centre(placement, Current(name, 'i', spot=1)),
            _arrow_centre(placement, Current(name, 'i', spot=3)))


@pytest.mark.parametrize("written", ['(6,0)-(6,4)', '(6,4)-(6,0)'])
def test_spot_1_is_the_upper_end_however_the_wire_is_written(written):
    at = {'V1': '(0,0)-(0,4)', 'R1': '(0,0)-(6,0)', 'W': written}
    (_, y1), (_, y3) = _spots(at, 'W')
    assert y1 < 2 < y3


@pytest.mark.parametrize("written", ['(0,4)-(6,4)', '(6,4)-(0,4)'])
def test_spot_1_is_the_left_end_of_a_flat_wire(written):
    at = {'V1': '(0,0)-(0,4)', 'R1': '(6,0)-(6,4)', 'W': written}
    (x1, _), (x3, _) = _spots(at, 'W')
    assert x1 < 3 < x3


@pytest.mark.parametrize("written", ['(6,0)-(0,6)', '(0,6)-(6,0)'])
def test_on_a_diagonal_the_upper_end_is_first(written):
    """Top-right to bottom-left: 1 is at the top-right."""
    at = {'V1': '(0,6)-(0,9)', 'R1': '(6,0)-(6,3)', 'W': written}
    (x1, y1), (x3, y3) = _spots(at, 'W')
    assert y1 < 3 < y3 and x1 > 3 > x3


@pytest.mark.parametrize("written", ['(0,0)-(6,0)', '(6,0)-(0,0)'])
def test_spot_1_on_a_component_is_its_left_lead(written):
    """R1's body sits over 2.61..3.39 either way round."""
    at = {'V1': '(0,0)-(0,4)', 'R1': written}
    (x1, _), (x3, _) = _spots(at, 'R1')
    assert x1 < 2.61 and x3 > 3.39


@pytest.mark.parametrize("side", ["above", "below", "left", "right"])
def test_a_note_clears_the_junction_dot_at_its_point(side):
    """book-10's x, y and z: a node's name must not sit on the node's dot."""
    from circuit_diagram import Note
    from circuit_diagram.layout import _hits
    from circuit_diagram.style import NODE_RADIUS, STROKE
    drawing = _tall(Note((3.0, 0.0), 'x', side=side)).build()
    assert any((d.cx, d.cy) == (3.0, 0.0) for d in drawing.dots)
    reach = NODE_RADIUS + STROKE / 2
    dot = (3.0 - reach, -reach, 3.0 + reach, reach)
    note = next(t for t in drawing.labels if t.name.startswith('note'))
    assert not _hits(note.bounds(), dot)
