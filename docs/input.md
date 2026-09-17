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

## 1. Netlist

A list of uniform 4-slot tuples:

```python
(type, name, nodes, label)
```

- **`type`** — a string from the table in [components.md](components.md).
- **`name`** — unique across the circuit. This is the handle `place` and
  `annotate` use.
- **`nodes`** — always a tuple, in the pin order the type declares.
- **`label`** — a LaTeX string, or `None`. For a `square` the label is written inside the box,
  so it has no side and `label_sides` ignores it.

```python
netlist = [
    ('V',     'V1', ('a', 'b'),                     '12 V'),
    ('R',     'R1', ('a', 'b'),                     r'2\,k\Omega'),
    ('opamp', 'U1', ('inp', 'inn', 'out'),          None),
    ('gnd',   'G1', ('b',),                         None),
    ('K',     'M1', ('L1', 'L2'),                   'M'),
]
```

All four slots are always present. Pass `None` for an absent label rather than
shortening the tuple.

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

This is the arrangement in `temp/IMG_5466`. A required pin may never be `None`.

### Relations

A `K` names two **components**, not two nets, and has no geometry of its own —
it is drawn as an annotation between the two inductors it couples. Both targets
must exist and both must be inductors.

Mutual coupling is a relation rather than a four-pin component because the
reference art places coupled coils in entirely separate meshes
(`temp/IMG_5471`, `temp/IMG_5472`) as often as it places them adjacent and
mirrored (`temp/IMG_5468`). A four-pin component cannot express the former.

### Wires are not netlist entries

A wire is electrically a short, so it carries no topology and is rejected in a
netlist. Wires exist only in `place`, where they give a net its drawn corners —
see below.

## 2. `place`

Optional. When given, it is authoritative: the drawing is exactly what you
state. When omitted, it is worked out — see [placement.md](placement.md).

Each entry gives a component's endpoints.

```python
place = {
    'V1': '(0,3)-(0,0)',
    'R1': '(4,0)-(4,3)',
}
```

Either form is accepted:

```python
'R1': '(4,0)-(4,3)'          # string
'R1': ((4, 0), (4, 3))       # pair of pairs
```

**The first endpoint is the first-listed pin** — `p` on a two-terminal part,
which is also the `+` terminal. That single convention replaces the old project's
opaque `0..7` direction codes.

**`y` grows downward**, as in SVG. So on a normal upright loop each component's
`p` pin sits at the *top*. Getting this backwards flips a component end-for-end,
which usually shows up as a short — see the validation section.

Coordinates are arbitrary floats. Integers are a convenient default, not a
constraint: diagonal segments are ordinary segments, so the diamond bridge in
`circuit_img_test/test11.png` needs no special handling.

Two pins at the same point are connected, with no wire needed. Wires are only
required where a net has to travel.

Segment length is free. **Body length is fixed by the art and leads absorb the
difference** — a longer segment grows its leads, not its symbol.

### Corners come from wires

The netlist gives nets, but a drawn net has corners: a simple loop has two nets
and four corners. Corners come from `wire` components that exist only in `place`.
The netlist is untouched, because a wire is a short.

```python
place = {
    'V1': '(0,0)-(0,3)',
    'R1': '(4,0)-(4,3)',
    'W1': '(0,0)-(4,0)',    # top
    'W2': '(0,3)-(4,3)',    # bottom
}
```

### T-junctions

A point landing on a wire's **interior** is a T-junction and connects. One rail
therefore serves any number of branches without being split at each one:

```python
'W_top': '(0,0)-(9,0)',     # three branch tops at x = 0, 3, 6 all connect
```

Two segments merely **crossing** are not joined. Only an endpoint meeting a
wire's interior counts, so an X crossing stays unconnected, as schematic
convention requires. To connect at a crossing, end a wire there.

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
  (a: R1.p, V1.n; b: R1.n, V1.p)
```

This is the class of error the previous project could not detect, because it had
no electrical model at all.

## 3. `annotate`

Optional, and anchored to component pins and nets by name — never to raw
coordinates, so annotations follow whatever they are attached to.

Covers element labels and their side, `+`/`−` polarity pairs, branch current
arrows, circled node numbers, open `a`/`b` terminals, boxes with captions,
overlay highlight paths, grayed-out inactive wires, and brace grouping.

**One exception:** a mesh-current loop arrow attaches to a *face*, not a node,
and is specified as an ordered list of the nodes bounding the loop.

Full reference: [annotations.md](annotations.md).
