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

Colours are this project's own, not read off the reference figures, whose
colours disagree between captures.

``docs/art.md`` lists every value below and the rules the art follows. The
input language never exposes any of them.
"""
from __future__ import annotations

# --- palette ---------------------------------------------------------------

#: Wires, leads, node dots, ground, terminals, and all text.
BLACK = "#000000"

RESISTOR = "#257eb8"

INDUCTOR = "#572581"
CAPACITOR = "#875e7f"

#: Voltage sources, independent and dependent alike. Sources split by quantity,
#: not by dependence -- independence selects the shape (circle vs diamond), not
#: the colour.
VOLTAGE = "#d12938"

CURRENT_INDEP = "#7b1d23"
CURRENT_DEP = "#8f2329"

#: Mesh-current loops: a red of their own, close to the current sources' but not
#: the same value.
MESH = "#841f27"

#: A terminal drawn back from the circuit, as test15 draws the port it measures
#: Vo across: the ring and the wire running out to it are both grey rather than
#: black. The one palette entry that is measured
#: from the figure -- a flat 184,184,186 over the whole run-out, read as neutral.
GREY = "#b8b8b8"

#: Not a colour: the inside of what is hollow, whatever the page is (look.py).
PAPER = "paper"

#: The op-amp shares the resistor's blue.
OPAMP = RESISTOR

# --- scale -----------------------------------------------------------------

#: Output scale, in SVG user units per grid unit.
SCALE = 54.0

#: Resistor body length in grid units. The reference for every measured ratio
#: below; change it to rescale the whole symbol set together.
BODY_LENGTH = 0.720

#: The CSS/SVG unit definition: 1in = 96px = 25.4mm. Also what Inkscape assumes
#: for a document with no explicit width/height unit.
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
# Reference: fifteen of the figures in circuit_img_test, each measured in units
# where its own grid square is 3, and the median taken. So a symbol is as large
# against the default 3-unit square as it is in the originals. Our own drawings
# measured the same way agree to about 1%. tests/test_art.py has the readings.

#: Wire and symbol stroke.
STROKE_RATIO = 0.0688

#: Resistor zigzag, full peak-to-peak.
R_PEAK_TO_PEAK = 0.371

#: Independent source circle diameter.
SOURCE_DIAMETER = 1.227

#: Dependent source diamond, full diagonal.
DIAMOND_DIAGONAL = 1.564

#: Inductor coil, along the axis and across it.
INDUCTOR_LENGTH = 1.135
INDUCTOR_HEIGHT = 0.197

#: The +/- glyphs are the SAME size at the SAME offsets in a circle and in the
#: larger diamond -- they do not scale with the outline. Measured 17 px wide in
#: both, in test13. The offsets are asymmetric because the two glyphs are: a
#: '+' has vertical extent, a '-' is a bar, so equal *gaps* put their centres
#: at unequal offsets.
#:
#: GLYPH_WIDTH survives only as the annotation glyphs' size (annotate.py); a
#: source's own +/- use the hand-set GLYPH_LENGTH below.
GLYPH_WIDTH = 0.329
GLYPH_PLUS_OFFSET = -0.187
GLYPH_MINUS_OFFSET = 0.279
#: Where the two signs sit in a source that lies flat, either side of its
#: centre. Both are level on the page, so there they lie along the axis and
#: need more room between them than the upright offsets leave.
GLYPH_FLAT_OFFSET = 0.28

#: Current-source arrow shaft.
ARROW_LENGTH = 0.946

# --- derived absolutes -----------------------------------------------------

STROKE = STROKE_RATIO * BODY_LENGTH

#: The zigzag and the coil are stroked a little thicker than the wire they join.
WINDING_STROKE = 1.13 * STROKE
SOURCE_RADIUS = SOURCE_DIAMETER * BODY_LENGTH / 2.0
DIAMOND_HALF = DIAMOND_DIAGONAL * BODY_LENGTH / 2.0
R_AMPLITUDE = R_PEAK_TO_PEAK * BODY_LENGTH / 2.0

#: The amplifier's outline, thinner than the other symbols'. The op-amp does NOT
#: share it -- see below.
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
ARROW_HEAD_WIDTH = 0.223

#: Arrow shaft stroke, decoupled from the global STROKE.
ARROW_SHAFT_WIDTH = 0.041

#: Voltage-source +/- glyph: full stroke length and width.
GLYPH_LENGTH = 0.2975
GLYPH_STROKE = 0.026

#: Capacitor plates: length and stroke width, shared by 'C' and 'Cpol'.
CAP_PLATE_LENGTH = 0.623
CAP_STROKE = 0.055

#: Centre-to-centre plate distance. The plain capacitor's is the wider of the
#: two: a curved plate visually "fills" some of the gap, so the same numeric
#: spacing reads as tighter on two straight plates.
CAP_GAP = 0.098
CAP_GAP_STRAIGHT = 0.171

#: Depth of the polarized capacitor's bow: 15% of the plate length. The bow is
#: centred on the nominal plate line, so its vertex -- where the lead attaches
#: -- sits at CAP_GAP/2 and its two ends flare CAP_BOW/2 outward.
CAP_BOW = 0.27 * CAP_PLATE_LENGTH

#: Diode: the solid triangle, from its base to the middle of the bar and across
#: its base, and the bar's length. Measured on six diodes in two figures of a
#: second textbook, against the resistor beside them. The bar is as thick as a
#: wire there, and is stroked like one.
DIODE_LENGTH = 0.313
DIODE_HEIGHT = 0.355
DIODE_BAR = 0.539

#: Inductor: a straight perpendicular jog at each end, shifting the coil's own
#: baseline off the leads' centreline before the bumps start.
INDUCTOR_JOG = 0.068

#: Ground: shift the whole 3-bar group away from the circuit, and set each
#: bar's full (end-to-end) length. See docs/art.md.
GROUND_SHIFT = -0.137

#: A ground's stem, from the point it is placed at to the end of its segment, in
#: grid units. Art, like the bars: it is the same at every ``component_scale``.
GROUND_STEM = 0.8

GROUND_BAR_1 = 0.343
GROUND_BAR_2 = 0.245
GROUND_BAR_3 = 0.096
#: From one bar of a ground to the next.
GROUND_BAR_GAP = 0.086

#: Wire-corner rounding radius. Every 2-way wire/lead bend is filleted by this
#: much, always -- it is art, not an option, and no caller passes a radius.
CORNER_RADIUS = mm(0.5)

#: Label em height, in grid units. The originals' digits are 0.287 tall where a
#: grid square is 3, and so are these.
LABEL_SIZE = 0.425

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
#: a two-way switch -- stands off the axis. The contact is measured; the two
#: distances are set by eye, as wires are placed to meet them.
SWITCH_HALF = 0.35
#: The two-pin switch, open: its contacts either side of the centre, and how far
#: along and off the axis its blade ends, from the contact it turns on.
SWITCH_OPEN_HALF = 0.60
SWITCH_OPEN_REACH = 0.77
SWITCH_CONTACT = 0.118
SWITCH_LIFT = 0.30

#: The polarity dot of a mutual inductance. Measured on the book's coupled-coil
#: figures against the coil's own length: 0.195 across, sitting 0.19 beyond the
#: coil's end along its axis and 0.24 off the lead line, on the side the coil's
#: bumps do not take.
COUPLING_DOT_RADIUS = 0.088
COUPLING_DOT_ALONG = 0.17
COUPLING_DOT_ACROSS = 0.215

#: The M arc: how far its ends stand off the coils, and how high its crest
#: rides above them -- both as a share of the span between its ends. The crest,
#: not the Bezier's control point, which sits at twice this: IMG_5469's arc
#: spans 216 px between its arrow tips and crests 74 px above them.
COUPLING_ARC_GAP = 0.18
COUPLING_ARC_RISE = 0.34

#: Beyond this distance between the two coils, the arc gives way to a pair of
#: straight arrows from the label (the book draws both).
COUPLING_ARC_REACH = 2.0

#: A transformer's core: two straight lines midway between its windings, their
#: length and how far apart. And the windings themselves, where the layout sets
#: them. Measured on two of the book's ideal transformers against the resistor
#: beside them; the lines are as thick as a wire.
CORE_LENGTH = 1.11
CORE_GAP = 0.15
WINDINGS_APART = 0.86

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

#: Radius of a filled junction dot, in grid units. The dot has no outline, so
#: this is all of it: 3.7 wires across, at a joint and at an open end alike.
NODE_RADIUS = 0.092

#: How far a wire gives way to one it crosses, each side of the crossing: the
#: radius of a bump, and half of a gap. A bump stands clear of a junction dot's
#: size, so the two are not taken for one another.
CROSSING_BUMP = 0.20
CROSSING_GAP = 0.14

#: Radius of a hollow terminal ring, grey (`gport`, `gtap`) or black (`oport`,
#: `otap`), in grid units. `port` and `tap` are filled dots drawn at NODE_RADIUS,
#: like a junction. test15's grey ring measures 20 px across against a 72.5 px
#: grid unit.
TERMINAL_RADIUS = 0.127

#: Stroke width of a terminal ring, set apart from STROKE.
GREY_TERMINAL_STROKE = STROKE * 0.83

#: Length and width of the small solid triangle that marks a current's direction
#: on a wire: 0.28 by 0.16 grid units, read off test40.
CURRENT_MARK_LENGTH = 0.385 * BODY_LENGTH
CURRENT_MARK_WIDTH = 0.220 * BODY_LENGTH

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
#: across against a 72.5 px grid unit, so 1.26 units wide. The
#: loop itself is symbols.MESH_LOOP, which spans two radii.
MESH_RADIUS = 0.632

LINEJOIN = "bevel"
LINECAP = "butt"
