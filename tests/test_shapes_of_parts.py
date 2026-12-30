"""Parts of the user's own whose wires do not run straight through: chips, and
two pins on one side."""
import warnings

import pytest

from circuit_diagram import (At, Current, Diagram, LabelWarning, Note, Part, PartError,
                             PlacementError, TopologyError, Voltage, draw,
                             draw_schematic, load_schematic)
from circuit_diagram.style import STROKE

SPEAKER = Part('speaker', pins={'p': (0, 3), 'n': (0, 7)},
               path='M 0,3 H 3 M 0,7 H 3 M 3,1 H 6 V 9 H 3 Z '
                    'M 6,3 L 10,0 V 10 L 6,7')
LOUD = [('V', 'V1', ('a', '0'), 'V_s'), ('R', 'R1', ('a', 'b'), 'R_1'),
        ('speaker', 'LS1', ('b', '0'), 'LS')]
LOUD_AT = {'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)',
           'LS1': At('(4.5,1.5)', p='(3,0)', n='(3,3)'), 'w': '(0,3)-(3,3)'}

TIMER = Part('timer', width=20, height=24, path='M 0,0 H 20 V 24 H 0 Z',
             pins={'trig': (0, 4), 'thr': (0, 12), 'dis': (0, 20),
                   'out': (20, 12), 'vcc': (10, 0), 'gnd': (10, 24)})
CHIP = [('timer', 'U1', ('t', 't', 'd', 'o', 'v', '0'), 'NE555'),
        ('R', 'R1', ('v', 'd'), 'R_1'), ('R', 'R2', ('d', 't'), 'R_2'),
        ('C', 'C1', ('t', '0'), 'C_1'), ('V', 'V1', ('v', '0'), 'V_{CC}'),
        ('R', 'RL', ('o', '0'), 'R_L')]


def test_a_part_with_both_pins_on_one_side_is_drawn_and_right():
    figure = Diagram(LOUD, LOUD_AT, parts=[SPEAKER])
    assert figure.problems() == []
    pins = figure.placements['LS1'].spec.pins('LS1')
    assert (pins['p'].x, pins['p'].y) == pytest.approx((4.0, 1.3))
    assert (pins['n'].x, pins['n'].y) == pytest.approx((4.0, 1.7))
    wrong = {**LOUD_AT, 'LS1': At('(4.5,1.5)', p='(3,3)', n='(3,0)')}
    assert Diagram(LOUD, wrong, parts=[SPEAKER]).problems()


@pytest.mark.parametrize('facing, away', [
    ('right', (-1, 0)), ('left', (1, 0)), ('up', (0, 1)), ('down', (0, -1))])
def test_it_can_face_any_way(facing, away):
    spec = At('(0,0)', facing=facing)
    figure = Diagram([('speaker', 'S', ('a', 'b'), None)], {'S': spec},
                     parts=[SPEAKER])
    pins = figure.placements['S'].spec.pins('S')
    for pin in pins.values():
        assert pin.x * away[0] + pin.y * away[1] == pytest.approx(0.5)
    assert '<svg' in figure.svg(validate=False)


def test_a_line_for_it_shows_how_it_is_written():
    with pytest.raises(PlacementError, match=r"two pins that are not opposite "
                                             r"each other.*write At\('\(x,y\)', "
                                             r"p=\.\.\., n=\.\.\.\)"):
        draw(LOUD, {**LOUD_AT, 'LS1': '(3,0)-(3,3)'}, parts=[SPEAKER])


def test_it_is_not_laid_out_by_itself():
    with pytest.raises(TopologyError, match='LS1: a speaker has two pins that '
                                            'are not opposite'):
        draw(LOUD, parts=[SPEAKER])


def test_its_marks():
    def svg(mark):
        return Diagram(LOUD, LOUD_AT, parts=[SPEAKER], annotations=[mark]).svg()
    # From the first pin, through it, to the second: in at p, out at n.
    assert svg(Current('LS1', 'i', spot='p')) == \
        svg(Current('LS1~p', 'i', toward='p'))
    assert svg(Current('LS1', 'i', spot='n')) == svg(Current('LS1~n', 'i'))
    with pytest.raises(ValueError, match='LS1 has its two pins not opposite.*'
                                         'Put a port'):
        svg(Voltage('LS1', 'v'))


def test_a_straight_part_is_as_before():
    lamp = Part('lamp', pins={'a': (0, 5), 'k': (10, 5)}, path='M 0,5 H 10')
    assert not lamp.placed_by_at
    draw([LOUD[0], ('lamp', 'L1', ('a', '0'), None)], parts=[lamp])
    with pytest.raises(PlacementError, match="is placed by a segment"):
        draw([LOUD[0], ('lamp', 'L1', ('a', '0'), None)],
             {'V1': '(0,0)-(0,3)', 'L1': At('(3,1)')}, parts=[lamp])


def test_a_part_drawn_the_wrong_way_round_or_on_end_says_so():
    for pins in ({'p': (10, 5), 'n': (0, 5)}, {'p': (5, 0), 'n': (5, 10)},
                 {'p': (0, 4), 'n': (10, 5)}):
        with pytest.raises(PartError, match=r"lying flat: 'p' belongs at \(0,5\)"):
            Part('x', pins=pins, path='M 0,5 H 10 M 5,0 V 10 M 0,4 V 5')


@pytest.mark.parametrize('like', ['V', 'gnd'])
def test_it_has_no_like(like):
    with pytest.raises(PartError, match='placed by At'):
        Part('x', pins={'p': (0, 3), 'n': (0, 7)}, path='M 0,3 V 7', like=like)


# --- more than three pins --------------------------------------------------------

def test_a_chip_with_six_pins_is_drawn_and_right():
    at = {
        'U1': At('(8,4)', trig='(5,U1.trig)', thr='(5,U1.thr)', dis='(3,U1.dis)',
                 out='(11,U1.out)', vcc='(8,0)', gnd='(8,9)'),
        'V1': '(0,0)-(0,9)', 'top': '(0,0)-(8,0)', 'foot': '(0,9)-(11,9)',
        'R1': '(3,0)-(3,U1.dis)', 'join': '(5,U1.trig)-(5,U1.thr)',
        'down': '(5,U1.thr)-(5,6)', 'R2': '(3,6)-(5,6)', 'C1': '(5,6)-(5,9)', 'RL': '(11,U1.out)-(11,9)',
        'lead': '(3,U1.dis)-(3,6)'}
    figure = Diagram(CHIP, at, parts=[TIMER])
    assert figure.problems() == []
    assert set(figure.placements['U1'].spec.pins('U1')) == set(TIMER.pins)
    ink = figure.placements['U1'].spec.pins('U1')['out'].x
    assert ink == pytest.approx(9.0, abs=STROKE)
    figure.svg()
    Diagram(CHIP, at, parts=[TIMER], annotations=[
        Current('U1', 'i', spot='out')]).svg()


def test_it_is_saved_and_read(tmp_path):
    path = tmp_path / 'f.json'
    figure = draw(LOUD, LOUD_AT, schematic_path=path, parts=[SPEAKER])
    assert load_schematic(path)['parts'][0] == SPEAKER
    assert draw_schematic(path).svg() == figure.svg()


def test_a_chip_can_come_from_a_file(tmp_path):
    marks = ''.join(f'<circle id="pin{i}-p{i}" cx="{x}" cy="{y}" r="0.3"/>'
                    for i, (x, y) in enumerate(
                        [(0, 2), (0, 5), (0, 8), (10, 5)], 1))
    file = tmp_path / 'chip.svg'
    file.write_text(f'<svg viewBox="0 0 10 10">{marks}<path d="M 0,0 H 10 V 10 '
                    f'H 0 Z" fill="none" stroke="black"/></svg>')
    assert list(Part.load(file).pins) == ['p1', 'p2', 'p3', 'p4']


# --- a name inside a part --------------------------------------------------------

def _noted(part, at, side='center', text='x'):
    figure = Diagram([('box', 'U1', ('a', 'b', 'c'), None)],
                     {'U1': At('(3,3)')}, parts=[part],
                     annotations=[Note(at, text, side=side)])
    with warnings.catch_warnings(record=True) as said:
        warnings.simplefilter('always')
        figure.svg(validate=False)
    return [str(w.message) for w in said if issubclass(w.category, LabelWarning)]


BOX = Part('box', {'a': (0, 5), 'b': (0, 15), 'c': (20, 10)},
           'M 0,0 H 20 V 20 H 0 Z', width=20, height=20)
FULL = Part('box', {'a': (0, 5), 'b': (0, 15), 'c': (20, 10)},
            solid='M 0,0 H 20 V 20 H 0 Z', width=20, height=20)


def test_a_pins_name_goes_inside_the_part():
    assert _noted(BOX, 'U1.a', 'right') == []
    assert _noted(BOX, (3, 3)) == []


def test_a_note_on_what_the_part_draws_is_told():
    assert 'over U1' in _noted(BOX, (2, 2.6), text=r'\mathrm{long}')[0]     # its edge
    assert 'over U1' in _noted(FULL, (3, 3))[0]                         # filled in
