# Placing parts

To choose where parts go, add a **placement**: each name with its start and end
point. `y` counts downward. A name that is not in the netlist is a wire.

## With coordinates

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('in', '0'),   'V_s'),
    ('R', 'R1', ('in', 'out'), 'R'),
    ('C', 'C1', ('out', '0'),  'C'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,0)',
    'C1': '(3,0)-(3,3)',
    'W1': '(0,3)-(3,3)',        # a wire
}
draw(netlist, placement, "coordinates.svg")
```

## On a grid

`grid=True` puts numbers behind the figure, to read positions from.

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('in', '0'),   'V_s'),
    ('R', 'R1', ('in', 'out'), 'R'),
    ('C', 'C1', ('out', '0'),  'C'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,0)',
    'C1': '(3,0)-(3,3)',
    'W1': '(0,3)-(3,3)',
}
draw(netlist, placement, "grid.svg", grid=True)
```

## The layout, with every name

`sketch` shows the pins, wires and nets by name, for working on a placement.

```python draw
from circuit_diagram import Diagram

netlist = [
    ('V', 'V1', ('in', '0'),   'V_s'),
    ('R', 'R1', ('in', 'out'), 'R'),
    ('C', 'C1', ('out', '0'),  'C'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,0)',
    'C1': '(3,0)-(3,3)',
    'W1': '(0,3)-(3,3)',
}
Diagram(netlist, placement).sketch("layout.svg")
```

## With pin names

`R1.n` is where `R1` ends, and `(4,R1.n)` is a point level with it. Move `V1` and
the rest follows.

```python draw
from circuit_diagram import draw

netlist = [
    ('V',   'V1', ('in', '0'),   'V_s'),
    ('R',   'R1', ('in', 'out'), 'R'),
    ('C',   'C1', ('out', '0'),  'C'),
    ('gnd', 'G1', ('0',),        None),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': 'V1.p-(4,V1.p)',      # from V1's top, across to x = 4
    'C1': 'R1.n-(R1.n,V1.n)',   # from R1's end, down level with V1's bottom
    'W1': 'V1.n-C1.n',
    'G1': 'C1.n',
}
draw(netlist, placement, "pin-names.svg")
```

## Wheatstone bridge

A slanted segment draws a slanted part.

```python draw
from circuit_diagram import draw

netlist = [
    ('R', 'R1', ('top', 'left'),   'R_1'),
    ('R', 'R2', ('top', 'right'),  'R_2'),
    ('R', 'R3', ('left', 'bot'),   'R_3'),
    ('R', 'R4', ('right', 'bot'),  'R_4'),
    ('R', 'R5', ('left', 'right'), 'R_5'),
]
placement = {
    'R1': '(1.5,0)-(0,1.5)',
    'R2': '(1.5,0)-(3,1.5)',
    'R3': '(0,1.5)-(1.5,3)',
    'R4': '(3,1.5)-(1.5,3)',
    'R5': '(0,1.5)-(3,1.5)',
}
sides = {'R1': 'left', 'R3': 'left'}
draw(netlist, placement, "diamond.svg", labels=sides)
```

## Laid out around two parts

`arrange` says how the two upper resistors stand. The rest is laid out around them.

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('a', 'c'), 'R_2'),
    ('R', 'R3', ('b', '0'), 'R_3'),
    ('R', 'R4', ('c', '0'), 'R_4'),
    ('R', 'R5', ('b', 'c'), 'R_5'),
]
arrange = {'R1': '(3,0)-(3,3)', 'R2': '(6,0)-(6,3)'}
draw(netlist, path="arranged.svg", arrange=arrange)
```

## Wires that cross

`crossing='bump'` carries one wire over the other; `'gap'` breaks it.

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_1'),
    ('V', 'V2', ('b', '0'), 'V_2'),
    ('R', 'R1', ('a', '0'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
]
placement = {
    'V1': '(0,3)-(0,6)', 'V2': '(3,3)-(3,6)',
    'R2': '(6,3)-(6,6)', 'R1': '(9,3)-(9,6)',
    'W1': '(0,3)-(0,1)', 'W2': '(0,1)-(6,1)', 'W3': '(6,1)-(6,2)',
    'W4': '(6,2)-(9,2)', 'W5': '(9,2)-(9,3)',
    'W6': '(3,3)-(3,0)', 'W7': '(3,0)-(7.5,0)', 'W8': '(7.5,0)-(7.5,3)',
    'W9': '(7.5,3)-(6,3)', 'W10': '(0,6)-(9,6)',
}
draw(netlist, placement, "crossing.svg", crossing='bump')
```

## A tighter figure

`component_scale` shortens the wires and leaves the symbols alone. More:
[Figure settings](../settings.md).

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
    ('R', 'R3', ('b', 'c'), 'R_3'),
    ('R', 'R4', ('c', '0'), 'R_4'),
    ('R', 'R5', ('c', 'd'), 'R_5'),
    ('R', 'R6', ('d', '0'), 'R_6'),
]
draw(netlist, path="tight.svg", component_scale=1.4)
```
