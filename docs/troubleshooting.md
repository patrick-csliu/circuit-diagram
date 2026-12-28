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
| `are drawn joined` | a part is the wrong way round, or a wire touches something it should not |
| `is drawn in 2 disconnected pieces` | a wire is missing |
| `touches no component pin` | a wire is in the wrong place |
| `R1 is not placed` | a part was left out, or its name is mistyped |

`figure.problems()` gives the same as a list, empty when all is well.
`validate=False` draws the figure anyway.

It checks what is **connected**, not how it looks: two parts on top of one another
are not reported.

## The circuit cannot be laid out

| the message says | what to do |
|---|---|
| `cannot be drawn without a crossing` | place every part yourself; wires may cross there |
| `has 3 connected pins` | an op-amp, a two-way switch or a three-pin part: [place every part](components.md#opamp) |
| `no drawing was found that keeps all of this` | you asked for more than fits: leave one of the parts out of the placement |
| `are given the same place` | move one of the two |
| `both pins are on the same net` | the part is shorted: check its two nodes |
| `needs a wire that turns a corner` | write that wire yourself: `'W1': '(0,0)-(3,0)'` |

## A label

| | |
|---|---|
| `cannot typeset the label` | labels are LaTeX: write `%` as `\%`, `#` as `\#`, `$` as `\$` |
| spaces are gone | write `\ ` or `\,`, or `r'\mathrm{two\ words}'` |
| a warning that it is drawn over something | shorten it, or move it with [`label_sides` or `label_offsets`](annotations.md#where-a-label-sits) |

## The picture

| | |
|---|---|
| it is empty on a dark page | the lines are black: keep the white background |
| you need a PNG or a PDF | open the SVG in a browser and print it, or use Inkscape: `inkscape figure.svg --export-type=png --export-dpi=300` |
| it is slow | a large circuit takes some seconds to lay out: [save it](schematic.md) and draw from the file |
