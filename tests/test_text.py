"""LaTeX labels and annotations."""
import pytest

from circuit_diagram import parse_netlist as parse
from circuit_diagram.annotate import Voltage, marks
from circuit_diagram.layout import build, default_side
from circuit_diagram.place import parse_placement as place
from circuit_diagram.render import to_svg
from circuit_diagram.style import LABEL_SIZE
from circuit_diagram.text import typeset


def one(kind='R', label=r'1\,\mathrm{k\Omega}', seg='(0,0)-(0,3)'):
    c = parse([(kind, 'X1', ('a', 'b'), label)])
    return c, place({'X1': seg}, c)


# --- typesetting -----------------------------------------------------------

def test_empty_label_is_empty():
    assert typeset(None, 1.0).empty
    assert typeset("", 1.0).empty


def test_label_becomes_outlines_not_text():
    """Outlines render identically everywhere, with no font dependency."""
    lbl = typeset("R_1", LABEL_SIZE)
    assert lbl.d.startswith("M")
    assert lbl.width > 0 and lbl.height > 0


def test_bare_string_is_typeset_as_maths():
    """A label need not be wrapped in $...$; both forms agree."""
    assert typeset("R_1", 1.0).d == typeset("$R_1$", 1.0).d


def test_size_scales_the_outline():
    small, large = typeset("V", 1.0), typeset("V", 2.0)
    assert large.width == pytest.approx(small.width * 2, rel=1e-3)


def test_typesetting_is_cached():
    assert typeset("R_1", LABEL_SIZE) is typeset("R_1", LABEL_SIZE)


def test_roman_units_differ_from_italic():
    """Units are set upright and variables sloped, as the book does."""
    assert typeset(r"\mathrm{V}", 1.0).d != typeset("V", 1.0).d


# --- placement -------------------------------------------------------------

def test_default_side_follows_orientation():
    c, p = one(seg='(0,0)-(0,3)')
    assert default_side(p['X1']) == 'right'
    c, p = one(seg='(0,0)-(3,0)')
    assert default_side(p['X1']) == 'above'


@pytest.mark.parametrize("side", ['left', 'right', 'above', 'below'])
def test_label_sits_on_the_requested_side(side):
    c, p = one(seg='(0,0)-(0,3)' if side in ('left', 'right') else '(0,0)-(3,0)')
    text = build(c, p, {'X1': side}).labels[0]
    bx0, by0, bx1, by1 = text.bounds()
    cx, cy = 0.0 if side in ('left', 'right') else 1.5, \
             1.5 if side in ('left', 'right') else 0.0
    if side == 'left':
        assert bx1 < cx
    elif side == 'right':
        assert bx0 > cx
    elif side == 'above':
        assert by1 < cy
    else:
        assert by0 > cy


def test_unknown_side_rejected():
    c, p = one()
    with pytest.raises(ValueError, match="must be one of"):
        build(c, p, {'X1': 'sideways'})


def test_labels_do_not_rotate_with_the_component():
    """The book always sets labels upright."""
    c, p = one(seg='(0,0)-(0,3)')
    svg = to_svg(c, p, validate=False)
    label_group = [ln for ln in svg.splitlines() if 'label-X1' in ln][0]
    assert 'rotate' not in label_group


def test_page_grows_to_include_labels():
    """Labels sit outside their component, so endpoints alone clip them."""
    c, p = one(label=r'\mathrm{a\ very\ long\ label\ indeed}')
    wide = to_svg(c, p, validate=False)
    c2, p2 = one(label=None)
    narrow = to_svg(c2, p2, validate=False)

    def width(svg):
        return float(svg.split('width="')[1].split('"')[0])

    assert width(wide) > width(narrow)


def test_component_without_a_label_makes_none():
    c, p = one(label=None)
    assert build(c, p).labels == []


# --- annotations -----------------------------------------------------------

def test_plus_goes_at_the_first_pin():
    """Reference direction comes from the netlist, so marks cannot disagree."""
    c, p = one(seg='(0,0)-(0,3)')      # p at the top
    plus, minus, _ = marks(p['X1'], 'left')
    assert plus[1] < minus[1]


def test_reversing_the_segment_moves_the_plus():
    c = parse([('R', 'X1', ('a', 'b'), None)])
    up = place({'X1': '(0,3)-(0,0)'}, c)
    plus, minus, _ = marks(up['X1'], 'left')
    assert plus[1] > minus[1]


def test_voltage_annotation_adds_marks_and_a_label():
    c, p = one()
    d = build(c, p, annotations=[Voltage('X1', 'V_x', side='left')])
    # Three strokes: the + is two, the - is one.
    assert len(d.overlay) == 3
    assert any(t.name == 'X1-v' for t in d.labels)


def test_side_must_suit_the_orientation():
    c, p = one(seg='(0,0)-(3,0)')      # horizontal
    with pytest.raises(ValueError, match="needs a vertical component"):
        build(c, p, annotations=[Voltage('X1', 'V_x', side='left')])


def test_annotation_must_name_a_placed_component():
    c, p = one()
    with pytest.raises(KeyError, match="no placement"):
        build(c, p, annotations=[Voltage('nope', 'V_x')])


def test_reference_figure_test13_notation():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent / "circuits"))
    import test13

    c = parse(test13.netlist)
    p = place(test13.placement, c)
    d = build(c, p, test13.label_sides, test13.annotations)
    # Eight component labels plus the two annotated voltages.
    assert len(d.labels) == 10
    assert len(d.overlay) == 6      # two voltages, three strokes each
