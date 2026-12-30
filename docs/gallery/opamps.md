# Op-amps

An op-amp's nets go in the order **+ input, − input, output**.

It is placed by an `OpAmp`: `at` is its centre, and `inp`, `inn` and `out` are the
points its three wires run to. The rest of the figure has to be placed too.

`U1.inn` means *level with the − input*, so a wire runs straight into it.
`flip=True` puts the − input on top.

## Voltage follower

```python draw
from circuit_diagram import OpAmp, draw

netlist = [
    ('opamp', 'U1', ('in', 'out', 'out'), None),
    ('tap',   'T1', ('in',),  'v_i'),
    ('tap',   'T2', ('out',), 'v_o'),
]
placement = {
    'U1': OpAmp(at='(2,1)', inp='T1.p', inn='(1,2)', out='T2.p'),
    'T1': '(0,U1.inp)',
    'T2': '(4,1)',
}
draw(netlist, placement, "follower.svg", labels={'T1': 'left'})
```

## Inverting amplifier

```python draw
from circuit_diagram import OpAmp, draw

netlist = [
    ('opamp', 'U1', ('0', 'n', 'out'), None),
    ('R',     'R1', ('in', 'n'),  'R_1'),
    ('R',     'R2', ('n', 'out'), 'R_2'),
    ('tap',   'T1', ('in',),  'v_i'),
    ('tap',   'T2', ('out',), 'v_o'),
    ('gnd',   'G1', ('0',),   None),
]
placement = {
    'U1': OpAmp(at='(4,2)', flip=True, inp='G1.p', out='T2.p'),
    'T1': 'R1.p',
    'R1': '(0,U1.inn)-(2,U1.inn)',
    'R2': '(2,0)-(5,0)',
    'T2': '(6,2)',
    'G1': '(3,3)',
}
draw(netlist, placement, "inverting.svg", labels={'T1': 'left'})
```

## Non-inverting amplifier

```python draw
from circuit_diagram import OpAmp, draw

netlist = [
    ('opamp', 'U1', ('in', 'n', 'out'), None),
    ('R',     'R1', ('n', '0'),   'R_1'),
    ('R',     'R2', ('n', 'out'), 'R_2'),
    ('tap',   'T1', ('in',),  'v_i'),
    ('tap',   'T2', ('out',), 'v_o'),
    ('gnd',   'G1', ('0',),   None),
]
placement = {
    'U1': OpAmp(at='(3,1)', inp='T1.p', inn='(2,3)', out='T2.p'),
    'T1': '(0,U1.inp)',
    'T2': '(5,1)',
    'R2': '(2,3)-(4,3)',
    'R1': '(2,3)-(2,5)',
    'G1': 'R1.n',
}
draw(netlist, placement, "non-inverting.svg", labels={'T1': 'left'})
```

## Integrator

```python draw
from circuit_diagram import OpAmp, draw

netlist = [
    ('opamp', 'U1', ('0', 'n', 'out'), None),
    ('R',     'R1', ('in', 'n'),  'R'),
    ('C',     'C1', ('n', 'out'), 'C'),
    ('tap',   'T1', ('in',),  'v_i'),
    ('tap',   'T2', ('out',), 'v_o'),
    ('gnd',   'G1', ('0',),   None),
]
placement = {
    'U1': OpAmp(at='(4,2)', flip=True, inp='G1.p', out='T2.p'),
    'T1': 'R1.p',
    'R1': '(0,U1.inn)-(2,U1.inn)',
    'C1': '(2,0)-(5,0)',
    'T2': '(6,2)',
    'G1': '(3,3)',
}
draw(netlist, placement, "integrator.svg", labels={'T1': 'left'})
```

## Summing amplifier

```python draw
from circuit_diagram import OpAmp, draw

netlist = [
    ('opamp', 'U1', ('0', 'n', 'out'), None),
    ('R',     'R1', ('a', 'n'),   'R_1'),
    ('R',     'R2', ('b', 'n'),   'R_2'),
    ('R',     'Rf', ('n', 'out'), 'R_f'),
    ('tap',   'T1', ('a',),   'v_1'),
    ('tap',   'T2', ('b',),   'v_2'),
    ('tap',   'T3', ('out',), 'v_o'),
    ('gnd',   'G1', ('0',),   None),
]
placement = {
    'U1': OpAmp(at='(5,2)', flip=True, inp='G1.p', out='T3.p'),
    'R1': '(0,0)-(2,0)',
    'R2': '(0,U1.inn)-(2,U1.inn)',
    'W1': 'R1.n-R2.n',
    'W2': 'R2.n-U1.inn',
    'W3': '(3,U1.inn)-(3,0)',
    'Rf': '(3,0)-(6,0)',
    'T1': 'R1.p',
    'T2': 'R2.p',
    'T3': '(7,2)',
    'G1': '(4,3)',
}
draw(netlist, placement, "summing.svg",
     labels={'T1': 'left', 'T2': 'left'})
```

## Facing left

`facing='left'` puts the output on the left, as in a path that feeds back.

```python draw
from circuit_diagram import OpAmp, draw

netlist = [
    ('tap',    'T1', ('in',),           'v_i'),
    ('R',      'R1', ('in', 'e'),       'R_1'),
    ('square', 'B1', ('e', 'out'),      'G'),
    ('tap',    'T2', ('out',),          'v_o'),
    ('opamp',  'U1', ('out', 'f', 'f'), None),      # a follower
    ('R',      'R2', ('e', 'f'),        'R_2'),
]
placement = {
    'T1': '(0,0)', 'R1': '(0,0)-(3,0)', 'B1': '(3,0)-(7,0)', 'T2': '(8,0)',
    'R2': '(3,0)-(3,3)',
    'U1': OpAmp('(5.5,3)', facing='left'),
}
draw(netlist, placement, "facing-left.svg", labels={'T1': 'left'})
```

## Power supplies

A fourth and a fifth net are the supplies.

```python draw
from circuit_diagram import Note, OpAmp, draw

netlist = [
    ('opamp', 'U1', ('p', 'n', 'out', 'vcc', 'vee'), None),
    ('tap',   'T1', ('p',),   'v_+'),
    ('tap',   'T2', ('n',),   'v_-'),
    ('tap',   'T3', ('out',), 'v_o'),
]
placement = {
    'U1': OpAmp(at='(2,2)', inp='T1.p', inn='T2.p', out='T3.p',
                cc='(U1.cc,0)', ee='(U1.ee,4)'),
    'T1': '(0,U1.inp)',
    'T2': '(0,U1.inn)',
    'T3': '(4,2)',
}
marks = [
    Note('(U1.cc,0)', 'V_{CC}', side='above'),
    Note('(U1.ee,4)', 'V_{EE}', side='below'),
]
draw(netlist, placement, "supplies.svg", annotations=marks,
     labels={'T1': 'left', 'T2': 'left'})
```
