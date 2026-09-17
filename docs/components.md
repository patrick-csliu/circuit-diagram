# Component Reference

[← documentation index](index.md)

Pin order is fixed per type. It is the order of the `nodes` tuple in a netlist
row, and the order `place` endpoints are matched against.

Colours are locked art; see [art.md](art.md) for provenance.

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
independent, lowercase `v`/`i` dependent, matching the previous project.

## Multi-pin components

| type | pins | optional | notes |
|---|---|---|---|
| `opamp` | `inp`, `inn`, `out`, `cc`, `ee` | `cc`, `ee` | **not drawn yet** — see below |
| `switch` | `p`, `a`, `b` | `b` | two pins is SPST, three is SPDT. Contacts are solid white and drawn over the blade and leads |
| `gnd` | `p` | — | single pin; stub and all three bars round-capped |
| `port` | `p`, `n` | — | see below |

### `port`

Two hollow terminals with **nothing drawn between them** — a port is an open
circuit, and a line joining the terminals would short the thing it represents.
The terminals are filled solid white and, like every other body, paint over any
wire running into them.

It still carries two pins, so the netlist records which nets the port observes
and validation still applies. This is how a solver's port element converts:

```python
("P1", "1", "0", 1)                  # solver
('port', 'P1', ('1', '0'), 'P')      # here
```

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
position for that, as in `temp/IMG_5466`, where `ee` is a bare ground and no
`cc` is drawn at all.

Colour is an open assumption: `elements_v2/op.svg` uses `#84bce1`, but that file
looks like an unfinished draft and the book art is distinctly darker. The
resistor blue is in force. See [art.md](art.md).

## Relations

| type | targets | notes |
|---|---|---|
| `K` | two `L` components | mutual coupling |

A relation names components rather than nets and has no geometry of its own.
Like `opamp`, it is **not drawn yet** and is reported in `drawing.skipped`. When
it lands it will render as a detached annotation — an `M` label with two arrows fanning out to
each coil — and each coupled inductor carries its own dot marker, whose side is
independent of the other's. Opposite dot sides flip the sign of `M`; compare
`temp/IMG_5468` with `temp/IMG_5469`.

Both targets must exist and both must be inductors. A coil cannot couple to
itself.

## Placement-only

| type | pins | notes |
|---|---|---|
| `wire` | `p`, `n` | rejected in a netlist |

A wire is electrically a short, so it carries no topology. It exists to give a
net its drawn corners. See [input.md](input.md#corners-come-from-wires).
