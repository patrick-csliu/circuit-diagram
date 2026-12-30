# circuit-diagram

Say what a circuit is, and get a textbook-style drawing of it.

```python draw
from circuit_diagram import draw

netlist = [
    ('V',   'V1', ('in', '0'),   'V_s'),
    ('R',   'R1', ('in', 'out'), 'R'),
    ('C',   'C1', ('out', '0'),  'C'),
    ('gnd', 'G1', ('0',),        None),
]
draw(netlist, path="rc.svg")
```

Each line is one component: **what it is**, **its name**, **the nets it
joins**, and **its label**. Parts that share a net are connected. You do not have
to say where anything goes.

[See the gallery](gallery/index.md){ .md-button .md-button--primary }
[Start the tutorial](tutorial.md){ .md-button }

## See it, or save it

Leave out the file name and nothing is saved:

| where you are | write | what happens |
|---|---|---|
| a notebook | `draw(netlist)` on the last line of a cell | the picture appears under the cell |
| a `.py` script | `draw(netlist).show()` | the picture opens in your web browser |
| either | `draw(netlist, path="rc.svg")` | the picture is saved |



## Install

Python 3.10 or newer.

```bash
pip install circuit-diagram
```

It is [on PyPI](https://pypi.org/project/circuit-diagram/), and the code is
[on GitHub](https://github.com/patrick-csliu/circuit-diagram).

## What it will not do for you

It works out where to put things as long as every part has two pins and the
wires need not cross. For an op-amp, a two-way switch, a part with more pins, or wires
that cross, you say where the parts go, and the wires are found: see
[Placing parts](placement.md).

## Where to look

| you want to | read |
|---|---|
| find a circuit like yours and copy it | [Gallery](gallery/index.md) |
| learn it step by step | [Tutorial](tutorial.md) |
| know what goes in a row | [The netlist](netlist.md) |
| look up a component | [Every component](gallery/components.md) |
| use a component that is not built in | [Make your own part](parts.md) |
| put parts where you want them | [Placing parts](placement.md) |
| say a little, and have the rest worked out; move a part | [Letting it lay out](layout.md) |
| change the size, colours or spacing | [Figure settings](settings.md) |
| save a PDF or a PNG, or keep a figure to go on with | [Saving and loading](schematic.md) |
| look up a function or an argument | [API](api.md) |
| find out why a drawing is refused | [When something goes wrong](troubleshooting.md) |
| work on the package itself | [Development](development.md), [How it is built](architecture.md) |
