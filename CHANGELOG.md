# Changelog

What changed for someone who uses the package. New entries go on top.

## Not released yet

Written differently from 0.1.0. The old way gives an error that shows the new one,
and files saved by 0.1.0 are still read:

- **`labels=`** takes the place of `label_sides`, `label_offsets` and
  `label_styles`: `labels={'R1': 'below'}`, or with more to say
  `labels={'R1': Label('below', offset=(0, 0.2), style=TextStyle(color='red'))}`.
- **Marks** take what they are on, then the label, then every option by name.
  `Note` takes its point first: `Note('R1.p', 'a')`. `Current(at=)` is `spot=`,
  `Voltage(offset=)` is `distance=`, and `Coupling` takes its `dots` by name.
- **`offset=(dx, dy)`** moves the label of any mark by hand. It used to be done in
  `label_offsets` under a made-up name such as `'R1-v'`.

- **`placement=` is every part**, exactly where you say, and a part you forget is an
  error that names it. It used to turn the whole placement into hints without a word.
  To give hints for a few parts, write **`arrange=`**: `arrange={'V1': 'right'}`.
- **Fewer names to import**: the 17 you write figures with, and the errors. What was
  public only for the package itself, such as `parse_netlist` or `Circuit`, is
  reached from a figure: `figure.circuit`, `figure.problems()`.

New, and stricter:

- **Wires are found** when every part is placed, also with op-amps, switches and
  parts of your own: round the parts, and crossing where they must. Only a straight
  line or one corner used to be drawn.
- **`figure.move({'C1': '(9,0)-(9,3)'})`** moves a part of a figure, also of one
  that was laid out for you, and finds its wires again.
- **A note inside a part of your own**, such as a pin's name in a chip, gives no
  warning any more. Only what the part draws counts, not the room it takes.
- **PDF and PNG**: `path='fig.pdf'` and `path='fig.png'`, with nothing more to
  install. `dpi=` is for a PNG.
- **`look='black'`** draws the whole figure in black, for print, and `look='dark'`
  for a dark page.
- **`oport` and `otap`** are terminals drawn as black rings, and **`cswitch`** is a
  closed switch.
- On a **transparent background**, rings and boxes are see-through too. They used to
  be white.
- **`R1.n` works wherever a pin or a point is asked for**, also in `plus=`, `spot=`,
  `toward=` and `dots=`: `Coupling('M1', dots=('L1.p', 'L2.n'))`.
- **`help(draw)`**, and the help your editor shows, list every setting in one line
  each, with what it accepts.
- **`Voltage` picks its side**, the one the part's own label leaves free. Left out
  it used to be `'left'`, which is an error on a flat part.
- **Parts of your own may have any shape**: more than three pins, as a chip has, or
  two on one side, as a speaker has. They are placed with `At(...)`.
- **A part's own pin names** work in marks: `Voltage('D1', 'v', plus='k')`. On a
  part with three or more pins, `Current('Q1', 'i', spot='c')` names the pin.
- **A side that does not fit** is an error for every label. `'left'` of a flat part
  used to print the label on its own wire.
- **Mistakes that were drawn in silence are told**: two parts in the same place, a
  setting of the wrong kind, a misspelled setting on a figure, a lone `$` in a
  label, a picture written into a `.json` file. A note over a wire gives the
  warning one over a part gives.
- **Nothing wrong is saved.** `schematic_path=` and `save_schematic` check the
  drawing first, as a picture is. `validate=False` saves an unfinished one.
- **A wire that is too short** gets only its missing piece. It used to be drawn
  over by a whole one, with dots where nothing branches.
- **`0`, `gnd` and `GND`** in one netlist are one node.
- **A figure with hints** reads as well as one with none. The other parts no
  longer lie down in the ground wire: a bridge with its upper two parts placed is
  the familiar bridge.
- **A transformer whose sides share their ground** is drawn coil beside coil, and
  the word below its core is clear of the ground symbol.
- **An output stands clear of the circuit.** Where its dots would be the ends of
  other parts as well, and look like joints, it is led out by half a square.
- **`save()` and `svg()`** use the settings `draw()` was given, and
  `draw(netlist, "fig.json")` keeps the labels, marks and scale of the file.

- **`save_series`** writes figures that belong together on sheets of one size, so
  that a circuit built up step by step keeps its place.
- **An ideal transformer is built in**: `('T', 'T1', ('L1', 'L2'), '1{:}2')` links
  two coils and draws the core between them. Circuits joined by coils are now
  set level, coil beside coil.
- **A diode is built in**: `('D', 'D1', ('a', 'b'), 'D_1')` conducts from its
  first node to its second.
- **Automatic layouts read like a textbook's**: from the source at the left to
  the output at the right, with parts standing on a ground wire that holds
  nothing else. A filter is a ladder. Most automatic figures are arranged
  differently from before.
- **Smaller automatic layouts.** A circuit drawn from its netlist alone is now
  searched for a tighter arrangement after it is laid out. Circuits with no
  regular pattern come out about a fifth smaller; ladders, grids and parts in
  parallel keep their shape. A figure may be arranged differently from before.
- **`'left'` and `'right'`**: `draw(netlist, {'V1': 'left'})` puts a part at
  that edge of the figure, and `{'V1': 'left', 'R4': 'right'}` two. Coordinates
  still say how a part stands and in what order.
- **Symbols, wires and dots are a little smaller** against the same 3-unit
  square, to match the figures the art comes from: symbols by about 8%, wires
  by a sixth, dots by a fifth. No coordinate moves, and text is the same size.
- **`crossing="gap"` or `"bump"`** shows plainly that two wires cross without
  being connected. `"plain"`, the default, is as before.
- **A letter or a sign in a part of your own** can stay level: put it in
  `Part(..., upright=...)`, or in a group called `upright` in its SVG file.

Fixed, after three people used the package from its docs alone:

- **A source lying flat** shows `− +`, both signs level. The minus used to turn
  with the source and read as a bar.
- **A `Current` on a current source** follows the source's arrow. It used to
  point the other way. `toward="n"` gives the old direction.
- **`OpAmp(flip=True)`** exchanges the inputs only. The supplies used to change
  places as well, which put the positive one underneath. A figure that names
  `U1.cc` or `U1.ee` on a flipped op-amp is drawn differently.
- **Labels** keep off wires and other parts' leads, keep a little room from
  what they move for, and may step out or change sides where sliding does not
  clear them. A label with nowhere to go gives a `LabelWarning`, which names
  what it is drawn over.
- **Labels in Chinese**, Japanese or Korean are drawn, in a font the computer
  has; they used to come out as boxes. Put LaTeX on a line of its own.
- **`show()`** deletes the pages it left behind earlier, and a missing output
  folder is said before the layout runs rather than after.
- **Placing some of the parts** works for nearly anything you ask. Any part
  can be laid flat or stood up, either way round, and put in any order; before,
  most such requests were refused. Parts in a row get their full width, and the
  figure comes out the way round it was written, not its mirror image.
- **A lone loop with no ground** has its source's `+` on top.
- **Coupled coils in two circuits** laid out automatically stand facing each
  other.
- **A wire that ends on a component's lead** is joined there, and no second
  wire is added beside it.
- **A label of spacing alone** (`\,`) draws nothing; it used to crash.
- **Refused with a clear message**: a `scale` that is not a positive number, a
  colour that is not one, a file name ending `.png` or `.pdf`, a figure's file
  given as the placement, a netlist that is not a list of rows, an empty name,
  and a component left out of (or mistyped in) a placement that has wires.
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
