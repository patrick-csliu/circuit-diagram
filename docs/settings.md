# Figure settings

[← documentation index](index.md)

Everything that can be set on a figure, and what it does to the picture. All of
it can be given to `draw`:

```python
draw(netlist, placement, "figure.svg", component_scale=1.5, background=None)
```

With a `Diagram`, the first group is given to `Diagram(...)` and the second to
`figure.save(...)`, `figure.show(...)` or `figure.svg(...)`.

**What is drawn**

| setting | default | does |
|---|---|---|
| `placement` | worked out | where the parts go: [pictures](placement.md) |
| `prefer` | `"balanced"` | for an automatic layout, `"compact"` makes it as small as it can: [pictures](placement.md#choosing-shape-or-size) |
| `component_scale` | `1` | shorter wires, same symbols: [below](#component_scale-and-scale) |
| `label_sides` | right or above | which side a label sits on: [pictures](annotations.md#where-a-label-sits) |
| `label_offsets` | none | moves a label by hand: [pictures](annotations.md#when-a-label-would-land-on-something) |
| `text`, `label_styles` | STIX, black | font, size and colour: [pictures](annotations.md#font-size-colour) |
| `annotations` | none | voltages, currents, loops, notes: [pictures](annotations.md) |
| `title` | none | the figure's name. It is not drawn: it is kept in the file, and names it when the SVG is opened in a browser |

**How it is written out**

| setting | default | does |
|---|---|---|
| `scale` | `54` | the size of the whole picture: [below](#component_scale-and-scale) |
| `background` | white | the page colour, or `None` for none: [below](#background) |
| `grid` | `False` | a numbered grid behind the figure: [below](#grid) |
| `validate` | `True` | `False` draws a figure that is wrong: [below](#validate) |

The pictures on this page all start from this circuit:

```python base
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('in', '0'),   'V_s'),
    ('R', 'R1', ('in', 'out'), 'R'),
    ('C', 'C1', ('out', '0'),  'C'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,0)',
    'C1': '(3,0)-(3,3)',
    'W1': '(0,3)-(3,3)',
}
label_sides = {'V1': 'left'}
draw(netlist, placement, "circuit.svg", label_sides=label_sides)
```

## `component_scale` and `scale`

The names are alike, and they do different things:

- **`component_scale`** changes the drawing. The wires get shorter; symbols and
  labels keep their size.
- **`scale`** changes the size of the picture. Everything grows or shrinks
  together. It is the number of SVG units to one grid unit.

```python compare
component_scale=1, scale=54
component_scale=2
scale=27
```

To make a figure tighter, use `component_scale`; how far it can go is in
[What you write](input.md#component_scale-the-same-placement-drawn-denser). To
make it fit a page, use `scale`, or resize the SVG where you put it: it stays
sharp at any size.

## `background`

```python compare
background="#ffffff"
background=None
background="#fff8e1"
```

White is the default. `None` leaves the page showing through, drawn here as a
checked pattern. Wires and labels are black, so give a transparent figure a
light page.

## `grid`

```python compare
grid=False
grid=True
```

The numbers are the ones you write in the placement. To see the pins, wires and
nets by name as well, use [`sketch`](placement.md#seeing-what-a-placement-says).

## `validate`

A figure that disagrees with its netlist is refused, with an error that says
what is wrong. `validate=False` draws it all the same, so that you can look at
it. Here a wire runs straight across `C1`:

```python compare
{'W2': '(3,0)-(3,3)'}, validate=False
{'W2': '(3,0)-(3,3)'}, validate=False, grid=True
```

It is for finding a mistake, not for a finished figure. What each error means is
in [Checking a drawing](validation.md).

## What cannot be set

Colours of the symbols, their proportions, stroke widths and corner rounding are
fixed, so that every figure looks the same. They are listed in
[The art](art.md).
