# Annotations

[← documentation index](index.md)

Everything drawn alongside the circuit. All of it is anchored to component
**names**, never to coordinates, so moving a component carries its annotations
with it.

This is the thing the previous project could not do: its labels held raw grid
positions like `('t','$R_2$',48,12,-1,0,7)`, so moving an element silently
orphaned its label.

## Component labels

A component's own label comes from the netlist's fourth slot, not from here:

```python
('R', 'R1', ('a', 'b'), r'1\,\mathrm{k\Omega}')
```

Labels are LaTeX, typeset to **outlines** rather than SVG `<text>`, so a figure
renders identically wherever it is opened with no font dependency.

### Roman units, italic variables

Set units upright with `\mathrm` and leave variables sloped. That is what the
book does — `k\Omega` and `mA` upright, the *V* of `2V_x` sloped — and it is the
standard convention:

```python
r'1\,\mathrm{k\Omega}'     # correct
r'1\,k\Omega'              # k and Omega come out italic
```

### Where a label sits

By default a label goes beside a vertical component and above a horizontal one.
Override per component with `label_sides`:

```python
label_sides = {'R3': 'below', 'I1': 'left'}
```

Sides are `left`, `right`, `above`, `below`, in figure coordinates. Labels never
rotate with their component — the book always sets them upright.

The page grows to contain labels, so a long one will not be clipped.

## Voltage across a component

```python
from circuit_diagram.annotate import Voltage

annotations = [
    Voltage('R1', 'V_x', side='left'),
    Voltage('R2', 'V_o', side='right'),
]
```

Draws `+` and `−` marks either side of the component with the label between them.

**The `+` goes at the component's first pin.** That is the reference direction
the netlist already fixed, so the marks cannot contradict the topology — reverse
the component in `place` and the `+` follows.

`left`/`right` require a vertical component and `above`/`below` a horizontal one;
the mismatch is an error rather than a silently odd drawing.

## Not yet implemented

Branch current arrows, mesh-current loop arrows, circled node numbers, open
`a`/`b` terminals, boxes with captions, overlay highlight paths, grayed-out
inactive wires, and brace grouping.

**Mesh arrows are the awkward case:** they attach to a *face*, not a node, so
they will be specified as an ordered list of the nodes bounding the loop rather
than by naming a single component.

## Measured, and not

Label size is measured — digits run 15–17 px against a 42 px body in test13, so
a cap height near 0.38 and an em of `0.545`.

The polarity mark offsets (`0.83` along the axis, `0.52` across) are **read off
test13 rather than measured carefully**, and the clearance between a symbol and
its label (`0.28`) is a workable default, not a measurement — the book varies it
a lot, putting labels wherever they fit. Override per figure when it matters.
