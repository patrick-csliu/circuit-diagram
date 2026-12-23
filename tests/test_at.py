"""Three-pin parts of the user's own, placed by ``At``."""
import math

import pytest

from circuit_diagram import (At, Current, Diagram, Note, Part, PlacementError,
                             ValidationError, load_schematic, outline)
from circuit_diagram.schematic import to_schematic

NPN = Part('npn', {'b': (0, 5), 'c': (6, 0), 'e': (6, 10)},
           path='M 0,5 H 3 M 3,1 V 9 M 3,4 L 6,1 V 0 M 3,6 L 6,9 V 10',
           solid='M 6,9 L 5,7 L 4,8 Z')
#: One pin off the middle of its edge, on a page that is not square.
ODD = Part('odd', {'g': (0, 6), 'd': (8, 0), 's': (12, 4)}, width=12, height=8,
           path='M 0,6 H 8 V 0 M 8,4 H 12')
NET = [('V', 'V1', ('in', '0'), 'V_s'), ('R', 'RB', ('in', 'b'), 'R_B'),
       ('npn', 'Q1', ('b', 'c', '0'), 'Q_1'), ('R', 'RC', ('vcc', 'c'), 'R_C'),
       ('V', 'V2', ('vcc', '0'), 'V_{CC}'), ('gnd', 'G1', ('0',), None)]
PLACE = {
    'Q1': At('(6,3)'), 'V1': '(3,Q1.b)-(3,6)', 'RB': '(3,Q1.b)-Q1.b',
    'RC': '(Q1.c,0)-Q1.c', 'V2': '(9,0)-(9,6)', 'W1': '(Q1.c,0)-(9,0)',
    'W2': 'Q1.e-(Q1.e,6)', 'W3': '(3,6)-(9,6)', 'G1': '(Q1.e,6)'}


def alone(part=NPN, **kw):
    at = kw.pop('at', '(0,0)')
    return Diagram([(part.name, 'Q1', ('x', 'y', 'z'), kw.pop('label', None))],
                   {'Q1': At(at, **kw)}, parts=[part])


def pins(figure):
    from circuit_diagram.place import pin_points
    return {k: (round(p.x, 9), round(p.y, 9)) for k, p in pin_points(
        figure.circuit['Q1'], figure.placements['Q1']).items()}


@pytest.mark.parametrize('scale', [1, 1.5, 2])
def test_a_transistor_in_its_circuit(scale):
    figure = Diagram(NET, PLACE, parts=[NPN], component_scale=scale)
    assert figure.problems() == []
    figure.svg()
    drawn = figure._drawn()[0]
    # Its own size is kept, and what names a pin still ends on it.
    pin = drawn['Q1'].spec.pins('Q1')
    assert pin['c'].distance(pin['e']) == pytest.approx(1.0)
    assert drawn['RB'].end.key() == pin['b'].key()
    assert drawn['RC'].end.key() == pin['c'].key()


@pytest.mark.parametrize('facing, flip, b, c, e', [
    ('right', False, (-.5, 0), (.1, -.5), (.1, .5)),
    ('right', True, (-.5, 0), (.1, .5), (.1, -.5)),
    ('left', False, (.5, 0), (-.1, -.5), (-.1, .5)),
    ('left', True, (.5, 0), (-.1, .5), (-.1, -.5)),
    ('up', False, (0, .5), (-.5, -.1), (.5, -.1)),
    ('up', True, (0, .5), (.5, -.1), (-.5, -.1)),
    ('down', False, (0, -.5), (-.5, .1), (.5, .1)),
    ('down', True, (0, -.5), (.5, .1), (-.5, .1)),
])
def test_facing_and_flip(facing, flip, b, c, e):
    """The top of the drawing stays at the top, or goes left when it is stood
    up; ``flip`` swaps it with the foot."""
    figure = alone(facing=facing, flip=flip)
    assert pins(figure) == {'b': b, 'c': c, 'e': e}


@pytest.mark.parametrize('part', [NPN, ODD], ids=lambda p: p.name)
@pytest.mark.parametrize('facing', ['right', 'left', 'up', 'down'])
@pytest.mark.parametrize('flip', [False, True])
def test_the_shape_is_drawn_under_its_pins(part, facing, flip):
    """The pins a wire is checked against are where the ink is."""
    figure = alone(part, facing=facing, flip=flip, at='(2,1)')
    [item] = figure.build().items
    t = math.radians(item.angle)
    runs = [[(item.cx + math.cos(t) * x - math.sin(t) * y,
              item.cy + math.sin(t) * x + math.cos(t) * y) for x, y in run]
            for p in item.primitives for run in outline.lines(outline.parse(p.d))]
    for at in pins(figure).values():
        assert outline.distance(at, runs) < 1e-4
    x0, y0, x1, y1 = part.bounds_at(figure.placements['Q1'])
    a0, b0, a1, b1 = outline.bounds(runs)
    assert x0 < a0 and y0 < b0 and x1 > a1 and y1 > b1
    assert max(a0 - x0, b0 - y0, x1 - a1, y1 - b1) < 0.04


def test_wires_leave_the_way_the_pin_faces_and_turn_once():
    placed = alone(b='(-3,2)', c='(3,-2)', e='(0.1,2)').placements
    ends = {n: (str(p.start), str(p.end)) for n, p in placed.items() if n != 'Q1'}
    assert ends == {
        'Q1~b': ('(-0.5,0)', '(-3,0)'), 'Q1~b1': ('(-3,0)', '(-3,2)'),
        'Q1~c': ('(0.1,-0.5)', '(0.1,-2)'), 'Q1~c1': ('(0.1,-2)', '(3,-2)'),
        'Q1~e': ('(0.1,0.5)', '(0.1,2)')}
    assert alone(b='Q1.b').placements.keys() == {'Q1'}      # there already


@pytest.mark.parametrize('kw, says', [
    (dict(b='(2,0)'), r'Q1\.b: the wire to \(2,0\) would run back .* to the left'),
    (dict(c='(3,0)'), 'leaves upward'),
    (dict(facing='north'), "facing 'north'"),
    (dict(g='(0,0)'), "no pin 'g'; its pins are b, c, e"),
    (dict(b='here'), 'cannot|write'),
    (dict(b='(Q1.g,0)'), "'Q1' has no pin 'g'"),
])
def test_what_cannot_be_placed_says_why(kw, says):
    with pytest.raises(PlacementError, match=says):
        alone(**kw)


def test_a_three_pin_part_needs_an_at_and_only_it_does():
    with pytest.raises(PlacementError, match=r"At\('\(x,y\)', b=\.\.\., c="):
        Diagram([('npn', 'Q1', ('x', 'y', 'z'), None)], {'Q1': '(0,0)-(3,0)'},
                parts=[NPN])
    for row, says in ((('R', 'Q1', ('a', 'b'), None), 'a segment'),
                      (('gnd', 'Q1', ('a',), None), 'a point'),
                      (('opamp', 'Q1', ('a', 'b', 'c'), None), 'an OpAmp'),
                      (('switch', 'Q1', ('a', 'b', 'c'), None), 'a Switch')):
        with pytest.raises(PlacementError, match=says):
            Diagram([row], {'Q1': At('(0,0)')})
    with pytest.raises(PlacementError, match='not in the netlist'):
        Diagram(NET, {**PLACE, 'Q2': At('(0,0)')}, parts=[NPN])


def test_the_rest_of_the_figure_must_be_placed_too():
    with pytest.raises(PlacementError, match='needs the whole placement'):
        Diagram(NET, {'Q1': At('(6,3)')}, parts=[NPN])


def test_a_wrong_wire_is_caught():
    wrong = {**PLACE, 'W4': 'Q1.b-Q1.c'}
    figure = Diagram(NET, wrong, parts=[NPN])
    assert [i.kind for i in figure.problems()] == ['short']
    with pytest.raises(ValidationError):
        figure.svg()


def test_missing_wires_are_filled_in_up_to_its_pins():
    place = {k: v for k, v in PLACE.items() if k != 'W1'}
    figure = Diagram(NET, place, parts=[NPN], component_scale=1.5)
    assert figure.problems() == [] and figure.svg()


def test_annotations_and_the_layout_view_take_it():
    figure = Diagram(NET, {**PLACE, 'Q1': At('(6,3)', b='(5,3)'),
                           'RB': '(3,3)-(5,3)', 'V1': '(3,3)-(3,6)'},
                     parts=[NPN],
                     annotations=[Current('Q1~b', 'i_B'),
                                  Note('x', at='(Q1.c,Q1.b)')])
    assert figure.svg()
    view = figure.sketch()
    assert all(f'>{word}<' in view for word in ('Q1', 'b', 'c', 'e'))


@pytest.mark.parametrize('facing, side', [
    ('right', 1), ('left', -1)])
def test_the_label_goes_where_no_wire_does(facing, side):
    [label] = alone(facing=facing, label='Q').build().labels
    x0, _, x1, _ = NPN.bounds_at(alone(facing=facing).placements['Q1'])
    assert (label.bx > x1 if side > 0 else label.bx + label.bw < x0)
    assert min(abs(label.bx - x1), abs(label.bx + label.bw - x0)) < 0.3


def test_an_at_survives_a_schematic_file():
    spec = At('(6,3)', facing='left', flip=True, b='(9,3)', c=(3, 5))
    assert spec.as_dict() == {'at': '(6,3)', 'b': '(9,3)', 'c': [3, 5],
                              'facing': 'left', 'flip': True}
    assert eval(repr(spec)) == spec != At('(6,3)')
    figure = Diagram(NET, PLACE, parts=[NPN])
    data = to_schematic(figure)
    assert data['placement']['Q1'] == {'part': {'at': '(6,3)'}}
    assert load_schematic(data)['placement']['Q1'] == At('(6,3)')


def test_an_at_can_be_used_twice():
    """What it places is worked out for one figure, not written into it."""
    spec = At('(0,0)')
    for part in (NPN, ODD):
        Diagram([(part.name, 'Q1', ('x', 'y', 'z'), None)], {'Q1': spec},
                parts=[part])
        assert spec.part is None
