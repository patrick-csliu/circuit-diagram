# Labels and Marks

[← documentation index](index.md)

A part's label comes from its netlist row. Marks are what you add about the
circuit, given as `annotations=[...]`:

<!-- concept: marks -->

```python
from circuit_diagram import Current, Mesh, Note, Voltage, draw

draw(netlist, path="marked.svg", annotations=[
    Voltage('R1', 'v'),             # across R1
    Current('R1', 'i'),             # through R1
    Mesh((1.5, 1.5), 'i_1'),        # a loop round this point
    Note('a', at='R1.p'),           # a word at the first end of R1
])
```

A mark names a part, so it follows the part when you move it.

## Where a label sits

A label is on the right of an upright part and above a flat one. `label_sides`
moves it to another side, and `label_offsets` by hand:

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
label_sides={'V1': 'left', 'R2': 'left'}
label_sides={'R1': 'below'}
label_offsets={'R2': (0, -0.8)}
```

- An upright part takes `'left'` or `'right'`, a flat one `'above'` or `'below'`.
- An offset is `(x, y)` in grid units; `y` runs down.
- **A label moves by itself** a little way when it would land on something. If
  nowhere is clear it stays, and a warning says what it covers.
- A long label never moves the parts.

## Voltage

The `+` goes at the part's first node:

<!-- concept: voltage -->

| | |
|---|---|
| `side` | `'left'` or `'right'` of an upright part, `'above'` or `'below'` a flat one |
| `plus='n'` | the `+` at the second node |
| `span='ends'` | the `+` and `−` at the ends of the wire, not beside the symbol |
| `offset` | how far from the part, in grid units |

Put it on the side away from the part's own label. A voltage on a `port` is drawn
between its two dots.

## Current

The arrow runs from the first node to the second:

<!-- concept: current -->

A current source already has an arrow, so there the mark follows it.

| | |
|---|---|
| `toward='p'` | point at the first node |
| `at` | on a wire, `1`, `2` or `3`: near its left or upper end, its middle, or its other end. On a part, `'p'` or `'n'`: which of its two wires |
| `side` | the side its label is on |

`Current('W1', 'i')` marks a wire by its name in the placement.

## Mesh loops and notes

Both go at a point. `figure.show(grid=True)` shows the numbers.

| | |
|---|---|
| `Mesh((1.5, 1.5), 'i_1')` | a loop round that point, clockwise |
| `Mesh(..., direction='ccw')` | the other way |
| `Mesh(..., radius=0.4)` | a smaller loop |
| `Note('a', at='R1.p')` | a word at a part's end |
| `Note('a', at=(3, 0), side='above')` | a word above a point |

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
draw(netlist, path="coils.svg", label_sides={'V1': 'left'})
```

```python compare
Coupling('M1', dots=('p', 'p'))
Coupling('M1', dots=('p', 'n'))
Coupling('M1', mark='arrows')
Coupling('M1', mark='core')
```

## Font, size and colour

`TextStyle` sets how text looks: everywhere with `text=`, or for one part with
`label_styles=`:

```python
from circuit_diagram import TextStyle, draw

draw(netlist, path="styled.svg",
     text=TextStyle(font='cm', size=0.5),
     label_styles={'R1': TextStyle(color='red')})
```

| | |
|---|---|
| `font` | `'stix'`, `'stixsans'`, `'cm'`, `'dejavusans'` or `'dejavuserif'` |
| `size` | the height of the letters in grid units, `0.43` if left out |
| `color` | `'red'`, `'#257eb8'` |
| `italic=False` | variables upright |

A mark takes one too: `Voltage('R1', 'v', style=TextStyle(color='red'))`.
