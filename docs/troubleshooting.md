# When Something Goes Wrong

[← documentation index](index.md)

## The drawing does not match

A placement can disagree with its netlist. Such a figure is refused, with a
message that names the parts. To see it, look at the sketch:

```python draw
from circuit_diagram import Diagram

netlist = [
    ('V', 'V1', ('a', '0'), 'V_1'),
    ('R', 'R1', ('a', '0'), 'R_1'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(3,0)-(3,3)',
    'top':    '(0,0)-(3,0)',
    'bottom': '(0,3)-(3,3)',
    'extra':  '(1.5,0)-(1.5,3)',        # joins the top to the bottom
}
Diagram(netlist, placement).sketch("wrong.svg")
```

`figure.show(sketch=True)` shows the same without saving.

| the message says | usually |
|---|---|
| `are drawn joined` | a part is the wrong way round, or a wire touches something it should not. If you [meant it](#a-problem-circuit-on-purpose), say so in the netlist |
| `is drawn in 2 disconnected pieces` | a wire is missing |
| `touches no component pin` | a wire is in the wrong place |
| `R1 is not placed` | a part was left out, or its name is mistyped |
| `are in the same place` | two parts are drawn one over the other: move one |

`figure.problems()` gives the same as a list, empty when all is well.

A figure that does not match is not saved either, as a picture or as a
[file](schematic.md). To save an unfinished one and go on later, write
`validate=False`.

## A problem circuit on purpose

A short circuit for an exam is not a mistake, if the netlist says so. There are
three ways to draw one.

**Say it in the netlist.** A shorted source has both its ends on one node. Place
the parts yourself:

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('0', '0'), 'V_1'),         # both ends on node 0
    ('R', 'R1', ('0', 'b'), 'R_1'),
    ('C', 'C1', ('b', '0'), 'C_1'),
]
placement = {
    'V1': '(2,0)-(2,3)', 'R1': '(2,0)-(5,0)', 'C1': '(5,0)-(5,3)',
    'w1': '(0,0)-(2,0)', 'w2': '(0,0)-(0,3)', 'w3': '(0,3)-(5,3)',
}
draw(netlist, placement, "short.svg")
```

**Make the wire a part.** Then the figure can also be laid out for you:

```python
wire = Part('short', pins={'p': (0, 5), 'n': (10, 5)}, path='M 0,5 H 10')

netlist = [..., ('short', 'S1', ('a', '0'), None)]
draw(netlist, path="short.svg", parts=[wire])
```

**Turn the check off.** `validate=False` draws what you placed, whatever the
netlist says.

## The circuit cannot be laid out

| the message says | what to do |
|---|---|
| `is not in the placement, which needs every part` | a part was forgotten or its name mistyped. To place only some, write [`arrange=`](layout.md) |
| `no way was found for the wire` | parts stand too close, or a wire of yours is in between: move one, or write that wire |
| `cannot be drawn without a crossing` | place every part yourself; wires may cross there |
| `has 3 connected pins` | an op-amp, a two-way switch or a part with more pins: [place every part](components.md#opamp) |
| `no drawing was found that keeps all of this` | you asked for more than fits: leave one of the parts out of `arrange` |
| `are given the same place` | move one of the two |
| `both pins are on the same net` | the part is shorted: check its two nodes |
| `needs a wire that turns a corner` | write that wire yourself: `'W1': '(0,0)-(3,0)'` |

## A label

| | |
|---|---|
| `cannot typeset the label` | labels are LaTeX: write `%` as `\%`, `#` as `\#`, `$` as `\$` |
| it says `lies flat` or `stands upright` | that side is not beside the part: use one of the two it names |
| spaces are gone | write `\ ` or `\,`, or `r'\mathrm{two\ words}'` |
| a warning that it is drawn over something | shorten it, or move it with [`labels`](annotations.md#where-a-label-sits) |

## The picture

| | |
|---|---|
| it is empty on a dark page | the lines are black: use [`look="dark"`](settings.md#colours), or keep the white background |
| you need a PNG or a PDF | end the file name in [`.png` or `.pdf`](schematic.md#as-a-picture) |
| it is slow | a large circuit takes some seconds to lay out: [save it](schematic.md) and draw from the file |

## In a script

Every error about a circuit is a `ValueError`, and nothing is written when there is
one. A label over something is only a warning; to make it stop a script too:

```python
import warnings
from circuit_diagram import LabelWarning, draw

warnings.simplefilter("error", LabelWarning)
try:
    draw(netlist, path="figure.svg")
except (ValueError, LabelWarning) as problem:
    print(problem)
```
