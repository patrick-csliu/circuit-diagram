"""LaTeX labels and annotations."""
import pytest

from circuit_diagram.model import parse_netlist as parse
from circuit_diagram.annotate import Voltage, marks
from circuit_diagram.layout import build, default_side
from circuit_diagram.place import parse_placement as place
from circuit_diagram.render import to_svg
from circuit_diagram.style import LABEL_SIZE, LINE_HEIGHT
from circuit_diagram.text import FONTS, typeset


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
    with pytest.raises(ValueError, match="X1 lies flat: use 'above' or 'below'"):
        build(c, p, annotations=[Voltage('X1', 'V_x', side='left')])


def test_annotation_must_name_a_placed_component():
    c, p = one()
    with pytest.raises(KeyError, match="not in the figure"):
        build(c, p, annotations=[Voltage('nope', 'V_x')])


def test_reference_figure_test13_notation():
    from sample_circuits import test13

    c = parse(test13.netlist)
    p = place(test13.placement, c)
    d = build(c, p, test13.labels, test13.annotations)
    # Eight component labels plus the two annotated voltages.
    assert len(d.labels) == 10
    assert len(d.overlay) == 6      # two voltages, three strokes each


# --- multi-line labels ------------------------------------------------------

TWO = (r'10\,\mathrm{k\Omega}', r'P = 3.6\,\mathrm{mW}')


def test_newlines_and_a_sequence_are_the_same_label():
    """test2 sets a resistor's value over its power. Either way of saying so."""
    assert typeset("\n".join(TWO), LABEL_SIZE) == typeset(TWO, LABEL_SIZE)


def test_a_second_line_is_stacked_below_the_first():
    first, second = (typeset(line, LABEL_SIZE) for line in TWO)
    two_line = typeset(TWO, LABEL_SIZE)
    gap = LINE_HEIGHT * LABEL_SIZE
    # Baselines a fixed gap apart, so the block runs from the first line's top
    # edge to the second's bottom edge -- each measured from its own ink, which
    # is why this is not just one line's height plus the gap.
    expected = gap + second.y0 + second.height - first.y0
    assert two_line.height == pytest.approx(expected, abs=1e-9)
    assert two_line.width > first.width         # the second line is the longer
    # Stacked downward: the block still starts where the single line did.
    assert two_line.y0 == pytest.approx(first.y0)
    assert two_line.x0 == pytest.approx(first.x0)


def test_a_single_line_is_untouched_by_the_stacking():
    """Byte-identical, so adding multi-line moved no existing figure."""
    plain = typeset(r'1\,\mathrm{k\Omega}', LABEL_SIZE)
    for align in ("left", "right", "center"):
        assert typeset(r'1\,\mathrm{k\Omega}', LABEL_SIZE, align).d == plain.d


def test_alignment_shifts_only_the_shorter_line():
    left = typeset(TWO, LABEL_SIZE, "left")
    right = typeset(TWO, LABEL_SIZE, "right")
    centre = typeset(TWO, LABEL_SIZE, "center")
    assert left.width == pytest.approx(right.width) == pytest.approx(centre.width)
    assert len({left.d, right.d, centre.d}) == 3


def test_a_blank_line_takes_its_space_and_draws_nothing():
    spaced = typeset(("A", "", "B"), LABEL_SIZE)
    tight = typeset(("A", "B"), LABEL_SIZE)
    assert spaced.height > tight.height
    assert spaced.d.count("M") == tight.d.count("M")


def test_a_labels_lines_lean_toward_its_component():
    """A label right of a symbol reads flush left, and vice versa."""
    c = parse([('R', 'X1', ('a', 'b'), TWO)])
    p = place({'X1': '(0,0)-(0,3)'}, c)
    right = build(c, p, {'X1': 'right'}).labels[0]
    left = build(c, p, {'X1': 'left'}).labels[0]
    assert right.d == typeset(TWO, LABEL_SIZE, "left").d
    assert left.d == typeset(TWO, LABEL_SIZE, "right").d


@pytest.mark.parametrize("font", FONTS)
def test_digits_and_brackets_stay_upright_and_letters_slant(font):
    """What matplotlib calls ordinary maths changed its name in 3.11, where the
    old name slants digits as well."""
    def same(text):
        return typeset(text, 1.0, font=font).d == typeset(
            rf"\mathrm{{{text}}}", 1.0, font=font).d

    assert same("12") and same("(3)")
    assert not same("x")
