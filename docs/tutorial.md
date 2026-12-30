# Tutorial

[← documentation index](index.md)

From nothing to a finished figure, in one go. Every piece of code follows on from
the one before.

## 1. Install

```bash
pip install circuit-diagram
```

## 2. Draw a circuit

Write one row for each part: what it is, its name, the nodes it joins, and its
label.

```python step
from circuit_diagram import draw

netlist = [
    ('V',   'V1', ('a', '0'), 'V_1'),
    ('R',   'R1', ('a', 'b'), 'R_1'),
    ('C',   'C1', ('b', '0'), 'C_1'),
    ('gnd', 'G1', ('0',),     None),
]
draw(netlist, path="first.svg")
```

`V1` and `R1` both have the node `a`, so they are connected. That is all it takes:
where everything goes was worked out for you.

*More: [The netlist](netlist.md), [Components](components.md)*

## 3. See it, or save it

| write | what happens |
|---|---|
| `draw(netlist)` at the end of a notebook cell | shown under the cell |
| `draw(netlist).show()` | shown in your browser, from a script |
| `draw(netlist, path="first.svg")` | saved; `.pdf` and `.png` work too |

## 4. Give the parts values

Labels are LaTeX. A label of two lines goes in brackets:

```python step
netlist = [
    ('V',   'V1', ('a', '0'), r'10\,\mathrm{V}'),
    ('R',   'R1', ('a', 'b'), ('R_1', r'1\,\mathrm{k\Omega}')),
    ('C',   'C1', ('b', '0'), r'100\,\mathrm{nF}'),
    ('gnd', 'G1', ('0',),     None),
]
draw(netlist, path="values.svg")
```

*More: [Labels](netlist.md#labels)*

## 5. Say where a part goes

To have the source on the right, say so. The rest is worked out around it:

```python step
draw(netlist, arrange={'V1': 'right'}, path="right.svg")
```

Or draw it first, and then move the part that is not where you want it:

```python step
figure = draw(netlist)
figure.move({'C1': '(6,0)-(6,3)'})
figure.save("moved.svg")
```

Two points say where a part goes: section 6 shows how. The wires are found again.

*More: [Letting it lay out](layout.md)*

## 6. Place everything

For a figure exactly your way, give each part two points. `x` runs to the right
and `y` runs down:

<!-- concept: coordinates -->

```python step
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,0)',
    'C1': '(3,0)-(3,3)',
    'G1': '(0,3)',              # a ground goes at one point
}
draw(netlist, placement, "placed.svg", labels={'V1': 'left'})
```

*More: [Placing parts](placement.md)*

## 7. Mark a voltage and a current

```python step
from circuit_diagram import Current, Voltage

draw(netlist, placement, "marked.svg",
     labels={'V1': 'left'},
     annotations=[
         Voltage('C1', 'v_C', side='left'),
         Current('R1', 'i', side='below'),
     ])
```

*More: [Labels and marks](annotations.md)*

## 8. Keep it

Save the circuit and its placement in a file, to draw again or change later:

```python step
from circuit_diagram import draw_schematic

draw(netlist, placement, schematic_path="filter.json")
draw_schematic("filter.json", "again.svg")
```

*More: [Saving and loading](schematic.md)*

## Where next

- Find a circuit like yours in the [Gallery](gallery/index.md) and copy it.
- Need a lamp or a meter? [Make your own part](parts.md).
- A message you do not understand? [When something goes wrong](troubleshooting.md).
