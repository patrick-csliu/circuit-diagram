# Mutual inductance

A `K` line couples two coils. It names the **coils**, not nets.
Its options, drawn side by side:
[Annotations](../annotations.md#coupled-coils-and-transformers).

## Coupled coils

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('L', 'L1', ('a', '0'), 'L_1'),
    ('L', 'L2', ('b', 'c'), 'L_2'),
    ('R', 'R1', ('b', 'c'), 'R'),
    ('K', 'M1', ('L1', 'L2'), 'M'),
]
draw(netlist, path="coupled.svg")
```

## Polarity dots

`dots` says which pin of each coil has the dot: `'p'` for the first, `'n'` for the
second.

```python draw
from circuit_diagram import Coupling, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('L', 'L1', ('a', '0'), 'L_1'),
    ('L', 'L2', ('b', 'c'), 'L_2'),
    ('R', 'R1', ('b', 'c'), 'R'),
    ('K', 'M1', ('L1', 'L2'), 'M'),
]
marks = [Coupling('M1', dots=('p', 'n'))]
draw(netlist, path="dots.svg", annotations=marks)
```

## Coils in series

```python draw
from circuit_diagram import Coupling, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('L', 'L1', ('a', 'b'), 'L_1'),
    ('L', 'L2', ('b', 'c'), 'L_2'),
    ('R', 'R1', ('c', '0'), 'R'),
    ('K', 'M1', ('L1', 'L2'), 'M'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'L1': '(0,0)-(2,0)',
    'L2': '(2,0)-(4,0)',
    'R1': '(4,0)-(4,3)',
}
marks = [Coupling('M1', dots=('p', 'p'))]
draw(netlist, placement, "series.svg", annotations=marks)
```

## Autotransformer

```python draw
from circuit_diagram import Coupling, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('L', 'L1', ('a', 'b'), 'L_1'),
    ('L', 'L2', ('b', '0'), 'L_2'),
    ('R', 'R1', ('b', '0'), 'R'),
    ('K', 'M1', ('L1', 'L2'), 'M'),
]
placement = {
    'V1': '(0,0)-(0,4)',
    'L1': '(3,0)-(3,2)',
    'L2': '(3,2)-(3,4)',
    'R1': '(5,2)-(5,4)',
}
marks = [Coupling('M1', dots=('p', 'p'))]
draw(netlist, placement, "autotransformer.svg", annotations=marks,
     labels={'V1': 'left'})
```

## Two secondaries

`side` puts one mark above the coils and the other below.

```python draw
from circuit_diagram import Coupling, draw

netlist = [
    ('V', 'V1', ('a', 'b'), 'V_s'),
    ('L', 'L1', ('a', 'b'), 'L_1'),
    ('L', 'L2', ('c', 'd'), 'L_2'),
    ('L', 'L3', ('d', 'e'), 'L_3'),
    ('R', 'R1', ('c', 'd'), 'R_1'),
    ('R', 'R2', ('d', 'e'), 'R_2'),
    ('K', 'M1', ('L1', 'L2'), 'M_1'),
    ('K', 'M2', ('L1', 'L3'), 'M_2'),
]
placement = {
    'V1': '(0,0)-(0,4)',
    'L1': '(2,0)-(2,4)',
    'L2': '(4,0)-(4,2)',
    'L3': '(4,2)-(4,4)',
    'R1': '(6,0)-(6,2)',
    'R2': '(6,2)-(6,4)',
}
marks = [Coupling('M1', side='above'), Coupling('M2', side='below')]
draw(netlist, placement, "centre-tap.svg", annotations=marks,
     labels={'V1': 'left'})
```

## Another mark and label

`mark='arrows'` points at the coils, and a label given here takes the place of the
row's own.

```python draw
from circuit_diagram import Coupling, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('L', 'L1', ('a', '0'), 'L_1'),
    ('L', 'L2', ('b', 'c'), 'L_2'),
    ('R', 'R1', ('b', 'c'), 'R'),
    ('K', 'M1', ('L1', 'L2'), 'M'),
]
marks = [Coupling('M1', r'k = 0.9', mark='arrows')]
draw(netlist, path="arrows.svg", annotations=marks)
```

## Ideal transformer

A `T` line, with the turns ratio as its label.

```python draw
from circuit_diagram import Coupling, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('L', 'L1', ('b', '0'), None),
    ('L', 'L2', ('c', 'd'), None),
    ('R', 'R2', ('c', 'd'), 'R_2'),
    ('T', 'T1', ('L1', 'L2'), '1{:}2'),
]
marks = [Coupling('T1', dots=('p', 'p'))]
draw(netlist, path="transformer.svg", annotations=marks)
```

## Another word at the core

`word` takes the place of "Ideal"; `word=''` leaves it out.

```python draw
from circuit_diagram import Coupling, draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('L', 'L1', ('a', '0'), None),
    ('L', 'L2', ('c', 'd'), None),
    ('R', 'R2', ('c', 'd'), 'R_2'),
    ('T', 'T1', ('L1', 'L2'), '1{:}2'),
]
marks = [Coupling('T1', word=r'\mathrm{Iron}')]
draw(netlist, path="iron.svg", annotations=marks)
```
