# API reference

[← documentation index](index.md)

For looking things up: every function, argument and default. To learn how to use
them, read the Guide, beginning with [The netlist](netlist.md).

Everything public imports from the package itself, whichever module it lives in:

```python
from circuit_diagram import draw, Diagram, Voltage
```

Signatures below are taken from the code. Every name in
`circuit_diagram.__all__` is documented here, and `help(draw)` lists the same
settings in Python. What a figure gives back when you ask it is under
[Reading a figure](#reading-a-figure).

| group | names |
|---|---|
| [Drawing a figure](#drawing-a-figure) | `draw`, `Diagram`, `save_series` |
| [Schematic files](#schematic-files) | `draw_schematic`, `load_schematic` |
| [Annotations](#annotations) | `Voltage`, `Mesh`, `Current`, `Note`, `Coupling` |
| [Text](#text) | `Label`, `TextStyle` |
| [Placing by object](#op-amps) | `OpAmp`, `Switch`, `Box` |
| [Parts of your own](#parts-of-your-own) | `Part`, `At` |
| [Errors](#errors) | `NetlistError`, `PlacementError`, `ValidationError`, `SchematicError`, `TopologyError`, `PlanarityError`, `LayoutError`, `RoutingError`, `PartError`, `LabelError`, `AnnotationError`, `LabelWarning` |

Coordinates are grid units with `y` growing **downward**, as in SVG. The
solvers work on a grid of 3.

---

## Drawing a figure

### `draw`

```python
draw(netlist, placement=None, path=None, *, arrange=None, title=None, labels=None,
     annotations=None, text=None, component_scale=1.0, parts=None,
     crossing="plain", look="color", schematic_path=None, scale=None,
     background=..., validate=True, grid=False, dpi=None) -> Diagram
```

The one-liner. Builds a `Diagram` and writes whichever outputs you name:

| argument | meaning |
|---|---|
| `netlist` | list of `(type, name, nodes, label)` rows — see [netlist.md](netlist.md) |
| `placement` | `None` (worked out), a mapping of name → segment with every component, or a path to a schematic file: its placement, and its labels, marks and settings where none are given |
| `path` | write the picture here: a `.svg`, `.pdf` or `.png` |
| `schematic_path` | write the [schematic](schematic.md) JSON here |
| `title`, `labels`, `annotations`, `text`, `component_scale`, `parts`, `crossing`, `look` | content — as on `Diagram` |
| `scale`, `background`, `validate`, `grid` | output — as on `Diagram.svg` |
| `dpi` | output — as on `Diagram.save` |

Returns the `Diagram` whether or not anything was written. A notebook draws it
when it is the last value of a cell; in a script, call its `show()`.

```python
draw(netlist, path="fig.svg")                              # the figure
draw(netlist, schematic_path="fig.json")                   # the file
draw(netlist, path="fig.svg", schematic_path="fig.json")   # both
```

### `Diagram`

```python
Diagram(netlist, placement=None, *, arrange=None, title=None, labels=None, annotations=None,
        text=None, component_scale=1.0, parts=None, crossing="plain",
        look="color")
```

One figure: a netlist, its geometry, and what they render to. The geometry is
resolved in the constructor:

| given | what happens | `.auto` |
|---|---|---|
| neither `placement` nor `arrange` | worked out from the netlist alone — every planar circuit draws | `True` |
| `arrange` | hints for some components, read as relations; the rest is solved around them | `True` |
| `placement`, a mapping | every component; coordinates kept exactly; missing wires found | `False` |
| `placement`, a path | a path to a schematic file; its `placement` is used, and what else it holds unless given here | per the above |

See [Placing parts](placement.md) and [Letting it lay out](layout.md).

**Arguments**

| argument | type | meaning |
|---|---|---|
| `netlist` | list of rows | required; see [netlist.md](netlist.md) |
| `placement` | mapping, path, or `None` | see the table above |
| `arrange` | mapping or `None` | hints for a figure that is laid out: a part's name → `"left"`, `"right"` or a segment, of which how it stands and its order count. Not together with `placement`. See [layout.md](layout.md) |
| `title` | `str` or `None` | written into the SVG `<title>` |
| `labels` | `{name: side or Label}` | where single labels go and how they are set: a side, `"left"`, `"right"`, `"above"` or `"below"`, or a [`Label`](#label). Default is `"right"` for an upright component, `"above"` for a flat one |
| `annotations` | iterable of `Voltage`, `Mesh`, `Current`, `Note`, `Coupling` | drawn alongside the circuit |
| `text` | `TextStyle` or `None` | the figure's text style: size, font, colour, italic |
| `crossing` | `str` | how wires that cross unjoined are drawn: `"plain"`, `"gap"` or `"bump"`. See [placement.md](placement.md#wires-that-cross) |
| `look` | `str` | the colours of the whole figure: `"color"`, `"black"` or `"dark"`. See [settings.md](settings.md#colours) |
| `component_scale` | `float > 0` | how dense the grid is against the symbols: coordinates are divided by it when drawn, so `2` halves every coordinate and keeps each symbol the same size. Default `1`. See [settings.md](settings.md#tighter-or-bigger) |
| `parts` | iterable of `Part`, of SVG file names, or a folder | component types of your own: see [`Part`](#part) |

A `placement` may also hold network boxes — `Box` values, placement-only like a
wire. A figure with one must be placed in full, wires included.

**Raises** (from the constructor)

| error | when |
|---|---|
| `NetlistError` | a malformed netlist row |
| `PartError` | `parts` holds two of one name, or a file that cannot be read |
| `PlacementError` | a malformed or too-short placement segment, a malformed `Box`, a component missing from the placement, or a hint in `arrange` that is not one |
| `SchematicError` | `placement` names a schematic file that cannot be read |
| `PlanarityError` | no placement given, and the circuit cannot be drawn without a crossing |
| `LayoutError` | the hints in `arrange` cannot all hold, or a self-loop |
| `TopologyError` | a component with more than two connected pins, when geometry must be worked out |

**Attributes**

| attribute | type | meaning |
|---|---|---|
| `circuit` | `Circuit` | the parsed netlist |
| `placements` | `dict[str, Placement]` | the geometry, wires included — given, completed or worked out |
| `auto` | `bool` | whether a solver produced the geometry |
| `title` | `str` or `None` | as given |
| `labels` | `dict` or `None` | as given |
| `annotations` | `tuple` | as given |
| `boxes` | `dict[str, Box]` | the network boxes found in the placement |
| `text`, `component_scale`, `crossing`, `look` | | as given |

`title`, `labels`, `annotations`, `text`, `component_scale`, `crossing` and `look`
may be changed; the figure is then drawn again. Any other name is an error.

**Methods**

| method | returns | meaning |
|---|---|---|
| `problems()` | `list[Issue]` | every disagreement between netlist and drawing; empty when they match; never raises — see [troubleshooting.md](troubleshooting.md) |
| `check()` | `None` | the same, but raises `ValidationError` |
| `build()` | `Drawing` | positioned primitives, dots, labels; cached until a setting is changed |
| `svg(*, scale=None, background=..., validate=True, grid=False)` | `str` | the SVG document |
| `save(path, *, dpi=None, **kw)` | `Drawing` | write a `.svg`, `.pdf` or `.png`, all of one size on the page; takes `svg`'s keywords. `dpi` is for a `.png` only, the dots to the inch, `300` when left out |
| `show(*, sketch=False, **kw)` | `None` | show the figure without saving it: under the cell in a notebook, in the web browser elsewhere. Takes `svg`'s keywords; those left out are as `draw` was given them. `sketch=True` shows the layout view, and takes `sketch`'s keywords |
| `move(placement)` | the figure | put some parts elsewhere and find its wires again; `placement` is written as for `draw`. Everything else stays, and so do the wires you wrote. `PlacementError` if it cannot be read, and the figure is as it was |
| `sketch(path=None, **kw)` | `str` | the layout view; written to `path` if given — see [below](#the-layout-view) |
| `schematic()` | `dict` | the figure as a JSON-ready schematic |
| `save_schematic(path, *, validate=True)` | `dict` | write it; returns what was written. A drawing that does not match its netlist is an error, and nothing is written; `validate=False` writes it unchecked |

`svg()` arguments. One left out is as `draw` was given it:

| argument | default | meaning |
|---|---|---|
| `scale` | `54.0` | SVG user units per grid unit — sets the output's pixel size. `component_scale` does not change it: symbols stay the same size, the wires shorten |
| `background` | the look's | page colour, written as in [`TextStyle`](#textstyle); `None` for transparent. White, or dark grey for `look="dark"` |
| `grid` | `False` | `True` puts a numbered coordinate grid behind the figure, in the coordinates its placement was written in |
| `validate` | `True` | raise `ValidationError` on a mismatch; `False` draws anyway |

`svg()` raises `ValueError` if there is nothing to draw, or a setting names a
component that is not there.

#### The netlist

Each row is exactly four slots:

| slot | meaning |
|---|---|
| `type` | a component type name — see [components.md](components.md) |
| `name` | unique within the netlist |
| `nodes` | a tuple (or list) of net names, one per pin. Integer names become strings; `None` leaves an optional pin unconnected |
| `label` | a LaTeX string, a tuple of strings for several lines, or `None` for no label; `''` is the same as `None` |

#### The placement

A name that is not in the netlist is a **wire**. Each value takes one of these
forms:

| value | for | example |
|---|---|---|
| a segment string | components and wires | `"(0,0)-(0,3)"` |
| a pair of points | the same | `((0, 0), (0, 3))` |
| a point string or pair | a `gnd`, a `tap`, an `otap`, a `gtap`, or a one-pin part | `"(4,1.5)"` |
| `OpAmp`, `Switch`, `At` | the parts with more pins | `At('(6,3)')` |

The first endpoint is the part's first pin, and diagonal segments are allowed.

#### The layout view

`sketch()` draws what the placement *says*, on a numbered grid. It never
validates and never raises. Its one setting is `scale`, `64.0` SVG user units per
grid unit unless given.

| on it | means |
|---|---|
| a box | a component, with its pins named where there is room; dashed for a port, which joins nothing |
| a strong blue line | a wire you wrote, by name |
| a pale blue line | a wire made for you: an op-amp's or a switch's own lead (`U1~inn`), or one filled in |
| a green tag | a net: one tag for each connected piece, so two tags are a net in two pieces |
| a large dot | a junction |
| a red ring | a loose end, where something is missing |

Hover over a point for its coordinates and pin. For the finished figure on a
grid, with none of the names, use `Diagram.svg(grid=True)`.

---

### `save_series`

```python
save_series(figures: dict, *, scale=None, background=..., validate=True,
            grid=False, dpi=None) -> None
```

Writes several figures on sheets of one size: the smallest that holds them all,
with `(0,0)` in the same place on each. `figures` maps a file name to its
`Diagram`. The other arguments are `save()`'s, for every figure; one left out is as
each figure was drawn with. A series has one `scale`: figures drawn with different
ones need it given here. Nothing is written unless all of them can be drawn. See
[settings.md](settings.md#a-series-of-one-size).

## Schematic files

A schematic is a circuit *and* its geometry in one JSON file. Format and
examples: [schematic.md](schematic.md).

### The file

| key | needed | what it is |
|---|---|---|
| `version` | yes | `2`. Version 1, of circuit-diagram 0.1.0, is still read |
| `netlist` | yes | the rows, as lists |
| `placement` | yes | the mapping you would pass in Python. An `OpAmp`, `Switch`, `At` or `Box` is an object: `{"opamp": {...}}`, `{"switch": {...}}`, `{"part": {...}}`, `{"box": {...}}` |
| `parts` | no | parts of your own that the figure uses |
| `found` | no | the wires in `placement` that were found, not written. Move a part in the file, and they are found again |
| `title`, `component_scale`, `crossing`, `look` | no | as given to `draw` |
| `labels` | no | a side, or an object with `side`, `offset` and `style` |
| `text` | no | a `TextStyle`, as an object of the fields that are set |
| `annotations` | no | objects with a `kind` — `"voltage"`, `"current"`, `"mesh"`, `"note"` or `"coupling"` — and the fields given |

An unknown key, kind or version is refused by name.

### `load_schematic`

```python
load_schematic(source) -> dict
```

Reads a schematic, without drawing it.

| argument | meaning |
|---|---|
| `source` | a path, or an already-loaded dict |

The result is a dict:

| key | present | holds |
|---|---|---|
| `version` | always | the format version, so the dict can be handed back to `load_schematic` or `draw_schematic` |
| `netlist`, `placement` | always | the rows, and the placement (network boxes back as `Box`) |
| `title`, `component_scale`, `crossing`, `look` | if the file has them | as written |
| `found` | if the file has it | a list of wires |
| `labels` | if the file has it | name → a side, or a `Label` |
| `text` | if the file has it | a `TextStyle` |
| `annotations` | if the file has them | a tuple of `Voltage`, `Current`, `Mesh`, `Coupling` and `Note` objects |
| `parts` | if the file has them | a list of `Part` |

Raises `SchematicError` for:

- a missing file or invalid JSON;
- a wrong `version`;
- a missing required key;
- an unknown annotation kind, or a field that kind does not have;
- a key that is not part of the format, or a value of the wrong kind.

### `draw_schematic`

```python
draw_schematic(source, path=None, *, sketch=False, **kw) -> Diagram
```

Draws a schematic. Returns the `Diagram` whether or not `path` is given.

| argument | default | meaning |
|---|---|---|
| `source` | — | a path or a loaded dict, as for `load_schematic` |
| `path` | `None` | write the drawing here |
| `sketch` | `False` | `False` draws the circuit; `True` draws the placement view |
| `**kw` | — | passed on to `Diagram.save` or `Diagram.sketch` |

---

## Annotations

Each takes what it is on, then its label, then its options by name. All take:

| option | default | meaning |
|---|---|---|
| `offset` | `None` | moves the label by hand: `(dx, dy)` in grid units |
| `style` | `None` | a [`TextStyle`](#textstyle) for the label |

A pin is written `"p"`, the first, `"n"`, the second, or by its own name. With its
part in front, as `"R1.n"`, it is the same pin.

### `Voltage`

```python
Voltage(component, label, *, side=None, span="body", distance=None, plus="p",
        offset=None, style=None)
```

A voltage across a component: a `+` at one end, a `−` at the other and a LaTeX
label between them. It is anchored to the component **name**, so it moves with
the component.

| argument | default | meaning |
|---|---|---|
| `component` | — | the component's name |
| `label` | — | LaTeX; a tuple for several lines |
| `side` | `None` | `"left"`/`"right"` for an upright component, `"above"`/`"below"` for a flat one; the wrong kind raises `ValueError` when the figure is built. `None` picks the side the component's own label leaves free |
| `span` | `"body"` | `"body"`: the marks just past the symbol. `"ends"`: almost on the segment's terminals |
| `distance` | `None` | the column's distance from the component's centreline, toward `side`, in grid units. `None` works it out: clear of the component's ink, or on the line through a port's rings |
| `plus` | `"p"` | the pin the `+` goes at |

A component with three or more pins raises `ValueError`: put a `port` between the
two nodes and mark that.

### `Mesh`

```python
Mesh(centre, label, *, direction="cw", radius=None, offset=None, style=None)
```

A mesh current: a circular arrow with its label inside. It takes a point
because a mesh is a face of the drawing, not a component.

| argument | default | meaning |
|---|---|---|
| `centre` | — | the loop's centre, a grid point |
| `label` | — | LaTeX, drawn inside the loop |
| `direction` | `"cw"` | `"cw"` or `"ccw"` |
| `radius` | `None` | the loop's radius in grid units; `None` is the measured art size |

### `Current`

```python
Current(segment, label, *, spot=None, toward=None, side=None, offset=None,
        style=None)
```

A current's direction: a small filled triangle on a wire or a component. See
[annotations.md](annotations.md#current) for the spots.

| argument | default | meaning |
|---|---|---|
| `segment` | — | a placement name: a wire or a component |
| `label` | — | LaTeX |
| `spot` | `None` | `1`/`2`/`3`: near the upper or left end, the middle, near the lower or right end — places on the drawing, whichever way the segment was written. On a diagonal the upper end is first: from top-right to bottom-left, `1` is the top-right. A pin: that lead of a component, and needed on one with three or more pins. `None`: a wire's middle, or the lead the arrow points at |
| `toward` | `None` | which way the arrow points: `"n"` to the second node, `"p"` to the first. `None` runs it from the first node to the second; on a current source it copies the source's own arrow |
| `side` | `None` | where the label goes, by the same rule as `Voltage`'s |

### `Coupling`

```python
Coupling(relation, label=None, *, dots=None, mark=None, side=None, word=None,
         offset=None, style=None)
```

How the link between two coils is drawn: a `K` row's mutual inductance, or a
`T` row's ideal transformer. A row draws its mark and label itself, so this is only needed to override what it works out — or to ask for
the polarity dots, which are not drawn unless `dots` says where.

| argument | default | meaning |
|---|---|---|
| `relation` | — | the `K` or `T` row's name |
| `label` | `None` | overrides the row's label |
| `dots` | `None` | the pin each coil's dot sits at: `("p","p")`, `("p","n")`, …. `None` draws no dots |
| `mark` | `None` | `"arc"`, `"arrows"` or `"core"`. `None` is the core for a `T`; for a `K` it picks by how far apart the coils are. Coils that do not stand side by side get no core |
| `side` | `None` | `"above"`, `"below"`, `"left"` or `"right"` |
| `word` | `None` | the word at the other end of a core: "Ideal" for a `T`; `""` leaves it out |

### `Note`

```python
Note(at, label, *, side="center", offset=None, style=None)
```

Free text at a point — a node's name, say. Nothing but the text is drawn.

| argument | default | meaning |
|---|---|---|
| `at` | — | a grid point, or a pin, as `"R1.p"` |
| `label` | — | LaTeX; a tuple for several lines |
| `side` | `"center"` | `"center"` centres the text on the point; `"above"`, `"below"`, `"left"`, `"right"` set it on that side with a small gap |

## Text

### `Label`

```python
Label(side=None, *, offset=None, style=None)
```

How one component's label is placed and set, in `labels={"R1": Label(...)}`. A side
alone needs none: `labels={"R1": "below"}`.

| argument | default | meaning |
|---|---|---|
| `side` | `None` | `"left"`/`"right"` of an upright component, `"above"`/`"below"` a flat one; any for one that is slanted or placed by an object. A `square`'s label is inside it, and has no side |
| `offset` | `None` | `(dx, dy)` in grid units. A label given one is not moved out of the way by itself |
| `style` | `None` | a `TextStyle`, over the figure's `text` |

### `TextStyle`

```python
TextStyle(size=None, font=None, color=None, italic=None)
```

How text is set. A field left `None` inherits.

| field | meaning |
|---|---|
| `size` | the em height, in grid units |
| `font` | `"stix"` (default), `"stixsans"`, `"cm"`, `"dejavusans"` or `"dejavuserif"` |
| `color` | a colour: `"#c00000"`, `"red"` or `"rgb(192,0,0)"` |
| `italic` | `False` sets variables upright |

Styles layer, each over the one before:

1. the default;
2. the figure's `text`;
3. the `style` of a component's `Label`, or of an annotation.

## Op-amps

### `OpAmp`

```python
OpAmp(at, inp=None, inn=None, out=None, cc=None, ee=None,
      flip=False, facing="right")
```

Goes in the placement in place of a segment: an op-amp's five pins do not fit on
two endpoints. Every point is `"(x,y)"` or `(x, y)`.

Its pins can be named wherever a placement takes a coordinate, as any
component's can: `"(0,U1.inn)"` is level with a pin and `"U1.inn"` is the pin. See [placement.md](placement.md#use-a-pins-name-for-its-point).

| argument | default | meaning |
|---|---|---|
| `at` | — | the triangle's centre |
| `inp`, `inn`, `out` | `None` | the point that pin's wire runs to; `None` leaves the pin where the art puts it |
| `cc`, `ee` | `None` | the same for the supply rails, whose stubs are drawn whenever the netlist connects them |
| `flip` | `False` | `True` puts the `−` input on top. The supplies do not move: `cc` stays on the upper side |
| `facing` | `"right"` | `"left"` turns the triangle round |

The leads are generated as ordinary wires, so validation, junction dots and
corner rounding treat them as such. A figure with an op-amp must be placed in
full.

## Two-way switches

### `Switch`

```python
Switch(at, p=None, a=None, b=None, to="a", facing="right")
```

Goes in the placement in place of a segment, for a `switch` with all three pins.
Every point is `"(x,y)"` or `(x, y)`.

| argument | default | meaning |
|---|---|---|
| `at` | — | the symbol's centre |
| `p`, `a`, `b` | `None` | the point that pin's wire runs to; `None` leaves the contact where the art puts it |
| `to` | `"a"` | the throw the blade rests on, `"a"` or `"b"`; changes the drawing only |
| `facing` | `"right"` | which way the throws point: `"right"`, `"left"`, `"up"` or `"down"` |

`a` is the upper throw, or the left one facing up or down. The leads are
ordinary wires, as an op-amp's are, and a figure with one must be placed in full.

## Parts of your own

A component type drawn by the user. [Make your own part](parts.md) is the guide.

### `Part`

```python
Part(name, pins, path=None, solid=None, width=10, height=10,
     like=None, color=None, replace=False, upright=None)
```

| argument | meaning |
|---|---|
| `name` | the type's name in a netlist row |
| `pins` | `{name: (x, y)}`, in the row's order, each where its wire touches the edge of the page. Two opposite each other belong in the middle of the left and the right edge |
| `path`, `solid` | SVG path data, drawn as lines and filled in; at least one |
| `width`, `height` | the page, in drawing units: ten are one grid unit |
| `like` | `"gnd"` or `"supply"` for one pin, `"V"` for two opposite each other |
| `color` | a colour, as in [`TextStyle`](#textstyle); black if left out |
| `replace` | `True` to take over a built-in type's shape |
| `upright` | path data that stays level however the part is turned, such as a letter: one mark, or a list of them. `{"solid": ...}` is a filled one |

| | |
|---|---|
| `Part.load(file, *, name=None, like=None, color=None, width=None, replace=None)` | from an SVG file, named after it unless `name` is given |
| `Part.from_svg(name, svg, *, like=None, color=None, width=None, replace=None)` | from SVG code |
| `Part.template(file, pins=2, width=10, height=10)` | write a starter file; one that exists is left alone, with an error. Returns the path |
| `show()` | show the part with its pins marked, beside built-in symbols |

Raises `PartError`, naming the rule that is broken.

### `At`

```python
At(at, *, facing='right', flip=False, **wires)
```

Places a part of your own with three or more pins, or with two that are not
opposite each other. `at` is the middle of its drawing; each pin's name is a
keyword, for the point that pin's wire runs to. `facing` is `'right'`, `'left'`,
`'up'` or `'down'`: where the drawing's right-hand side points. Its top stays at the
top, or goes to the left when it faces up or down, unless `flip` swaps it with the
foot.

---

## Network boxes

### `Box`

```python
Box(left=None, right=None, top=None, bottom=None, label=None, style=None,
    fill=None, depth=None)
```

A labelled rectangle standing for a network, written only in the placement. It
joins no nets; each terminal must have a wire or component ending on it.

| argument | default | meaning |
|---|---|---|
| `left`, `right`, `top`, `bottom` | `None` | a port on that side: the segment between its two terminal points. Give at least one |
| `label` | `None` | LaTeX, fitted inside the box; a tuple for several lines |
| `style` | `None` | a `TextStyle` for the label |
| `fill` | `None` | the fill colour; `None` is white, `style.BOX_GREY` a flat grey |
| `depth` | `None` | how far the box stands off a port with no opposite port; `None` is `BOX_DEPTH` |

The box spans between opposite ports and overhangs the terminals by
`BOX_MARGIN`.

```python
placement = {..., 'N': Box(left='(4,0)-(4,3)', right='(5.5,0)-(5.5,3)',
                           label='N')}
```

---

## Reading a figure

A figure can be asked what is in it. These are its answers, not things to import
or to build:

| from | you get |
|---|---|
| `figure.circuit` | a [circuit](#a-circuit): the parts and the nets |
| `figure.circuit['R1']` | one [part](#a-part) |
| `figure.circuit.nets['a']` | one [net](#a-net) |
| `figure.placements['R1']` | [where a part or a wire is](#where-a-part-is) |
| `figure.problems()` | a list of [problems](#a-problem) |
| `figure.build()` | [everything drawn](#what-is-drawn) |

### A circuit

| member | meaning |
|---|---|
| `components` | name → `Component`, in netlist order |
| `nets` | net name → `Net` |
| `types` | the types of your own the figure was given, by name |
| `placeable` | components with geometry — everything but relations |
| `relations` | components that name other components, e.g. `K` |
| `of_type(type_name)` | the components of one type |
| `circuit[name]` | the component; `KeyError` if absent |

### A part

| member | meaning |
|---|---|
| `type` | its `ComponentType` |
| `name`, `nodes`, `label` | as in the netlist row; a label of several lines is a tuple |
| `pins` | pin names in play, e.g. `("p", "n")` |
| `connected_pins` | pins attached to a net (optional pins given as `None` excluded) |
| `is_relation` | whether it names components rather than nets |
| `net_of(pin)` | the net on a pin; `KeyError` for no such pin |

Its `type` has:

| member | meaning |
|---|---|
| `name` | the type name used in a netlist row |
| `pins` | every pin, in netlist order |
| `optional_pins` | trailing pins that may be omitted |
| `required_pins` | `pins` minus the optional ones |
| `color` | its stroke colour |
| `relation` | `True` for types naming components (`K`) |
| `accepts(count)` | whether `count` nodes is legal |

The types there are: [components.md](components.md).

### A net

| member | meaning |
|---|---|
| `name` | the net name |
| `connections` | `(component, pin)` pairs attached to it |
| `degree` | how many pins attach |

### Where a part is

One segment. `start` is the part's first pin.

| member | meaning |
|---|---|
| `name` | the component or wire name |
| `start`, `end` | the endpoints |
| `virtual` | `True` for a wire — any name not in the netlist, hand-written or generated |
| `spec` | the `OpAmp`, `Switch` or `At` it was placed by, if any |
| `hung` | `True` for a one-pin symbol placed at a point, whose stem is worked out |
| `length` | segment length |
| `angle` | direction from `start` to `end`, in **radians** |
| `endpoints()` | `(start, end)` |

A point has:

| member | meaning |
|---|---|
| `x`, `y` | coordinates, `y` downward |
| `distance(other)` | Euclidean distance |
| `key()` | a quantised identity, so coincident points compare equal |
| `str(point)` | `"(x,y)"` |

### A problem

One disagreement between the drawing and its netlist.

| field | meaning |
|---|---|
| `kind` | `"unplaced"`, `"short"`, `"split"`, `"dangling"`, `"overlap"`, `"no way"` or `"scale"` — see [troubleshooting.md](troubleshooting.md) |
| `message` | names the nets, components and points involved |

### What is drawn

| field | meaning |
|---|---|
| `items` | one `Placed` per segment: `name`, `primitives`, centre `cx`/`cy`, and `angle` in **degrees**, clockwise |
| `dots` | junction dots |
| `labels` | typeset labels as `PlacedText`: `name`, outline path `d`, position `x`/`y`, ink box `bx`/`by`/`bw`/`bh` |
| `overlay` | annotation strokes |
| `marks` | the boxes those strokes fill, which labels keep clear of |
| `corners` | rounded-corner fillets |
| `skipped` | anything that could not be drawn. Every component type has a symbol, so this is normally empty |

Useful for reporting — `len(drawing.items)`, `drawing.skipped` — rather than for
building on.

---

## Errors

All are `ValueError` subclasses, so `except ValueError` catches any of them.

```
ValueError
├── NetlistError
├── PlacementError
├── ValidationError
├── SchematicError
├── RoutingError
├── PartError
├── LabelError
├── AnnotationError
└── TopologyError
    ├── PlanarityError
    └── LayoutError
```

A mistake in a label or an annotation is found when the figure is drawn — by
`svg`, `save`, `show` or `build` — not when the `Diagram` is made. So is a mistake
in a style or a side, which is a plain `ValueError`, as is a `scale` that is not a positive number, a colour
that is not one, and a file name ending in `.jpg` or another format a
figure is not written as.

One thing is said as a **warning**, and the figure is still drawn: a
`LabelWarning`, when a label is drawn over something with nowhere clear to put
it. It is a `UserWarning`, importable from `circuit_diagram`.

| error | raised by | when |
|---|---|---|
| `NetlistError` | `Diagram` | a netlist row does not have four slots, its type is unknown or takes another number of nodes, a name is used twice, or a `K` or `T` names what is not a coil |
| `PlacementError` | `Diagram` | a segment is malformed, zero-length or too short, or a wire would run back through its op-amp, switch or part |
| `ValidationError` | `Diagram.check`, `Diagram.svg`, and every way of saving | the drawing disagrees with the netlist |
| `SchematicError` | `load_schematic`, `draw_schematic`, `Diagram` | a schematic file is missing, invalid, the wrong version, or incomplete |
| `TopologyError` | `Diagram` | a component with more than two connected pins, when geometry must be worked out |
| `PlanarityError` | `Diagram` | the circuit cannot be laid out without a crossing; the message names the components |
| `LayoutError` | `Diagram` | pins that cannot all hold, a self-loop, or a netlist with nothing to lay out |
| `RoutingError` | `Diagram.check`, `Diagram.svg`, and every way of saving | every component placed, but there is no way for a wire that is needed; the message names its two pins |
| `LabelError` | `Diagram.svg` | a label is not LaTeX that can be set |
| `AnnotationError` | `Diagram.svg` | a mark names a part or a pin that is not in the figure |
| `PartError` | `Part`, `Diagram` | a part of your own breaks a rule, or its file cannot be read; the message says which and what to do |

---

## What you can and cannot set

Content — `title`, `labels`, `annotations`, `text`, `parts`, `component_scale`,
`crossing` and `look` — belongs on the `Diagram`. Output — `scale`, `background`,
`grid`, `validate` — belongs on `svg()` and `save()`, and `dpi` on `save()`.

Each is shown side by side in [settings.md](settings.md).

Nothing else is a parameter. The colour of each part, proportions, stroke widths, where a lead
meets a body and corner rounding are fixed art — see [art.md](art.md). Text is
the exception, because figures differ in how they set it.
