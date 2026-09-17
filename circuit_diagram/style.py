"""Art constants: the palette and every fixed dimension.

Two kinds of number live here, and they are not interchangeable.

**Measured.** Read off the reference figures (test13, test37) and written as a
ratio of the resistor body, so the whole symbol set rescales together from
``BODY_LENGTH`` alone. Absolute size is arbitrary -- the output is SVG -- so
what the art actually fixes is the *relative* scale between symbols.

**Hand-set.** Design decisions with no book measurement behind them, specified
in millimetres and converted by :func:`mm`. Because the conversion divides by
``SCALE``, these render at the same absolute SVG size however ``SCALE`` or
``BODY_LENGTH`` are later changed.

Colours come from the previous project's component design SVGs (``elements_v1/``,
``elements_v2/``, ``template_v2.svg``), not from the scanned book figures, whose
colours disagree between captures.

``docs/art.md`` records the provenance of every value below. The input language
never exposes any of them.
"""
from __future__ import annotations

# --- palette ---------------------------------------------------------------

#: Wires, leads, node dots, ground, terminals, and all text.
BLACK = "#000000"

#: Resistor. template_v2.svg carries both stroke="#016cef" and
#: style="stroke:#257eb8" on this path; CSS wins, so #016cef is a dead leftover
#: from elements_v1/Resistor.svg and must not be used.
RESISTOR = "#257eb8"

INDUCTOR = "#572581"
CAPACITOR = "#875e7f"

#: Voltage sources, independent and dependent alike. Sources split by quantity,
#: not by dependence -- independence selects the shape (circle vs diamond), not
#: the colour.
VOLTAGE = "#d12938"

CURRENT_INDEP = "#7b1d23"
CURRENT_DEP = "#8f2329"

#: Assumption, not a measurement: elements_v2/op.svg uses #84bce1, but the book
#: art is distinctly dark and op.svg looks like an unfinished draft (four bare
#: strokes, no +/- glyphs). Using the resistor blue, which matches the book.
OPAMP = RESISTOR

# --- scale -----------------------------------------------------------------

#: Output scale, in SVG user units per grid unit.
SCALE = 54.0

#: Resistor body length in grid units. The reference for every measured ratio
#: below; change it to rescale the whole symbol set together.
BODY_LENGTH = 0.78

#: The CSS/SVG unit definition: 1in = 96px = 25.4mm. Also what Inkscape assumes
#: for a document with no explicit width/height unit, i.e. how elements_v1 and
#: elements_v2 were authored -- so a length given in mm means the same physical
#: size there as here.
PX_PER_MM = 96.0 / 25.4


def mm(value: float) -> float:
    """Convert a physical mm length to grid units, independent of SCALE."""
    return value * PX_PER_MM / SCALE


# --- measured ratios of BODY_LENGTH ----------------------------------------
#
# All ratios below are *centreline* geometry, which is what an SVG path
# specifies. Measurements taken from an image are raw ink extents and include
# the stroke, so each was converted first:
#
#     centreline = raw_extent - stroke
#
# Mixing the two silently inflates every symbol by one stroke width.
#
# Reference: test13, stroke 3 px, resistor raw body 42 px, so the centreline
# body is 39 px and every ratio below is against that.

#: Wire and symbol stroke. 3 px / 39.
STROKE_RATIO = 0.0769

#: Resistor zigzag, full peak-to-peak. Raw outer width 17 px less the stroke.
R_PEAK_TO_PEAK = 0.359

#: Independent source circle diameter. Raw 51 px less the stroke.
SOURCE_DIAMETER = 1.231

#: Dependent source diamond, full diagonal. Raw 63 px less the stroke.
DIAMOND_DIAGONAL = 1.538

#: Inductor coil, along the axis and across it. From test37 (stroke 4 px,
#: raw body 56 px): raw 65 x 15 px against a 52 px centreline body.
INDUCTOR_LENGTH = 1.173
INDUCTOR_HEIGHT = 0.212

#: The +/- glyphs are the SAME size at the SAME offsets in a circle and in the
#: larger diamond -- they do not scale with the outline. Measured 17 px wide in
#: both, in test13. The offsets are asymmetric because the two glyphs are: a
#: '+' has vertical extent, a '-' is a bar, so equal *gaps* put their centres
#: at unequal offsets.
#:
#: GLYPH_WIDTH survives only as the annotation glyphs' size (annotate.py); a
#: source's own +/- use the hand-set GLYPH_LENGTH below.
GLYPH_WIDTH = 0.359
GLYPH_PLUS_OFFSET = -0.187
GLYPH_MINUS_OFFSET = 0.279

#: Current-source arrow shaft. test13 measures 36 px against 39.
ARROW_LENGTH = 0.945

# --- derived absolutes -----------------------------------------------------

STROKE = STROKE_RATIO * BODY_LENGTH
SOURCE_RADIUS = SOURCE_DIAMETER * BODY_LENGTH / 2.0
DIAMOND_HALF = DIAMOND_DIAGONAL * BODY_LENGTH / 2.0
R_AMPLITUDE = R_PEAK_TO_PEAK * BODY_LENGTH / 2.0

#: op.svg strokes at 0.79375 against the resistor's 1.00013 in template_v2.svg.
STROKE_OPAMP = STROKE * 0.794

# --- hand-set design values -------------------------------------------------
#
# Everything below is a design decision, not a reading off the reference art.

#: Current-source arrowhead. Head length was never separable from the shaft in
#: the figures, and the width has since been set by eye, so neither is a book
#: ratio any more -- both are ratios of BODY_LENGTH only so that they track a
#: rescale of the symbol set.
ARROW_HEAD_LENGTH = 0.335
ARROW_HEAD_WIDTH = 0.229

#: Arrow shaft stroke, decoupled from the global STROKE.
ARROW_SHAFT_WIDTH = 0.0507

#: Voltage-source +/- glyph: full stroke length and width.
GLYPH_LENGTH = mm(4.78)
GLYPH_STROKE = mm(0.5)

#: Capacitor plates: length and stroke width, shared by 'C' and 'Cpol'.
CAP_PLATE_LENGTH = mm(9.5)
CAP_STROKE = mm(0.78)

#: Centre-to-centre plate distance. The plain capacitor's is the wider of the
#: two: a curved plate visually "fills" some of the gap, so the same numeric
#: spacing reads as tighter on two straight plates.
CAP_GAP = mm(2.5)
CAP_GAP_STRAIGHT = mm(2.67)

#: Depth of the polarized capacitor's bow: 15% of the plate length. The bow is
#: centred on the nominal plate line, so its vertex -- where the lead attaches
#: -- sits at CAP_GAP/2 and its two ends flare CAP_BOW/2 outward.
CAP_BOW = 0.15 * CAP_PLATE_LENGTH

#: Inductor: a straight perpendicular jog at each end, shifting the coil's own
#: baseline off the leads' centreline before the bumps start.
INDUCTOR_JOG = mm(1.06)

#: Ground: shift the whole 3-bar group away from the circuit, and set each
#: bar's full (end-to-end) length. Confirmed by precedent in
#: elements_v2/1_plain.svg -- see docs/art.md.
GROUND_SHIFT = mm(1.24)
GROUND_BAR_1 = mm(5.46)
GROUND_BAR_2 = mm(3.82)
GROUND_BAR_3 = mm(1.68)

#: Wire-corner rounding radius. Every 2-way wire/lead bend is filleted by this
#: much, always -- it is art, not an option, and no caller passes a radius.
CORNER_RADIUS = mm(0.5)

#: Label em height. Digits measure 15-17 px against a 42 px body in test13, so
#: a cap height near 0.38; an em is roughly cap/0.7, hence 0.545 of the body.
LABEL_SIZE = 0.545 * BODY_LENGTH

#: Clearance between a symbol's edge and its label. The book varies this a lot
#: -- labels go wherever they fit -- so 0.28 of the body is a workable default,
#: not a measurement. Override per label when a figure needs it.
LABEL_GAP = 0.28 * BODY_LENGTH

#: Clearance between the text written inside a ``square`` box and the box's
#: inner edge, on every side. The box itself never grows: text that does not fit
#: inside that clearance is shrunk until it does. A design value, like the
#: label gap above.
BOX_TEXT_PAD = mm(1.0)

#: Radius of a filled junction dot, in grid units.
NODE_RADIUS = 0.085

#: Radius of a hollow open terminal, in grid units.
TERMINAL_RADIUS = 0.10

LINEJOIN = "bevel"
LINECAP = "butt"
