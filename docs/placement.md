# Placing Parts

[← documentation index](index.md)

You do not have to place anything: leave the placement out and the figure is
[laid out for you](layout.md). Place the parts yourself when you want the
figure to look exactly your way. Then place all of them: a part you forget is an
error. To say how you want only a few, use [`arrange=`](layout.md).

## A part goes between two points

A placement gives each part's name two points. `x` runs to the right and `y`
runs **down**:

<!-- concept: coordinates -->

```python
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_1'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('C', 'C1', ('b', '0'), 'C_1'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(0,0)-(3,0)',
    'C1': '(3,0)-(3,3)',
}
draw(netlist, placement, "placed.svg", labels={'V1': 'left'})
```

- **Make a part 3 long.** The symbols are drawn for that. A longer part has the
  same symbol and more wire.
- **Parts that meet at a point are connected** there.
- **The wire along the bottom was found for you.** The netlist says those ends
  are joined.

## The first node goes with the first point

<!-- concept: first-and-second -->

Turn the two points round and the part turns round. A source's `+` is always at
its first node.

## Wires

Place the parts, and the wires are found. They go round the parts, and cross one
another only where a way round would be much longer:

```python draw
from circuit_diagram import OpAmp, draw

netlist = [
    ('V',     'V1', ('in', '0'),     'V_1'),
    ('R',     'R1', ('in', 'n'),     'R_1'),
    ('R',     'R2', ('n', 'o'),      'R_2'),
    ('opamp', 'U1', ('0', 'n', 'o'), None),
    ('R',     'RL', ('o', '0'),      'R_L'),
    ('gnd',   'G1', ('0',),          None),
]
placement = {
    'V1': '(0,2)-(0,5)',
    'R1': '(0,U1.inn)-(3,U1.inn)',      # level with the - input
    'U1': OpAmp('(6,2)', flip=True),
    'R2': '(4.5,0)-(7.5,0)',
    'RL': '(9,2)-(9,5)',
    'G1': '(4.5,5)',
}
draw(netlist, placement, "found.svg", labels={'V1': 'left'})
```

To have a wire your way, write it. A name that is not in the netlist is a wire:

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_1'),
    ('R', 'R1', ('a', '0'), 'R_1'),
    ('R', 'R2', ('a', '0'), 'R_2'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(3,0)-(3,3)',
    'R2': '(6,0)-(6,3)',
    'top':    '(0,0)-(6,0)',
    'bottom': '(0,3)-(6,3)',
}
draw(netlist, placement, "rail.svg", labels={'V1': 'left'})
```

What is joined and what is not:

<!-- concept: joined -->

Wires you write stay as they are, and the others are found round them. If there is
no way for one, the figure is refused, and says which two pins it was for.

### Wires that cross

Two wires that cross are not connected, and have no dot. `crossing=` makes that
plainer to see:

```python base
from circuit_diagram import draw

netlist = [
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('c', 'd'), 'R_2'),
]
placement = {
    'R1': '(0,1)-(3,1)', 'W1': '(3,1)-(5,1)',
    'R2': '(4,1.8)-(4,4)', 'W2': '(4,-0.2)-(4,1.8)',
}
draw(netlist, placement, "crossing.svg")
```

```python compare
crossing="plain"
crossing="gap"
crossing="bump"
```

It is set for the whole figure, and the flatter wire is always the one that gives
way. A crossing right beside a dot, a corner or a part stays plain, as there is no
room.

## Grounds and terminals

A ground or a terminal has one pin, so it goes at one point:

```python base
from circuit_diagram import draw

netlist = [
    ('V',   'V1', ('a', '0'), 'V_1'),
    ('R',   'R1', ('a', '0'), 'R_1'),
    ('gnd', 'G1', ('0',),     None),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': '(3,0)-(3,3)',
    'top':    '(0,0)-(3,0)',
    'bottom': '(0,3)-(3,3)',
    'G1': '(1.5,3)',
}
draw(netlist, placement, "ground.svg", labels={'V1': 'left'})
```

```python compare
{'G1': '(0,3)'}
{'G1': '(3,3)-(4,3)'}
('tap', 'T1', ('a',), 'a'), {'T1': '(1.5,0)'}, labels={'T1': 'above'}
```

Give a ground two points to choose its stem's length and direction. A **port**
has two ends, like any other part: see
[terminals](components.md#ground-and-terminals).

## Use a pin's name for its point

Instead of working out where a part ended, name its pin. `R1.p` is the first
end of `R1` and `R1.n` the second:

| you write | it means |
|---|---|
| `R1.n` | the point where `R1` ends |
| `(5,R1.n)` | `x = 5`, level with that point |
| `(R1.n,5)` | `y = 5`, straight above or below that point |

```python draw
from circuit_diagram import draw

netlist = [
    ('V',   'V1', ('in', '0'),   'V_1'),
    ('R',   'R1', ('in', 'out'), 'R_1'),
    ('C',   'C1', ('out', '0'),  'C_1'),
    ('gnd', 'G1', ('0',),        None),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'R1': 'V1.p-(3,V1.p)',        # from the top of V1, level with it
    'C1': 'R1.n-(R1.n,V1.n)',     # down from the end of R1, as far as V1
    'G1': 'C1.n',
}
draw(netlist, placement, "named.svg", labels={'V1': 'left'})
```

Move `V1` and the rest follows. Wires have the same two names.

An op-amp and a two-way switch have more pins, and these are their names:

<!-- concept: pins -->

How those two are placed is on the [Components](components.md#opamp) page, and
[a part of your own](parts.md) with more pins is placed the same way.

## See the coordinates

Two pictures help while you work on a placement:

```python step
from circuit_diagram import Diagram

figure = Diagram(netlist := [
    ('V', 'V1', ('in', '0'),   'V_1'),
    ('R', 'R1', ('in', 'out'), 'R_1'),
    ('C', 'C1', ('out', '0'),  'C_1'),
], {'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'C1': '(3,0)-(3,3)'})

figure.save("with-a-grid.svg", grid=True)       # the figure on a grid
figure.sketch("sketch.svg")                     # every pin, wire and net named
```

`figure.show(grid=True)` and `figure.show(sketch=True)` show the same without
saving. When a figure is refused, the sketch still draws, with the reason under
it: see [When something goes wrong](troubleshooting.md).

## Draw it tighter

`component_scale` moves the points closer together and leaves the symbols as
they are:

```python base
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('a', '0'), 'V_1'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
]
placement = {
    'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'R2': '(3,0)-(3,3)',
}
draw(netlist, placement, "loop.svg", labels={'V1': 'left'})
```

```python compare
component_scale=1
component_scale=1.5
component_scale=2
```

## A network you do not draw

A `Box` stands for the rest of a circuit. It is only in the placement, and
each side you name is where two wires reach it:

```python draw
from circuit_diagram import Box, draw

netlist = [
    ('V', 'V1', ('a', 'b'), 'V_1'),
    ('R', 'R1', ('c', 'd'), 'R_L'),
]
placement = {
    'V1': '(0,0)-(0,3)',
    'N':  Box(left='(2,0)-(2,3)', right='(5,0)-(5,3)', label='N'),
    'R1': '(7,0)-(7,3)',
    'W1': '(0,0)-(2,0)', 'W2': '(0,3)-(2,3)',
    'W3': '(5,0)-(7,0)', 'W4': '(5,3)-(7,3)',
}
draw(netlist, placement, "box.svg", labels={'V1': 'left'})
```

`fill=` colours it, and `label=` takes a tuple for several lines. With one side
only, `depth=` says how wide it is. The wires that
end on the box are yours to write.

## Good to know

- A part or a wire may run at a slant: `'(0,0)-(3,3)'`.
- Points need not be whole numbers.
- A placement may be a file: see [Saving and loading](schematic.md).
