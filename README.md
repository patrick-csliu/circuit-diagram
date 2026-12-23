# circuit-diagram

![Circuit figures drawn with circuit-diagram](docs/images/banner.svg)

Generate textbook-style circuit schematics as SVG, from a netlist.

The netlist is the **authoritative** statement of what the circuit is. Geometry
is a separate, optional layer that refers back to it by name. Because both are
stated, the two can be cross-checked: a wire you forgot, or a component placed
end-for-end, is caught and reported rather than silently drawn. That check is
the point of the project — a drawing tool with no electrical model cannot make
it.

The art — palette, proportions, stroke widths, how a lead meets a symbol,
corner rounding — is measured and fixed in code. It is not configuration.

## How it works

A figure moves through a fixed pipeline:

```
netlist ──► placement ──► validate ──► SVG
```

1. **The netlist says what the circuit is**: components, the nets they join, and
   their labels. It is the only thing you must write.
2. **The placement says where each component sits**, as a segment between two
   points. You can write all of it, some of it, or none of it — how much you give
   decides how the rest is found:

   | you give | what happens |
   |---|---|
   | nothing | the geometry is worked out from the netlist; every planar circuit of two-pin parts draws, and ladders come out flat |
   | some components | those are kept as *relations* — which way they run, what sits above what — and the rest is fitted around them |
   | every component | your coordinates are kept exactly; only missing wires are added |

3. **The drawing is checked against the netlist.** Two nets drawn touching, a net
   drawn in pieces, a wire leading nowhere — each is reported by name.
4. **The SVG is rendered** with the fixed art, labels typeset from LaTeX into
   outlines so no font is needed.

Names are the glue. A component is named once, in the netlist; the placement and
the annotations refer to it by that name, so moving or relabelling a component
cannot orphan anything that points at it.

## Install

Python 3.10+.

```bash
git clone https://github.com/patrick-csliu/circuit-diagram.git
cd circuit-diagram
pip install .
```

That installs the two runtime dependencies: `matplotlib`, which typesets labels,
and `networkx`, which the layout engine uses. For development:

```bash
pip install -e ".[dev]"          # tests and lint
pip install -e ".[notebook]"     # the example notebooks
pip install -e ".[docs]"         # the documentation site
```

## Quickstart

The simplest figure is a netlist and nothing else:

```python
from circuit_diagram import draw

netlist = [
    ('V',   'V1', ('in', '0'), r'V_s'),
    ('R',   'R1', ('in', 'out'), r'R_1'),
    ('C',   'C1', ('out', '0'), r'C_1'),
    ('gnd', 'G1', ('0',), None),
]

draw(netlist, path="rc.svg", title="An RC low-pass")
```

Leave out `path` to see it without saving it: a notebook draws
`draw(netlist)` under the cell, and in a script `draw(netlist).show()` opens it
in the web browser.

A netlist row is always `(type, name, nodes, label)`:

- **`type`** — what the component is: `'R'`, `'V'`, `'gnd'`, …
- **`name`** — unique in the netlist; the placement and annotations refer to it
- **`nodes`** — a tuple of net names; the first is the component's `+` or
  reference terminal
- **`label`** — LaTeX, a tuple of LaTeX lines, or `None` (`''` works too) for
  no label

To decide the geometry yourself, add a placement:

```python
netlist = [
    ('V', 'V1', ('a', 'b'), r'12\,\mathrm{V}'),
    ('R', 'R1', ('a', 'b'), r'2\,\mathrm{k\Omega}'),
]

placement = {                # one grid cell = 3 units
    'V1': '(0,0)-(0,3)',      # the first endpoint is the first pin: V1's +
    'R1': '(3,0)-(3,3)',
    'W1': '(0,0)-(3,0)',      # names not in the netlist are wires
    'W2': '(0,3)-(3,3)',
}

draw(netlist, placement, "loop.svg", title="A source and a resistor")
```

`y` grows downward, as in SVG, so the first pin sits at the top of an upright
branch.

**New here? Read the [tutorial](docs/tutorial.md) next.** It goes from this
example to advanced use one step at a time, pointing to the page to read for each
new idea.

## The three layers

| layer | required? | authoritative for |
|---|---|---|
| **netlist** | yes | topology, component names, labels |
| **placement** | no — worked out if you leave it off, or completed if partial | geometry |
| **annotations** | no | voltages and everything drawn alongside |

Leave the placement off and it is worked out for you, and **every planar
circuit of two-pin parts draws** — measured over 336 generated ones, all 336.
The [limits](#limits) are below.

With the source-and-resistor netlist above:

```python
from circuit_diagram import Diagram

draw(netlist, path="figure.svg")                 # no placement: geometry worked out
Diagram(netlist, {'R1': '(3,0)-(3,3)'})          # pin some: the rest fits around it
Diagram(netlist, {'V1': '(0,0)-(0,3)',
                  'R1': '(4,0)-(4,3)'})          # every component, no wires: wires added
```

A partial placement is read as *relations* — which way a component runs, which
of its nets is uppermost, how the pinned ones sit left to right — so a pinned
component keeps its arrangement but may move. Name every component and its
coordinates are authoritative: nothing moves, and any missing wires are filled
in.

## Limits

Working out the geometry for you has limits that placing it yourself does not:

| | worked out for you | placed by hand |
|---|---|---|
| wires that have to cross | refused, naming the components | allowed; wires that only cross are not joined |
| op-amps, two-way switches, three-pin parts | refused | place the whole figure |
| some components placed | works for many circuits, not all | — |

[When something goes wrong](docs/troubleshooting.md) says what to do about each.

## Two outputs

A figure can come out as the drawing, as a file, or both:

```python
draw(netlist, path="fig.svg")                              # the figure
draw(netlist, schematic_path="fig.json")                   # the file
draw(netlist, path="fig.svg", schematic_path="fig.json")   # both
```

The file is a **schematic**: the circuit *and* its geometry, so it draws on its
own, and a worked-out placement can be kept, edited and drawn again rather than
recomputed. A *placement* is only the geometry, and cannot draw a circuit by
itself — what makes `R1` a resistor is the netlist.

```python
from circuit_diagram import draw_schematic

draw_schematic("fig.json", "fig.svg")                     # the circuit
draw_schematic("fig.json", "placement.svg", sketch=True)  # the placement view
```

Its `placement` key is exactly the mapping you would pass in Python, so a mapping
and a file are interchangeable — and anywhere a placement is accepted, a file
may be named instead.

## Examples

| example | shows |
|---|---|
| [`examples/draw_example.py`](examples/draw_example.py) | a circuit with a dependent source and voltage marks, drawn with one call to `draw` |
| [`examples/diagram_example.py`](examples/diagram_example.py) | the same circuit with the `Diagram` class: check it, then write each output |
| [`examples/wheatstone.ipynb`](examples/wheatstone.ipynb) | a Wheatstone bridge from netlist only to your own placement, label sides, voltage annotations, schematic files, the placement diagram, and errors |
| [`examples/netlist_and_components.ipynb`](examples/netlist_and_components.ipynb) | the netlist row, labels, pin order, every component type, terminals, and netlist errors |
| [`examples/annotations.ipynb`](examples/annotations.ipynb) | `Voltage`, `Current`, `Mesh`, `Note` and each of their arguments side by side; label placement and text styles |
| [`examples/placement.ipynb`](examples/placement.ipynb) | none, some or all of the geometry; segments, wires, diagonals, taps, network boxes, `component_scale`, and a wrong placement |
| [`examples/own_parts.ipynb`](examples/own_parts.ipynb) | components of your own: from a shape, from an SVG file, replacing a built-in one, and a transistor |
| [`examples/draw_and_diagram.ipynb`](examples/draw_and_diagram.ipynb) | every argument of `draw`, every attribute and method of `Diagram`, schematic files and errors |

There are parts to copy in [`examples/parts/`](examples/parts/): a diode, an LED,
a transistor and others.

They import the installed package (`pip install -e .`) and write into an `out/`
folder in the directory you run them from.

## Documentation

This README introduces the project. Everything else — the full API, the input
format, how placement works, every component, the art — is in
**[the documentation](docs/index.md)**. To read it as a site, with a gallery of
diagrams and the code for each: `pip install -e ".[docs]"`, then `mkdocs serve`.
The pages below are written for that site: read as plain files here, they have
no pictures.

| page | covers |
|---|---|
| [docs/tutorial.md](docs/tutorial.md) | **the path through it all** — step by step from a first diagram to advanced use |
| [docs/gallery/](docs/gallery/index.md) | **many diagrams, each with the short code that draws it** — run `mkdocs serve` to see the pictures |
| [docs/architecture.md](docs/architecture.md) | the pipeline, the three placement paths, and a guide to every module |
| [docs/api.md](docs/api.md) | API reference: every public function, class, attribute and error |
| [docs/input.md](docs/input.md) | netlist rows, placement strings and annotations, in full |
| [docs/components.md](docs/components.md) | every component type, its pins and pin order |
| [docs/placement.md](docs/placement.md) | the layout engine, its conventions, pinning, wire filling |
| [docs/schematic.md](docs/schematic.md) | the schematic file format |
| [docs/validation.md](docs/validation.md) | how a drawing is checked, and what each issue means |
| [docs/parts.md](docs/parts.md) | component types of your own, from an SVG drawing |
| [docs/troubleshooting.md](docs/troubleshooting.md) | a refused circuit, a label that will not set, PNG and PDF |
| [docs/settings.md](docs/settings.md) | every figure setting, side by side: scale, background, grid |
| [docs/annotations.md](docs/annotations.md) | labels, the five annotations (voltage, current, mesh, coupling, note), text styles |
| [docs/art.md](docs/art.md) | the fixed art and where each value came from |
| [docs/development.md](docs/development.md) | tests, the figure gallery, examples, re-syncing the layout engine |

## License

[MIT](LICENSE).
