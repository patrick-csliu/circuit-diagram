# Art Spec

[← documentation index](index.md)

The art does not change on a whim. This file records what every constant in
`circuit_diagram/style.py` is, where it came from, and what rules the symbol
builders in `circuit_diagram/symbols.py` follow, so both are checkable at review
time.

Two kinds of number live in `style.py` and they are not interchangeable:

- **Measured** — read off the reference figures and written as a ratio of the
  resistor body length, so the whole symbol set rescales together from
  `BODY_LENGTH` alone.
- **Hand-set** — a design decision with no book measurement behind it, given in
  millimetres and converted by `mm()`.

Anything not listed as measured is hand-set.

## Palette

**Authoritative source: the component design SVGs of the previous project**, not
the scanned book figures. These are the colours already chosen and used:

- `elements_v1/*.svg` — one element per file, unambiguous
- `elements_v2/*.svg` — later revision
- `template_v2.svg` — newest file (Jul 2024), the template the old generator emitted

| role | hex | source |
|---|---|---|
| wire, lead, node dot, ground, terminals, text | `#000000` | leads throughout `template_v2.svg` |
| background | none / white | — |
| resistor | `#257eb8` | `template_v2.svg` resistor path — see note below |
| inductor | `#572581` | `elements_v1/Inductor.svg`, `Inductor2.svg` |
| capacitor | `#875e7f` | `elements_v1/Capacitor.svg` |
| voltage source — independent *and* dependent | `#d12938` | `template_v2.svg` circle + `+`/`−` bars, and the dependent diamond |
| current source — independent | `#7b1d23` | `template_v2.svg` circle + arrow |
| current source — dependent | `#8f2329` | `template_v2.svg` diamond + arrow |
| amplifier / op-amp | `#257eb8` | assumption — see below |

**Resistor `#257eb8`.** The path in `template_v2.svg` carries *both*
`stroke="#016cef"` as a presentation attribute and `style="stroke:#257eb8"`. CSS
in `style` wins over presentation attributes, so the rendered colour is
`#257eb8`. `#016cef` is a dead leftover from `elements_v1/Resistor.svg` and must
not be used.

**Sources split by quantity, not by dependence.** Voltage sources are red
(`#d12938`) whether independent or dependent; current sources are dark red
(`#7b1d23` independent, `#8f2329` dependent). Independence selects the *shape* —
circle vs diamond — not the colour.

**Op-amp blue — unresolved conflict.** `elements_v2/op.svg` uses `#84bce1`, a
pale sky blue. The book art (`temp/IMG_5465`) shows a distinctly dark blue: even
allowing for the photograph's warm, dim lighting, the triangle samples at
`#1A396E`, far too dark to be `#84bce1` under any exposure correction. `op.svg`
appears to be an unfinished draft — four bare strokes with no `+`/`−` glyphs.
*Assumption in force:* the resistor blue `#257eb8`, which matches the book.

## Geometry

**The book governs measured geometry.** `elements_v1`/`elements_v2` follow the
book closely but not exactly, so they are used for colour only. Where the two
disagree, the figures win.

**Absolute size is arbitrary** — the output is SVG. What is locked is the
*relative* scale between symbols, so every measured constant is a ratio of the
resistor body length and only `BODY_LENGTH` carries a unit. Rescaling the whole
symbol set is one edit.

Ratios come from figures holding several element types at once, which is the
only way to fix one symbol's scale against another: **test13** (R, source circle,
dependent diamond) and **test37** (R, L, C). They agree to about 1%.

### Centreline, not raw ink

An SVG path specifies a **centreline**; an image measurement is a **raw ink
extent** including the stroke. Every measurement below was converted:

```
centreline = raw_extent − stroke
```

Mixing the two silently inflates every symbol by one stroke width.

### Measured ratios

Against the centreline body (test13: raw body 42 px, stroke 3 px → 39 px):

| quantity | raw px | ratio | constant |
|---|---|---|---|
| stroke | 3 | `0.0769` | `STROKE_RATIO` |
| resistor peak-to-peak | 17 | `0.359` | `R_PEAK_TO_PEAK` |
| independent source circle | 51 | `1.231` | `SOURCE_DIAMETER` |
| dependent source diamond | 63 | `1.538` | `DIAMOND_DIAGONAL` |
| `+`/`−` glyph width | 17 | `0.359` | `GLYPH_WIDTH` |
| `+` offset from centre | −7.3 | `−0.187` | `GLYPH_PLUS_OFFSET` |
| `−` offset from centre | +10.9 | `+0.279` | `GLYPH_MINUS_OFFSET` |
| current arrow length | 36 | `0.945` | `ARROW_LENGTH` — see note |

From test37 (raw body 56 px, stroke 4 px → 52 px):

| quantity | raw px | ratio | constant |
|---|---|---|---|
| inductor length | 65 | `1.173` | `INDUCTOR_LENGTH` |
| inductor height | 15 | `0.212` | `INDUCTOR_HEIGHT` |

`GLYPH_WIDTH` now sizes only the *annotation* `+`/`−` marks (`annotate.py`); a
source's own glyphs use the hand-set `GLYPH_LENGTH` below.

`ARROW_LENGTH` is the one measured ratio that has since drifted: a straight
reading of 36 px gives `0.923`, and the constant carries `0.945`, 2.4% long.
`tests/test_art.py` allows 3% on it for that reason. It stays in this table
because the shaft is still recognisably the book's length; the head is not.

The arrow **head** is deliberately absent from this table. It was never
separable from the shaft in the figures, and its width has since been set by
eye, so `ARROW_HEAD_LENGTH` and `ARROW_HEAD_WIDTH` are design values that happen
to be expressed as ratios so they track a rescale.

### Two findings that a size table cannot express

**Glyphs do not scale with the outline.** The `+`/`−` are the same 17 px at the
same offsets inside the circle *and* inside the 23%-larger diamond. Sizing them
as a fraction of the outline is wrong.

**The `+`/`−` offsets are asymmetric** (−0.187 vs +0.279) because the glyphs are:
a `+` has vertical extent, a `−` is a bar, so equal visual *gaps* put their
centres at unequal offsets.

**The zigzag phase is inverted relative to the book.**
`elements_v1/Resistor.svg` starts its first excursion toward +y; the book goes
to −y. Amplitude and period are both right either way, so no size ratio detects
it — `tools/compare_symbol.py` fits the traced centreline both ways and finds
mirrored 4.7× worse (RMS 0.180 vs 0.038). The current code starts toward **+y**,
a design choice away from the book; `tests/test_art.py` and
`tools/compare_symbol.py` still describe the *book's* phase as −y, which remains
true of the book and simply no longer describes this project's output.

### Resistor stroke pattern

Stroke *positions* come from `elements_v1/Resistor.svg`, a `52.525 × 20` box,
since the book agrees on the period:

```
M 0,10.05  1.5,10.05  l 4.7,9  8.025,-18  8.025,18  8.025,-18
           8.025,18   8.025,-18  4.7,9  1.5,0
```

Five full strokes of `8.025` run, with `4.7` half strokes entering and leaving,
over a `49.525` span — normalised in `symbols.py` to `_R_END = 0.0949016` and
`_R_STEP = 0.1620394` of the body. Only the *amplitude* comes from the book; the
sign is a deliberate override.

### Verification

`tools/measure_art.py` re-derives the ratios from the figures.
`tools/compare_symbol.py` checks the generated symbols against them and reports
the residual; everything agrees within 0.3% except the arrow shaft, at 2.4%
(see the note above). `tests/test_art.py` locks
the ratios as regressions.

`test40.jpg` is **excluded**: its zigzags split into two blobs each, so it
reports four resistors where there are two and doubles every ratio.

## Hand-set design values

Physical lengths are converted by:

```python
PX_PER_MM = 96.0 / 25.4          # the CSS/SVG definition: 1in = 96px = 25.4mm
def mm(value): return value * PX_PER_MM / SCALE
```

This is the convention Inkscape assumes for a document with no explicit
width/height unit — how `elements_v1`/`elements_v2` were authored — so a value
specified in mm means the same physical length there as here. Because the
conversion divides by `SCALE`, it renders as the same absolute SVG pixel size
(`mm(0.5) * SCALE == 0.5 * 96/25.4` exactly) whatever `BODY_LENGTH` or `SCALE`
later become. The constants themselves are plain **grid units**; `mm()` is only
how they were specified, which is why none of them carries an `_MM` suffix.

| constant | value | what it sets |
|---|---|---|
| `ARROW_HEAD_LENGTH` / `ARROW_HEAD_WIDTH` | `0.335` / `0.229` of the body | current-source arrowhead |
| `ARROW_SHAFT_WIDTH` | `0.0507` | arrow shaft stroke, decoupled from `STROKE` |
| `GLYPH_LENGTH` / `GLYPH_STROKE` | `mm(4.78)` / `mm(0.5)` | source `+`/`−` bars |
| `CAP_PLATE_LENGTH` / `CAP_STROKE` | `mm(9.5)` / `mm(0.78)` | both capacitors' plates |
| `CAP_GAP` | `mm(2.5)` | `Cpol` centre-to-centre plate distance |
| `CAP_GAP_STRAIGHT` | `mm(2.67)` | plain `C`'s own, wider gap |
| `CAP_BOW` | `0.15 × CAP_PLATE_LENGTH` | `Cpol` bow depth |
| `INDUCTOR_JOG` | `mm(1.06)` | coil baseline offset from the leads |
| `GROUND_SHIFT` | `mm(1.24)` | bar group's distance from the circuit |
| `GROUND_BAR_1/2/3` | `mm(5.46)` / `mm(3.82)` / `mm(1.68)` | end-to-end bar lengths |
| `CORNER_RADIUS` | `mm(0.5)` | wire-corner fillet radius, always applied |
| `STROKE_OPAMP` | `0.794 × STROKE` | amplifier outline, per `op.svg` |

Notes on the ones with a reason worth keeping:

**Plain `C` gets the wider gap.** A curved plate visually fills part of a gap,
so the same numeric spacing reads as tighter on two straight plates. Both
capacitors share one plate stroke (`CAP_STROKE`).

**`Cpol`'s bow is centred on the nominal plate line.** Its two ends flare
`CAP_BOW/2` outward and its control point sits `CAP_BOW/2` inward, which puts
the curve's vertex — the only point on it a lead can meet — exactly at
`CAP_GAP/2`. Depth is unaffected by that centring, and `CAP_GAP` stays an honest
centre-to-centre distance, which `lead_stop("Cpol")` builds on. Drawn without
the centring, the vertex sat `CAP_BOW/2` inboard of where the lead started and
left a visible hole.

**Inductor jog.** Confirmed by precedent: `elements_v1/Inductor2.svg` already
separates a black lead path from a purple coil path at a *different* height —
there via a curve, here via a straight segment. `across_half("L")` includes the
jog so labels clear the larger perpendicular extent.

**Ground.** The stub stops **at** bar 1 rather than at the segment's nominal
end — otherwise it runs visibly past bars 1 and 2 once `GROUND_SHIFT` has moved
them. Confirmed by precedent, not inferred: `elements_v2/1_plain.svg`'s own
ground symbol draws exactly this, and its bars are each a single `h <value>`
command, confirming that "bar length" reads as full end-to-end length. (That
file also butt-caps its stub; here every line end is round instead — see the
joint contract below.)
## The joint contract

Every endpoint is a place where two things meet.

**Every line end is a round cap, centred on the point it joins.** Wires, every
component lead, the resistor's zigzag, the inductor's coil, the ground stub and
bars, the switch blade. Two segments meeting at an angle then read as joined
rather than notched.

**Where a component's own end is round too, the two caps are concentric.** The
wire, the zigzag and the coil are all stroked at the same `STROKE` (0.857 mm),
so at a resistor's or inductor's joint the lead's cap and the body's cap are the
same disc drawn twice: no seam to hide, and nothing overshooting into the body.
The lead's rectangle covers the left half of that disc and its cap the right
half, so the black is complete underneath before the coloured body paints over
it — there is no sub-pixel gap for the background to show through.

*This replaced an earlier `overlap`/`lead_overlap()` mechanism that pushed R's
and L's leads `STROKE/2` past the body's endpoint. That was the right fix while
both ends were butt-capped; once both are round it is pure overshoot, and it
showed as the wire's round end sitting half a stroke inside the zigzag.*

**A body always paints over the wire running into it.** Every lead (`leads()`
marks both stubs `under=True`) and every bare wire (the wire builder marks its
line `under=True` too) is *wiring*, and `render.py` paints **all** wiring in the
figure before **any** component body. So a wire or lead ending on a body *edge*
— a source outline, a capacitor plate, a block or triangle side, a switch
contact, a port's hollow terminal — disappears under it, whichever component the
wire belongs to.

Each component therefore renders as two groups: `NAME-leads` in the wiring
layer, and `NAME` for its body. A bare wire, being all wiring, is one group.

That cross-component order is the part that matters. Ordering only inside each
component, as an earlier version did, missed the case where one component's lead
ends on another's body: in the two-port, `Rs` starts on `P1`'s terminal and, being
painted after `P1`, its lead cap covered the terminal. A port has no leads of its
own — its terminals sit exactly where other wires end — so it is where that showed.

Three rules keep it true:

1. a builder lists its own primitives in painting order, bottom first, and
   marks anything that is wire `under=True`;
2. `render.to_svg` paints two layers — every item's wiring, then every item's
   body — each in item order;
3. the `corners` group comes before both. It holds only the fillet arcs, which
   sit at bends where nothing else is drawn, so the order is not load-bearing —
   but under is the safe side.

### Where a lead actually stops

`lead_stop(comp)` is the **only** place that is decided. It returns a pair —
first pin's side, second pin's side — and is read both by `leads()` (every
builder passes it) and by `layout._trim_for_corners` /`corners._available`,
which rebuild a corner-trimmed stub rather than shortening the original `Path`.
One function, so the two can never drift apart. The old design needed a *second*
per-type lookup applied by hand in both places, and the docs had to warn about
exactly that trap.

Three cases:

**A body that ends in its own round cap** (R, L) takes half the body's axial
extent — the concentric case above.

**A flat EDGE met square on holds its lead out by `STROKE/2`** — the source
circles, the blocks, the capacitor plates, the amplifier's back edge. That is
exactly how far a round cap carries ink past its own endpoint, so the tip lands
back on the outline's own centreline, where a butt cap used to stop it, leaving
half the body's own stroke as cover: 0.030 for the `STROKE`-stroked outlines,
0.027 for the capacitor plates, 0.024 for the amplifier's back edge.

*This is not cosmetic.* Each of these bodies is `fill="none"`, so past the far
side of its outline is bare background. Round-capping the leads without holding
them out spent the entire margin the butt cap had been leaving, putting the ink
tip exactly on the far face — 0.000000 for the sources and blocks, and
fractionally *past* it for `C`/`Cpol` once `%g` rounded the coordinates. It
rendered as the wire poking through into the component's interior.

**Where the body's ink runs deep at the joint, no offset** — the dependent
sources' diamond vertex and the switch contact. A flat edge is only
`body_stroke` thick along the axis, but two arms meeting at a 90° vertex overlap
for `t/sin 45°` = 1.41 t, and a switch lead ends in the middle of a *filled*
contact. Both already cover the cap: 0.0124 of margin at the diamond, 0.0150 at
the switch.

Getting that wrong is easy and was: applying the flat-edge formula to the
diamond reported 0.000000 where the truth was 0.0124, and the resulting hold-out
pulled the wire visibly short of the diamond's own point. On the switch the same
"fix" *cut* the margin to 0.0026. **Measure the body's actual ink at the joint
before adding a type to the hold-out.**
`tests/test_style.py::test_edge_joint_leaves_half_the_body_stroke_as_cover` and
`::test_deep_joints_need_no_hold_out` pin both sides of that split.

**The amplifier's apex pushes its lead in instead.** The apex is an angled
joint, not a square one, so a lead stopping there is wider than the arms' ink
and the silhouette steps inward — a visible notch between wire and triangle.
Pushing the lead in by `_AMP_APEX_INSET = STROKE/4` lets it run flat until the
arms have widened past it. The safe window, for apex half-angle `α`, wire
half-width `hw` and outline half-width `t`:

```
(hw − t/cos α)/tan α  ≤  inset  ≤  t/sin α − hw       # 0.0067 … 0.0233
```

Below the lower bound the step survives; above the upper bound the cap's ink
runs past where the arms' inner edges converge and black leaks into the open
notch. `STROKE/4` is the midpoint, and `tests/test_style.py` recomputes both
bounds from the constants rather than hard-coding them.

So the triangle is the one symbol whose two ends differ — held out like any
other edge at the flat back, pushed in at the apex.

The ground stub is a deliberate exception to all of this: its inner end lands on
bar 1 with the same zero margin, but stub and bar are both black so there is
nothing to poke through, and it is not built by `leads()` in the first place.

**Rounded corners on stroked shapes.** The resistor's zigzag uses
`linejoin="round"` for its peaks and the amplifier triangle uses it for all
three of its corners, overriding the module default `LINEJOIN = "bevel"`. The
rounding radius is then half the stroke width and the path geometry is
untouched, so the apex and back edge stay exactly where the art puts them — a
geometric fillet would move them and `lead_stop()` would have to chase it.

**The switch.** The blade is anchored at the pivot contact's *centre* and the
contacts are listed last in the builder's return, so their solid white fill
covers both the blade's own end and the lead running in underneath. Paint order
inside the group is leads, then blade, then contacts.

## Wire-corner rounding

A rendering feature, not a symbol tweak, and **not a caller's choice**: every
2-way wire/lead bend is filleted by `CORNER_RADIUS = mm(0.5)`, always. It was
briefly an opt-in `corner_radius` parameter, but there is only one correct value
— it is art like everything else here — so `render.to_svg`/`write_svg` no longer
accept one. `layout.build` keeps the parameter as a test seam only, so
`tests/test_corners.py` can drive the fillet math at radii a real figure never
uses; nothing user-facing passes it.

A consequence worth knowing when reading a `Drawing`: a plain wire trimmed at
both ends has its whole line replaced by geometry in `Drawing.corners`, so it
leaves `Drawing.items` entirely. `items` is "symbols drawn", not "segments
placed". A wire collinear with its neighbour is not a bend, so it survives.

`corners.py` operates only on `Placement`s in global coordinates — never on
rendered primitives — and reuses `layout.junction_points` so a corner can never
disagree with where a junction dot is drawn. A candidate corner is any point
with exactly two segment-ends that is not a junction and not near-collinear
(±0.5°); this covers wire-to-wire, wire-to-lead and lead-to-lead bends
uniformly, at any angle, via a true circular-arc fillet (`t = r/tan(θ/2)`,
radius clamped to whatever length is actually available on each side — a lead's
available length comes from `lead_stop(comp)`, which mirrors `across_half()`'s
per-type-dict pattern but for axial rather than perpendicular extent).

**The sweep-flag sign was wrong on the first attempt** and is exactly the
silent, non-crashing bug this kind of thing produces: the naive
cross-product-sign derivation gave a fillet centred *at* the original sharp
corner — a wide bulge swinging around the point instead of a small circle tucked
into it. Caught by computing the real SVG arc centre (spec appendix F.6.5) for a
concrete case and checking where it landed, not by re-reading the derivation.
`tests/test_corners.py::test_sweep_direction_on_a_concrete_right_angle_bend`
pins the correct sign.

Symbol-internal geometry — the resistor zigzag, the coil bumps, the inductor's
jog — is never touched by this feature; only wires and the straight lead stubs
outside a symbol's fixed body.

## Text inside a box

A `square` carries its label **inside** it: a block's content is its name or
transfer function, so it is typeset upright and centred on the box rather than
beside it. `label_sides` does not apply to a `square`. An `xbox` keeps its label
outside, because the cross would run straight through any text.

The box never grows. Text starts at the normal label size and is **shrunk until
it fits** inside the box's inner square — `BODY_LENGTH − STROKE − 2·BOX_TEXT_PAD`
on a side, with `BOX_TEXT_PAD = mm(1.0)` a hand-set clearance. Text stays upright
while the box turns with its component, so what must fit is an upright
`w × h` rectangle inside a square turned by θ: both `w|cos θ| + h|sin θ|` and
`w|sin θ| + h|cos θ|` within the inner side. That one rule gives the whole square
at 0° and 90°, and less room in a 45° box. Text never grows past label size.

| text at label size | width | fits a level box? |
|---|---|---|
| `K` | 0.30 | yes, unchanged |
| `PID` | 0.70 | shrunk |
| `G_c(s)` | 0.86 | shrunk |

## Diagonal components

A component may sit at any angle — nothing in the art is axis-aligned. The
symbol is genuinely angle-invariant: the body is built in a local frame and
placed by `translate(cx,cy) rotate(angle)` with no scaling, so a resistor is the
same 0.632 × 0.28 at 45° as at 0°, and `corners.py` computes real interior
angles, so a fillet between two diagonals is correct.

**The rule for a diagonal edge.** Take the orthogonal grid as the standard. A
45° edge spans **one grid cell in each axis**, so it is the grid × √2 long and
both ends land on grid points. The component body does not change; the longer
edge only means more wire either side of it.

| edge, on the solvers' grid of 3 | length | wire each side |
|---|---|---|
| orthogonal, one cell | 3.000 | 1.110 |
| diagonal, one cell each way | 4.243 | 1.731 |

This is a convention for *writing* a placement, not something the drawing
imposes — the endpoints belong to the caller, and any segment still draws.
Automatic placement never emits a diagonal at all. `figures/octilinear.py`
follows the rule throughout, on the same grid the automatic figures use, so the
two sit at the same scale on the gallery page.

An earlier version of this section computed a *shorter* diagonal, sized so that
the wire rather than the whole edge scaled by √2. That was a misreading of the
rule, and it also pushed diagonals off the grid; it is gone.

## Still provisional

`amp`, `switch`, `square`, `xbox`, and the coupling dot and `M` arrows are not
measured. `opamp` has no builder at all and is reported as skipped. `C`, `Cpol`
and `gnd` are settled by the hand-set values above rather than pending a book
measurement.

## Rejected: sampling the scanned book figures

An earlier pass measured the palette from `circuit_img_test/`. It is recorded
here only so the work is not repeated.

The corpus holds at least three renditions that do not reconcile. Blue splits
into `#006BB0` (figures `test1`–`test17`) and `#0058A5` (`test18`–`test40`), and
both clusters contain digital-native figures with true `#000000` ink on
`#FFFFFF` paper — so neither is a degraded copy of the other. `test20`, `test21`
and `test27` use pure primaries (`#0000CC`, `#CC0001`), a different source
entirely. `test23` is a poor scan (ink black `#4B4B4C`).

Two hypotheses were tested and rejected: JPEG damage (re-encoding a rendition-A
PNG at q=90/75/60 moves blue *up* to `#0070C4`, never toward `#0058A5`) and a
levels difference (paper white is `#FFFFFF` everywhere, and normalising each
figure to its own black point pushes the clusters further apart).

Because the component design SVGs exist and are authoritative, none of this
matters for the palette. Use the table above.
