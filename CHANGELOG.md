# Changelog

What changed for someone who uses the package. New entries go on top.

## Not released yet

- **Smaller automatic layouts.** A circuit drawn from its netlist alone is now
  searched for a tighter arrangement after it is laid out. Circuits with no
  regular pattern come out about a fifth smaller; ladders, grids and parts in
  parallel keep their shape. A figure may be arranged differently from before.
- **`prefer`**: `draw(netlist, prefer="shape")` keeps rows of parts as they
  are laid out, and `prefer="compact"` makes the figure as small as it can.

## 0.1.0 — 2026-12-23

The first version.

- Circuits drawn as SVG from a netlist, laid out for you, placed by hand, or some
  of each.
- Every drawing checked against its netlist.
- Resistors, capacitors, coils, coupled coils, sources, op-amps, switches, ports,
  grounds and blocks, and parts of your own from a shape or an SVG file.
- Voltages, currents, mesh currents, notes and polarity dots.
- Figures shown in a notebook or a browser, and saved with their layout as JSON.
