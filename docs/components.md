# Component Reference

[← documentation index](index.md)

Pin order is fixed per type. It is the order of the `nodes` tuple in a netlist
row, and the order `place` endpoints are matched against.

Colours are fixed art; [art.md](art.md) lists every value.

## Two-terminal components

The first pin `p` is the `+` / reference terminal and matches the first endpoint
in `place`. Reference direction runs `p → n`, which is what polarity marks and
default current-arrow directions derive from.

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

### Sources split by quantity, not by dependence

Voltage sources are red whether independent or dependent; current sources are
dark red either way. **Independence selects the shape, not the colour** —
independent is a circle, dependent is a diamond. Uppercase `V`/`I` are
independent, lowercase `v`/`i` dependent.

## Multi-pin components

| type | pins | optional | notes |
|---|---|---|---|
| `opamp` | `inp`, `inn`, `out`, `cc`, `ee` | `cc`, `ee` | **not drawn yet** — see below |
| `switch` | `p`, `a`, `b` | `b` | two pins is SPST, three is SPDT. Contacts are solid white and drawn over the blade and leads |
| `gnd` | `p` | — | single pin; stub and all three bars round-capped |

The open terminals `port`, `gport`, `tap` and `gtap` have a section of their
own: [Terminals](#terminals).

### `opamp`

**Declared but not drawn.** The type parses and validates like any other, but
there is no symbol builder for it, so `layout.build` reports it in
`drawing.skipped` and renders nothing. Placement is also unsolved: an op-amp has
more than two terminals, and a placement entry gives a component exactly two
endpoints. Use `amp` for a two-terminal triangle in the meantime.

The intended shape, when it lands: a blue triangle pointing right, with the `+`
and `−` glyphs **inset inside the left edge** rather than at the vertices,
`out` at the right apex, `cc` stubbing up from the top edge and `ee` down from
the bottom.

Both rails are individually optional. Because optional pins trail, arity alone
cannot express a negative rail with no positive one — pass `None` at the `cc`
position for that, as the book does for an op-amp whose `ee` is a bare ground
and whose `cc` is not drawn at all.

It will be drawn in the resistor blue, like `amp`.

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

```python
('port',  'P1', ('out', '0'), None)     # two dots
('gport', 'P2', ('out', '0'), None)     # two grey rings
('tap',   'Ta', ('a',),       'a')      # one dot, labelled a
('gtap',  'Tb', ('b',),       'b')      # one grey ring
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

A relation names components rather than nets and has no geometry of its own.
Like `opamp`, it is **not drawn yet** and is reported in `drawing.skipped`. When
it lands it will render as a detached annotation — an `M` label with two arrows fanning out to
each coil — and each coupled inductor carries its own dot marker, whose side is
independent of the other's. Opposite dot sides flip the sign of `M`, as the
book shows with two otherwise identical coupled pairs.

Both targets must exist and both must be inductors. A coil cannot couple to
itself.

## Placement-only

Written only in the placement, under a name that is not in the netlist. Neither
joins nets, so neither can appear in a netlist.

| entry | written as | draws | notes |
|---|---|---|---|
| wire | a segment, `'W1': '(0,0)-(4,0)'` | a black line | electrically a short; gives a net its drawn corners. See [input.md](input.md#corners-come-from-wires) |
| network box | `Box(...)`, `'N': Box(left='(4,0)-(4,3)', label='N')` | a labelled rectangle | stands for a network the figure does not draw; each side given is a port. See [input.md](input.md#network-boxes) |
