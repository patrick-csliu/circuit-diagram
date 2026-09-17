# Tutorial

[← documentation index](index.md)

The documentation has many pages. This one is the path through them: it starts
with the least code that draws a diagram and adds one idea at a time. Each step
ends with where to read more, so you only open another page when you need what
it covers.

Every snippet runs, in order, in one Python session.

---

## 1. Install

From the project folder:

```bash
pip install .
```

That brings in everything needed to draw. *More:* [development.md](development.md#installing-for-development)
for the extras used by the tests and the notebook example.

## 2. Your first diagram

A circuit is a **netlist**: one row per component. This is an RC low-pass — a
source, a resistor and a capacitor — and nothing else:

```python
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

## 3. Components and pin order

The **first node is the `+` terminal** — or, for a component without polarity,
its reference end. `('V', 'V1', ('in', '0'), …)` puts the source's `+` on `in`.
Swap the nodes and the source is drawn the other way up.

The type names: `R` `L` `C` `Cpol` for passives; `V` `I` for independent
sources (drawn as circles) and `v` `i` for dependent ones (diamonds); `square`
and `xbox` for blocks; `amp`, `switch`, `port`, and `gnd` with a single node.

*More:* [components.md](components.md) — every type, its pins, and what each pin
means.

## 4. Labels

Labels are LaTeX. Set units in `\mathrm{}` so they stay upright, the way a
textbook prints them:

```python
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

*More:* [annotations.md](annotations.md#component-labels).

## 5. Placing it yourself

To decide where things go, add a **placement**: each component name mapped to a
segment between two points.

```python
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,0)',
    'C1': '(3,0)-(3,3)',
    'W1': '(0,3)-(3,3)',      # a wire
    'G1': '(0,3)-(0,3.8)',    # the ground stub, hanging down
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

*More:* [input.md](input.md#2-place).

## 6. Placing only some

You can also place just the components you care about. The rest are fitted
around them:

```python
draw(netlist, {'C1': '(3,0)-(3,3)'}, "rc_pinned.svg")
```

A partial placement is read as **relations** — which way a component runs, and
what sits above and beside what — not as exact coordinates, so a pinned component
keeps its arrangement but may move. Here `C1` stays upright between `out` and
ground, but it is not kept at `x = 3`.

If you place **every** component but leave out the wires, the coordinates are
kept exactly and only the wires are added:

```python
from circuit_diagram import Diagram

figure = Diagram(netlist, {
    'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)',
    'C1': '(3,0)-(3,3)', 'G1': '(0,3)-(0,3.8)',
})
print(sorted(figure.placements))     # a wire has been added along the bottom
```

*More:* [placement.md](placement.md) — how geometry is worked out in each case.

## 7. When a drawing is wrong

A placement can disagree with its netlist — a wire in the wrong place joins nets
that should stay apart. That is caught, not drawn:

```python
wrong = dict(placement, W2='(3,0)-(3,3)')    # a wire straight across C1

figure = Diagram(netlist, wrong)
for issue in figure.problems():
    print(issue.kind, "-", issue.message)
```

`problems()` lists everything and never raises. Drawing checks too: `draw` and
`figure.svg()` raise `ValidationError` on a mismatch, and `figure.svg(validate=False)`
draws anyway.

To find the mistake, draw the **placement diagram** — every segment named, the
grid visible, the problems written underneath:

```python
figure.sketch("rc_wrong_placement.svg")
```

*More:* [validation.md](validation.md) — what each issue means and how to fix it.

## 8. Keeping a figure

A worked-out layout can be saved and drawn again later, instead of recomputed.
The file is a **schematic**: the circuit and its geometry together, as JSON.

```python
from circuit_diagram import draw_schematic

draw(netlist, path="rc.svg", schematic_path="rc.schematic.json")   # both at once

draw_schematic("rc.schematic.json", "rc_again.svg")                  # later
draw_schematic("rc.schematic.json", "rc_layout.svg", sketch=True)    # its placement
```

The schematic's `placement` is the same kind of dictionary you wrote in step 5,
so you can open the file, move a component and redraw. Anywhere a placement is
accepted, a schematic file can be given instead.

*More:* [schematic.md](schematic.md).

## 9. The `Diagram` class

`draw` is a shortcut for `Diagram`. Use the class when you want to look at a
figure before writing it:

```python
figure = Diagram(netlist, placement, title="RC low-pass")

print("worked out:", figure.auto)
print("problems:", figure.problems() or "none")
print("nets:", list(figure.circuit.nets))

figure.save("rc_diagram.svg")
figure.sketch("rc_diagram_placement.svg")
figure.save_schematic("rc_diagram.schematic.json")
```

*More:* [api.md](api.md#diagram) — every attribute and method.

## 10. Label sides

A label sits beside its component: on the right of an upright one, above a flat
one. Move it with `label_sides`, mapping a component name to `"left"`,
`"right"`, `"above"` or `"below"`:

```python
draw(netlist, placement, "rc_sides.svg",
     label_sides={'V1': 'left', 'C1': 'right'})
```

A `square` block is the exception: it writes its label *inside* the box,
shrinking the text to fit, so it has no side.

*More:* [api.md](api.md#diagram), and [art.md](art.md#text-inside-a-box) for
text in boxes.

## 11. Annotations

Labels name components. **Annotations** say something *about* them — drawn
alongside the circuit rather than being part of it. The one available today is
the voltage across a component: a `+` and a `−` at its two ends, and a label
between them.

```python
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

**The `+` always goes at the component's first pin** — the first node in its
netlist row. So the polarity comes from the netlist and can never contradict it:
`C1` is `('out', '0')`, so `+` is at the `out` end. To mark the voltage the other
way round, list the component's nodes the other way round.

Annotations can be given to `draw`, to `Diagram`, and are saved in schematic
files along with everything else. Pass as many as you like in the list.

*More:* [annotations.md](annotations.md).

## 12. Size and background

The figure itself is fixed; only the output is adjustable. `scale` sets the
pixel size, and `background=None` makes the page transparent:

```python
figure = Diagram(netlist, placement)
with open("rc_large.svg", "w") as f:
    f.write(figure.svg(scale=90, background=None))
```

Nothing else is a setting — colours, stroke widths and symbol proportions are
fixed art.

*More:* [api.md](api.md#what-you-can-and-cannot-set).

## 13. Diagonals

**Automatic placement is always orthogonal.** Every layout it works out uses
horizontal and vertical segments only, on a grid of 3 — whatever the circuit.
It never produces a diagonal, so do not expect a diamond-shaped bridge or a
slanted component from a netlist alone. If you want a diagonal, you place it
yourself.

A component or wire can run at 45°. A diagonal spans **one grid cell each way**,
so it is √2 times longer than a straight edge, while the symbol stays exactly the
same size:

```python
triangle = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,3)',      # diagonal: one cell right, one cell down
    'C1': '(3,3)-(0,3)',
    'G1': '(0,3)-(0,3.8)',
}

draw(netlist, triangle, "rc_diagonal.svg")
```

**A diagonal is only kept when you place every component.** In a partial
placement (step 6) a pin is read as a relation — upright or flat — and the
layout is worked out orthogonally around it, so a diagonal you pin comes back
straight:

```python
partial = Diagram(netlist, {'R1': '(0,0)-(3,3)'})
print(partial.placements['R1'])      # upright now, not diagonal
```

So for a diagonal drawing, give the whole placement, as in `triangle` above.

Two things behave differently on a diagonal:

- **Voltage annotations** only know upright and flat. A 45° component counts
  as upright, so use `side="left"` or `"right"`, and expect the marks to sit
  beside it horizontally rather than square to the slant.
- **The `+`/`−` inside a source** turn with it, so on a 45° source they read as
  `×` and `/`. A diagonal source is best avoided.

*More:* [art.md](art.md#diagonal-components).

## 14. Errors

Mistakes in the input are raised when the figure is built, each with a message
naming what is wrong:

```python
from circuit_diagram import NetlistError, PlacementError

try:
    Diagram([('R', 'R1', ('a', 'b'))])            # a row missing its label
except NetlistError as error:
    print(error)

try:
    Diagram(netlist, dict(placement, R1='(0,0)-(0.5,0)'))   # shorter than a resistor
except PlacementError as error:
    print(error)
```

| error | means |
|---|---|
| `NetlistError` | a malformed netlist row |
| `PlacementError` | a malformed or too-short segment |
| `ValidationError` | the drawing disagrees with the netlist |
| `PlanarityError` | the circuit cannot be drawn without wires crossing |
| `LayoutError` | the components you placed cannot all be kept as given |
| `RoutingError` | every component placed, but a wire has no clean route — add it yourself |
| `SchematicError` | a schematic file that cannot be read |

All are `ValueError` subclasses.

*More:* [api.md](api.md#errors).

---

## Where next

You now know everything needed for everyday use. Worth reading in full when you
need them:

- [input.md](input.md) — the exact input format
- [components.md](components.md) — every component type
- [api.md](api.md) — the complete API

And to see a whole circuit taken through all of this, run the examples in
`examples/`, especially the Wheatstone bridge notebook. Everything else is
listed in the [documentation index](index.md).
