# API reference

[← documentation index](index.md)

For looking things up: every function, argument and default. To learn how to use
them, read the Guide, beginning with [The netlist](netlist.md).

Everything public imports from the package itself, whichever module it lives in:

```python
from circuit_diagram import draw, Diagram, Voltage, save_schematic
```

Signatures below are taken from the code. Every name in
`circuit_diagram.__all__` is documented here.

| group | names |
|---|---|
| [Drawing a figure](#drawing-a-figure) | `draw`, `Diagram` |
| [Schematic files](#schematic-files) | `save_schematic`, `load_schematic`, `draw_schematic` |
| [Parsing and checking](#parsing-and-checking) | `parse_netlist`, `parse_placement`, `problems`, `check`, `Issue` |
| [Debugging a placement](#debugging-a-placement) | `sketch`, `write_sketch` |
| [Annotations](#annotations) | `Voltage`, `Mesh`, `Current`, `Note`, `Coupling` |
| [Text](#text) | `Label`, `TextStyle` |
| [Placing by object](#op-amps) | `OpAmp`, `Switch`, `Box` |
| [Parts of your own](#parts-of-your-own) | `Part`, `At` |
| [The circuit model](#the-circuit-model) | `Circuit`, `Component`, `Net`, `COMPONENT_TYPES` |
| [Geometry](#geometry) | `Placement`, `Point` |
| [The drawing](#the-drawing) | `Drawing` |
| [Errors](#errors) | `NetlistError`, `PlacementError`, `ValidationError`, `SchematicError`, `TopologyError`, `PlanarityError`, `LayoutError`, `RoutingError`, `PartError`, `LabelError`, `AnnotationError`, `LabelWarning` |

Coordinates are grid units with `y` growing **downward**, as in SVG. The
solvers work on a grid of 3.

---

## Drawing a figure

### `draw`

```python
draw(netlist, placement=None, path=None, *, title=None, labels=None,
     annotations=(), text=None, component_scale=1.0, parts=None,
     crossing="plain", schematic_path=None, scale=None,
     background="#ffffff", validate=True, grid=False) -> Diagram
```

The one-liner. Builds a `Diagram` and writes whichever outputs you name:

| argument | meaning |
|---|---|
| `netlist` | list of `(type, name, nodes, label)` rows — see [netlist.md](netlist.md) |
| `placement` | `None` (worked out), a mapping of name → segment (some or all components), or a path to a schematic file: its placement, and its labels, marks and settings where none are given |
| `path` | write the SVG here |
| `schematic_path` | write the [schematic](schematic.md) JSON here |
| `title`, `labels`, `annotations`, `text`, `component_scale`, `parts`, `crossing` | content — as on `Diagram` |
| `scale`, `background`, `validate`, `grid` | output — as on `Diagram.svg` |

Returns the `Diagram` whether or not anything was written. A notebook draws it
when it is the last value of a cell; in a script, call its `show()`.

```python
draw(netlist, path="fig.svg")                              # the figure
draw(netlist, schematic_path="fig.json")                   # the file
draw(netlist, path="fig.svg", schematic_path="fig.json")   # both
```

### `Diagram`

```python
Diagram(netlist, placement=None, *, title=None, labels=None, annotations=(),
        text=None, component_scale=1.0, parts=None, crossing="plain")
```

One figure: a netlist, its geometry, and what they render to. The geometry is
resolved in the constructor, choosing the engine from what `placement` holds:

| `placement` | what happens | `.auto` |
|---|---|---|
| `None` or empty | worked out from the netlist alone — every planar circuit draws | `True` |
| names **some** components | those are read as relations; the rest is solved around them | `True` |
| names **every** component | coordinates kept exactly; missing wires added | `False` |
| not a mapping | treated as a path to a schematic file; its `placement` is used, and what else it holds unless given here | per the above |

See [Placing parts](placement.md) and [Letting it lay out](layout.md).

**Arguments**

| argument | type | meaning |
|---|---|---|
| `netlist` | list of rows | required; see [netlist.md](netlist.md) |
| `placement` | mapping, path, or `None` | see the table above |
| `title` | `str` or `None` | written into the SVG `<title>` |
| `labels` | `{name: side or Label}` | where single labels go and how they are set: a side, `"left"`, `"right"`, `"above"` or `"below"`, or a [`Label`](#label). Default is `"right"` for an upright component, `"above"` for a flat one |
| `annotations` | iterable of `Voltage`, `Mesh`, `Current`, `Note`, `Coupling` | drawn alongside the circuit |
| `text` | `TextStyle` or `None` | the figure's text style: size, font, colour, italic |
| `crossing` | `str` | how wires that cross unjoined are drawn: `"plain"`, `"gap"` or `"bump"`. See [placement.md](placement.md#wires-that-cross) |
| `component_scale` | `float > 0` | how dense the grid is against the symbols: coordinates are divided by it when drawn, so `2` halves every coordinate and keeps each symbol the same size. Default `1`. See [settings.md](settings.md#tighter-or-bigger) |
| `parts` | iterable of `Part`, of SVG file names, or a folder | component types of your own: see [`Part`](#part) |

A `placement` may also hold network boxes — `Box` values, placement-only like a
wire. A figure with one must be placed in full, wires included.

**Raises** (from the constructor)

| error | when |
|---|---|
| `NetlistError` | a malformed netlist row |
| `PartError` | `parts` holds two of one name, or a file that cannot be read |
| `PlacementError` | a malformed or too-short placement segment, a malformed `Box`, or a `Box` without the whole placement |
| `SchematicError` | `placement` names a schematic file that cannot be read |
| `PlanarityError` | no placement given, and the circuit cannot be drawn without a crossing |
| `LayoutError` | a partial placement's pins cannot all be honoured, or a self-loop |
| `TopologyError` | a component with more than two connected pins, when geometry must be worked out |
| `RoutingError` | every component placed, but a missing wire has no clean straight or L route |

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
| `text`, `component_scale`, `crossing` | | as given |

`title`, `labels`, `annotations`, `text`, `component_scale` and `crossing` may be
changed; the figure is then drawn again. Any other name is an error.

**Methods**

| method | returns | meaning |
|---|---|---|
| `problems()` | `list[Issue]` | every disagreement between netlist and drawing; empty when they match; never raises — see [troubleshooting.md](troubleshooting.md) |
| `check()` | `None` | the same, but raises `ValidationError` |
| `build()` | `Drawing` | positioned primitives, dots, labels; cached until a setting is changed |
| `svg(*, scale=None, background="#ffffff", validate=True, grid=False)` | `str` | the SVG document |
| `save(path, **kw)` | `Drawing` | write the SVG; takes `svg`'s keywords |
| `show(*, sketch=False, **kw)` | `None` | show the figure without saving it: under the cell in a notebook, in the web browser elsewhere. Takes `svg`'s keywords; those left out are as `draw` was given them. `sketch=True` shows the layout view, and takes `sketch`'s keywords |
| `sketch(path=None, **kw)` | `str` | the layout view; written to `path` if given — see [below](#debugging-a-placement) |
| `schematic()` | `dict` | the figure as a JSON-ready schematic |
| `save_schematic(path, *, validate=True)` | `dict` | write it; returns what was written. A drawing that does not match its netlist is an error, and nothing is written; `validate=False` writes it unchecked |

`svg()` arguments. One left out is as `draw` was given it:

| argument | default | meaning |
|---|---|---|
| `scale` | `54.0` | SVG user units per grid unit — sets the output's pixel size. `component_scale` does not change it: symbols stay the same size, the wires shorten |
| `background` | `"#ffffff"` | page colour, written as in [`TextStyle`](#textstyle); `None` for transparent |
| `grid` | `False` | `True` puts a numbered coordinate grid behind the figure, in the coordinates its placement was written in |
| `validate` | `True` | raise `ValidationError` on a mismatch; `False` draws anyway |

`svg()` raises `ValueError` if there is nothing to draw, or a setting names a
component that is not there.

---

### `save_series`

```python
save_series(figures: dict, *, scale=None, background="#ffffff", validate=True,
            grid=False) -> None
```

Writes several figures on sheets of one size: the smallest that holds them all,
with `(0,0)` in the same place on each. `figures` maps a file name to its
`Diagram`. The other arguments are `svg()`'s, for every figure. Nothing is written
unless all of them can be drawn. See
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
| `title`, `component_scale`, `crossing` | no | as given to `draw` |
| `labels` | no | a side, or an object with `side`, `offset` and `style` |
| `text` | no | a `TextStyle`, as an object of the fields that are set |
| `annotations` | no | objects with a `kind` — `"voltage"`, `"current"`, `"mesh"`, `"note"` or `"coupling"` — and the fields given |

An unknown key, kind or version is refused by name.

### `save_schematic`

```python
save_schematic(path, netlist, placement=None, *, title=None, labels=None,
               annotations=(), validate=True, **dress) -> Diagram
```

Builds the figure and writes it to `path`. Returns the `Diagram`.

| argument | default | meaning |
|---|---|---|
| `path` | — | where the JSON is written |
| `netlist` | — | the netlist rows |
| `placement` | `None` | as for `Diagram`; `None` works the geometry out first |
| `title`, `labels`, `annotations` | `None`, `None`, `()` | as for `Diagram` |
| `validate` | `True` | `False` writes a drawing that does not match its netlist |
| `**dress` | — | `text`, `component_scale`, `parts`, `crossing`, as for `Diagram` |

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
| `title`, `component_scale`, `crossing` | if the file has them | as written |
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
| `**kw` | — | passed on to `Diagram.svg` or `Diagram.sketch` |

---

## Parsing and checking

The steps `Diagram` runs, available on their own.

### `parse_netlist`

```python
parse_netlist(rows, parts=None) -> Circuit
```

Parses netlist rows. `parts` are types of your own, as for `Diagram`. Each row is exactly four slots:

| slot | meaning |
|---|---|
| `type` | a component type name — see [components.md](components.md) |
| `name` | unique within the netlist |
| `nodes` | a tuple (or list) of net names, one per pin. Integer names become strings; `None` leaves an optional pin unconnected |
| `label` | a LaTeX string, a tuple of strings for several lines, or `None` for no label; `''` is the same as `None` |

Raises `NetlistError` for:

- a row without four slots;
- an unknown type;
- the wrong number of nodes for the type;
- a duplicate component name;
- a relation (`K`) naming components that are missing or of the wrong type.

### `parse_placement`

```python
parse_placement(entries: dict, circuit: Circuit) -> dict[str, Placement]
```

Parses a placement mapping. A name not in the netlist is a **wire**. Each value
takes one of these forms:

| value | for | example |
|---|---|---|
| a segment string | components and wires | `"(0,0)-(0,3)"` |
| a pair of points | the same | `((0, 0), (0, 3))` |
| a point string or pair | a `gnd`, a `tap`, a `gtap`, or a one-pin part | `"(4,1.5)"` |
| `OpAmp`, `Switch`, `At` | the parts with more pins | `At('(6,3)')` |

The first endpoint is the component's first pin, and diagonal segments are
allowed. A network `Box` is handled by `Diagram`, which takes it out of the
mapping before this is called.

Raises `PlacementError` for:

- an unreadable value;
- a zero-length segment;
- a segment shorter than the component's body;
- a point given for a part with two ends, or a segment given for a tap;
- a wire that would run back through its op-amp, switch or part.

### `problems`, `check`

```python
problems(circuit: Circuit, placements: dict[str, Placement],
         boxes: dict | None = None) -> list[Issue]
check(circuit: Circuit, placements: dict[str, Placement],
      boxes: dict | None = None) -> None
```

Cross-checks a drawing against its netlist.

| argument | meaning |
|---|---|
| `circuit` | the parsed netlist |
| `placements` | the parsed placement, wires included |
| `boxes` | the network boxes, name → `Box`, if the figure has any |

- `problems` lists every issue and never raises.
- `check` raises `ValidationError` if there are any.

### `Issue`

```python
Issue(kind: str, message: str)
```

One disagreement between the drawing and its netlist.

| field | meaning |
|---|---|
| `kind` | `"unplaced"`, `"short"`, `"split"`, `"dangling"` or `"scale"` — see [troubleshooting.md](troubleshooting.md) |
| `message` | names the nets, components and points involved |

---

## Debugging a placement

### `sketch`

```python
sketch(circuit: Circuit, placements: dict[str, Placement], title=None,
       scale=64.0, boxes=None, generated=()) -> str
```

An SVG of what the placement *says*, on a numbered grid. It never validates and
never raises. `Diagram.sketch(path)` is the usual way in.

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

| argument | default | meaning |
|---|---|---|
| `circuit`, `placements` | — | as for `problems` |
| `title` | `None` | a caption for the sketch |
| `scale` | `64.0` | SVG user units per grid unit |
| `boxes` | `None` | network boxes, drawn as outlines |
| `generated` | `()` | names of wires to draw pale, besides the leads that always are; `Diagram.sketch` passes the ones it filled in |

### `write_sketch`

```python
write_sketch(path, circuit: Circuit, placements: dict[str, Placement], **kw) -> None
```

Writes `sketch(...)` to `path`; `**kw` are `sketch`'s keywords.

---

## Annotations

Each takes what it is on, then its label, then its options by name. All take:

| option | default | meaning |
|---|---|---|
| `offset` | `None` | moves the label by hand: `(dx, dy)` in grid units |
| `style` | `None` | a [`TextStyle`](#textstyle) for the label |

A pin is written `"p"`, the first, `"n"`, the second, or by its own name.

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

## The circuit model

### `Circuit`

```python
Circuit(components: dict[str, Component], nets: dict[str, Net],
        types: dict[str, ComponentType])
```

The fields default to empty. You normally get a `Circuit` from `parse_netlist`
or `Diagram.circuit` rather than building one.

| member | meaning |
|---|---|
| `components` | name → `Component`, in netlist order |
| `nets` | net name → `Net` |
| `types` | the types of your own the figure was given, by name |
| `placeable` | components with geometry — everything but relations |
| `relations` | components that name other components, e.g. `K` |
| `of_type(type_name)` | the components of one type |
| `circuit[name]` | the component; `KeyError` if absent |

### `Component`

```python
Component(type: ComponentType, name: str, nodes: tuple[str | None, ...], label: str | None = None)
```

| member | meaning |
|---|---|
| `type` | its `ComponentType` |
| `name`, `nodes`, `label` | as in the netlist row; a label of several lines is a tuple |
| `pins` | pin names in play, e.g. `("p", "n")` |
| `connected_pins` | pins attached to a net (optional pins given as `None` excluded) |
| `is_relation` | whether it names components rather than nets |
| `net_of(pin)` | the net on a pin; `KeyError` for no such pin |

### `Net`

```python
Net(name: str, connections: list[tuple[str, str]])
```

| member | meaning |
|---|---|
| `name` | the net name |
| `connections` | `(component, pin)` pairs attached to it |
| `degree` | how many pins attach |

### `COMPONENT_TYPES`

`dict[str, ComponentType]` — every known type, keyed by name. Each
`ComponentType` has:

| member | meaning |
|---|---|
| `name` | the type name used in a netlist row |
| `pins` | every pin, in netlist order |
| `optional_pins` | trailing pins that may be omitted |
| `required_pins` | `pins` minus the optional ones |
| `color` | its stroke colour |
| `relation` | `True` for types naming components (`K`) |
| `accepts(count)` | whether `count` nodes is legal |

The full table, with pin meanings and what is not yet drawn:
[components.md](components.md).

---

## Geometry

### `Placement`

```python
Placement(name: str, start: Point, end: Point, virtual: bool = False,
          spec=None, hung: bool = False)
```

One segment. `start` is the component's first pin.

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

### `Point`

```python
Point(x: float, y: float)
```

| member | meaning |
|---|---|
| `x`, `y` | coordinates, `y` downward |
| `distance(other)` | Euclidean distance |
| `key()` | a quantised identity, so coincident points compare equal |
| `str(point)` | `"(x,y)"` |

---

## The drawing

### `Drawing`

What `Diagram.build()` returns: everything positioned, ready to render.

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
that is not one, and a file name ending in `.png`, `.pdf` or another format a
figure is not written as.

One thing is said as a **warning**, and the figure is still drawn: a
`LabelWarning`, when a label is drawn over something with nowhere clear to put
it. It is a `UserWarning`, importable from `circuit_diagram`.

| error | raised by | when |
|---|---|---|
| `NetlistError` | `parse_netlist`, `Diagram` | a netlist row is malformed |
| `PlacementError` | `parse_placement`, `Diagram` | a segment is malformed, zero-length or too short |
| `ValidationError` | `check`, `Diagram.check`, `Diagram.svg` | the drawing disagrees with the netlist |
| `SchematicError` | `load_schematic`, `draw_schematic`, `Diagram` | a schematic file is missing, invalid, the wrong version, or incomplete |
| `TopologyError` | `Diagram` | a component with more than two connected pins, when geometry must be worked out |
| `PlanarityError` | `Diagram` | the circuit cannot be laid out without a crossing; the message names the components |
| `LayoutError` | `Diagram` | pins that cannot all hold, a self-loop, or a netlist with nothing to lay out |
| `RoutingError` | `Diagram` | every component placed, but a missing wire has no clean route — add it by hand |
| `LabelError` | `Diagram.svg` | a label is not LaTeX that can be set |
| `AnnotationError` | `Diagram.svg` | a mark names a part or a pin that is not in the figure |
| `PartError` | `Part`, `Diagram` | a part of your own breaks a rule, or its file cannot be read; the message says which and what to do |

---

## What you can and cannot set

Content — `title`, `labels`, `annotations`, `text`, `parts` and
`component_scale` — belongs on the `Diagram`. Output — `scale`, `background`,
`grid`, `validate` — belongs on `svg()` and `save()`.

Each is shown side by side in [settings.md](settings.md).

Nothing else is a parameter. Palette, proportions, stroke widths, where a lead
meets a body and corner rounding are fixed art — see [art.md](art.md). Text is
the exception, because figures differ in how they set it.
