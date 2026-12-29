# The Netlist

[← documentation index](index.md)

A netlist is a list with one row for each part. A row says what the part is, its
name, which nodes it joins, and its label.

<!-- concept: nets -->

```python
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_1'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('C', 'C1', ('b', '0'), 'C_1'),
]
draw(netlist, path="netlist.svg")
```

| in the row | | example |
|---|---|---|
| **type** | what it is: see [Components](components.md) | `'R'` |
| **name** | yours to choose; no two parts share one | `'R1'` |
| **nodes** | where its ends are connected, always in brackets | `('a', 'b')` |
| **label** | what is written beside it, or `None` | `'R_1'` |

## Nodes

**Parts that use the same node name are connected.** You never draw a wire in a
netlist.

- A node's name is any word you like. `0`, `gnd` and `GND` all mean the
  ground, one node, which is drawn along the bottom.
- **The order counts.** The first node is a source's `+`, and the end that a
  placement's first point goes to: see
  [Placing parts](placement.md#the-first-node-goes-with-the-first-point).
- A part with one pin still needs the brackets and the comma: `('0',)`.

To draw the ground symbol, add it as a part:

```python
('gnd', 'G1', ('0',), None)
```

## Labels

A label is LaTeX maths, without the `$`:

| you want | write |
|---|---|
| *R*₁ | `'R_1'` |
| 10 kΩ | `r'10\,\mathrm{k\Omega}'` |
| upright words | `r'\mathrm{load}'` |
| two lines | `('R_1', r'10\,\mathrm{k\Omega}')` |
| no label | `None` |
| Chinese | `'電阻'`, on a line of its own |

`\,` is a small space, and `\mathrm{...}` keeps units upright. Put `r` before the
quote so that Python leaves the backslashes alone. For the side, font and colour
of a label, see [Labels and marks](annotations.md).

## Several circuits in one figure

Rows that share no node make separate circuits, drawn side by side:

```python draw
from circuit_diagram import draw

draw([
    ('V', 'V1', ('a', '0'), 'V_1'),
    ('R', 'R1', ('a', '0'), 'R_1'),
    ('I', 'I2', ('c', 'd'), 'I_2'),
    ('R', 'R2', ('c', 'd'), 'R_2'),
], path="two-circuits.svg", labels={'V1': 'left', 'I2': 'left'})
```

They may still share the ground: every `gnd` symbol on one node is the same
point, and no wire is drawn between them.
