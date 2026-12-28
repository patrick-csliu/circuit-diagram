# Annotations

[← documentation index](index.md)

Everything drawn alongside the circuit. All of it is anchored to component
**names**, never to coordinates, so moving a component carries its annotations
with it.

## The circuit used below

The pictures on this page start from this circuit, apart from those of
[`Coupling`](#coupling--mutual-inductance):

```python base
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('in', '0'),   'V_s'),
    ('R', 'R1', ('in', 'out'), 'R_1'),
    ('R', 'R2', ('out', '0'),  'R_2'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,0)',
    'R2': '(3,0)-(3,3)',
    'W1': '(0,3)-(3,3)',
}
label_sides = {'V1': 'left'}
draw(netlist, placement, "circuit.svg", label_sides=label_sides)
```

Under each picture is the only thing that changed:

- `Voltage(...)`, `Current(...)` and the like go in the `annotations` list, and
  are imported from `circuit_diagram`.
- `label_sides={...}` and other settings are given to `draw`. Mappings are added
  to the ones above.
- A netlist row takes the place of the row with that name.

So the first picture under [`side`](#side) is:

```python
from circuit_diagram import Voltage, draw

draw(netlist, placement, "voltage.svg", label_sides=label_sides,
     annotations=[Voltage('R1', 'v', side='below')])
```

## Component labels

A component's own label comes from the netlist's fourth slot, not from here:

```python
('R', 'R1', ('a', 'b'), r'1\,\mathrm{k\Omega}')
```

Labels are LaTeX, typeset to **outlines** rather than SVG `<text>`, so a figure
renders identically wherever it is opened with no font dependency.

### Roman units, italic variables

Set units upright with `\mathrm` and leave variables sloped. That is what the
book does — `k\Omega` and `mA` upright, the *V* of `2V_x` sloped — and it is the
standard convention:

```python compare
('R', 'R1', ('in', 'out'), r'1\,\mathrm{k\Omega}')
('R', 'R1', ('in', 'out'), r'1\,k\Omega')
```

### Chinese and other alphabets

A line of plain Chinese, Japanese or Korean is drawn in a font your computer
has. LaTeX goes on a line of its own:

```python
('R', 'R1', ('a', 'b'), ('電阻', 'R_1'))
```

### More than one line

A label may run to several lines — a value over the power it dissipates, say.
Write it either way:

```python
('R', 'R1', ('a', 'b'), '10\\,\\mathrm{k\\Omega}\nP = 3.6\\,\\mathrm{mW}')
('R', 'R1', ('a', 'b'), (r'10\,\mathrm{k\Omega}', r'P = 3.6\,\mathrm{mW}'))
```

```python compare
('R', 'R1', ('in', 'out'), 'R_1')
('R', 'R1', ('in', 'out'), ('R_1', r'10\,\mathrm{k\Omega}'))
('R', 'R1', ('in', 'out'), None)
```

mathtext has no line break of its own, so each line is typeset separately and
the results stacked `LINE_HEIGHT` ems apart. A blank line takes up its space and
draws nothing.

The lines are flush on the edge facing the component — a label to its right
reads left-aligned, one to its left right-aligned, and one above or below is
centred — so the block always grows away from the symbol. Annotation labels take
several lines too, and a `square`'s box text shrinks to fit as it always did.

### Where a label sits

By default a label goes beside a vertical component and above a horizontal one.
Override per component with `label_sides`:

```python compare
label_sides={'R1': 'above', 'R2': 'right'}
label_sides={'R1': 'below', 'R2': 'left'}
```

Sides are `left`, `right`, `above`, `below`, in figure coordinates. Labels never
rotate with their component — the book always sets them upright.

The page grows to contain labels, so a long one will not be clipped.

### When a label would land on something

A component's label that would sit on another label, an annotation (a mesh
loop, a voltage mark, a current arrow), a network box or a neighbouring symbol
**slides along its own component** until it is clear — up or down an upright
one, left or right a flat one. That is what the book does when a mesh is
crowded. The smallest shift that clears wins; a label that already hits
nothing is never moved, so a figure without collisions draws exactly as it did.

A label also keeps off **wires and other components' leads**, and one that has
moved keeps a little room from what it moved for. Where no short slide clears
it, the label may instead **step straight out** past whatever is in the way, or
go to the **other side** of its component (a side you set with `label_sides` is
kept). If nowhere is clear the label is left where it was, and a `LabelWarning`
says what it is drawn over. Annotation labels themselves are not moved, only
warned about: give them a `side` or an `offset`.

Where the figure is laid out for you, the parts are moved apart until a long
label fits.
Here `R_2` moves down when a mesh loop comes near:

```python compare
label_sides={'R2': 'left'}
Mesh((1.8, 1.5), 'I'), label_sides={'R2': 'left'}
```

To place a label by hand instead, give it an offset `(dx, dy)` in grid units.
An offset turns the slide off for that label. The key is the label's name, as
the SVG ids show:

| key | the label of |
|---|---|
| `"R1"` | component `R1` |
| `"R1-v"` | the `Voltage` on `R1` |
| `"W1-i"` | the `Current` on `W1` |
| `"mesh-2"`, `"note-5"` | an annotation with no component, numbered by its place in the list |

```python compare
label_offsets={'R1': (0, 0)}
label_offsets={'R1': (1, 0)}
label_offsets={'R2': (0, -1)}
```

### Font, size, colour

Every piece of text takes a `TextStyle`:

| field | meaning |
|---|---|
| `size` | the em height, in grid units |
| `font` | `stix` (default), `stixsans`, `cm`, `dejavusans` or `dejavuserif` |
| `color` | any SVG colour |
| `italic` | `False` sets variables upright |

```python compare
text=TextStyle(font='stix')
text=TextStyle(font='stixsans')
text=TextStyle(font='cm')
text=TextStyle(size=0.6)
text=TextStyle(color='red')
text=TextStyle(italic=False)
```

A field left `None` inherits. The layers, each over the one before:

1. the default;
2. the figure's `text=`;
3. `label_styles[name]` for a component's label, or the annotation's own
   `style=`.

```python
draw(netlist, placement, "f.svg",
     text=TextStyle(font='cm'),
     label_styles={'R1': TextStyle(color='#c00000')},
     annotations=[Voltage('R1', 'v', style=TextStyle(size=0.3))])
```

One label, one annotation, or everything:

```python compare
label_styles={'R1': TextStyle(color='red')}
Voltage('R1', 'v', side='below', style=TextStyle(color='red'))
text=TextStyle(color='red')
```

## Voltage across a component

```python
from circuit_diagram import Voltage

annotations = [
    Voltage('R1', 'V_x', side='left'),
    Voltage('R2', 'V_o', side='right'),
]
```

Draws a `+` and a `−` either side of the component with the label between them.

| argument | default | meaning |
|---|---|---|
| `component` | — | the component's name |
| `label` | — | LaTeX; a tuple for several lines |
| `side` | `"left"` | which side the marks go on — see below |
| `span` | `"body"` | how far apart the `+` and `−` sit — see below |
| `offset` | `None` | the column's distance from the component, by hand — see below |
| `plus` | `"p"` | the pin the `+` goes at, `"p"` or `"n"` — see below |
| `style` | `None` | a `TextStyle` for the label |

The `+` and `−` are drawn slimmer than a wire (`ANNOTATION_STROKE`), as the
book draws them.

### `side`

| component | allowed sides |
|---|---|
| upright | `"left"`, `"right"` |
| flat | `"above"`, `"below"` |

```python compare
Voltage('R1', 'v', side='below')
Voltage('R1', 'v', side='above'), label_sides={'R1': 'below'}
```

```python compare
Voltage('R2', 'v', side='left')
Voltage('R2', 'v', side='right'), label_sides={'R2': 'left'}
```

The wrong kind is an error rather than a silently odd drawing. Put the voltage
on the side opposite the component's own label.

### `plus` — the direction

| `plus` | the `+` goes at |
|---|---|
| `"p"` (default) | the component's first pin — the first node in its netlist row |
| `"n"` | its second pin |

By default the reference direction is the one the netlist already fixed, so
the marks cannot contradict the topology: reverse the component in `place` and
the `+` follows. To mark the voltage the other way round without touching the
netlist:

```python compare
Voltage('R2', 'v', side='left', plus='p')
Voltage('R2', 'v', side='left', plus='n')
```

### `span` — how far apart the marks sit

| `span` | where the `+` and `−` sit |
|---|---|
| `"body"` (default) | just past the symbol, however long the segment |
| `"ends"` | `POLARITY_ENDS_INSET` (0.43) in from each end of the whole segment, almost on its terminals |

On a segment too short for the two to differ, `"ends"` never pulls the marks
closer than `"body"` would.

```python compare
Voltage('R2', 'v', side='left', span='body')
Voltage('R2', 'v', side='left', span='ends')
```

### Where the column stands

How far the column of marks and its label stands from the component's
centreline:

| case | distance |
|---|---|
| `offset` given | exactly `offset` grid units, toward `side` |
| a port (`port`, `gport`) | 0: the `+`, the label and the `−` on the line through its rings |
| anything else | clear of the component's own ink by the gap a component's label gets, so a mark on a source stands off its circle |

```python compare
Voltage('R2', 'v', side='left')
Voltage('R2', 'v', side='left', offset=1.5)
```

`offset` puts the column anywhere — in the middle of the square that two
branches make, for one:

```python
Voltage('Rb1', 'V_b', side='right', offset=1.5, span='ends')
```

An offset is a distance on the grid, so `component_scale` scales it with
everything else.

## `Mesh` — a mesh current

```python compare
Mesh((1.5, 1.5), 'I_1')
Mesh((1.5, 1.5), 'I_1', direction='ccw')
Mesh((1.5, 1.5), 'I_1', radius=0.4)
```

A circular arrow with its label inside.

| argument | default | meaning |
|---|---|---|
| `centre` | — | the loop's centre, a grid point |
| `label` | — | LaTeX, drawn inside the loop |
| `direction` | `"cw"` | `"cw"` or `"ccw"` |
| `radius` | `None` | in grid units; `None` is the measured size (`MESH_RADIUS`) |
| `style` | `None` | a `TextStyle` for the label |

**It takes a point**, as `Note` does. A mesh current belongs to a *face* of the
drawing, which is not any one component, so there is no name to hang it on. The art is scaled to the
radius asked for: one filled outline — out along the outer edge, back along the
inner, then the head — rather than a stroked arc, so the head can never point
against the loop it belongs to.

## `Current` — a current's direction

```python
Current('W_top', 'I')                    # midpoint of a wire, pointing p -> n
Current('W_top', 'I', at=1)              # near the wire's left end
Current('R1', 'i_2(t)', at='n')          # on R1's n lead
Current('R1', 'i_2(t)', toward='p', side='right')
```

A small solid triangle on a segment.

| argument | default | meaning |
|---|---|---|
| `segment` | — | any placement name: a wire, or a component |
| `label` | — | LaTeX |
| `at` | `None` | the spot — see the table below |
| `toward` | `None` | which way the arrow points: `"n"` to the second node, `"p"` to the first. Left out, it is chosen for you — see below |
| `side` | `None` | where the label goes: `"left"`, `"right"`, `"above"` or `"below"`; `None` picks the side away from the component's own label |
| `style` | `None` | a `TextStyle` for the label |

**Which way it points.** Leave `toward` out and the arrow runs from the **first
node to the second**. For `('R', 'R1', ('a', 'b'), 'R_1')` that is from `a` to
`b`; on a wire it is from the first point of its placement to the second.

A **current source** already has an arrow inside it, so there the mark copies
that arrow, which points at the first node.

To choose for yourself, on any component or wire:

| write | the arrow points at |
|---|---|
| `toward="n"` | the second node |
| `toward="p"` | the first node |

`at` names a spot, and never a raw number. `1`, `2` and `3` are places on the
drawing; `'p'` and `'n'` are pins:

| `at` | on a wire | on a component |
|---|---|---|
| `1` | a measured inset in from the **upper or left** end — on a diagonal the upper end, so top-right on a top-right → bottom-left wire | the same — lands on the upper or left lead |
| `2` | the midpoint (the default) | **refused**: the body is there |
| `3` | the same inset in from the **lower or right** end | the same — lands on the lower or right lead |
| `'p'` | **refused**: a wire has no pins | centred on the `p` lead |
| `'n'` | **refused** | centred on the `n` lead |

On a wire, then on a component:

```python compare
Current('W1', 'i', at=1)
Current('W1', 'i', at=2)
Current('W1', 'i', at=3)
```

```python compare
Current('R2', 'i', at='p')
Current('R2', 'i', at='n')
```

The other way, and the label moved:

```python compare
Current('W1', 'i')
Current('W1', 'i', toward='p')
Current('W1', 'i', side='above')
```

Which end is "upper or left", whichever way round the segment was written:

- **upright** — the upper end;
- **flat** — the left end;
- **diagonal** — the upper end: on a wire from top-right to bottom-left, `1` is
  at the top-right.

Left unset it is the midpoint of a wire, or, on a component, the lead the arrow
points at — so an arrow never points back into the body it has just left. The
lead's extent comes from `symbols.lead_stop`, the same value that decides where
a lead ends and a body begins, so this stays right for every type.

## `Note` — free text at a point

```python
Note('x', at=(3, 0), side='above')      # a point
Note('x', at='R1.n', side='above')      # the same point, by the pin's name
```

Only the text is drawn.

| argument | default | meaning |
|---|---|---|
| `label` | — | LaTeX; a tuple for several lines |
| `at` | — | a grid point; it moves with `component_scale` |
| `side` | `"center"` | where the text sits against the point — see below |
| `style` | `None` | a `TextStyle` |

| `side` | the text sits |
|---|---|
| `"center"` | centred on the point |
| `"above"`, `"below"`, `"left"`, `"right"` | on that side, a small gap (`NOTE_GAP`) off the point so it clears the wire or dot there |

```python compare
Note('x', at='R1.n', side='above')
Note('x', at='R1.n', side='right')
Note('x', at=(1.5, 1.5))
```

Like a mesh, a note takes a point rather than a name, because what it names
need not be a component. Component labels slide clear of a note like any
annotation's text.

## `Coupling` — mutual inductance

A `K` row draws itself: the label, tied to both coils by an arc — or by a pair
of straight arrows, when they are far apart. The annotation is only needed to
override what it works out, and to ask for the **polarity dots**, which are not
drawn until you say which end of each coil carries one.

```python
('K', 'M1', ('L1', 'L2'), 'M')                 # the netlist row: enough alone

Coupling('M1', dots=('p', 'n'), mark='arc', side='above')      # to say more
```

| argument | default | meaning |
|---|---|---|
| `relation` | — | the `K` row's name |
| `dots` | `None` | the pin each coil's dot sits at, `'p'` or `'n'`. `None` draws no dots: which ends they sit at is the sign of `M`, and a `K` row does not say it |
| `mark` | `None` | `'arc'`, or `'arrows'` for a label with a straight arrow to each coil. `None` picks the arc for coils within about two cells, arrows beyond that |
| `side` | `None` | `'above'`, `'below'`, `'left'` or `'right'`. `None` takes the coils' upper ends, or their left ends where the coils lie flat |
| `label` | `None` | overrides the `K` row's own label |
| `style` | `None` | a `TextStyle` for the label |

These pictures start from two coupled coils:

```python base
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'),   'V_s'),
    ('L', 'L1', ('a', '0'),   'L_1'),
    ('L', 'L2', ('b', 'c'),   'L_2'),
    ('R', 'R1', ('b', 'c'),   'R'),
    ('K', 'M1', ('L1', 'L2'), 'M'),
]
placement = {
    'V1': '(0,0)-(0,3)',  'L1': '(2,0)-(2,3)',
    'L2': '(3.5,0)-(3.5,3)', 'R1': '(5.5,0)-(5.5,3)',
    'W1': '(0,0)-(2,0)',  'W2': '(0,3)-(2,3)',
    'W3': '(3.5,0)-(5.5,0)', 'W4': '(3.5,3)-(5.5,3)',
}
label_sides = {'V1': 'left'}
draw(netlist, placement, "coils.svg", label_sides=label_sides)
```

```python compare
Coupling('M1', dots=('p', 'p'))
Coupling('M1', dots=('p', 'n'))
```

```python compare
Coupling('M1', mark='arrows')
Coupling('M1', side='below')
```

The two coils are always drawn with their bumps turned toward each other,
whichever way round each segment is written: a coil whose bumps would face away
from its partner is mirrored across its own axis. That moves no pin, so `dots`
still names the end each dot sits at — `'p'` is the first end of the coil's
segment. Two coils lying on one line have no side facing each other, and keep
their bumps where they are.

**Each coil's own label goes on the side away from its partner**, since there is
rarely room between them. If the coupling's mark is there already, it takes the
other side. `label_sides` overrides both.

[`figures/coupling.py`](../figures/coupling.py) has 21 circuits to copy from:
transformers, series and parallel coils, tapped windings, three coils, a
resonant link.

The label stands `COUPLING_LABEL_GAP` clear of the arc's crest, so it never
sits on the stroke.
