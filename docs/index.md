# circuit-diagram documentation

This is the map of the documentation. The [README](../README.md) introduces the
project; the pages below hold the detail.

## Contents

| page | read it for |
|---|---|
| [tutorial.md](tutorial.md) | **start here if you just want to use it** — from the least code that draws a diagram to advanced use, step by step |
| [api.md](api.md) | **API reference** — every public function, class, attribute and error |
| [input.md](input.md) | the input format: netlist rows, placement strings, annotations |
| [components.md](components.md) | every component type: pins, pin order, colours, and the relations |
| [placement.md](placement.md) | how geometry is worked out — the layout engine, conventions, pinning, wire filling |
| [schematic.md](schematic.md) | the schematic file: a figure saved as JSON, and drawing from it |
| [validation.md](validation.md) | how a drawing is checked against its netlist, and every issue it reports |
| [annotations.md](annotations.md) | labels, the four annotations (voltage, current, mesh, note), text styles |
| [art.md](art.md) | the fixed art: palette, measurements, joints, corners, diagonals, text in boxes |
| [development.md](development.md) | installing for development, tests, the figure gallery, examples, re-syncing the engine |

---

## The idea in one paragraph

A circuit is a **netlist**: which components exist and which nets they join.
How it is *drawn* is a separate, optional **placement** that refers back to the
netlist by component name. Because the two are stated separately, they can be
checked against each other — a missing wire or a component placed backwards is
reported rather than silently drawn. With no placement, one is worked out; with
a partial one, the rest is fitted around it. The art itself — palette,
proportions, joints — is fixed in code and is never a parameter.

## How a figure is made

```
netlist ──► model ──► placement (given, or worked out) ──► validate ──► layout ──► render ──► SVG
```

How much placement you give decides what produces the geometry:

| you gave | what runs | notes |
|---|---|---|
| **nothing** | `network_layout` + `_engine` | every planar circuit draws; ladders and grids come out flat |
| **some components** | `autoplace` + `topology` | your pins are read as relations; the rest is solved around them |
| **every component** | `wires` | nothing moves; only the missing wires are added |

The three paths in full:

- **Netlist only:** `model` → `network_layout` + `_engine` (places components
  *and* wires) → `place` → `validate` → `layout` → `render`
- **Some components pinned:** `model` → `autoplace` + `topology` (places
  components *and* wires) → `place` → `validate` → `layout` → `render`
- **Everything placed:** `model` → `place` → `wires` (adds only missing wires) →
  `validate` → `layout` → `render`

Both solvers emit their wires as part of the placement they return. `wires` is
needed only when you placed every component yourself, because then nothing else
knows where the wires go. Laying out (choosing positions) and routing
(connecting positions that are already fixed) are different problems, which is
why they are different modules: the rails-and-branches solver reads a pin as a
*relation* and would move your components onto its own grid — see
[placement.md](placement.md#every-component-given).

You never choose between them: `Diagram` picks from what you pass.

---

## The modules

Twenty-three modules plus the vendored layout engine, in the order a figure passes
through them.

### 1. Front door — what you import

| module | what it does |
|---|---|
| `__init__.py` | Re-exports everything a caller needs, so you never need to know which module holds what. See [api.md](api.md). |
| `diagram.py` | `Diagram` and `draw()`. Runs the whole pipeline and picks the engine from how much placement you gave. |
| `schematic.py` | A figure as a JSON file: `save_schematic`, `load_schematic`, `draw_schematic`. See [schematic.md](schematic.md). |

### 2. The input

| module | what it does |
|---|---|
| `components.py` | The registry of component types: pins, optional pins, colour, whether it is a relation. See [components.md](components.md). |
| `model.py` | Turns netlist rows into a `Circuit` of `Component`s and `Net`s, and rejects bad rows — unknown type, wrong pin count, duplicate name. |
| `place.py` | Turns placement strings like `"(0,3)-(3,3)"` into `Placement` segments — or a single point `"(4,1.5)"` for a tap — checks each is long enough for its body, and treats names not in the netlist as wires. |
| `box.py` | `Box`, a network drawn as a labelled rectangle: placement-only, like a wire, with a port on each side it is given. |
| `opamp.py` | `OpAmp`, which places an op-amp: where the triangle goes and where each pin's wire runs to. Works out the pins and emits the wires. |
| `pinref.py` | Lets a coordinate name a pin of another entry, as `R1.n`, and looks it up, at whatever scale the figure is drawn. |
| `switch.py` | `Switch`, which does the same for a two-way switch. |

### 3. Working out geometry

| module | what it does |
|---|---|
| `network_layout.py` | **No placement.** Converts the circuit into the engine's model — nets and edges, plus the ground, port and source conventions — runs it, and converts the result back into a placement with its wires. Also hangs ground from a junction and refuses self-loops. |
| `_engine/` | A verbatim copy of `circuitdraw` from the separate project `circuit-diagram-network`: planarity, visibility representation, contraction into ladder rows, compaction, search. Never edited here — only re-copied. See its `README.md` and [development.md](development.md#re-syncing-the-layout-engine). |
| `autoplace.py` | **Some components pinned.** The rails-and-branches solver: reads pinned components as relations (flat or upright, which net is above, left-to-right order), solves the rest around them, and emits the rail wires. |
| `topology.py` | Net graph and planar embedding for `autoplace`. Also `net_graph`, which `network_layout` reuses to split components into two-pin edges and one-pin ground markers. |
| `wires.py` | **Every component placed, wires missing.** Adds straight or L-shaped wires to join each net without moving any component, and refuses a route it cannot draw cleanly. |

### 4. Checking

| module | what it does |
|---|---|
| `validate.py` | Cross-checks drawing against netlist: `unplaced`, `short`, `split`, `dangling`. Understands T-junctions. See [validation.md](validation.md). |
| `sketch.py` | The layout view of a *placement*: components as boxes on a numbered grid, every pin, wire and net named, problems captioned. Never raises. |

### 5. The art

| module | what it does |
|---|---|
| `style.py` | Every fixed art value: palette, body length, stroke, glyphs, corner radius, label size, box-text padding. See [art.md](art.md). |
| `symbols.py` | One builder per component type, drawing the symbol in its own local frame with its leads, plus `lead_stop` — where a lead meets the body, which is what makes joints line up. |
| `text.py` | Typesets LaTeX labels into SVG outlines through matplotlib, so figures need no font — one line or several — and `TextStyle`, a label's size, font, colour and italic. |
| `corners.py` | Rounds the bend where two wires or leads meet at a corner, trimming each end by the right amount. |
| `annotate.py` | The annotations: `Voltage` (a `+`/`−` pair and a label, anchored to a component name), `Current` (an arrow on a wire or lead), `Mesh` (a loop at a point), `Note` (text at a point) and `Coupling` (the mark between two coupled coils). See [annotations.md](annotations.md). |

### 6. Output

| module | what it does |
|---|---|
| `layout.py` | Turns placements into positioned drawing items: builds each symbol, rotates it onto its segment, trims corners, places junction dots (none on a port terminal) and labels (inside the box for a `square`). |
| `render.py` | Writes the SVG in layers: corners, then **all wires and leads**, then **all component bodies**, then dots, annotations and labels — so no wire ever covers a body. |

---

## Around the package

| folder | what it holds |
|---|---|
| `tests/` | unit tests — assertions about the code, writing nothing; `tests/sample_circuits.py` holds the circuits several of them share |
| `figures/` | circuit-diagram tests — figures to look at, built into `out/`, among them the reference book's figures (`figures/book.py`) |
| `out/` | what `figures/build.py` draws, with `out/index.html` as the contact sheet |
| `examples/` | two example scripts and five notebooks — a whole-package overview (`wheatstone`) and one per area — each writing into `out/` where it is run |
| `docs/` | this documentation |

How to run each: [development.md](development.md).
