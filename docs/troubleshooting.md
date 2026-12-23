# When something goes wrong

[← documentation index](index.md)

## My circuit is refused

| the message says | why | what to do |
|---|---|---|
| `cannot be drawn without a crossing` | the layout never makes wires cross | place every part by hand. Wires may cross there, and are not joined unless one ends on the other |
| `has 3 connected pins` | an op-amp, a two-way switch or a three-pin part cannot be laid out for you | place the whole figure: see [op-amps](input.md#op-amps) and [two-way switches](input.md#two-way-switches) |
| `cannot be worked out around the parts that are placed` | some circuits cannot be fitted round part of a placement | place all of it, or none |
| `cannot be put left of` ... `different rails` | the order you placed two parts in needs another arrangement of the circuit | turn or drop one of the two, or place all of it |
| `is pinned horizontal, which means putting it inside a rail` | a part placed lying flat has another beside it, or no room on its rail | place it upright, or place all of it |
| `both pins are on the same net` | the part is shorted out | check its two nets in the netlist |
| `needs a wire that turns a corner` | both ways round run over something | write that wire yourself, as `'W1': '(0,0)-(3,0)'` |

## My drawing does not match its netlist

Look at it: `figure.show(sketch=True)` shows every pin, wire and net by name, with
the problems written underneath. [Checking a drawing](validation.md) explains each
kind. To draw it anyway, use `validate=False`.

## A label gives an error

Labels are LaTeX maths, set by matplotlib. It knows the usual maths, not all of
LaTeX.

| you want | write |
|---|---|
| `%`, `#`, `$` | `\%`, `\#`, `\$` |
| upright words | `r'\mathrm{load}'` |
| a unit after a number | `r'10\,\mathrm{k\Omega}'` |

Put `r` before the quote, so that Python leaves the backslashes alone.

## A wire misses an op-amp's pin

Its pins are rarely on whole numbers. Name the pin and not its coordinates:
`'(0,U1.inn)-U1.inn'`. See [naming a pin](input.md#naming-a-pin-instead-of-a-number).

## I want a PNG or a PDF

Figures are SVG only. To convert one, open it in a browser and print it to PDF, or
export it from Inkscape:

```bash
inkscape figure.svg --export-type=png --export-dpi=300
```

Most programs that take pictures, Word and PowerPoint included, take an SVG as it
is.

## The picture is empty on a dark page

The lines are black. Keep the white background, which is the default, or give a
light one: `background="#fff8e1"`.
