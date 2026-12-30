# Sources and boxes

## Dependent sources

Capital `V` and `I` are independent sources, drawn round. Small `v` and `i` are
dependent ones, drawn as diamonds.

```python draw
from circuit_diagram import Voltage, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
    ('v', 'E1', ('c', '0'), '2V_x'),
    ('R', 'R3', ('b', 'c'), 'R_3'),
]
draw(netlist, path="dependent.svg", annotations=[Voltage('R2', 'V_x')])
```

## Transistor model

```python draw
from circuit_diagram import Voltage, draw

netlist = [
    ('port', 'P1', ('b', 'e'), None),
    ('R',    'R1', ('b', 'e'), r'r_\pi'),
    ('i',    'I1', ('e', 'c'), 'g_m v'),
    ('R',    'R2', ('c', 'e'), 'r_o'),
    ('port', 'P2', ('c', 'e'), None),
]
placement = {
    'P1': '(0,0)-(0,3)',
    'R1': '(2,0)-(2,3)',
    'I1': '(5,3)-(5,0)',
    'R2': '(7,0)-(7,3)',
    'P2': '(9,0)-(9,3)',
}
draw(netlist, placement, "transistor.svg",
     annotations=[Voltage('P1', 'v', side='left', span='ends')])
```

## Blocks

A `square` has its label inside.

```python draw
from circuit_diagram import draw

netlist = [
    ('tap',    'T1', ('in',),       'x'),
    ('square', 'B1', ('in', 'mid'), 'H'),
    ('amp',    'A1', ('mid', 'out'), 'K'),
    ('tap',    'T2', ('out',),      'y'),
]
placement = {
    'T1': '(0,0)',
    'B1': '(0,0)-(2,0)',
    'A1': '(2,0)-(4,0)',
    'T2': '(4,0)',
}
draw(netlist, placement, "blocks.svg", labels={'T1': 'left'})
```

## A box with a cross

`xbox` is a box with a cross and its label beside it, as a Josephson junction is
drawn.

```python draw
from circuit_diagram import draw

netlist = [
    ('I',    'I1', ('a', '0'), 'I_b'),
    ('xbox', 'J1', ('a', '0'), 'J'),
    ('C',    'C1', ('a', '0'), 'C'),
    ('R',    'R1', ('a', '0'), 'R'),
]
draw(netlist, path="junction.svg")
```

## A network box

A `Box` stands for a circuit you do not draw. It is only in the placement: give
the two ends of each side that has wires.

```python draw
from circuit_diagram import Box, draw

netlist = [
    ('V', 'V1', ('a', 'b'), 'V_s'),
    ('R', 'R1', ('a', 'c'), 'R_s'),
    ('R', 'R2', ('d', 'e'), 'R_L'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,0)',
    'W1': '(0,3)-(3,3)',
    'N':  Box(left='(3,0)-(3,3)', right='(5,0)-(5,3)', label='N'),
    'W2': '(5,0)-(7,0)',
    'R2': '(7,0)-(7,3)',
    'W3': '(5,3)-(7,3)',
}
draw(netlist, placement, "box.svg", labels={'V1': 'left'})
```

With wires on one side only, `depth` says how wide it is. `fill` is its colour, and a
label in brackets has several lines.

```python draw
from circuit_diagram import Box, draw

netlist = [
    ('V', 'V1', ('a', 'b'), 'V_s'),
    ('R', 'R1', ('a', 'c'), 'R_s'),
]
placement = {
    'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'W1': '(0,3)-(3,3)',
    'N': Box(left='(3,0)-(3,3)', depth=3, fill='#d9dee3',
             label=(r'\mathrm{linear}', r'\mathrm{circuit}')),
}
draw(netlist, placement, "one-port.svg", labels={'V1': 'left'})
```
