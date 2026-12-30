# Changelog

What changed for someone who uses the package. New entries go on top.

## 0.2.0 — not released yet

### Written differently

The old way gives an error that shows the new one. Files saved by 0.1.0 are still
read.

- **`placement=` is every part**, exactly where you say. A part you forget is an
  error that names it; it used to turn the whole placement into hints without a
  word. To give hints for a few parts, write **`arrange=`**, as
  `arrange={'V1': 'right'}`.
- **`labels=`** takes the place of `label_sides`, `label_offsets` and
  `label_styles`: `labels={'R1': 'below'}`, or with more to say
  `labels={'R1': Label('below', offset=(0, 0.2), style=TextStyle(color='red'))}`.
- **Marks** take what they are on, then the label, then every option by name.
  `Note` takes its point first: `Note('R1.p', 'a')`. `Current(at=)` is `spot=`,
  `Voltage(offset=)` is `distance=`, and `Coupling` takes its `dots` by name.
- **`offset=(dx, dy)`** moves the label of any mark by hand. It used to be done in
  `label_offsets` under a made-up name such as `'R1-v'`.
- **Fewer names to import**: the 17 you write figures with, and the errors. What was
  public only for the package itself, such as `parse_netlist` or `Circuit`, is
  reached from a figure: `figure.circuit`, `figure.problems()`.

### Placing and laying out

- **Wires are found** when every part is placed, also with op-amps, switches and
  parts of your own: round the parts, and crossing where they must. Only a straight
  line or one corner used to be drawn.
- **`figure.move({'C1': '(9,0)-(9,3)'})`** moves a part of a figure, also of one
  that was laid out for you, and finds its wires again.
- **`arrange=`** takes `'left'` and `'right'` for one or two parts, or points that
  say how a part stands and in what order. Nearly anything you ask can be drawn;
  most such requests used to be refused.
- **Automatic layouts read like a textbook's**: from the source at the left to the
  output at the right, with parts standing on a ground wire that holds nothing
  else. A filter is a ladder. Most automatic figures are arranged differently from
  before.
- **They are smaller**, by about a fifth where a circuit has no regular pattern.
- **An output stands clear of the circuit**, so that its dots are not taken for
  joints.
- **Coupled circuits** are set level, coil beside coil, also when they share their
  ground.
- **`0`, `gnd` and `GND`** in one netlist are one node.

### Parts

- **A diode**, `D`, conducts from its first node to its second.
- **An ideal transformer**: `('T', 'T1', ('L1', 'L2'), '1{:}2')` links two coils and
  draws the core between them.
- **`cswitch`** is a closed switch, and **`oport` and `otap`** are terminals drawn as
  black rings.
- **Parts of your own may have any shape**: more than three pins, as a chip has, or
  two on one side, as a speaker has. They are placed with `At(...)`.
- **A letter or a sign in a part of your own** can stay level: put it in
  `Part(..., upright=...)`, or in a group called `upright` in its SVG file.

### Marks and labels

- **`R1.n` works wherever a pin or a point is asked for**, also in `plus=`, `spot=`,
  `toward=` and `dots=`: `Coupling('M1', dots=('L1.p', 'L2.n'))`.
- **A part's own pin names** work in marks: `Voltage('D1', 'v', plus='k')`. On a
  part with three or more pins, `Current('Q1', 'i', spot='c')` names the pin.
- **`Voltage` picks its side**, the one the part's own label leaves free.
- **Labels** keep off wires and other parts' leads. One with nowhere to go gives a
  `LabelWarning`, which names what it is drawn over.
- **Labels in Chinese**, Japanese or Korean are drawn, in a font the computer has.
  Put LaTeX on a line of its own.

### The picture

- **PDF and PNG**: `path='fig.pdf'` and `path='fig.png'`, with nothing more to
  install. `dpi=` is for a PNG.
- **`look='black'`** draws the whole figure in black, for print, and `look='dark'`
  for a dark page.
- **`crossing="gap"` or `"bump"`** shows plainly that two wires cross without being
  connected.
- **`save_series`** writes figures that belong together on sheets of one size.
- **Symbols, wires and dots are a little smaller** against the same 3-unit square:
  symbols by about 8%, wires by a sixth, dots by a fifth. No coordinate moves, and
  text is the same size.
- On a **transparent background**, rings and boxes are see-through too.
- **`help(draw)`**, and the help your editor shows, list every setting in one line
  each, with what it accepts.

### Mistakes are told

- **Nothing wrong is saved.** `schematic_path=` and `save_schematic` check the
  drawing first, as a picture is. `validate=False` saves an unfinished one.
- **These are errors now**, and used to be drawn in silence: two parts in the same
  place, a label's side that does not fit its part, a setting of the wrong kind, a
  misspelled setting on a figure, a lone `$` in a label, a colour or a scale that
  is not one, a file name in a format that is not written.
- **`dots=`** needs a pin for each of the two coils.

### Fixed

- **A source lying flat** shows `− +`, both signs level. The minus used to turn with
  the source and read as a bar.
- **A `Current` on a current source** follows the source's arrow. `toward="n"` gives
  the old direction.
- **`OpAmp(flip=True)`** exchanges the inputs only. The supplies used to change
  places as well.
- **`save()` and `svg()`** use the settings `draw()` was given, and
  `draw(netlist, "fig.json")` keeps the labels, marks and scale of the file.
- **A wire that is too short** gets only its missing piece, and one that ends on a
  part's lead is joined there.
- **A lone loop with no ground** has its source's `+` on top.
- **A label of spacing alone** (`\,`) draws nothing; it used to crash.
- **`show()`** deletes the pages it left behind earlier.
- **Large coordinates**, such as pixels, no longer take many seconds to draw.
- **A page called `'none'` or `'transparent'`** is one: no wire shows inside a ring.
- **A pin of your own part** may have any name, also `centre` or `wires`.
- **One annotation** may be given without a list around it.

## 0.1.0 — 2026-12-23

The first version.

- Circuits drawn as SVG from a netlist, laid out for you, placed by hand, or some
  of each.
- Every drawing checked against its netlist.
- Resistors, capacitors, coils, coupled coils, sources, op-amps, switches, ports,
  grounds and blocks, and parts of your own from a shape or an SVG file.
- Voltages, currents, mesh currents, notes and polarity dots.
- Figures shown in a notebook or a browser, and saved with their layout as JSON.
