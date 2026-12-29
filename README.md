# circuit-diagram

[![PyPI](https://img.shields.io/pypi/v/circuit-diagram)](https://pypi.org/project/circuit-diagram/)
[![tests](https://github.com/patrick-csliu/circuit-diagram/actions/workflows/tests.yml/badge.svg)](https://github.com/patrick-csliu/circuit-diagram/actions/workflows/tests.yml)

![Circuit figures drawn with circuit-diagram](https://raw.githubusercontent.com/patrick-csliu/circuit-diagram/master/docs/images/banner.svg)

Say what a circuit is, and get a textbook-style drawing of it, as SVG, PDF or PNG.

- **You list the parts; it works out the layout.** Or place some of them, or all.
- **It checks the drawing against the circuit.** A part the wrong way round, or a
  wire that joins what the netlist keeps apart, is reported by name, not silently
  drawn; a wire you left out is added for you.
- **It looks like a textbook**, with labels in LaTeX and no fonts to install.

**[Documentation](https://patrick-csliu.github.io/circuit-diagram/)** ·
**[Gallery](https://patrick-csliu.github.io/circuit-diagram/gallery/)**, with the
code for every picture ·
**[Tutorial](https://patrick-csliu.github.io/circuit-diagram/tutorial/)**

## Install

Python 3.10 or newer:

```bash
pip install circuit-diagram
```

## A first circuit

```python
from circuit_diagram import draw

netlist = [
    ('V',   'V1', ('in', '0'),   'V_s'),
    ('R',   'R1', ('in', 'out'), r'10\,\mathrm{k\Omega}'),
    ('C',   'C1', ('out', '0'),  'C'),
    ('gnd', 'G1', ('0',),        None),
]
draw(netlist, path="first.svg")
```

![An RC circuit](https://raw.githubusercontent.com/patrick-csliu/circuit-diagram/master/docs/images/readme/first.svg)

Each line is one part: **what it is**, **its name**, **the nets it joins**, and **its
label**. Parts that share a net are connected.

You need not save it to see it. In a notebook, end a cell with `draw(netlist)`; in a
script, `draw(netlist).show()` opens it in your web browser.

## Put things where you want them

Give each part two points. Name a pin, as `U1.inn`, wherever its number is awkward:

```python
from circuit_diagram import OpAmp, draw

netlist = [
    ('tap',   'T1', ('in',),         'v_i'),
    ('R',     'R1', ('in', 'n'),     'R_1'),
    ('R',     'Rf', ('n', 'o'),      'R_f'),
    ('opamp', 'U1', ('0', 'n', 'o'), None),
    ('gnd',   'G1', ('0',),          None),
    ('tap',   'T2', ('o',),          'v_o'),
]
placement = {
    'U1': OpAmp(at='(4,2)', flip=True, inp='(2.8,3)', out='(5.5,2)'),
    'T1': '(0,U1.inn)',
    'R1': '(0,U1.inn)-(2,U1.inn)',
    'W1': '(2,U1.inn)-U1.inn',
    'W2': '(2,U1.inn)-(2,0.5)',
    'Rf': '(2,0.5)-(5.5,0.5)',
    'W3': '(5.5,0.5)-(5.5,2)',
    'W4': '(5.5,2)-(6.5,2)',
    'T2': '(6.5,2)',
    'G1': '(2.8,3)',
}
draw(netlist, placement, "amplifier.svg", labels={'T1': 'left'})
```

![An inverting amplifier](https://raw.githubusercontent.com/patrick-csliu/circuit-diagram/master/docs/images/readme/amplifier.svg)

Names that are not in the netlist are wires. Give every part and leave the wires out,
and they are added for you.

## It checks what you draw

Here `R1` is drawn the wrong way round:

```python
from circuit_diagram import Diagram

figure = Diagram([
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
], {
    'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(0,0)', 'R2': '(3,0)-(3,3)',
    'W1': '(0,3)-(3,3)',
})
for problem in figure.problems():
    print(problem)
```

```text
nets 'a' and 'b' are drawn joined, but the netlist keeps them separate (a: R1.p, V1.p; b: R1.n, R2.p)
```

`draw` raises that as an error rather than write a wrong picture.

## Make your own parts

A part that is not built in is a name, its pins and a shape, given here or in an SVG
file. This is a diode drawn as an outline; the solid one is built in, as `D`:

```python
from circuit_diagram import Part, draw

diode = Part('diode', pins={'p': (0, 5), 'n': (10, 5)},
             path="M 0,0 L 10,5 L 0,10 Z  M 10,0 V 10")

netlist = [
    ('V',     'V1', ('in', '0'),   'V_s'),
    ('diode', 'D1', ('in', 'out'), 'D_1'),
    ('C',     'C1', ('out', '0'),  'C'),
    ('R',     'R1', ('out', '0'),  'R'),
]
draw(netlist, path="rectifier.svg", parts=[diode])
```

![A rectifier](https://raw.githubusercontent.com/patrick-csliu/circuit-diagram/master/docs/images/readme/rectifier.svg)

## What is there

| | |
|---|---|
| **Parts** | resistors, capacitors, coils, coupled coils, transformers, diodes, sources, dependent sources, op-amps, switches, ports, grounds, blocks, and your own |
| **Marks** | voltages, currents, mesh currents, notes, polarity dots |
| **Output** | SVG, PDF or PNG, in colour, in black or for a dark page; a file that keeps the circuit and its layout, and a view with a grid and every name |

## Limits

| | laid out for you | placed by hand |
|---|---|---|
| parts with two pins | every circuit that can be drawn without crossing wires | yes |
| wires that have to cross | no | yes |
| op-amps, two-way switches, parts with three pins | no | yes, with the whole figure placed |

With only some parts placed, the rest is worked out around them. That works for many
circuits, not all.

## More

[Examples and notebooks](https://github.com/patrick-csliu/circuit-diagram/tree/master/examples) ·
[When something goes wrong](https://patrick-csliu.github.io/circuit-diagram/troubleshooting/) ·
[Contributing](https://github.com/patrick-csliu/circuit-diagram/blob/master/CONTRIBUTING.md) ·
[Changes](https://github.com/patrick-csliu/circuit-diagram/blob/master/CHANGELOG.md)

[MIT license](https://github.com/patrick-csliu/circuit-diagram/blob/master/LICENSE).
