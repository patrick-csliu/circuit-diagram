# Components

[← documentation index](index.md)

What you can write as a row's **type**. For something that is not here, such as a
lamp or a meter, [make your own part](parts.md).

## Two pins

```python base
from circuit_diagram import draw

netlist = [('R', 'X1', ('a', 'b'), 'R')]
placement = {'X1': '(0,0)-(0,3)'}
draw(netlist, placement, "part.svg")
```

```python compare
('R', 'X1', ('a', 'b'), 'R')
('L', 'X1', ('a', 'b'), 'L')
('C', 'X1', ('a', 'b'), 'C')
('Cpol', 'X1', ('a', 'b'), 'C')
('D', 'X1', ('a', 'b'), 'D')
('V', 'X1', ('a', 'b'), 'V')
('I', 'X1', ('a', 'b'), 'I')
('v', 'X1', ('a', 'b'), 'V')
('i', 'X1', ('a', 'b'), 'I')
('square', 'X1', ('a', 'b'), 'Z')
('xbox', 'X1', ('a', 'b'), 'X')
('amp', 'X1', ('a', 'b'), 'A')
('switch', 'X1', ('a', 'b'), 'S')
('cswitch', 'X1', ('a', 'b'), 'S')
```

All of them are drawn here with the first node on top.

- **`V` and `v`**: the `+` is at the first node.
- **`I` and `i`**: the arrow points at the first node.
- **Capitals matter.** `V` and `I` are independent sources, circles; `v` and `i`
  are dependent ones, diamonds.
- **`square`** has its label inside.
- **`Cpol`**: the straight plate is at the first node.
- **`switch`** is open and **`cswitch`** closed.
- **`D`**: a diode. It conducts from the first node to the second.

## Ground and terminals

| type | nodes | what it is |
|---|---|---|
| `gnd` | one | the ground symbol |
| `tap` | one | a black dot with a label: a point brought out |
| `otap`, `gtap` | one | the same, as a black or a grey ring |
| `port` | two | two black dots: an open pair of terminals |
| `oport` | two | the same, as rings |
| `gport` | two | grey rings, with grey wires out to them |

```python base
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_1'),
    ('R', 'R1', ('a', '0'), 'R_1'),
]
placement = {
    'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)',
    'W1': '(0,0)-(5,0)', 'W2': '(0,3)-(5,3)',
}
draw(netlist, placement, "ends.svg", labels={'V1': 'left', 'R1': 'left'})
```

```python compare
('port', 'P1', ('a', '0'), None), {'P1': '(5,0)-(5,3)'}
('oport', 'P1', ('a', '0'), None), {'P1': '(5,0)-(5,3)'}
('gport', 'P1', ('a', '0'), None), {'P1': '(5,0)-(5,3)'}
('tap', 'T1', ('a',), 'a'), {'T1': '(5,0)'}
```

A `gnd` or a `tap` is placed at one point, and a `port` between two.

## `opamp`

An op-amp has three nodes: `+` input, `−` input, output. It is placed by an
`OpAmp`, which says where the triangle goes and where each wire runs to:

```python draw
from circuit_diagram import OpAmp, draw

netlist = [
    ('V',     'V1', ('in', '0'),     'V_1'),
    ('R',     'R1', ('in', 'n'),     'R_1'),
    ('R',     'R2', ('n', 'o'),      'R_2'),
    ('opamp', 'U1', ('0', 'n', 'o'), None),
    ('gnd',   'G1', ('0',),          None),
]
placement = {
    'U1': OpAmp(at='(6,3)', flip=True, inp='(4.5,5)', out='(8,3)'),
    'V1': '(0,U1.inn)-(0,5)',
    'R1': '(0,U1.inn)-(3,U1.inn)',      # level with the - input
    'W1': '(3,U1.inn)-U1.inn',
    'W2': '(3.8,U1.inn)-(3.8,1)',       # the feedback
    'R2': '(3.8,1)-(8,1)',
    'W3': '(8,1)-(8,3)',
    'W4': '(0,5)-(4.5,5)',
    'G1': '(4.5,5)',
}
draw(netlist, placement, "inverting.svg", labels={'V1': 'left'})
```

| | |
|---|---|
| `at` | the middle of the triangle |
| `inp`, `inn`, `out` | where each wire runs to |
| `flip=True` | the `−` input on top |
| `facing='left'` | the output on the left |
| `cc`, `ee` | the supply wires, if the row has a fourth and a fifth node |

**You never work out where a pin is.** Its name stands for it: `U1.inn` is the
`−` input, and `(0,U1.inn)` is level with it. See
[Placing parts](placement.md#use-a-pins-name-for-its-point).

For only the negative supply, write `None` in the fourth place:
`('p', 'n', 'out', None, 'ee')`.

## Two-way `switch`

With a third node, a switch joins its first node to one of the other two. It is
placed by a `Switch`:

```python draw
from circuit_diagram import Switch, draw

netlist = [
    ('V',      'V1', ('in', '0'),      'V_1'),
    ('switch', 'S1', ('in', 'a', 'b'), 'S_1'),
    ('R',      'R1', ('a', '0'),       'R_1'),
    ('R',      'R2', ('b', '0'),       'R_2'),
]
placement = {
    'V1': '(0,0)-(0,6)',
    'S1': Switch(at='(3,0)', p='(0,0)', a='(9,3)', b='(6,3)', to='a'),
    'R1': '(9,3)-(9,6)',
    'R2': '(6,3)-(6,6)',
    'W1': '(0,6)-(9,6)',
}
draw(netlist, placement, "switch.svg", labels={'V1': 'left'})
```

| | |
|---|---|
| `at` | the middle of the switch |
| `p`, `a`, `b` | where each wire runs to |
| `to='b'` | the contact it rests on |
| `facing` | `'right'`, `'left'`, `'up'` or `'down'` |

A figure with an op-amp or a two-way switch needs every part placed.

## Coupled coils: `K`

A `K` row links two coils. Its nodes are the **names of the coils**:

```python draw
from circuit_diagram import draw

draw([
    ('V', 'V1', ('a', '0'),   'V_1'),
    ('R', 'R1', ('a', 'b'),   'R_1'),
    ('L', 'L1', ('b', '0'),   'L_1'),
    ('L', 'L2', ('c', 'd'),   'L_2'),
    ('R', 'R2', ('c', 'd'),   'R_2'),
    ('K', 'M1', ('L1', 'L2'), 'M'),
], path="coupled.svg", labels={'V1': 'left'})
```

For the polarity dots, see [Labels and marks](annotations.md#coupled-coils-and-transformers).

## Ideal transformer: `T`

A `T` row makes two coils a transformer. Its label is the turns ratio, and the
coils usually have none:

```python draw
from circuit_diagram import Coupling, draw

draw([
    ('V', 'V1', ('a', '0'),   'V_1'),
    ('R', 'R1', ('a', 'b'),   'R_1'),
    ('L', 'L1', ('b', '0'),   None),
    ('L', 'L2', ('c', 'd'),   None),
    ('R', 'R2', ('c', 'd'),   'R_2'),
    ('T', 'T1', ('L1', 'L2'), '1{:}2'),
], path="transformer.svg", labels={'V1': 'left'},
   annotations=[Coupling('T1', dots=('p', 'p'))])
```

- `dots` says which end of each coil has its dot. Without it there are none.
- In LaTeX, `1{:}2` sets the colon close; `1:2` leaves gaps around it.
- `Coupling('T1', word='')` leaves out "Ideal".
- Placing the coils yourself, put them side by side: 0.86 apart is how the layout
  does it.
