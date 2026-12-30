# Make your own part

[← documentation index](index.md)

A component that is not built in — a lamp, a meter, a transistor — is a drawing
with its pins marked. You give it to a figure with `parts=`, and use it like any
other type.

## An open diode, start to finish

The built-in diode, `D`, is a solid triangle. This makes one drawn as an outline.

**1. Draw it** in an SVG file, by hand or in a drawing program:

```xml diode.svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">
  <circle id="pin1-p" cx="0"  cy="5" r="0.5"/>
  <circle id="pin2-n" cx="10" cy="5" r="0.5"/>

  <path d="M 0,0 L 10,5 L 0,10 Z  M 10,0 V 10" fill="none" stroke="black"/>
</svg>
```

The two circles say where the wires touch. They are not drawn. Everything else is
the shape.

**2. Load it and use it.** The file's name is the type's name:

```python draw
from circuit_diagram import Part, draw

netlist = [
    ('V',     'V1', ('in', '0'),  'V_s'),
    ('diode', 'D1', ('in', 'out'), 'D_1'),
    ('C',     'C1', ('out', '0'), 'C'),
    ('R',     'R1', ('out', '0'), 'R'),
    ('gnd',   'G1', ('0',),       None),
]
draw(netlist, path="rectifier.svg", parts=[Part.load("diode.svg")])
```

It is laid out, turned, labelled and checked like every other component.

**To start from something**, `Part.template("diode.svg")` writes a file with the
page and the pins already in it, and a faint resistor and voltage source at their
real size to draw next to. Ask for `pins=1` or `pins=3` for the other kinds.

**To see what you made**, `Part.load("diode.svg").show()` shows the part with its
pins marked, beside our own symbols.

## What you give

| | | |
|---|---|---|
| **name** | needed | the word you write in the netlist |
| **pins** | needed | each one's name, order, and the point its wire touches |
| **shape** | needed | the drawing |
| `upright` | optional | [a letter or a sign that stays level](#a-letter-or-a-sign-that-stays-level) |
| `like` | optional | [how it behaves](#how-it-behaves-like) in the layout |
| `color` | optional | black if left out |

There are three ways to give them, and they make the same part:

=== "A file"

    ```python
    diode = Part.load("diode.svg")
    ```

=== "SVG code"

    ```python
    diode = Part.from_svg("diode", """
    <svg viewBox="0 0 10 10">
      <circle id="pin1-p" cx="0"  cy="5" r="0.5"/>
      <circle id="pin2-n" cx="10" cy="5" r="0.5"/>
      <path d="M 0,0 L 10,5 L 0,10 Z M 10,0 V 10" fill="none" stroke="black"/>
    </svg>
    """)
    ```

=== "Only the shape"

    ```python
    diode = Part("diode", pins={'p': (0, 5), 'n': (10, 5)},
                 path="M 0,0 L 10,5 L 0,10 Z M 10,0 V 10")
    ```

A file suits a part you use often or drew in a program. The other two keep
everything in one notebook. In `Part(...)`, `path` is drawn as lines and `solid`
is filled in; the page is 10 by 10 unless you give `width` and `height`.

`parts=` takes a list of parts, of file names, or a whole folder:
`parts="my_parts/"`.

## How big to draw it

**The size you draw is the size you get.** Ten units of a drawing are one unit of
a figure's grid, for every part, so you can compare yours with ours:

<!-- sizes -->

| symbol | width × height |
|---|---|
| `C`, `Cpol` | 2 × 6 |
| `D` | 3 × 5 |
| `R` | 7 × 3 |
| `L` | 8 × 4 |
| `square`, `xbox`, `amp` | 7 × 7 |
| `V`, `I` | 9 × 9 |
| `v`, `i` | 11 × 11 |

Sizes are rounded. **5 to 15 looks right** next to the built-in symbols.

The page is the `viewBox`, and may be any size: `viewBox="0 0 24 12"` is a part 24
wide and 12 high. The only limit is room. Points in a figure are usually 3 grid
units apart, which is 30 units of a drawing:

- a part up to about 20 long leaves some wire on each side;
- one longer than 30 has to be placed by hand on a longer segment, as
  `'(0,0)-(5,0)'`;
- one more than 25 across reaches the next column, so automatic placement refuses
  it, and says so.

`component_scale` brings the points closer and leaves parts their size, so a
large part runs out of room sooner.

**A file in pixels or millimetres** has other units. Say how wide the part should
be, and its height follows: `Part.load("diode.svg", width=10)`.

## Pins

A pin is a small shape whose id is `pin`, a number, and a name:

```text
id="pin1-p"   ->  first in the netlist row,  D1.p
id="pin2-n"   ->  second in the row,         D1.n
```

The number is its place in the row. The name is what a placement calls it, as in
[naming a pin](placement.md#use-a-pins-name-for-its-point). Its centre is **exactly
where the wire touches**, and the edge it is on is the way the wire leaves.

| pins | where they go | placed by |
|---|---|---|
| 1 | on any edge | a point: `'P1': '(3,0)'` |
| 2, opposite each other | first in the middle of the left edge, second in the middle of the right | a segment: `'D1': '(0,0)-(3,0)'` |
| 2 otherwise, or more | on any edges | an [`At`](#more-pins-or-two-on-one-side) |

**Which way round.** Draw a two-pin part lying flat, pointing from its first pin to
its second. The placement turns it. A part with something on one side only, such
as an LED's arrows, has that side move over when it is turned round.

## A letter or a sign that stays level

A part turns with its wire, and a letter drawn in it would turn as well. Put the
letter in `upright`, and it is turned back about its own middle, so it always
reads the way you drew it:

<!-- concept: upright -->

```python draw
from circuit_diagram import Part, draw

meter = Part('meter', pins={'p': (0, 5), 'n': (10, 5)},
             path="M 0,5 A 5,5 0 1 0 10,5 A 5,5 0 1 0 0,5 Z",
             upright="M 3,3 L 5,7.4 L 7,3")

draw([
    ('V',     'V1', ('a', '0'), 'V_1'),
    ('R',     'R1', ('a', 'b'), 'R_1'),
    ('R',     'R2', ('b', '0'), 'R_2'),
    ('meter', 'M1', ('b', '0'), None),
], path="meter.svg", parts=[meter])
```

**Several marks** go in a list. Each is turned back on its own, as in the lower row
of the picture, so a `+` stays at the first pin and a `−` at the second:

```python draw
from circuit_diagram import Part, draw

source = Part('source', pins={'p': (0, 5), 'n': (10, 5)},
              path="M 0,5 A 5,5 0 1 0 10,5 A 5,5 0 1 0 0,5 Z",
              upright=["M 1.2,5 H 4 M 2.6,3.6 V 6.4",       # the +
                       "M 6,5 H 8.8"])                      # the -

draw([
    ('source', 'S1', ('a', '0'), 'V_1'),
    ('source', 'S2', ('a', 'b'), 'V_2'),
    ('R',      'R1', ('b', '0'), 'R_1'),
], {
    'S1': '(0,0)-(0,3)', 'S2': '(0,0)-(3,0)', 'R1': '(3,0)-(3,3)',
}, "signs.svg", parts=[source], labels={'S1': 'left'})
```

**In an SVG file**, put the marks in a group called `upright`. Each thing directly
inside it is one mark:

```xml
<g id="upright">
  <path d="M 1.2,5 H 4 M 2.6,3.6 V 6.4" fill="none" stroke="black"/>
  <path d="M 6,5 H 8.8" fill="none" stroke="black"/>
</g>
```

A mark is drawn as lines. For one that is filled in, write
`{'solid': "M ..."}` in place of the text; in a file, fill it. Keep marks short:
one that would stick out when the part is stood on end is refused.

## The rules

| rule | if it is broken |
|---|---|
| the shape stays on its page | `the shape runs from (0,5) to (14,5), off its 10 by 10 page` |
| a pin is on an edge, not a corner | `pin 'p' is at (3,4), which is not on an edge` |
| two pins on opposite edges sit in the middle of the left and the right one | `'p' belongs at (0,5)` |
| an upright mark fits the page, on end as well | `the upright mark does not fit its 10 by 4 page when the part is stood on end` |
| the shape touches every pin | `the shape does not touch pin 'p' at (0,5)` |
| pins are counted from 1 | `the pins are numbered 1, 3` |
| the name is not one of ours | `'R' is a built-in type` |
| a pin's name is a plain word | `a pin's name is a plain word` |

A name starts with a letter and holds letters, digits, `_` and `-`. It may not
differ from ours only in its capitals. A part that is placed by an `At` cannot call a pin `at`,
`facing`, `flip`, or a Python word such as `in`.

**What is not yours to set**: line thickness, rounded corners, the black wires,
where each wire stops, and how far off the label stands. They follow the built-in
symbols, so that a figure looks as if one hand drew it. In an SVG file, a stroke
becomes one of our lines whatever its width, and a fill becomes a solid shape. A
white fill counts as hollow.

## How it behaves: `like`

What a part looks like and what the layout does with it are separate. `like` gives
it a built-in behaviour:

| `like` | pins | what it does |
|---|---|---|
| left out | 1, 2, 3 | nothing special |
| `"gnd"` | 1 | goes at the bottom; all on one net are connected, with no wire drawn |
| `"supply"` | 1 | connected in the same way, and not sent to the bottom |
| `"V"` | 2 | goes on the left, when it is the only source |

A one-pin part stands the way you drew it. With its pin at the bottom of the page
it stands above its point; with its pin at the top it hangs below:

```python draw
from circuit_diagram import Part, draw

vcc = Part('vcc', pins={'p': (5, 10)}, like='supply',
           path="M 5,10 V 2  M 2,5 L 5,2 L 8,5")

netlist = [
    ('vcc', 'P1', ('v',),      'V_{CC}'),
    ('R',   'R1', ('v', '0'),  'R_1'),
    ('gnd', 'G1', ('0',),      None),
    ('vcc', 'P2', ('v',),      'V_{CC}'),
    ('C',   'C1', ('v', '0'),  'C_1'),
    ('gnd', 'G2', ('0',),      None),
]
draw(netlist, path="supplies.svg", parts=[vcc])
```

In a file, the same settings can be kept on the `<svg>` element, so that it needs
nothing else: `data-like="supply"` and `data-color="#c00000"`.

## Replacing one of ours

Many countries draw a resistor as a rectangle. Take over the name with
`replace=True`, and every `R` in that figure is drawn your way:

```python draw
from circuit_diagram import Part, draw

resistor = Part('R', pins={'p': (0, 2), 'n': (10, 2)}, height=4,
                path="M 0,0 H 10 V 4 H 0 Z", replace=True)

netlist = [
    ('V', 'V1', ('a', '0'), 'V_s'),
    ('R', 'R1', ('a', 'b'), 'R_1'),
    ('R', 'R2', ('b', '0'), 'R_2'),
]
draw(netlist, path="rectangles.svg", parts=[resistor])
```

Only the shape changes. The pins must be the same, a replaced `V` still goes on the
left, and the colour stays ours unless you give one. Other figures keep our `R`.

These can be replaced: `R`, `C`, `Cpol`, `D`, `V`, `I`, `v`, `i`, `xbox`, `amp`, `gnd`.
The others do something a shape alone cannot, and the error says what. In a file,
write `data-replace="true"`.

## More pins, or two on one side

A part whose wires do not run straight through it has no two ends to place. An `At`
places it: where its middle goes, and the point each pin's wire runs to.

```xml npn.svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">
  <circle id="pin1-b" cx="0" cy="5"  r="0.5"/>
  <circle id="pin2-c" cx="6" cy="0"  r="0.5"/>
  <circle id="pin3-e" cx="6" cy="10" r="0.5"/>

  <path d="M 0,5 H 3  M 3,1 V 9  M 3,4 L 6,1 V 0  M 3,6 L 6,9 V 10"
        fill="none" stroke="black"/>
  <path d="M 6,9 L 5,7 L 4,8 Z"/>
</svg>
```

```python base
from circuit_diagram import At, Part, draw

npn = Part.load("npn.svg")
parts = [npn]
netlist = [('npn', 'Q1', ('b', 'c', 'e'), 'Q_1')]
placement = {'Q1': At('(2,2)', b='(0,2)', c='(4,0)', e='(4,4)')}
draw(netlist, placement, "transistor.svg", parts=parts)
```

Each wire leaves the way its pin faces and turns once onto the point. `facing` is
where the drawing's right-hand side points, and `flip` swaps its top and bottom:

```python compare
{'Q1': At('(2,2)',
          b='(4,2)',
          c='(0,0)',
          e='(0,4)',
          facing='left')}

{'Q1': At('(2,2)',
          b='(2,4)',
          c='(0,0)',
          e='(4,0)',
          facing='up')}

{'Q1': At('(2,2)',
          b='(0,2)',
          c='(4,4)',
          e='(4,0)',
          flip=True)}
```

A pin you leave out has no wire of its own. Other parts can then run straight to
it, by its name:

```python draw
from circuit_diagram import At, Part, draw

netlist = [
    ('V',   'V1', ('in', '0'),     'V_s'),
    ('R',   'RB', ('in', 'b'),     'R_B'),
    ('npn', 'Q1', ('b', 'c', '0'), 'Q_1'),
    ('R',   'RC', ('v', 'c'),      'R_C'),
    ('V',   'V2', ('v', '0'),      'V_{CC}'),
    ('gnd', 'G1', ('0',),          None),
]
placement = {
    'Q1': At('(6,3)'),
    'V1': '(3,Q1.b)-(3,6)',
    'RB': '(3,Q1.b)-Q1.b',          # straight into the base
    'RC': '(Q1.c,0)-Q1.c',          # straight down into the collector
    'V2': '(9,0)-(9,6)',
    'G1': '(Q1.e,6)',
}
draw(netlist, placement, "amplifier.svg", parts=[Part.load("npn.svg")],
     labels={'V1': 'left'})
```

A part with **both pins on one side** is placed the same way:

```python draw
from circuit_diagram import At, Part, draw

speaker = Part('speaker', pins={'p': (0, 3), 'n': (0, 7)},
               path="M 0,3 H 3  M 0,7 H 3  M 3,1 H 6 V 9 H 3 Z "
                    "M 6,3 L 10,0 V 10 L 6,7")

draw([
    ('V',       'V1',  ('a', '0'), 'V_s'),
    ('R',       'R1',  ('a', 'b'), 'R_1'),
    ('speaker', 'LS1', ('b', '0'), 'LS'),
], {
    'V1':  '(0,0)-(0,3)',
    'R1':  '(0,0)-(3,0)',
    'LS1': At('(4.5,1.5)', p='(3,0)', n='(3,3)'),
}, "speaker.svg", parts=[speaker], labels={'V1': 'left'})
```

And so is **a chip**, with as many pins as it has:

```python draw
from circuit_diagram import At, Note, Part, TextStyle, draw

timer = Part('timer', width=30, height=30, path='M 0,0 H 30 V 30 H 0 Z', pins={
    'dis': (0, 5), 'thr': (0, 15), 'trig': (0, 25),
    'out': (30, 15), 'vcc': (15, 0), 'gnd': (15, 30)})

# each pin's name, and the side of the pin that is inside the chip
inside = {'dis': 'right', 'thr': 'right', 'trig': 'right',
          'out': 'left', 'vcc': 'below', 'gnd': 'above'}
names = [Note(f'U1.{pin}', rf'\mathrm{{{pin.upper()}}}', side=side,
              style=TextStyle(size=0.3)) for pin, side in inside.items()]

netlist = [
    ('timer', 'U1', ('d', 't', 't', 'o', 'v', '0'), r'\mathrm{NE555}'),
    ('V',     'V1', ('v', '0'), 'V_{CC}'),
    ('R',     'R1', ('v', 'd'), 'R_1'),
    ('R',     'R2', ('d', 't'), 'R_2'),
    ('C',     'C1', ('t', '0'), 'C_1'),
    ('R',     'RL', ('o', '0'), 'R_L'),
]
placement = {
    'U1': At('(7,4)'), 'V1': '(0,2)-(0,5)',
    'R1': '(3,0)-(3,3)', 'R2': '(3,3)-(3,6)', 'C1': '(3,6)-(3,9)',
    'RL': '(11,5)-(11,8)',
}
draw(netlist, placement, "timer.svg", parts=[timer], annotations=names,
     labels={'V1': 'left', 'R1': 'left', 'R2': 'left', 'C1': 'left'})
```

The drawing is yours, so the pins' names are not written for you. A `Note` at a pin,
on the side that is inside, writes one, as here.

A figure with such a part has to be placed in full. Automatic placement works with
parts that lie along a line. A `Voltage` needs a line too: put a `port` between two
nodes and mark that.

## Drawing it in a program

=== "Inkscape"

    1. Set the page to the part's size: **File › Document Properties**, 10 × 10 with
       the scale at 1.
    2. Draw the shape with its lines on the page.
    3. Put a small circle on each pin. In **Object › Object Properties**, set its
       label to `pin1-p`, `pin2-n`.
    4. Save as plain or Inkscape SVG.

=== "Figma"

    1. Draw in a frame, say 100 × 100.
    2. Put a small ellipse on each pin and rename its layer `pin1-p`, `pin2-n`.
    3. Export the frame as SVG with **Include "id" attribute** on.
    4. Load it at the size you want: `Part.load("diode.svg", width=10)`.

A pin placed by eye is moved onto its edge if it is within 0.3 of it. Some things
have no outline to take, and are refused with what to do about them:

| in the file | do this |
|---|---|
| text | turn it into paths |
| a picture | trace it, or draw over it |
| a clone or symbol | unlink it, so that it is a real copy |
| a gradient or pattern | use a plain colour |
| a dashed line | draw each dash |
| a clip, mask or filter | remove it |

## Parts to copy

The notebook [`own_parts.ipynb`](../examples/own_parts.ipynb) makes a few, step by
step. The gallery has [whole circuits](gallery/parts.md) made of parts like these.

[`examples/parts/`](../examples/parts/) has a diode, an LED, a zener diode, a battery, a
lamp, a voltmeter, an ammeter, a supply arrow, an NPN transistor and the rectangular resistor. A figure
saved as a [schematic file](schematic.md) carries the shapes it uses, so it opens
on a computer that does not have them.
