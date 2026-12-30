# Art Spec

[← documentation index](index.md)

What the drawing looks like, and the rules the symbol builders follow. Every
value lives in `circuit_diagram/style.py` (a few in `symbols.py` and
`annotate.py`); none of them is a parameter, so a figure cannot change its own
art.

- **Sizes are ratios of the resistor body.** `BODY_LENGTH` (0.72 grid units) is
  the one size with a unit; a constant written "of the body" is multiplied by
  it, so changing `BODY_LENGTH` rescales the whole symbol set together.
- **The sizes come from the original figures**: each was measured in units where
  the figure's own grid square is 3, and the median taken. A symbol is as large
  against the usual 3-unit square as it is there.
- **A few values are given in millimetres** and converted by `mm()`:
  `mm(v) = v × (96 / 25.4) / SCALE`. They render at the same absolute SVG size
  whatever `SCALE` or `BODY_LENGTH` are. The constants themselves are grid
  units.
- **`SCALE`** is 54 SVG units per grid unit — the output's pixel size, which
  `Diagram.svg(scale=...)` can change.

## Palette

| role | constant | hex |
|---|---|---|
| wires, leads, node dots, diode, switches, ground, black terminals, text | `BLACK` | `#000000` |
| resistor | `RESISTOR` | `#257eb8` |
| inductor | `INDUCTOR` | `#572581` |
| capacitor, `C` and `Cpol` | `CAPACITOR` | `#875e7f` |
| voltage source, independent and dependent | `VOLTAGE` | `#d12938` |
| current source, independent | `CURRENT_INDEP` | `#7b1d23` |
| current source, dependent | `CURRENT_DEP` | `#8f2329` |
| amplifier (and op-amp) | `OPAMP` | `#257eb8`, the resistor blue |
| mesh-current loop | `MESH` | `#841f27` |
| a grey terminal and its run-out | `GREY` | `#b8b8b8` |
| a network box's grey fill | `BOX_GREY` | `#afb0b2` |
| background | — | white, or dark grey for `look="dark"`; `background=` is any other |

**Sources split by quantity, not by dependence.** A voltage source is red and a
current source dark red whether it is independent or dependent; independence
picks the *shape* — circle or diamond — not the colour.

**A look is laid over these at the end**, for the whole figure (`look.py`):
`"black"` makes every line and letter black; `"dark"` keeps each colour's hue and
raises its lightness, with black becoming nearly white. What is hollow, a ring or a
box, is `PAPER`, which is whatever the page is. On a transparent page there is
nothing to paint over a wire with, so it stops at the ring.

## Symbol sizes

| constant | value | sets |
|---|---|---|
| `STROKE` (`STROKE_RATIO`) | `0.0688` of the body | wires, leads and most outlines |
| `WINDING_STROKE` | `1.13 × STROKE` | the zigzag and the coil, a little thicker than the wire |
| `R_PEAK_TO_PEAK` | `0.371` of the body | the resistor zigzag, full height |
| `SOURCE_DIAMETER` | `1.227` of the body | the independent source's circle |
| `DIAMOND_DIAGONAL` | `1.564` of the body | the dependent source's diamond |
| `INDUCTOR_LENGTH` / `INDUCTOR_HEIGHT` | `1.135` / `0.197` of the body | the coil |
| `INDUCTOR_JOG` | `0.068` | how far the coil's baseline sits off the leads |
| `GLYPH_LENGTH` / `GLYPH_STROKE` | `0.2975` / `0.026` | a source's own `+`/`−` bars |
| `GLYPH_PLUS_OFFSET` / `GLYPH_MINUS_OFFSET` | `−0.187` / `+0.279` of the body | where a source's `+` and `−` sit from its centre |
| `GLYPH_FLAT_OFFSET` | `0.28` of the body | the same, either side of the centre, in a source that lies flat. Both signs are level on the page whichever way the source runs, so there they lie along it and need the room |
| `ARROW_LENGTH` | `0.946` of the body | a current source's arrow shaft |
| `ARROW_HEAD_LENGTH` / `ARROW_HEAD_WIDTH` | `0.335` / `0.223` of the body | its arrowhead |
| `ARROW_SHAFT_WIDTH` | `0.041` | the shaft's stroke |
| `CAP_PLATE_LENGTH` / `CAP_STROKE` | `0.623` / `0.055` | both capacitors' plates |
| `CAP_GAP` | `0.098` | `Cpol`'s plate distance, centre to centre |
| `CAP_GAP_STRAIGHT` | `0.171` | plain `C`'s plate distance |
| `CAP_BOW` | `0.27 × CAP_PLATE_LENGTH` | how deep `Cpol`'s curved plate bows |
| `DIODE_LENGTH` / `DIODE_HEIGHT` / `DIODE_BAR` | `0.313` / `0.355` / `0.539` | the diode's solid triangle, along and across, and its bar, which is stroked like a wire |
| `GROUND_STEM` | `0.8` grid units | the stem of a ground placed at a point, the same at every `component_scale` |
| `GROUND_SHIFT` | `−0.137` | the ground bars' distance from the circuit |
| `GROUND_BAR_1` / `_2` / `_3` | `0.343` / `0.245` / `0.096` | the three bars, end to end |
| `GROUND_BAR_GAP` | `0.086` | from one bar to the next |
| `SWITCH_CONTACT` | `0.118` | a switch contact's radius |
| `SWITCH_OPEN_HALF` / `SWITCH_OPEN_REACH` | `0.60` / `0.77` | the two-pin switch: its contacts either side of the centre, and how far along and off the axis its blade ends |
| `STROKE_AMP` | `0.794 × STROKE` | the amplifier's outline. The **op-amp** does not share it: its outline is stroked like a wire, which is what lets it cover the wire's cap |
| `CORNER_RADIUS` | `mm(0.5)` | the fillet on every wire bend |
| `OPAMP_SIZE` | `1.72` of the body | the op-amp triangle, as deep as it is wide |
| `OPAMP_INPUT_OFFSET` | `0.32 × OPAMP_SIZE` | where each input meets the back edge, from the centre line |
| `OPAMP_SUPPLY_AT` | `0.39 × OPAMP_SIZE` | where a supply stub leaves, measured from the back edge |
| `OPAMP_SUPPLY_STUB` | `0.5 × OPAMP_SIZE` | how far that stub runs past the outline |
| `OPAMP_GLYPH_INSET` | `0.23 × OPAMP_SIZE` | how far inside the back edge the `+`/`−` glyphs sit |
| `OPAMP_GLYPH_OFFSET` | `0.19 × OPAMP_SIZE` | how high those glyphs sit either side of the centre line. **Not** the inputs' height: the book sets them between the two input wires, not on them |

Rules the numbers alone do not say:

- **A source's glyphs do not scale with its outline.** The `+`/`−` are the same
  size at the same offsets in the circle and in the larger diamond.
- **The `+` and `−` offsets are unequal** because the glyphs are: a `+` has
  height and a `−` does not, so equal gaps put their centres at different
  distances.
- **The resistor zigzag** has five full strokes and a half stroke at each end,
  at `_R_STEP = 0.1620394` and `_R_END = 0.0949016` of the body, with the
  first excursion toward +y. Peaks are rounded (`linejoin="round"`).
- **A plain `C` has the wider plate gap.** A curved plate fills part of its
  gap, so the same spacing reads tighter on two straight plates.
- **`Cpol`'s bow is centred on the plate line**: its ends flare `CAP_BOW/2`
  out and its middle sits `CAP_BOW/2` in, so the vertex — where the lead meets
  it — is exactly at `CAP_GAP/2`.
- **The inductor's coil is jogged off the leads** by `INDUCTOR_JOG`, and its
  label clearance includes the jog. Two coupled coils are mirrored as needed so their
  bumps face each other; see [annotations.md](annotations.md#coupled-coils-and-transformers).
- **The ground stub stops at bar 1**, not at the segment's end, so it never
  runs past the shifted bars.

## The joint contract

Every endpoint is a place where two things meet, and these rules make every
such place read as one piece.

- **Every line end is a round cap, centred on the point it joins** — wires,
  leads, the zigzag, the coil, the ground stub and bars, the switch blade. Two
  segments meeting at an angle read as joined, not notched.
- **Where a body's own end is round too, the two caps are concentric.** The
  zigzag and the coil are stroked a little thicker than the wire, so at a
  resistor's or an inductor's joint the body's cap covers the lead's: no seam
  and no overshoot.
- **A body always paints over the wire running into it.** Every lead and every
  bare wire is *wiring*, and all of the figure's wiring is painted before any
  component body. A wire ending on a body's edge — a source outline, a
  capacitor plate, a block side, a switch contact, a port's terminal —
  disappears under it, whichever component the wire belongs to.

Each component renders as two groups: `NAME-leads` in the wiring layer and
`NAME` for its body; a bare wire is one group. Three rules keep the order true:

1. a builder lists its primitives bottom first and marks wiring `under=True`;
2. `render.to_svg` paints every item's wiring, then every item's body, each in
   item order;
3. the `corners` group (the fillet arcs) comes before both.

### Where a lead actually stops

`lead_stop(comp)` is the only place this is decided. It returns the stop for
each pin's side, and both `leads()` and the corner trimming read it, so the two
cannot disagree.

| body at the joint | the lead stops | types |
|---|---|---|
| ends in its own round cap | at half the body's length — the concentric case | `R`, `L` |
| a flat edge, met square on | `STROKE/2` short of the edge, so its cap lands on the outline's centreline and half the outline's stroke still covers it | source circles, blocks, capacitor plates, the amplifier's back edge |
| deep ink — two arms at a vertex, or a filled contact | at the joint, no hold-out: the ink already covers the cap | dependent-source diamonds, switch contacts |
| the amplifier's apex | pushed **in** by `_AMP_APEX_INSET = STROKE/4`, so it runs flat until the triangle's arms are wider than it | `amp` |

The apex inset must stay inside a window, for apex half-angle `α`, wire
half-width `hw` and outline half-width `t`:

```
(hw − t/cos α)/tan α  ≤  inset  ≤  t/sin α − hw       # 0.0067 … 0.0233
```

Below it a step shows between wire and triangle; above it black leaks into the
notch. `tests/test_style.py` recomputes both bounds from the constants.

Before adding a type to the flat-edge hold-out, measure the body's actual ink at
the joint: a hold-out on a joint that is already covered pulls the wire visibly
short.

**The op-amp is the exception to all of it**, and the two-way switch follows it.
An op-amp draws no leads: every wire
reaching it is a real wire generated from its `OpAmp` placement, and that wire's
endpoint *is* the pin, because validation keys off the same point. So the
hold-out lives in `opamp.geometry()` instead, where moving a pin moves both at
once:

| pin | where it ends | why |
|---|---|---|
| `inp`, `inn` | `STROKE/2` outside the back edge | the flat-edge rule above, and the outline is stroked like the wire so the cover is exact |
| `out` | on the apex | `linejoin="round"` puts a disc of the wire's own width at the tip, which covers the cap; and the wire's body runs away from the triangle, not into it |
| `cc`, `ee` | at the end of the stub the symbol draws | the stub starts on the arm's centreline and the arm paints over it |

Three more:

- **The ground stub** lands on bar 1 with no margin; both are black, so nothing
  can show through, and it is not built by `leads()`. It is wiring all the same:
  it paints in the wiring layer (`NAME-leads`), so a port's ring sitting on a
  ground's top end covers the stub instead of the stub crossing it.
- **Rounded corners on stroked shapes** — the zigzag's peaks and the
  amplifier's three corners — use `linejoin="round"` (the default is
  `bevel`). The rounding is half the stroke and the geometry is untouched, so
  `lead_stop` never has to chase it.
- **The switch's contacts** are filled in the page's colour and listed last, so they cover the
  blade's end and the lead underneath. Paint order inside it: leads, blade,
  contacts.

## Wire-corner rounding

Every two-way bend between wires or leads is filleted by `CORNER_RADIUS`,
always. It is not a caller's choice; `layout.build` keeps a `corner_radius`
argument only so `tests/test_corners.py` can drive the fillet at other radii.

- **What is a corner:** a point where exactly two segment ends meet, that is
  not a junction and not near-collinear (within 0.5°). That covers wire-to-wire,
  wire-to-lead and lead-to-lead, at any angle.
- **The fillet** is a true circular arc: each side is trimmed by
  `t = r / tan(θ/2)`, with the radius clamped to the length available on each
  side — for a lead, what `lead_stop` leaves.
- `corners.py` works on placements in figure coordinates and uses
  `layout.junction_points`, so a corner never disagrees with where a junction
  dot is drawn.
- **Symbol insides are never touched** — the zigzag, the coil bumps, the
  inductor's jog. Only wires and the straight lead stubs outside a body.
- A plain wire trimmed at both ends is replaced entirely by the geometry in
  `Drawing.corners`, so it leaves `Drawing.items`: `items` is "symbols drawn",
  not "segments placed".

## Text inside a box

A `square` carries its label **inside** it, upright and centred, so
it has no side to choose. An `xbox` keeps its label outside, because
the cross would run through any text.

The box never grows. Text starts at the label size and is **shrunk until it
fits** the box's inner square — `BODY_LENGTH − STROKE − 2·BOX_TEXT_PAD` on a
side, with `BOX_TEXT_PAD = mm(1.0)`. Text stays upright while the box turns, so
what must fit is an upright `w × h` rectangle inside a square turned by θ: both
`w|cos θ| + h|sin θ|` and `w|sin θ| + h|cos θ|` within the inner side. A level
box gives the whole square; a 45° box gives less.

| text at label size | width | fits a level box? |
|---|---|---|
| `K` | 0.30 | yes, unchanged |
| `PID` | 0.70 | shrunk |
| `G_c(s)` | 0.86 | shrunk |

A network `Box` fits its label the same way, inside its own rectangle.

## Diagonal components

A component may sit at any angle. The body is built in its own frame and placed
by `translate(cx,cy) rotate(angle)` with no scaling, so a resistor is the same
size at 45° as at 0°, and corner fillets use the real angle between segments.

**The rule for a diagonal edge.** A 45° edge spans **one grid cell in each
axis**, so it is the grid × √2 long and both ends land on grid points. The body
does not change; the longer edge only means more wire either side of it.

| edge, on the recommended grid of 3 ([placement.md](placement.md#a-part-goes-between-two-points)) | length | wire each side |
|---|---|---|
| orthogonal, one cell | 3.000 | 1.110 |
| diagonal, one cell each way | 4.243 | 1.731 |

This is a convention for writing a placement, not something the drawing
enforces — any segment draws. Automatic placement never makes a diagonal.

## The dressing

| constant | value | sets |
|---|---|---|
| `NODE_RADIUS` | `0.092` | a junction dot, and a `port`'s or `tap`'s filled dot. It has no outline, so this is all of it |
| `CROSSING_BUMP`, `CROSSING_GAP` | `0.20`, `0.14` | the radius of a bump where wires cross, and half of a gap |
| `TERMINAL_RADIUS` / `GREY_TERMINAL_STROKE` | `0.127` / `0.83 × STROKE` | a terminal's hollow ring: grey for `gport` and `gtap`, black for `oport` and `otap` |
| `LABEL_SIZE` | `0.425` | the em height of all text |
| `LINE_HEIGHT` | `1.43` ems | baseline to baseline on a label of several lines |
| `LABEL_GAP` | `0.28` of the body | clearance between a symbol and its label |
| `ANNOTATION_STROKE` | `0.42 × STROKE` | a `Voltage`'s `+`/`−` marks — slimmer than a wire |
| `GLYPH_WIDTH` | `0.359` of the body | the length of those marks |
| `POLARITY_ALONG` / `POLARITY_ACROSS` | `0.83` / `0.52` of the body | where the marks sit by default: from the centre along the component, and the least distance out to the side |
| `POLARITY_ENDS_INSET` | `0.43` | with `span="ends"`, how far in from each end of the segment the marks sit |
| `CURRENT_MARK_LENGTH` / `CURRENT_MARK_WIDTH` | `0.385` / `0.220` of the body | a `Current`'s triangle |
| `CURRENT_INSET` | `2 × CURRENT_MARK_LENGTH` | how far spots `1` and `3` sit in from a segment's ends |
| `MESH_RADIUS` | `0.632` | a `Mesh` loop's radius |
| `CORE_LENGTH` / `CORE_GAP` | `1.11` / `0.15` | a transformer's core: its two lines, as thick as a wire, and how far apart they are |
| `WINDINGS_APART` | `0.86` | how far apart the layout sets its two windings |
| `COUPLING_DOT_RADIUS` | `0.088` | the polarity dot of a mutual inductance |
| `COUPLING_DOT_ALONG` / `_ACROSS` | `0.17` / `0.215` | where that dot sits: past the coil's end along its axis, and off the lead line on the side away from the bumps |
| `COUPLING_ARC_GAP` / `_RISE` | `0.18` / `0.34` of the span | how far the `M` arc stands off the coils, and how high its **crest** rides above them. A quadratic crests at half its control point's offset, so the control goes out twice the rise |
| `COUPLING_HEAD_LENGTH` / `_WIDTH` | `0.35` / `0.173` of the body | the arrowhead ending an arc or an arrow. Longer and slimmer than a current's mark. The stroke stops at its base, never under its point |
| `COUPLING_FAN_GAP` | `0.35` | how far the two straight arrows start from the label they fan out of |
| `COUPLING_LABEL_GAP` | `LABEL_GAP` | clear space between the arc's crest (its outer ink) and the `M` label |
| `COUPLING_ARC_REACH` | `2.0` | past this distance the arc gives way to two straight arrows |
| `NOTE_GAP` | `NODE_RADIUS + 0.5 × LABEL_GAP` | how far a `Note`'s text stands off its point: clear of a junction dot there, then half a label gap |
| `BOX_MARGIN` / `BOX_DEPTH` | `0.5` / `1.5` | a network box's overhang past its terminals, and its depth off a lone port |

**Where a voltage column stands**, from the component's centreline:

- with `distance` given, exactly there;
- on a port, 0 — on the line through its two terminals;
- otherwise `max(POLARITY_ACROSS, across_half + max(glyph arm, half the label)
  + LABEL_GAP)` — the component's own half-width plus the gap its label gets, so
  a voltage and a label sit symmetrically either side of the symbol.

**The mesh loop** is one filled outline — out along the outer edge, back along
the inner, then the head — scaled to its radius, so the head can never point
against the loop.

**`component_scale` is not art.** It divides every coordinate by `k` before
drawing, so the grid and the wires shrink while every symbol, stroke, label,
loop radius and box margin stays the same size.

## Provisional

- The sizes of `amp`, `switch`, `square` and `xbox` are provisional.
- A two-way `switch` shares the two-pin one's sizes; its throws stand one blade
  lift either side of the axis.

## Where the numbers came from

The sizes and line widths were measured from figures in *Basic Engineering Circuit
Analysis* by J. David Irwin and R. Mark Nelms, which is "the book" on this page. Each
was measured against a symbol of known size in the same figure, so the symbols keep
their relative scale. The diode was measured from another textbook.

All figures here are drawn by this package. This project is not connected with the
authors or the publisher.

The reference images and the scripts that measured them are not in this
repository. Comments in `style.py` and `symbols.py` give the reading each value
came from, and call an image by its name there, as `test13`.
