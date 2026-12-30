"""The marks and labels as one language: the same name means the same, accepts
the same and does the same when it is left out."""
import inspect
import json

import pytest

from circuit_diagram import (At, Coupling, Current, Diagram, Label, Mesh, Note,
                             OpAmp, Part, TextStyle, Voltage, draw, load_schematic)

NET = [('V', 'V1', ('a', '0'), 'V_1'), ('R', 'R1', ('a', 'b'), 'R_1'),
       ('C', 'C1', ('b', '0'), 'C_1')]
AT = {'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'C1': '(3,0)-(3,3)',
      'W': '(0,3)-(3,3)'}
MARKS = (Voltage, Current, Mesh, Note, Coupling)
SIDES = ('left', 'right', 'above', 'below')


def label(name, *marks, labels=None, net=NET, at=AT, **kw):
    drawing = Diagram(net, at, annotations=marks, labels=labels, **kw).build()
    return next(t for t in drawing.labels if t.name == name)


# --- one language ------------------------------------------------------------

def test_every_option_is_written_by_name_and_shared_ones_agree():
    options = {}
    for kind in MARKS:
        params = list(inspect.signature(kind).parameters.values())
        assert params[1].name == 'label'
        for p in params[2:]:
            assert p.kind is p.KEYWORD_ONLY, (kind, p)
            options.setdefault(p.name, []).append((kind, p.default))
    for shared in ('style', 'offset'):
        assert [d for _k, d in options[shared]] == [None] * len(MARKS)
    assert {d for k, d in options['side'] if k is not Note} == {None}


@pytest.mark.parametrize('part, fits, how', [
    ('R1', ('above', 'below'), 'lies flat'),
    ('C1', ('left', 'right'), 'stands upright')])
@pytest.mark.parametrize('side', SIDES)
def test_a_side_means_the_same_everywhere(part, fits, how, side):
    ways = [dict(annotations=[Voltage(part, 'v', side=side)]),
            dict(annotations=[Current(part, 'i', side=side)]),
            dict(labels={part: side}), dict(labels={part: Label(side)})]
    for way in ways:
        if side in fits:
            Diagram(NET, AT, **way).svg()
        else:
            with pytest.raises(ValueError, match=f"{part} {how}: use "):
                Diagram(NET, AT, **way).svg()


@pytest.mark.parametrize('kind', [Voltage, Current])
@pytest.mark.parametrize('part, sides', [('R1', ('above', 'below')),
                                         ('C1', ('left', 'right'))])
def test_a_mark_without_a_side_takes_the_one_the_label_leaves(kind, part, sides):
    for side in sides:
        mark = kind(part, 'x')
        name = f'{part}-{"v" if kind is Voltage else "i"}'
        both = Diagram(NET, AT, annotations=[mark], labels={part: side}).build()
        at = {t.name: t for t in both.labels}
        axis = 'by' if side in ('above', 'below') else 'bx'
        first = side in ('above', 'left')
        assert (getattr(at[part], axis) < getattr(at[name], axis)) == first


def test_a_slanted_part_takes_every_side():
    at = {'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,3)', 'C1': '(3,3)-(0,3)'}
    for side in SIDES:
        Diagram(NET, at, labels={'R1': side},
                annotations=[Voltage('R1', 'v', side=side)]).svg(validate=False)


@pytest.mark.parametrize('mark, name', [
    (Voltage('C1', 'v', side='right'), 'C1-v'), (Current('R1', 'i'), 'R1-i'),
    (Mesh((1.5, 1.5), 'i_1'), 'mesh-0'), (Note((1, 1), 'n'), 'note-0')])
def test_an_offset_moves_the_label_of_any_mark(mark, name):
    from dataclasses import replace
    before = label(name, mark)
    after = label(name, replace(mark, offset=(0.5, -0.25)))
    assert (after.x - before.x, after.y - before.y) == pytest.approx((0.5, -0.25))


@pytest.mark.parametrize('bad', [0.5, 'x', (1,), (float('nan'), 0)])
def test_an_offset_is_two_numbers(bad):
    for way in (dict(annotations=[Current('R1', 'i', offset=bad)]),
                dict(labels={'R1': Label(offset=bad)})):
        with pytest.raises(ValueError, match='R1.*offset is how far it moves'):
            Diagram(NET, AT, **way).svg()


# --- the pins of the user's own parts ------------------------------------------

LED = Part('LED', pins={'a': (0, 5), 'k': (10, 5)}, path='M 0,0 V 10 L 10,5 Z')
LIT = [NET[0], ('LED', 'D1', ('a', '0'), None)]
LIT_AT = {'V1': '(0,0)-(0,3)', 'D1': '(3,0)-(3,3)'}


def test_a_pins_own_name_is_as_good_as_p_and_n():
    def svg(*marks):
        return Diagram(LIT, LIT_AT, parts=[LED], annotations=marks).svg()
    assert svg(Voltage('D1', 'v', plus='k')) == svg(Voltage('D1', 'v', plus='n'))
    assert svg(Current('D1', 'i', spot='a', toward='a')) == \
        svg(Current('D1', 'i', spot='p', toward='p'))
    for mark in (Voltage('D1', 'v', plus='c'), Current('D1', 'i', spot='c'),
                 Current('D1', 'i', toward='c')):
        with pytest.raises(ValueError, match="'D1' has no pin 'c'; its pins are "
                                             "'a', 'k', 'p', 'n'"):
            svg(mark)


NPN = Part('npn', pins={'b': (0, 5), 'c': (5, 0), 'e': (5, 10)},
           path='M 0,5 H 5 M 5,0 V 10')
STAGE = [('V', 'V1', ('a', '0'), None), ('npn', 'Q1', ('a', 'c', '0'), None),
         ('R', 'R1', ('c', '0'), None)]
STAGE_AT = {'Q1': At('(3,3)', b='(0,3)', c='(3,0)', e='(3,6)'),
            'V1': '(0,3)-(0,6)', 'R1': '(6,0)-(6,6)', 'W': '(3,0)-(6,0)',
            'X': '(0,6)-(6,6)'}


def test_a_current_at_a_chip_names_the_pin():
    def svg(*marks):
        return Diagram(STAGE, STAGE_AT, parts=[NPN], annotations=marks).svg()
    assert svg(Current('Q1', 'i', spot='c')) == svg(Current('Q1~c', 'i'))
    into = svg(Current('Q1', 'i', spot='c', toward='c'))
    assert into == svg(Current('Q1~c', 'i', toward='p'))
    with pytest.raises(ValueError, match="needs spot= to say which: 'b', 'c', 'e'"):
        svg(Current('Q1', 'i'))
    with pytest.raises(ValueError, match='Q1 has 3 pins.*Put a port between'):
        svg(Voltage('Q1', 'v'))


# --- what was written before ---------------------------------------------------

@pytest.mark.parametrize('write, says', [
    (lambda: draw(NET, label_sides={'R1': 'below'}), 'label_sides= is now labels='),
    (lambda: draw(NET, label_offsets={'R1': (0, 1)}), r'Label\(offset='),
    (lambda: Diagram(NET, label_styles={}), r'Label\(style=TextStyle'),
    (lambda: draw(NET, lables={}), "no setting 'lables'. Did you mean 'labels'"),
    (lambda: Current('R1', 'i', at=1), "Current has no 'at': write spot="),
    (lambda: Voltage('R1', 'v', 'left'), "every option by its name, as Voltage"),
    (lambda: Note('a', at='R1.p'), 'Note takes the point first'),
    (lambda: Note('a', (0, 0)), 'Note takes the point first'),
    (lambda: Coupling('K1', ('p', 'n')), r"dots=\('p', 'n'\)")])
def test_the_old_way_says_how_to_write_it_now(write, says):
    with pytest.raises(TypeError, match=says):
        write()


def test_a_label_setting_of_the_wrong_kind_is_an_error():
    with pytest.raises(ValueError, match=r"labels\['R1'\] must be a side"):
        Diagram(NET, AT, labels={'R1': (0, 1)}).svg()


def test_a_file_of_0_1_0_draws_the_same():
    old = {
        'version': 1, 'netlist': NET, 'placement': AT,
        'label_sides': {'V1': 'left', 'C1': 'right'},
        'label_offsets': {'R1': [0, -0.2], 'C1-v': [0.1, 0], 'mesh-2': [0, 0.1]},
        'label_styles': {'R1': {'color': 'red'}, 'V1': {'size': 0.4}},
        'annotations': [
            {'kind': 'voltage', 'component': 'C1', 'label': 'v', 'offset': 0.9},
            {'kind': 'current', 'segment': 'R1', 'label': 'i', 'at': 1},
            {'kind': 'mesh', 'centre': [1.5, 1.5], 'label': 'i_1'},
            {'kind': 'note', 'label': 'a', 'at': [0, 0], 'side': 'above'}]}
    back = load_schematic(json.loads(json.dumps(old)))
    assert back['version'] == 2
    assert back['labels'] == {
        'V1': Label('left', style=TextStyle(size=0.4)), 'C1': 'right',
        'R1': Label(offset=(0, -0.2), style=TextStyle(color='red'))}
    assert back['annotations'] == (
        Voltage('C1', 'v', side='left', distance=0.9, offset=(0.1, 0)),
        Current('R1', 'i', spot=1), Mesh((1.5, 1.5), 'i_1', offset=(0, 0.1)),
        Note((0, 0), 'a', side='above'))


def test_an_opamps_supply_wire_can_carry_a_current():
    net = [('opamp', 'U1', ('p', 'n', 'o'), None), ('R', 'R1', ('n', 'o'), 'R'),
           ('tap', 'T1', ('p',), None)]
    at = {'U1': OpAmp('(3,3)', inp='(0,U1.inp)', inn='(1,U1.inn)', out='(6,3)'),
          'T1': '(0,U1.inp)', 'a': '(1,U1.inn)-(1,6)', 'R1': '(1,6)-(6,6)',
          'b': '(6,6)-(6,3)'}
    Diagram(net, at, annotations=[Current('U1', 'i', spot='inp')]).svg()


# --- a pin with its part in front -------------------------------------------------

PAIR = [('V', 'V1', ('a', '0'), None), ('L', 'L1', ('a', '0'), None),
        ('L', 'L2', ('b', 'c'), None), ('R', 'R1', ('b', 'c'), None),
        ('K', 'M1', ('L1', 'L2'), 'M')]


def _drawn(*marks):
    return Diagram(PAIR, annotations=marks).svg()


@pytest.mark.parametrize('short, full', [
    (Voltage('R1', 'v', plus='n'), Voltage('R1', 'v', plus='R1.n')),
    (Current('R1', 'i', spot='n'), Current('R1', 'i', spot='R1.n')),
    (Current('R1', 'i', toward='p'), Current('R1', 'i', toward='R1.p')),
    (Coupling('M1', dots=('p', 'n')), Coupling('M1', dots=('L1.p', 'L2.n'))),
    (Coupling('M1', dots=('p', 'n')), Coupling('M1', dots=('L2.n', 'L1.p'))),
    (Coupling('M1', dots=('p', 'n')), Coupling('M1', dots=('p', 'L2.n'))),
])
def test_a_pin_may_be_written_in_full(short, full):
    assert _drawn(short) == _drawn(full) != _drawn()


def test_a_pin_of_ones_own_part_in_full():
    chip = Part('chip', {'a': (0, 5), 'k': (6, 0), 'g': (6, 10)},
                'M 0,5 H 6 M 6,0 V 10')
    net = [('chip', 'U1', ('x', 'y', '0'), None), ('R', 'R1', ('x', '0'), None),
           ('R', 'R2', ('y', '0'), None)]
    at = {'U1': At('(3,3)'), 'R1': '(0,3)-(0,6)', 'R2': '(6,1)-(6,4)'}

    def drawn(**how):
        return Diagram(net, at, parts=[chip],
                       annotations=[Current('U1', 'i', **how)]).svg()
    assert drawn(spot='k', toward='k') == drawn(spot='U1.k', toward='U1.k')
    assert drawn(spot='k') == drawn(spot='U1.k')


@pytest.mark.parametrize('mark, says', [
    (Voltage('R1', 'v', plus='L1.p'), "is a pin of 'L1', and this mark is on 'R1'"),
    (Current('R1', 'i', spot='L1.p'), "is a pin of 'L1', and this mark is on 'R1'"),
    (Current('R1', 'i', toward='R1.x'), "has no pin 'x'"),
    (Coupling('M1', dots=('L1.p', 'R1.n')), r"as \('p', 'n'\) or \('L1.p', 'L2.n'\)"),
    (Coupling('M1', dots=('L1.p', 'L1.n')), 'one pin for each coil'),
    (Coupling('M1', dots=('p',)), 'one pin for each coil'),
    (Coupling('M1', dots=('p', 3)), 'one pin for each coil'),
    (Current('R1.n', 'i'), r"Write Current\('R1', ..., spot='n'\)"),
    (Voltage('R1.n', 'v'), r"Write Voltage\('R1', ...\), with plus='n'"),
    (Voltage('R9.n', 'v'), 'not in the figure'),
])
def test_a_pin_in_the_wrong_place_says_what_to_write(mark, says):
    with pytest.raises(ValueError, match=says):
        _drawn(mark)
