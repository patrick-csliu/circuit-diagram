# Component Reference

[← documentation index](index.md)

Pin order is fixed per type. It is the order of the `nodes` tuple in a netlist
row, and the order `place` endpoints are matched against.

Colours are fixed art; [art.md](art.md) lists every value.

A type that is not here can be [drawn and added](parts.md), and most of these can
be given another shape the same way.

## Two-terminal components

The first pin `p` is the `+` / reference terminal and matches the first endpoint
in `place`. Reference direction runs `p → n`, which is what polarity marks and
default current-arrow directions derive from.

A **current source's arrow points at its first node**: `('I', 'I1', ('a', '0'),
...)` drives current into net `a`. A `Current` mark on it copies that arrow.

| type | pins | colour | symbol |
|---|---|---|---|
| `R` | `p`, `n` | `#257eb8` | zigzag, six strokes, rounded peaks and lead ends |
| `L` | `p`, `n` | `#572581` | four-bump coil, offset from the leads by a jog |
| `C` | `p`, `n` | `#875e7f` | two straight plates |
| `Cpol` | `p`, `n` | `#875e7f` | polarized: `p`-side plate straight, `n`-side bowed. The bow is centred on the plate line, so its vertex is where the lead attaches |
| `V` | `p`, `n` | `#d12938` | circle with `+`/`−` |
| `I` | `p`, `n` | `#7b1d23` | circle with an arrow |
| `v` | `p`, `n` | `#d12938` | diamond with `+`/`−` |
| `i` | `p`, `n` | `#8f2329` | diamond with an arrow |
| `square` | `p`, `n` | `#000000` | plain block; its label is written **inside** it, shrunk to fit — see [art.md](art.md#text-inside-a-box) |
| `xbox` | `p`, `n` | `#000000` | block with a cross inside; generic element |
| `amp` | `in`, `out` | `#257eb8` | triangle pointing at `out`, corners rounded by `stroke-linejoin`. Its two leads stop differently — see [art.md](art.md#the-joint-contract) |

Each one, on the same two points:

```python base
from circuit_diagram import draw

netlist = [('R', 'X1', ('a', 'b'), 'R')]
placement = {'X1': '(0,0)-(0,3)'}
draw(netlist, placement, "part.svg")
```

```python compare
('R', 'X1', ('a', 'b'), 'R')
('L', 'X1', ('a', 'b'), 'L')
('C', 'X1', ('a', 'b'), 'C')
('Cpol', 'X1', ('a', 'b'), 'C')
('V', 'X1', ('a', 'b'), 'V')
('v', 'X1', ('a', 'b'), 'V')
('I', 'X1', ('a', 'b'), 'I')
('i', 'X1', ('a', 'b'), 'I')
('square', 'X1', ('a', 'b'), 'Z')
('xbox', 'X1', ('a', 'b'), 'X')
('amp', 'X1', ('a', 'b'), 'A')
```

### Sources split by quantity, not by dependence

Voltage sources are red whether independent or dependent; current sources are
dark red either way. **Independence selects the shape, not the colour** —
independent is a circle, dependent is a diamond. Uppercase `V`/`I` are
independent, lowercase `v`/`i` dependent.

## Multi-pin components

| type | pins | optional | notes |
|---|---|---|---|
| `opamp` | `inp`, `inn`, `out`, `cc`, `ee` | `cc`, `ee` | a triangle; placed by an `OpAmp`, not a segment — see below |
| `switch` | `p`, `a`, `b` | `b` | two pins is SPST, placed along a segment; three is SPDT, placed by a `Switch` — see [below](#two-way-switch). Contacts are solid white and drawn over the blade and leads |
| `gnd` | `p` | — | single pin, placed at a point ([how](input.md#grounds)); stub and all three bars round-capped |

The open terminals `port`, `gport`, `tap` and `gtap` have a section of their
own: [Terminals](#terminals).

### `opamp`

A blue triangle pointing at its output, with the `+` and `−` glyphs inside the
back edge, and a stub for each supply rail the netlist connects.

Five pins do not fit on a segment's two ends, so an op-amp is **placed by an
`OpAmp`**, which says where the triangle goes and, for each pin, the point that
pin's wire runs to:

```python base
from circuit_diagram import OpAmp, draw

netlist = [('opamp', 'U1', ('p', 'm', 'o'), None)]          # the netlist row
placement = {
    'U1': OpAmp(at='(2,1)', inp='(0,U1.inp)',               # and the placement
                inn='(0,U1.inn)', out='(4,1)'),
}
draw(netlist, placement, "opamp.svg")
```

| field | meaning |
|---|---|
| `at` | the triangle's centre |
| `inp`, `inn` | where each input's wire runs to |
| `out` | where the output's wire runs to |
| `cc`, `ee` | the same for the supply rails; left out, the stub is still drawn and ends where the art puts it |
| `flip` | `False` (default) puts `+` on top, `True` puts `−` on top. Only the inputs change places: the positive supply `cc` stays on the upper side |
| `facing` | `'right'` (default) or `'left'`: which side the output is on |

The other way up, facing left, and with both supply rails:

```python compare
{'U1': OpAmp(
    flip=True,
    at='(2,1)',
    inp='(0,U1.inp)',
    inn='(0,U1.inn)',
    out='(4,1)')}

{'U1': OpAmp(
    facing='left',
    at='(2,1)',
    inp='(4,U1.inp)',
    inn='(4,U1.inn)',
    out='(0,1)')}

('opamp', 'U1',
 ('p', 'm', 'o',
  'cc', 'ee'), None)
```

The pins' own coordinates are never written: the triangle is fixed art, so they
follow from `at`. To put something level with a pin, or run a wire into it, name
it: `(0,U1.inn)`, `U1.inn` ([how](input.md#naming-a-pin-instead-of-a-number)). Each lead is an ordinary wire from its pin to the point given
— straight where it can be, with one bend where it cannot — so validation,
junction dots and corner rounding treat it like any other wire.

Like a network box, an op-amp says nothing about where the rest of the circuit
goes, so a figure with one must be placed in full; automatic placement refuses
it. `amp` stays what it was: a two-terminal triangle for a gain block with no
second input.

Both rails are individually optional. Because optional pins trail, arity alone
cannot express a negative rail with no positive one — pass `None` at the `cc`
position for that, as the book does for an op-amp whose `ee` is a bare ground
and whose `cc` is not drawn at all.

It is drawn in the resistor blue, like `amp`.

### Two-way `switch`

A switch with its third pin, `b`, joins the common contact `p` to one of two
throws. Three pins do not fit on a segment either, so it is **placed by a
`Switch`**, which works the same way as an `OpAmp`:

```python base
from circuit_diagram import Switch, draw

netlist = [('switch', 'S1', ('in', 'a', 'b'), 'S_1')]       # the netlist row
placement = {
    'S1': Switch(at='(2,0)', p='(0,0)',                     # and the placement
                 a='(4,S1.a)', b='(4,S1.b)', to='a'),
}
draw(netlist, placement, "switch.svg")
```

| field | meaning |
|---|---|
| `at` | the symbol's centre |
| `p` | where the common contact's wire runs to |
| `a`, `b` | where each throw's wire runs to |
| `to` | `'a'` (default) or `'b'`: the throw the blade rests on |
| `facing` | `'right'` (default), `'left'`, `'up'` or `'down'`: which way the throws point |

Thrown the other way, and facing left and down:

```python compare
{'S1': Switch(
    to='b',
    at='(2,0)', p='(0,0)',
    a='(4,S1.a)',
    b='(4,S1.b)')}

{'S1': Switch(
    facing='left',
    at='(2,0)', p='(4,0)',
    a='(0,S1.a)',
    b='(0,S1.b)')}

{'S1': Switch(
    facing='down',
    at='(0,2)', p='(0,0)',
    a='(S1.a,4)',
    b='(S1.b,4)')}
```

`a` is the upper throw, or the left one when the switch faces up or down. To
have them the other way about, swap the two nets in the netlist row.

`to` only turns the blade. The netlist keeps all three nets apart whichever way
the switch is thrown, so nothing about the check changes with it.

Each wire leaves along the switch and turns once onto its point. A point on the
far side of its contact is reached by leaving sideways instead; one straight
back through the symbol is refused. Like an op-amp, a two-way switch needs the
whole figure placed, and automatic placement refuses it.

## Terminals

A terminal marks where the circuit is brought out — to be measured, or joined
to something the figure does not draw. It draws **only its mark**, never a line
between two marks, so a port is an open circuit: a line joining its terminals
would short the thing it stands for.

| type | pins | placed as | drawn as | the wire reaching it |
|---|---|---|---|---|
| `port` | `p`, `n` | a segment, like any two-pin part | two filled black dots, the size of a junction dot | black |
| `gport` | `p`, `n` | a segment | two hollow grey rings | grey, up to the first junction — see below |
| `tap` | `p` | a single point | one filled black dot, with its label beside it | black |
| `gtap` | `p` | a single point | one hollow grey ring | black |

A tap is half a port: one terminal and its label — the `a` and `b` of a
two-terminal network.

Each is added here to this circuit, whose wires run on past `R1`:

```python base
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', '0'), 'R'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(3,0)-(3,3)',
    'W1': '(0,0)-(5,0)',
    'W2': '(0,3)-(5,3)',
}
label_sides = {'V1': 'left', 'R1': 'left'}
draw(netlist, placement, "ends.svg", label_sides=label_sides)
```

```python compare
('port', 'P1', ('a', '0'), None), {'P1': '(5,0)-(5,3)'}
('gport', 'P1', ('a', '0'), None), {'P1': '(5,0)-(5,3)'}
```

```python compare
('tap', 'T1', ('a',), 'a'), {'T1': '(5,0)'}
('gtap', 'T1', ('a',), 'a'), {'T1': '(5,0)'}
```

### Placing them

- **A port** is placed like any two-pin part: a segment whose two ends are its
  two terminals, `p` first.
- **A tap** is placed at **one point**, not a segment, and its mark is drawn
  exactly there. Draw a wire to that point and the tap sits on the wire's end.
  A segment for a tap, or a point for anything else, is refused.

```python
'P1': '(9,0)-(9,3)',          # a port: terminals at (9,0) and (9,3)
'W_T': '(3,1.5)-(4,1.5)',     # a wire out from the junction at (3,1.5)
'T1': '(4,1.5)',              # a tap, on the wire's end
```

### The grey run-out

A `gport` stands a little apart from the circuit it measures, and the book
draws the wires out to it grey as well as its rings:

- **What greys:** every wire leading away from the `gport`'s terminals, through
  any corner.
- **Where it stops:** at the first junction or component. "First" is counted
  along the wire, not only at its ends: a rail written as one wire
  `(0,0)-(12,0)`, with branches meeting it at x = 3, 6 and 9, greys only from
  x = 9 out to the port.
- **What does not grey:** anything reached from a `port`, `tap` or `gtap`. A
  `gtap` is only a grey ring on a black wire.

Nothing about the run-out is written in the placement:

```python
'P1': '(9,0)-(9,6)',          # a gport
'W_out': '(6,0)-(9,0)',       # grey: it reaches the port
'W_top': '(3,0)-(6,0)',       # black: the junction at (6,0) stops the grey
```

### What all four share

- No junction dot is painted over a terminal — its own mark is the node.
- A wire ending on a terminal is not reported as a loose end.
- A `Voltage` on a port sits on the line through its two terminals, with the
  label between the `+` and `−` ([annotations.md](annotations.md#voltage-across-a-component)).
- The grey ring's size and stroke are `TERMINAL_RADIUS` and
  `GREY_TERMINAL_STROKE`; the dots use the junction dot's `NODE_RADIUS`.

## Relations

| type | targets | notes |
|---|---|---|
| `K` | two `L` components | mutual coupling |

A relation names components rather than nets and has no geometry of its own: it
is drawn from the placements of the two coils it couples, and it draws itself.
The label is tied to both coils by an arc — or by a pair of straight arrows,
when they are far apart.

The **polarity dots are not drawn unless you ask for them**: which end of each
coil carries one is the sign of `M`, and a `K` row does not say it — so the
figure does not claim it either. A `Coupling` annotation asks, and can change
the mark as well — see
[annotations.md](annotations.md#coupling--mutual-inductance). Dots at matching
ends mean one sign, opposite ends the other, as the book shows with two
otherwise identical coupled pairs.

Both targets must exist and both must be inductors. A coil cannot couple to
itself.

## Placement-only

Written only in the placement, under a name that is not in the netlist. Neither
joins nets, so neither can appear in a netlist.

| entry | written as | draws | notes |
|---|---|---|---|
| wire | a segment, `'W1': '(0,0)-(4,0)'` | a black line | electrically a short; gives a net its drawn corners. See [input.md](input.md#corners-come-from-wires) |
| network box | `Box(...)`, `'N': Box(left='(4,0)-(4,3)', label='N')` | a labelled rectangle | stands for a network the figure does not draw; each side given is a port. See [input.md](input.md#network-boxes) |
