"""The slips three people made using the package from its docs alone.

Each of these drew a wrong picture, or failed in words that did not say what
to change. One test for each, so that none of them comes back.
"""
import re
import warnings

import pytest

from circuit_diagram import (Current, Diagram, LabelWarning, Note, OpAmp,
                             PlacementError, Voltage, draw)
from circuit_diagram.layout import _crosses, _hits
from circuit_diagram.model import NetlistError

LOOP = [('V', 'V1', ('a', '0'), 'V_s'), ('R', 'R1', ('a', '0'), 'R')]
BOX = {'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)',
       'W1': '(0,0)-(3,0)', 'W2': '(0,3)-(3,3)'}


def _quiet(netlist, placement=None, **kw) -> Diagram:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return Diagram(netlist, placement, **kw)


def _warned(kind, action) -> list[str]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        action()
    return [str(w.message) for w in caught if issubclass(w.category, kind)]


# --- what is passed in -------------------------------------------------------

@pytest.mark.parametrize('scale', [0, -54, float('nan'), float('inf'), 'large',
                                   True])
def test_a_scale_must_be_a_positive_number(scale):
    with pytest.raises(ValueError, match="scale must be a positive number"):
        Diagram(LOOP).svg(scale=scale)


@pytest.mark.parametrize('color', ['notacolor', 'reed', '#12', 'rgb('])
def test_a_colour_must_be_one(color):
    with pytest.raises(ValueError, match="is not a colour"):
        Diagram(LOOP).svg(background=color)


@pytest.mark.parametrize('color', ['red', 'RoyalBlue', '#257eb8', '#fff',
                                   'rgb(37, 126, 184)', 'none', None])
def test_a_colour_that_is_one_is_taken(color):
    assert Diagram(LOOP).svg(background=color).startswith('<svg')


@pytest.mark.parametrize('name', ['fig.png', 'fig.PDF', 'fig.jpeg'])
def test_a_figure_is_not_written_under_another_format_s_name(tmp_path, name):
    with pytest.raises(ValueError, match="written as SVG only"):
        Diagram(LOOP).save(tmp_path / name)
    assert not (tmp_path / name).exists()


def test_a_figure_s_file_given_as_the_placement_says_to_name_it(tmp_path):
    with pytest.raises(PlacementError, match="path="):
        draw(LOOP, str(tmp_path / "fig.svg"))


def test_one_annotation_need_not_be_in_a_list():
    one = Diagram(LOOP, BOX, annotations=Voltage('R1', 'v'))
    assert one.svg() == Diagram(LOOP, BOX, annotations=[Voltage('R1', 'v')]).svg()


@pytest.mark.parametrize('netlist', [None, 'R R1 a b', 7])
def test_a_netlist_that_is_not_rows_says_so(netlist):
    with pytest.raises(NetlistError, match="list of rows"):
        Diagram(netlist)


def test_a_component_needs_a_name():
    with pytest.raises(NetlistError, match="name is empty"):
        Diagram([('R', ' ', ('a', 'b'), None)])


def test_a_mistyped_name_in_a_whole_placement_is_named():
    wrong = {('r1' if n == 'R1' else n): at for n, at in BOX.items()}
    with pytest.raises(PlacementError) as error:
        Diagram(LOOP, wrong)
    assert "R1 is not placed" in str(error.value)
    assert "did you mean 'R1'" in str(error.value)


def test_a_component_left_out_of_a_placement_with_wires_is_named():
    with pytest.raises(PlacementError, match="R1 is not placed"):
        Diagram(LOOP, {n: at for n, at in BOX.items() if n != 'R1'})


# --- labels ------------------------------------------------------------------

@pytest.mark.parametrize('label', [r'\,', r'\ ', r'\quad', '{}'])
def test_a_label_of_spacing_alone_draws_nothing(label):
    blank = Diagram([LOOP[0], ('R', 'R1', ('a', '0'), label)], BOX)
    assert [t.name for t in blank.build().labels] == ['V1']
    noted = Diagram(LOOP, BOX, annotations=[Note(label, at=(1.5, 1.5))])
    assert len(noted.build().labels) == 2


def _boxes(figure) -> dict:
    return {t.name: t.bounds() for t in figure.build().labels}


def test_a_label_and_a_voltage_on_its_side_do_not_share_the_place():
    figure = Diagram(LOOP, BOX, label_sides={'V1': 'left'},
                     annotations=[Voltage('R1', 'v_o', side='right')])
    boxes = _boxes(figure)
    mark = next(b for n, b in boxes.items() if n not in ('V1', 'R1'))
    assert not _hits(boxes['R1'], mark)
    assert not any(_hits(boxes['R1'], m) for m in figure.build().marks)


def test_two_labels_between_close_parts_are_kept_apart():
    net = [('I', 'I1', ('a', '0'), r'6\,\mathrm{A}'),
           ('R', 'R1', ('a', '0'), r'4\,\Omega'),
           ('R', 'R2', ('a', '0'), r'12\,\Omega')]
    at = {'I1': '(0,0)-(0,3)', 'R1': '(1.5,0)-(1.5,3)', 'R2': '(3,0)-(3,3)',
          'W1': '(0,0)-(3,0)', 'W2': '(0,3)-(3,3)'}
    boxes = _boxes(Diagram(net, at, label_sides={'I1': 'left', 'R2': 'left'}))
    a, b = boxes['R1'], boxes['R2']
    assert not _hits(a, b)
    # Clear, and with room between: stacked edge to edge they read as one.
    gap = max(b[1] - a[3], a[1] - b[3], b[0] - a[2], a[0] - b[2])
    assert gap > 0.05


def test_a_label_does_not_lie_across_a_wire():
    net = [('V', 'V1', ('a', '0'), 'V_s'), ('R', 'R1', ('a', 'b'), 'R_1'),
           ('tap', 'T1', ('b',), 'v_o'), ('R', 'R2', ('b', '0'), 'R_2')]
    at = {'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'T1': '(3,0)',
          'R2': '(3,0)-(3,3)', 'W1': '(3,0)-(5,0)', 'W2': '(0,3)-(3,3)'}
    figure = _quiet(net, at)
    box = _boxes(figure)['T1']
    for name in ('W1', 'W2', 'R1', 'R2'):
        p = figure.placements[name]
        assert not _crosses(box, (p.start.x, p.start.y, p.end.x, p.end.y)), name


def test_a_label_with_nowhere_to_go_is_said():
    net = [('V', 'V1', ('a', '0'), 'V_s'),
           ('R', 'R1', ('a', '0'), r'\mathrm{a\ very\ long\ label\ indeed}'),
           *[('R', f'R{k}', ('a', '0'), None) for k in (2, 3, 4, 5)]]
    at = {'V1': '(0,0)-(0,3)', 'R1': '(1,0)-(1,3)',
          **{f'R{k}': f'({k},0)-({k},3)' for k in (2, 3, 4, 5)},
          'W1': '(0,0)-(5,0)', 'W2': '(0,3)-(5,3)'}
    said = _warned(LabelWarning, lambda: Diagram(net, at).svg())
    assert said and 'R1' in said[0]
    assert not _warned(LabelWarning, lambda: Diagram(LOOP, BOX).svg())


# --- symbols -----------------------------------------------------------------

def _minus_of(figure, name) -> tuple[float, float]:
    """The minus sign of a source, as its extent across and down the page."""
    item = next(i for i in figure.build().items if i.name == name)
    sign = [p for p in item.primitives if hasattr(p, 'd')][-3]     # +, +, -
    xs, ys = (re.findall(r"(-?[\d.]+),(-?[\d.]+)", sign.d),) * 2
    points = [(float(x), float(y)) for x, y in xs]
    turn = item.angle % 180
    dx = abs(points[0][0] - points[-1][0])
    dy = abs(points[0][1] - points[-1][1])
    return (dx, dy) if turn == 0 else (dy, dx)


@pytest.mark.parametrize('at', ['(0,0)-(0,3)', '(0,3)-(0,0)', '(0,0)-(3,0)',
                                '(3,0)-(0,0)'])
@pytest.mark.parametrize('kind', ['V', 'v'])
def test_a_source_s_minus_is_level_whichever_way_it_runs(kind, at):
    figure = Diagram([(kind, 'X', ('a', 'b'), None)], {'X': at})
    across, down = _minus_of(figure, 'X')
    assert across > 0.1 and down == pytest.approx(0, abs=1e-9)


def test_an_upright_source_is_drawn_as_it_always_was():
    from circuit_diagram.style import (BODY_LENGTH, GLYPH_LENGTH,
                                       GLYPH_MINUS_OFFSET, GLYPH_PLUS_OFFSET,
                                       GLYPH_STROKE)
    from circuit_diagram.symbols import line
    figure = Diagram([('V', 'X', ('a', 'b'), None)], {'X': '(0,0)-(0,3)'})
    [item] = figure.build().items
    arm, color = GLYPH_LENGTH / 2.0, item.primitives[1].stroke
    plus, minus = GLYPH_PLUS_OFFSET * BODY_LENGTH, GLYPH_MINUS_OFFSET * BODY_LENGTH
    assert [p.d for p in item.primitives[1:4]] == [
        line(plus - arm, 0, plus + arm, 0, color, GLYPH_STROKE).d,
        line(plus, -arm, plus, arm, color, GLYPH_STROKE).d,
        line(minus, -arm, minus, arm, color, GLYPH_STROKE).d]


def _arrow_points_up(figure) -> bool:
    """Which way the first annotation stroke -- a current's head -- points."""
    head = figure.build().overlay[0]
    ys = [float(y) for _, y in re.findall(r"(-?[\d.]+),(-?[\d.]+)", head.d)]
    tip = max(ys, key=lambda y: abs(y - sum(ys) / len(ys)))
    return tip < sum(ys) / len(ys)


@pytest.mark.parametrize('kind', ['I', 'i'])
def test_a_current_on_a_current_source_follows_its_arrow(kind):
    net = [(kind, 'I1', ('a', '0'), 'I_s'), ('R', 'R1', ('a', '0'), 'R')]
    at = {**BOX, 'I1': BOX['V1']}
    del at['V1']
    # The source's arrow points at its first pin, here the upper one.
    assert _arrow_points_up(Diagram(net, at, annotations=[Current('I1', 'i')]))
    assert not _arrow_points_up(
        Diagram(net, at, annotations=[Current('I1', 'i', toward='n')]))
    # On anything else it still runs from the first pin to the second.
    assert not _arrow_points_up(
        Diagram(net, at, annotations=[Current('R1', 'i')]))


@pytest.mark.parametrize('facing', ['right', 'left'])
def test_flipping_an_op_amp_leaves_its_supplies_where_they_were(facing):
    plain = OpAmp('(3,3)', facing=facing).pins()
    flipped = OpAmp('(3,3)', facing=facing, flip=True).pins()
    assert flipped['cc'] == plain['cc'] and flipped['ee'] == plain['ee']
    assert flipped['inp'] == plain['inn'] and flipped['inn'] == plain['inp']
    assert plain['cc'].y < plain['ee'].y            # the positive one on top


# --- wires -------------------------------------------------------------------

def test_a_wire_that_ends_on_a_lead_is_joined_there():
    net = [('V', 'V1', ('a', '0'), 'V'), ('R', 'R1', ('a', 'e'), 'R_1'),
           ('R', 'RE', ('e', '0'), 'R_E'), ('C', 'CE', ('e', '0'), 'C_E')]
    at = {'V1': '(0,0)-(0,6)', 'R1': '(0,0)-(3,0)', 'RE': '(3,0)-(3,6)',
          'CE': '(6,1)-(6,6)', 'We': '(3,1)-(6,1)', 'Wg': '(0,6)-(6,6)'}
    figure = Diagram(net, at)
    assert figure.problems() == []
    assert set(figure.placements) == set(at)        # and no wire is added


def test_a_wire_that_ends_on_the_lead_of_another_net_is_a_short():
    net = [('V', 'V1', ('a', '0'), 'V'), ('R', 'R1', ('a', 'e'), 'R_1'),
           ('R', 'RE', ('e', '0'), 'R_E')]
    at = {'V1': '(0,0)-(0,6)', 'R1': '(0,0)-(3,0)', 'RE': '(3,0)-(3,6)',
          'Wg': '(0,6)-(3,6)', 'Wx': '(0,0.5)-(3,0.5)'}
    kinds = {i.kind for i in _quiet(net, at).problems()}
    assert 'short' in kinds


def test_an_open_end_is_drawn_as_written_and_nothing_is_said():
    # The user wrote it, and it is drawn: a wire run out, a net used once.
    out = Diagram(LOOP, {**BOX, 'Wd': '(3,0)-(5,0)'})
    once = [('V', 'V1', ('a', '0'), 'V_s'), ('R', 'R1', ('a', 'b'), 'R_1'),
            ('R', 'R2', ('c', '0'), 'R_2')]
    assert out.problems() == []
    assert not _warned(Warning, out.svg)
    assert not _warned(Warning, lambda: Diagram(once).svg())


# --- a few parts pinned ------------------------------------------------------

SIX = [('V', 'V1', ('a', '0'), 'V_s'), ('R', 'R1', ('a', 'b'), 'R_1'),
       ('R', 'R2', ('b', '0'), 'R_2'), ('R', 'R3', ('b', 'c'), 'R_3'),
       ('I', 'I1', ('0', 'c'), 'I_s'), ('R', 'R4', ('c', '0'), 'R_4')]


def _x(figure, name) -> float:
    p = figure.placements[name]
    return (p.start.x + p.end.x) / 2.0


def test_a_part_pinned_at_the_left_stays_at_the_left():
    figure = Diagram(SIX, {'V1': '(0,0)-(0,3)'})
    assert figure.problems() == []
    assert _x(figure, 'V1') == min(_x(figure, c.name)
                                   for c in figure.circuit.placeable)


def test_parts_pinned_in_a_row_keep_the_order_they_were_written_in():
    net = [('V', 'Vs', ('a', '0'), 'v_s'), ('R', 'R1', ('a', 'b'), 'R'),
           ('L', 'L1', ('b', 'c'), 'L'), ('C', 'C1', ('c', '0'), 'C'),
           ('gnd', 'G', ('0',), None)]
    figure = Diagram(net, {'R1': '(0,0)-(3,0)', 'L1': '(3,0)-(6,0)',
                           'C1': '(6,0)-(6,3)'})
    assert figure.problems() == []
    assert _x(figure, 'R1') < _x(figure, 'L1') < _x(figure, 'C1')
    assert _x(figure, 'Vs') < _x(figure, 'R1')


def test_pinning_a_part_where_it_would_stand_anyway_still_draws():
    net = [('V', 'V1', ('n1', '0'), 'V_1'), ('R', 'R1', ('n1', 'n2'), 'R_1'),
           ('R', 'R2', ('n2', '0'), 'R_2'), ('R', 'R3', ('n2', 'n3'), 'R_3'),
           ('C', 'C1', ('n3', '0'), 'C_1'), ('L', 'L1', ('n3', 'n4'), 'L_1'),
           ('R', 'R4', ('n4', '0'), 'R_4'), ('R', 'R5', ('n1', 'n4'), 'R_5'),
           ('I', 'I1', ('n5', '0'), 'I_1'), ('R', 'R6', ('n4', 'n5'), 'R_6'),
           ('v', 'E1', ('n6', '0'), '2v_x'), ('R', 'R7', ('n5', 'n6'), 'R_7'),
           ('gnd', 'G', ('0',), None)]
    figure = Diagram(net, {'V1': '(0,0)-(0,3)'})
    assert figure.problems() == []
    v1 = figure.placements['V1']
    assert v1.start.x == v1.end.x and v1.start.y < v1.end.y     # upright, + up


# --- coupled coils -------------------------------------------------------------

def test_coupled_coils_in_two_circuits_stand_facing_each_other():
    net = [('V', 'V1', ('a', '0'), 'V_s'), ('R', 'R1', ('a', 'b'), 'R_1'),
           ('L', 'L1', ('b', '0'), 'L_1'), ('L', 'L2', ('c', 'd'), 'L_2'),
           ('R', 'R2', ('c', 'e'), 'R_2'), ('R', 'RL', ('e', 'd'), 'Z_L'),
           ('K', 'M', ('L1', 'L2'), 'M')]
    figure = Diagram(net)
    assert figure.problems() == []
    one, two = figure.placements['L1'], figure.placements['L2']
    for coil in (one, two):
        assert coil.start.x == coil.end.x                       # upright
    others = [_x(figure, c.name) for c in figure.circuit.placeable
              if c.name not in ('L1', 'L2')]
    # Nothing stands between them: the first at its circuit's right edge,
    # the second at the left edge of its own.
    assert not [x for x in others if one.start.x < x < two.start.x]
    assert one.start.x < two.start.x


# --- long labels, and other alphabets --------------------------------------------

LONG = [('V', 'V1', ('a', '0'), 'V_s'), ('R', 'R1', ('a', 'b'), 'R_1'),
        ('R', 'R2', ('b', '0'), r'\mathrm{shunt\ resistor\ 10\,k\Omega}'),
        ('C', 'C1', ('b', '0'), r'\mathrm{decoupling\ 100\,nF}')]


@pytest.mark.parametrize('placement', [None, {'R1': '(0,0)-(3,0)'}])
@pytest.mark.parametrize('scale', [1, 1.5])
def test_a_worked_out_figure_makes_room_for_a_long_label(placement, scale):
    figure = Diagram(LONG, placement, component_scale=scale)
    assert figure.problems() == []
    assert not _warned(LabelWarning, figure.svg)
    drawing = figure.build()
    boxes = [t.bounds() for t in drawing.labels]
    assert not any(_hits(a, b) for i, a in enumerate(boxes)
                   for b in boxes[i + 1:])


def test_a_figure_with_short_labels_is_not_widened():
    short = [(*row[:3], row[1][0]) for row in LONG]
    bare = [(*row[:3], None) for row in LONG]
    assert Diagram(short).placements == Diagram(bare).placements


def test_a_figure_placed_by_hand_is_never_widened_and_names_what_is_covered():
    net = [LOOP[0], ('R', 'R1', ('a', '0'), r'\mathrm{a\ very\ long\ label}'),
           ('R', 'R2', ('a', '0'), None)]
    at = {'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)', 'R2': '(5,0)-(5,3)',
          'W1': '(0,0)-(5,0)', 'W2': '(0,3)-(5,3)'}
    figure = Diagram(net, at, label_sides={'R1': 'right'})
    assert figure.placements['R2'].start.x == 5
    [said] = _warned(LabelWarning, figure.svg)
    assert 'label of R1 is too long' in said and 'over R2' in said


def test_a_mark_over_a_neighbour_is_said_too():
    long = r'v_{a\ voltage\ with\ much\ to\ say}'
    figure = Diagram(LOOP, BOX, annotations=[Voltage('V1', long, side='right')])
    assert any('over R1' in said for said in _warned(LabelWarning, figure.svg))
    fits = Diagram(LOOP, BOX, annotations=[Voltage('R1', 'v')])
    assert not _warned(LabelWarning, fits.svg)


def _has_chinese() -> bool:
    from matplotlib import font_manager

    from circuit_diagram.text import _WIDE_FONTS
    return any(0x96fb in font_manager.get_font(f.fname).get_charmap()
               for f in font_manager.fontManager.ttflist
               if f.name in _WIDE_FONTS)


def test_a_label_in_chinese_is_set_or_refused_and_never_boxes():
    net = [('R', 'R1', ('a', 'b'), ('電阻', 'R_1'))]
    if not _has_chinese():
        with pytest.raises(ValueError, match='電阻'):
            Diagram(net).svg()
        return
    figure = Diagram(net)
    first, again = figure.svg(), Diagram(net).svg()
    assert first == again                   # and not only the first time
    from circuit_diagram.text import typeset
    assert typeset('電阻', 1).d != typeset('電容', 1).d


def test_chinese_and_latex_go_on_separate_lines():
    for _ in range(2):                      # the second time as well
        with pytest.raises(ValueError, match='as a tuple'):
            Diagram([('R', 'R1', ('a', 'b'), '電阻R_1')]).svg()


def test_a_missing_folder_is_said_before_the_layout_runs(tmp_path, monkeypatch):
    from circuit_diagram import network_layout
    monkeypatch.setattr(network_layout, "solve",
                        lambda *a, **k: pytest.fail("the layout ran"))
    for where in ({'path': tmp_path / 'no' / 'fig.svg'},
                  {'schematic_path': tmp_path / 'no' / 'fig.json'}):
        with pytest.raises(FileNotFoundError, match="Make it first"):
            draw(LOOP, **where)


def test_show_clears_up_after_earlier_calls(tmp_path, monkeypatch):
    import os
    import tempfile
    import webbrowser
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(webbrowser, "open", lambda url: True)
    figure = Diagram(LOOP, BOX)
    figure.show()
    [old] = tmp_path.glob("*.html")
    figure.show()
    assert old.exists() and len(list(tmp_path.glob("*.html"))) == 2
    os.utime(old, (0, 0))                       # long ago
    figure.show()
    assert not old.exists() and len(list(tmp_path.glob("*.html"))) == 2
