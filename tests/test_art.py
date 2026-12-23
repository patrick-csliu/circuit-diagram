"""The locked art: measured ratios, not chosen numbers.

Absolute size is arbitrary in SVG, so these assert *relative* proportions. The
reference figures are test13 (R, source circle, dependent diamond) and test37
(R, L, C) -- multi-element figures are the only thing that fixes one symbol's
scale against another's.

Ratios are of raw ink extents, stroke included, over the raw body length, which
is what can be read off an image.
"""
import pytest

from circuit_diagram import parse_netlist as parse
from circuit_diagram.layout import build
from circuit_diagram.place import parse_placement as place
from circuit_diagram.style import (
    ARROW_LENGTH, BODY_LENGTH, DIAMOND_DIAGONAL,
    GLYPH_MINUS_OFFSET, GLYPH_PLUS_OFFSET, GLYPH_WIDTH, INDUCTOR_HEIGHT,
    INDUCTOR_LENGTH, R_PEAK_TO_PEAK, SOURCE_DIAMETER, STROKE_RATIO,
)
from circuit_diagram.symbols import Path as SPath

#: Raw pixel measurements. test13: stroke 3, body 42. test37: stroke 4, body 56.
BODY_RAW = 42.0
L_BODY_RAW = 56.0
TOL = 0.02  # 2%, about the limit the JPEG reference can resolve


def ratio(centreline: float) -> float:
    """Generated raw extent over generated raw body."""
    return (centreline + STROKE_RATIO) / (1.0 + STROKE_RATIO)


@pytest.mark.parametrize("name,centreline,measured_px,body_px", [
    ("stroke",              0.0,                3.0,  BODY_RAW),
    ("resistor width",      R_PEAK_TO_PEAK,    17.0,  BODY_RAW),
    ("source diameter",     SOURCE_DIAMETER,   51.0,  BODY_RAW),
    ("diamond diagonal",    DIAMOND_DIAGONAL,  63.0,  BODY_RAW),
    ("glyph width",         GLYPH_WIDTH,       17.0,  BODY_RAW),
    ("inductor length",     INDUCTOR_LENGTH,   65.0,  L_BODY_RAW),
    ("inductor height",     INDUCTOR_HEIGHT,   15.0,  L_BODY_RAW),
])
def test_ratio_matches_the_book(name, centreline, measured_px, body_px):
    assert ratio(centreline) == pytest.approx(measured_px / body_px, rel=TOL)


# ARROW_HEAD_WIDTH is deliberately absent: the head was never separable from
# the shaft in the figures and its width has since been set by eye, so it is a
# design value now, not a measurement. See docs/art.md.
@pytest.mark.parametrize("name,value,measured_px", [
    ("glyph + offset",   GLYPH_PLUS_OFFSET,  -7.3),
    ("glyph - offset",   GLYPH_MINUS_OFFSET, 10.9),
    ("arrow length",     ARROW_LENGTH,       36.0),
])
def test_unscaled_ratio_matches_the_book(name, value, measured_px):
    """Offsets and arrow spans are centreline already -- no stroke to add."""
    got = value / (1.0 + STROKE_RATIO)
    assert got == pytest.approx(measured_px / BODY_RAW, rel=0.03)


def test_glyphs_do_not_scale_with_the_outline():
    """The art draws the same 17px glyphs in the circle and the bigger diamond.

    A dependent source is 23% wider than an independent one, so glyphs sized as
    a fraction of the outline would visibly differ between them. They do not.
    """
    c = parse([('V', 'V1', ('a', 'b'), None), ('v', 'E1', ('a', 'b'), None)])
    p = place({'V1': '(0,0)-(0,3)', 'E1': '(3,0)-(3,3)'}, c)
    items = {i.name: i for i in build(c, p).items}

    def glyphs(item):
        # Single strokes in the source's own colour: the leads are black.
        return [q.d for q in item.primitives
                if isinstance(q, SPath) and q.d.count("L") == 1 and not q.under]

    assert len(glyphs(items['V1'])) == 3                # two for +, one for -
    assert glyphs(items['V1']) == glyphs(items['E1'])
    assert DIAMOND_DIAGONAL > SOURCE_DIAMETER * 1.2   # the outlines do differ


def test_zigzag_starts_toward_positive_y():
    """First excursion is +y -- a deliberate design choice, not book-matching.

    The book's own first excursion is -y (see docs/art.md), but the direction
    was flipped on request. Amplitude and period are unaffected either way,
    which is exactly why no size ratio could have caught the earlier mismatch
    either -- only reading the actual sign does.
    """
    c = parse([('R', 'R1', ('a', 'b'), None)])
    prims = build(c, place({'R1': '(0,0)-(0,3)'}, c)).items[0].primitives
    d = [q for q in prims if isinstance(q, SPath)][0].d
    tok = d.replace(",", " ").split()
    ys = [float(tok[i + 2]) for i, t in enumerate(tok) if t in ("M", "L")]
    first = next(y for y in ys if abs(y) > 1e-9)
    assert first > 0, "zigzag should start toward +y (deliberately mirrored from the book)"


def test_body_length_is_the_only_absolute():
    """Everything scales together off one constant, so rescaling is one edit."""
    assert 0 < BODY_LENGTH
    for r in (R_PEAK_TO_PEAK, SOURCE_DIAMETER, DIAMOND_DIAGONAL,
              INDUCTOR_LENGTH, GLYPH_WIDTH, STROKE_RATIO):
        assert 0 < r < 3, "ratios should be dimensionless, near 1"
