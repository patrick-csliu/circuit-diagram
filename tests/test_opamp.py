"""The op-amp: placed by an OpAmp, with five pins and its own lead wires."""
import pytest

from circuit_diagram import Diagram, OpAmp, PlacementError
from circuit_diagram.opamp import geometry, pins
from circuit_diagram.schematic import load_schematic, to_schematic
from circuit_diagram.style import (OPAMP_INPUT_OFFSET, OPAMP_SIZE,
                                   OPAMP_SUPPLY_STUB, STROKE)

#: A follower: the output is fed straight back to the inverting input.
NET = [('V', 'V1', ('in', '0'), r'V_s'),
       ('opamp', 'U1', ('in', 'out', 'out'), None),
       ('R', 'RL', ('out', '0'), r'R_L'),
       ('gnd', 'G1', ('0',), None)]


#: Everything but the op-amp itself; the tests drop their own U1 in.
AROUND = {'V1': '(0,0)-(0,3)', 'W_in': '(0,0)-(3,0)',
          'W_fb': '(3,3)-(7,3)', 'W_o': '(7,1.5)-(7,3)',
          'W_l': '(7,1.5)-(9,1.5)', 'RL': '(9,1.5)-(9,4.5)',
          'W_g': '(0,3)-(0,4.5)', 'W_g2': '(0,4.5)-(9,4.5)',
          'G1': '(4.5,4.5)-(4.5,5.3)'}


def placed(u1, netlist=None, **kw):
    return Diagram(netlist or NET, dict(AROUND, U1=u1), **kw)


def follower(**kw):
    return placed(OpAmp(at='(4.5,1.5)', inp='(3,0)', inn='(3,3)',
                        out='(7,1.5)', **kw))


def test_a_follower_draws_and_agrees_with_its_netlist():
    figure = follower()
    assert figure.problems() == []
    assert figure.build().skipped == []


def test_the_pins_sit_where_the_art_puts_them():
    """The triangle is fixed art, so the pins are worked out, not written."""
    at = pins(OpAmp(at='(4.5,1.5)'))
    half = OPAMP_SIZE / 2.0
    # The output ends on the apex: the round join there covers its cap.
    assert (at['out'].x, at['out'].y) == pytest.approx((4.5 + half, 1.5))
    # An input ends half a stroke clear of the back edge, so that the
    # outline's own stroke covers the wire's cap -- lead_stop's flat-edge rule.
    assert (at['inp'].x, at['inp'].y) == pytest.approx(
        (4.5 - half - STROKE / 2.0, 1.5 - OPAMP_INPUT_OFFSET))
    assert (at['inn'].x, at['inn'].y) == pytest.approx(
        (4.5 - half - STROKE / 2.0, 1.5 + OPAMP_INPUT_OFFSET))
    # The supplies stand off the outline they leave, not off the centre.
    edge = geometry(OpAmp(at='(4.5,1.5)'))['cc_edge'][1]
    assert at['cc'].y == pytest.approx(1.5 + edge - OPAMP_SUPPLY_STUB)


def test_no_lead_is_drawn_inside_the_outline():
    """What a wire must never do: show through a body drawn fill='none'."""
    spec = OpAmp(at='(4.5,1.5)')
    at, half = pins(spec), OPAMP_SIZE / 2.0
    assert at['inp'].x < 4.5 - half                 # outside the back edge
    assert at['inn'].x < 4.5 - half
    assert at['out'].x <= 4.5 + half                # not past the apex
    # And the glyphs sit between the inputs, as the book draws them, so a
    # wire arriving at an input cannot run into one.
    glyph = geometry(spec)['glyph_plus'][1]
    assert abs(glyph) < OPAMP_INPUT_OFFSET


def test_flip_swaps_the_inputs():
    plain, flipped = pins(OpAmp(at='(0,0)')), pins(OpAmp(at='(0,0)', flip=True))
    assert flipped['inp'].y == pytest.approx(plain['inn'].y)
    assert flipped['inn'].y == pytest.approx(plain['inp'].y)


def test_facing_left_turns_the_triangle_round():
    left = pins(OpAmp(at='(0,0)', facing='left'))
    assert left['out'].x == pytest.approx(-OPAMP_SIZE / 2.0)
    assert left['inp'].x == pytest.approx(OPAMP_SIZE / 2.0 + STROKE / 2.0)
    assert left['inp'].y == pytest.approx(-OPAMP_INPUT_OFFSET)  # + still on top


def test_a_lead_runs_from_the_pin_to_the_point_given():
    """An input leaves across the figure, then turns once onto its point."""
    figure = follower()
    leads = {n: p for n, p in figure.placements.items() if n.startswith('U1~')}
    assert set(leads) == {'U1~inp', 'U1~inp1', 'U1~inn', 'U1~inn1', 'U1~out'}
    start = pins(figure.placements['U1'].spec)['inp']
    assert (leads['U1~inp'].start.x, leads['U1~inp'].start.y) == pytest.approx(
        (start.x, start.y))
    assert leads['U1~inp'].start.y == leads['U1~inp'].end.y      # across first
    assert (leads['U1~inp1'].end.x, leads['U1~inp1'].end.y) == (3.0, 0.0)
    assert leads['U1~out'].start.y == leads['U1~out'].end.y      # straight run


def test_a_pin_wired_to_the_wrong_net_is_reported():
    """The feedback wire still runs to the output, but the netlist now calls
    that pin's net something else -- which is a short."""
    wrong = [r if r[1] != 'U1' else ('opamp', 'U1', ('in', 'fb', 'out'), None)
             for r in NET]
    figure = placed(OpAmp(at='(4.5,1.5)', inp='(3,0)', inn='(3,3)',
                          out='(7,1.5)'), netlist=wrong)
    assert [p.kind for p in figure.problems()] == ['short']


def test_a_supply_pin_with_no_point_keeps_its_stub():
    netlist = [r if r[1] != 'U1'
               else ('opamp', 'U1', ('in', 'out', 'out', 'cc'), None)
               for r in NET]
    figure = placed(OpAmp(at='(4.5,1.5)', inp='(3,0)', inn='(3,3)',
                          out='(7,1.5)'), netlist=netlist)
    assert figure.problems() == []
    assert not any(n.startswith('U1~cc') for n in figure.placements)


def test_an_op_amp_needs_the_whole_placement():
    with pytest.raises(PlacementError, match='needs every part'):
        Diagram(NET, {'U1': OpAmp(at='(4.5,1.5)'), 'V1': '(0,0)-(0,3)'})


def test_a_segment_for_an_op_amp_says_what_to_write_instead():
    with pytest.raises(PlacementError, match="OpAmp"):
        placed('(3,0)-(6,0)')


def test_an_unknown_facing_is_refused():
    with pytest.raises(PlacementError, match="facing"):
        follower(facing='up')


def test_the_op_amp_survives_a_schematic_round_trip():
    figure = follower()
    data = to_schematic(figure)
    assert data['placement']['U1'] == {'opamp': {
        'at': '(4.5,1.5)', 'inp': '(3,0)', 'inn': '(3,3)', 'out': '(7,1.5)'}}
    assert not any('~' in name for name in data['placement'])
    parts = load_schematic(data)
    assert Diagram(parts['netlist'], parts['placement']).svg() == figure.svg()



def test_a_wire_ending_on_a_pin_survives_a_schematic_round_trip():
    """A pin sits where the art puts it -- rarely a round number. The file used
    to keep six figures, so a wire written to meet a pin exactly came back a
    few millionths off the op-amp's own lead, and the net read as two pieces."""
    u1 = OpAmp(at='(4.5,1.5)', inn='(3,3)', out='(7,1.5)')
    y = pins(u1, 'U1')['inp'].y
    at = dict(AROUND, V1=f'(0,{y!r})-(0,3)', W_in=f'(0,{y!r})-(3,{y!r})',
              U1=OpAmp(at='(4.5,1.5)', inp=f'(3,{y!r})', inn='(3,3)',
                       out='(7,1.5)'))
    figure = Diagram(NET, at)
    assert figure.problems() == []
    parts = load_schematic(to_schematic(figure))
    again = Diagram(parts['netlist'], parts['placement'])
    assert again.problems() == []
    assert again.svg() == figure.svg()

def test_component_scale_moves_the_op_amp_with_the_grid():
    dense = placed(OpAmp(at='(4.5,1.5)', inp='(3,0)', inn='(3,3)',
                         out='(7,1.5)'), component_scale=1.5)
    drawn, _, _ = dense._drawn()
    assert drawn['U1'].spec.centre().x == pytest.approx(4.5 / 1.5)
    # The symbol itself keeps its size: the axis is still the triangle's width.
    assert drawn['U1'].length == pytest.approx(OPAMP_SIZE)


def test_component_scale_keeps_the_leads_on_the_pins():
    """The pins do not move with the grid, so scaling the leads as written
    would leave them short of the triangle, or inside it."""
    figure = placed(OpAmp(at='(4.5,1.5)', inp='(3,0)', inn='(3,3)',
                          out='(7,1.5)'), component_scale=1.5)
    drawn, _, _ = figure._drawn()
    at = pins(drawn['U1'].spec)
    for pin in ('inp', 'inn', 'out'):
        start = drawn[f'U1~{pin}'].start
        assert (start.x, start.y) == pytest.approx((at[pin].x, at[pin].y))
