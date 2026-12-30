"""The two-way switch: placed by a Switch, with three pins it can check."""
import pytest

from circuit_diagram import (Current, Diagram, PlacementError, Switch,
                             ValidationError)
from circuit_diagram.schematic import load_schematic, to_schematic
from circuit_diagram.style import (PAPER, SWITCH_CONTACT, SWITCH_HALF,
                                   SWITCH_LIFT)
from circuit_diagram.symbols import Circle

#: A source switched onto one of two loads.
NET = [('V', 'V1', ('in', '0'), r'V_s'),
       ('switch', 'S1', ('in', 'a', 'b'), r'S_1'),
       ('R', 'R1', ('a', '0'), r'R_1'),
       ('R', 'R2', ('b', '0'), r'R_2')]

#: Everything but the switch itself; the tests drop their own S1 in.
AROUND = {'V1': '(0,0)-(0,6)', 'R1': '(9,3)-(9,6)', 'R2': '(6,3)-(6,6)',
          'W1': '(0,6)-(9,6)'}


def chooser(netlist=None, scale=1.0, **kw):
    points = dict(at='(3,0)', p='(0,0)', a='(9,3)', b='(6,3)') | kw
    return Diagram(netlist or NET, dict(AROUND, S1=Switch(**points)),
                   component_scale=scale)


def xy(point):
    return point.x, point.y


def leads(figure):
    return {n: (xy(p.start), xy(p.end))
            for n, p in figure.placements.items() if n.startswith('S1~')}


def test_a_two_way_switch_draws_and_agrees_with_its_netlist():
    figure = chooser()
    assert figure.problems() == []
    assert figure.build().skipped == []


@pytest.mark.parametrize('facing, p, a, b', [
    ('right', (-SWITCH_HALF, 0), (SWITCH_HALF, -SWITCH_LIFT),
     (SWITCH_HALF, SWITCH_LIFT)),
    ('left', (SWITCH_HALF, 0), (-SWITCH_HALF, -SWITCH_LIFT),
     (-SWITCH_HALF, SWITCH_LIFT)),
    ('down', (0, -SWITCH_HALF), (-SWITCH_LIFT, SWITCH_HALF),
     (SWITCH_LIFT, SWITCH_HALF)),
    ('up', (0, SWITCH_HALF), (-SWITCH_LIFT, -SWITCH_HALF),
     (SWITCH_LIFT, -SWITCH_HALF)),
])
def test_a_is_the_upper_or_left_throw_whichever_way_it_faces(facing, p, a, b):
    at = Switch(at='(5,2)', facing=facing).pins()
    for pin, (x, y) in {'p': p, 'a': a, 'b': b}.items():
        assert xy(at[pin]) == pytest.approx((5 + x, 2 + y)), pin


@pytest.mark.parametrize('facing', ['right', 'left', 'up', 'down'])
@pytest.mark.parametrize('to', ['a', 'b'])
def test_the_art_lands_on_the_pins(facing, to):
    """The symbol is built in its own frame and turned; the pins are worked out
    on the page. Both must agree, and the blade must reach the throw named."""
    import math
    spec = Switch(at='(0,0)', facing=facing, to=to)
    item = next(i for i in Diagram([NET[1]], {'S1': spec}).build().items
                if i.name == 'S1')
    turn = math.radians(item.angle)

    def world(x, y):
        return (item.cx + x * math.cos(turn) - y * math.sin(turn),
                item.cy + x * math.sin(turn) + y * math.cos(turn))

    blade, *contacts = item.primitives
    assert all(isinstance(c, Circle) and c.fill == PAPER
               and c.r == SWITCH_CONTACT for c in contacts)
    pins = spec.pins()
    drawn = [world(c.cx, c.cy) for c in contacts]
    for pin, got in zip('pab', drawn):
        assert got == pytest.approx(xy(pins[pin]), abs=1e-6)
    ends = [tuple(map(float, part.split(',')))
            for part in blade.d.replace('M ', '').split(' L ')]
    assert world(*ends[0]) == pytest.approx(xy(pins['p']), abs=1e-6)
    assert world(*ends[1]) == pytest.approx(xy(pins[to]), abs=1e-6)


def test_leads_leave_along_the_switch_and_turn_once():
    assert leads(chooser()) == {
        'S1~p': (pytest.approx((2.65, 0)), (0, 0)),
        'S1~a': (pytest.approx((3.35, -0.3)), pytest.approx((9, -0.3))),
        'S1~a1': (pytest.approx((9, -0.3)), (9, 3)),
        'S1~b': (pytest.approx((3.35, 0.3)), pytest.approx((6, 0.3))),
        'S1~b1': (pytest.approx((6, 0.3)), (6, 3)),
    }


def test_a_switch_facing_down_leaves_downward_first():
    spec = Switch(at='(0,0)', facing='down', b='(3,4)')
    first = spec.leads('S1', ('p', 'a', 'b'))['S1~b']
    assert first[0].x == pytest.approx(first[1].x)
    assert first[1].y == pytest.approx(4)


def test_a_point_behind_a_contact_is_reached_sideways():
    """Not by running back across the symbol."""
    spec = Switch(at='(3,0)', a='(0,-3)')
    first, second = spec.leads('S1', ('p', 'a', 'b')).values()
    assert xy(first[1]) == pytest.approx((3 + SWITCH_HALF, -3))
    assert xy(second[1]) == (0, -3)


def test_a_wire_straight_back_through_the_switch_is_refused():
    with pytest.raises(PlacementError, match='back through the switch'):
        chooser(p='(6,0)')


# --- the point of it: the third pin is checked --------------------------------

def test_swapped_throws_are_reported():
    kinds = {p.kind for p in chooser(a='(6,3)', b='(9,3)').problems()}
    assert 'short' in kinds


def test_the_second_throw_on_the_wrong_net_is_reported():
    wrong = [('switch', 'S1', ('in', 'a', 'c'), None) if r[1] == 'S1' else r
             for r in NET]
    figure = chooser(netlist=wrong)
    assert [p.kind for p in figure.problems()] == ['short']
    with pytest.raises(ValidationError, match='S1.b'):
        figure.svg()


def test_which_way_it_is_thrown_never_joins_two_nets():
    assert chooser(to='a').problems() == chooser(to='b').problems() == []
    assert chooser(to='a').svg() != chooser(to='b').svg()


def test_a_missing_lead_is_filled_in():
    """Left out, a contact is still a pin, so wire completion reaches it."""
    assert chooser(b=None).problems() == []


# --- drawing ------------------------------------------------------------------

def test_a_contact_takes_no_dot_and_no_rounded_corner():
    """Two wires meeting on a contact end there: a dot would cover it, and a
    rounded corner would pull both wires away from it."""
    place = dict(AROUND, S1=Switch(at='(3,0)', p='(0,0)', b='(6,3)'),
                 W2='(3.35,-0.3)-(3.35,-2)', W3='(3.35,-2)-(9,-2)',
                 W4='(9,-2)-(9,3)', W5='(3.35,-0.3)-(5,-0.3)',
                 W6='(5,-0.3)-(5,-2)')
    figure = Diagram(NET, place)
    assert figure.problems() == []
    contact = pytest.approx((3.35, -0.3))
    drawing = figure.build()
    assert all((d.cx, d.cy) != contact for d in drawing.dots)
    wire = next(i for i in drawing.items if i.name == 'W5')
    assert wire.primitives[0].d.startswith('M -0.825,0')      # untrimmed


def test_component_scale_keeps_the_leads_on_the_contacts():
    drawn, _, _ = chooser(scale=1.5)._drawn()
    pins = drawn['S1'].spec.pins()
    assert xy(pins['a']) == pytest.approx((2 + SWITCH_HALF, -SWITCH_LIFT))
    for pin in 'pab':
        assert xy(drawn[f'S1~{pin}'].start) == pytest.approx(xy(pins[pin]))
    assert xy(drawn['S1~a1'].end) == pytest.approx((6, 2))


def test_component_scale_refuses_a_wire_drawn_to_a_contact():
    """That contact keeps its place in the art, so the wire would miss it."""
    place = dict(AROUND, S1=Switch(at='(3,0)', p='(0,0)', a='(9,3)'),
                 W2='(3.35,0.3)-(6,0.3)', W3='(6,0.3)-(6,3)')
    assert Diagram(NET, place).problems() == []
    figure = Diagram(NET, place, component_scale=1.5)
    with pytest.raises(PlacementError, match='S1.b'):
        figure.build()


def test_the_sketch_marks_all_three_pins():
    whole = chooser()
    assert '#d12938' not in whole.sketch()                    # nothing loose
    assert '>b</text>' in whole.sketch()


# --- files and refusals -------------------------------------------------------

def test_it_survives_a_schematic_round_trip():
    figure = chooser(to='b')
    data = to_schematic(figure)
    assert data['placement']['S1'] == {'switch': {
        'at': '(3,0)', 'p': '(0,0)', 'a': '(9,3)', 'b': '(6,3)', 'to': 'b'}}
    assert not any('~' in name for name in data['placement'])
    parts = load_schematic(data)
    assert Diagram(parts['netlist'], parts['placement']).svg() == figure.svg()


def test_points_written_as_pairs_round_trip_through_a_file(tmp_path):
    figure = chooser(at=(3, 0), a=(9, 3))
    path = tmp_path / 'f.json'
    figure.save_schematic(path)
    parts = load_schematic(path)
    assert parts['placement']['S1'] == Switch(at=(3, 0), p='(0,0)', a=(9, 3),
                                              b='(6,3)')


def test_a_segment_for_a_two_way_switch_says_what_to_write_instead():
    with pytest.raises(PlacementError, match=r'Switch\(at='):
        Diagram(NET, dict(AROUND, S1='(0,0)-(3,0)'))


def test_a_two_pin_switch_is_still_a_segment():
    netlist = [('switch', 'S1', ('a', 'b'), None), ('R', 'R1', ('a', 'b'), None)]
    place = {'S1': '(0,0)-(3,0)', 'R1': '(0,3)-(3,3)'}
    assert Diagram(netlist, place).problems() == []
    with pytest.raises(PlacementError, match='only two pins'):
        Diagram(netlist, dict(place, S1=Switch(at='(1.5,0)')))


@pytest.mark.parametrize('kw', [{'facing': 'north'}, {'to': 'c'}])
def test_an_unknown_choice_is_refused(kw):
    with pytest.raises(PlacementError, match='must be one of'):
        chooser(**kw)


def test_it_needs_the_whole_placement():
    with pytest.raises(PlacementError, match='needs every part'):
        Diagram(NET, {'S1': Switch(at='(3,0)'), 'V1': '(0,0)-(0,3)'})


def test_switch_cannot_place_another_component():
    with pytest.raises(PlacementError, match='R1'):
        Diagram(NET, dict(AROUND, S1=Switch(at='(3,0)'),
                          R1=Switch(at='(9,3)')))


# --- annotations --------------------------------------------------------------

def test_a_current_goes_on_a_wire_of_the_switch_not_on_the_switch():
    """The symbol's segment runs under the blade, and has three pins to mean."""
    def with_current(name):
        points = dict(at='(3,0)', p='(0,0)', a='(9,3)', b='(6,3)')
        return Diagram(NET, dict(AROUND, S1=Switch(**points)),
                       annotations=[Current(name, 'i')]).build()

    with pytest.raises(ValueError, match="needs spot= to say which: 'p', 'a', 'b'"):
        with_current('S1')
    x0, _y0, x1, _y1 = with_current('S1~p').marks[0]
    assert 0 < x0 < x1 < 3 - SWITCH_HALF            # on the wire, off the symbol
