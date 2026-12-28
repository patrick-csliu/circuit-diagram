"""Two wires that cross without being joined, drawn three ways."""
import re

import pytest

from circuit_diagram import Diagram, draw_schematic

NET = [('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('c', 'd'), None)]


def _figure(crossing, across='(3,0)-(6,0)', down='(4.5,-1)-(4.5,2)', **kw):
    """R1 with a wire running on from it, and R2's wire across that."""
    return Diagram(NET, {'R1': '(0,0)-(3,0)', 'W1': across,
                         'R2': '(4.5,-4)-(4.5,-1)', 'W2': down},
                   crossing=crossing, **kw)


def _path(figure, name) -> str:
    [item] = [i for i in figure.build().items if i.name == name]
    [prim] = item.primitives
    return prim.d


def test_plain_is_the_default_and_leaves_the_wires_alone():
    assert _figure('plain').svg() == Diagram(NET, {
        'R1': '(0,0)-(3,0)', 'W1': '(3,0)-(6,0)', 'R2': '(4.5,-4)-(4.5,-1)',
        'W2': '(4.5,-1)-(4.5,2)'}).svg()
    assert ' A ' not in _path(_figure('plain'), 'W1')


def test_a_gap_breaks_the_flat_wire_and_a_bump_carries_it_over():
    gap, bump = _figure('gap'), _figure('bump')
    assert _path(gap, 'W1').count('M') == 2
    assert _path(bump, 'W1').count(' A ') == 1
    for figure in (gap, bump):                  # the upright one runs through
        assert _path(figure, 'W2') == _path(_figure('plain'), 'W2')
        assert figure.problems() == []


@pytest.mark.parametrize('across', ['(3,0)-(6,0)', '(6,0)-(3,0)'])
def test_a_bump_stands_up_whichever_way_the_wire_was_written(across):
    figure = _figure('bump', across=across)
    [item] = [i for i in figure.build().items if i.name == 'W1']
    sweep = re.search(r'A \S+ 0 0 (\d)', item.primitives[0].d).group(1)
    # Clockwise on a wire drawn rightward is over the top; turned round, the
    # item itself is turned, and the other way is.
    assert (sweep == '1') == (abs(item.angle) < 90)


def test_wires_that_are_joined_are_not_a_crossing():
    # W2 ends on W1: a junction, with a dot, whatever the setting.
    net = [('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('c', 'b'), None)]
    at = {'R1': '(0,0)-(3,0)', 'W1': '(3,0)-(6,0)', 'R2': '(4.5,-4)-(4.5,-1)',
          'W2': '(4.5,-1)-(4.5,0)'}
    assert (Diagram(net, at, crossing='bump').svg() == Diagram(net, at).svg())


@pytest.mark.parametrize('down, across', [
    ('(4.5,-1)-(4.5,0.1)', '(3,0)-(6,0)'),          # the other ends too soon
    ('(4.5,-1)-(4.5,2)', '(3,0)-(4.6,0)'),          # and this one
])
def test_a_crossing_with_no_room_stays_plain(down, across):
    kw = dict(down=down, across=across)
    assert _figure('bump', **kw).svg() == _figure('plain', **kw).svg()


def test_two_crossings_close_together_stay_plain_and_apart_do_not():
    def figure(x, crossing):
        net = [*NET, ('R', 'R3', ('e', 'f'), None)]
        return Diagram(net, {
            'R1': '(0,0)-(3,0)', 'W1': '(3,0)-(9,0)', 'R2': '(4.5,-4)-(4.5,-1)',
            'W2': '(4.5,-1)-(4.5,2)', 'R3': f'({x},-4)-({x},-1)',
            'W3': f'({x},-1)-({x},2)'}, crossing=crossing)
    assert _path(figure(4.8, 'bump'), 'W1').count(' A ') == 0
    assert _path(figure(6, 'bump'), 'W1').count(' A ') == 2


def test_the_lead_of_a_part_gives_way_too():
    net = [('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('c', 'd'), None)]
    figure = Diagram(net, {'R1': '(0,0)-(6,0)', 'R2': '(1.5,-4)-(1.5,-1)',
                           'W2': '(1.5,-1)-(1.5,2)'}, crossing='bump')
    [item] = [i for i in figure.build().items if i.name == 'R1']
    assert sum(' A ' in p.d for p in item.primitives if p.under) == 1


def test_it_holds_when_the_grid_is_closer():
    assert _path(_figure('bump', component_scale=1.5), 'W1').count(' A ') == 1


def test_it_is_saved_with_the_figure(tmp_path):
    figure = _figure('bump')
    figure.save_schematic(tmp_path / 'one.json')
    assert '"crossing": "bump"' in (tmp_path / 'one.json').read_text()
    assert draw_schematic(tmp_path / 'one.json').svg() == figure.svg()
    assert 'crossing' not in _figure('plain').schematic()


def test_an_unknown_look_says_which_there_are():
    with pytest.raises(ValueError, match="'plain', 'gap', 'bump'"):
        _figure('hop')
