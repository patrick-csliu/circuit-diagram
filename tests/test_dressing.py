"""Text styles, component_scale, voltage spans, label sliding, network boxes."""
import re

import pytest

from circuit_diagram import (Box, Diagram, Mesh, PlacementError, TextStyle,
                             Voltage, load_schematic)
from circuit_diagram.layout import _body_box, _hits
from circuit_diagram.style import (ANNOTATION_STROKE, BOX_DEPTH, BOX_MARGIN,
                                   LABEL_GAP, SOURCE_RADIUS)
from circuit_diagram.text import DEFAULT_TEXT, FONTS, resolve, typeset

LOOP = [('V', 'V1', ('a', 'b'), r'V_S'), ('R', 'R1', ('a', 'b'), r'R_1')]
LOOP_AT = {'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)',
           'W_t': '(0,0)-(3,0)', 'W_b': '(0,3)-(3,3)'}


def label(drawing, name):
    return next(t for t in drawing.labels if t.name == name)


# --- TextStyle ---------------------------------------------------------------

def test_an_unknown_font_is_refused_by_name():
    with pytest.raises(ValueError, match="must be one of"):
        TextStyle(font="comic")


def test_a_style_lays_only_its_set_fields_over_another():
    base = TextStyle(size=1.0, font="cm", color="#000", italic=True)
    merged = TextStyle(color="#f00").over(base)
    assert merged == TextStyle(size=1.0, font="cm", color="#f00", italic=True)


def test_resolve_starts_from_the_default_and_goes_general_to_specific():
    figure = TextStyle(font="cm")
    item = TextStyle(size=0.3)
    got = resolve(figure, None, item)
    assert (got.font, got.size, got.color) == ("cm", 0.3, DEFAULT_TEXT.color)


@pytest.mark.parametrize("font", [f for f in FONTS if f != "stix"])
def test_each_font_sets_differently(font):
    assert typeset("R_1", 1.0, font=font).d != typeset("R_1", 1.0).d


def test_upright_differs_and_leaves_italic_alone():
    italic = typeset("R_1 x", 1.0).d
    upright = typeset("R_1 x", 1.0, italic=False).d
    assert upright != italic
    assert typeset("R_1 x", 1.0).d == italic      # the cache did not mix them


def test_colour_and_size_reach_the_svg():
    plain = Diagram(LOOP, LOOP_AT)
    styled = Diagram(LOOP, LOOP_AT, text=TextStyle(size=0.6),
                     label_styles={'R1': TextStyle(color="#c00000")})
    assert '#c00000' in styled.svg()
    assert label(styled.build(), 'V1').bh > label(plain.build(), 'V1').bh


def test_an_annotation_carries_its_own_style():
    d = Diagram(LOOP, LOOP_AT, annotations=[
        Voltage('R1', 'v', side='left', style=TextStyle(color="#00aa00"))])
    assert label(d.build(), 'R1-v').color == "#00aa00"


# --- component_scale ---------------------------------------------------------

def test_scale_shortens_the_wires_and_keeps_the_symbols():
    one = Diagram(LOOP, LOOP_AT)
    two = Diagram(LOOP, LOOP_AT, component_scale=2)
    r1 = next(i for i in one.build().items if i.name == 'R1')
    r2 = next(i for i in two.build().items if i.name == 'R1')
    assert r2.cx == pytest.approx(r1.cx / 2)
    body = [p for p in r1.primitives if not p.under]
    assert body == [p for p in r2.primitives if not p.under]


def test_scale_makes_the_page_smaller_not_the_symbols_bigger():
    width = lambda d: float(re.search(r'width="([\d.]+)"', d.svg()).group(1))
    assert width(Diagram(LOOP, LOOP_AT, component_scale=2)) < \
        width(Diagram(LOOP, LOOP_AT))


def test_your_coordinates_are_kept_for_checking_and_saving():
    d = Diagram(LOOP, LOOP_AT, component_scale=2)
    assert d.placements['R1'].start.x == 3.0
    assert d.problems() == []


def test_a_mesh_centre_moves_with_the_grid():
    d = Diagram(LOOP, LOOP_AT, component_scale=2,
                annotations=[Mesh((1.5, 1.5), 'I')])
    x0, y0, x1, y1 = d.build().marks[0]
    assert (x0 + x1) / 2 == pytest.approx(0.75)


def test_a_segment_squeezed_below_its_body_says_why():
    with pytest.raises(PlacementError, match="component_scale=4"):
        Diagram(LOOP, LOOP_AT, component_scale=4).build()


@pytest.mark.parametrize("bad", [0, -1])
def test_the_scale_must_be_positive(bad):
    with pytest.raises(ValueError, match="positive"):
        Diagram(LOOP, LOOP_AT, component_scale=bad)


# --- Voltage: span and clearance ---------------------------------------------

def _plus_y(drawing):
    """y of the vertical stroke of the +."""
    ys = [float(v) for v in re.findall(r",(-?[\d.]+)", drawing.overlay[1].d)]
    return sum(ys) / len(ys)


def test_an_ends_span_runs_out_to_the_terminals():
    """test12's V_S: the marks almost touch the port rings -- 0.43 in from
    each end of the segment, where the body span keeps them by the symbol."""
    at = dict(LOOP_AT, R1='(3,0)-(3,6)', W_b='(0,3)-(0,6)', W_b2='(0,6)-(3,6)')
    body = Diagram(LOOP, at, annotations=[Voltage('R1', 'v', side='left')])
    ends = Diagram(LOOP, at, annotations=[
        Voltage('R1', 'v', side='left', span='ends')])
    assert _plus_y(ends.build()) < _plus_y(body.build())
    assert _plus_y(ends.build()) == pytest.approx(0.43)


def test_an_ends_span_never_comes_closer_than_the_body():
    """On a short segment the two spans agree."""
    body = Diagram(LOOP, LOOP_AT, annotations=[Voltage('R1', 'v', side='left')])
    ends = Diagram(LOOP, LOOP_AT, annotations=[
        Voltage('R1', 'v', side='left', span='ends')])
    assert _plus_y(ends.build()) <= _plus_y(body.build())


def test_the_segment_span_is_gone():
    with pytest.raises(ValueError, match="body, ends"):
        Diagram(LOOP, LOOP_AT, annotations=[
            Voltage('R1', 'v', span='segment')]).build()


def test_the_marks_are_drawn_slimmer_than_a_wire():
    drawing = Diagram(LOOP, LOOP_AT, annotations=[
        Voltage('R1', 'v', side='left')]).build()
    assert all(m.width == ANNOTATION_STROKE for m in drawing.overlay[:3])


def test_an_unknown_span_is_refused():
    with pytest.raises(ValueError, match="span"):
        Diagram(LOOP, LOOP_AT, annotations=[
            Voltage('R1', 'v', span='wire')]).build()


def test_a_voltage_on_a_source_clears_its_circle():
    d = Diagram(LOOP, LOOP_AT, label_sides={'V1': 'right'},
                annotations=[Voltage('V1', r'V_{long}', side='left')])
    text = label(d.build(), 'V1-v')
    assert text.bx + text.bw <= -SOURCE_RADIUS - LABEL_GAP + 1e-6


# --- sliding labels clear ----------------------------------------------------

def test_a_label_on_a_mesh_loop_slides_along_its_component():
    at = {'V1': '(0,0)-(0,6)', 'R1': '(3,0)-(3,6)',
          'W_t': '(0,0)-(3,0)', 'W_b': '(0,6)-(3,6)'}
    free = label(Diagram(LOOP, at).build(), 'R1')
    d = Diagram(LOOP, at, label_sides={'R1': 'right'},
                annotations=[Mesh((4.2, 3.0), 'I')])
    moved = label(d.build(), 'R1')
    assert moved.x == pytest.approx(free.x)          # along the axis only
    assert moved.y != pytest.approx(free.y)
    assert not _hits(moved.bounds(), d.build().marks[0])


def test_a_label_that_hits_nothing_never_moves():
    assert label(Diagram(LOOP, LOOP_AT).build(), 'R1').y == \
        label(Diagram(LOOP, LOOP_AT, annotations=[
            Mesh((20, 20), 'far')]).build(), 'R1').y


def test_a_manual_offset_wins_and_is_exact():
    free = label(Diagram(LOOP, LOOP_AT).build(), 'R1')
    nudged = label(Diagram(LOOP, LOOP_AT,
                           label_offsets={'R1': (0.2, -0.5)}).build(), 'R1')
    assert (nudged.x - free.x, nudged.y - free.y) == \
        pytest.approx((0.2, -0.5))


def test_a_body_box_covers_the_symbol_not_the_leads():
    d = Diagram(LOOP, LOOP_AT)
    x0, y0, x1, y1 = _body_box(d.circuit['V1'], d.placements['V1'])
    assert (x1 - x0) == pytest.approx(2 * SOURCE_RADIUS)
    assert (y1 - y0) < 3.0


# --- the network box -----------------------------------------------------------

NET = [('R', 'R1', ('a', 'b'), r'R'), ('R', 'R2', ('c', 'd'), r'R')]
NET_AT = {'R1': '(0,0)-(0,3)', 'W1': '(0,0)-(2,0)', 'W2': '(0,3)-(2,3)',
          'R2': '(4,0)-(4,3)', 'W3': '(3,0)-(4,0)', 'W4': '(3,3)-(4,3)',
          'N': Box(left='(2,0)-(2,3)', right='(3,0)-(3,3)', label='N')}


def test_a_two_port_box_spans_its_ports_and_overhangs_them():
    assert NET_AT['N'].rect() == (2, -BOX_MARGIN, 3, 3 + BOX_MARGIN)


def test_a_one_port_box_stands_off_its_port():
    assert Box(left='(2,0)-(2,3)').rect() == \
        (2, -BOX_MARGIN, 2 + BOX_DEPTH, 3 + BOX_MARGIN)
    assert Box(right='(2,0)-(2,3)', depth=0.5).rect()[0] == 1.5


def test_a_port_must_run_along_its_side():
    with pytest.raises(PlacementError, match="share an x"):
        Box(left='(2,0)-(3,0)').rect()


def test_a_box_is_drawn_and_joins_no_nets():
    d = Diagram(NET, NET_AT)
    assert d.problems() == []            # a and c, b and d stay separate
    assert any(i.name == 'N' for i in d.build().items)
    assert label(d.build(), 'N')


def test_a_box_needs_the_whole_placement():
    with pytest.raises(PlacementError, match="whole placement"):
        Diagram(NET, {'R1': '(0,0)-(0,3)',
                      'N': Box(left='(2,0)-(2,3)')})


def test_an_unreached_box_terminal_is_reported():
    at = dict(NET_AT)
    del at['W2']
    at['W2x'] = '(0,3)-(1,3)'
    kinds = {i.kind for i in Diagram(NET, at).problems()}
    assert "dangling" in kinds


# --- all of it survives a schematic file --------------------------------------

def test_the_new_dressing_round_trips(tmp_path):
    path = tmp_path / "f.json"
    d = Diagram(NET, NET_AT, component_scale=1.5,
                text=TextStyle(font="cm"),
                label_styles={'R1': TextStyle(color="#123456")},
                label_offsets={'R2': (0.1, 0.2)},
                annotations=[Voltage('R1', 'v', side='right', span='ends',
                                     style=TextStyle(size=0.3))])
    d.save_schematic(path)
    back = load_schematic(path)
    assert back["component_scale"] == 1.5
    assert back["text"] == TextStyle(font="cm")
    assert back["label_styles"] == {'R1': TextStyle(color="#123456")}
    assert back["label_offsets"] == {'R2': (0.1, 0.2)}
    assert back["placement"]['N'] == NET_AT['N']
    assert back["annotations"] == d.annotations
    again = Diagram(NET, back["placement"], component_scale=1.5,
                    text=back["text"], label_styles=back["label_styles"],
                    label_offsets=back["label_offsets"],
                    annotations=back["annotations"])
    assert again.svg() == d.svg()
