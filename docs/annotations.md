# Labels and Marks

[← documentation index](index.md)

A part's label comes from its netlist row. Marks are what you add about the
circuit, given as `annotations=[...]`:

<!-- concept: marks -->

```python
from circuit_diagram import Current, Mesh, Note, Voltage, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_1'),
    ('R', 'R1', ('a', '0'), 'R_1'),
]
draw(netlist, path="marked.svg", annotations=[
    Voltage('R1', 'v'),                     # across R1
    Current('R1', 'i'),                     # through R1
    Mesh((1.5, 1.5), 'i_1'),                # a loop round this point
    Note('R1.p', 'a', side='above'),        # a word at the first end of R1
])
```

Every mark is written the same way: first what it is on, then its label, then any
option by its name. One on a part follows the part when you move it.

## Where a label sits

A label is on the right of an upright part and above a flat one. `labels` puts it
on another side, or moves it by hand:

```python base
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_1'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
]
placement = {
    'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'R2': '(3,0)-(3,3)',
}
draw(netlist, placement, "circuit.svg")
```

```python compare
labels={'V1': 'left', 'R2': 'left'}
labels={'R1': 'below'}
labels={'R2': Label(offset=(0, -0.8))}
```

- An upright part takes `'left'` or `'right'`, a flat one `'above'` or `'below'`.
  Another side is an error. This is the same for the label of a mark.
- An offset is `(x, y)` in grid units; `y` runs down. A mark takes one too:
  `Current('R1', 'i', offset=(0, 0.2))`.
- **A label moves by itself** a little way when it would land on something. If
  nowhere is clear it stays, and a warning says what it covers.
- A long label never moves the parts.

## Voltage

The `+` goes at the part's first node:

<!-- concept: voltage -->

| | |
|---|---|
| `side` | the side it is on; if left out, the one the part's own label leaves free |
| `plus='n'` | the `+` at the second node |
| `span='ends'` | the `+` and `−` at the ends of the wire, not beside the symbol |
| `distance` | how far from the part, in grid units |

A voltage on a `port` is drawn between its two dots. That is also how to mark one
between any two nodes: put a `port` between them.

## Current

The arrow runs from the first node to the second:

<!-- concept: current -->

A current source already has an arrow, so there the mark follows it.

| | |
|---|---|
| `toward='p'` | point at the first node |
| `spot` | on a wire, `1`, `2` or `3`: near its left or upper end, its middle, or its other end. On a part, `'p'` or `'n'`: which of its two wires |
| `side` | the side its label is on; if left out, the one the part's own label leaves free |

`Current('W1', 'i')` marks a wire by its name in the placement.

In a [part of your own](parts.md) the pins may have other names. They work here
too: `Voltage('D1', 'v', plus='k')`. On a part with three or more pins, `spot`
says which: `Current('Q1', 'i_C', spot='c')`.

A pin may also be written in full, as in a placement: `plus='R1.n'` is `plus='n'`, and
for two coils `dots=('L1.p', 'L2.n')` says which dot is on which.

## Mesh loops and notes

Both go at a point. `figure.show(grid=True)` shows the numbers.

| | |
|---|---|
| `Mesh((1.5, 1.5), 'i_1')` | a loop round that point, clockwise |
| `Mesh(..., direction='ccw')` | the other way |
| `Mesh(..., radius=0.4)` | a smaller loop |
| `Note('R1.p', 'a')` | a word at a part's end |
| `Note((3, 0), 'a', side='above')` | a word above a point |

## Coupled coils and transformers

A [`K` row](components.md#coupled-coils-k) draws its own arc and label. Add a
`Coupling` for the polarity dots, saying which end of each coil has one. It is
the same for an [ideal transformer](components.md#ideal-transformer-t), a `T` row:

```python base
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'),   'V_1'),
    ('L', 'L1', ('a', '0'),   'L_1'),
    ('L', 'L2', ('b', 'c'),   'L_2'),
    ('R', 'R1', ('b', 'c'),   'R_1'),
    ('K', 'M1', ('L1', 'L2'), 'M'),
]
draw(netlist, path="coils.svg", labels={'V1': 'left'})
```

```python compare
Coupling('M1', dots=('p', 'p'))
Coupling('M1', dots=('p', 'n'))
Coupling('M1', mark='arrows')
Coupling('M1', mark='core')
```

## Font, size and colour

`TextStyle` sets how text looks: everywhere with `text=`, or for one part in
`labels`:

```python
from circuit_diagram import Label, TextStyle, draw

draw(netlist, path="styled.svg",
     text=TextStyle(font='cm', size=0.5),
     labels={'R1': Label('below', style=TextStyle(color='red'))})
```

| | |
|---|---|
| `font` | `'stix'`, `'stixsans'`, `'cm'`, `'dejavusans'` or `'dejavuserif'` |
| `size` | the height of the letters in grid units, `0.43` if left out |
| `color` | `'red'`, `'#257eb8'` |
| `italic=False` | variables upright |

A mark takes one too: `Voltage('R1', 'v', style=TextStyle(color='red'))`.
