# How it is built

[← documentation index](index.md)

What happens between a netlist and a drawing, and which module does each part.

## The idea in one paragraph

A circuit is a **netlist**: which components exist and which nets they join.
How it is *drawn* is a separate, optional **placement** that refers back to the
netlist by component name. Because the two are stated separately, they can be
checked against each other — a missing wire or a component placed backwards is
reported rather than silently drawn. With no placement, one is worked out; with
a few hints, the rest is fitted around them. The art itself — palette,
proportions, joints — is fixed in code and is never a parameter.

## How a figure is made

```
netlist ──► model ──► placement (given, or worked out) ──► validate ──► layout ──► render ──► SVG
```

A PDF or a PNG is that SVG, drawn again (`export`).

How much placement you give decides what produces the geometry:

| you gave | what runs | notes |
|---|---|---|
| **nothing** | `network_layout` + `_engine` | every planar circuit draws; ladders and grids come out flat |
| **hints, `arrange=`** | `partial`, `autoplace` + `topology`, `_engine` | how the parts stand and their order are kept; the rest is solved around them |
| **every component** | `wires` + `routing` | nothing moves; the missing wires are found |

The three paths in full:

- **Netlist only:** `model` → `network_layout` + `_engine` (places components
  *and* wires) → `place` → `validate` → `layout` → `render`
- **Hints for some components, `arrange=`:** `model` → `partial` + `autoplace` + `topology`,
  with `network_layout` where those cannot (places components *and* wires) → `place` → `validate` → `layout` → `render`
- **Everything placed:** `model` → `place` → `wires` + `routing` (finds the missing wires) →
  `validate` → `layout` → `render`

Both solvers emit their wires as part of the placement they return. `wires` is
needed only when you placed every component yourself, because then nothing else
knows where the wires go. Laying out (choosing positions) and routing
(connecting positions that are already fixed) are different problems, which is
why they are different modules: the rails-and-branches solver reads a pin as a
*relation* and would move your components onto its own grid — see
[below](#every-part-placed).

You never choose between them: `Diagram` picks from what you pass.

---

## How a layout is worked out

What a reader of the guide does not need. For what a user sees, see
[Letting it lay out](layout.md).

### Why that engine

Its model is already this project's model. A topology *node* is a connected
region of grid points; a *component* is the one grid edge where two regions
touch. That is "a net is a rail, a component hangs between two rails", so the
conversion is a transcription:

| the engine's | ours |
|---|---|
| a node's bar | that net's wires, one per straight run |
| a component's grid edge | the component's segment |
| the rest of its path | the lead wires either side |
| the bottom pin | the ground |
| the price of a wish | how a circuit is read: source left, output right (`reading.py`) |

Underneath is a *visibility representation* (Tamassia–Tollis), plus the pieces
this package never had: biconnectivity augmentation, so a circuit full of cut
vertices still st-numbers; compaction; a search across embeddings, outer faces
and pole pairs; and the contraction pass described below. Its search budget is a
**count, not a clock**, so one netlist always draws one figure.

`octilinear.py` is copied but never called, so **no automatic placement is ever
diagonal** — asserted over the whole 336-case corpus, not sampled. A diagonal
appears only where you put one; see [art.md](art.md#diagonal-components) for how
long a hand-placed 45° edge should be, and `figures/octilinear.py` for figures
that follow it.

### Ladders and grids come out flat

A plain visibility representation makes every component *vertical* — the
construction guarantees it, since a component always runs from a lower row to a
higher one. A ladder would then climb a staircase instead of lying flat.

The engine contracts a set of disjoint paths into single nodes, lays the
contracted topology out with the construction unchanged, then expands each
supernode's bar back into sub-bars — and the contracted components land on the
*horizontal* grid edges between them. Nothing in that rule knows what a ladder
is; "contract nothing" is always one of the candidates, so rule 1 is untouched.

A five-stage ladder:

```
1───L───2───L───3───L───4───L───5
│       │       │       │       │
C       C       C       C       C
│       │       │       │       │
0───────┴───────┴───────┴───────┘
```

Stacked contracted paths are stacked rows, which is a grid — so an R×C grid
network draws as an R×C grid, by the same rule. The figure gallery shows both —
`out/topologies/ladder.svg` and the grids beside it, built by
`python figures/build.py` (see [development.md](development.md#circuit-diagram-tests)).

### Then it is squeezed

The construction builds a figure out of rows, which suits a ladder and wastes
room on a circuit with no pattern to it: a chain that could turn a corner is
drawn straight, and the corner stays empty. So the engine then searches for a
better drawing of the same circuit, in which a net may be any connected shape
and not only a bar. Better is one sum, in grid points, and the lowest wins:

| what | costs |
|---|---|
| the figure | its grid points, and 4 for each level beyond the two a loop needs |
| a net that turns or branches | 1 |
| a part lying in the ground wire, or in a supply's | 10 |
| the output not at the right border | 3 |
| the source not at the left border | 2 |
| a part that runs against the way the circuit is read, to the left | 1 |
| the same, up | 0.5 |
| a coil not facing its partner in the next circuit | 1, and 20 for a transformer's |

Of drawings that cost the same, the one is taken where parts run straight on into
one another, down or across: it is what makes a bridge look like one.

A circuit with hints for some of its parts has the same prices. What was asked for is
kept and costs nothing; the prices decide the rest, and of the drawings the
solvers offer the one that reads best is taken (`partial.misread`).

Two things are settled after the search, each by one rule. An output at the border
whose ends are the ends of another upright part or wire is led out by half a cell
(`network_layout.lead_out`). And a circuit that only its ground holds together,
with coupled coils on both sides, is drawn as two are, coil beside coil, with the
ground run on between them (`_apart_at_ground`).

The first two prices are the engine's, which knows only geometry. The others are wishes:
`reading.py` finds where a circuit starts and ends and what it stands on, and
prices each part by it. Nothing there is a rule to be broken, so there are no
exceptions to keep: a twin-T, which makes a poor ladder, simply costs less drawn
another way. Only the ground along the bottom is fixed.

The prices were set against `figures/book.py`, where a person laid out each
circuit: of all pairs of parts, the share in the book's left-to-right order went
from 58% to 90%, and of parts that stand or lie as in the book from 78% to 87%.
To change one, measure that again rather than looking at a single figure. Like
the rest, the search is a count of steps and not a clock: a netlist always draws
the same figure.

### Planarity

Nets become vertices and two-terminal components become edges, and that graph is
tested with Demoucron's path-addition algorithm. The test yields a
**combinatorial embedding** — the cyclic order of components around each net —
which the layout needs; a yes/no answer would not be enough.

Parallel components and self-loops never affect planarity, so the test runs on
the simple graph and puts them back afterwards.

### Rails and branches

A schematic is nets as **rails** — horizontal lines — with components as
**branches** hanging between them.

1. **Contract** chosen components into rails, in the embedding. A component
   inside a rail is drawn *along* it, horizontally — this is what makes a ladder
   look like a ladder rather than a staircase. The choice is greedy, preferring
   to join the two lowest-degree nets: a high-degree net is already a rail and
   should not swallow its neighbours. Ground never joins one.
2. **st-number** the result from ground, by ear decomposition.
3. **Lay out**: a rail's `y` is its longest path from the source; a branch's `x`
   comes from the same argument on the **dual**. The dual is what keeps a branch
   clear of every rail it does not touch.
4. **Expand** the rails back into their nets and emit segments.

The result goes through `parse_placement` and `validate.check` like any
hand-written placement — it is held to the same standard.

### Hints for some of the parts

`partial.py` reads `arrange=`: how each part stands, the order of the
upright parts and of the flat ones, and the edges asked for by `'left'` and
`'right'`. `autoplace.solve` then tries three ways to a drawing, and takes the
first that keeps all of it (`partial.missed` says what a drawing does not keep):

1. the rails-and-branches solver above, which works around the parts. It is
   quick, and cannot lay a part flat beside another between the same two nets,
   or put branches of different rails in any order;
2. the figure drawn with nothing placed, which often keeps the request as it is;
3. the engine's search with `asks`: one `Ask` for each part placed. The usual
   conventions are asked for with them, and given up one at a time -- the border
   parts, then the way a flat part runs, then the ground along the bottom.

Left and right are the solver's free choice and not the user's, so of a drawing
and its mirror image the one that keeps more of what was written is used.

Of 156 odd requests that can be drawn (`temp/partial/`, not part of the
project), the first way alone drew 80 and the three together draw all.

### Every part placed

Nothing moves: `wires.py` adds only the wires that are missing, and `routing.py`
finds them. The parts are obstacles on a grid with a line through every pin and
every whole unit. Each net is joined piece by piece along the cheapest way, in
several orders, and each is then laid again while that makes the whole cheaper:

| | costs |
|---|---|
| a unit of wire | 1 |
| a corner | 1 |
| a joint | 1.3, so that a wire comes down on a dot there is |
| crossing another net | 4 |
| a unit beside a part or another wire | 3 more |
| a level unit of the ground above the bottom | 1.5 more |

A wire never goes over a part or along another. The prices were set on the 55
figures of the gallery and the book that are placed by hand: with their wires taken
out, 49 come back as a person drew them, and all are right.

---

## The modules

The modules, plus the vendored layout engine, in the order a figure passes
through them.

### 1. Front door — what you import

| module | what it does |
|---|---|
| `__init__.py` | The names a caller needs, and no others. One that was public in 0.1.0 says what to use instead. See [api.md](api.md). |
| `diagram.py` | `Diagram` and `draw()`. Runs the whole pipeline and picks the engine from what you gave. `Diagram.move` puts some parts elsewhere and finds the wires again. |
| `schematic.py` | A figure as a JSON file: `write_schematic`, `load_schematic`, `draw_schematic`. See [schematic.md](schematic.md). |

### 2. The input

| module | what it does |
|---|---|
| `components.py` | The registry of component types: pins, optional pins, colour, whether it is a relation, how layout treats it (its behaviour) and its measurements. Other modules ask the type, not its name. See [components.md](components.md). |
| `model.py` | Turns netlist rows into a `Circuit` of `Component`s and `Net`s, and rejects bad rows — unknown type, wrong pin count, duplicate name. |
| `place.py` | Turns placement strings like `"(0,3)-(3,3)"` into `Placement` segments — or a single point `"(4,1.5)"` for a tap — checks each is long enough for its body, and treats names not in the netlist as wires. |
| `box.py` | `Box`, a network drawn as a labelled rectangle: placement-only, like a wire, with a port on each side it is given. |
| `opamp.py` | `OpAmp`, which places an op-amp: where the triangle goes and where each pin's wire runs to. Works out the pins and emits the wires. |
| `pinref.py` | Lets a coordinate name a pin of another entry, as `R1.n`, and looks it up, at whatever scale the figure is drawn. |
| `switch.py` | `Switch`, which does the same for a two-way switch. |
| `part.py` | `Part`, a component type of the user's own: checks the rules, and turns the shape into a `ComponentType` that carries it as its `art`. The types belong to one `Circuit`; the registry is never changed. |
| `part_svg.py` | Reads a part from an SVG drawing, writes the starter file, and draws the preview. |
| `outline.py` | Reads SVG path data into plain segments, and measures them: bounds, distance to a point, whether an edge or a tip meets a wire. |
| `at.py` | `At`, which places a part of the user's own that does not lie along a line. It is given its part by `bind()`, once the netlist says which one it is. |

### 3. Working out geometry

| module | what it does |
|---|---|
| `series.py` | `save_series`: several figures on sheets of one size. |
| `reading.py` | How a circuit is read: its common wire, its start and its end, and what it is worth to draw each part that way. |
| `network_layout.py` | **No placement.** Converts the circuit into the engine's model — nets and edges, with the wishes of `reading.py` — runs it, and converts the result back into a placement with its wires. Also hangs ground from a junction, turns a net of any shape into wires, puts an output at the ends of its wires, and refuses self-loops. |
| `_engine/` | A verbatim copy of `circuitdraw` from the separate project `circuit-diagram-network`: planarity, visibility representation, contraction into ladder rows, compaction, search. Never edited here — only re-copied. See its `README.md` and [development.md](development.md#re-syncing-the-layout-engine). |
| `partial.py` | **`arrange=`.** What such hints ask for, whether a drawing keeps it, and the words `'left'` and `'right'`. |
| `autoplace.py` | **Hints, the first way.** The rails-and-branches solver: reads the hints as relations (flat or upright, which net is above, left-to-right order), solves the rest around them, and emits the rail wires. |
| `topology.py` | Net graph and planar embedding for `autoplace`. Also `net_graph`, which `network_layout` reuses to split components into two-pin edges and one-pin ground markers. |
| `routing.py` | Finds the wires between parts that are all in place. |
| `wires.py` | **Every component placed, wires missing.** Turns what `routing.py` finds into placement entries, and says which two pins there is no way between. |

### 4. Checking

| module | what it does |
|---|---|
| `validate.py` | Cross-checks drawing against netlist: `unplaced`, `overlap`, `short`, `split`, `dangling`. `Diagram.problems` adds `no way`, for a wire that could not be found, and `scale`. Understands T-junctions. See [troubleshooting.md](troubleshooting.md). |
| `sketch.py` | The layout view of a *placement*: components as boxes on a numbered grid, every pin, wire and net named, problems captioned. Never raises. |

### 5. The art

| module | what it does |
|---|---|
| `style.py` | Every fixed art value: palette, body length, stroke, glyphs, corner radius, label size, box-text padding. See [art.md](art.md). |
| `symbols.py` | One builder per component type, drawing the symbol in its own local frame with its leads, plus `lead_stop` — where a lead meets the body, which is what makes joints line up. |
| `text.py` | Typesets LaTeX labels into SVG outlines through matplotlib, so figures need no font — one line or several — and `TextStyle`, a label's size, font, colour and italic. |
| `crossings.py` | Finds where wires cross unjoined, and draws the flatter one with a gap or a bump when `crossing=` asks. |
| `corners.py` | Rounds the bend where two wires or leads meet at a corner, trimming each end by the right amount. |
| `annotate.py` | The annotations: `Voltage` (a `+`/`−` pair and a label, anchored to a component name), `Current` (an arrow on a wire or lead), `Mesh` (a loop at a point), `Note` (text at a point) and `Coupling` (the mark between two coupled coils). See [annotations.md](annotations.md). |

### 6. Output

| module | what it does |
|---|---|
| `layout.py` | Turns placements into positioned drawing items: builds each symbol, rotates it onto its segment, trims corners, places junction dots (none on a port terminal) and labels (inside the box for a `square`). |
| `look.py` | The look of a whole figure: what each colour becomes, and what the page is. |
| `export.py` | A finished SVG as PDF or PNG, drawn by matplotlib. New kinds of shapes in an SVG have to be taught to it; a test compares every gallery figure. |
| `render.py` | Writes the SVG in layers: corners, then **all wires and leads**, then **all component bodies**, then dots, annotations and labels — so no wire ever covers a body. |
| `screen.py` | Shows a finished SVG for `Diagram.show()`: under the cell in a notebook, in the web browser elsewhere. |

---

## Around the package

| folder | what it holds |
|---|---|
| `tests/` | unit tests — assertions about the code, writing nothing; `tests/sample_circuits.py` holds the circuits several of them share |
| `figures/` | circuit-diagram tests — figures to look at, built into `out/`, among them the reference book's figures (`figures/book.py`) |
| `out/` | what `figures/build.py` draws, with `out/index.html` as the contact sheet |
| `examples/` | two example scripts and six notebooks — a whole-package overview (`wheatstone`) and one per area — each writing into `out/` where it is run |
| `docs/` | this documentation |
| `.github/` | what GitHub runs: the tests on every push, the documentation site, and the release |

How to run each: [development.md](development.md).
