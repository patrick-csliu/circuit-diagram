# Labels and marks

Every option, drawn side by side: [Annotations](../annotations.md).

## Values with units

Labels are LaTeX. Start the string with `r` when it has a backslash. Several
lines go in brackets.

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), r'12\,\mathrm{V}'),
    ('R', 'R1', ('a', 'b'), r'2\,\mathrm{k\Omega}'),
    ('R', 'R2', ('b', '0'), ('R_2', r'4\,\mathrm{k\Omega}')),
]
draw(netlist, path="values.svg")
```

## Voltages

```python draw
from circuit_diagram import Voltage, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
]
marks = [
    Voltage('R1', 'v_1', side='below'),
    Voltage('R2', 'v_2', side='right'),
]
draw(netlist, path="voltages.svg", annotations=marks,
     labels={'R2': 'left'})
```

## Voltages the other way

`plus='n'` puts the `+` at the second pin. `distance` moves the signs away from the
part.

```python draw
from circuit_diagram import Voltage, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
]
marks = [
    Voltage('R1', 'v_1', plus='n'),
    Voltage('R2', 'v_2', side='right', distance=1.2),
]
draw(netlist, path="reversed.svg", annotations=marks)
```

## Currents

An arrow goes on a component's lead, or on a wire.

```python draw
from circuit_diagram import Current, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
    ('R', 'R3', ('b', '0'), 'R_3'),
]
marks = [Current('R1', 'i_1'), Current('R2', 'i_2'), Current('R3', 'i_3')]
draw(netlist, path="currents.svg", annotations=marks)
```

## Currents at a node

Name a wire to put an arrow on it. `spot` is the place along it, `1`, `2` or `3`, and
`toward` the end it points at.

```python draw
from circuit_diagram import Current, draw

netlist = [
    ('I', 'I1', ('a', '0'), 'I_s'),
    ('R', 'R1', ('a', '0'), 'R_1'),
    ('R', 'R2', ('a', '0'), 'R_2'),
]
placement = {
    'I1': '(0,0)-(0,3)', 'R1': '(4,0)-(4,3)', 'R2': '(8,0)-(8,3)',
    'in':  '(0,0)-(4,0)',
    'out': '(4,0)-(8,0)',
}
marks = [
    Current('in', 'i', spot=2),
    Current('out', 'i_2', spot=3, side='above'),
    Current('R1', 'i_1', toward='p'),
]
draw(netlist, placement, "node.svg", annotations=marks,
     labels={'I1': 'left'})
```

## Mesh currents

`direction='ccw'` turns one the other way, and `radius` sets its size.

```python draw
from circuit_diagram import Mesh, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_1'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
    ('R', 'R3', ('b', 'c'), 'R_3'),
    ('V', 'V2', ('c', '0'), 'V_2'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,0)',
    'R2': '(3,0)-(3,3)',
    'R3': '(3,0)-(6,0)',
    'V2': '(6,0)-(6,3)',
    'W1': '(0,3)-(6,3)',
}
marks = [Mesh((1.6, 1.6), 'i_1'), 
         Mesh((4.8, 1.6), 'i_2', direction='ccw', radius=0.5)]
draw(netlist, placement, "meshes.svg", annotations=marks,
     labels={'V1': 'left'})
```

## Named nodes

```python draw
from circuit_diagram import Note, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
]
marks = [
    Note('R1.p', 'a', side='above'),
    Note('R1.n', 'b', side='above'),
]
draw(netlist, path="notes.svg", annotations=marks)
```

## Words in the figure

A `Note` goes at any point. Left alone, it is centred on it; `side` puts it beside
the point.

```python draw
from circuit_diagram import Note, draw

netlist = [
    ('V', 'V1', ('a', '0'), None),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), None),
]
placement = {
    'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'R2': '(3,0)-(3,3)',
}
marks = [
    Note((1.5, 1.5), r'\mathrm{loop\ 1}'),
    Note('V1.p', r'\mathrm{in}', side='left'),
    Note('R2.p', r'\mathrm{out}', side='right'),
]
draw(netlist, placement, "words.svg", annotations=marks)
```

## Moving a label

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('C', 'C1', ('b', '0'), 'C_1'),
]
sides = {'V1': 'left', 'R1': 'below', 'C1': 'right'}
draw(netlist, path="sides.svg", labels=sides)
```

## Moving it by hand

`offset` moves any label, of a part or of a mark, to the right and down.

```python draw
from circuit_diagram import Current, Label, TextStyle, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('C', 'C1', ('b', '0'), 'C_1'),
]
marks = [Current('R1', 'i', offset=(0.4, 0),
                 style=TextStyle(color='crimson'))]
draw(netlist, path="offset.svg", annotations=marks,
     labels={'R1': Label('above', offset=(-0.6, 0))})
```

## Black for print

```python draw
from circuit_diagram import Voltage, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R'),
    ('L', 'L1', ('b', 'c'), 'L'),
    ('C', 'C1', ('c', '0'), 'C'),
]
draw(netlist, path="black.svg", look='black',
     annotations=[Voltage('C1', 'v_C')])
```

## For a dark page

```python draw
from circuit_diagram import Voltage, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R'),
    ('L', 'L1', ('b', 'c'), 'L'),
    ('C', 'C1', ('c', '0'), 'C'),
]
draw(netlist, path="dark.svg", look='dark',
     annotations=[Voltage('C1', 'v_C')])
```

## Colour and font

```python draw
from circuit_diagram import Label, TextStyle, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
]
draw(netlist, path="style.svg", text=TextStyle(font='cm'),
     labels={'R2': Label(style=TextStyle(color='crimson'))})
```
