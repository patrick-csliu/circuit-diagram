# Tutorial

[← documentation index](index.md)

The documentation has many pages. This one is the path through them: it starts
with the least code that draws a diagram and adds one idea at a time. Each step
ends with where to read more, so you only open another page when you need what
it covers.

Every snippet runs, in order, in one Python session.

---

## 1. Install

```bash
pip install circuit-diagram
```

That brings in everything needed to draw. *More:* [development.md](development.md#installing-for-development)
for the extras used by the tests and the example notebooks.

## 2. Your first diagram

A circuit is a **netlist**: one row per component. This is an RC low-pass — a
source, a resistor and a capacitor — and nothing else:

```python step
from circuit_diagram import draw

netlist = [
    ('V',   'V1', ('in', '0'),  r'V_s'),
    ('R',   'R1', ('in', 'out'), r'R'),
    ('C',   'C1', ('out', '0'), r'C'),
    ('gnd', 'G1', ('0',),       None),
]

draw(netlist, path="rc.svg")
```

That is all you need. With no geometry given, the layout is worked out: ground
along the bottom, the source on the left, everything on a grid.

Each row is `(type, name, nodes, label)`:

- **type** — what the component is: `'R'`, `'V'`, `'gnd'`, …
- **name** — unique; it is how everything else refers to the component
- **nodes** — the nets it joins, as a tuple. Components sharing a net name are
  connected. Here `'in'`, `'out'` and `'0'` are the nets.
- **label** — the text drawn beside it, or `None`

*More:* [input.md](input.md#1-netlist).

### Seeing it without saving it

`path` is optional. Without it no file is written, and `draw` gives you the
figure.

**In a notebook**, a figure on the last line of a cell is drawn under it:

```python
draw(netlist)
```

**In a `.py` script**, call `show()`. It opens the picture in your web browser:

```python
draw(netlist).show()
```

`show()` works in a notebook too, anywhere in a cell, so it can show several
figures from a loop. The settings you gave `draw` are kept, and `show` can take
its own, as `figure.show(grid=True)`.

- To keep a notebook from drawing the last line, end it with `;`.
- The browser needs a file to open, so `show()` puts one in your system's
  temporary folder. Nothing is added to your own.

## 3. Components and pin order

The **first node is the `+` terminal** — or, for a component without polarity,
its reference end. `('V', 'V1', ('in', '0'), …)` puts the source's `+` on `in`.
Swap the nodes and the source is drawn the other way up.

The type names: `R` `L` `C` `Cpol` for passives; `V` `I` for independent
sources (drawn as circles) and `v` `i` for dependent ones (diamonds); `square`
and `xbox` for blocks; `amp` and `switch`; `gnd` with a single node; and the
open terminals `port`, `gport`, `tap` and `gtap` (step 12). Three more take a line
or two extra: an [op-amp](gallery/opamps.md), a [two-way
switch](gallery/switches.md#two-way-switch), and `K`, which
[couples two coils](gallery/coupling.md).

A component that is not in that list can be drawn and added:
[make your own part](parts.md).

*More:* [components.md](components.md) — every type, its pins, and what each pin
means.

## 4. Labels

Labels are LaTeX. Set units in `\mathrm{}` so they stay upright, the way a
textbook prints them:

```python step
netlist = [
    ('V',   'V1', ('in', '0'),  r'10\,\mathrm{V}'),
    ('R',   'R1', ('in', 'out'), r'1\,\mathrm{k\Omega}'),
    ('C',   'C1', ('out', '0'), r'100\,\mathrm{nF}'),
    ('gnd', 'G1', ('0',),       None),
]

draw(netlist, path="rc_labelled.svg")
```

Use raw strings (`r'...'`) so the backslashes reach LaTeX. Labels are drawn as
shapes, not text, so the SVG looks the same everywhere with no font installed.

A label on **several lines** is a tuple, one string per line. The lines are
centred on each other and read as one block:

```python step
draw([
    ('V',   'V1', ('in', '0'),   r'V_s'),
    ('R',   'R1', ('in', 'out'), (r'R_1', r'1\,\mathrm{k\Omega}')),
    ('C',   'C1', ('out', '0'),  (r'C_1', r'100\,\mathrm{nF}')),
    ('gnd', 'G1', ('0',),        None),
], path="rc_two_lines.svg")
```

*More:* [annotations.md](annotations.md#component-labels).

## 5. Placing it yourself

To decide where things go, add a **placement**: each component name mapped to a
segment between two points.

```python step
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,0)',
    'C1': '(3,0)-(3,3)',
    'W1': '(0,3)-(3,3)',      # a wire
    'G1': '(0,3)',            # the ground, hanging from this point
}

draw(netlist, placement, "rc_placed.svg")
```

Four rules:

1. **`y` grows downward**, as in SVG. `(0,0)` is above `(0,3)`.
2. **The first point is the first pin.** `V1` runs from `(0,0)` to `(0,3)`, so
   its `+` is at the top.
3. **A name not in the netlist is a wire.** `W1` joins the bottom corners.
4. **Components meet at shared points.** `V1` and `R1` both start at `(0,0)`, so
   they are connected there.

The component symbols have a fixed size; a longer segment just means more wire
either side of the symbol.

**Use 3 units per grid cell** — nodes on multiples of 3, as here. It is the
grid automatic placement uses, and the size the symbols are drawn for: a
resistor on one cell has about 1.1 units of wire each side. Sizes against the
grid: [input.md](input.md#coordinates-and-the-grid).

A point can also be named instead of repeated: `'C1': 'R1.n-(R1.n,3)'` starts
where `R1` ends. See
[naming a pin](input.md#naming-a-pin-instead-of-a-number).

*More:* [input.md](input.md#2-place).

## 6. Placing only some

You can also place just the components you care about. The rest are fitted
around them:

```python step
draw(netlist, {'C1': '(3,0)-(3,3)'}, "rc_pinned.svg")
```

A partial placement is read as **relations** — which way a component runs, and
what sits above and beside what — not as exact coordinates, so a pinned component
keeps its arrangement but may move. Here `C1` stays upright between `out` and
ground, but it is not kept at `x = 3`.

If you place **every** component but leave out the wires, the coordinates are
kept exactly and only the wires are added:

```python step
from circuit_diagram import Diagram

figure = Diagram(netlist, {
    'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)',
    'C1': '(3,0)-(3,3)', 'G1': '(0,3)',
})
print(sorted(figure.placements))     # a wire has been added along the bottom
```

*More:* [input.md](input.md#2-place) — what giving none, some or all of the
placement does.

## 7. When a drawing is wrong

A placement can disagree with its netlist — a wire in the wrong place joins nets
that should stay apart. That is caught, not drawn:

```python step
wrong = dict(placement, W2='(3,0)-(3,3)')    # a wire straight across C1

figure = Diagram(netlist, wrong)
for issue in figure.problems():
    print(issue.kind, "-", issue.message)
```

`problems()` lists everything and never raises. Drawing checks too: `draw` and
`figure.svg()` raise `ValidationError` on a mismatch, and `figure.svg(validate=False)`
draws anyway.

To find the mistake, draw the **layout** — components as boxes on a numbered grid,
every pin, wire and net named, the problems written underneath:

```python step
figure.sketch("rc_wrong_placement.svg")
```

*More:* [validation.md](validation.md) — what each issue means and how to fix it.

## 8. Keeping a figure

A worked-out layout can be saved and drawn again later, instead of recomputed.
The file is a **schematic**: the circuit and its geometry together, as JSON.

```python step
from circuit_diagram import draw_schematic

draw(netlist, path="rc.svg", schematic_path="rc.schematic.json")   # both

draw_schematic("rc.schematic.json", "rc_again.svg")                # later
draw_schematic("rc.schematic.json", "rc_layout.svg", sketch=True)  # layout
```

The schematic's `placement` is the same kind of dictionary you wrote in step 5,
so you can open the file, move a component and redraw. Anywhere a placement is
accepted, a schematic file can be given instead.

*More:* [schematic.md](schematic.md).

## 9. The `Diagram` class

`draw` is a shortcut for `Diagram`. Use the class when you want to look at a
figure before writing it:

```python step
figure = Diagram(netlist, placement, title="RC low-pass")

print("worked out:", figure.auto)
print("problems:", figure.problems() or "none")
print("nets:", list(figure.circuit.nets))

figure.save("rc_diagram.svg")
figure.save("rc_grid.svg", grid=True)            # on a numbered grid
figure.sketch("rc_diagram_placement.svg")        # the layout: pins, wires, nets
figure.save_schematic("rc_diagram.schematic.json")
```

*More:* [api.md](api.md#diagram) — every attribute and method.

## 10. Label sides

A label sits beside its component: on the right of an upright one, above a flat
one. Move it with `label_sides`, mapping a component name to a side:

| side | for |
|---|---|
| `"left"`, `"right"` | any component; the default for an upright one is `"right"` |
| `"above"`, `"below"` | any component; the default for a flat one is `"above"` |

```python step
draw(netlist, placement, "rc_sides.svg",
     label_sides={'V1': 'left', 'C1': 'right'})
```

A `square` block is the exception: it writes its label *inside* the box,
shrinking the text to fit, so it has no side.

*More:* [api.md](api.md#diagram), and [art.md](art.md#text-inside-a-box) for
text in boxes.

## 11. Annotations

Labels name components. **Annotations** say something *about* them — drawn
alongside the circuit rather than being part of it. There are five: `Voltage`,
`Current`, `Mesh`, `Note` and `Coupling`.

### The voltage across a component

A `+` and a `−` at its two ends, and a label between them.

```python step
from circuit_diagram import Voltage

annotations = [
    Voltage('C1', r'v_C', side='left'),
]

draw(netlist, placement, "rc_annotated.svg",
     label_sides={'V1': 'left', 'C1': 'right'},
     annotations=annotations)
```

`Voltage(component, label, side)`:

- **`component`** is the component's **name**, not a position. An annotation is
  anchored to the component, so if the component moves — you edit the
  placement, or the layout is worked out differently — the marks move with it
  and can never point at empty space.
- **`label`** is LaTeX, like a component label.
- **`side`** is which side of the component the marks go on: `"left"` or
  `"right"` for an upright component, `"above"` or `"below"` for a flat one.
  Asking for the wrong kind raises an error, because a flat component has no
  left side. Put the voltage on the side opposite the component's own label, as
  above.

**By default the `+` goes at the component's first pin** — the first node in
its netlist row. So the polarity comes from the netlist and can never contradict
it: `C1` is `('out', '0')`, so `+` is at the `out` end.

Three more options change the marks:

- **`plus`** — the pin the `+` goes at: `'p'` (the default, the first pin) or
  `'n'` to mark the voltage the other way round without touching the netlist.
- **`span`** — how far apart the `+` and `−` sit: `'body'` (the default) just
  past the symbol, or `'ends'` almost on the segment's terminals.
- **`offset`** — how far the column stands from the component, in grid units.
  Left unset it is worked out. Here it is the middle of the loop, 1.5 to the
  left of `C1`:

```python step
draw(netlist, placement, "rc_voltage_offset.svg",
     label_sides={'V1': 'left', 'C1': 'right'},
     annotations=[Voltage('C1', r'v_C', side='left', offset=1.5, span='ends')])
```

On a port the column needs no offset: it is set on the line through the two
terminals, as a textbook draws it (step 12).

### Currents, mesh loops and notes

```python step
from circuit_diagram import Current, Mesh, Note

draw(netlist, placement, "rc_currents.svg",
     label_sides={'V1': 'left', 'C1': 'right'},
     annotations=[
         Current('R1', r'i', side='below'),     # an arrow on R1's lead
         Mesh((1.5, 1.5), r'I_1'),              # a loop at the mesh's centre
         Note(r'\mathrm{out}', at=(3, 0), side='above'),   # free text
     ])
```

- **`Current(segment, label)`** is a small triangle on a wire or a component,
  pointing from its first node to its second (`toward='p'` turns it round). On
  a current source it copies the source's own arrow.
  `at` picks where it sits:
    - `1`, `2`, `3` — near the upper (or left) end, the middle, near the lower
      (or right) end, however the segment was written. On a diagonal the upper
      end is first: from top-right to bottom-left, `1` is the top-right;
    - `'p'`, `'n'` — on a component's lead, by pin.
- **`Mesh(centre, label)`** is a circular arrow at a point, turning clockwise
  (`direction='ccw'` for the other way). It takes a point, not a name, because
  a mesh belongs to a face of the drawing rather than to any one component.
- **`Note(label, at, side)`** is text at a point and nothing else — a node's
  name, say. `side` puts the text above, below, left or right of the point.

Annotations can be given to `draw`, to `Diagram`, and are saved in schematic
files along with everything else. Pass as many as you like in the list.

### When a label would land on something

A label that would land on an annotation or on another label slides along its
component until it is clear. To place one yourself, give `label_offsets`:

```python step
draw(netlist, placement, "rc_nudged.svg",
     label_offsets={'C1': (0, -0.4)})
```

*More:* [annotations.md](annotations.md).

## 12. Ports and taps

A figure often ends in terminals rather than in a load. There are four, each
drawing only the terminal mark: its art marks the node, so no junction dot is
drawn over it.

| type | pins | drawn as |
|---|---|---|
| `port` | 2 | two filled dots |
| `gport` | 2 | two grey rings, and the wires out to them grey too |
| `tap` | 1 | one filled dot, labelled |
| `gtap` | 1 | one grey ring |

A port is placed like any two-pin part. **A tap is placed at a single point**,
not a segment; draw a wire to it and it sits on the wire's end:

```python step
divider = [
    ('V',     'V1', ('in', '0'),  r'V_s'),
    ('R',     'R1', ('in', 'out'), r'R_1'),
    ('R',     'R2', ('out', '0'), r'R_2'),
    ('gport', 'P1', ('out', '0'), None),
    ('tap',   'T1', ('in',),      r'a'),
]
divider_at = {
    'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'R2': '(3,0)-(3,3)',
    'W_bot': '(0,3)-(3,3)',
    'W_out': '(3,0)-(6,0)', 'W_ret': '(3,3)-(6,3)', 'P1': '(6,0)-(6,3)',
    'W_tap': '(0,0)-(0,-1.5)', 'T1': '(0,-1.5)',
}
draw(divider, divider_at, "divider.svg",
     label_sides={'V1': 'left', 'T1': 'right', 'R2': 'left'},
     annotations=[Voltage('P1', r'v_o', side='right', span='ends')])
```

The `gport` is held back from the circuit, so the wires out to it are grey — as
far as the first junction and no further. A `gtap` greys only its ring.

*More:* [components.md](components.md#terminals).

## 13. Network boxes

A network the figure does not draw — "the rest of the circuit", an unknown
two-port — is a labelled rectangle, a `Box`. It joins no nets, so like a wire it
is written only in the placement. Each side you give is one port: the segment
between its two terminals.

```python step
from circuit_diagram import Box

source_and_load = [
    ('V', 'V1', ('a', 'b'), r'V_s'),
    ('R', 'RL', ('c', 'd'), r'R_L'),
]
draw(source_and_load, {
    'V1': '(0,0)-(0,3)', 'W_t': '(0,0)-(3,0)', 'W_b': '(0,3)-(3,3)',
    'N': Box(left='(3,0)-(3,3)', right='(5,0)-(5,3)', label='N'),
    'W_t2': '(5,0)-(8,0)', 'RL': '(8,0)-(8,3)', 'W_b2': '(5,3)-(8,3)',
}, "two_port.svg", label_sides={'V1': 'left'})
```

A figure with a box has to be placed in full, since nothing in the netlist says
where the box goes.

*More:* [input.md](input.md#network-boxes) and
[api.md](api.md#box).

## 14. Size and background

The figure itself is fixed; only the output is adjustable, through
`figure.svg(...)`:

- **`scale`** — SVG units per grid unit, which sets the pixel size (default 54);
- **`background`** — the page colour; `None` makes it transparent.

```python step
figure = Diagram(netlist, placement)
with open("rc_large.svg", "w") as f:
    f.write(figure.svg(scale=90, background=None))
```

Three settings change the drawing itself:

- **`component_scale`** — how dense the grid is against the symbols: `2` halves
  every coordinate, so the wires shorten and every symbol keeps its size
  ([input.md](input.md#component_scale-the-same-placement-drawn-denser)).
- **`text`** — a `TextStyle` for the whole figure: `size`, `font`, `color`,
  `italic`.
- **`label_styles`** — a `TextStyle` per component name, laid over `text`.

```python step
from circuit_diagram import TextStyle

draw(netlist, placement, "rc_styled.svg", component_scale=1.5,
     label_sides={'V1': 'left'},
     text=TextStyle(font='cm'),
     label_styles={'R1': TextStyle(color='#c00000')})
```

Nothing else is a setting — colours, stroke widths and symbol proportions are
fixed art.

*More:* [settings.md](settings.md) — every setting, with pictures.

## 15. Diagonals

**Automatic placement is always orthogonal.** Every layout it works out uses
horizontal and vertical segments only, on a grid of 3 — whatever the circuit.
It never produces a diagonal, so do not expect a diamond-shaped bridge or a
slanted component from a netlist alone. If you want a diagonal, you place it
yourself.

A component or wire can run at 45°. A diagonal spans **one grid cell each way**,
so it is √2 times longer than a straight edge, while the symbol stays exactly the
same size:

```python step
triangle = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,3)',      # diagonal: one cell right, one cell down
    'C1': '(3,3)-(0,3)',
    'G1': '(0,3)',
}

draw(netlist, triangle, "rc_diagonal.svg",
     label_sides={'V1': 'left', 'C1': 'below'})
```

**A diagonal is only kept when you place every component.** In a partial
placement (step 6) a pin is read as a relation — upright or flat — and the
layout is worked out orthogonally around it, so a diagonal you pin comes back
straight:

```python step
partial = Diagram(netlist, {'R1': '(0,0)-(3,3)'})
r1 = partial.placements['R1']
print(r1.start, r1.end)              # upright now, not diagonal
```

So for a diagonal drawing, give the whole placement, as in `triangle` above.

Two things behave differently on a diagonal:

- **Voltage annotations** only know upright and flat. A 45° component counts
  as upright, so use `side="left"` or `"right"`, and expect the marks to sit
  beside it horizontally rather than square to the slant.
- **The `+`/`−` inside a source** stay upright, but they sit along the slant,
  so a diagonal source reads less cleanly than an upright or a flat one.

*More:* [art.md](art.md#diagonal-components).

## 16. Errors

Mistakes in the input are raised when the figure is built, each with a message
naming what is wrong:

```python step
from circuit_diagram import NetlistError, PlacementError

try:
    Diagram([('R', 'R1', ('a', 'b'))])            # a row missing its label
except NetlistError as error:
    print(error)

try:
    Diagram(netlist, dict(placement, R1='(0,0)-(0.5,0)'))   # too short
except PlacementError as error:
    print(error)
```

| error | means |
|---|---|
| `NetlistError` | a malformed netlist row |
| `PlacementError` | a malformed or too-short segment |
| `ValidationError` | the drawing disagrees with the netlist |
| `PlanarityError` | the circuit cannot be laid out without wires crossing |
| `LayoutError` | the components you placed cannot all be kept as given |
| `RoutingError` | every component placed, but a wire has no clean route — add it yourself |
| `SchematicError` | a schematic file that cannot be read |

All are `ValueError` subclasses. A mistake in a label or an annotation shows when
the figure is drawn, not when it is built. What to do about each:
[When something goes wrong](troubleshooting.md).

*More:* [api.md](api.md#errors).

---

## Where next

You now know everything needed for everyday use. Worth reading in full when you
need them:

- [input.md](input.md) — the exact input format
- [components.md](components.md) — every component type
- [annotations.md](annotations.md) — labels, the five annotations, text styles
- [api.md](api.md) — the complete API

And to see a whole circuit taken through all of this, run the examples in
`examples/`: the Wheatstone bridge notebook for an overview, then one notebook
per area with every argument shown side by side —
`netlist_and_components.ipynb`, `annotations.ipynb`, `placement.ipynb` and
`draw_and_diagram.ipynb`. The gallery (`python figures/build.py`, then
`out/index.html`) shows every feature, and the book's own figures redrawn.
Everything else is listed in the [documentation index](index.md).
