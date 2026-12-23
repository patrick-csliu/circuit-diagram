# Schematics

[← documentation index](index.md)

A **placement** is geometry: which segment each component occupies. A
**schematic** is a circuit *and* its geometry, written to one JSON file — so it
draws on its own, and so a worked-out layout survives the process that found it.

The distinction is the whole reason for the second word. A placement cannot draw
a circuit, because what makes `R1` a resistor is the netlist, not its
coordinates.

## The format

```json
{
  "version": 1,
  "title": "Josephson parametric amplifier",
  "netlist": [
    ["port", "P1", ["1", "0"], "P"],
    ["R", "R1", ["1", "0"], "R"],
    ["C", "C1", ["1", "2"], "C_c"]
  ],
  "placement": {
    "P1": "(0,0)-(0,3)",
    "R1": "(3,0)-(3,3)",
    "C1": "(3,0)-(6,0)",
    "W_net0_0": "(0,3)-(9,3)"
  },
  "label_sides": {"R1": "left"},
  "annotations": [
    {"kind": "voltage", "component": "R1", "label": "v_1", "side": "left"}
  ]
}
```

| key | required | what it is |
|---|---|---|
| `version` | yes | checked on load, so a later format change fails by name |
| `parts` | no | the [types of your own](parts.md) the figure uses, each with its shape |
| `netlist` | yes | the rows of [input.md](input.md), as JSON arrays |
| `placement` | yes | **exactly** the mapping you would pass in Python |
| `title` | no | the figure's title |
| `component_scale` | no | how dense the grid is against the art; see [api.md](api.md#diagram) |
| `label_sides` | no | labels moved off their default side |
| `text` | no | the figure's `TextStyle`, as an object of its set fields |
| `label_styles` | no | a `TextStyle` per component name |
| `label_offsets` | no | a label moved by hand, `[dx, dy]` per name |
| `annotations` | no | one object per annotation: its `kind` — `"voltage"`, `"current"`, `"mesh"`, `"coupling"` or `"note"` — and the fields it was given; an unknown kind is refused |

Two properties are deliberate and worth relying on:

- **`placement` is the Python placement.** Not a list of records, not an object
  per component — the same `{name: "(x1,y1)-(x2,y2)"}` mapping. So a list and a
  file are interchangeable, and you can paste either into the other.
- **`netlist` rows are arrays.** JSON has no tuples, and `parse_netlist` accepts
  arrays unchanged, so nothing converts between them and nothing can get that
  conversion wrong. A `null` node is a suppressed optional pin.

Entries in `placement` whose names are not in the netlist are **wires** — see
[input.md](input.md#corners-come-from-wires). Generated ones are named
`W_<net>_<n>` and `W_<component>_<n>`. A tap is a single point, `"(4,1.5)"`,
and a network box is an object, `{"box": {"left": "(4,0)-(4,3)", ...}}`, holding
the same fields as `Box`. An `OpAmp` and a `Switch` are objects too,
`{"opamp": {...}}` and `{"switch": {...}}`; the wires they draw for themselves
are not written. A coordinate that names a pin, `"R1.n-(R1.n,3)"`, is
kept as the name. Fields left at their default are not written, so a
file carries only what was said.

Rows are written one per line, so a diff shows one changed line per changed
component rather than a dozen.

## Writing one

```python
from circuit_diagram import draw, save_schematic

# a netlist alone: the geometry is worked out, then kept
save_schematic("jpa.schematic.json", netlist)

# a placement you wrote, kept as it is
save_schematic("jpa.schematic.json", netlist, placement, title="JPA")
```

`draw` writes either output, or both — they are independent:

```python
draw(netlist, path="fig.svg")                              # the figure
draw(netlist, schematic_path="fig.json")                   # the file
draw(netlist, path="fig.svg", schematic_path="fig.json")   # both
```

From a figure you already have:

```python
figure = Diagram(netlist, placement)
figure.save_schematic("fig.json")
data = figure.schematic()          # the same dict, unwritten
```

## Drawing one

```python
from circuit_diagram import draw_schematic

draw_schematic("fig.json", "fig.svg")                  # the circuit
draw_schematic("fig.json", "placement.svg", sketch=True)  # the placement view
figure = draw_schematic("fig.json")                    # no file written
```

`sketch=True` draws what the placement *says* rather than the art: components
as boxes on a numbered grid, every pin, wire and net named, problems captioned
underneath. It is
what to look at when a figure comes out wrong — see
[api.md](api.md#sketch) and [validation.md](validation.md).

The SVG drawn from a file is byte-identical to the one drawn directly from the
same netlist and placement; that is a test, not an aspiration.

## Reading one without drawing

```python
from circuit_diagram import load_schematic

parts = load_schematic("fig.json")
parts["placement"]["R1"] = "(3,0)-(3,6)"     # move something
draw_schematic(parts, "moved.svg")           # a dict works wherever a path does
```

`load_schematic` returns a dict:

- **`version`**, **`netlist`** and **`placement`** — always; a network box
  comes back as a `Box`. Because the version is kept, the dict — edited or
  not — can be passed straight to `draw_schematic` or `load_schematic`;
- **`parts`** — the [types of your own](parts.md) the figure uses, as `Part`
  objects, if it uses any;
- **the optional keys** (`title`, `label_sides`, `component_scale`, `text`,
  `label_styles`, `label_offsets`) — only if the file carried them, styles as
  `TextStyle`;
- **`annotations`** — as `Voltage`, `Current`, `Mesh`, `Coupling` and `Note`
  objects, not dicts.

## A placement may be a file

Anywhere a placement mapping is accepted, a schematic file may be named instead
— its `placement` is used, and its netlist is ignored in favour of the one you
pass:

```python
Diagram(netlist, "fig.json")        # same as Diagram(netlist, placement)
```

The rule is unambiguous: a mapping is a placement, anything else is a path. If
the two disagree about the circuit, `validate` reports it rather than this
guessing which you meant.

## Refusals

Every one names the file and what is wrong with it:

| | |
|---|---|
| a version this cannot read | `schematic version 2, but this reads version 1` |
| a bare placement mapping | `schematic is missing version, netlist, placement. A bare mapping of names to segments is a *placement*, not a schematic` |
| no such file, or broken JSON | said plainly, with the path |
| an unknown annotation kind | `this version understands coupling, current, mesh, note, voltage` |
| something of the wrong kind | `'netlist' must be a list, not null` |
| a key that is not one of the above | `there is no key 'titel' in a schematic. Did you mean 'title'?` |

All of them raise `SchematicError`.
