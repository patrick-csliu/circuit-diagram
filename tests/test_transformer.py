"""The ideal transformer: a ``T`` row linking two coils."""
import re
import warnings

import pytest

from circuit_diagram import (Coupling, Diagram, LabelWarning, NetlistError,
                             draw_schematic)
from circuit_diagram.style import CORE_GAP, CORE_LENGTH, STROKE, WINDINGS_APART

NET = [('V', 'V1', ('a', '0'), None), ('R', 'R1', ('a', 'b'), None),
       ('L', 'L1', ('b', '0'), None), ('L', 'L2', ('c', 'd'), None),
       ('R', 'R2', ('c', 'd'), None), ('T', 'T1', ('L1', 'L2'), '1{:}2')]
#: Its first circuit is two squares tall, with the winding in the upper one.
TALL = [('V', 'V1', ('a', '0'), None), ('R', 'R1', ('t', 'a'), None),
        ('C', 'C1', ('t', 'u'), None), ('L', 'L1', ('u', 'm'), None),
        ('R', 'R2', ('a', 'm'), None), ('R', 'R3', ('m', 'k'), None),
        ('C', 'C2', ('0', 'k'), None), ('L', 'L2', ('p', 'q'), None),
        ('C', 'C3', ('p', 'o'), None), ('R', 'R4', ('o', 'g'), None),
        ('R', 'R5', ('q', 'g'), None), ('port', 'P1', ('o', 'g'), None),
        ('T', 'T1', ('L1', 'L2'), '1{:}2')]


def _coils(apart=WINDINGS_APART, **more):
    x = f'{apart:g}'
    return Diagram([NET[2], NET[3], NET[5]],
                   {'L1': '(0,0)-(0,3)', 'L2': f'({x},0)-({x},3)'}, **more)


def _lines(figure):
    """The core's lines: those of the marks that are straight and upright."""
    out = []
    for p in figure.build().overlay:
        m = re.fullmatch(r"M ([-\d.]+),([-\d.]+) L ([-\d.]+),([-\d.]+)",
                         getattr(p, 'd', ''))
        if m:
            out.append((tuple(map(float, m.groups())), p.width))
    return out


def _labels(figure):
    return {t.name: t.bounds() for t in figure.build().labels}


def test_the_core_stands_midway_between_the_windings():
    lines = _lines(_coils())
    middle = WINDINGS_APART / 2
    assert [w for _at, w in lines] == [STROKE] * 2
    for (at, _w), x in zip(lines, (middle - CORE_GAP / 2, middle + CORE_GAP / 2)):
        assert at == pytest.approx((x, 1.5 - CORE_LENGTH / 2,
                                    x, 1.5 + CORE_LENGTH / 2), abs=1e-5)


def test_the_ratio_is_above_and_the_word_below():
    at = _labels(_coils())
    assert at['T1-k'][3] < 0 and at['T1-word'][1] > 3
    assert 'T1-word' not in _labels(_coils(annotations=[Coupling('T1', word='')]))


def test_the_word_keeps_off_a_wire_that_runs_on():
    figure = Diagram([NET[2], NET[3], NET[5], ('R', 'R3', ('0', 'e'), None)],
                     {'L1': '(0,0)-(0,3)', 'L2': '(0.86,0)-(0.86,3)',
                      'R3': '(0,3)-(0,6)'})
    assert _labels(figure)['T1-word'][0] > STROKE / 2


def test_coils_not_side_by_side_are_marked_as_coupled_coils_are():
    flat = Diagram([NET[2], NET[3], NET[5]],
                   {'L1': '(0,0)-(0,3)', 'L2': '(3,0)-(6,0)'})
    assert _lines(flat) != [] and all(at[0] != at[2] for at, _w in _lines(flat))
    assert flat.problems() == []


def test_a_mutual_inductance_can_have_a_core():
    net = [NET[2], NET[3], ('K', 'M1', ('L1', 'L2'), 'M')]
    at = {'L1': '(0,0)-(0,3)', 'L2': '(1,0)-(1,3)'}
    figure = Diagram(net, at, annotations=[Coupling('M1', mark='core')])
    assert len(_lines(figure)) == 2 and 'M1-word' not in _labels(figure)
    assert _lines(Diagram(net, at)) == []


@pytest.mark.parametrize("netlist", [NET, TALL])
def test_the_windings_are_laid_out_side_by_side_and_level(netlist):
    figure = Diagram(netlist, annotations=[Coupling('T1', dots=('p', 'n'))])
    assert figure.problems() == []
    a, b = figure.placements['L1'], figure.placements['L2']
    assert a.start.x == a.end.x and b.start.x == b.end.x
    assert b.start.x - a.start.x == pytest.approx(WINDINGS_APART)
    assert {a.start.y, a.end.y} == {b.start.y, b.end.y}
    ys = [y for p in figure.placements.values() for y in (p.start.y, p.end.y)]
    assert min(ys) == 0


def test_a_circuit_fed_by_a_winding_ends_at_its_output():
    at = Diagram(TALL).placements
    right = [at[n] for n in ('L2', 'C3', 'R4', 'R5', 'P1')]
    assert at['P1'].start.x == max(p.start.x for p in right)
    assert at['L2'].start.x == min(min(p.start.x, p.end.x) for p in right)


def test_it_links_two_coils_and_is_saved(tmp_path):
    with pytest.raises(NetlistError, match='not an inductor'):
        Diagram(NET[:-1] + [('T', 'T1', ('L1', 'R2'), None)])
    figure = Diagram(NET, annotations=[Coupling('T1', dots=('p', 'p'), word='')])
    figure.save_schematic(tmp_path / 't.json')
    assert draw_schematic(tmp_path / 't.json').svg() == figure.svg()


# --- sides that share their ground -------------------------------------------------

def _shared(kind='T', ground='0', symbol=True, more=()):
    return [('V', 'V1', ('a', ground), 'V_s'), ('R', 'R1', ('a', 'b'), 'R_1'),
            ('L', 'L1', ('b', ground), None), ('L', 'L2', ('c', ground), None),
            ('R', 'RL', ('c', ground), 'R_L'),
            (kind, 'T1', ('L1', 'L2'), '1{:}2'), *more,
            *([('gnd', 'G1', (ground,), None)] if symbol else [])]


@pytest.mark.parametrize('kind, apart', [('T', WINDINGS_APART), ('K', 1.0)])
@pytest.mark.parametrize('ground, symbol', [('0', True), ('0', False), ('g', True),
                                            ('g', False)])
def test_the_coils_stand_side_by_side(kind, apart, ground, symbol):
    figure = Diagram(_shared(kind, ground, symbol))
    assert figure.problems() == []
    one, other = (figure.placements[n] for n in ('L1', 'L2'))
    assert one.start.x == one.end.x and other.start.x == other.end.x
    assert other.start.x - one.start.x == pytest.approx(apart)
    assert one.start.y == other.start.y
    with warnings.catch_warnings():
        warnings.simplefilter('error', LabelWarning)
        figure.svg()                            # the word is clear of the ground


def test_what_only_the_ground_joins_goes_with_the_first():
    figure = Diagram(_shared(more=[('I', 'I9', ('z', '0'), None),
                                   ('R', 'R9', ('z', '0'), None)]))
    assert figure.problems() == []
    assert figure.placements['L2'].start.x - figure.placements['L1'].start.x == \
        pytest.approx(WINDINGS_APART)


def test_an_autotransformer_is_one_circuit_still():
    figure = Diagram([('V', 'V1', ('a', '0'), None), ('L', 'L1', ('a', 'm'), None),
                      ('L', 'L2', ('m', '0'), None), ('R', 'RL', ('m', '0'), None),
                      ('K', 'M1', ('L1', 'L2'), 'M')])
    assert figure.problems() == []
    assert not [n for n in figure.placements if n.endswith('_joined')]
