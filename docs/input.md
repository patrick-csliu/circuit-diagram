# Input Reference

[← documentation index](index.md)

The reference for what goes into a figure. For the introduction see the
[README](../README.md); for the API, [api.md](api.md).

```python
from circuit_diagram import draw

draw(netlist, placement, "figure.svg", title="Figure 1")
```

`draw` and `Diagram` run the layers below in order: `parse_netlist`, then
`parse_placement`, then the netlist/geometry cross-check, then rendering. You
can call those individually — they are all exported from the package — but you
rarely need to.

A circuit is described in up to three layers. Only the first is required.

| layer | required? | authoritative for |
|---|---|---|
| **netlist** | yes | topology, component names, labels |
| **placement** | no — worked out if omitted | geometry, when given |
| **annotations** | no | everything drawn alongside the circuit |

Names are assigned in the netlist and nowhere else. The other two layers refer
back to them and never restate them, so moving or relabelling a component cannot
orphan anything that points at it.

The small pictures on this page all start from this circuit:

```python base
from circuit_diagram import draw

netlist = [
    ('V',   'V1', ('in', '0'),   'V_s'),
    ('R',   'R1', ('in', 'out'), 'R'),
    ('C',   'C1', ('out', '0'),  'C'),
    ('gnd', 'G1', ('0',),        None),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,0)',
    'C1': '(3,0)-(3,3)',
    'W1': '(0,3)-(3,3)',
    'G1': '(1.5,3)',
}
label_sides = {'V1': 'left'}
draw(netlist, placement, "circuit.svg", label_sides=label_sides)
```

Under each picture is what changed: a netlist row or a place takes over the one
of that name, or is added; anything written `name=...` is given to `draw`.

## 1. Netlist

A list of uniform 4-slot tuples:

```python
(type, name, nodes, label)
```

- **`type`** — a string from the table in [components.md](components.md).
- **`name`** — unique across the circuit. This is the handle `place` and
  `annotate` use.
- **`nodes`** — always a tuple, in the pin order the type declares.
- **`label`** — a LaTeX string, a tuple of strings (one per line), or `None`
  for no label. An empty string `''` is the same as `None`. For a `square` the
  label is written inside the box, so it has no side and `label_sides` ignores
  it.

The type, then the label:

```python compare
('C', 'C1', ('out', '0'), 'C')
('L', 'C1', ('out', '0'), 'L')
('square', 'C1', ('out', '0'), 'Z')
```

```python compare
('R', 'R1', ('in', 'out'), r'2\,\mathrm{k\Omega}')
('R', 'R1', ('in', 'out'), ('R', r'2\,\mathrm{k\Omega}'))
('R', 'R1', ('in', 'out'), None)
```

```python
netlist = [
    ('V',     'V1', ('a', 'b'),                     '12 V'),
    ('R',     'R1', ('a', 'b'),                     r'2\,\mathrm{k\Omega}'),
    ('opamp', 'U1', ('inp', 'inn', 'out'),          None),
    ('gnd',   'G1', ('b',),                         None),
    ('K',     'M1', ('L1', 'L2'),                   'M'),
]
```

All four slots are always present. Pass `None` (or `''`) for an absent label
rather than shortening the tuple.

### Nodes must be a tuple

Even for a one-pin component:

```python
('gnd', 'G1', ('b',), None)      # correct
('gnd', 'G1', 'b',    None)      # rejected
```

A bare string is iterable, so accepting it would silently split a multi-character
net name into one net per character. This is rejected with a message showing the
correct form.

### Optional pins

Some types declare trailing optional pins — the op-amp's supply rails, the
switch's second throw. Supplying fewer nodes leaves them off:

```python
('opamp', 'U1', ('p', 'm', 'o'),             None)   # no rails
('opamp', 'U2', ('p', 'm', 'o', 'cc'),       None)   # positive rail only
('opamp', 'U3', ('p', 'm', 'o', 'cc', 'ee'), None)   # both rails
```

Because optional pins *trail*, arity alone cannot express a negative rail with no
positive one. Write `None` at the position to suppress one pin individually:

```python
('opamp', 'U4', ('p', 'm', 'o', None, 'gnd'), None)  # ee grounded, no cc
```

This is how the book draws an op-amp whose negative supply is simply grounded.
A required pin may never be `None`.

### Relations

A `K` names two **components**, not two nets, and has no geometry of its own —
it is drawn as an annotation between the two inductors it couples. Both targets
must exist and both must be inductors.

Mutual coupling is a relation rather than a four-pin component because the
reference art places coupled coils in entirely separate meshes as often as it
places them adjacent and mirrored. A four-pin component cannot express the
former.

### Wires are not netlist entries

A wire is electrically a short, so it carries no topology and is rejected in a
netlist. Wires exist only in `place`, where they give a net its drawn corners —
see below.

### Network boxes are not netlist entries either

A `Box` — a labelled rectangle standing for a network that is not drawn — joins
no nets, so like a wire it is written only in `place`. See
[Network boxes](#network-boxes) below.

## 2. `place`

Optional. What happens depends on how much of it you give:

| you give | what happens |
|---|---|
| nothing | the whole geometry is worked out from the netlist |
| **some** components | those are read as *relations* — which way each runs, what sits above or beside what, left-to-right order — and the rest is fitted around them, so a pinned component keeps its arrangement but may move |
| **every** component | the coordinates are kept exactly; any wires the drawing still needs are added |

How the geometry is worked out in the first two cases is described in
[placement.md](placement.md).

Each entry maps a name to where it goes.

```python
place = {
    'V1': '(0,3)-(0,0)',
    'R1': '(4,0)-(4,3)',
}
```

| value | for | example |
|---|---|---|
| a segment string | a component or a wire | `'R1': '(4,0)-(4,3)'` |
| a pair of points | the same | `'R1': ((4, 0), (4, 3))` |
| a point | a `gnd`, `tap` or `gtap` | `'G1': '(3,3)'` or `(3, 3)` — see [Grounds](#grounds) |
| a `Box` | a network box | `'N': Box(left='(4,0)-(4,3)')` — see [Network boxes](#network-boxes) |
| a `Switch` | a two-way switch | `'S1': Switch(at='(3,0)', p='(0,0)')` — see [Two-way switches](#two-way-switches) |
| an `OpAmp` | an op-amp | `'U1': OpAmp(at='(6,3)', out='(9,3)')` — see [Op-amps](#op-amps) |

A segment for a tap, or a point for anything else, is an error that says which
form it needs.

**The first endpoint is the first-listed pin** — `p` on a two-terminal part,
which is also the `+` terminal. That single convention replaces the old project's
opaque `0..7` direction codes. To turn a source over, swap its nodes and its
segment both:

```python compare
('V', 'V1', ('in', '0'), 'V_s'), {'V1': '(0,0)-(0,3)'}
('V', 'V1', ('0', 'in'), 'V_s'), {'V1': '(0,3)-(0,0)'}
```

**`y` grows downward**, as in SVG. So on a normal upright loop each component's
`p` pin sits at the *top*. Getting this backwards flips a component end-for-end,
which usually shows up as a short — see the validation section.

Coordinates are arbitrary floats. Integers are a convenient default, not a
constraint: diagonal segments are ordinary segments, so a diamond-shaped bridge
(the book's figure 11, `book-11` in the gallery) needs no special handling.

Two pins at the same point are connected, with no wire needed. Wires are only
required where a net has to travel.

### Coordinates and the grid

Coordinates have no fixed unit, but one scale is recommended:

- **Use 3 units per grid cell** — put nodes on multiples of 3, so a component
  between two neighbouring nodes gets a segment 3 long.
- It is the grid **automatic placement** uses, so a figure you place and one
  that is worked out come out at the same scale — and a partial placement fits
  in with the rest.
- Half a cell, **1.5**, is a good length for a short stub: a tap's wire, a
  port held back from the circuit.
- One unit is **54 SVG px** at the default `scale`, so a cell is 162 px.

**Symbols have a fixed size; the rest of a segment is wire.** A component's body
is drawn at its own size whatever its segment, and the leads grow or shrink to
fill the rest. Against a 3-unit cell:

| part | body along the segment | body across | wire each side, on one cell |
|---|---|---|---|
| `R` | 0.78 | 0.34 | 1.11 |
| `L` | 0.92 | 0.48 | 1.04 |
| `C`, `Cpol` | 0.25 | 0.67 | 1.38 |
| `V`, `I` | 1.02 | 0.96 | 0.99 |
| `v`, `i` | 1.20 | 1.20 | 0.90 |
| `square`, `xbox` | 0.84 | 0.78 | 1.08 |
| `amp` | 0.80 | 0.78 | 1.10 |

- **A segment may not be shorter than the body length**, `BODY_LENGTH` = 0.78;
  a shorter one is a `PlacementError`. A source's circle (1.02) or a diamond
  (1.20) needs a little more to leave any wire at all.
- **A longer segment only lengthens the wire**: the symbol never stretches.
- **A diagonal across one cell** is 3√2 ≈ 4.24 long — the same body, more
  wire. Diagonals are ordinary segments, so a diamond-shaped bridge (the
  book's figure 11, `book-11` in the gallery) needs no special handling.
- **Around the symbols**, against the same cell: a label is 0.43 high and
  stands 0.22 off its symbol; a mesh loop has a radius of 0.73, so it sits
  inside a one-cell mesh with room to spare.

Coordinates are ordinary floats, so nothing forces the grid — it is the scale
the art is drawn for.

#### `component_scale`: the same placement, drawn denser

`component_scale=k` divides every coordinate by `k` when the figure is drawn.
The grid and so every wire shrink; symbols, labels, strokes and mesh loops keep
their size. To size the whole picture instead, use
[`scale`](settings.md#component_scale-and-scale). For a resistor on one 3-unit
cell:

| `k` | a cell is drawn | wire each side |
|---|---|---|
| `1` (default) | 3 | 1.11 |
| `1.5` | 2 | 0.61 |
| `2` | 1.5 | 0.36 |

```python compare
component_scale=1
component_scale=1.5
component_scale=2
```

- **Your coordinates stay as written**: validation, `sketch()` and a saved
  schematic all use them; only the drawing is scaled.
- **Grid positions scale too**: a mesh centre, a note's point, a voltage's
  `offset` and a box's ports.
- **A segment divided below `BODY_LENGTH` (0.78) is refused**, and the error
  names `component_scale`: with one-cell segments that is past `k` ≈ 3.8. The
  larger symbols run out of wire sooner — a source's circle at `k` ≈ 2.9, a
  diamond at `k` = 2.5 — so keep `k` well under those.
- **When to use it**: to tighten a figure without rewriting its placement — or
  to draw a one-cell diagonal (4.24) one cell long, with `k = 1.414`.

### Corners come from wires

The netlist gives nets, but a drawn net has corners: a simple loop has two nets
and four corners. Corners come from `wire` components that exist only in `place`.
The netlist is untouched, because a wire is a short.

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', '0'), 'R'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(4,0)-(4,3)',
    'W1': '(0,0)-(4,0)',        # top
    'W2': '(0,3)-(4,3)',        # bottom
}
draw(netlist, placement, "corners.svg")
```

### T-junctions

A point landing on a wire's **interior** is a T-junction and connects. One rail
therefore serves any number of branches without being split at each one:

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', '0'), 'R_1'),
    ('R', 'R2', ('a', '0'), 'R_2'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(3,0)-(3,3)',
    'R2': '(6,0)-(6,3)',
    'W1': '(0,0)-(6,0)',        # R1 meets the middle of it, and connects
    'W2': '(0,3)-(6,3)',
}
draw(netlist, placement, "rail.svg")
```

Two segments merely **crossing** are not joined. Only an endpoint meeting a
wire's interior counts, so an X crossing stays unconnected, as schematic
convention requires. To connect at a crossing, end a wire there.

### Grounds

A ground is placed at **the point it connects to**, and hangs straight down from
it:

```python
'G1': '(3,3)'          # a point on the net
'G1': 'C1.n'           # or a pin
```

The stem is part of the symbol, so its length is not yours to give: it is
`GROUND_STEM` (0.8) long, at every `component_scale`. For a longer one, or a
ground that points another way, write a segment instead, from the point it
connects to:

```python compare
{'G1': '(1.5,3)'}
{'G1': '(1.5,3)-(1.5,5)'}
{'G1': '(3,3)-(4,3)'}
```

A stem written that way is ordinary wire, and shortens with the grid.

### Network boxes

A **network box** is a labelled rectangle standing for a network the figure
does not draw — "the rest of the circuit", an unknown two-port. It is not a
component: it has no netlist row and joins no nets, so, like a wire, it is
written only here, under a name that is not in the netlist.

```python base
from circuit_diagram import Box, draw

netlist = [
    ('V', 'V1', ('a', 'b'), 'V_s'),
    ('R', 'RL', ('c', 'd'), 'R_L'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'W1': '(0,0)-(3,0)',
    'W2': '(0,3)-(3,3)',
    'N': Box(left='(3,0)-(3,3)', right='(5,0)-(5,3)', label='N'),
    'W3': '(5,0)-(7,0)',
    'W4': '(5,3)-(7,3)',
    'RL': '(7,0)-(7,3)',
}
label_sides = {'V1': 'left'}
draw(netlist, placement, "box.svg", label_sides=label_sides)
```

Its fields:

| field | default | meaning |
|---|---|---|
| `left`, `right` | `None` | a port on that side: an **upright** segment between its two terminals, e.g. `'(4,0)-(4,3)'` |
| `top`, `bottom` | `None` | a port on that side: a **flat** segment, e.g. `'(4,0)-(7,0)'` |
| `label` | `None` | LaTeX written inside the box, shrunk to fit; a tuple for several lines |
| `style` | `None` | a `TextStyle` for the label |
| `fill` | `None` | the fill colour; `None` is white, `style.BOX_GREY` is the book's grey |
| `depth` | `None` | how far the box stands off a port with no opposite port; `None` is `BOX_DEPTH` (1.5) |

```python compare
{'N': Box(
    left='(3,0)-(3,3)',
    right='(5,0)-(5,3)')}

{'N': Box(
    label=('A', 'B'),
    left='(3,0)-(3,3)',
    right='(5,0)-(5,3)')}

{'N': Box(
    label='N',
    fill=BOX_GREY,
    left='(3,0)-(3,3)',
    right='(5,0)-(5,3)')}
```

`BOX_GREY` comes from `circuit_diagram.style`.

How the box is sized, from its ports:

- **Opposite ports** (`left` and `right`, or `top` and `bottom`): it spans
  exactly between them.
- **A lone port** on an axis: it stands `depth` off that port, away from the
  circuit.
- **An axis with no port**: it overhangs the ports' terminals by `BOX_MARGIN`
  (0.5) at each end.

The rules:

- give at least one port;
- a `left` port must lie left of a `right` one, and a `top` above a `bottom`;
- the figure must be **placed in full**, wires included — nothing in the
  netlist says where a box goes;
- every terminal must have a wire or a component pin ending on it;
- each terminal belongs to whichever net reaches it: the box joins nothing,
  so the two terminals of a port are usually two different nets;
- the box is drawn over the wires that end on it.

A **one-port** box has a single port and stands `depth` off it — here a grey
block labelled on two lines:

```python draw
from circuit_diagram import Box, draw
from circuit_diagram.style import BOX_GREY

placement = {
    'V1': '(0,0)-(0,3)',
    'W1': '(0,0)-(3,0)',
    'W2': '(0,3)-(3,3)',
    'N': Box(left='(3,0)-(3,3)', fill=BOX_GREY, depth=3,
             label=(r'\mathrm{ac}', r'\mathrm{circuit}')),
}
draw([('V', 'V1', ('a', 'b'), 'V_s')], placement, "one-port.svg",
     label_sides={'V1': 'left'})
```

A box survives a schematic file as `{"box": {...}}` holding the fields that are
set.

### Op-amps

An op-amp has five pins, which a segment's two ends cannot carry, so it is
placed by an `OpAmp`: where the triangle goes, and the point each of its wires
runs to.

```python draw
from circuit_diagram import OpAmp, draw

netlist = [
    ('V',     'V1', ('in', '0'),      'V_s'),
    ('opamp', 'U1', ('in', 'o', 'o'), None),        # +, -, output
    ('R',     'RL', ('o', '0'),       'R_L'),
    ('gnd',   'G1', ('0',),           None),
]
placement = {
    'V1': '(0,U1.inp)-(0,5)',                       # its top level with +
    'U1': OpAmp(at='(3,2)', inp='(0,U1.inp)',       # the + input's wire
                inn='(1.5,3.5)',                    # the feedback corner
                out='(5,2)'),
    'W1': '(1.5,3.5)-(5,3.5)',
    'W2': '(5,3.5)-(5,2)',
    'W3': '(5,2)-(7,2)',
    'RL': '(7,2)-(7,5)',
    'W4': '(0,5)-(7,5)',
    'G1': '(3,5)',
}
draw(netlist, placement, "follower.svg", label_sides={'V1': 'left'})
```

- **You never write a pin's coordinates.** The triangle is fixed art, so they
  follow from `at`; `U1.inp` [names the pin](#naming-a-pin-instead-of-a-number).
- **Each lead is drawn for you**, from its pin to the point you gave: straight
  when they line up, otherwise with a single bend.
- **A supply pin left out** still draws its stub, as the book does where it
  labels the stub `V_CC` or `V_EE`.
- **`flip` and `facing`** turn the symbol over: which input is on top, and which
  side the output is on.
- **The whole figure must be placed**, as for a network box.

- **For a wire that runs straight into a pin**, name the pin; see
  [below](#naming-a-pin-instead-of-a-number). With `component_scale` a wire
  written to a pin's coordinates as numbers would miss it, and is refused.

The fields are listed in [components.md](components.md#opamp).

### Naming a pin instead of a number

Placing a part usually means repeating where another one ended. **A pin's name
stands in for its coordinates anywhere a placement takes one**, for every
component and every wire:

| you write | it means |
|---|---|
| `R1.n` | the pin itself: where `R1` ends |
| `(5,R1.n)` | `x = 5`, level with that pin |
| `(R1.n,5)` | `y = 5`, directly above or below that pin |

So a circuit can be laid out from one part to the next:

```python draw
from circuit_diagram import draw

netlist = [
    ('V',   'V1', ('in', '0'),   'V_s'),
    ('R',   'R1', ('in', 'out'), 'R'),
    ('C',   'C1', ('out', '0'),  'C'),
    ('gnd', 'G1', ('0',),        None),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': 'V1.p-(3,V1.p)',         # from V1's + pin, level with it
    'C1': 'R1.n-(R1.n,V1.n)',      # from R1's end, down level with V1's -
    'W1': 'V1.n-C1.n',
    'G1': 'C1.n',
}
draw(netlist, placement, "named.svg", label_sides={'V1': 'left'})
```

Move `V1` and everything placed from it follows.

The pins go by the names [components.md](components.md) gives them:

| | pins |
|---|---|
| most components | `p` first, `n` second, in the order of the netlist row |
| `amp` | `in`, `out` |
| `switch` | `p`, `a`, and `b` on a two-way one |
| `opamp` | `inp`, `inn`, `out`, `cc`, `ee` |
| `gnd`, `tap`, `gtap` | `p` |
| a wire | `p` and `n`, its first and second point |

#### Op-amps and two-way switches

Here names are more than a convenience. An op-amp's pins sit where its art puts
them, which is rarely a round number: with the triangle at `(9,6)`, its upper
input is at `y = 5.570688`. Naming the pin means never needing that number:

```python draw
from circuit_diagram import OpAmp, draw

netlist = [
    ('V',     'V1', ('in', '0'),     r'V_s'),
    ('R',     'R1', ('in', 'n'),     r'R_1'),
    ('R',     'Rf', ('n', 'o'),      r'R_f'),
    ('opamp', 'U1', ('0', 'n', 'o'), None),
    ('gnd',   'G1', ('0',),          None),
]
placement = {
    'U1': OpAmp(at='(9,6)', flip=True, inp='(7.5,9)', out='(12,6)'),
    'V1': '(0,U1.inn)-(0,9)',
    'R1': '(0,U1.inn)-(3,U1.inn)',     # level with the - input
    'W1': '(3,U1.inn)-U1.inn',         # straight into it
    'W2': '(6,U1.inn)-(6,3)',          # the feedback, up ...
    'Rf': '(6,3)-(12,3)',
    'W3': '(12,3)-(12,6)',             # ... and down to the output
    'W4': '(0,9)-(7.5,9)',
    'G1': '(7.5,9)',
}
draw(netlist, placement, "inverting.svg", component_scale=1.5,
     label_sides={'V1': 'left'})
```

- **An op-amp's own wires may use it too:** `inp='(0,U1.inp)'` runs the `+`
  input's wire dead level to `x = 0`.
- **A wire between two names is a straight line.** `'W1': 'R1.n-C1.p'` runs at
  a slant if the two are not level; go by way of a corner, as
  `R1.n-(C1.p,R1.n)` and then `(C1.p,R1.n)-C1.p`.
- **The order of the entries does not matter**, but two parts cannot each be
  placed by the other. A network box has no pins to name.
- **In a partial placement** a name means the point you wrote. Pinned components
  may then move, and a schematic saves where they ended up.
- **It holds at any `component_scale`.** The name is looked up again after the
  grid has shrunk, so a wire level with a pin stays level with it.
- **A `Note` or a `Mesh` may use it**, as `Note('V_{CC}', at='(U1.cc,0)')`, and
  so may a `Box`'s ports.
- **A schematic file keeps the name**, not the number.

[`figures/opamps.py`](../figures/opamps.py) has ten circuits written this way.

They are also examples of a **compact** figure: about 2 units for a component
and its leads, and 1 to 1.5 between parallel wires. To tighten a figure already
written on the 3-unit grid, `component_scale=1.5` or `2` does it in one step.

### Two-way switches

A switch with a second throw has three pins, and is placed the same way, by a
`Switch`. Here a source feeds either `R1` or `R2`:

```python draw
from circuit_diagram import Switch, draw

netlist = [
    ('V',      'V1', ('in', '0'),      r'V_s'),
    ('switch', 'S1', ('in', 'a', 'b'), r'S_1'),    # common, throw a, throw b
    ('R',      'R1', ('a', '0'),       r'R_1'),
    ('R',      'R2', ('b', '0'),       r'R_2'),
]
placement = {
    'V1': '(0,0)-(0,6)',
    'S1': Switch(at='(3,0)', p='(0,0)',            # the common contact's wire
                 a='(9,3)', b='(6,3)',             # and each throw's
                 to='a'),                          # where the blade rests
    'R1': '(9,3)-(9,6)', 'R2': '(6,3)-(6,6)',
    'W1': '(0,6)-(9,6)',
}
draw(netlist, placement, "switch.svg", label_sides={'V1': 'left'})
```

- **A throw sits 0.3 off the switch's centre line.** To run its wire straight
  into a part, put that part level with it: `'R1': '(6,S1.a)-(9,S1.a)'`.
- **For a current, name the wire:** `Current('S1~p', 'i')` marks the common
  contact's wire, `S1~a` and `S1~b` the throws'. A wire that turns has a second
  part, `S1~a1`. An op-amp's wires are named the same way, `U1~out`.

`to` is only how the switch is drawn. All three pins are checked, whichever
throw it names. A two-pin switch is still placed along a segment. The fields
are listed in [components.md](components.md#two-way-switch).

### Several circuits in one figure

A netlist may hold more than one circuit; they are drawn side by side.

- **Nets are joined by name**, so each circuit needs its own — `'0a'` and `'0b'`
  rather than `'0'` twice — or the two are one circuit after all.
- **The reference is the exception.** Every `gnd` symbol on a net is the same
  node, so two circuits may share the ground net and still be drawn apart: no
  wire is run between them, and nothing is reported.
- **Worked out**, each circuit is solved on its own — its ground at the bottom,
  a lone source on the left — and the results are set one cell apart.
- **Placed by hand**, give each circuit its own region; `Note` captions them.

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', '0'), 'R_1'),
    ('I', 'I2', ('c', 'd'), 'I_s'),
    ('R', 'R2', ('c', 'd'), 'R_2'),
]
draw(netlist, path="two-circuits.svg", label_sides={'V1': 'left', 'I2': 'left'})
```

### Validation

Because topology is stated and geometry is optional, the two cross-check. The
drawn graph — placed components plus virtual wires — is split into connected
pieces and compared against the netlist's nets. Every problem is reported at
once, not one at a time.

| kind | meaning |
|---|---|
| `split` | a net is drawn in more than one piece — wires are missing |
| `short` | one drawn piece carries pins of two different nets |
| `unplaced` | some netlist components have no placement |
| `dangling` | a wire touches no component pin |

Placement is all-or-nothing for this check. An unplaced component leaves holes
that would masquerade as disconnected nets, so `unplaced` is reported and the
connectivity check is skipped rather than producing misleading errors.

A component placed end-for-end is a common slip and usually surfaces as a
`short`, because its two pins swap nets while the wires around it do not:

```
nets 'a' and 'b' are drawn joined, but the netlist keeps them separate
  (a: R1.p, V1.p; b: R1.n, V1.n)
```

Such a figure is not drawn. `sketch` still shows it, with the message underneath:

```python draw
from circuit_diagram import Diagram

netlist = [
    ('V', 'V1', ('a', 'b'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R'),
]
placement = {
    'V1': '(0,3)-(0,0)',        # upside down
    'R1': '(3,0)-(3,3)',
    'W1': '(0,0)-(3,0)',
    'W2': '(0,3)-(3,3)',
}
Diagram(netlist, placement).sketch("short.svg")
```

This is the class of error the previous project could not detect, because it had
no electrical model at all.

## 3. `annotate`

Optional: a list of annotation objects, passed as `annotations=`. Wherever an
annotation is about a component it is anchored to the component's **name**,
never to coordinates, so it follows the component when the placement changes.

| kind | anchored to | draws |
|---|---|---|
| `Voltage(component, label, side)` | a component | a `+` and `−` at its ends with the label between; `span` and `offset` move them, `plus` turns them round |
| `Current(segment, label)` | a wire or component | a small triangle giving the current's direction |
| `Mesh(centre, label)` | a point | a mesh current's circular arrow, label inside |
| `Note(label, at, side)` | a point | free text — a node's name, say |

`Mesh` and `Note` take a point because what they mark — a face of the drawing,
a node — is not any one component. Points move with `component_scale`.

The rest of a figure's dressing is not an annotation: labels come from the
netlist, their side from `label_sides`, their look from `text` and
`label_styles`; open terminals are the components `port`, `gport`, `tap` and
`gtap`; a network box is a `Box` in the placement.

Full reference: [annotations.md](annotations.md).
