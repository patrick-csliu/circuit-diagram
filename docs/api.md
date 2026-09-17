# API reference

[← documentation index](index.md)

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
| [Annotations](#annotations) | `Voltage` |
| [The circuit model](#the-circuit-model) | `Circuit`, `Component`, `Net`, `COMPONENT_TYPES` |
| [Geometry](#geometry) | `Placement`, `Point` |
| [The drawing](#the-drawing) | `Drawing` |
| [Errors](#errors) | `NetlistError`, `PlacementError`, `ValidationError`, `SchematicError`, `TopologyError`, `PlanarityError`, `LayoutError`, `RoutingError` |

Coordinates are grid units with `y` growing **downward**, as in SVG. The
solvers work on a grid of 3.

---

## Drawing a figure

### `draw`

```python
draw(netlist, placement=None, path=None, *, title=None, label_sides=None,
     annotations=(), schematic_path=None, scale=54.0, background="#ffffff",
     validate=True) -> Diagram
```

The one-liner. Builds a `Diagram` and writes whichever outputs you name:

| argument | meaning |
|---|---|
| `netlist` | list of `(type, name, nodes, label)` rows — see [input.md](input.md) |
| `placement` | `None` (worked out), a mapping of name → segment (some or all components), or a path to a schematic file whose placement is used |
| `path` | write the SVG here |
| `schematic_path` | write the [schematic](schematic.md) JSON here |
| `title`, `label_sides`, `annotations` | content — as on `Diagram` |
| `scale`, `background`, `validate` | output — as on `Diagram.svg` |

Returns the `Diagram` whether or not anything was written.

```python
draw(netlist, path="fig.svg")                              # the figure
draw(netlist, schematic_path="fig.json")                   # the file
draw(netlist, path="fig.svg", schematic_path="fig.json")   # both
```

### `Diagram`

```python
Diagram(netlist, placement=None, *, title=None, label_sides=None, annotations=())
```

One figure: a netlist, its geometry, and what they render to. The geometry is
resolved in the constructor, choosing the engine from what `placement` holds:

| `placement` | what happens | `.auto` |
|---|---|---|
| `None` or empty | worked out from the netlist alone — every planar circuit draws | `True` |
| names **some** components | those are read as relations; the rest is solved around them | `True` |
| names **every** component | coordinates kept exactly; missing wires added | `False` |
| not a mapping | treated as a path to a schematic file; its `placement` is used | per the above |

See [placement.md](placement.md) for what each engine does.

**Arguments**

| argument | type | meaning |
|---|---|---|
| `netlist` | list of rows | required; see [input.md](input.md#1-netlist) |
| `placement` | mapping, path, or `None` | see the table above |
| `title` | `str` or `None` | written into the SVG `<title>` |
| `label_sides` | `{name: side}` | move a label off its default side. `side` is one of `"left"`, `"right"`, `"above"`, `"below"`. Default is `"right"` for an upright component, `"above"` for a flat one. Ignored for a `square`, whose label is written inside it |
| `annotations` | iterable of `Voltage` | drawn alongside the circuit |

**Raises** (from the constructor)

| error | when |
|---|---|
| `NetlistError` | a malformed netlist row |
| `PlacementError` | a malformed or too-short placement segment |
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
| `label_sides` | `dict` or `None` | as given |
| `annotations` | `tuple` | as given |

**Methods**

| method | returns | meaning |
|---|---|---|
| `problems()` | `list[Issue]` | every disagreement between netlist and drawing; empty when they match; never raises — see [validation.md](validation.md) |
| `check()` | `None` | the same, but raises `ValidationError` |
| `build()` | `Drawing` | positioned primitives, dots, labels; cached |
| `svg(*, scale=54.0, background="#ffffff", validate=True)` | `str` | the SVG document |
| `save(path, **kw)` | `Drawing` | write the SVG; takes `svg`'s keywords |
| `sketch(path=None, **kw)` | `str` | the placement debug view; written to `path` if given — see [below](#debugging-a-placement) |
| `schematic()` | `dict` | the figure as a JSON-ready schematic |
| `save_schematic(path)` | `dict` | write it; returns what was written |

`svg()` arguments:

| argument | default | meaning |
|---|---|---|
| `scale` | `54.0` | SVG user units per grid unit — sets the output's pixel size |
| `background` | `"#ffffff"` | page colour; `None` for transparent |
| `validate` | `True` | raise `ValidationError` on a mismatch; `False` draws anyway |

`svg()` raises `ValueError` if there is nothing to draw.

---

## Schematic files

A schematic is a circuit *and* its geometry in one JSON file. Format and
examples: [schematic.md](schematic.md).

### `save_schematic`

```python
save_schematic(path, netlist, placement=None, *, title=None, label_sides=None,
               annotations=()) -> Diagram
```

Build the figure — working out geometry if `placement` is `None` — and write it
to `path`. Returns the `Diagram`.

### `load_schematic`

```python
load_schematic(source) -> dict
```

Read a schematic. `source` is a path or an already-loaded dict. The result always
has `netlist` and `placement`; `title`, `label_sides` and `annotations` appear
only if present, annotations as `Voltage` objects.

Raises `SchematicError` for a missing file, invalid JSON, a wrong `version`, a
missing key, or an unknown annotation kind.

### `draw_schematic`

```python
draw_schematic(source, path=None, *, sketch=False, **kw) -> Diagram
```

Draw a schematic from a path or dict. `sketch=False` writes the circuit,
`sketch=True` the placement view. Extra keywords go to `Diagram.svg` or
`Diagram.sketch`. Returns the `Diagram` whether or not `path` is given.

---

## Parsing and checking

The steps `Diagram` runs, available on their own.

### `parse_netlist`

```python
parse_netlist(rows) -> Circuit
```

Parse netlist rows. Each row is exactly `(type, name, nodes, label)`: `nodes` a
tuple (or list), `label` a LaTeX string or `None`. Integer node names are
converted to strings; `None` in `nodes` marks an unconnected optional pin.

Raises `NetlistError` for: a row without four slots, an unknown type, the wrong
number of nodes for the type, a duplicate component name, and invalid relation
targets.

### `parse_placement`

```python
parse_placement(entries: dict, circuit: Circuit) -> dict[str, Placement]
```

Parse a placement mapping. Each value is a segment string `"(x1,y1)-(x2,y2)"` or
a pair of points `((x1, y1), (x2, y2))`. The first endpoint is the component's
first pin. A name not in the netlist is a **wire**. Diagonal segments are
allowed.

Raises `PlacementError` for an unreadable segment, a zero-length one, or one
shorter than the component's body.

### `problems`, `check`

```python
problems(circuit: Circuit, placements: dict[str, Placement]) -> list[Issue]
check(circuit: Circuit, placements: dict[str, Placement]) -> None
```

Cross-check a drawing against its netlist. `problems` lists every issue and never
raises; `check` raises `ValidationError` if there are any.

### `Issue`

```python
Issue(kind: str, message: str)
```

One disagreement. `kind` is `"unplaced"`, `"short"`, `"split"` or `"dangling"`;
`message` names the nets, components and points involved. Details:
[validation.md](validation.md#the-issues).

---

## Debugging a placement

### `sketch`

```python
sketch(circuit: Circuit, placements: dict[str, Placement], title=None,
       scale=64.0) -> str
```

An SVG of what the placement *says*: every segment named, endpoints marked, the
grid visible, loose ends ringed, problems captioned. Never validates and never
raises. `Diagram.sketch(path)` is the usual way in.

### `write_sketch`

```python
write_sketch(path, circuit: Circuit, placements: dict[str, Placement], **kw) -> None
```

Write `sketch(...)` to `path`.

---

## Annotations

### `Voltage`

```python
Voltage(component: str, label: str, side: str = "left")
```

A voltage across a component: `+` at its first pin, `−` at its second, and a
LaTeX `label` between them. Anchored to the component **name**, so it moves with
the component. `side` is `"left"` or `"right"` for an upright component, `"above"`
or `"below"` for a flat one; the wrong kind raises `ValueError` when the figure is
built. See [annotations.md](annotations.md).

---

## The circuit model

### `Circuit`

```python
Circuit(components: dict[str, Component], nets: dict[str, Net])
```

Both fields default to empty. You normally get a `Circuit` from `parse_netlist`
or `Diagram.circuit` rather than building one.

| member | meaning |
|---|---|
| `components` | name → `Component`, in netlist order |
| `nets` | net name → `Net` |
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
| `name`, `nodes`, `label` | as in the netlist row |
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
| `two_terminal` | exactly two pins and not a relation |
| `accepts(count)` | whether `count` nodes is legal |

The full table, with pin meanings and what is not yet drawn:
[components.md](components.md).

---

## Geometry

### `Placement`

```python
Placement(name: str, start: Point, end: Point, virtual: bool = False)
```

One segment. `start` is the component's first pin.

| member | meaning |
|---|---|
| `name` | the component or wire name |
| `start`, `end` | the endpoints |
| `virtual` | `True` for a wire — any name not in the netlist, hand-written or generated |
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
| `corners` | rounded-corner fillets |
| `skipped` | components that could not be drawn, e.g. `"U1 (opamp)"` |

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
└── TopologyError
    ├── PlanarityError
    └── LayoutError
```

| error | raised by | when |
|---|---|---|
| `NetlistError` | `parse_netlist`, `Diagram` | a netlist row is malformed |
| `PlacementError` | `parse_placement`, `Diagram` | a segment is malformed, zero-length or too short |
| `ValidationError` | `check`, `Diagram.check`, `Diagram.svg` | the drawing disagrees with the netlist |
| `SchematicError` | `load_schematic`, `draw_schematic`, `Diagram` | a schematic file is missing, invalid, the wrong version, or incomplete |
| `TopologyError` | `Diagram` | a component with more than two connected pins, when geometry must be worked out |
| `PlanarityError` | `Diagram` | the circuit cannot be drawn without a crossing; the message names the components |
| `LayoutError` | `Diagram` | pins that cannot all hold, a self-loop, or a netlist with nothing to lay out |
| `RoutingError` | `Diagram` | every component placed, but a missing wire has no clean route — add it by hand |

---

## What you can and cannot set

Content — `title`, `label_sides`, `annotations` — belongs on the `Diagram`.
Output — `scale`, `background`, `validate` — belongs on `svg()` and `save()`.

Nothing else is a parameter. Palette, proportions, stroke widths, where a lead
meets a body and corner rounding are fixed art — see [art.md](art.md).
