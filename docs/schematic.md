# Saving and Loading

[← documentation index](index.md)

## As a picture

The end of the file name says what is written:

```python
draw(netlist, path="filter.svg")
draw(netlist, path="filter.pdf")
draw(netlist, path="filter.png")
draw(netlist, path="filter.png", dpi=150)       # a smaller file
```

| | good for |
|---|---|
| `.svg` | web pages, notebooks, and changing it in a drawing program |
| `.pdf` | LaTeX, and print |
| `.png` | Word, Google Docs and slides |

All three are the same size on the page, which `scale` sets. `dpi` is only for a
PNG: how many dots there are to the inch, `300` if left out.

!!! note
    The SVG is the original. PDF and PNG are drawn by another program,
    matplotlib, so the very edge of a line can look slightly different from the
    SVG in your browser.

[The sketch](placement.md#see-the-coordinates) is an SVG only.

## As a file to go on with

A figure can be kept in one JSON file: its netlist, where everything goes, its
labels and marks, and any part of your own that it uses.

```python step
from circuit_diagram import draw, draw_schematic

netlist = [
    ('V', 'V1', ('a', '0'), 'V_1'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('C', 'C1', ('b', '0'), 'C_1'),
]
draw(netlist, schematic_path="filter.json")         # save

draw_schematic("filter.json", "filter.svg")         # load, and draw
```

Use it to:

- **keep a figure that was laid out for you**, so it is not worked out again;
- **move a part**: change its points in the file, and draw it again;
- **send a figure** to somebody else.

### What to write

| | |
|---|---|
| `draw(netlist, path="fig.svg", schematic_path="fig.json")` | save the picture and the file |
| `figure.save_schematic("fig.json")` | save a figure you have |
| `draw_schematic("fig.json", "fig.svg")` | draw a file |
| `draw_schematic("fig.json", "fig.svg", sketch=True)` | draw its [sketch](placement.md#see-the-coordinates) |
| `draw(netlist, "fig.json", "fig.svg")` | your netlist, placed and labelled as the file says. What you give yourself, such as `labels`, takes the place of the file's |
| `load_schematic("fig.json")` | read a file as a `dict`, to change in Python |

A drawing that does not match its netlist is not saved. `validate=False` saves it
as it is, to go on with later.

`look` is kept too. `scale`, `background` and `dpi` are not: they are about the
picture, not the circuit.

### What is in the file

```json
{
  "version": 2,
  "netlist": [
    ["V", "V1", ["a", "0"], "V_1"],
    ["R", "R1", ["a", "b"], "R_1"]
  ],
  "placement": {
    "V1": "(0,0)-(0,3)",
    "R1": "(0,0)-(3,0)"
  },
  "labels": {"V1": "left"}
}
```

The rows and the points are written as you write them in Python. Names that are
not in the netlist are wires. Every key is listed in the
[API](api.md#schematic-files). Files of version 0.1.0 are still read.
