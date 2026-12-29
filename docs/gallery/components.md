# Every component

One line of the netlist for each. The nets are in pin order, so for a source the
first one is `+`.

## Passive parts

```python row
('R', 'R1', ('a', 'b'), 'R')
```

```python row
('L', 'L1', ('a', 'b'), 'L')
```

```python row
('C', 'C1', ('a', 'b'), 'C')
```

Polarised:

```python row
('Cpol', 'C1', ('a', 'b'), 'C')
```

## Diode

```python row
('D', 'D1', ('a', 'b'), 'D')
```

## Sources

```python row
('V', 'V1', ('+', '-'), 'V_s')
```

The arrow points to the first net:

```python row
('I', 'I1', ('a', 'b'), 'I_s')
```

Dependent:

```python row
('v', 'E1', ('+', '-'), '2V_x')
```

```python row
('i', 'F1', ('a', 'b'), '3I_x')
```

## Blocks and switches

```python row
('square', 'B1', ('a', 'b'), 'H')
```

```python row
('xbox', 'X1', ('a', 'b'), 'X')
```

```python row
('amp', 'A1', ('in', 'out'), 'K')
```

```python row
('switch', 'S1', ('a', 'b'), 'S')
```

```python row
('cswitch', 'S1', ('a', 'b'), 'S')
```

A two-way switch and an op-amp have more pins: see [Switches](switches.md) and
[Op-amps](opamps.md).

## Terminals and ground

```python row
('port', 'P1', ('+', '-'), None)
```

In grey, with grey wires:

```python row
('gport', 'P1', ('+', '-'), None)
```

As black rings:

```python row
('oport', 'P1', ('+', '-'), None)
```

A single terminal:

```python row
('tap', 'T1', ('a',), 'a')
```

```python row
('gtap', 'T1', ('a',), 'a')
```

```python row
('otap', 'T1', ('a',), 'a')
```

```python row
('gnd', 'G1', ('0',), None)
```
