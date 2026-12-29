# Changelog

What changed for someone who uses the package. New entries go on top.

## Not released yet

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
