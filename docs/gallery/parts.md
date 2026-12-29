# Your own parts

Components that are not built in, and built-in ones drawn another way.
[Make your own part](../parts.md) explains how, step by step.

## Many parts of your own

Five new types in one circuit: a battery, a fuse, a lamp, a motor and an LED.
Each is a name, its two pins and a shape. A part turns with its wire, so the motor's
M is drawn on its side, to stand upright here.

```python draw
from circuit_diagram import Part, draw

def part(name, path, width=10, height=10, **more):
    pins = {'p': (0, height / 2), 'n': (width, height / 2)}
    return Part(name, pins, path, width=width, height=height, **more)

circle = "M 0,5 A 5,5 0 0 1 10,5 A 5,5 0 0 1 0,5 Z "
parts = [
    part('battery', "M 0,0 V 10 M 4,3 V 7", width=4, like='V'),
    part('fuse',    "M 0,0 H 10 V 4 H 0 Z M 0,2 H 10", height=4),
    part('lamp',    circle + "M 1.5,1.5 L 8.5,8.5 M 8.5,1.5 L 1.5,8.5"),
    part('motor',   circle + "M 7,7 H 3 L 6,5 L 3,3 H 7"),
    part('led',     "M 0,6 L 10,10 L 0,14 Z M 10,6 V 14 "
                    "M 4,4 L 7,1 M 5,1 H 7 V 3 M 7,6 L 10,3 M 8,3 H 10 V 5",
         height=20),
]
netlist = [
    ('battery', 'B1', ('a', '0'), 'B_1'),
    ('fuse',    'F1', ('a', 'b'), 'F_1'),
    ('switch',  'S1', ('b', 'c'), 'S_1'),
    ('lamp',    'E1', ('c', '0'), 'E_1'),
    ('motor',   'M1', ('c', '0'), 'M_1'),
    ('R',       'R1', ('c', 'd'), 'R_1'),
    ('led',     'D1', ('d', '0'), 'D_1'),
]
draw(netlist, path="many-parts.svg", parts=parts)
```

## Built-in parts replaced

`replace=True` takes over a built-in name. Here `V`, `I`, `R` and `gnd` are drawn
in the European style, and the netlist is written as always.

```python draw
from circuit_diagram import Part, draw

circle = "M 0,5 A 5,5 0 0 1 10,5 A 5,5 0 0 1 0,5 Z "
ends = {'p': (0, 5), 'n': (10, 5)}
parts = [
    Part('V', ends, circle + "M 0,5 H 10", replace=True),
    Part('I', ends, circle + "M 5,0 V 10", replace=True),
    Part('R', {'p': (0, 2), 'n': (10, 2)}, "M 0,0 H 10 V 4 H 0 Z",
         height=4, replace=True),
    Part('gnd', {'p': (5, 0)}, "M 5,0 V 4 M 0,4 H 10 L 5,9 Z",
         replace=True),
]
netlist = [
    ('V',   'V1', ('a', '0'), 'V_s'),
    ('R',   'R1', ('a', 'b'), 'R_1'),
    ('R',   'R2', ('b', '0'), 'R_2'),
    ('R',   'R3', ('b', 'c'), 'R_3'),
    ('I',   'I1', ('0', 'c'), 'I_s'),
    ('gnd', 'G1', ('0',),     None),
]
placement = {
    'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'R2': '(3,0)-(3,3)',
    'R3': '(3,0)-(6,0)', 'I1': '(6,3)-(6,0)', 'W1': '(0,3)-(6,3)',
    'G1': '(3,3)',
}
draw(netlist, placement, "replaced.svg", parts=parts)
```

## A chip

A part with more than two pins is placed by an `At`: its middle, and the point each
pin's wire runs to.

```python draw
from circuit_diagram import At, Part, draw

timer = Part('timer', width=20, height=24, path='M 0,0 H 20 V 24 H 0 Z', pins={
    'trig': (0, 4), 'thr': (0, 12), 'dis': (0, 20),
    'out': (20, 12), 'vcc': (10, 0), 'gnd': (10, 24)})

draw([
    ('timer', 'U1', ('t', 't', 'd', 'o', 'v', '0'), r'\mathrm{NE555}'),
    ('V',     'V1', ('v', '0'), 'V_{CC}'),
    ('R',     'R1', ('v', 'd'), 'R_1'),
    ('R',     'R2', ('d', 't'), 'R_2'),
    ('C',     'C1', ('t', '0'), 'C_1'),
    ('R',     'RL', ('o', '0'), 'R_L'),
], {
    'U1': At('(8,4)', trig='(5,U1.trig)', thr='(5,U1.thr)', dis='(3,U1.dis)',
             out='(11,U1.out)', vcc='(8,0)', gnd='(8,9)'),
    'V1': '(0,0)-(0,9)', 'R1': '(3,0)-(3,U1.dis)', 'R2': '(3,6)-(5,6)',
    'C1': '(5,6)-(5,9)', 'RL': '(11,U1.out)-(11,9)',
    'W1': '(0,0)-(8,0)', 'W2': '(0,9)-(11,9)', 'W3': '(3,U1.dis)-(3,6)',
    'W4': '(5,U1.trig)-(5,6)',
}, "chip.svg", parts=[timer], labels={'V1': 'left'})
```

## New and replaced together

A transistor switches a lamp. The transistor, the lamp and the supply arrow are
new; the resistors and the ground are replaced.

```python draw
from circuit_diagram import At, Part, draw

parts = [
    Part('npn', {'b': (0, 5), 'c': (6, 0), 'e': (6, 10)},
         "M 0,5 H 3 M 3,1 V 9 M 3,4 L 6,1 V 0 M 3,6 L 6,9 V 10",
         solid="M 6,9 L 5,7 L 4,8 Z"),
    Part('lamp', {'p': (0, 5), 'n': (10, 5)},
         "M 0,5 A 5,5 0 0 1 10,5 A 5,5 0 0 1 0,5 Z "
         "M 1.5,1.5 L 8.5,8.5 M 8.5,1.5 L 1.5,8.5"),
    Part('vcc', {'p': (5, 10)}, "M 5,10 V 2 M 2,5 L 5,2 L 8,5", like='supply'),
    Part('R', {'p': (0, 2), 'n': (10, 2)}, "M 0,0 H 10 V 4 H 0 Z",
         height=4, replace=True),
    Part('gnd', {'p': (5, 0)}, "M 5,0 V 4 M 0,4 H 10 L 5,9 Z",
         replace=True),
]
netlist = [
    ('tap',  'T1', ('in',),         'v_{in}'),
    ('R',    'R1', ('in', 'b'),     'R_1'),
    ('R',    'R2', ('b', '0'),      'R_2'),
    ('npn',  'Q1', ('b', 'c', '0'), 'Q_1'),
    ('lamp', 'E1', ('v', 'c'),      'E_1'),
    ('vcc',  'P1', ('v',),          'V_{CC}'),
    ('gnd',  'G1', ('0',),          None),
    ('gnd',  'G2', ('0',),          None),
]
placement = {
    'Q1': At('(5,3)', b='(3,3)'), 'T1': '(0,3)', 'R1': '(0,3)-(3,3)',
    'R2': '(3,3)-(3,5)', 'G1': '(3,5)', 'W1': 'Q1.e-(Q1.e,5)', 'G2': '(Q1.e,5)',
    'E1': '(Q1.c,0)-Q1.c', 'P1': '(Q1.c,0)',
}
draw(netlist, placement, "mixed.svg", parts=parts, labels={'T1': 'left'})
```
