# Your own parts

Components that are not built in, and built-in ones drawn another way.
[Make your own part](../parts.md) explains how, step by step.

| kind | how it is placed | for example |
|---|---|---|
| [two pins in a line](#two-pins-in-a-line) | two points, or laid out for you | lamp, fuse, LED |
| [a source](#a-source-with-its-signs) | the same, and it starts the circuit | battery, voltage source |
| [one pin](#one-pin) | one point | ground, supply, antenna |
| [both pins on one side](#both-pins-on-one-side) | `At(...)` | speaker |
| [three pins](#three-pins), [mirrored](#facing-left) | `At(...)` | transistor |
| [pins that control](#pins-that-control) | `At(...)` | controlled source |
| [a chip](#a-chip) | `At(...)` | timer |

## Two pins in a line

Each is a name, its two pins and a shape. `path` is drawn as lines and `solid` is
filled in; `color` is its colour. What is in `upright` stays level when the part
turns with its wire.

```python draw
from circuit_diagram import Part, draw

ends = {'p': (0, 5), 'n': (10, 5)}
circle = "M 0,5 A 5,5 0 0 1 10,5 A 5,5 0 0 1 0,5 Z "
parts = [
    Part('fuse', {'p': (0, 2), 'n': (10, 2)}, "M 0,0 H 10 V 4 H 0 Z M 0,2 H 10",
         height=4),
    Part('lamp', ends, circle + "M 1.5,1.5 L 8.5,8.5 M 8.5,1.5 L 1.5,8.5"),
    Part('motor', ends, circle, upright="M 3,7 V 3 L 5,6 L 7,3 V 7"),
    Part('led', {'p': (0, 10), 'n': (10, 10)}, height=20, color='#c0392b',
         path="M 10,6 V 14 M 4,4 L 7,1 M 5,1 H 7 V 3 "
              "M 7,6 L 10,3 M 8,3 H 10 V 5",
         solid="M 0,6 L 10,10 L 0,14 Z"),
]
netlist = [
    ('V',      'V1', ('a', '0'), 'V_s'),
    ('fuse',   'F1', ('a', 'b'), 'F_1'),
    ('switch', 'S1', ('b', 'c'), 'S_1'),
    ('lamp',   'E1', ('c', '0'), 'E_1'),
    ('motor',  'M1', ('c', '0'), 'M_1'),
    ('R',      'R1', ('c', 'd'), 'R_1'),
    ('led',    'D1', ('d', '0'), 'D_1'),
]
draw(netlist, path="in-a-line.svg", parts=parts)
```

## A source with its signs

`like='V'` makes a part behave as a voltage source does: the circuit starts with it.
Each sign in `upright` stays level, and a `Voltage` can use the part's own pin names.

```python draw
from circuit_diagram import Part, Voltage, draw

parts = [
    Part('source', {'pos': (0, 5), 'neg': (10, 5)}, like='V',
         path="M 0,5 A 5,5 0 0 1 10,5 A 5,5 0 0 1 0,5 Z",
         upright=["M 1.8,5 H 4.2 M 3,3.8 V 6.2", "M 6,5 H 8.2"]),
    Part('battery', {'pos': (0, 5), 'neg': (4, 5)}, width=4, like='V',
         path="M 0,0 V 10 M 4,3 V 7"),
]
netlist = [
    ('source',  'S1', ('a', '0'), 'S_1'),
    ('R',       'R1', ('a', 'b'), 'R_1'),
    ('battery', 'B1', ('b', '0'), 'B_1'),
]
draw(netlist, path="source.svg", parts=parts,
     annotations=[Voltage('B1', 'v_B', plus='pos')])
```

## One pin

`like='gnd'` and `like='supply'` join everything on their net without a wire. Left
out, the part is only a mark, as the antenna is.

```python draw
from circuit_diagram import Part, draw

parts = [
    Part('vcc', {'p': (5, 10)}, "M 5,10 V 2 M 2,5 L 5,2 L 8,5", like='supply'),
    Part('chassis', {'p': (5, 0)}, like='gnd',
         path="M 5,0 V 5 M 0,5 H 10 M 1,5 L 0,8 M 5,5 L 4,8 M 9,5 L 8,8"),
    Part('antenna', {'p': (5, 10)}, "M 5,10 V 0 M 0,0 L 5,5 L 10,0"),
]
netlist = [
    ('antenna', 'A1', ('in',),       None),
    ('C',       'C1', ('in', 'b'),   'C_1'),
    ('R',       'R1', ('v', 'b'),    'R_1'),
    ('R',       'R2', ('b', '0'),    'R_2'),
    ('vcc',     'P1', ('v',),        'V_{CC}'),
    ('chassis', 'G1', ('0',),        None),
]
placement = {
    'A1': '(0,3)', 'C1': '(0,3)-(3,3)', 'R1': '(3,0)-(3,3)',
    'R2': '(3,3)-(3,6)', 'P1': '(3,0)', 'G1': '(3,6)',
}
draw(netlist, placement, "one-pin.svg", parts=parts)
```

## Both pins on one side

A speaker's wires do not run through it, so it has no two ends to place. An `At` says
where its middle goes, and the wires are found.

```python draw
from circuit_diagram import At, Part, draw

speaker = Part('speaker', {'p': (0, 3), 'n': (0, 7)},
               "M 0,3 H 3 M 0,7 H 3 M 3,1 H 6 V 9 H 3 Z "
               "M 6,3 L 10,0 V 10 L 6,7")

netlist = [
    ('V',       'V1',  ('a', '0'), 'V_s'),
    ('C',       'C1',  ('a', 'b'), 'C'),
    ('speaker', 'LS1', ('b', '0'), 'LS'),
]
placement = {
    'V1': '(0,0)-(0,3)', 'C1': '(0,0)-(3,0)', 'LS1': At('(5,1.5)'),
}
draw(netlist, placement, "speaker.svg", parts=[speaker])
```

## Three pins

`flip=True` turns a part upside down, as the lower one here, and `facing='left'`
mirrors it. A `Current` names the pin it is at, and `toward` that pin points it into the
part.

```python draw
from circuit_diagram import At, Current, Part, draw

npn = Part('npn', {'b': (0, 5), 'c': (6, 0), 'e': (6, 10)},
           "M 0,5 H 3 M 3,1 V 9 M 3,4 L 6,1 V 0 M 3,6 L 6,9 V 10",
           solid="M 6,9 L 5,7 L 4,8 Z")
pnp = Part('pnp', {'b': (0, 5), 'c': (6, 0), 'e': (6, 10)},
           "M 0,5 H 3 M 3,1 V 9 M 3,4 L 6,1 V 0 M 3,6 L 6,9 V 10",
           solid="M 3,6 L 4,8 L 5,7 Z")

netlist = [
    ('tap', 'T1', ('i',),          'v_i'),
    ('npn', 'Q1', ('i', 'p', 'o'), 'Q_1'),
    ('pnp', 'Q2', ('i', 'm', 'o'), 'Q_2'),
    ('R',   'R1', ('o', '0'),      'R_L'),
    ('tap', 'T2', ('p',),          'V_+'),
    ('tap', 'T3', ('m',),          'V_-'),
    ('gnd', 'G1', ('0',),          None),
]
placement = {
    'T1': '(0,3)', 'Q1': At('(3,1.5)'), 'Q2': At('(3,4.5)', flip=True),
    'R1': '(6,3)-(6,6)', 'G1': '(6,6)',
    'T2': '(Q1.c,0)', 'T3': '(Q2.c,6)',
}
draw(netlist, placement, "push-pull.svg", parts=[npn, pnp],
     labels={'T1': 'left', 'T2': 'above', 'T3': 'below'},
     annotations=[Current('Q1', 'i_C', spot='c', toward='c')])
```

## Facing left

The right one is the same part, mirrored.

```python draw
from circuit_diagram import At, Part, draw

npn = Part('npn', {'b': (0, 5), 'c': (6, 0), 'e': (6, 10)},
           "M 0,5 H 3 M 3,1 V 9 M 3,4 L 6,1 V 0 M 3,6 L 6,9 V 10",
           solid="M 6,9 L 5,7 L 4,8 Z")

netlist = [
    ('tap', 'T1', ('p',),           'v_1'),
    ('tap', 'T2', ('n',),           'v_2'),
    ('npn', 'Q1', ('p', 'x', 'e'),  'Q_1'),
    ('npn', 'Q2', ('n', 'y', 'e'),  'Q_2'),
    ('R',   'R1', ('v', 'x'),       'R_1'),
    ('R',   'R2', ('v', 'y'),       'R_2'),
    ('tap', 'T3', ('v',),           'V_{CC}'),
    ('I',   'I1', ('0', 'e'),       'I_E'),
    ('gnd', 'G1', ('0',),           None),
]
placement = {
    'T1': '(0,3)', 'Q1': At('(2,3)'), 'R1': '(Q1.c,-1)-(Q1.c,2)',
    'T2': '(7,3)', 'Q2': At('(5,3)', facing='left'), 'R2': '(Q2.c,-1)-(Q2.c,2)',
    'T3': '(3.5,-1.5)', 'I1': '(3.5,7)-(3.5,4)', 'G1': '(3.5,7)',
}
draw(netlist, placement, "pair.svg", parts=[npn],
     labels={'T1': 'left', 'Q2': 'left', 'T3': 'above'})
```

## Pins that control

A controlled source with its two control pins on the left and its output on the right.

```python draw
from circuit_diagram import At, Part, draw

vcvs = Part('vcvs', width=20, height=14,
            pins={'cp': (0, 2), 'cn': (0, 12), 'p': (20, 2), 'n': (20, 12)},
            path="M 0,2 H 3 M 0,12 H 3 "                      # the control pins
                 "M 20,2 H 14 V 3 L 18,7 L 14,11 V 12 H 20 "  # the source
                 "M 14,3 L 10,7 L 14,11",
            upright=["M 2,4.5 H 4 M 3,3.5 V 5.5", "M 2,9.5 H 4",
                     "M 13,5.5 H 15 M 14,4.5 V 6.5", "M 13,9 H 15"])

netlist = [
    ('V',    'V1', ('a', '0'), 'V_s'),
    ('R',    'R1', ('a', 'b'), 'R_1'),
    ('vcvs', 'E1', ('b', '0', 'c', '0'), r'\mu v'),
    ('R',    'R2', ('c', '0'), 'R_L'),
]
placement = {
    'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)',
    'E1': At('(5.5,1.5)'), 'R2': '(9,0)-(9,3)',
}
draw(netlist, placement, "controlled.svg", parts=[vcvs])
```

## A chip

A part may have as many pins as it needs, on any side. A `Note` at each pin writes its
name inside.

```python draw
from circuit_diagram import At, Note, Part, TextStyle, draw

timer = Part('timer', width=30, height=30, path='M 0,0 H 30 V 30 H 0 Z', pins={
    'dis': (0, 5), 'thr': (0, 15), 'trig': (0, 25),
    'out': (30, 15), 'vcc': (15, 0), 'gnd': (15, 30)})

# each pin's name, and the side of the pin that is inside the chip
inside = {'dis': 'right', 'thr': 'right', 'trig': 'right',
          'out': 'left', 'vcc': 'below', 'gnd': 'above'}
names = [Note(f'U1.{pin}', rf'\mathrm{{{pin.upper()}}}', side=side,
              style=TextStyle(size=0.3)) for pin, side in inside.items()]

netlist = [
    ('timer', 'U1', ('d', 't', 't', 'o', 'v', '0'), r'\mathrm{NE555}'),
    ('V',     'V1', ('v', '0'), 'V_{CC}'),
    ('R',     'R1', ('v', 'd'), 'R_1'),
    ('R',     'R2', ('d', 't'), 'R_2'),
    ('C',     'C1', ('t', '0'), 'C_1'),
    ('R',     'RL', ('o', '0'), 'R_L'),
]
placement = {
    'U1': At('(7,4)'), 'V1': '(0,2)-(0,5)',
    'R1': '(3,0)-(3,3)', 'R2': '(3,3)-(3,6)', 'C1': '(3,6)-(3,9)',
    'RL': '(11,5)-(11,8)',
}
draw(netlist, placement, "chip.svg", parts=[timer], annotations=names,
     labels={'V1': 'left', 'R1': 'left', 'R2': 'left', 'C1': 'left'})
```

## From SVG code

A drawing exported from a program works as it is. The circles named `pin1-` and
`pin2-` say where the wires touch; `Part.load("crystal.svg")` reads the same from a
file.

```python draw
from circuit_diagram import Part, draw

crystal = Part.from_svg('crystal', """
<svg viewBox="0 0 8 10">
  <circle id="pin1-p" cx="0" cy="5" r="0.5"/>
  <circle id="pin2-n" cx="8" cy="5" r="0.5"/>
  <path d="M 0,5 H 1 M 1,1 V 9 M 7,1 V 9 M 7,5 H 8" fill="none" stroke="black"/>
  <rect x="2.5" y="0" width="3" height="10" fill="none" stroke="black"/>
</svg>""")

netlist = [
    ('crystal', 'X1', ('a', 'b'), 'X_1'),
    ('C',       'C1', ('a', '0'), 'C_1'),
    ('C',       'C2', ('b', '0'), 'C_2'),
    ('gnd',     'G1', ('0',),     None),
]
draw(netlist, path="crystal.svg", parts=[crystal])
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
    'R3': '(3,0)-(6,0)', 'I1': '(6,3)-(6,0)',
    'G1': '(3,3)',
}
draw(netlist, placement, "replaced.svg", parts=parts)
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
    'R2': '(3,3)-(3,5)', 'G1': '(3,5)', 'G2': '(Q1.e,5)',
    'E1': '(Q1.c,0)-Q1.c', 'P1': '(Q1.c,0)',
}
draw(netlist, placement, "mixed.svg", parts=parts, labels={'T1': 'left'})
```
