# Basic circuits

These give only the netlist, but for the bridge. Where the parts go is worked out.

A line is `(type, name, nets, label)`. Labels are LaTeX maths; use `None` for no
label.

!!! tip
    Call the bottom net `'0'`. It is then drawn at the bottom, with a source's `+`
    at the top.

## Voltage divider

```python draw
from circuit_diagram import draw

netlist = [
    ('V',   'V1', ('in', '0'),   'V_s'),
    ('R',   'R1', ('in', 'out'), 'R_1'),
    ('R',   'R2', ('out', '0'),  'R_2'),
    ('gnd', 'G1', ('0',),        None),
]
draw(netlist, path="divider.svg")
```

## Series RLC

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'v(t)'),
    ('R', 'R1', ('a', 'b'), 'R'),
    ('L', 'L1', ('b', 'c'), 'L'),
    ('C', 'C1', ('c', '0'), 'C'),
]
draw(netlist, path="rlc.svg")
```

## Parts in parallel

Parts with the same two nets are in parallel.

```python draw
from circuit_diagram import draw

netlist = [
    ('I', 'I1', ('a', '0'), 'i_s'),
    ('R', 'R1', ('a', '0'), 'R'),
    ('L', 'L1', ('a', '0'), 'L'),
    ('C', 'C1', ('a', '0'), 'C'),
]
draw(netlist, path="parallel.svg")
```

## Ladder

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
draw(netlist, path="ladder.svg")
```

## Bridge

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
placement = {
    'V1': '(0,0)-(0,6)',
    'R1': '(3,0)-(3,3)', 'R3': '(3,3)-(3,6)',
    'R2': '(6,0)-(6,3)', 'R4': '(6,3)-(6,6)', 'R5': '(3,3)-(6,3)',
}
draw(netlist, placement, "bridge.svg")
```

## Bridge rectifier

A diode conducts from its first node to its second.

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('p', 'q'), 'v_s'),
    ('D', 'D1', ('p', '+'), 'D_1'),
    ('D', 'D2', ('q', '+'), 'D_2'),
    ('D', 'D3', ('-', 'p'), 'D_3'),
    ('D', 'D4', ('-', 'q'), 'D_4'),
    ('C', 'C1', ('+', '-'), 'C'),
    ('R', 'RL', ('+', '-'), 'R_L'),
]
placement = {
    'V1': '(0,3)-(3,3)',
    'D1': '(0,3)-(0,0)', 'D2': '(3,3)-(3,0)',
    'D3': '(0,6)-(0,3)', 'D4': '(3,6)-(3,3)',
    'C1': '(6,0)-(6,6)', 'RL': '(9,0)-(9,6)',
}
draw(netlist, placement, "rectifier.svg", labels={'D1': 'left', 'D3': 'left'})
```

## Power supply

A transformer, a diode and a polarized capacitor, whose straight plate is at the
first node.

```python draw
from circuit_diagram import Voltage, draw

netlist = [
    ('V',     'V1', ('a', '0'), 'v_s'),
    ('L',     'L1', ('a', '0'), None),
    ('L',     'L2', ('b', 'g'), None),
    ('T',     'T1', ('L1', 'L2'), '10{:}1'),
    ('D',     'D1', ('b', 'c'), 'D_1'),
    ('Cpol',  'C1', ('c', 'g'), 'C'),
    ('oport', 'P1', ('c', 'g'), None),
]
draw(netlist, path="supply.svg", annotations=[Voltage('P1', 'v_o')])
```

## Input and output ports

A `port` is a pair of open terminals.

```python draw
from circuit_diagram import draw

netlist = [
    ('port', 'P1', ('in', '0'),   None),
    ('L',    'L1', ('in', 'mid'), 'L'),
    ('C',    'C1', ('mid', '0'),  'C'),
    ('R',    'R1', ('mid', 'out'), 'R'),
    ('port', 'P2', ('out', '0'),  None),
]
draw(netlist, path="two-port.svg")
```

## An output drawn back

`gport` is drawn in grey, with its wires, so the circuit stands out from it.

```python draw
from circuit_diagram import Voltage, draw

netlist = [
    ('V',     'V1', ('a', '0'), 'V_s'),
    ('R',     'R1', ('a', 'b'), 'R_1'),
    ('R',     'R2', ('b', '0'), 'R_2'),
    ('gport', 'P1', ('b', '0'), None),
]
draw(netlist, path="grey-output.svg", annotations=[Voltage('P1', 'v_o')])
```

## Terminals with names

`otap` is one ring, for the ends of a circuit. `gtap` is a grey one, here for a
point to measure at.

```python draw
from circuit_diagram import draw

netlist = [
    ('V',    'V1', ('p', '0'), 'V_s'),
    ('R',    'R1', ('p', 'a'), 'R_s'),
    ('R',    'R2', ('a', '0'), 'R_p'),
    ('otap', 'T1', ('a',),     'a'),
    ('otap', 'T2', ('0',),     'b'),
    ('gtap', 'T3', ('p',),     'v_1'),
]
placement = {
    'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'R2': '(3,0)-(3,3)',
    'T1': '(5,0)', 'T2': '(5,3)', 'T3': '(0,-1)',
}
draw(netlist, placement, "terminals.svg",
     labels={'V1': 'left', 'R2': 'left', 'T3': 'left'})
```
