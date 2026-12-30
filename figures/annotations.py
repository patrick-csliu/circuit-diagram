"""The dressing sheet: everything drawn *beside* a circuit rather than in it.

Labels name a component; annotations say something about one. These figures are
here to be looked at, because the things they cover are the ones a unit test
cannot really judge -- whether a loop sits inside its mesh, whether an arrow is
clear of the body it belongs to, whether two lines of a label read as one block.

The figures:

``voltages``    the ``+``/``-`` pair on every side of a component, one set
                by ``offset`` and one turned round by ``plus``
``spans``       the two spans a voltage mark can take: body and ends
``currents``    the arrow at every spot it can take, on a wire and on a body
``meshes``      loops turning both ways, and what a radius does
``labels``      labels on two and three lines, on parts and annotations,
                and node names written as notes
``terminals``   the open terminals, and the grey run-out that reaches one
``styles``      the five fonts, upright text, a coloured and a larger label,
                a figure-wide style and styled annotation text
``boxes``       a two-port network box between a source and a load
``one-port``    a grey one-port box, as test35 draws an "ac circuit"
``switch``      a two-way switch choosing between two loads
``switch-facings``  the same switch facing each of the four ways, its blade on
                either throw
``scale-1``     a ladder at the default scale ...
``scale-1.5``   ... and the same ladder at ``component_scale=1.5``
"""
from __future__ import annotations

from pathlib import Path

from circuit_diagram import (Box, Current, Diagram, Label, Mesh, Note, Switch,
                             TextStyle, Voltage)
from circuit_diagram.style import BOX_GREY


def _write(out: Path, name: str, figure: Diagram) -> tuple[str, str, list]:
    figure.save(str(out / f"{name}.svg"))
    return f"{name}.svg", name, figure.problems()


def voltages() -> Diagram:
    """A voltage mark on each side, upright and flat -- and one more on R1,
    set by ``offset`` in the middle of the loop instead of beside R1. The mark
    on R3 is turned round with ``plus='n'``: its + is at R3's second pin."""
    netlist = [
        ('R', 'R1', ('a', 'b'), r'R_1'),
        ('R', 'R2', ('b', 'c'), r'R_2'),
        ('R', 'R3', ('c', 'd'), r'R_3'),
        ('V', 'V1', ('d', 'a'), r'V_S'),
    ]
    placement = {
        'R1': '(0,0)-(6,0)', 'R2': '(6,0)-(6,6)',
        'R3': '(6,6)-(0,6)', 'V1': '(0,6)-(0,0)',
    }
    return Diagram(netlist, placement, title="voltage marks",
                   labels={'R1': 'above', 'R2': 'right',
                                'R3': 'below', 'V1': 'left'},
                   annotations=[
                       Voltage('R1', 'v_1', side='below'),
                       Voltage('R2', 'v_2', side='left'),
                       Voltage('R3', 'v_3', side='above', plus='n'),
                       Voltage('V1', 'v_S', side='right'),
                       Voltage('R1', r'v_c', side='below', distance=3.0),
                   ])


def spans() -> Diagram:
    """The same tall column twice, one span each, then a held-back port.

    ``body`` keeps the marks beside the zigzag; ``ends`` puts them almost on
    the terminals (test12's V_S), which on a port is next to its rings.
    """
    netlist = [('V', 'V1', ('t', 'g'), r'V_S'),
               ('R', 'R1', ('t', 'g'), r'R_1'),
               ('R', 'R2', ('t', 'g'), r'R_2'),
               ('gport', 'P1', ('t', 'g'), None)]
    placement = {'V1': '(0,0)-(0,6)', 'R1': '(4,0)-(4,6)',
                 'R2': '(8,0)-(8,6)', 'P1': '(12,0)-(12,6)',
                 'W_t': '(0,0)-(12,0)', 'W_b': '(0,6)-(12,6)'}
    return Diagram(netlist, placement, title="voltage spans",
                   labels={'V1': 'left', 'R1': 'left', 'R2': 'left'},
                   annotations=[
                       Voltage('R1', r'\mathrm{body}', side='right'),
                       Voltage('R2', r'\mathrm{ends}', side='right',
                               span='ends'),
                       Voltage('P1', 'V_o', side='right', span='ends'),
                   ])


def currents() -> Diagram:
    """Every spot an arrow can take: 1/2/3 on a wire, p and n on a body.

    The two on ``R1`` sit on its leads either side of the zigzag; the three on
    the left-hand wire are the inset, the midpoint and the far inset.
    """
    netlist = [('R', 'R1', ('a', 'b'), r'R_1'), ('V', 'V1', ('a', 'b'), r'V_S')]
    placement = {'R1': '(3,0)-(9,0)', 'V1': '(0,0)-(0,6)',
                 'W_in': '(0,0)-(3,0)', 'W_out': '(9,0)-(9,6)',
                 'W_bot': '(9,6)-(0,6)'}
    return Diagram(netlist, placement, title="current arrows",
                   annotations=[
                       Current('R1', 'p', spot='p', side='above'),
                       Current('R1', 'n', spot='n', side='above'),
                       Current('W_out', '1', spot=1, side='right'),
                       Current('W_out', '2', spot=2, side='right'),
                       Current('W_out', '3', spot=3, side='right'),
                       Current('W_bot', r'\mathrm{back}', toward='p',
                               side='below'),
                   ])


def meshes() -> Diagram:
    """Two meshes, turning opposite ways, plus a loop at half the radius."""
    netlist = [
        ('V', 'V1', ('t', 'g'), r'V_S'),
        ('R', 'R1', ('t', 'g'), r'R_1'),
        ('R', 'R2', ('t', 'g'), r'R_2'),
    ]
    placement = {'V1': '(0,0)-(0,6)', 'R1': '(6,0)-(6,6)', 'R2': '(12,0)-(12,6)',
                 'W_top': '(0,0)-(12,0)', 'W_bot': '(0,6)-(12,6)'}
    return Diagram(netlist, placement, title="mesh loops",
                   annotations=[
                       Mesh((3.0, 3.0), 'I_1'),
                       Mesh((9.0, 3.0), 'I_2', direction='ccw'),
                       Mesh((9.0, 1.2), 'I_3', radius=0.35),
                   ])


def labels() -> Diagram:
    """Labels on several lines: a tuple of strings, one per line.

    The block reads as one label wherever it goes -- beside an upright part,
    under a flat one, beside a source, and as annotation text. The node
    names a, b and g are notes: free text at a point, with nothing drawn.
    """
    netlist = [
        ('V', 'V1', ('a', 'g'), (r'V_S', r'12\,\mathrm{V}')),
        ('R', 'R1', ('a', 'b'), (r'R_1', r'2\,\mathrm{k\Omega}')),
        ('R', 'R2', ('b', 'g'),
         (r'10\,\mathrm{k\Omega}', r'P = 3.6\,\mathrm{mW}')),
        ('R', 'R3', ('b', 'g'),
         (r'R_3', r'4\,\mathrm{k\Omega}', r'\pm 5\%')),
    ]
    placement = {'V1': '(0,0)-(0,6)', 'R1': '(0,0)-(6,0)',
                 'R2': '(6,0)-(6,6)', 'R3': '(12,0)-(12,6)',
                 'W_t': '(6,0)-(12,0)', 'W_b': '(0,6)-(12,6)'}
    return Diagram(netlist, placement, title="labels on several lines",
                   labels={'V1': 'left', 'R1': 'above', 'R2': 'left',
                                'R3': 'right'},
                   annotations=[
                       Voltage('R2', (r'v_2', r'(\mathrm{out})'),
                               side='right'),
                       Mesh((3.0, 3.0), (r'I_1', r'\mathrm{loop}')),
                       Note((0, 0), 'a', side='above'),
                       Note((6, 0), 'b', side='above'),
                       Note((6, 6), 'g', side='below'),
                   ])


def terminals() -> Diagram:
    """Each open terminal: a black one beside the grey one of the same kind.

    Black terminals are filled dots, the size of a junction. Grey ones are
    hollow rings. A grey *port* greys the wire reaching it too -- as far as the
    first junction, which is what holds a port back from the circuit it
    measures without recolouring the circuit. The top rail is one wire with
    branches meeting it mid-way, so the grey stops at the last branch along it
    (test12); the bottom rail is in pieces and stops at a piece's end. A grey
    *tap* is only a ring: its wire stays black. Taps are placed at a point.
    """
    netlist = [
        ('V', 'V1', ('t', 'g'), r'V_S'),
        ('R', 'R1', ('t', 'g'), r'R_1'),
        ('port', 'P1', ('t', 'g'), None),
        ('gport', 'P2', ('t', 'g'), None),
        ('tap', 'T1', ('t',), r'\mathrm{tap}'),
        ('gtap', 'T2', ('g',), r'\mathrm{gtap}'),
    ]
    placement = {
        'V1': '(0,0)-(0,6)', 'R1': '(3,0)-(3,6)', 'P1': '(6,0)-(6,6)',
        'W_t': '(0,0)-(10,0)',
        'W_b': '(0,6)-(3,6)', 'W_b2': '(3,6)-(6,6)', 'W_out_b': '(6,6)-(10,6)',
        'P2': '(10,0)-(10,6)',
        'W_tap': '(0,0)-(0,-3)', 'T1': '(0,-3)',
        'W_gtap': '(0,6)-(0,9)', 'T2': '(0,9)',
    }
    return Diagram(netlist, placement, title="open terminals",
                   labels={'T1': 'right', 'T2': 'right'},
                   annotations=[Voltage('P1', 'v', side='right'),
                                Voltage('P2', 'V_o', side='right',
                                        span='ends')])


def styles() -> Diagram:
    """One resistor per font, then upright, coloured and larger text."""
    fonts = ("stix", "stixsans", "cm", "dejavusans", "dejavuserif")
    netlist = [('V', 'V1', ('t', 'g'), r'V_S')]
    placement = {'V1': '(0,0)-(0,4)'}
    labels = {'V1': 'left'}
    for i, font in enumerate(fonts + ("upright", "red", "big"), start=1):
        netlist.append(('R', f'R{i}', ('t', 'g'), rf'R_{i}\ \mathrm{{{font}}}'))
        placement[f'R{i}'] = f'({4 * i},0)-({4 * i},4)'
        if font in fonts:
            labels[f'R{i}'] = Label(style=TextStyle(font=font))
    labels['R6'] = Label(style=TextStyle(italic=False))
    labels['R7'] = Label(style=TextStyle(color="#c00000"))
    labels['R8'] = Label(style=TextStyle(size=0.6))
    placement['W_t'] = '(0,0)-(32,0)'
    placement['W_b'] = '(0,4)-(32,4)'
    # The figure's own style (text=) sets everything not styled by name: here
    # V_S, R_6..R_8 and the annotations are Computer Modern. An annotation
    # takes a style= of its own, laid over the figure's.
    return Diagram(netlist, placement, title="text styles",
                   text=TextStyle(font='cm'),
                   labels=labels,
                   annotations=[
                       Voltage('V1', r'v_S', side='right',
                               style=TextStyle(color="#1f6f3f", size=0.55)),
                       Mesh((6.0, 2.0), r'I', direction='ccw',
                            style=TextStyle(italic=False, color="#841f27")),
                   ])


def boxes() -> Diagram:
    """A two-port network box between a source and a load."""
    netlist = [('V', 'V1', ('a', 'b'), r'V_S'),
               ('R', 'R1', ('a', 'c'), r'R_1'),
               ('R', 'R2', ('d', 'e'), r'R_L')]
    placement = {
        'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'W_b1': '(0,3)-(4,3)',
        'W_c': '(3,0)-(4,0)',
        'N': Box(left='(4,0)-(4,3)', right='(6,0)-(6,3)', label='N'),
        'W_d': '(6,0)-(9,0)', 'R2': '(9,0)-(9,3)', 'W_e': '(9,3)-(6,3)',
    }
    return Diagram(netlist, placement, title="network boxes")


def one_port() -> Diagram:
    netlist = [('V', 'V1', ('a', 'b'), r'V_S')]
    placement = {
        'V1': '(0,0)-(0,3)', 'W_t': '(0,0)-(4,0)', 'W_b': '(0,3)-(4,3)',
        'N': Box(left='(4,0)-(4,3)', label=(r'\mathrm{ac}', r'\mathrm{circuit}'),
                 fill=BOX_GREY, depth=4,
                 style=TextStyle(font='dejavusans', italic=False)),
    }
    return Diagram(netlist, placement, title="a one-port box",
                   labels={'V1': 'left'})


def switch() -> Diagram:
    """A source switched onto one of two loads."""
    netlist = [('V', 'V1', ('in', '0'), r'V_s'),
               ('switch', 'S1', ('in', 'a', 'b'), r'S_1'),
               ('R', 'R1', ('a', '0'), r'R_1'),
               ('R', 'R2', ('b', '0'), r'R_2')]
    placement = {
        'V1': '(0,0)-(0,6)',
        'S1': Switch(at='(3,0)', p='(0,0)', a='(9,3)', b='(6,3)', to='a'),
        'R1': '(9,3)-(9,6)', 'R2': '(6,3)-(6,6)', 'W1': '(0,6)-(9,6)',
    }
    return Diagram(netlist, placement, title="a two-way switch",
                   labels={'V1': 'left'})


def switch_facings() -> Diagram:
    """One switch per facing, each contact run out to a labelled tap. ``a`` is
    the upper throw, or the left one when the switch faces up or down."""
    netlist, placement, sides = [], {}, {}
    ends = {'right': ('left', 'right'), 'left': ('right', 'left'),
            'down': ('above', 'below'), 'up': ('below', 'above')}
    for i, (facing, (back, front)) in enumerate(ends.items()):
        x, n = 4.0 * i, f"{i + 1}"
        out = -1 if facing in ('left', 'up') else 1
        if facing in ('right', 'left'):
            at = {'p': (x - 1.2 * out, 0), 'a': (x + 1.2 * out, -0.3),
                  'b': (x + 1.2 * out, 0.3)}
        else:
            at = {'p': (x, -1.2 * out), 'a': (x - 0.3, 1.2 * out),
                  'b': (x + 0.3, 1.2 * out)}
        netlist.append(('switch', f'S{n}', (f'p{n}', f'a{n}', f'b{n}'), None))
        placement[f'S{n}'] = Switch(at=(x, 0), facing=facing,
                                    to='ab'[i % 2], **at)
        for pin, point in at.items():
            tap = f'{pin.upper()}{n}'
            netlist.append(('tap', tap, (f'{pin}{n}',), pin))
            placement[tap] = point
            sides[tap] = back if pin == 'p' else front
    return Diagram(netlist, placement, title="switch facings",
                   labels=sides)


def _ladder(scale: float) -> Diagram:
    """A two-mesh ladder, written once in the same coordinates for both scales.

    ``component_scale`` divides every coordinate before drawing: the wires
    shorten and the mesh centres move with the grid, but the symbols, the text
    and the loops keep their size.
    """
    netlist = [('V', 'V1', ('a', 'g'), r'V_S'),
               ('R', 'R1', ('a', 'b'), r'R_1'),
               ('R', 'R2', ('b', 'g'), r'R_2'),
               ('R', 'R3', ('b', 'c'), r'R_3'),
               ('R', 'R4', ('c', 'g'), r'R_4')]
    placement = {'V1': '(0,0)-(0,4)', 'R1': '(0,0)-(4,0)',
                 'R2': '(4,0)-(4,4)', 'R3': '(4,0)-(8,0)',
                 'R4': '(8,0)-(8,4)',
                 'W_b1': '(0,4)-(4,4)', 'W_b2': '(4,4)-(8,4)'}
    return Diagram(netlist, placement,
                   title=f"component_scale = {scale:g}",
                   component_scale=scale,
                   labels={'V1': 'left', 'R2': 'right', 'R4': 'right'},
                   annotations=[Mesh((2.0, 2.0), 'I_1'),
                                Current('W_b1', 'I', side='below')])


def crossing(look: str) -> Diagram:
    """One wire run through a loop, unjoined to it, crossing it twice."""
    netlist = [('V', 'V1', ('a', '0'), 'V_1'), ('R', 'R1', ('a', 'b'), 'R_1'),
               ('C', 'C1', ('b', '0'), 'C_1'), ('R', 'R2', ('b', '0'), 'R_2'),
               ('R', 'R3', ('c', 'd'), 'R_3'), ('tap', 'T1', ('c',), 'c'),
               ('tap', 'T2', ('d',), 'd')]
    placement = {
        'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(2.4,0)', 'W1': '(2.4,0)-(7,0)',
        'C1': '(5,0)-(5,3)', 'R2': '(7,0)-(7,3)', 'W2': '(0,3)-(7,3)',
        'T1': '(3.4,-1.2)', 'W3': '(3.4,-1.2)-(3.4,0.5)',
        'R3': '(3.4,0.5)-(3.4,2.5)', 'W4': '(3.4,2.5)-(3.4,4.1)',
        'T2': '(3.4,4.1)'}
    return Diagram(netlist, placement, crossing=look,
                   title=f"crossing={look}", labels={'V1': 'left'})


def diodes() -> Diagram:
    """Two diodes, one of them across a resistor, with its current."""
    netlist = [('V', 'V1', ('a', '0'), r'40\,\mathrm{V}'),
               ('D', 'D1', ('a', 'b'), 'D_1'), ('D', 'D2', ('b', 'c'), 'D_2'),
               ('R', 'R1', ('b', 'c'), r'5.6\,\mathrm{k}\Omega'),
               ('R', 'R2', ('c', '0'), r'3.3\,\mathrm{k}\Omega')]
    placement = {
        'V1': '(0,0)-(0,3)', 'D1': '(0,0)-(3,0)', 'D2': '(3,0)-(3,3)',
        'R1': '(3,0)-(6,0)', 'W1': '(6,0)-(6,3)', 'W2': '(6,3)-(3,3)',
        'R2': '(3,3)-(0,3)'}
    return Diagram(netlist, placement, title="diodes",
                   labels={'V1': 'left', 'R2': 'below'},
                   annotations=[Current('D2', 'I_D')])


def diode_bridge() -> Diagram:
    """A bridge rectifier: diodes on the slant, and two wires that cross."""
    netlist = [('V', 'V1', ('t', 'b'), 'v(t)'), ('D', 'D1', ('t', 'r'), 'D_1'),
               ('D', 'D2', ('b', 'r'), 'D_2'), ('D', 'D3', ('l', 't'), 'D_3'),
               ('D', 'D4', ('l', 'b'), 'D_4'), ('R', 'R1', ('r', 'l'), 'R')]
    placement = {
        'V1': '(0,0)-(0,5)', 'W1': '(0,0)-(4.5,0)', 'W2': '(0,5)-(4.5,5)',
        'D1': '(4.5,0)-(7,2.5)', 'D2': '(4.5,5)-(7,2.5)',
        'D3': '(2,2.5)-(4.5,0)', 'D4': '(2,2.5)-(4.5,5)',
        'W3': '(7,2.5)-(9,2.5)', 'R1': '(9,2.5)-(9,6)',
        'W4': '(2,2.5)-(2,6)', 'W5': '(2,6)-(9,6)'}
    return Diagram(netlist, placement, title="diode bridge",
                   labels={'V1': 'left', 'D3': 'left', 'D4': 'left',
                                'R1': 'left'},
                   annotations=[Voltage('R1', 'v_o', side='right')])


def rings() -> Diagram:
    """An open and a closed switch, black rings, and labels moved by hand."""
    netlist = [('V', 'V1', ('a', '0'), r'V_s'),
               ('cswitch', 'S1', ('a', 'b'), r't \geq 0'),
               ('R', 'R1', ('b', 'c'), r'R'), ('L', 'L1', ('c', '0'), r'L'),
               ('switch', 'S2', ('c', 'd'), r't < 0'),
               ('oport', 'P1', ('d', '0'), None),
               ('otap', 'T1', ('a',), r'a'), ('otap', 'T2', ('0',), r'b')]
    placement = {
        'V1': '(0,0)-(0,3)', 'S1': '(0,0)-(3,0)', 'R1': '(3,0)-(6,0)',
        'L1': '(6,0)-(6,3)', 'S2': '(6,0)-(9,0)', 'P1': '(11,0)-(11,3)',
        'T1': '(-2,0)', 'T2': '(-2,3)'}
    return Diagram(netlist, placement, title="rings and closed switches",
                   labels={'T1': 'left', 'T2': 'left',
                           'R1': Label('above', offset=(-0.6, 0))},
                   annotations=[Voltage('P1', 'v_o'),
                                Current('R1', 'i', offset=(0.4, 0))])


FIGURES = {"voltages": voltages, "spans": spans, "currents": currents,
           "meshes": meshes, "labels": labels, "terminals": terminals,
           "styles": styles, "boxes": boxes, "one-port": one_port,
           "switch": switch, "switch-facings": switch_facings,
           "scale-1": lambda: _ladder(1.0),
           "scale-1.5": lambda: _ladder(1.5),
           "crossing-gap": lambda: crossing("gap"),
           "crossing-bump": lambda: crossing("bump"),
           "diodes": diodes, "diode-bridge": diode_bridge, "rings": rings}


def build(out: Path) -> list[tuple[str, str, list]]:
    out.mkdir(parents=True, exist_ok=True)
    return [_write(out, name, make()) for name, make in FIGURES.items()]
