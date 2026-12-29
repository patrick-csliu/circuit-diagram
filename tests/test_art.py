"""The locked art: measured sizes, not chosen numbers.

Each size is the median over the reference figures it can be read in, in units
where that figure's own grid square is 3 -- the square a part gets here. They are
raw ink extents, stroke included, which is what can be read off an image.
"""
import pytest

from circuit_diagram.model import parse_netlist as parse
from circuit_diagram.layout import build
from circuit_diagram.place import parse_placement as place
from circuit_diagram.style import (
    ARROW_LENGTH, BODY_LENGTH, CAP_PLATE_LENGTH, DIODE_BAR, DIAMOND_DIAGONAL, DIAMOND_HALF,
    GLYPH_LENGTH, GLYPH_MINUS_OFFSET, GLYPH_PLUS_OFFSET, GROUND_BAR_1,
    INDUCTOR_HEIGHT, INDUCTOR_JOG, INDUCTOR_LENGTH, MESH_RADIUS, NODE_RADIUS,
    R_AMPLITUDE, SOURCE_DIAMETER, SOURCE_RADIUS, STROKE, WINDING_STROKE,
)
from circuit_diagram.symbols import Path as SPath


@pytest.mark.parametrize("name, drawn, measured", [
    ("wire", STROKE, 0.050),
    ("dot", 2 * NODE_RADIUS, 0.182),
    ("resistor length", BODY_LENGTH + WINDING_STROKE, 0.777),
    ("resistor width", 2 * R_AMPLITUDE + WINDING_STROKE, 0.322),
    ("source diameter", 2 * SOURCE_RADIUS + STROKE, 0.933),
    ("diamond diagonal", 2 * DIAMOND_HALF + STROKE * 2 ** -0.5, 1.161),
    ("source +", GLYPH_LENGTH, 0.299),
    ("coil length", INDUCTOR_LENGTH * BODY_LENGTH + WINDING_STROKE, 0.873),
    ("coil width", INDUCTOR_JOG + INDUCTOR_HEIGHT * BODY_LENGTH
     - STROKE + WINDING_STROKE, 0.216),
    ("capacitor plate", CAP_PLATE_LENGTH, 0.621),
    ("diode's bar", DIODE_BAR, 0.539),
    ("ground's first bar", GROUND_BAR_1 + STROKE, 0.392),
    ("mesh loop", 2 * MESH_RADIUS, 1.263),
])
def test_size_matches_the_originals(name, drawn, measured):
    assert drawn == pytest.approx(measured, rel=0.02)


def test_the_dot_is_as_large_as_its_radius_says():
    """It has no outline to add to it, at a joint or at an open end."""
    c = parse([('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('a', 'b'), None),
               ('port', 'P1', ('a', 'b'), None)])
    drawing = build(c, place({'R1': '(0,0)-(0,3)', 'R2': '(3,0)-(3,3)',
                              'P1': '(6,0)-(6,3)', 'W1': '(0,0)-(6,0)',
                              'W2': '(0,3)-(6,3)'}, c))
    [ends] = [i for i in drawing.items if i.name == 'P1']
    dots = [*drawing.dots, *ends.primitives]
    assert len(dots) == 4
    assert {(d.r, d.width) for d in dots} == {(NODE_RADIUS, 0.0)}


@pytest.mark.parametrize("name, value, measured", [
    ("glyph + offset", GLYPH_PLUS_OFFSET, -0.134),
    ("glyph - offset", GLYPH_MINUS_OFFSET, 0.200),
    ("arrow length", ARROW_LENGTH, 0.676),
])
def test_ratio_of_the_body_matches_the_originals(name, value, measured):
    assert value * BODY_LENGTH == pytest.approx(measured, rel=0.03)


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
