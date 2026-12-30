"""Figures that once came out wrong, or gave no useful answer.

Each was found by an outside review. They are grouped by what a user was doing
when it happened.
"""
import os
import pickle
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from circuit_diagram import (At, Current, Diagram, Label, Note, OpAmp, Part,
                             PartError, PlacementError,
                             TextStyle, ValidationError, Voltage,
                             load_schematic)
from circuit_diagram.model import parse_netlist
from circuit_diagram.place import parse_placement
from circuit_diagram.validate import problems
from circuit_diagram.validate import _interior

ROOT = Path(__file__).resolve().parent.parent
LOOP = [('V', 'V1', ('a', '0'), None), ('R', 'R1', ('a', '0'), None)]
PLACED = {'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)'}


# --- saving -----------------------------------------------------------------

def test_a_figure_that_is_wrong_leaves_the_old_file_alone(tmp_path):
    path = tmp_path / 'keep.svg'
    path.write_text('the old one')
    with pytest.raises(ValidationError):
        Diagram(LOOP, {'V1': '(0,0)-(0,3)', 'R1': '(0,3)-(0,0)'}).save(path)
    assert path.read_text() == 'the old one'


def test_a_saved_figure_can_be_added_to(tmp_path):
    path = str(tmp_path / 's.json')
    Diagram(LOOP, PLACED).save_schematic(path)
    saved = load_schematic(path)
    assert {'W_a_0', 'W_0_0'} <= set(saved['placement'])
    more = Diagram([*saved['netlist'], ('C', 'C1', ('a', '0'), None)],
                   {**saved['placement'], 'C1': '(6,0)-(6,3)'})
    assert more.problems() == []


def test_a_component_may_be_called_like_a_wire():
    net = [('V', 'V1', ('a', '0'), None), ('R', 'W_a_0', ('a', '0'), None),
           ('R', 'W_net0_0', ('a', '0'), None)]
    by_hand = {'V1': '(0,0)-(0,3)', 'W_a_0': '(3,0)-(3,3)',
               'W_net0_0': '(6,0)-(6,3)'}
    for place in (by_hand, {'W_a_0': '(3,0)-(3,3)'}, None):
        figure = (Diagram(net, place) if place is by_hand
                  else Diagram(net, arrange=place))
        assert figure.problems() == []
        assert {'V1', 'W_a_0', 'W_net0_0'} <= set(figure.placements)


def test_parts_and_nets_may_share_names_in_automatic_layout():
    net = [('R', f'net{i}', (str(i), str((i + 1) % 5)), None) for i in range(5)]
    net += [('R', 'x', ('0', '2'), None), ('R', 'y', ('2', '4'), None),
            ('R', 'z', ('0', '2'), None)]
    assert Diagram(net).problems() == []


def test_a_wire_with_a_tilde_in_its_name_is_saved():
    figure = Diagram(LOOP, {**PLACED, 'top~1': '(0,0)-(3,0)',
                            'low': '(0,3)-(3,3)'})
    assert figure.schematic()['placement']['top~1'] == '(0,0)-(3,0)'


# --- filling in wires --------------------------------------------------------

def test_the_corner_that_runs_over_a_part_is_not_taken():
    # The first corner, (6,0), is reached along R1 itself; the other is free.
    net = [('R', 'R1', ('a', 'b'), None), ('C', 'C1', ('a', 'c'), None)]
    figure = Diagram(net, {'R1': '(0,0)-(3,0)', 'C1': '(3,3)-(6,3)'})
    assert figure.problems() == []
    corners = {str(p) for n, w in figure.placements.items() if n[0] == 'W'
               for p in w.endpoints()}
    assert corners == {'(0,0)', '(0,3)', '(3,3)'}


def test_the_corner_level_with_the_first_pin_comes_first():
    net = [('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('b', 'c'), None)]
    figure = Diagram(net, {'R1': '(-3,0)-(0,0)', 'R2': '(3,3)-(6,3)'})
    assert {str(p) for n, w in figure.placements.items() if n[0] == 'W'
            for p in w.endpoints()} == {'(0,0)', '(3,0)', '(3,3)'}


def test_wires_that_are_there_are_not_added_again():
    figure = Diagram(LOOP, {**PLACED, 'top': '(0,0)-(3,0)'})
    assert len([n for n in figure.placements if n[0] == 'W']) == 1


def test_wires_go_round_what_is_in_the_way():
    """A part, and a part with a wire; both used to be refused."""
    net = [('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('b', 'c'), None),
           ('C', 'C1', ('d', 'e'), None)]
    across = {'R1': '(-3,0)-(0,0)', 'R2': '(6,0)-(9,0)', 'C1': '(3,-2)-(3,2)'}
    fence = {'R1': '(-3,0)-(0,0)', 'R2': '(3,3)-(6,3)',
             'C1': '(-1.5,1.5)-(4,1.5)', 'w': '(4,1.5)-(4,1)'}
    for at in (across, fence):
        figure = Diagram(net, at)
        assert [i for i in figure.problems() if i.kind != 'dangling'] == []


def test_pins_a_rounding_error_apart_are_level():
    net = [('R', f'R{i}', ('a', str(i)), None) for i in range(3)]
    place = {f'R{i}': ((3 * i, y), (3 * i, y + 3))
             for i, y in enumerate((0.3, 0.1 + 0.2, 0.3))}
    assert Diagram(net, place).problems() == []


# --- checking a drawing ------------------------------------------------------

def _kinds(net, place):
    circuit = parse_netlist(net)
    return [i.kind for i in problems(circuit, parse_placement(place, circuit))]


@pytest.mark.parametrize('x', [1, 3, 5])        # a lead, the body, the other lead
def test_a_pin_on_another_part_is_reported(x):
    net = [('R', 'R1', ('a', 'b'), None), ('C', 'C1', ('c', 'd'), None)]
    figure = Diagram(net, {'R1': '(0,0)-(6,0)', 'C1': f'({x},0)-({x},3)'})
    [issue] = figure.problems()
    assert issue.kind == 'short' and 'C1.p' in str(issue) and 'R1' in str(issue)


def test_a_pin_on_a_lead_of_its_own_net_is_a_junction():
    net = [('R', 'R1', ('a', 'b'), None), ('C', 'C1', ('a', 'd'), None)]
    place = {'R1': '(0,0)-(6,0)', 'C1': '(1,0)-(1,3)', 'W': '(0,0)-(1,0)'}
    assert _kinds(net, place) == []
    assert _kinds(net, {**place, 'C1': '(5,0)-(5,3)', 'W': '(0,0)-(5,0)'}) != []


def test_wires_that_cross_are_not_joined_and_ones_that_meet_are():
    net = [('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('c', 'd'), None)]
    place = {'R1': '(0,0)-(3,0)', 'R2': '(6,-6)-(6,-3)', 'W1': '(3,0)-(9,0)'}
    assert _kinds(net, {**place, 'W2': '(6,-3)-(6,3)'}) == []
    assert _kinds(net, {**place, 'W2': '(6,-3)-(6,0)'}) == ['short']


def test_a_wire_a_little_way_off_does_not_touch():
    net = [('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('c', 'd'), None)]
    assert _kinds(net, {'R1': '(0,0)-(3,0)', 'W': '(3,0)-(9,0)',
                        'R2': '(6,0.05)-(6,3)'}) == []


def test_a_pin_of_an_op_amp_may_meet_the_middle_of_a_wire():
    amp = OpAmp('(6,3)')                    # one wire down past both inputs
    pin = amp.pins()['inn']
    net = [('opamp', 'U1', ('n', 'n', 'o'), None), ('R', 'R1', ('n', 'x'), None)]
    place = {'U1': amp, 'W': f'({pin.x!r},0)-({pin.x!r},6)',
             'R1': f'({pin.x!r},6)-({pin.x!r},9)'}
    assert _kinds(net, place) == []


def test_a_scaled_figure_is_checked_as_it_is_drawn():
    # R1 ends on the corner of the op-amp's own wire. The pin does not move with
    # the grid, so at another scale the corner is somewhere else.
    amp = OpAmp('(6,3)', inn='(3,6)')
    corner = f"(3,{amp.pins()['inn'].y!r})"
    net = [('opamp', 'U1', ('p', 'n', 'o'), None), ('R', 'R1', ('x', 'n'), None)]
    place = {'U1': amp, 'R1': f"(0,{amp.pins()['inn'].y!r})-{corner}"}
    assert Diagram(net, place).problems() == []
    figure = Diagram(net, place, component_scale=1.5)
    assert [i.kind for i in figure.problems()] == ['split']
    with pytest.raises(ValidationError, match=r'component_scale=1\.5'):
        figure.svg()


# --- automatic layout --------------------------------------------------------

def _marks_are_clear(figure):
    """No mark sits on a part, on a stem, or on another mark."""
    placed = figure.placements
    marks = {n: p for n, p in placed.items() if p.hung or p.is_point}
    ends = [p.end.key() for p in marks.values()]
    assert len(set(ends)) == len(ends)
    for name, mark in marks.items():
        for other, p in placed.items():
            if other != name and other in figure.circuit.components:
                assert not _interior(mark.end, p.start, p.end), (name, other)
                assert not _interior(mark.start, p.start, p.end), (name, other)
    assert figure.problems() == []


@pytest.mark.parametrize('pinned', [None, {'R1': '(3,0)-(6,0)'},
                                    {'R2': '(3,0)-(3,3)'}])
@pytest.mark.parametrize('marks', [
    [('tap', 'A', 'b'), ('tap', 'B', '0'), ('gnd', 'G1', '0')],
    [('gnd', 'G1', '0'), ('gnd', 'G2', '0')],
    [('tap', 'A', 'b'), ('tap', 'B', 'b')],
    [('gtap', 'A', 'a'), ('tap', 'B', 'a'), ('gnd', 'G1', '0')],
])
def test_marks_keep_clear_of_everything(marks, pinned):
    net = [('V', 'V1', ('a', '0'), None), ('R', 'R1', ('a', 'b'), None),
           ('R', 'R2', ('b', '0'), None)]
    net += [(kind, name, (n,), None) for kind, name, n in marks]
    _marks_are_clear(Diagram(net, arrange=pinned))


def test_a_tap_where_four_parts_meet_marks_the_net_itself():
    net = [('R', f'R{i}', ('hub', '0'), None) for i in range(4)]
    net += [('tap', 'T1', ('hub',), 'x')]
    assert Diagram(net).problems() == []


# --- placing some of the parts -----------------------------------------------

def test_a_port_and_a_tap_beside_a_placed_part():
    net = [('port', 'P1', ('a', '0'), None), ('R', 'R1', ('a', '0'), None),
           ('tap', 'T1', ('a',), None)]
    assert Diagram(net, arrange={'R1': '(3,0)-(3,3)'}).problems() == []


def test_several_circuits_are_each_worked_out():
    net = [('V', 'V1', ('a', '0'), None), ('R', 'R1', ('a', '0'), None),
           ('V', 'V2', ('c', 'd'), None), ('R', 'R2', ('c', 'd'), None)]
    figure = Diagram(net, arrange={'R1': '(3,0)-(3,3)'})
    assert figure.problems() == []
    # Both placed, the second to the left of the first: that order is kept.
    figure = Diagram(net, arrange={'R1': '(9,0)-(9,3)', 'R2': '(0,0)-(0,3)'})
    assert figure.problems() == []
    at = figure.placements
    assert max(at['V2'].start.x, at['R2'].start.x) < min(at['V1'].start.x,
                                                         at['R1'].start.x)


def test_two_parts_placed_in_one_column_stay_in_it():
    net = [('V', 'V1', ('a', '0'), None), ('R', 'R1', ('a', 'b'), None),
           ('R', 'R2', ('b', '0'), None), ('C', 'C1', ('a', '0'), None)]
    at = Diagram(net, arrange={'R1': '(3,0)-(3,3)', 'R2': '(3,3)-(3,6)'}).placements
    assert at['R1'].start.x == at['R2'].start.x
    with pytest.raises(PlacementError, match='the same place'):
        Diagram([*LOOP, ('C', 'C1', ('a', '0'), None)],
                arrange={'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(0,3)'})


@pytest.mark.parametrize('extra, place, says', [
    (('R', 'R2', ('a', 'a'), None), {}, 'R2: both pins are on the same net'),
    (('gnd', 'G1', ('0',), None), {'G1': 'garbage'}, 'garbage'),
    (('K', 'K1', ('L1', 'L2'), None), {'K1': '(0,0)-(3,0)'}, 'no placement'),
])
def test_a_bad_entry_is_named(extra, place, says):
    net = [*LOOP, ('L', 'L1', ('a', 'c'), None), ('L', 'L2', ('c', '0'), None),
           extra]
    with pytest.raises(ValueError, match=says):
        Diagram(net, arrange={'R1': '(3,0)-(3,3)', **place})


def test_a_partial_placement_is_the_same_in_every_process():
    code = ("from circuit_diagram import Diagram\n"
            "n = [('V','V1',('a','0'),None)] + [('R',f'R{i}',p,None) for i,p in "
            "enumerate([('a','b'),('b','c'),('c','0'),('b','d'),('d','0'),"
            "('c','d'),('a','c')])]\n"
            "try: print(sorted((k,str(p.start),str(p.end)) for k,p in "
            "Diagram(n,{'R2':'(6,0)-(6,3)'}).placements.items()))\n"
            "except ValueError as e: print(e)")
    out = {subprocess.run([sys.executable, '-c', code], cwd=ROOT, text=True,
                          capture_output=True, check=True,
                          env={**os.environ, 'PYTHONHASHSEED': str(seed)}).stdout
           for seed in range(3)}
    assert len(out) == 1


# --- op-amps -----------------------------------------------------------------

@pytest.mark.parametrize('facing, bad', [
    ('right', {'inn': '(6,4)'}), ('right', {'out': '(0,3)'}),
    ('left', {'inn': '(0,4)'}), ('right', {'cc': '(3,6)'}),
])
def test_an_op_amps_wire_does_not_run_back_through_it(facing, bad):
    net = [('opamp', 'U1', ('p', 'n', 'o', 'c', 'e'), None)]
    with pytest.raises(PlacementError, match='back through'):
        Diagram(net, {'U1': OpAmp('(3,3)', facing=facing, **bad)})


def test_an_op_amps_pin_with_no_net_has_no_wire():
    with pytest.raises(PlacementError, match='cc=.*no net'):
        Diagram([('opamp', 'U1', ('p', 'n', 'o'), None)],
                {'U1': OpAmp('(3,3)', cc='(3,0)')})


# --- labels and annotations --------------------------------------------------

# Not '5%': matplotlib 3.7 sets it, and later versions do not.
@pytest.mark.parametrize('label', ['a_', r'\nosuch', 'x^'])
def test_a_label_that_cannot_be_set_names_its_part(label):
    with pytest.raises(ValueError, match='R1.*cannot typeset'):
        Diagram([('R', 'R1', ('a', 'b'), label)], {'R1': '(0,0)-(3,0)'}).svg()


@pytest.mark.parametrize('kind', [Voltage, Current])
def test_an_annotation_needs_a_part_with_two_ends(kind):
    net = [*LOOP, ('tap', 'T1', ('a',), None)]
    place = {**PLACED, 'T1': '(0,0)'}
    with pytest.raises(ValueError, match="'R9'.*Did you mean 'R1'"):
        Diagram(net, place, annotations=[kind('R9', 'x')]).svg()
    with pytest.raises(ValueError, match="'T1'.*single point"):
        Diagram(net, place, annotations=[kind('T1', 'x')]).svg()


@pytest.mark.parametrize('value', [
    'left', Label(offset=(1, 0)), Label(style=TextStyle(size=0.2))])
def test_a_label_for_a_part_that_is_not_there_is_an_error(value):
    with pytest.raises(ValueError, match="labels names 'R11'.*'R1'"):
        Diagram(LOOP, PLACED, labels={'R11': value}).svg()


def test_an_annotations_label_can_be_moved():
    def at(**kw):
        labels = Diagram(LOOP, PLACED, annotations=[
            Voltage('R1', 'v', side='right', **kw),
            Note('(1,1)', 'n')]).build().labels
        return {t.name: (t.x, t.y) for t in labels}

    before, after = at(), at(offset=(0.5, -0.25))
    x, y = before['R1-v']
    assert after['R1-v'] == pytest.approx((x + 0.5, y - 0.25))
    assert {n: p for n, p in after.items() if n != 'R1-v'} == \
        {n: p for n, p in before.items() if n != 'R1-v'}


def test_a_changed_setting_is_drawn():
    figure = Diagram([('R', 'R1', ('a', 'b'), 'R')], {'R1': '(0,0)-(0,3)'})
    first = figure.build()
    assert figure.build() is first
    figure.labels = {'R1': 'left'}
    assert figure.build().labels[0].x < first.labels[0].x


def test_figures_can_be_drawn_in_several_threads():
    wrong = []

    def work(i):
        try:
            figure = Diagram([('R', 'R1', ('a', 'b'), f'R_{{t{i}}}')],
                             {'R1': '(0,0)-(3,0)'},
                             text=TextStyle(italic=bool(i % 2)))
            assert figure.svg().startswith('<svg')
        except Exception as error:
            wrong.append(error)

    threads = [threading.Thread(target=work, args=(i,)) for i in range(24)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert wrong == []


def test_a_label_stands_clear_of_its_symbol():
    from circuit_diagram.style import LABEL_GAP
    from circuit_diagram.symbols import across_half
    figure = Diagram([('R', 'R1', ('a', 'b'), 'R')], {'R1': '(0,0)-(0,3)'})
    [label] = figure.build().labels
    assert label.bx == pytest.approx(
        across_half(figure.circuit['R1']) + LABEL_GAP, abs=1e-3)


# --- parts of the user's own -------------------------------------------------

def _svg(body, style=''):
    return (f'<svg viewBox="0 0 10 10"><style>{style}</style>'
            f'<circle id="pin1-p" cx="0" cy="5" r="1"/>'
            f'<circle id="pin2-n" cx="10" cy="5" r="1"/>{body}</svg>')


BOX = '<path id="b" class="k" d="M 0,0 H 10 V 10 H 0 Z"/>'


@pytest.mark.parametrize('rule', ['path', '*', '.k', '#b', 'rect, path',
                                  '/* x */ path'])
def test_a_style_sheet_is_followed(rule):
    part = Part.from_svg('sq', _svg(BOX, rule + '{fill:none;stroke:#000}'))
    assert part.solid is None and part.path


def test_a_style_rule_that_cannot_be_followed_is_refused():
    with pytest.raises(PartError, match="'g > path'"):
        Part.from_svg('sq', _svg(BOX, 'g > path{fill:none;stroke:#000}'))
    Part.from_svg('sq', _svg(BOX, 'g > path{font-family:x}'))      # not paint


def test_paint_may_be_inherited_by_name():
    part = Part.from_svg('sq', _svg(
        '<g fill="none" stroke="#000"><path fill="inherit" '
        'd="M 0,0 H 10 V 10 H 0 Z"/></g>'))
    assert part.solid is None


def _filled(part, x, y):
    """Is a point inside the part's solid, by the rule SVG fills with?"""
    from circuit_diagram import outline
    turns = 0
    for run in outline.lines(outline.parse(part.solid)):
        for p, q in zip(run, run[1:]):
            if (p[1] > y) != (q[1] > y) and x < (
                    p[0] + (y - p[1]) * (q[0] - p[0]) / (q[1] - p[1])):
                turns += 1 if q[1] > p[1] else -1
    return turns != 0


def test_solids_that_overlap_do_not_cancel():
    ways = ('M 0,3 H 7 V 7 H 0 Z', 'M 4,3 V 7 H 10 V 3 Z')      # opposite turns
    part = Part.from_svg('two', _svg(''.join(f'<path d="{d}"/>' for d in ways)))
    assert _filled(part, 5, 5) and _filled(part, 1, 5) and _filled(part, 9, 5)


@pytest.mark.parametrize('inner', ['M 3,3 H 7 V 7 H 3 Z', 'M 3,3 V 7 H 7 V 3 Z',
                                   'M 5,3 A 2,2 0 0 1 5,7 A 2,2 0 0 1 5,3 Z'])
def test_a_hole_made_with_evenodd_stays_a_hole(inner):
    d = f'M 0,0 H 10 V 10 H 0 Z {inner}'
    part = Part.from_svg('ring', _svg(f'<path fill-rule="evenodd" d="{d}"/>'))
    assert _filled(part, 1, 1) and not _filled(part, 5, 5.1)


@pytest.mark.parametrize('body, says', [
    ('<path d="M 0,5 H 10 A 1e200,1e200 0 0 1 1,1"/>', 'too big'),
    ('<rect x="1.2.3" width="1" height="1"/>', '1.2.3'),
    ('<g>' * 5000 + BOX + '</g>' * 5000, 'nested too deep|cannot be read'),
])
def test_a_part_that_cannot_be_read_is_a_part_error(body, says):
    with pytest.raises(PartError, match=says):
        Part.from_svg('x', _svg(body))


def test_parts_are_a_list_and_can_be_pickled():
    three = Part('npn', {'b': (0, 5), 'c': (6, 0), 'e': (6, 10)},
                 path='M 0,5 H 3 M 3,1 V 9 M 3,4 L 6,1 V 0 M 3,6 L 6,9 V 10')
    with pytest.raises(PartError, match='takes a list'):
        Diagram(LOOP, parts={'npn': three})
    net, place = [('npn', 'Q1', ('b', 'c', 'e'), None)], {'Q1': At('(3,3)')}
    svg = Diagram(net, place, parts=[three]).svg()
    again = pickle.loads(pickle.dumps(three))
    assert again == three
    assert Diagram(net, place, parts=[again]).svg() == svg


def test_a_shape_short_of_its_pin_is_refused_and_an_arc_is_stretched_to_reach():
    pins = {'p': (0, 5), 'n': (10, 5)}
    with pytest.raises(PartError, match="does not touch pin 'p'"):
        Part('x', pins, path='M 0.3,5 H 10')
    # Radius 1 cannot span 10: SVG says to draw the smallest circle that does.
    small = Part('x', pins, path='M 0,5 A 1,1 0 0 1 10,5')
    assert Diagram([('x', 'X', ('a', 'b'), None)], {'X': '(0,0)-(3,0)'},
                   parts=[small]).svg() == Diagram(
        [('x', 'X', ('a', 'b'), None)], {'X': '(0,0)-(3,0)'},
        parts=[Part('x', pins, path='M 0,5 A 5,5 0 0 1 10,5')]).svg()


def test_a_one_pin_part_on_a_long_segment_has_a_stem():
    flag = Part('flag', {'p': (5, 10)}, path='M 5,10 V 0 M 0,0 H 10')
    [item] = Diagram([('flag', 'F1', ('a',), None)], {'F1': '(0,3)-(0,0)'},
                     parts=[flag]).build().items
    stem = [p for p in item.primitives if p.under]
    assert len(stem) == 1


# --- where the finer things go -----------------------------------------------

def test_a_mesh_turns_the_way_it_says():
    """On screen ``y`` grows down, so a clockwise loop's head leads to larger
    angles. The stored loop has its head at one end of a gap in the ring."""
    from circuit_diagram import Mesh, outline
    import math

    def turn(direction):
        [loop] = Diagram(LOOP, PLACED, annotations=[
            Mesh((1.5, 1.5), 'i', direction=direction)]).build().overlay
        points = [p for run in outline.lines(outline.parse(loop.d)) for p in run]
        polar = [(math.hypot(x - 1.5, y - 1.5),
                  math.atan2(y - 1.5, x - 1.5) % math.tau) for x, y in points]
        # The head's outer barb reaches furthest out; the ring lies behind it.
        barb = max(polar)[1]
        behind = sum(1 for _, a in polar if (barb - a) % math.tau < math.pi / 2)
        ahead = sum(1 for _, a in polar if (a - barb) % math.tau < math.pi / 2)
        return behind - ahead

    assert turn('cw') > 0 > turn('ccw')


def test_the_page_grows_to_hold_an_annotation():
    from circuit_diagram import Mesh
    from circuit_diagram.layout import bounds
    figure = Diagram(LOOP, PLACED, annotations=[Mesh((12, 1.5), 'i', radius=2)])
    x0, y0, x1, y1 = bounds(figure.circuit, figure.placements, figure.build())
    assert x1 > 13.9 and y0 < -0.4 and y1 > 3.4


def test_a_label_slides_no_further_than_its_own_part():
    from circuit_diagram import Mesh
    net = [('R', 'R1', ('a', 'b'), 'R')]

    def label(*notes):
        [found] = [t for t in Diagram(net, {'R1': '(0,0)-(0,3)'},
                                      annotations=notes).build().labels
                   if t.name == 'R1']
        return found
    alone = label()
    slid = label(Mesh((0.9, 1.5), 'i', radius=0.4))
    assert 0 < abs(slid.y - alone.y) <= 1.5
    # Nowhere within reach is clear, so it stays.
    assert label(Mesh((2.4, 1.5), 'i', radius=2.2)).y == alone.y


def test_a_box_label_is_made_to_fit():
    from circuit_diagram import Box
    net = [('port', 'P1', ('a', '0'), None)]

    def width(label):
        figure = Diagram(net, {'P1': '(0,0)-(0,3)', 'N': Box(
            left='(0,0)-(0,3)', label=label, depth=1.5)})
        [text] = [t for t in figure.build().labels if t.name == 'N']
        x0, _, x1, _ = figure.boxes['N'].rect()
        assert x0 < text.bx and text.bx + text.bw < x1
        return text.bh
    assert width(r'\mathrm{a\ very\ long\ name}') < width('N')


def test_a_one_pin_part_lying_flat_has_its_label_beyond_it():
    for x, way in ((0, -1), (10, 1)):
        flag = Part('flag', {'p': (10 - x, 5)}, path='M 0,5 H 10 M 5,0 V 10')
        figure = Diagram([('flag', 'F1', ('a',), 'F')], {'F1': '(0,0)'},
                         parts=[flag])
        [label] = figure.build().labels
        end = figure.placements['F1'].end.x
        assert end * way > 0 and (label.bx + label.bw / 2 - end) * way > 0


def test_a_grey_wire_goes_black_at_the_first_junction():
    net = [('R', 'R1', ('a', '0'), None), ('R', 'R2', ('a', '0'), None),
           ('gport', 'P1', ('a', '0'), None)]
    figure = Diagram(net, {'R1': '(0,0)-(0,3)', 'R2': '(3,0)-(3,3)',
                           'P1': '(6,0)-(6,3)', 'top': '(-3,0)-(6,0)',
                           'low': '(0,3)-(6,3)'})
    [grey] = [i for i in figure.build().items if i.name == 'top~out']
    assert grey.cx == pytest.approx(4.5)            # from 6 to 3, not to 0


def test_a_current_near_the_end_of_a_short_lead_stays_on_it():
    from circuit_diagram.style import BODY_LENGTH
    figure = Diagram([('R', 'R1', ('a', 'b'), None)], {'R1': '(0,0)-(1.2,0)'},
                     annotations=[Current('R1', 'i', spot=1)])
    [(x0, _, x1, _)] = figure.build().marks
    lead = (1.2 - BODY_LENGTH) / 2
    assert 0 < (x0 + x1) / 2 < lead


def test_wires_are_added_only_between_what_is_apart():
    net = [('R', f'R{i}', ('a', str(i)), None) for i in range(3)]
    figure = Diagram(net, {**{f'R{i}': f'({3 * i},0)-({3 * i},3)'
                              for i in range(3)}, 'w': '(0,0)-(3,0)'})
    assert [str(p.start) for n, p in figure.placements.items()
            if n.startswith('W_')] == ['(3,0)']


def test_a_box_with_a_style_and_two_lines_is_saved(tmp_path):
    from circuit_diagram import Box, draw_schematic
    net = [('port', 'P1', ('a', '0'), None)]
    figure = Diagram(net, {'P1': '(0,0)-(0,3)', 'N': Box(
        left='(0,0)-(0,3)', label=('one', 'two'),
        style=TextStyle(size=0.2, color='#123456'), fill='#eeeeee')})
    path = str(tmp_path / 'box.json')
    figure.save_schematic(path)
    assert draw_schematic(path).svg() == figure.svg()


def test_a_sloping_box_port_is_refused():
    from circuit_diagram import Box
    for side, port in (('top', '(0,0)-(3,1)'), ('left', '(0,0)-(1,3)')):
        with pytest.raises(PlacementError, match=side):
            Box(**{side: port}).rect('N')


def test_a_grid_has_room_for_its_numbers_and_thins_them():
    import re
    from circuit_diagram.render import GRID_STRIP
    from circuit_diagram.style import SCALE
    figure = Diagram(LOOP, PLACED)

    def width(svg):
        return float(re.search(r'width="([\d.]+)"', svg).group(1))
    assert width(figure.svg(grid=True)) == pytest.approx(
        width(figure.svg()) + GRID_STRIP * SCALE, abs=0.1)

    def numbers(scale):
        svg = Diagram(LOOP, {'V1': '(0,0)-(0,12)', 'R1': '(12,0)-(12,12)'},
                      component_scale=scale).svg(grid=True)
        return svg.split('id="grid"')[1].split('</g>')[0].count('transform=')
    assert numbers(4) < numbers(1)


def test_parts_that_are_given_win_over_a_files(tmp_path):
    ends = {'p': (0, 5), 'n': (10, 5)}
    plain, barred = (Part('x', ends, path=d) for d in
                     ('M 0,5 H 10', 'M 0,5 H 10 M 5,0 V 10'))
    net, path = [('x', 'X1', ('a', 'b'), None)], str(tmp_path / 'x.json')
    Diagram(net, {'X1': '(0,0)-(3,0)'}, parts=[plain]).save_schematic(path)
    given = Diagram(net, path, parts=[barred])
    assert given.circuit.types['x'].art == barred
    assert Diagram(net, path).circuit.types['x'].art == plain


# --- found by a second review, of the repairs ---------------------------------

@pytest.mark.parametrize('pinned', [None, {'V1': '(0,0)-(0,3)'}])
@pytest.mark.parametrize('extra', [[], [('gnd', 'G3', ('0',), None)],
                                   [('C', 'C1', ('a', '0'), None)]])
def test_grounds_on_two_nets_do_not_cut_a_circuit_in_two(extra, pinned):
    net = [('V', 'V1', ('a', '0'), None), ('R', 'R1', ('a', 'b'), None),
           ('R', 'R2', ('b', '0'), None), ('gnd', 'G1', ('0',), None),
           ('gnd', 'G2', ('b',), None), *extra]
    assert Diagram(net, arrange=pinned).problems() == []


def test_an_op_amps_wire_may_go_back_by_less_than_a_line():
    net = [('opamp', 'U1', ('p', 'n', 'o'), None)]
    Diagram(net, {'U1': OpAmp('(5,5)', inn='(4.3,6)')}).svg()   # pin at 4.2992


def test_only_the_wires_an_op_amp_made_are_left_out_of_its_file():
    net = [('opamp', 'U1', ('p', 'n', 'o'), None), ('R', 'R1', ('o', 'x'), None)]
    place = {'U1': OpAmp('(3,3)', out='(5,3)'), 'U1~x': '(5,3)-(6,3)',
             'R1': '(6,3)-(9,3)'}
    saved = Diagram(net, place).schematic()['placement']
    assert saved['U1~x'] == '(5,3)-(6,3)' and 'U1~out' not in saved
    assert Diagram(net, place, component_scale=1.2).problems() == []


def test_numbers_of_other_kinds_are_numbers():
    from fractions import Fraction
    import numpy
    for scale in (Fraction(3, 2), numpy.float32(1.5), numpy.int64(1)):
        Diagram(LOOP, PLACED, component_scale=scale).svg()


def test_no_background_can_be_said_in_several_ways():
    figure = Diagram(LOOP, PLACED)
    clear = figure.svg(background=None)
    assert figure.svg(background='') == figure.svg(background=False) == clear


def test_a_name_that_is_there_but_has_no_label_is_not_an_error():
    Diagram(LOOP, {**PLACED, 'W': '(0,0)-(3,0)'}, labels={'W': 'left'},
            annotations=[Voltage('R1', '', side='right', offset=(1, 0))]).svg()


@pytest.mark.parametrize('row, says', [
    ({'kind': 'mesh', 'centre': [1, 1], 'label': 'i', 'radius': '1'}, 'radius'),
    ({'kind': 'voltage', 'component': 'R1', 'label': 5}, 'label'),
    ({'kind': 'voltage', 'component': 'R1', 'label': 'v', 'offset': 'x'},
     'distance')])
def test_an_annotation_in_a_file_is_checked(row, says):
    with pytest.raises(ValueError, match=says):
        load_schematic({'version': 1, 'netlist': LOOP, 'placement': PLACED,
                        'annotations': [row]})


def test_text_that_cannot_be_written_leaves_the_old_file(tmp_path):
    path = tmp_path / 'keep.json'
    path.write_text('old')
    figure = Diagram(LOOP, PLACED, title='\ud800')
    with pytest.raises(UnicodeEncodeError):
        figure.save_schematic(path)
    assert path.read_text() == 'old'
    figure.save(tmp_path / 'a.svg')                 # a drawing leaves it out


def test_important_paint_is_paint():
    part = Part.from_svg('sq', _svg(
        BOX, 'path{fill:none !important;stroke:#000 !important}'))
    assert part.solid is None and part.path
