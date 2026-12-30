"""Component types of the user's own: the rules, the shape, the behaviour."""
import math
import re
from itertools import product

import pytest

from circuit_diagram import (Box, Diagram, LayoutError, NetlistError, Part,
                             PartError, PlacementError, TopologyError, draw,
                             outline)
from circuit_diagram.components import PLACE_ONLY, TYPES
from circuit_diagram.part import _FIXED, REPLACEABLE
from circuit_diagram.style import RESISTOR, STROKE

TWO = {'p': (0, 5), 'n': (10, 5)}
BOX = 'M 0,0 H 10 V 10 H 0 Z'
DIODE = Part('diode', TWO, path='M 0,0 L 10,5 L 0,10 Z M 10,0 V 10')
SUPPLY = Part('vcc', {'p': (5, 10)}, like='supply',
              path='M 5,10 V 2 M 2,5 L 5,2 L 8,5')
CHASSIS = Part('chassis', {'p': (5, 0)}, like='gnd', path='M 5,0 V 5 M 0,5 H 10')
FLAG = Part('flag', {'p': (0, 3)}, height=6, path='M 0,3 L 3,0 H 10 V 6 H 3 Z')
IEC = Part('R', {'p': (0, 2), 'n': (10, 2)}, height=4, replace=True,
           path='M 0,0 H 10 V 4 H 0 Z')
OWN = [DIODE, SUPPLY, CHASSIS, FLAG]


# --- reading a shape --------------------------------------------------------

@pytest.mark.parametrize('one, other', [
    ('M 1,2 H 5 V 6', 'M 1,2 L 5,2 L 5,6'),
    ('m1 2h4v4', 'M 1,2 L 5,2 L 5,6'),
    ('M1,2 5,2 5,6', 'M 1,2 L 5,2 L 5,6'),
    ('M0 0L.5.5-1-1', 'M 0,0 L 0.5,0.5 L -1,-1'),
    ('M 0,0 L 4,0 z l 0,3', 'M 0,0 L 4,0 Z M 0,0 L 0,3'),
    ('M 0,0 Q 3,3 6,0', 'M 0,0 C 2,2 4,2 6,0'),
    ('M 0,0 C 0,1 1,2 2,2 S 4,3 4,4', 'M 0,0 C 0,1 1,2 2,2 C 3,2 4,3 4,4'),
])
def test_every_way_of_writing_a_path_reads_the_same(one, other):
    assert outline.text(outline.parse(one)) == outline.text(outline.parse(other))


@pytest.mark.parametrize('large, sweep', list(product('01', '01')))
def test_an_arc_stays_on_its_circle(large, sweep):
    d = f'M 0,0 a 5 5 0 {large}{sweep}5,5'              # flags run together
    [run] = outline.lines(outline.parse(d))
    centre = (5, 0) if (large == '0') == (sweep == '0') else (0, 5)
    assert all(math.dist(p, centre) == pytest.approx(5, abs=2e-3) for p in run)
    assert run[-1] == pytest.approx((5, 5))
    turned = sum(math.dist(a, b) for a, b in zip(run, run[1:])) / 5
    assert turned == pytest.approx(math.pi * (1.5 if large == '1' else 0.5),
                                   abs=0.01)


@pytest.mark.parametrize('d', ['L 1,1', 'M 0,0', 'M 0,0 L 1', 'M 0,0 X 3',
                               'M 0,0 L 1,1 Z 4', 'M 0,0 A 5 5 0 2 1 3 3', 'five'])
def test_a_path_that_cannot_be_read_is_refused(d):
    with pytest.raises(PartError, match="part 'x': path"):
        Part('x', TWO, path=d)


# --- the rules --------------------------------------------------------------

@pytest.mark.parametrize('kw, says', [
    (dict(path='M 0,5 H 14'), 'off its 10 by 10 page'),
    (dict(path='M 0,5 H 10 V -2'), 'off its 10 by 10 page'),
    (dict(pins={'p': (3, 4)}), 'not on an edge'),
    (dict(pins={'p': (12, 0)}), 'not on an edge'),
    (dict(pins={'p': (0, 0)}), 'a corner'),
    (dict(pins={'p': (0, 4), 'n': (10, 5)}), r'belongs at \(0,5\)'),
    (dict(pins={'p': (10, 5), 'n': (0, 5)}), r'belongs at \(0,5\)'),
    (dict(path='M 2,5 H 10'), "does not touch pin 'p'"),
    (dict(pins={}), 'at least one pin'),
    (dict(pins={'a': (0, 5), 'b': (0, 5)}), "'a' and 'b' are both at"),
    (dict(pins={'p': 5}), 'needs the point'),
    (dict(pins=['p', 'n']), 'pins maps'),
    (dict(pins={'1': (0, 5), 'n': (10, 5)}), 'a plain word'),
    (dict(pins={'at': (0, 5), 'b': (5, 0), 'c': (5, 10)}), "call a pin 'at'"),
    (dict(pins={'in': (0, 5), 'b': (5, 0), 'c': (5, 10)}), "call a pin 'in'"),
    (dict(width=0), 'width must be'),
    (dict(height='tall'), 'height must be'),
    (dict(path=None), 'nothing is drawn'),
    (dict(like='gnd'), "2 pins can be like 'V'"),
    (dict(like='V', pins={'p': (0, 5)}), "1 pin can be like 'gnd' or 'supply'"),
    (dict(like='V', pins={'a': (0, 5), 'b': (5, 0), 'c': (5, 10)}), 'no like='),
])
def test_each_rule_says_what_is_wrong(kw, says):
    with pytest.raises(PartError, match=says):
        Part(**{'name': 'x', 'pins': TWO, 'path': BOX, **kw})


@pytest.mark.parametrize('name, says', [
    ('2n2222', 'starts with a letter'), ('my part', 'starts with a letter'),
    ('', 'starts with a letter'), ('R', 'replace=True'), ('r', 'capitals'),
    ('GND', 'capitals'), ('wire', 'built-in'), ('K', 'built-in')])
def test_a_name_that_is_taken_or_unreadable_is_refused(name, says):
    with pytest.raises(PartError, match=says):
        Part(name, TWO, path=BOX)


def test_a_part_may_be_called_box():
    """It is ``Box`` that places a network, so the word itself is free."""
    part = Part('box', TWO, path=BOX)
    figure = Diagram([('box', 'B1', ('a', 'b'), None), ('V', 'V1', ('a', 'b'), None)],
                     {'B1': '(0,0)-(0,3)', 'V1': '(3,0)-(3,3)'}, parts=[part])
    assert figure.boxes == {} and Box and figure.problems() == []


def test_parts_of_one_figure_need_names_of_their_own():
    with pytest.raises(PartError, match='two parts are called'):
        draw([], parts=[DIODE, DIODE])
    with pytest.raises(PartError, match='capitals'):
        draw([], parts=[DIODE, Part('Diode', TWO, path=BOX)])
    with pytest.raises(PartError, match='takes Part objects'):
        draw([], parts=[DIODE, 3])


def test_an_unknown_type_says_how_to_add_one():
    with pytest.raises(NetlistError, match=r'parts=\[\.\.\.\]'):
        draw([('diode', 'D1', ('a', 'b'), None)])


# --- the drawing ------------------------------------------------------------

def _shape(figure, name):
    """A component's own strokes, on the page, as runs of points."""
    [item] = [i for i in figure.build().items if i.name == name]
    t = math.radians(item.angle)
    c, s = math.cos(t), math.sin(t)
    return [[(item.cx + c * x - s * y, item.cy + s * x + c * y) for x, y in run]
            for prim in item.primitives if hasattr(prim, 'd')
            for run in outline.lines(outline.parse(prim.d))]


@pytest.mark.parametrize('ends, tip', [
    ('(0,0)-(3,0)', (2, 0)), ('(3,0)-(0,0)', (1, 0)),
    ('(0,0)-(0,3)', (0, 2)), ('(0,3)-(0,0)', (0, 1))])
def test_a_part_points_from_its_first_pin_to_its_second(ends, tip):
    figure = Diagram([('diode', 'D1', ('a', 'b'), None)], {'D1': ends},
                     parts=[DIODE])
    triangle = _shape(figure, 'D1')[0]
    assert min(math.dist(p, tip) for p in triangle) < 1e-6
    x0, y0, x1, y1 = outline.bounds([triangle])
    assert (x1 - x0, y1 - y0) == pytest.approx((1, 1))      # 10 units are 1


def test_the_wire_fills_what_the_part_leaves():
    """Held out from a flat edge by its cap, and run right up to a point."""
    half = STROKE / 2
    assert DIODE.type.stops == pytest.approx((0.5 + half, 0.5))  # edge, tip
    tip = Part('tip', TWO, path='M 0,5 L 10,0 V 10 Z')
    assert tip.type.stops == pytest.approx((0.5, 0.5 + half))
    line = Part('line', TWO, path='M 0,5 H 10')
    assert line.type.stops == pytest.approx((0.5, 0.5))
    ring = Part('ring', TWO, path='M 0,5 A 5 5 0 0 1 10,5 A 5 5 0 0 1 0,5 Z')
    assert ring.type.stops == pytest.approx((0.5 + half, 0.5 + half))
    solid = Part('solid', TWO, solid=BOX)
    assert solid.type.stops == pytest.approx((0.5, 0.5))


@pytest.mark.parametrize('part, at, far', [
    (SUPPLY, (0, 0), (0, -0.8)), (CHASSIS, (0, 0), (0, 0.5)),
    (FLAG, (0, 0), (1, 0))])
def test_a_one_pin_part_stands_the_way_it_was_drawn(part, at, far):
    figure = Diagram([(part.name, 'X', ('a',), None)], {'X': '(0,0)'},
                     parts=[part])
    points = [p for run in _shape(figure, 'X') for p in run]
    assert min(math.dist(p, at) for p in points) < 1e-6
    reach = max(points, key=lambda p: p[0] * far[0] + p[1] * far[1])
    assert reach[0] * far[0] + reach[1] * far[1] == pytest.approx(
        far[0] ** 2 + far[1] ** 2)


def test_a_part_keeps_its_size_at_any_scale():
    net = [('diode', 'D1', ('a', 'b'), None), ('vcc', 'P1', ('a',), None)]
    for scale in (1, 2):
        figure = Diagram(net, {'D1': '(0,0)-(0,3)', 'P1': '(0,0)'},
                         parts=OWN, component_scale=scale)
        assert 'stroke-width' in figure.svg()
        placed = figure._drawn()[0]
        assert placed['P1'].length == pytest.approx(1.0)
        assert placed['D1'].length == pytest.approx(3.0 / scale)


def test_a_label_clears_a_part_of_any_size():
    for w, h in ((4, 4), (10, 10), (24, 8)):
        part = Part('x', {'p': (0, h / 2), 'n': (w, h / 2)}, width=w, height=h,
                    path=f'M 0,0 H {w} V {h} H 0 Z')
        for ends in ('(0,0)-(3,0)', '(0,0)-(0,3)'):
            for side in (('above', 'below') if ends == '(0,0)-(3,0)'
                         else ('left', 'right')):
                drawing = Diagram([('x', 'X', ('a', 'b'), 'x')], {'X': ends},
                                  parts=part, labels={'X': side}).build()
                [label] = drawing.labels
                along, across = (w, h) if '(3,0)' in ends else (h, w)
                cx, cy = (1.5, 0) if '(3,0)' in ends else (0, 1.5)
                assert (label.bx >= cx + along / 20 or label.by >= cy + across / 20
                        or label.bx + label.bw <= cx - along / 20
                        or label.by + label.bh <= cy - across / 20)


def test_colour_is_the_only_look_to_choose():
    svg = draw([('x', 'X', ('a', 'b'), None)], {'X': '(0,0)-(3,0)'},
               parts=Part('x', TWO, path=BOX, color='#1f7a3f')).svg()
    assert '#1f7a3f' in svg


# --- room -------------------------------------------------------------------

LONG = Part('long', {'p': (0, 5), 'n': (40, 5)}, width=40,
            path='M 0,0 H 40 V 10 H 0 Z')
TALL = Part('tall', {'p': (0, 15), 'n': (10, 15)}, height=30,
            path='M 0,0 H 10 V 30 H 0 Z')


def test_a_part_may_be_any_size_if_it_has_the_room():
    row = [('long', 'X', ('a', 'b'), None)]
    assert draw(row, {'X': '(0,0)-(5,0)'}, parts=[LONG]).svg()
    with pytest.raises(PlacementError, match='shorter than the 4-unit body'):
        draw(row, {'X': '(0,0)-(3,0)'}, parts=[LONG])


@pytest.mark.parametrize('part, says', [(LONG, 'long'), (TALL, 'across')])
def test_automatic_placement_refuses_a_part_it_has_no_room_for(part, says):
    net = [(part.name, 'X', ('a', 'b'), None), ('V', 'V1', ('a', 'b'), None)]
    for place in (None, {'V1': '(0,0)-(0,3)'}):
        with pytest.raises(TopologyError, match=says):
            Diagram(net, arrange=place, parts=[part])


# --- behaviour --------------------------------------------------------------

RECTIFIER = [('V', 'V1', ('in', '0'), None), ('diode', 'D1', ('in', 'o'), None),
             ('C', 'C1', ('o', '0'), None), ('R', 'R1', ('o', '0'), None)]


def _ok(figure):
    assert figure.problems() == []
    figure.svg()
    return figure.placements


@pytest.mark.parametrize('place', [None, {'C1': '(0,0)-(0,3)'}])
def test_a_ground_of_your_own_goes_to_the_bottom(place):
    placed = _ok(Diagram(RECTIFIER + [('chassis', 'G1', ('0',), None)], arrange=place,
                         parts=OWN))
    assert placed['G1'].start.y == max(p.start.y for p in placed.values())
    assert placed['G1'].end.y > placed['G1'].start.y


@pytest.mark.parametrize('kind, way', [('vcc', (0, -1)), ('flag', (1, 0))])
@pytest.mark.parametrize('place', [None, {'C1': '(0,0)-(0,3)'}])
def test_a_mark_is_hung_where_nothing_runs_its_way(kind, way, place):
    placed = _ok(Diagram(RECTIFIER + [(kind, 'X', ('o',), None)], arrange=place,
                         parts=OWN))
    x = placed['X']
    assert (x.end.x - x.start.x, x.end.y - x.start.y) == pytest.approx(way)
    for name, p in placed.items():
        for q in (p.start, p.end):
            beyond = (q.x - x.start.x) * way[0] + (q.y - x.start.y) * way[1]
            aside = abs((q.x - x.start.x) * way[1]) + abs((q.y - x.start.y) * way[0])
            assert name == 'X' or not (beyond > 1e-6 and aside < 1e-6), name


def test_supplies_on_one_net_need_no_wire_between():
    net = [('vcc', 'P1', ('v',), None), ('R', 'R1', ('v', '0'), None),
           ('gnd', 'G1', ('0',), None), ('vcc', 'P2', ('v',), None),
           ('C', 'C1', ('v', '0'), None), ('gnd', 'G2', ('0',), None)]
    by_hand = {'P1': '(0,0)', 'R1': '(0,0)-(0,3)', 'G1': '(0,3)',
               'P2': '(4,0)', 'C1': '(4,0)-(4,3)', 'G2': '(4,3)'}
    placed = _ok(Diagram(net, by_hand, parts=OWN))
    assert not [n for n, p in placed.items() if p.virtual]
    placed = _ok(Diagram(net, parts=OWN))                   # two circuits
    assert not [n for n, p in placed.items() if p.virtual]
    plain = Part('vcc', SUPPLY.pins, path=SUPPLY.path)      # no like=: a mark
    from circuit_diagram.model import parse_netlist
    from circuit_diagram.place import parse_placement
    from circuit_diagram.validate import problems
    circuit = parse_netlist(net, [plain])
    assert [i.kind for i in problems(circuit, parse_placement(by_hand, circuit))
            ] == ['split']
    assert [n for n, p in Diagram(net, by_hand, parts=[plain]).placements.items()
            if p.virtual]                                   # so it is wired


def test_supplies_that_do_not_split_the_circuit_stay_together():
    net = [('vcc', 'P1', ('v',), None), ('R', 'R1', ('v', 'a'), None),
           ('R', 'R2', ('a', '0'), None), ('gnd', 'G1', ('0',), None),
           ('vcc', 'P2', ('v',), None), ('C', 'C1', ('v', '0'), None)]
    placed = _ok(Diagram(net, parts=OWN))
    assert placed['P1'].start != placed['P2'].start         # not on one spot


def test_a_source_of_your_own_goes_on_the_left():
    cell = Part('cell', {'p': (0, 5), 'n': (4, 5)}, width=4, like='V',
                path='M 0,0 V 10 M 4,3 V 7')
    net = [('R', 'R1', ('a', '0'), None), ('C', 'C1', ('a', '0'), None),
           ('cell', 'B1', ('a', '0'), None)]
    placed = _ok(Diagram(net, parts=[cell]))
    assert placed['B1'].start.x == min(p.start.x for p in placed.values())


# --- replacing one of ours --------------------------------------------------

def _stand_in(kind, **kw):
    """A plain box, or for a ground a bar, with the built-in type's pins."""
    pins = TYPES[kind].pins
    if len(pins) == 1:
        return Part(kind, {pins[0]: (5, 0)}, path='M 5,0 V 9 M 0,9 H 10',
                    replace=True, **kw)
    return Part(kind, dict(zip(pins, TWO.values())), path=BOX, replace=True, **kw)


@pytest.mark.parametrize('kind', REPLACEABLE)
def test_a_replaced_type_keeps_everything_but_its_shape(kind):
    ours, new = TYPES[kind], _stand_in(kind).type
    assert (new.name, new.pins, new.behaviour, new.color) == (
        ours.name, ours.pins, ours.behaviour, ours.color)
    assert _stand_in(kind, color='#123456').type.color == '#123456'
    rest = [('L', 'L9', ('a', 'b'), None)]
    net = [(kind, 'X', ('a', 'b')[:len(ours.pins)], None), *rest]
    old = Diagram(net).svg()
    assert _ok(Diagram(net, parts=[_stand_in(kind)]))
    assert Diagram(net, parts=[_stand_in(kind)]).svg() != old
    assert Diagram(net).svg() == old                        # only that figure


@pytest.mark.parametrize('kind', sorted(set(TYPES) - set(REPLACEABLE)))
def test_the_other_types_say_why_they_cannot_be_replaced(kind):
    with pytest.raises(PartError, match='cannot be replaced: '):
        Part(kind, TWO, path=BOX, replace=True)
    assert kind in _FIXED or TYPES[kind].open_terminal
    assert PLACE_ONLY <= set(_FIXED)


@pytest.mark.parametrize('kw, says', [
    (dict(name='diode'), "no built-in 'diode'"),
    (dict(name='r'), "no built-in 'r'"),
    (dict(pins={'a': (0, 5), 'b': (10, 5)}), 'keeps its pins, which are p, n'),
    (dict(pins={'p': (0, 5)}), 'keeps its pins'),
    (dict(like='V'), 'like= cannot be given'),
])
def test_replacing_has_rules_too(kw, says):
    with pytest.raises(PartError, match=says):
        Part(**{'name': 'R', 'pins': TWO, 'path': BOX, 'replace': True, **kw})


def test_a_replaced_source_and_ground_keep_their_places():
    net = RECTIFIER + [('gnd', 'G1', ('0',), None)]
    parts = [DIODE, _stand_in('V'), _stand_in('gnd')]
    placed = _ok(Diagram(net, parts=parts))
    assert placed['V1'].start.x == min(p.start.x for p in placed.values())
    assert placed['G1'].start.y == max(
        p.start.y for n, p in placed.items() if n != 'G1')


def test_two_figures_do_not_share_their_parts():
    row, at = [('x', 'X', ('a', 'b'), None)], {'X': '(0,0)-(3,0)'}
    one = Diagram(row, at, parts=[Part('x', TWO, path=BOX)])
    two = Diagram(row, at, parts=[Part('x', TWO, path='M 0,5 H 10')])
    first = one.svg()
    assert two.svg() != first == one.svg()
    assert 'x' not in TYPES


def test_a_replaced_resistor_is_drawn_in_our_blue():
    svg = draw([('R', 'R1', ('a', 'b'), None)], {'R1': '(0,0)-(3,0)'},
               parts=IEC).svg()
    assert RESISTOR in svg


def test_a_three_pin_part_is_not_placed_automatically():
    npn = Part('npn', {'b': (0, 5), 'c': (6, 0), 'e': (6, 10)},
               path='M 0,5 H 3 M 3,1 V 9 M 3,4 L 6,1 V 0 M 3,6 L 6,9 V 10')
    with pytest.raises((TopologyError, LayoutError)):
        Diagram([('npn', 'Q1', ('a', 'b', 'c'), None),
                 ('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('b', 'c'), None)],
                parts=[npn])


# --- saved with the figure --------------------------------------------------

def test_a_schematic_file_carries_the_shapes_it_uses(tmp_path):
    from circuit_diagram import draw_schematic, load_schematic
    net = [*RECTIFIER, ('vcc', 'P1', ('in',), 'V'), ('gnd', 'G1', ('0',), None)]
    parts = [*OWN, IEC]
    figure = draw(net, parts=parts, schematic_path=tmp_path / 'f.json')
    data = load_schematic(tmp_path / 'f.json')
    assert {p.name for p in data['parts']} == {'diode', 'vcc', 'R'}   # not all
    assert draw_schematic(tmp_path / 'f.json').svg() == figure.svg()
    assert draw_schematic(data).svg() == figure.svg()       # edited in memory
    # Named as a placement, it says what its own types look like.
    assert Diagram(net, tmp_path / 'f.json').svg() == figure.svg()


def test_every_field_of_a_part_is_kept():
    for part in (*OWN, IEC, Part('x', TWO, solid=BOX, color='red', like='V')):
        assert Part(**part.as_dict()) == part
    assert 'width' not in DIODE.as_dict() and 'like' not in DIODE.as_dict()


def test_a_file_without_parts_still_loads():
    from circuit_diagram.schematic import draw_schematic, to_schematic
    data = to_schematic(Diagram(RECTIFIER, parts=OWN))
    plain = to_schematic(Diagram([r for r in RECTIFIER if r[0] != 'diode']
                                 + [('L', 'L1', ('in', 'o'), None)]))
    assert 'parts' in data and 'parts' not in plain
    assert draw_schematic(plain).problems() == []


def test_a_broken_part_in_a_file_is_reported():
    from circuit_diagram import SchematicError, load_schematic
    from circuit_diagram.schematic import to_schematic
    data = to_schematic(Diagram(RECTIFIER, parts=OWN))
    for bad in ({'name': 'diode'}, {**DIODE.as_dict(), 'pins': {}},
                {**DIODE.as_dict(), 'size': 3}):
        with pytest.raises(SchematicError, match='cannot read the parts'):
            load_schematic({**data, 'parts': [bad]})


# --- the examples -----------------------------------------------------------

def _examples():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from figures import parts
    return parts


@pytest.mark.parametrize('name', sorted(_examples().FIGURES))
def test_the_gallery_circuits_are_right_and_readable(name):
    """Each agrees with its netlist, and no label lands on a part or a label."""
    from circuit_diagram.layout import _body_box, _hits
    figure = _examples().FIGURES[name][0]()
    assert figure.problems() == []
    placed = figure._drawn()[0]
    labels = [label.bounds() for label in figure.build().labels]
    bodies = [_body_box(figure.circuit[n], p) for n, p in placed.items()
              if n in figure.circuit.components]
    for i, box in enumerate(labels):
        assert not any(_hits(box, other) for other in labels[i + 1:] + bodies)


def test_every_example_file_is_used():
    parts = _examples()
    files = {p.stem for p in parts.PARTS.rglob('*.svg')}
    used = {name for make, _ in parts.FIGURES.values()
            for name in make().circuit.types}
    drawn = {c.type.name for make, _ in parts.FIGURES.values()
             for c in make().circuit.components.values()}
    assert files == used and files <= drawn


def test_the_page_holds_a_part_that_sticks_out():
    figure = _examples().indicator()
    from circuit_diagram.layout import bounds
    placed = figure._drawn()[0]
    x1 = bounds(figure.circuit, placed)[2]
    assert x1 >= figure.circuit['D1'].type.art.bounds_at(placed['D1'])[2]


# --- marks that stay level ------------------------------------------------------

RING = "M 0,5 A 5,5 0 1 0 10,5 A 5,5 0 1 0 0,5 Z"
ROUND = {'p': (0, 5), 'n': (10, 5)}
LETTER = "M 3,3 L 5,7.4 L 7,3"
SIGNS = ["M 1.2,5 H 4 M 2.6,3.6 V 6.4", "M 6,5 H 8.8"]
EVERY_WAY = ['(0,0)-(3,0)', '(3,0)-(0,0)', '(0,0)-(0,3)', '(0,3)-(0,0)',
             '(0,0)-(3,3)']


def _drawn_marks(part, at) -> list:
    """Each stroke after the ring, as its points on the figure."""
    figure = Diagram([(part.name, 'X', ('a', 'b'), None)], {'X': at}, parts=[part])
    [item] = [i for i in figure.build().items if i.name == 'X']
    c, s = (f(math.radians(item.angle)) for f in (math.cos, math.sin))
    out = []
    for prim in [p for p in item.primitives if not p.under][1:]:
        out.append([(item.cx + c * float(x) - s * float(y),
                     item.cy + s * float(x) + c * float(y))
                    for x, y in re.findall(r"(-?[\d.e-]+),(-?[\d.e-]+)", prim.d)])
    return out


@pytest.mark.parametrize('at', EVERY_WAY)
def test_an_upright_mark_reads_the_same_whichever_way_the_part_runs(at):
    part = Part('meter', pins=ROUND, path=RING, upright=LETTER)
    [mark] = _drawn_marks(part, at)
    (ax, ay), (bx, by), (cx, cy) = mark
    assert (bx - ax, by - ay) == pytest.approx((0.2, 0.44), abs=1e-4)
    assert (cx - bx, cy - by) == pytest.approx((0.2, -0.44), abs=1e-4)


@pytest.mark.parametrize('at', EVERY_WAY)
def test_each_of_several_marks_stays_at_its_own_end(at):
    part = Part('source', pins=ROUND, path=RING, upright=SIGNS)
    plus, minus = _drawn_marks(part, at)
    assert plus[0][1] == pytest.approx(plus[1][1], abs=1e-4)         # both level
    assert minus[0][1] == pytest.approx(minus[1][1], abs=1e-4)
    first = Diagram([('source', 'X', ('a', 'b'), None)], {'X': at},
                    parts=[part]).placements['X'].start

    def far(mark):
        x = (mark[0][0] + mark[1][0]) / 2
        return (x - first.x) ** 2 + (mark[0][1] - first.y) ** 2
    assert far(plus) < far(minus)


def test_a_mark_in_the_shape_still_turns():
    part = Part('meter', pins=ROUND, path=f"{RING} {LETTER}")
    flat, up = (Diagram([('meter', 'X', ('a', 'b'), None)], {'X': at},
                        parts=[part]).build().items[0].primitives[0].d
                for at in ('(0,0)-(3,0)', '(0,0)-(0,3)'))
    assert flat == up                       # one shape, turned as a whole


def test_an_svg_file_marks_them_with_a_group():
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
           f'<circle id="pin1-p" cx="0" cy="5" r=".5"/>'
           f'<circle id="pin2-n" cx="10" cy="5" r=".5"/>'
           f'<path d="{RING}" fill="none" stroke="black"/>'
           f'<g id="upright" transform="translate(1,0)" fill="none">'
           f'<path d="M 1,5 H 3" stroke="black"/>'
           f'<g><path d="M 5,5 H 7" stroke="black"/>'
           f'<path d="M 6,4 V 6" stroke="black"/></g>'
           f'<path d="M 4,2 L 5,3 L 3,3 Z" fill="black"/></g></svg>')
    part = Part.from_svg('mine', svg)
    one, two, three = part.upright
    assert one == "M 2,5 L 4,5" and two.count("M") == 2
    assert set(three) == {"solid"}
    assert part.path.count("M") == 1        # and are not in the shape as well


def test_marks_are_saved_with_the_figure(tmp_path):
    from circuit_diagram import draw_schematic
    part = Part('source', pins=ROUND, path=RING,
                upright=[*SIGNS, {'solid': "M 4,8 H 6 L 5,9 Z"}])
    assert Part(**part.as_dict()) == part
    figure = Diagram([('source', 'S', ('a', 'b'), None)], {'S': UPRIGHT},
                     parts=[part])
    figure.save_schematic(tmp_path / 'one.json')
    assert draw_schematic(tmp_path / 'one.json').svg() == figure.svg()


def test_a_replaced_source_may_have_them_too():
    part = Part('V', pins=ROUND, path=RING, upright=SIGNS, replace=True)
    plus, minus = _drawn_marks(part, UPRIGHT)
    assert plus[0][1] < minus[0][1]


@pytest.mark.parametrize('upright, says', [
    ("M 2,2 H 8", 'when the part is stood on end'),
    ("M 4,1 V 6", 'does not fit'),
    (["M 4,2 H 6", "M 1,1"], 'upright mark 2'),
    (5, 'a list of it'),
    ({'fill': "M 4,2 H 6"}, "'solid'"),
])
def test_a_mark_that_cannot_be_used_says_why(upright, says):
    with pytest.raises(PartError, match=says):
        Part('box', pins={'p': (0, 2), 'n': (10, 2)}, height=4,
             path="M 0,0 H 10 V 4 H 0 Z", upright=upright)


UPRIGHT = '(0,0)-(0,3)'
