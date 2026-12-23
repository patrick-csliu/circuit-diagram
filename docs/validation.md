# Validation

[← documentation index](index.md)

A netlist says what the circuit *is*; a placement says how it is *drawn*. Because
the two are stated separately they can disagree, and validation is what finds
out. That check is the reason the netlist is required: a drawing tool with no
electrical model has nothing to check a drawing against.

## What gets checked

The drawing is turned back into a graph — which points are joined by wire — and
compared with the nets the netlist declares.

- **Coincident points** are the same electrical place.
- **A wire** joins its own two ends; a component never joins its own pins.
- **A T-junction** — a segment end landing on the *middle* of a wire — joins
  that point to the wire, at any angle, diagonal wires included.
- **A component's lead or body** joins nothing. Anything that ends partway along
  one is reported, because it is drawn joined there — unless it is on the lead of
  its own net.
- **A pin's net** comes from the netlist, the first endpoint of a placement
  being the component's first pin.

## The issues

`problems()` returns every issue at once, as a list of `Issue(kind, message)`.
An empty list means the drawing matches the netlist.

| kind | meaning | usual cause |
|---|---|---|
| `unplaced` | some netlist components have no placement | a component left out of a hand-written placement. Reported on its own, because the holes it leaves would otherwise show up as false `split`s |
| `short` | one drawn piece carries pins of two different nets | a wire joining things that should stay apart, or a component placed end-for-end |
| `split` | one net is drawn in more than one piece | a missing wire; the message names the pieces to join |
| `dangling` | a wire touches no component pin | a stray wire, or one stopping short of its pin |
| `scale` | the figure cannot be drawn at its `component_scale` | a segment too short once shrunk |

A component placed **end-for-end** usually shows as a `short`: its two pins swap
nets while the wires around it do not.

With a `component_scale`, the figure is checked again as it is drawn, because an
op-amp's pins stay where they are while the wires move. Those messages start with
`at component_scale=`.

Every message names the nets, components and coordinates involved, so it can be
acted on without opening the drawing.

## Using it

```python
from circuit_diagram import Diagram

figure = Diagram(netlist, placement)

figure.problems()      # [] when it matches; never raises
figure.check()         # raises ValidationError on a mismatch
```

Rendering validates by default:

```python
figure.svg()                    # raises ValidationError if the drawing is wrong
figure.svg(validate=False)      # draw it anyway
```

Drawing anyway is occasionally what you want — a deliberately dangling stub, or
a symbol sheet where a lone component's nets are open by construction.

The same checks work without a `Diagram`:

```python
from circuit_diagram import parse_netlist, parse_placement, problems

circuit = parse_netlist(netlist)
placements = parse_placement(placement, circuit)
problems(circuit, placements)
```

## When it fails

Look at the placement rather than the art. `figure.sketch("debug.svg")` draws
every pin, wire and net by name on a numbered grid, loose ends ringed in red
and every issue captioned underneath. It never validates and never raises,
because the placement worth looking at is the one that fails.

## What it does not check

Validation is electrical, not geometric. It does **not** report:

- two components placed on the same segment, one on top of the other;
- a component drawn across a wire it has no connection to, when no endpoint
  lands on it;
- labels that overlap.

A drawing produced automatically never has these; a hand-written placement can.
