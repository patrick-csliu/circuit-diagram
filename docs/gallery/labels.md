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
     label_sides={'R2': 'left'})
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

## Mesh currents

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
marks = [Mesh((1.6, 1.6), 'i_1'), Mesh((4.8, 1.6), 'i_2')]
draw(netlist, placement, "meshes.svg", annotations=marks,
     label_sides={'V1': 'left'})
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
    Note('a', at='R1.p', side='above'),
    Note('b', at='R1.n', side='above'),
]
draw(netlist, path="notes.svg", annotations=marks)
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
draw(netlist, path="sides.svg", label_sides=sides)
```

## Colour and font

```python draw
from circuit_diagram import TextStyle, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
]
draw(netlist, path="style.svg", text=TextStyle(font='cm'),
     label_styles={'R2': TextStyle(color='crimson')})
```
