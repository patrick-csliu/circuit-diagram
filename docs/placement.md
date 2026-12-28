# Automatic Placement

[← documentation index](index.md)

This page is about how geometry is **worked out** when you do not give all of
it. To write a placement yourself — its format, wires, taps, network boxes —
see [input.md](input.md#2-place).

**Several circuits in one netlist** are solved one at a time, each with its own
conventions, and set side by side a cell apart. Where a `K` row couples coils in
two neighbouring circuits, the second is turned to bring its coil next to the
first, unless a source, a port or a ground holds it the way it is, and the two are
set one unit apart when both coils face the gap. Two circuits that share the
ground net still count as separate: every ground symbol is the same node, so
nothing need be drawn between them.

How much geometry you supply picks which engine runs:

| you gave | engine | what it guarantees |
|---|---|---|
| nothing | `network_layout.py` → the vendored engine | every planar circuit draws |
| some components | `autoplace.py` — rails and branches | honours your pins, or says why it cannot |
| every component | `wires.py` | nothing moves; only wire is added |

The pictures on this page start from this netlist, with nothing placed:

```python base
from circuit_diagram import draw

netlist = [
    ('V',   'V1', ('a', '0'), 'V_s'),
    ('R',   'R1', ('a', 'b'), 'R_1'),
    ('R',   'R2', ('b', '0'), 'R_2'),
    ('C',   'C1', ('b', '0'), 'C'),
    ('gnd', 'G1', ('0',),     None),
]
draw(netlist, path="nothing.svg")
```

The same netlist, given nothing, some components and every component:

```python compare
placement=None

placement={
    'R1': '(0,0)-(0,3)',
    'R2': '(0,3)-(0,6)'}

placement={
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(4,0)',
    'R2': '(4,0)-(4,3)',
    'C1': '(6,0)-(6,3)',
    'G1': '(4,3)'}
```

To keep a worked-out placement instead of recomputing it, write it to a file —
see [schematic.md](schematic.md).

---

# Nothing given

```python
from circuit_diagram import draw
draw(netlist, path="figure.svg")
```

This goes to the layout engine at `circuit_diagram/_engine`, whose rule 1 is
that **every planar topology draws — no exceptions**. Measured over 336
generated planar circuits: 336 draw, checked both by this package's `problems()`
and by the engine's own independent verifier. The solver it replaced managed 165.

The engine is a **verbatim copy** of the `circuitdraw` package from the separate
project `circuit-diagram-network`. It is copied rather than imported: an earlier
version loaded that project by file path, it was reorganised, and every
automatic placement here broke at once. See `circuit_diagram/_engine/README.md`
for provenance and how to re-sync. It needs `networkx`; a placement you write
yourself needs nothing.

## Why that engine

Its model is already this project's model. A topology *node* is a connected
region of grid points; a *component* is the one grid edge where two regions
touch. That is "a net is a rail, a component hangs between two rails", so the
conversion is a transcription:

| the engine's | ours |
|---|---|
| a node's bar | that net's wires, one per straight run |
| a component's grid edge | the component's segment |
| the rest of its path | the lead wires either side |
| bottom / left / right pins | the ground and port conventions |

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

## Ladders and grids come out flat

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

## Then it is squeezed

The construction builds a figure out of rows, which suits a ladder and wastes
room on a circuit with no pattern to it: a chain that could turn a corner is
drawn straight, and the corner stays empty. So the engine then searches for a
smaller drawing of the same circuit, in which a net may be any connected shape
and not only a bar. What it finds replaces the construction's drawing only if:

- it passes the same independent check;
- it is **smaller**, by more than the bends it adds to the wires — so parts in
  parallel stay side by side, and are not folded into a block to save a cell;
- it keeps every convention below. The ground stays a rail along the bottom,
  which is what keeps a ladder a ladder.

A drawing the same size is never swapped for a tidier one. It is only trimmed:
a wire longer than it needs to be is shortened, so a part hanging from the top
of the figure is pulled down beside the rail it joins. On random circuits of
five to eleven parts the figures come out about a fifth smaller. Like the rest,
the search is a count of steps and not a clock: a netlist always draws the same
figure.

### Choosing shape or size

`prefer` says what a smaller figure is worth. It matters only where the layout
is worked out for you.

| `prefer=` | what it does |
|---|---|
| `"balanced"` | the default: a bend is taken only when it saves more than one grid square |
| `"compact"` | the smallest figure, whatever it does to the wires |

Four parts in parallel are a row of five, and the default keeps the row:

```python draw
from circuit_diagram import draw

bank = [('V', 'V1', ('a', 'b'), 'V_s')] + [
    ('R', f'R{k}', ('a', 'b'), None) for k in range(1, 5)]

draw(bank, path="balanced.svg")
```

`"compact"` folds it, which is smaller:

```python draw
from circuit_diagram import draw

bank = [('V', 'V1', ('a', 'b'), 'V_s')] + [
    ('R', f'R{k}', ('a', 'b'), None) for k in range(1, 5)]

draw(bank, path="compact.svg", prefer="compact")
```

The conventions below come first whichever you choose: with a ground, a ladder
stays a ladder even under `"compact"`.

## Conventions

Each is a *preference*: one that cannot be met is dropped, never fatal. Rule 1
outranks every convention.

- **ground at the bottom** — a `gnd` symbol says which net, else a net named
  `0`, `gnd` or `GND`. With no ground at all nothing is pinned, because a circuit
  without one has no bottom row worth forcing;
- **the `gnd` symbol hangs from a wire junction** on its rail — never from a
  bare stretch between two, which reads as a stray wire. Of the junctions on
  the lowest row it takes the one nearest the centre of the *whole figure*, a
  tie going right, and skips any where a wire already runs downward. Both
  solvers follow this. Where pins hold the ground up and every junction has a
  part below it, it hangs clear of them instead: between two, or off a short lead
  to the side. A ground you place yourself is never moved;
- **ports at the edges** — one port on the left, two at the left and right, more
  spread first-to-last;
- **a lone independent source on the left**, but only when no port is competing
  for that border: at most two nets pin to a side, and one component's two nets
  fill a side exactly. With two or more sources there is no preference;
- a component's first pin sits at its segment's first endpoint, as everywhere
  else. Which way that points on the page is the layout's to choose — a grounded
  source comes out `+` upward, a floating one may not.

A source goes to the left, unless a port wants that border:

```python compare
placement=None
('port', 'P1', ('b', '0'), None)
```

A pinned *net* only guarantees that **some** component of it reaches the border,
which is not the same as the port getting there. So the port's column is checked
after the fact, and the component order is rotated and laid out again until the
convention holds or the rotations run out.

## Refusals

- **not planar** — refused, naming the components in the tangle. No layout here
  makes wires cross. Place the figure by hand and they may: see
  [T-junctions](input.md#t-junctions);
- **a self-loop** — a component with both pins on one net shorts itself out and
  has nowhere to go;
- **more than two pins** — an `opamp` or a two-way `switch` is not an edge
  between two nets. Place it by hand with an `OpAmp` or a `Switch`, in a placement that gives the whole figure.

---

# Some components given

A placement may name only *some* components. Those go to `autoplace.py`, which
reads them as **relations** rather than coordinates and works the rest out
around them. It is the rails-and-branches solver, and unlike the engine above it
does not draw every planar circuit — it draws the ones its rail contraction can
resolve, and says so by name when it cannot.

## Phase 1 — planarity

Nets become vertices and two-terminal components become edges, and that graph is
tested with Demoucron's path-addition algorithm. The test yields a
**combinatorial embedding** — the cyclic order of components around each net —
which the layout needs; a yes/no answer would not be enough.

Parallel components and self-loops never affect planarity, so the test runs on
the simple graph and puts them back afterwards.

## Phase 2 — rails and branches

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

## Pinning some of it

A placement may name only *some* components. Those are read as **relations**,
not coordinates, and the rest is worked out around them:

| the pin says | what is taken from it |
|---|---|
| the segment runs flat | put this component inside a rail — draw it horizontally |
| the segment runs upright | keep it a vertical branch |
| which end has the smaller `y` | which of its two nets is the upper one |
| two upright pins share an `x` | put them in the same column |
| one upright pin is left of another | keep that left-to-right order |
| the lowest pinned net | that net's rail goes at the bottom, when a pinned component touches the ground or the circuit has none |

**The ground stays at the bottom** unless the pins say otherwise. Pins that touch
its net decide where it goes; pins that do not touch it leave it at the bottom,
and move it only if they cannot hold otherwise.

```python
Diagram(netlist, {
    'R1': '(0,0)-(3,0)',        # flat: lies along a rail
    'R2': '(3,0)-(3,3)',        # upright ...
    'C1': '(6,0)-(6,3)',        # ... and left of C1
})
```

On this page's circuit: `R1` flat, then upright above `R2`; and `R2` and `C1` in
either order:

```python compare
placement={'R1': '(0,0)-(3,0)', 'R2': '(3,0)-(3,3)'}
placement={'R1': '(0,0)-(0,3)', 'R2': '(0,3)-(0,6)'}
```

```python compare
placement={'R2': '(3,0)-(3,3)', 'C1': '(6,0)-(6,3)'}
placement={'C1': '(3,0)-(3,3)', 'R2': '(6,0)-(6,3)'}
```

A pinned component keeps its **arrangement**, not its coordinates: it may well
move. Name every component and nothing is solved — see *Filling in the wires*
below.

**Left and right are kept as written.** A drawing and its mirror image keep the
same arrangement, so of the two the one whose pinned components run left to
right in the order you wrote them is drawn; where that does not decide it, the
one that leaves them nearer the columns you wrote. Pin a source at `x = 0` and
it is at the left.

**A part pinned where it would stand anyway asks for nothing.** Where the pins
are more than this solver can work around, the figure drawn with nothing pinned
is used if it already keeps them.

### What an ordering pin can and cannot do

A branch's left-to-right place is decided by the **planar embedding**, not by
the x numbers, so an ordering pin is honoured by permuting the embedding.
Branches hanging between the same pair of rails can be permuted freely; an
ordering across *different* rails would need a different embedding and is
refused by name.

There is a second limit that is geometry, not implementation: a net occupies one
unbroken stretch of its rail, so an order interleaving two nets' branches has no
drawing at all. Of the 24 orderings of `jpa`'s four branches, 8 are drawable —
and all 8 are honoured, with the other 16 refused.

Pins that cannot all hold are reported together rather than quietly dropped:

```
these pins cannot all hold at once: R4 did not come out left of E1;
net top did not come out above net m1. Relax one of them, or place the
circuit by hand.
```

Pinning a few components of a circuit and then none of them, side by side, is the
quickest way to see what a pin keeps and what it lets move.

# Every component given

## Filling in the wires

Give every component's coordinates and leave the wiring out, and the wires are
worked out. **Nothing moves** — the coordinates you wrote are authoritative, and
only wire is added:

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
    ('C', 'C1', ('b', '0'), 'C'),
]
placement = {                   # no wires
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,0)',
    'R2': '(3,0)-(3,3)',
    'C1': '(6,0)-(6,3)',
}
draw(netlist, placement, "wires-added.svg")
```

What gets routed, per net:

- pins sharing a `y` (or an `x`) — a straight run between consecutive ones,
  which is the ordinary rail;
- exactly two pins out of line — an L through whichever corner crosses nothing;
- anything else — refused by name, because where that wire should run is a
  judgement call that belongs to you.

Write all the wires yourself and nothing is added, so a complete placement draws
exactly as it always did — deleting the wires from a complete placement gives the
same figure back. The [Wheatstone notebook](../examples/wheatstone.ipynb) shows
this.

# What none of it does

- **Two-terminal components only**, plus a one-pin `gnd`. An `opamp` or a two-way
  `switch` is not an edge between two nets; it is refused by name, and placed by hand instead.
- **No bends.** Every component and every wire run is a straight segment, so
  some circuits use more rails than a person would.
- **No crossings.** A circuit that needs one is refused. Placed by hand it draws,
  with the wires crossing plainly, not with a hop.
- It will not reproduce a hand-tuned figure. In the
  [Wheatstone notebook](../examples/wheatstone.ipynb), the worked-out drawing next
  to the placed one is the fair comparison.

Two limits belong to the **partial** path only, because it uses the
rails-and-branches solver rather than the engine:

- **it does not draw every planar circuit.** Where the full-auto path always
  succeeds, a partial placement can fail by name — a long ladder with every
  component type is one. Removing the pins and letting it solve outright always works;
- **one embedding.** A circuit that is planar in more than one way — one with a
  separation pair — may need a net's branches on the other side of its rail.
  That is detected and refused rather than drawn wrong.

# Seeing what a placement says

There are two ways to see the coordinates:

| | shows |
|---|---|
| `figure.sketch("layout.svg")` | the **layout**: components as boxes, and every pin, wire and net by name, on a numbered grid |
| `figure.save("figure.svg", grid=True)` | the **finished figure**, with only a numbered grid behind it |

```python step
from circuit_diagram import Diagram

netlist = [
    ('V',   'V1', ('in', '0'),   'V_s'),
    ('R',   'R1', ('in', 'out'), 'R'),
    ('C',   'C1', ('out', '0'),  'C'),
    ('gnd', 'G1', ('0',),        None),
]
figure = Diagram(netlist, {
    'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)',
    'C1': '(3,0)-(3,3)', 'G1': '(0,3)',
})
figure.sketch("layout.svg")
figure.save("figure.svg", grid=True)
```

`sketch` is the one for working on a placement: `(3,0)-(3,3)` reads straight off
it, loose ends are ringed in red, and validation messages are captioned
underneath. It never validates and never raises — the placement worth looking at
is usually the one that does not validate. What each mark means is listed in
[api.md](api.md#sketch).

To see either without saving it, use `figure.show(sketch=True)` or
`figure.show(grid=True)`.

Both are numbered in the coordinates you wrote, whatever the `component_scale`.
The layout is drawn at scale 1, so an op-amp's pins are where they are before the
grid is shrunk.
