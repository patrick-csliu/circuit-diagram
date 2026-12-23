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

``docs/art.md`` lists every value below and the rules the art follows. The
input language never exposes any of them.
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

#: Mesh-current loops, from elements_v2/mesh_current.svg -- its own red, close
#: to the current sources' but not the same value.
MESH = "#841f27"

#: A terminal drawn back from the circuit, as test15 draws the port it measures
#: Vo across: the ring and the wire running out to it are both grey rather than
#: black. The one palette entry with no design SVG behind it, so it is measured
#: from the figure -- a flat 184,184,186 over the whole run-out, read as neutral.
GREY = "#b8b8b8"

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

#: The amplifier's outline: op.svg strokes at 0.79375 against the resistor's
#: 1.00013 in template_v2.svg. The op-amp does NOT share it -- see below.
STROKE_AMP = STROKE * 0.794

#: How far the amplifier's output lead reaches inside the apex: the midpoint of
#: the safe window worked out in ``symbols.lead_stop``'s notes.
AMP_APEX_INSET = STROKE / 4.0

#: The + and - of a voltage annotation are drawn slimmer than a wire: test12's
#: bars are ~1.2 px against a ~3 px wire, test8's + is 1 px against ~2.2 px.
ANNOTATION_STROKE = 0.42 * STROKE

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

#: A ground's stem, from the point it is placed at to the end of its segment, in
#: grid units. Art, like the bars: it is the same at every ``component_scale``.
GROUND_STEM = 0.8

GROUND_BAR_1 = mm(5.46)
GROUND_BAR_2 = mm(3.82)
GROUND_BAR_3 = mm(1.68)

#: Wire-corner rounding radius. Every 2-way wire/lead bend is filleted by this
#: much, always -- it is art, not an option, and no caller passes a radius.
CORNER_RADIUS = mm(0.5)

#: Label em height. Digits measure 15-17 px against a 42 px body in test13, so
#: a cap height near 0.38; an em is roughly cap/0.7, hence 0.545 of the body.
LABEL_SIZE = 0.545 * BODY_LENGTH

#: Baseline-to-baseline spacing of a multi-line label, as a multiple of the em.
#: test2 sets '10 kOhm' over 'P = 3.6 mW': both digit rows measure a 23 px cap
#: and their baselines are 47 px apart, so the gap is 2.04 caps, and 1.43 ems at
#: the cap/0.7 the label size already assumes.
LINE_HEIGHT = 1.43

#: Clearance between a symbol's edge and its label. The book varies this a lot
#: -- labels go wherever they fit -- so 0.28 of the body is a workable default,
#: not a measurement. Override per label when a figure needs it.
LABEL_GAP = 0.28 * BODY_LENGTH

#: Clearance between the text written inside a ``square`` box and the box's
#: inner edge, on every side. The box itself never grows: text that does not fit
#: inside that clearance is shrunk until it does. A design value, like the
#: label gap above.
BOX_TEXT_PAD = mm(1.0)

#: The op-amp triangle: as wide as it is tall. Measured against the source
#: circle in the book's op-amp figures (1.37 and 1.44 of its diameter wide,
#: 1.41 and 1.40 tall), which is 1.72 resistor bodies.
OPAMP_SIZE = 1.72 * BODY_LENGTH

#: Where the two inputs meet the back edge, from the centre line: 0.32 of the
#: triangle's height each way, read as 0.18-0.19 in from the top and bottom.
OPAMP_INPUT_OFFSET = 0.32 * OPAMP_SIZE

#: Where the supply stubs leave, along the triangle from its back edge.
OPAMP_SUPPLY_AT = 0.39 * OPAMP_SIZE

#: How far a supply stub runs past the outline it leaves.
OPAMP_SUPPLY_STUB = 0.5 * OPAMP_SIZE

#: How far inside the back edge the +/- glyphs sit: 0.225 of the width in both
#: photographs, with the bar of the '-' read a touch further in (0.246).
OPAMP_GLYPH_INSET = 0.23 * OPAMP_SIZE

#: The glyphs' own height either side of the centre line -- NOT the inputs'.
#: The book sets them between the two input wires rather than on them: 0.185
#: of the triangle's height in IMG_5465, 0.188 in IMG_5466, against inputs at
#: 0.32.
OPAMP_GLYPH_OFFSET = 0.19 * OPAMP_SIZE

#: The coordinate grid, behind a figure or a sketch: its lines, its numbers,
#: and the numbers' em height. Pale enough to stay behind the black art.
GRID = "#d5e0ec"
GRID_NUMBER = "#4f729a"
GRID_NUMBER_SIZE = 0.26

#: The switch: how far its contacts sit either side of the centre along the
#: axis, a contact's radius, and how far the blade -- and with it each throw of
#: a two-way switch -- stands off the axis. Provisional: taken from the look of
#: circuit_img_test/test40.jpg, not measured.
SWITCH_HALF = 0.35
SWITCH_CONTACT = 0.075
SWITCH_LIFT = 0.30

#: The polarity dot of a mutual inductance. Measured on the book's coupled-coil
#: figures against the coil's own length: 0.195 across, sitting 0.19 beyond the
#: coil's end along its axis and 0.24 off the lead line, on the side the coil's
#: bumps do not take.
COUPLING_DOT_RADIUS = 0.098
COUPLING_DOT_ALONG = 0.19
COUPLING_DOT_ACROSS = 0.24

#: The M arc: how far its ends stand off the coils, and how high its crest
#: rides above them -- both as a share of the span between its ends. The crest,
#: not the Bezier's control point, which sits at twice this: IMG_5469's arc
#: spans 216 px between its arrow tips and crests 74 px above them.
COUPLING_ARC_GAP = 0.18
COUPLING_ARC_RISE = 0.34

#: Beyond this distance between the two coils, the arc gives way to a pair of
#: straight arrows from the label (the book draws both).
COUPLING_ARC_REACH = 2.0

#: The arrowhead at each end of a coupling's arc or arrow. Longer and slimmer
#: than a current's mark, so it keeps constants of its own. Measured off
#: IMG_5469 by walking the ink's own half-width out from the tip: it grows to
#: 29.7 px at 60 px out, then drops to the 12.5 px of the stroke -- a head
#: 0.273 long and 0.135 across, on a 0.057 stroke.
COUPLING_HEAD_LENGTH = 0.35 * BODY_LENGTH
COUPLING_HEAD_WIDTH = 0.173 * BODY_LENGTH

#: How far the two straight arrows start from the label they fan out of.
COUPLING_FAN_GAP = 0.35

#: Clear space between the arc's crest (its outer ink, not its centreline) and
#: the M label beyond it. Read by eye off IMG_5469, which leaves about one
#: label gap there -- the same clearance a component's own label gets.
COUPLING_LABEL_GAP = LABEL_GAP

#: Radius of a filled junction dot, in grid units.
NODE_RADIUS = 0.085

#: Radius of the hollow grey terminal ring (`gport`, `gtap`), in grid units.
#: Black terminals are not rings: `port` and `tap` are filled dots drawn at
#: NODE_RADIUS, like a junction. test15's grey ring measures 20 px across
#: against a 72.5 px grid unit.
TERMINAL_RADIUS = 0.146

#: Stroke width of the grey terminal ring, set apart from STROKE.
GREY_TERMINAL_STROKE = STROKE * 0.68

#: Length and width of the small solid triangle that marks a current's direction
#: on a wire. Measured as a fraction of the body: test2's arrow is 13 x 12 px
#: against a 64 px body, test3's 10 x 8 against 41 px -- so a touch longer than
#: it is wide, and about a fifth of a body either way.
CURRENT_MARK_LENGTH = 0.329 * BODY_LENGTH
CURRENT_MARK_WIDTH = 0.246 * BODY_LENGTH

#: The network box (box.py). How far it overhangs its outermost port terminals,
#: and how far it stands off a port on a side with no opposite port. In grid
#: units, like the art: a port one cell tall (3 units) gives a box 4 tall, and a
#: one-port box half a cell deep -- taller than a cell, narrower than one.
BOX_MARGIN = 0.5
BOX_DEPTH = 1.5

#: The flat grey the book fills a network box with. test34 and test35 both
#: sample 175,176,178 across the box's interior.
BOX_GREY = "#afb0b2"

#: Radius of a mesh-current loop, in grid units: test15's loops measure 91 px
#: across against a 72.5 px grid unit, so 1.26 units wide. Its art comes from
#: elements_v2/mesh_current.svg, which spans two radii -- see symbols.MESH_LOOP.
MESH_RADIUS = 0.732

LINEJOIN = "bevel"
LINECAP = "butt"
