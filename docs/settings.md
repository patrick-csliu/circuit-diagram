# Figure Settings

[← documentation index](index.md)

Settings are given to `draw`:

```python
draw(netlist, placement, "figure.svg", component_scale=1.5, background=None)
```

| setting | does | if left out |
|---|---|---|
| `component_scale` | [shorter wires](#tighter-or-bigger), same symbols | `1` |
| `scale` | [a bigger or smaller picture](#tighter-or-bigger) | `54` |
| `crossing` | [how wires that cross look](placement.md#wires-that-cross): `"plain"`, `"gap"` or `"bump"` | `"plain"` |
| `look` | [the colours](#colours): `"color"`, `"black"` or `"dark"` | `"color"` |
| `background` | [the page colour](#background), or `None` | the look's own |
| `dpi` | how finely [a PNG](schematic.md#as-a-picture) is made | `300` |
| `grid` | [a numbered grid](#see-the-coordinates) behind the figure | no grid |
| `title` | names the file; it is not drawn | no title |
| `validate` | `False` draws a figure [that is wrong](troubleshooting.md#the-drawing-does-not-match) | `True` |
| `labels`, `text` | [where labels go and how they look](annotations.md#where-a-label-sits) | |
| `annotations` | [voltages, currents and notes](annotations.md) | |
| `parts` | [parts of your own](parts.md) | |

## Tighter, or bigger

`component_scale` changes the drawing: the wires get shorter and the symbols stay
as they are. `scale` changes the size of the whole picture:

```python base
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_1'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('C', 'C1', ('b', '0'), 'C_1'),
]
placement = {
    'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'C1': '(3,0)-(3,3)',
}
draw(netlist, placement, "circuit.svg", labels={'V1': 'left'})
```

```python compare
component_scale=1
component_scale=2
scale=27
```

An SVG or a PDF stays sharp at any size: you can also resize it where you put it.

## A series of one size

A figure is cropped to its circuit, so the steps of one circuit come out as
pictures of different sizes. `save_series` puts them on sheets of one size, with
`(0,0)` in the same place on each:

<!-- concept: series -->

```python
from circuit_diagram import Diagram, save_series

save_series({
    "source.svg":    Diagram(netlist1, placement1),
    "with-cap.svg":  Diagram(netlist2, placement2),
    "with-load.svg": Diagram(netlist3, placement3),
})
```

Settings go at the end, for all of them: `save_series(figures, background=None)`.
Place the parts yourself, so that they keep still from one step to the next.

## Colours

`look` is for the whole figure:

```python compare
look="color"
look="black"
look="dark"
```

`"black"` is for print: every line and letter is black, also one you gave a colour.
`"dark"` is for a dark page or slide, and draws its own dark background.

## Background

`background` takes any colour. `None` leaves the page showing through, also inside
rings and boxes. The lines keep the colours of the look, so on a dark page write
`look="dark", background=None`.

## See the coordinates

`grid=True` puts the numbers of the placement behind the figure, and
[a sketch](placement.md#see-the-coordinates) names every pin and wire as well.

## See it, save it

| write | what happens |
|---|---|
| `draw(...)` on the last line of a notebook cell | shown under the cell |
| `draw(...).show()` | shown under the cell, or in your browser from a script |
| `draw(..., path="figure.svg")` | saved, as an [SVG, a PDF or a PNG](schematic.md#as-a-picture) |

Line widths and the size of the symbols are [the same for every
figure](art.md) and cannot be set.
