# Letting It Lay Out

[← documentation index](index.md)

Give only the netlist and the whole figure is worked out. With `arrange=` you say
how you want some of the parts, and the rest is worked out around them.

<!-- concept: how-much -->

## What to ask for

| parts in `arrange` | write | what it means |
|---|---|---|
| none | nothing | everything is chosen for you |
| **one** | `'left'` or `'right'` | that edge of the figure |
| | two points | how the part stands |
| **two** | `'left'` and `'right'` | one at each edge |
| | two points each | how they stand, and their order |
| **three or more** | two points each | how they stand, and their order |

These are hints, not positions: the figure is laid out so that they hold. When you
want every part exactly where you say, use [`placement=`](placement.md) instead. A
figure takes one or the other.

## One part at an edge

```python base
from circuit_diagram import draw

netlist = [
    ('V',   'V1', ('a', '0'), 'V_1'),
    ('R',   'R1', ('a', 'b'), 'R_1'),
    ('C',   'C1', ('b', '0'), 'C_1'),
    ('R',   'R2', ('b', 'c'), 'R_2'),
    ('C',   'C2', ('c', '0'), 'C_2'),
    ('gnd', 'G1', ('0',),     None),
]
placement = None
draw(netlist, path="nothing.svg")
```

```python compare
arrange={'V1': 'right'}
arrange={'V1': 'left', 'C2': 'right'}
```

## How a part stands

Two points say whether a part lies flat or stands up, and which way round:

```python compare
arrange={'R2': '(0,0)-(3,0)'}
arrange={'R2': '(0,0)-(0,3)'}
arrange={'V1': '(0,3)-(0,0)'}
```

**With one part, the numbers do nothing else.** `(0,0)-(0,3)` and `(9,0)-(9,3)`
give the same figure: both say "upright, first node on top". To choose a side,
write `'left'` or `'right'`. A part cannot be asked for at a slant.

## The order of several parts

With two or more parts, the numbers also say how they sit to one another:

<!-- concept: order -->

- **upright parts** keep their order from left to right, and two with the same
  `x` share a column;
- **flat parts** keep their order from top to bottom.

Only the order counts, not the distance: `x = 6` and `x = 100` say the same.
The finished figure starts at `x = 0` and gives every part 3 units.

This is enough to ask for a shape. Five parts make a bridge look like one:

```python draw
from circuit_diagram import draw

netlist = [
    ('V', 'V1', ('t', '0'), 'V_1'),
    ('R', 'R1', ('t', 'l'), 'R_1'),
    ('R', 'R2', ('t', 'r'), 'R_2'),
    ('R', 'R3', ('l', '0'), 'R_3'),
    ('R', 'R4', ('r', '0'), 'R_4'),
    ('R', 'R5', ('l', 'r'), 'R_5'),
]
draw(netlist, path="bridge.svg", arrange={
    'R1': '(3,0)-(3,3)', 'R2': '(6,0)-(6,3)',
    'R3': '(3,3)-(3,6)', 'R4': '(6,3)-(6,6)',
    'R5': '(3,3)-(6,3)',
})
```

## What is chosen for you

A figure is made to read like a textbook's, as far as the circuit allows:

- **The ground runs along the bottom**, and so does a net called `0`, `gnd` or
  `GND`. Parts stand on it.
- **It starts at the left** with the source, `+` on top, or with a port if there
  is no source.
- **It ends at the right** with the output: the last port.
- **It is small and flat**, so a filter comes out as a ladder.
- **No wires cross.**
- **Separate circuits** in one netlist are drawn side by side.

The same netlist always gives the same figure.

## Keep a figure and change it

When the figure is nearly right, look where its parts are, and move the ones you
want elsewhere:

```python step
from circuit_diagram import draw

figure = draw([
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
    ('R', 'R3', ('b', 'c'), 'R_3'),
    ('C', 'C1', ('c', '0'), 'C'),
])
figure.sketch("sketch.svg")                     # the points of every part

figure.move({'C1': '(9,0)-(9,3)'})              # 3 further to the right
figure.save("moved.svg")
```

Only the parts you name move, and the wires are found again. To go on with the
figure another day, [save it](schematic.md).

## When you have to place every part

| in the circuit | why |
|---|---|
| an op-amp, a two-way switch, or a part of your own that does not lie along a line | it has no two ends to lay out between. You place the parts, and the wires are found |
| a network box | nothing in the netlist says where it goes |
| wires that must cross | only you can say where: see [Wires that cross](placement.md#wires-that-cross) |

The message names the part, and [Placing parts](placement.md) shows how.
