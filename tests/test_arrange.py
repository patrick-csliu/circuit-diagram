"""``placement`` says exactly where every part goes; ``arrange`` gives hints."""
import pytest

from circuit_diagram import (Diagram, OpAmp, PlacementError, draw,
                             draw_schematic)

NET = [('V', 'V1', ('a', '0'), 'V_s'), ('R', 'R1', ('a', 'b'), 'R_1'),
       ('R', 'R2', ('b', '0'), 'R_2'), ('C', 'C1', ('b', '0'), 'C')]
WHOLE = {'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'R2': '(3,0)-(3,3)',
         'C1': '(6,0)-(6,3)'}
SOME = {n: v for n, v in WHOLE.items() if n != 'C1'}


def test_a_part_that_is_forgotten_is_told(tmp_path):
    with pytest.raises(PlacementError, match='^C1 is not in the placement'):
        draw(NET, SOME, tmp_path / 'fig.svg')
    with pytest.raises(PlacementError, match='R2, C1 are not .*arrange='):
        Diagram(NET, {'V1': WHOLE['V1'], 'R1': WHOLE['R1']})
    assert not list(tmp_path.iterdir())


def test_a_name_that_is_mistyped_is_told():
    with pytest.raises(PlacementError, match="'c1' is not .* did you mean 'C1'"):
        Diagram(NET, {**SOME, 'c1': WHOLE['C1']})


def test_a_whole_placement_is_drawn_as_it_is_written():
    figure = Diagram(NET, WHOLE)
    assert not figure.auto
    assert {n: str(figure.placements[n].start) for n in WHOLE} == {
        'V1': '(0,0)', 'R1': '(0,0)', 'R2': '(3,0)', 'C1': '(6,0)'}


def test_a_hint_is_kept_and_the_rest_is_laid_out():
    at = Diagram(NET, arrange={'C1': 'left'}).placements
    assert at['C1'].start.x == min(p.start.x for p in at.values())
    at = Diagram(NET, arrange={'R1': '(0,0)-(0,3)'}).placements
    assert at['R1'].start.x == at['R1'].end.x


def test_hints_for_every_part_are_hints_still():
    assert Diagram(NET, arrange=WHOLE).auto


def test_no_hints_are_no_hints():
    assert Diagram(NET, arrange={}).svg() == Diagram(NET).svg()


@pytest.mark.parametrize('given, says', [
    ({'placement': {'C1': 'left'}}, "'left' is not a point.*arrange="),
    ({'placement': WHOLE, 'arrange': {'C1': 'left'}}, 'either placed or laid out'),
    ({'arrange': {'W1': '(0,0)-(3,0)'}}, "'W1' is not in the netlist"),
    ({'arrange': 'left'}, 'arrange maps'),
    ({'arrange': {'C1': 'left', 'V1': 'right', 'R1': 'left'}}, 'one part'),
])
def test_what_does_not_go_is_told(given, says):
    with pytest.raises(PlacementError, match=says):
        Diagram(NET, **given)


def test_a_figure_with_an_op_amp_takes_no_hints():
    net = [*NET, ('opamp', 'U1', ('b', '0', 'o'), None), ('R', 'RL', ('o', '0'), None)]
    with pytest.raises(PlacementError, match='Place every part'):
        Diagram(net, arrange={'U1': OpAmp('(6,2)')})


def test_a_figure_that_was_arranged_is_saved_where_it_came_to_lie(tmp_path):
    path = tmp_path / 'fig.json'
    figure = draw(NET, arrange={'C1': 'left'}, schematic_path=path)
    assert draw_schematic(path).svg() == figure.svg()
