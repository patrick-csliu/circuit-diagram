"""The concept figures of the docs: an idea, seen rather than read.

``<!-- concept: coordinates -->`` in a page becomes ``FIGURES["coordinates"]``.
Each is a drawing made by the package itself with a few marks put over it, and
is made again whenever the site is built, so it cannot show something the
package no longer does.

A figure is a row of panels: a drawing, what is written over it, and the line
or two of code it goes with. Words in the code take the colour of the point
they are about.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html import escape

from circuit_diagram import (Current, Diagram, Mesh, Note, OpAmp, Part, Switch,
                             Voltage)

FIRST, SECOND, GREY, INK = "#d12938", "#1f7a3d", "#5b6b7a", "#222222"
SCALE = 54.0                    # the package's own: px to one grid unit
_SANS = "Segoe UI, Helvetica, Arial, sans-serif"
_MONO = "Consolas, Menlo, monospace"
_PX = 15.0                      # the size of the code under a drawing
_LINE = 21.0


@dataclass
class Panel:
    """A drawing with marks over it (in grid units) and code beneath."""

    figure: Diagram | None
    code: list = field(default_factory=list)    # lines: a str, or (text, colour)s
    marks: list = field(default_factory=list)
    title: str = ""
    grid: bool = False
    pad: tuple = (0.35, 0.35, 0.35, 0.35)       # left, top, right, bottom
    caption: str = ""                           # words under it, not code
    wide: float = 0.0                           # at least this wide, in px
    zoom: float = 1.0


# --- marks, in grid units ---------------------------------------------------

def dot(x, y, color, r=0.13, edge=0.04):
    return (f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}" stroke="#fff" '
            f'stroke-width="{edge}"/>')


def say(x, y, text, color=INK, size=0.3, anchor="middle", mono=False,
        bold=True):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
            f'font-weight="{600 if bold else 400}" text-anchor="{anchor}" '
            f'font-family="{_MONO if mono else _SANS}" paint-order="stroke" '
            f'stroke="#fff" stroke-width="0.09" stroke-linejoin="round">'
            f'{escape(text)}</text>')


def arrow(x1, y1, x2, y2, color=GREY, width=0.05):
    length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    hx, hy = x2 - 0.24 * ux, y2 - 0.24 * uy
    return (f'<path d="M {x1},{y1} L {hx},{hy}" stroke="{color}" '
            f'stroke-width="{width}" fill="none"/>'
            f'<path d="M {x2},{y2} L {hx - 0.1 * uy},{hy + 0.1 * ux} '
            f'L {hx + 0.1 * uy},{hy - 0.1 * ux} Z" fill="{color}"/>')


def span(x1, x2, y, text, color=GREY):
    """A width, measured along the drawing."""
    return (arrow((x1 + x2) / 2, y, x1, y, color, 0.035)
            + arrow((x1 + x2) / 2, y, x2, y, color, 0.035)
            + say((x1 + x2) / 2, y - 0.12, text, color, 0.27))


def ends(figure, name):
    """Red on a part's first point and green on its second."""
    p = figure.placements[name]
    return [dot(p.start.x, p.start.y, FIRST), dot(p.end.x, p.end.y, SECOND)]


# --- putting them together --------------------------------------------------

def _line(parts, x, y) -> str:
    if isinstance(parts, str):
        parts = [(parts, INK)]
    spans = "".join(
        f'<tspan fill="{color}" font-weight="{400 if color == INK else 700}">'
        f'{escape(text)}</tspan>' for text, color in parts)
    return (f'<text x="{x:g}" y="{y:g}" font-family="{_MONO}" '
            f'font-size="{_PX:g}" xml:space="preserve">{spans}</text>')


def _wide(parts) -> float:
    text = parts if isinstance(parts, str) else "".join(t for t, _c in parts)
    return len(text) * _PX * 0.56


def _drawing(panel: Panel) -> tuple[str, float, float]:
    """The panel's drawing with its marks: the SVG, its width and height."""
    svg = panel.figure.svg(grid=panel.grid, background=None)
    w, h = map(float, re.search(r'viewBox="0 0 (\S+) (\S+)"', svg).groups())
    left, top, right, bottom = (v * SCALE for v in panel.pad)
    svg = svg[:svg.rindex("</g></svg>")] + "".join(panel.marks) + "</g></svg>"
    w, h = w + left + right, h + top + bottom
    svg = re.sub(r'width="\S+" height="\S+" viewBox="0 0 \S+ \S+"',
                 f'width="{w * panel.zoom:g}" height="{h * panel.zoom:g}" '
                 f'viewBox="{-left:g} {-top:g} {w:g} {h:g}"', svg, count=1)
    return svg, w * panel.zoom, h * panel.zoom


def compose(panels: list[Panel], gap: float = 26.0) -> str:
    made = [_drawing(p) for p in panels]
    wides = [max(w, p.wide, *map(_wide, p.code)) if p.code else max(w, p.wide)
             for p, (_s, w, _h) in zip(panels, made)]
    head = 26.0 if any(p.title for p in panels) else 0.0
    tall = max(h for _s, _w, h in made)
    lines = max(len(p.code) + bool(p.caption) for p in panels)
    width = sum(wides) + gap * (len(panels) - 1) + 20
    height = head + tall + (lines * _LINE + 12 if lines else 0) + 12
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}" '
           f'height="{height:g}" viewBox="0 0 {width:g} {height:g}">'
           f'<rect width="{width:g}" height="{height:g}" fill="#ffffff"/>']
    x = 10.0
    for i, (panel, (svg, w, h), wide) in enumerate(zip(panels, made, wides)):
        if i:
            out.append(f'<path d="M {x - gap / 2:g},10 V {height - 10:g}" '
                       f'stroke="#d9dee3" stroke-width="1"/>')
        if panel.title:
            out.append(f'<text x="{x + wide / 2:g}" y="22" font-family="{_SANS}" '
                       f'font-size="16" font-weight="600" text-anchor="middle" '
                       f'fill="{INK}">{escape(panel.title)}</text>')
        out.append(re.sub(r"<svg ", f'<svg x="{x + (wide - w) / 2:g}" '
                          f'y="{head + (tall - h) / 2:g}" ', svg, count=1))
        for k, line in enumerate(panel.code):
            out.append(_line(line, x + (wide - max(map(_wide, panel.code))) / 2,
                             head + tall + 18 + k * _LINE))
        if panel.caption:
            out.append(f'<text x="{x + wide / 2:g}" y="{head + tall + 18:g}" '
                       f'font-family="{_SANS}" font-size="15" fill="{GREY}" '
                       f'text-anchor="middle">{escape(panel.caption)}</text>')
        x += wide + gap
    return "".join(out) + "</svg>"


def stack(rows: list[str]) -> str:
    """Rows of panels, one under another, with a line between."""
    sizes = [tuple(map(float, re.search(r'viewBox="0 0 (\S+) (\S+)"', row)
                       .groups())) for row in rows]
    width, height = max(w for w, _h in sizes), sum(h for _w, h in sizes)
    out, y = [], 0.0
    for row, (_w, h) in zip(rows, sizes):
        if y:
            out.append(f'<path d="M 10,{y:g} H {width - 10:g}" stroke="#d9dee3" '
                       f'stroke-width="1"/>')
        out.append(row.replace("<svg ", f'<svg y="{y:g}" ', 1))
        y += h
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:g}" '
            f'height="{height:g}" viewBox="0 0 {width:g} {height:g}">'
            f'<rect width="{width:g}" height="{height:g}" fill="#ffffff"/>'
            + "".join(out) + "</svg>")


# --- the figures -------------------------------------------------------------

_RC = [('V', 'V1', ('a', '0'), 'V_1'), ('R', 'R1', ('a', 'b'), 'R_1'),
       ('C', 'C1', ('b', '0'), 'C_1')]


def coordinates() -> str:
    """Where a point is: x to the right, y down."""
    figure = Diagram(_RC, {'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)',
                           'C1': '(3,0)-(3,3)', 'W1': '(0,3)-(3,3)'},
                     labels={'C1': 'right'})
    marks = [arrow(-0.2, -1.15, 3.6, -1.15), say(3.85, -1.05, "x", GREY, 0.36),
             arrow(-1.35, -0.2, -1.35, 3.5), say(-1.35, 3.9, "y", GREY, 0.36),
             dot(0, 0, FIRST), dot(3, 0, FIRST), dot(0, 3, FIRST),
             dot(3, 3, FIRST),
             say(-0.2, -0.22, "(0,0)", FIRST, anchor="end"),
             say(3.2, -0.22, "(3,0)", FIRST, anchor="start"),
             say(-0.2, 3.42, "(0,3)", FIRST, anchor="end"),
             say(3.2, 3.42, "(3,3)", FIRST, anchor="start")]
    return compose([Panel(figure, [
        [("'V1': '", INK), ("(0,0)-(0,3)", FIRST), ("'      down the left", INK)],
        [("'R1': '", INK), ("(0,0)-(3,0)", FIRST), ("'      along the top", INK)],
        [("'C1': '", INK), ("(3,0)-(3,3)", FIRST), ("'      down the right", INK)]],
        marks, grid=True, pad=(0.9, 0.3, 1.0, 0.7))])


THIRD = "#1f5fbf"


def nets() -> str:
    """Parts that share a node are connected there."""
    figure = Diagram(_RC, {'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)',
                           'C1': '(3,0)-(3,3)', 'W1': '(0,3)-(3,3)'},
                     labels={'V1': 'left'})

    def run(d, color):
        return (f'<path d="{d}" fill="none" stroke="{color}" '
                f'stroke-width="0.12" stroke-linecap="round" '
                f'stroke-linejoin="round"/>')
    marks = [run("M 0,0.92 V 0 H 1.02", FIRST),
             run("M 1.98,0 H 3 V 1.3", SECOND),
             run("M 0,2.08 V 3 H 3 V 1.7", THIRD),
             say(-0.1, -0.2, "a", FIRST, 0.4), say(3.1, -0.2, "b", SECOND, 0.4),
             say(1.5, 3.5, "0", THIRD, 0.4)]
    a, b, zero = ("'a'", FIRST), ("'b'", SECOND), ("'0'", THIRD)

    def row(kind, name, one, two, label):
        return [(f"('{kind}', '{name}', (", INK), one, (", ", INK), two,
                (f"), '{label}')", INK)]
    return compose([Panel(figure, [row('V', 'V1', a, zero, 'V_1'),
                                   row('R', 'R1', a, b, 'R_1'),
                                   row('C', 'C1', b, zero, 'C_1')],
                          marks, pad=(0.2, 0.1, 0.3, 0.4))])


def _both(kind, name, label, at, title, second="0"):
    figure = Diagram([(kind, name, ('a', second), label)], {name: at})
    first, last = at.split("-")
    p = figure.placements[name]
    upright = p.start.x == p.end.x
    dx, dy = (0.25, 0.1) if upright else (0, -0.3)
    anchor = "start" if upright else "middle"
    return Panel(figure, [
        [(f"('{kind}', '{name}', (", INK), ("'a'", FIRST), (", ", INK),
         (f"'{second}'", SECOND), ("), ...)", INK)],
        [(f"'{name}': '", INK), (first, FIRST), ("-", INK), (last, SECOND),
         ("'", INK)]],
        [*ends(figure, name),
         say(p.start.x + dx, p.start.y + dy, "a", FIRST, 0.36, anchor),
         say(p.end.x + dx, p.end.y + dy, second, SECOND, 0.36, anchor)],
        title, pad=(0.6, 0.6, 0.6, 0.5))


def first_and_second() -> str:
    """The first node goes with the first point."""
    return compose([
        _both('R', 'R1', 'R_1', '(0,0)-(3,0)', "lying flat", "b"),
        _both('V', 'V1', 'V_1', '(0,0)-(0,3)', "a source: + is the first"),
        _both('V', 'V1', 'V_1', '(0,3)-(0,0)', "the points turned round")])


def joined() -> str:
    """What touches is joined, and what crosses is not."""
    r = [('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('b', 'c'), None)]
    tee = [('R', 'R1', ('a', '0'), None), ('R', 'R2', ('a', '0'), None)]
    cross = [('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('c', 'd'), None)]

    def show(net, places, title, line, marks=()):
        return Panel(Diagram(net, places), [line], list(marks), title,
                     pad=(0.3, 0.3, 0.3, 0.3))
    return compose([
        show(r, {'R1': '(0,0)-(3,0)', 'R2': '(3,0)-(3,3)'},
             "joined", "two ends at one point", [dot(3, 0, FIRST)]),
        show(tee, {'R1': '(0,0)-(0,3)', 'R2': '(1.5,0)-(1.5,3)',
                        'W1': '(0,0)-(3,0)', 'W2': '(0,3)-(1.5,3)'},
             "joined", "an end on a wire", [dot(1.5, 0, FIRST)]),
        show(cross, {'R1': '(0,2.4)-(2.4,2.4)', 'W1': '(2.4,2.4)-(4.2,2.4)',
                     'R2': '(3.3,-0.4)-(3.3,1.8)', 'W2': '(3.3,1.8)-(3.3,3)'},
             "not joined", "two lines crossing", [])])


def current() -> str:
    """Which way a current mark points."""
    def one(kind, label, title, line, **kw):
        figure = Diagram([(kind, 'X', ('a', 'b'), label)], {'X': '(0,0)-(0,3)'},
                         annotations=[Current('X', 'i', **kw)])
        return Panel(figure, [line], [
            *ends(figure, 'X'), say(-0.25, 0.1, "a", FIRST, 0.36, "end"),
            say(-0.25, 3.1, "b", SECOND, 0.36, "end")], title,
            pad=(0.7, 0.4, 0.4, 0.4))
    return compose([
        one('R', 'R_1', "first to second", "Current('R1', 'i')"),
        one('R', 'R_1', "the other way", "Current('R1', 'i', toward='p')",
            toward='p'),
        one('I', 'I_1', "a current source: with its arrow", "Current('I1', 'i')")])


def voltage() -> str:
    """Where the + goes."""
    def one(title, line, at='(0,0)-(0,3)', **kw):
        figure = Diagram([('R', 'R1', ('a', 'b'), 'R_1')], {'R1': at},
                         annotations=[Voltage('R1', 'v', **kw)])
        p = figure.placements['R1']
        up = p.start.x == p.end.x
        move = (0.25, 0.1, "start") if up else (0, 0.45, "middle")
        return Panel(figure, [line], [
            *ends(figure, 'R1'),
            say(p.start.x + move[0], p.start.y + move[1], "a", FIRST, 0.36, move[2]),
            say(p.end.x + move[0], p.end.y + move[1], "b", SECOND, 0.36, move[2])],
            title, pad=(0.4, 0.4, 0.7, 0.6))
    return compose([
        one("+ at the first node", "Voltage('R1', 'v')"),
        one("the other way", "Voltage('R1', 'v', plus='n')", plus='n'),
        one("a flat part", "Voltage('R1', 'v', side='above')",
            '(0,0)-(3,0)', side='above')])


_FILTER = [('V', 'V1', ('a', '0'), 'V_1'), ('R', 'R1', ('a', 'b'), 'R_1'),
           ('C', 'C1', ('b', '0'), 'C_1'), ('R', 'R2', ('b', 'c'), 'R_2'),
           ('C', 'C2', ('c', '0'), 'C_2'), ('gnd', 'G', ('0',), None)]


def how_much() -> str:
    """None, one, two and all of the parts placed."""
    def one(title, arrange, code):
        return Panel(Diagram(_FILTER, arrange=arrange), code, [], title,
                     pad=(0.1, 0.1, 0.1, 0.1))
    return compose([
        one("nothing", None, ["draw(netlist)"]),
        one("one part: an edge", {'V1': 'right'},
            ["draw(netlist, arrange=", "     {'V1': 'right'})"]),
        one("one part: how it stands", {'R2': '(3,0)-(6,0)'},
            ["draw(netlist, arrange=", "     {'R2': '(3,0)-(6,0)'})"])])


def order() -> str:
    """Several parts placed: the order is kept, not the numbers."""
    def one(title, arrange):
        return Panel(Diagram(_FILTER, arrange=arrange),
                     [f"'{n}': '{at}'" for n, at in arrange.items()], [],
                     title, pad=(0.1, 0.1, 0.1, 0.1))
    return compose([
        one("source, C1, C2", {'V1': '(0,0)-(0,3)', 'C1': '(3,0)-(3,3)',
                               'C2': '(6,0)-(6,3)'}),
        one("C2, C1, source", {'C2': '(0,0)-(0,3)', 'C1': '(3,0)-(3,3)',
                               'V1': '(6,0)-(6,3)'})])


def opamp_pins() -> str:
    """An op-amp's pins, by name."""
    spec = OpAmp(at='(3,3)', inp='(1,U1.inp)', inn='(1,U1.inn)', out='(5,3)')
    figure = Diagram([('opamp', 'U1', ('p', 'm', 'o', 'c', 'e'), None)],
                     {'U1': spec})
    pin = figure.placements['U1'].spec.pins('U1')
    marks = [dot(p.x, p.y, FIRST, 0.09) for n, p in pin.items()
             if n in ("inp", "inn", "out", "cc", "ee")]
    marks += [say(1.0, pin['inp'].y - 0.2, "inp", FIRST, 0.3, "start", True),
              say(1.0, pin['inn'].y + 0.42, "inn", FIRST, 0.3, "start", True),
              say(5.0, 2.8, "out", FIRST, 0.3, "end", True),
              say(pin['cc'].x + 0.2, pin['cc'].y + 0.05, "cc", FIRST, 0.3,
                  "start", True),
              say(pin['ee'].x + 0.2, pin['ee'].y + 0.15, "ee", FIRST, 0.3,
                  "start", True)]
    s = Diagram([('switch', 'S1', ('p', 'a', 'b'), None)],
                {'S1': Switch(at='(3,1)', p='(1.5,1)', a='(4.8,0)', b='(4.8,2)')})
    at = s.placements['S1'].spec.pins('S1')
    marks2 = [dot(p.x, p.y, FIRST, 0.09) for n, p in at.items()
              if n in ("p", "a", "b")]
    marks2 += [say(1.6, 0.8, "p", FIRST, 0.3, "start", True),
               say(4.75, -0.15, "a", FIRST, 0.3, "end", True),
               say(4.75, 2.42, "b", FIRST, 0.3, "end", True)]
    return compose([
        Panel(figure, ["U1.inp  U1.inn  U1.out  U1.cc  U1.ee"], marks, "op-amp",
              pad=(0.4, 0.4, 0.4, 0.4)),
        Panel(s, ["S1.p  S1.a  S1.b"], marks2, "two-way switch",
              pad=(0.4, 0.4, 0.4, 0.4))])


def marks() -> str:
    """The four things that can be said about a circuit."""
    net = [('V', 'V1', ('a', '0'), 'V_1'), ('R', 'R1', ('a', '0'), 'R_1')]
    at = {'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)', 'W1': '(0,0)-(3,0)',
          'W2': '(0,3)-(3,3)'}

    def one(title, mark, line):
        return Panel(Diagram(net, at, annotations=[mark],
                             labels={'V1': 'left'}), [line], [], title,
                     pad=(0.1, 0.1, 0.1, 0.1))
    return stack([
        compose([
            one("a voltage", Voltage('R1', 'v', side='left'),
                "Voltage('R1', 'v')"),
            one("a current", Current('R1', 'i', side='left'),
                "Current('R1', 'i')")]),
        compose([
            one("a mesh loop", Mesh((1.5, 1.5), 'i_1'),
                "Mesh((1.5, 1.5), 'i_1')"),
            one("a word", Note('R1.p', 'a', side='above'),
                "Note('R1.p', 'a', side='above')")])])


def upright() -> str:
    """A part turns with its wire, and each upright mark is turned back."""
    pins = {'p': (0, 5), 'n': (10, 5)}
    ring = "M 0,5 A 5,5 0 1 0 10,5 A 5,5 0 1 0 0,5 Z"

    def one(title, caption, drawn, middles, on_end):
        """The ring in black and its marks in red, a green dot at the middle
        of each. ``middles`` are how far along the part the marks sit."""
        part = Part('meter', pins=pins, path=ring, upright=drawn, color=FIRST)
        figure = Diagram([('meter', 'M1', ('a', 'b'), None)],
                         {'M1': '(0,0)-(0,2)' if on_end else '(0,0)-(2,0)'},
                         parts=[part])

        class Recoloured:
            """The figure, with the ring -- which is drawn first -- in black."""

            def __getattr__(self, name):
                return getattr(figure, name)

            def svg(self, **kw):
                return figure.svg(**kw).replace(f'stroke="{FIRST}"',
                                                'stroke="#000000"', 1)
        dots = [dot(*((0, 1.0 + m) if on_end else (1.0 + m, 0)), SECOND,
                    0.045, 0) for m in middles]
        return Panel(Recoloured(), [], dots, title, pad=(-0.2, -0.3, -0.2, -0.3),
                     caption=caption, wide=290, zoom=1.9)

    letter, turned = "M 3,2.8 L 5,7.2 L 7,2.8", "M 7.2,3 L 2.8,5 L 7.2,7"
    plus, minus = "M 1.2,5 H 4 M 2.6,3.6 V 6.4", "M 6,5 H 8.8"
    bar = "M 7.4,3.6 V 6.4"
    both = (-0.24, 0.24)
    return stack([
        compose([
            one("1. You draw it flat", "black is path, red is upright", letter,
                [0], False),
            one("2. The part stands up", "everything turns with the wire",
                turned, [0], True),
            one("3. The mark turns back", "about its own middle (green)",
                letter, [0], True)]),
        compose([
            one("Two marks", "a + and a \N{MINUS SIGN}", [plus, minus], both,
                False),
            one("They turn with the part",
                "the \N{MINUS SIGN} has become a bar", [plus, bar], both, True),
            one("Each turns back",
                "+ stays at its end, \N{MINUS SIGN} at the other",
                [plus, minus], both, True)])])


def series() -> str:
    """Three steps of one circuit, each cropped to itself and on one sheet."""
    v, r = ('V', 'V1', ('a', '0'), 'V_s'), ('R', 'R1', ('a', 'b'), 'R_1')
    c, load = ('C', 'C1', ('b', '0'), 'C_1'), ('R', 'R2', ('b', '0'), 'R_2')
    at = {'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'C1': '(3,0)-(3,3)',
          'R2': '(6,0)-(6,3)', 'W1': '(3,0)-(6,0)', 'W2': '(0,3)-(6,3)'}
    first = Diagram([v, ('R', 'R1', ('a', '0'), 'R_1')], {
        'V1': at['V1'], 'R1': at['R1'], 'W1': '(3,0)-(3,3)', 'W2': '(0,3)-(3,3)'},
        labels={'V1': 'left'})
    second = Diagram([v, r, c], {**{n: at[n] for n in ('V1', 'R1', 'C1')},
                                 'W2': '(0,3)-(3,3)'}, labels={'V1': 'left'})
    third = Diagram([v, r, c, load], at, labels={'V1': 'left'})
    steps = (first, second, third)
    pages = [f._page() for f in steps]
    sheet = tuple(pick(p[i] for p in pages)
                  for i, pick in enumerate((min, min, max, max)))
    wide, gap = 210.0, 14.0
    out, y = [], 0.0
    for title, sheets in (("each cropped to itself", pages),
                          ("save_series: one sheet for all", [sheet] * 3)):
        out.append(f'<text x="0" y="{y + 16:g}" font-family="sans-serif" '
                   f'font-size="15" fill="{INK}">{title}</text>')
        y += 26
        tall = 0.0
        for k, (figure, page) in enumerate(zip(steps, sheets)):
            high = wide * (page[3] - page[1]) / (page[2] - page[0])
            picture = figure._on(page)
            start = picture.index(">")
            size = picture[picture.index("viewBox"):start]
            x = k * (wide + gap)
            out.append(f'<svg x="{x:g}" y="{y:g}" width="{wide:g}" '
                       f'height="{high:g}" {size}>{picture[start + 1:]}')
            out.append(f'<rect x="{x:g}" y="{y:g}" width="{wide:g}" '
                       f'height="{high:g}" fill="none" stroke="{GREY}"/>')
            tall = max(tall, high)
        y += tall + 20
    across = 3 * wide + 2 * gap + 2
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{across:g}" '
            f'height="{y:g}" viewBox="-1 0 {across:g} {y:g}">'
            f'<rect x="-1" width="{across:g}" height="{y:g}" fill="#ffffff"/>'
            + "".join(out) + "</svg>")


FIGURES = {
    "series": series,
    "coordinates": coordinates, "first-and-second": first_and_second,
    "joined": joined, "current": current, "voltage": voltage,
    "how-much": how_much, "order": order, "nets": nets,
    "pins": opamp_pins, "marks": marks, "upright": upright,
}
