"""The wires between parts that are all in place, and moving a part."""
import json

import pytest

from circuit_diagram import (At, Box, Diagram, OpAmp, Part, PlacementError,
                             RoutingError, Switch, ValidationError, draw,
                             draw_schematic, load_schematic)

NPN = Part('npn', {'b': (0, 5), 'c': (6, 0), 'e': (6, 10)},
           "M 0,5 H 3 M 3,1 V 9 M 3,4 L 6,1 V 0 M 3,6 L 6,9 V 10")
SPEAKER = Part('speaker', {'p': (0, 3), 'n': (0, 7)},
               "M 0,3 H 3 M 0,7 H 3 M 3,1 H 6 V 9 H 3 Z")


def _wires(figure) -> dict[str, tuple]:
    return {n: (p.start.x, p.start.y, p.end.x, p.end.y)
            for n, p in figure.placements.items()
            if n not in figure.circuit.components and '~' not in n}


LADDER = [('V', 'V1', ('a', '0'), 'V'), ('R', 'R1', ('a', 'b'), 'R_1'),
          ('R', 'R2', ('b', '0'), 'R_2'), ('C', 'C1', ('b', '0'), 'C')]
PARTS = {'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'R2': '(3,0)-(3,3)',
         'C1': '(6,0)-(6,3)'}


def test_a_figure_needs_only_its_parts():
    figure = Diagram(LADDER, PARTS)
    assert figure.problems() == [] and not figure.auto
    assert sorted(_wires(figure).values()) == [(0, 3, 6, 3), (3, 0, 6, 0)]


def test_pins_that_are_in_no_line_are_joined():
    net = [('R', f'R{i}', ('a', '0'), None) for i in range(3)]
    figure = Diagram(net, {'R0': '(0,0)-(0,3)', 'R1': '(4,1)-(4,4)',
                           'R2': '(8,2)-(8,5)'})
    assert figure.problems() == []


@pytest.mark.parametrize('netlist, placement', [
    ([('V', 'V1', ('in', '0'), None), ('R', 'R1', ('in', 'n'), None),
      ('R', 'R2', ('n', 'o'), None), ('opamp', 'U1', ('0', 'n', 'o'), None),
      ('R', 'RL', ('o', '0'), None), ('gnd', 'G1', ('0',), None)],
     {'V1': '(0,2)-(0,5)', 'R1': '(0,U1.inn)-(3,U1.inn)',
      'U1': OpAmp('(6,2)', flip=True), 'R2': '(4.5,0)-(7.5,0)',
      'RL': '(9,2)-(9,5)', 'G1': '(4.5,5)'}),
    ([('V', 'V1', ('in', '0'), None), ('switch', 'S1', ('in', 'a', 'b'), None),
      ('R', 'R1', ('a', '0'), None), ('R', 'R2', ('b', '0'), None)],
     {'V1': '(0,1)-(0,4)', 'S1': Switch('(2,1)'), 'R1': '(6,1)-(6,4)',
      'R2': '(4,2)-(4,4)'}),
    ([('V', 'V1', ('in', '0'), None), ('R', 'RB', ('in', 'b'), None),
      ('npn', 'Q1', ('b', 'c', '0'), None), ('R', 'RC', ('v', 'c'), None),
      ('V', 'V2', ('v', '0'), None), ('gnd', 'G1', ('0',), None)],
     {'Q1': At('(6,3)'), 'V1': '(1,3)-(1,6)', 'RB': '(2,3)-(4,3)',
      'RC': '(Q1.c,0)-(Q1.c,2)', 'V2': '(9,1)-(9,4)', 'G1': '(4,6)'}),
    ([('V', 'V1', ('a', '0'), None), ('R', 'R1', ('a', 'b'), None),
      ('speaker', 'LS1', ('b', '0'), None)],
     {'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'LS1': At('(5,1.5)')}),
    ([('V', 'V1', ('a', 'b'), None), ('R', 'R1', ('a', 'b'), None)],
     {'V1': '(0,0)-(3,3)', 'R1': '(4,1)-(6,4)'}),
], ids=['op-amp', 'switch', 'transistor', 'speaker', 'slanted'])
def test_every_kind_of_part_is_wired(netlist, placement):
    for scale in (1, 1.25):
        figure = Diagram(netlist, placement, parts=[NPN, SPEAKER],
                         component_scale=scale)
        assert figure.problems() == []
        assert _wires(figure)
        figure.svg()


def test_it_crosses_when_there_is_no_way_round():
    """Two nets whose pins alternate round a ring of parts."""
    net = [('V', 'V1', ('a', '0'), None), ('V', 'V2', ('b', '0'), None),
           ('R', 'R2', ('b', '0'), None), ('R', 'R1', ('a', '0'), None),
           ('R', 'R3', ('a', 'b'), None)]
    figure = Diagram(net, {'V1': '(0,0)-(0,3)', 'V2': '(3,0)-(3,3)',
                           'R1': '(6,0)-(6,3)', 'R2': '(9,0)-(9,3)',
                           'R3': '(12,0)-(12,3)'}, crossing='gap')
    assert figure.problems() == []


def test_wires_that_were_written_stay_and_are_joined():
    mine = {'mine': '(0,3)-(0,4)', 'low': '(0,4)-(3,4)'}
    figure = Diagram(LADDER, {**PARTS, **mine})
    assert figure.problems() == []
    there = _wires(figure)
    assert there['mine'] == (0, 3, 0, 4) and there['low'] == (0, 4, 3, 4)
    assert figure._filled == set(there) - set(mine)


def test_a_wire_that_goes_over_ones_own_is_joined_to_it():
    net = [('R', 'R1', ('b', '0'), None), ('R', 'R2', ('b', '0'), None),
           ('R', 'R3', ('b', '0'), None)]
    figure = Diagram(net, {'R1': '(0,0)-(0,3)', 'R2': '(3,0)-(3,3)',
                           'R3': '(6,0)-(6,3)', 'up': '(3,-2)-(3,0)'})
    assert [i for i in figure.problems() if i.kind != 'dangling'] == []


def test_a_wire_goes_round_a_box():
    net = [('V', 'V1', ('a', '0'), None), ('R', 'R1', ('a', '0'), None)]
    figure = Diagram(net, {
        'V1': '(0,0)-(0,3)', 'R1': '(9,0)-(9,3)',
        'N': Box(left='(3,0)-(3,3)', right='(5,0)-(5,3)', label='N'),
        'W1': '(0,0)-(3,0)', 'W2': '(0,3)-(3,3)',
        'W3': '(5,0)-(9,0)', 'W4': '(5,3)-(9,3)'})
    x0, y0, x1, y1 = figure.boxes['N'].rect('N')
    for name in figure._filled:
        ax, ay, bx, by = _wires(figure)[name]
        assert (max(ax, bx) <= x0 or min(ax, bx) >= x1
                or max(ay, by) <= y0 or min(ay, by) >= y1), name
    assert figure._filled and figure.problems() == []


def test_the_same_parts_get_the_same_wires():
    assert Diagram(LADDER, PARTS).svg() == Diagram(LADDER, PARTS).svg()


# --- no way ------------------------------------------------------------------------

WALLED = [('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('a', 'c'), None),
          ('R', 'R3', ('d', 'e'), None)]
WALL = {'R1': '(0,0)-(0,2)', 'R2': '(5,5)-(7,5)', 'R3': '(-3,-2)-(-3,0)',
        'w0': '(-3,-2)-(-2,-2)', 'w1': '(-2,-2)-(2,-3)', 'w2': '(2,-3)-(3,3)',
        'w3': '(3,3)-(-1,4)', 'w4': '(-1,4)-(-2,-2)'}


def test_a_wire_with_no_way_is_told_by_its_pins(tmp_path):
    figure = Diagram(WALLED, WALL)              # it can still be looked at
    [first, *_] = figure.problems()
    assert first.kind == 'no way'
    assert 'R1.p' in first.message and 'R2.p' in first.message
    with pytest.raises(RoutingError, match='no way was found'):
        figure.save(tmp_path / 'a.svg')
    assert not list(tmp_path.iterdir())
    assert 'no way was found' in ' '.join(figure.sketch().split())
    figure.save(tmp_path / 'a.svg', validate=False)


def test_a_short_circuit_is_told_and_not_what_follows_from_it():
    net = [('V', 'V1', ('a', '0'), None), ('R', 'R1', ('a', 'b'), None),
           ('R', 'R2', ('b', '0'), None)]
    figure = Diagram(net, {'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)',
                           'R2': '(3,0)-(3,3)', 'oops': '(0,0)-(3,0)'})
    assert {i.kind for i in figure.problems()} == {'short'}


def test_a_part_upside_down_is_a_short_circuit_also_when_it_is_saved(tmp_path):
    net = [('V', 'V1', ('a', '0'), None), ('R', 'R1', ('a', '0'), None)]
    figure = Diagram(net, {'V1': '(0,3)-(0,0)', 'R1': '(3,0)-(3,3)',
                           'W1': '(0,0)-(3,0)', 'W2': '(0,3)-(3,3)'})
    with pytest.raises(ValidationError, match='drawn joined'):
        figure.save(tmp_path / 'a.svg')


def test_a_figure_too_dense_to_wire_says_so():
    net = [('opamp', 'U1', ('a', 'b', 'c'), None), ('R', 'R1', ('a', 'c'), None),
           ('R', 'R2', ('b', 'c'), None), ('R', 'R3', ('a', 'b'), None)]
    at = {'U1': OpAmp('(3,3)'), 'R1': '(0,0)-(3,0)', 'R2': '(3,6)-(6,6)',
          'R3': '(0,3)-(0,6)'}
    assert Diagram(net, at).problems() == []
    dense = Diagram(net, at, component_scale=2.9)
    if dense.problems():
        assert 'component_scale=2.9' in dense.problems()[0].message
        dense.svg(validate=False)


# --- moving ------------------------------------------------------------------------

def _at(figure, name) -> tuple:
    p = figure.placements[name]
    return p.start.x, p.start.y, p.end.x, p.end.y


@pytest.mark.parametrize('placement', [None, PARTS], ids=['laid out', 'placed'])
def test_only_what_is_named_moves(placement):
    figure = Diagram(LADDER, placement, labels={'R2': 'left'}, look='black')
    before = {n: _at(figure, n) for n in figure.circuit.components}
    same = figure.move({'C1': '(9,0)-(9,3)'})
    assert same is figure and figure.problems() == [] and not figure.auto
    after = {n: _at(figure, n) for n in figure.circuit.components}
    assert after.pop('C1') == (9, 0, 9, 3)
    before.pop('C1')
    assert after == before
    assert figure.labels == {'R2': 'left'} and figure.look == 'black'


def test_moving_leaves_no_old_wire():
    figure = Diagram(LADDER, PARTS).move({'C1': '(9,0)-(9,3)'})
    assert figure.svg() == Diagram(LADDER, {**PARTS, 'C1': '(9,0)-(9,3)'}).svg()


def test_wires_that_were_written_stay_when_a_part_moves():
    figure = Diagram(LADDER, {**PARTS, 'mine': '(0,3)-(3,3)'})
    figure.move({'C1': '(9,0)-(9,3)'})
    assert _at(figure, 'mine') == (0, 3, 3, 3)
    figure.move({'mine': '(0,3)-(6,3)'})
    assert _at(figure, 'mine') == (0, 3, 6, 3) and figure.problems() == []


def test_a_part_placed_by_a_pin_follows_it():
    net = [('opamp', 'U1', ('a', 'b', 'c'), None), ('R', 'R1', ('a', 'x'), None),
           ('R', 'R2', ('b', 'x'), None), ('R', 'R3', ('c', 'x'), None)]
    figure = Diagram(net, {'U1': OpAmp('(6,2)'), 'R1': '(0,U1.inp)-(3,U1.inp)',
                           'R2': '(0,5)-(3,5)', 'R3': '(9,2)-(9,5)'})
    down = _at(figure, 'R1')[1]
    figure.move({'U1': OpAmp('(6,1)')})
    assert _at(figure, 'R1')[1] == pytest.approx(down - 1)
    assert figure.problems() == []


def test_a_move_that_cannot_be_read_changes_nothing():
    figure = Diagram(LADDER)
    before = figure.svg()
    for moves, says in (({'C2': '(9,0)-(9,3)'}, "no 'C2' in the figure"),
                        ({'C1': '(9,0)-(9'}, 'C1'), ({'C1': 'left'}, 'takes points'),
                        ('(9,0)-(9,3)', 'takes the parts')):
        with pytest.raises(PlacementError, match=says):
            figure.move(moves)
        assert figure.svg() == before


# --- in a file ----------------------------------------------------------------------

@pytest.mark.parametrize('placement', [
    None, PARTS, {**PARTS, 'mine': '(0,3)-(3,3)'}],
    ids=['laid out', 'placed', 'with a wire'])
def test_a_file_draws_what_it_was_saved_from(tmp_path, placement):
    path = tmp_path / 'fig.json'
    figure = draw(LADDER, placement, schematic_path=path)
    assert draw_schematic(path).svg() == figure.svg()
    assert Diagram(LADDER, path).svg() == figure.svg()
    found = set(load_schematic(path).get('found', ()))
    assert found == figure._filled and 'mine' not in found


def test_a_part_moved_in_the_file_leaves_no_old_wire(tmp_path):
    path = tmp_path / 'fig.json'
    draw(LADDER, schematic_path=path)
    data = json.loads(path.read_text(encoding='utf-8'))
    data['placement']['C1'] = '(9,0)-(9,3)'
    path.write_text(json.dumps(data), encoding='utf-8')
    figure = draw_schematic(path)
    assert figure.problems() == []
    assert sorted(_wires(figure).values()) == [(0, 3, 9, 3), (3, 0, 9, 0)]


def test_a_figure_from_a_file_can_be_moved(tmp_path):
    path = tmp_path / 'fig.json'
    draw(LADDER, schematic_path=path)
    figure = draw_schematic(path).move({'C1': '(9,0)-(9,3)'})
    assert figure.problems() == [] and _at(figure, 'C1') == (9, 0, 9, 3)
