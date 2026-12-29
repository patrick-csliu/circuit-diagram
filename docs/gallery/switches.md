# Switches

## A switch in a circuit

```python draw
from circuit_diagram import draw

netlist = [
    ('V',      'V1', ('a', '0'), 'V_s'),
    ('switch', 'S1', ('a', 'b'), 't=0'),
    ('R',      'R1', ('b', 'c'), 'R'),
    ('C',      'C1', ('c', '0'), 'C'),
]
draw(netlist, path="switch.svg")
```

## Before and after `t = 0`

`switch` is open and `cswitch` is closed. Everything else stays the same.

```python draw
from circuit_diagram import draw

netlist = [
    ('V',      'V1', ('a', '0'), 'V_s'),
    ('switch', 'S1', ('a', 'b'), 't<0'),
    ('R',      'R1', ('b', 'c'), 'R'),
    ('L',      'L1', ('c', '0'), 'L'),
]
draw(netlist, path="before.svg")
```

```python draw
from circuit_diagram import draw

netlist = [
    ('V',       'V1', ('a', '0'), 'V_s'),
    ('cswitch', 'S1', ('a', 'b'), r't \geq 0'),
    ('R',       'R1', ('b', 'c'), 'R'),
    ('L',       'L1', ('c', '0'), 'L'),
]
draw(netlist, path="after.svg")
```

## Two-way switch

A third net makes it two-way: the common contact, then throw `a` and throw `b`.
It is placed by a `Switch`: `at` is its centre, and `p`, `a` and `b` are the points
its wires run to.

```python draw
from circuit_diagram import Switch, draw

netlist = [
    ('V',      'V1', ('in', '0'), 'V_s'),
    ('switch', 'S1', ('in', 'a', 'b'), 'S_1'),
    ('R',      'R1', ('a', '0'),  'R_1'),
    ('R',      'R2', ('b', '0'),  'R_2'),
]
placement = {
    'V1': '(0,0)-(0,4)',
    'S1': Switch(at='(2,0)', p='V1.p', a='R1.p', b='R2.p'),
    'R1': '(6,2)-(6,4)',
    'R2': '(4,2)-(4,4)',
    'W1': '(0,4)-(6,4)',
}
draw(netlist, placement, "two-way.svg")
```

## Thrown the other way

`to` turns the blade, and `facing` turns the whole switch.

```python draw
from circuit_diagram import Switch, draw

netlist = [
    ('V',      'V1', ('a', '0'), 'V_1'),
    ('V',      'V2', ('b', '0'), 'V_2'),
    ('switch', 'S1', ('out', 'a', 'b'), 'S_1'),
    ('R',      'R1', ('out', '0'), 'R'),
]
placement = {
    'V1': '(0,2)-(0,4)',
    'V2': '(4,2)-(4,4)',
    'S1': Switch(at='(2,1)', p='(2,0)', a='V1.p', b='V2.p',
                 to='b', facing='down'),
    'W1': '(2,0)-(6,0)',
    'R1': '(6,0)-(6,4)',
    'W2': '(0,4)-(6,4)',
}
draw(netlist, placement, "thrown.svg")
```

## Reversing a load

```python draw
from circuit_diagram import Switch, draw

netlist = [
    ('V',      'V1', ('+', '-'), 'V_s'),
    ('switch', 'S1', ('l', '+', '-'), 'S_1'),
    ('switch', 'S2', ('r', '+', '-'), 'S_2'),
    ('R',      'R1', ('l', 'r'), 'R'),
]
placement = {
    'V1': '(0,0)-(0,4)',
    'S1': Switch(at='(3,2)', p='R1.p', a='(2,0)', b='(2,4)', facing='left'),
    'S2': Switch(at='(7,2)', p='R1.n', a='(8,0)', b='(8,4)', to='b'),
    'R1': '(4,2)-(6,2)',
    'W1': '(0,0)-(8,0)',
    'W2': '(0,4)-(8,4)',
}
draw(netlist, placement, "h-bridge.svg")
```
