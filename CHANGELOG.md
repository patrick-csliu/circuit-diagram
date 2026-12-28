# Changelog

What changed for someone who uses the package. New entries go on top.

## Not released yet

- **Smaller automatic layouts.** A circuit drawn from its netlist alone is now
  searched for a tighter arrangement after it is laid out. Circuits with no
  regular pattern come out about a fifth smaller; ladders, grids and parts in
  parallel keep their shape. A figure may be arranged differently from before.
- **`prefer`**: `draw(netlist, prefer="compact")` makes the figure as small as
  it can, even where that folds a row of parts.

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
  clear them. A label with nowhere to go gives a `LabelWarning`.
- **A few parts pinned**: the figure comes out the way round it was written,
  not its mirror image, and pinning a part where it would have stood anyway no
  longer fails.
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
