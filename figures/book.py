"""Book figures: the reference book's circuits, redrawn.

Each entry is one figure from the reference book, written as the netlist,
placement and dressing a user would write. ``book-N`` is the book's figure N;
``source`` names the scan it was drawn from and ``note`` says what was left
out, when something was. The scans themselves are not part of the project.

These are the circuits the art and the layout rules were measured against, so
they are both a gallery section and a unit test: ``tests/test_book.py`` checks
that every one agrees with its netlist and that no label lands on anything.

What no entry draws yet, because there is no art for it:
  * a node-number circle (\u2460\u2461\u2462)
  * a dashed grouping box, a colour highlight box, a non-circuit caption
  * a supermesh drawn as one long open path around two meshes
"""
from __future__ import annotations

from pathlib import Path

from circuit_diagram import (Box, Current, Diagram, Mesh, Note, TextStyle,
                             Voltage)
from circuit_diagram.style import BOX_GREY

CIRCUITS: dict[str, dict] = {}


# --- book-1: source + resistor loop, with the loop current on the top wire --
CIRCUITS["book-1"] = dict(
    source="test1.png",
    netlist=[
        ('V', 'V1', ('a', 'b'), r'12\,\mathrm{V}'),
        ('R', 'R1', ('a', 'b'), r'2\,\mathrm{k\Omega}'),
    ],
    label_sides={'V1': 'left',},
    placement={
        'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)',
        'W_top': '(0,0)-(3,0)', 'W_bot': '(0,3)-(3,3)',
    },
    annotations=[Current('W_top', 'I')],
)

# --- book-2: same shape, symbolic source, resistor labelled over two lines --
CIRCUITS["book-2"] = dict(
    source="test2.png",
    netlist=[
        ('V', 'V1', ('a', 'b'), r'V_S'),
        ('R', 'R1', ('a', 'b'),
         (r'10\,\mathrm{k\Omega}', r'P = 3.6\,\mathrm{mW}')),
    ],
    placement={
        'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)',
        'W_top': '(0,0)-(3,0)', 'W_bot': '(0,3)-(3,3)',
    },
    annotations=[Current('W_top', 'I')],
)

# --- book-3: five-node resistive network with two sources -------------------
CIRCUITS["book-3"] = dict(
    source="test3.png",
    note="node-number circles omitted",
    netlist=[
        ('I', 'I1', ('1', '2'), r'i_1(t)'),
        ('R', 'R1', ('1', '3'), r'R_1'),
        ('R', 'R2', ('1', '4'), r'R_2'),
        ('R', 'R3', ('2', '3'), r'R_3'),
        ('V', 'V1', ('3', '4'), r'v_1(t)'),
        ('R', 'R4', ('2', '5'), r'R_4'),
        ('V', 'V2', ('3', '5'), r'v_2(t)'),
        ('R', 'R5', ('4', '5'), r'R_5'),
    ],
    placement={
        'I1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)', 'R2': '(6,0)-(6,3)',
        'R3': '(0,3)-(3,3)', 'V1': '(3,3)-(6,3)',
        'R4': '(0,3)-(0,6)', 'V2': '(3,3)-(3,6)', 'R5': '(6,3)-(6,6)',
        'W_top': '(0,0)-(6,0)', 'W_bot': '(0,6)-(6,6)',
    },
    annotations=[
        Current('R1', 'i_2(t)', at='p', side='right'),
        Current('R2', 'i_3(t)', at='p', side='right'),
        Current('R3', 'i_4(t)', at='n', toward='p', side='below'),
        Current('V1', 'i_5(t)', at='n', toward='p', side='below'),
        Current('R4', 'i_6(t)', at='p', side='right'),
        Current('V2', 'i_7(t)', at='n', side='right'),
        Current('R5', 'i_8(t)', at='n', toward='p', side='right'),
    ],
)

# --- book-4: a dependent current source between two resistor branches -------
CIRCUITS["book-4"] = dict(
    source="test4.png",
    note="node-number circles omitted",
    netlist=[
        ('R', 'R1', ('1', '3'), r'R_1'),
        ('R', 'R2', ('1', '2'), r'R_2'),
        ('i', 'Id', ('2', '3'), r'50i_2(t)'),
        ('R', 'R3', ('2', '4'), r'R_3'),
        ('R', 'R4', ('3', '4'), r'R_4'),
        ('V', 'V1', ('1', '4'), r'v_1(t)'),
    ],
    placement={
        'R1': '(0,0)-(6,0)', 'W1': '(0,0)-(0,3)',
        'R2': '(0,3)-(3,3)', 'Id': '(3,3)-(6,3)', 'W3': '(6,0)-(6,3)',
        'R3': '(3,3)-(3,6)', 'R4': '(6,3)-(6,6)', 'V1': '(0,3)-(0,6)',
        'W_bot': '(0,6)-(6,6)',
    },
    annotations=[
        Current('R1', 'i_1(t)', at='p', side='below'),
        Current('R2', 'i_2(t)', at='n', side='below'),
        Current('R3', 'i_3(t)', at='n', side='right'),
        Current('R4', 'i_4(t)', at='n', side='right'),
        Current('V1', 'i_5(t)', at='n', toward='p', side='right'),
    ],
)

# --- book-5: a generic N-resistor loop, voltage across every R ------------
CIRCUITS["book-5"] = dict(
    source="test5.png",
    note="the blue KVL-loop overlay and the Chinese caption are decoration, "
         "not circuit art, so both are dropped; R4..RN truncated to a fixed "
         "count, the dashed '...' is not drawable",
    netlist=[
        ('V', 'V1', ('a', 'g'), r'v(t)'),
        ('R', 'R1', ('a', 'b'), r'R_1'),
        ('R', 'R2', ('b', 'c'), r'R_2'),
        ('R', 'R3', ('c', 'd'), r'R_3'),
        ('R', 'R4', ('d', 'e'), r'R_4'),
        ('R', 'R5', ('e', 'f'), r'R_5'),
        ('R', 'RN', ('f', 'g'), r'R_N'),
    ],
    placement={
        'V1': '(0,0)-(0,6)',
        'R1': '(0,0)-(3,0)', 'R2': '(3,0)-(6,0)', 'R3': '(6,0)-(9,0)',
        'R4': '(9,0)-(9,3)', 'R5': '(9,3)-(9,6)',
        'RN': '(3,6)-(0,6)', 'W1': '(3,6)-(9,6)'
    },
    label_sides={'V1': 'left', 'R1': 'below', 'R2': 'below', 'R3': 'below',
                 'R4': 'left', 'R5': 'left'},
    annotations=[
        Current('V1', 'i(t)', toward='p', side='left'),
        Voltage('R1', r'v_{R_1}', side='above'),
        Voltage('R2', r'v_{R_2}', side='above'),
        Voltage('R3', r'v_{R_3}', side='above'),
        Voltage('R4', r'v_{R_4}', side='right'),
        Voltage('R5', r'v_{R_5}', side='right'),
        Voltage('RN', r'v_{R_N}', side='below'),
    ],
)

# --- book-6: a source driving a 60 k and a 40 k + 80 k divider, port -----
CIRCUITS["book-6"] = dict(
    source="test6.png",
    netlist=[
        ('I', 'Is', ('a', 'b'), r'0.9\,\mathrm{mA}'),
        ('R', 'R1', ('a', 'b'), r'60\,\mathrm{k\Omega}'),
        ('R', 'R2', ('a', 'c'), r'40\,\mathrm{k\Omega}'),
        ('R', 'R3', ('c', 'b'), r'80\,\mathrm{k\Omega}'),
        ('gport', 'P1', ('c', 'b'), None),
    ],
    placement={
        'Is': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)',
        'R2': '(6,0)-(6,3)', 'R3': '(6,3)-(6,6)',
        'W_t1': '(0,0)-(3,0)', 'W_t2': '(3,0)-(6,0)',
        'W_v1': '(0,3)-(0,6)', 'W_v2': '(3,3)-(3,6)',
        'W_b1': '(0,6)-(3,6)', 'W_b2': '(3,6)-(6,6)',
        # The port is held back from the circuit, so its run-out greys.
        'P1': '(7,3)-(7,6)',
        'W_out_top': '(6,3)-(7,3)', 'W_out_bot': '(6,6)-(7,6)',
    },
    label_sides={'R3': 'left'},
    annotations=[Voltage('Is', 'V_1', side='left'),
                 Voltage('P1', 'V_o', side='right'),
                 Current('R1', 'I_1', at='p', side='right'),
                 Current('W_t2', 'I_2', at=3, side='above')],
)

# --- book-7: the same circuit, laid out differently ------------------------
CIRCUITS["book-7"] = dict(
    source="test7.png",
    netlist=[
        ('I', 'Is', ('a', 'b'), r'0.9\,\mathrm{mA}'),
        ('R', 'R1', ('a', 'b'), r'60\,\mathrm{k\Omega}'),
        ('R', 'R2', ('a', 'c'), r'40\,\mathrm{k\Omega}'),
        ('R', 'R3', ('c', 'b'), r'80\,\mathrm{k\Omega}'),
        ('gport', 'P1', ('c', 'b'), None),
    ],
    # Same circuit as book-6, drawn differently: the 40 k lies along the top
    # wire, and the port spans the 80 k at full height.
    placement={
        'Is': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)',
        'R2': '(3,0)-(6,0)', 'R3': '(6,0)-(6,3)',
        'W_t1': '(0,0)-(3,0)', 'W_b': '(0,3)-(6,3)',
        'P1': '(7,0)-(7,3)',
        'W_out_top': '(6,0)-(7,0)', 'W_out_bot': '(6,3)-(7,3)',
    },
    label_sides={'Is': 'left', 'R1': 'left', 'R3': 'left'},
    annotations=[Voltage('Is', 'V_1', side='right'),
                 Voltage('P1', 'V_o', side='right'),
                 Current('R1', 'I_1', at='p', side='right'),
                 Current('R2', 'I_2', at='p', side='above')],
)

# --- book-9: a source driving N resistors in parallel ------------------------
_N9 = 5
CIRCUITS["book-9"] = dict(
    source="test9.png",
    note=f"N truncated to {_N9}, the dashed '...' is not drawable",
    netlist=[('I', 'Is', ('t', 'b'), r'i_o(t)')]
           + [('R', f'R{i}', ('t', 'b'), f'R_{i}') for i in range(1, _N9 + 1)],
    placement=dict(
        {'Is': '(0,0)-(0,3)'},
        **{f'R{i}': f'({3*i},0)-({3*i},3)' for i in range(1, _N9 + 1)},
        W_top=f'(0,0)-({3*_N9},0)', W_bot=f'(0,3)-({3*_N9},3)',
    ),
    annotations=[Voltage('Is', 'v(t)', side='left')]
                + [Current(f'R{i}', f'i_{i}(t)', at='p', side='right')
                   for i in range(1, _N9 + 1)],
)

# --- book-10: a 2-2-ladder with two labelled internal voltages --------------
CIRCUITS["book-10"] = dict(
    source="test10.png",
    note="the red highlight box around the second 6 k\u03a9 resistor is a "
         "callout, not circuit art, and is dropped",
    netlist=[
        ('V', 'V1', ('p', 'qbot'), r'V_o'),
        ('R', 'Rtop1', ('p', 'x'), r'6\,\mathrm{k\Omega}'),
        ('R', 'Rtop2', ('x', 'w'), r'3\,\mathrm{k\Omega}'),
        ('R', 'Ra', ('x', 'y'), r'2\,\mathrm{k\Omega}'),
        ('R', 'Rb1', ('y', 'z'), r'3\,\mathrm{k\Omega}'),
        ('R', 'Rb2', ('y', 'z'), r'6\,\mathrm{k\Omega}'),
        ('R', 'Rc', ('w', 'z'), r'1\,\mathrm{k\Omega}'),
        ('R', 'R4k', ('qbot', 'z'), r'4\,\mathrm{k\Omega}'),
    ],
    # The 6 k and 3 k bodies sit at x = 3 and 6 in the book, not half-way along
    # the rail, so each runs from a short wire out to node x.
    placement={
        'V1': '(0,0)-(0,6)', 'W_t0': '(0,0)-(1.5,0)',
        'Rtop1': '(1.5,0)-(4.5,0)', 'Rtop2': '(4.5,0)-(7.5,0)',
        'W_t3': '(7.5,0)-(9,0)', 'Ra': '(4.5,0)-(4.5,3)',
        'Wy': '(3,3)-(6,3)', 'Rb1': '(3,3)-(3,6)', 'Rb2': '(6,3)-(6,6)',
        'Wz1': '(3,6)-(6,6)', 'Wz2': '(6,6)-(9,6)',
        'Rc': '(9,0)-(9,6)', 'R4k': '(0,6)-(3,6)',
    },
    label_sides={'V1': 'left', 'Ra': 'right', 'Rb1': 'left', 'Rb2': 'right',
                 'Rc': 'right', 'R4k': 'below'},
    annotations=[
        Voltage('Ra', 'V_a', side='left'),
        # V_b is across the square, set in the middle of it.
        Voltage('Rb1', 'V_b', side='right', offset=1.5, span='ends'),
        Current('Rtop1', 'I_1', at='n', side='above'),
        Current('Rtop2', 'I_5', at='n', side='above'),
        Current('Ra', 'I_2', at='n', side='right'),
        Current('Rb1', 'I_3', at='n', side='right'),
        Current('Rb2', 'I_4', at='n', side='right'),
        Note('x', at=(4.5, 0), side='above'),
        Note('y', at=(4.25, 3), side='above'),
        Note('z', at=(4.5, 6), side='below'),
    ],
)

# --- book-11: the Wheatstone bridge, drawn as the familiar diamond ----------
CIRCUITS["book-11"] = dict(
    source="test11.png",
    note=None,
    netlist=[
        ('V', 'V1', ('t', 'g'), r'V_1'),
        ('R', 'R1', ('t', 'lft'), r'R_1'),
        ('R', 'R2', ('t', 'rgt'), r'R_2'),
        ('R', 'R3', ('lft', 'rgt'), r'R_3'),
        ('R', 'R4', ('lft', 'bot'), r'R_4'),
        ('R', 'R5', ('rgt', 'bot'), r'R_5'),
        ('R', 'R6', ('g', 'bot'), r'R_6'),
    ],
    placement={
        'R1': '(3,0)-(0,3)', 'R2': '(3,0)-(6,3)', 'R3': '(0,3)-(6,3)',
        'R4': '(0,3)-(3,6)', 'R5': '(6,3)-(3,6)',
        'V1': '(-3,0)-(-3,6)', 'W_top': '(-3,0)-(3,0)',
        'R6': '(-3,6)-(3,6)',
    },
    annotations=[Current('W_top', 'I_1', side='above')],
    component_scale=1.414,
)

# --- book-12: a current source, an internal-voltage tap, and a dependent ----
# --- current source feeding a port ------------------------------------------
CIRCUITS["book-12"] = dict(
    source="test12.jpg",
    note="wire current arrow Io omitted",
    netlist=[
        ('I', 'Is', ('b', 't'), r'10\,\mathrm{mA}'),
        ('R', 'R2k', ('t', 'm'), r'2\,\mathrm{k\Omega}'),
        ('R', 'R4k', ('m', 'b'), r'4\,\mathrm{k\Omega}'),
        ('R', 'R3k', ('t', 'b'), r'3\,\mathrm{k\Omega}'),
        ('i', 'Idep', ('t', 'b'), r'4I_o'),
        ('gport', 'P1', ('t', 'b'), None),
        ('gtap', 'T1', ('m',), None),
    ],
    placement={
        'Is': '(0,3)-(0,0)', 'R2k': '(3,0)-(3,1.2)', 'R4k': '(3,1.2)-(3,3)',
        'R3k': '(6,0)-(6,3)', 'Idep': '(9,0)-(9,3)', 'P1': '(12,0)-(12,3)',
        'W_top': '(0,0)-(12,0)', 'W_bot': '(0,3)-(12,3)', 'T1': '(4,1.2)',
        'W_T': '(3,1.2)-(4,1.2)'
    },
    label_sides={'R2k': 'left', 'R4k': 'left'},
    annotations=[Voltage('R4k', 'V_o', side='right'),
                Voltage('P1', 'V_S', side='right', span='ends')],
)
# --- book-14: two dependent sources, ground reference ------------------------
CIRCUITS["book-14"] = dict(
    source="test14.jpg",
    note=None,
    netlist=[
        ('R', 'RVx', ('t', 'mL'), r'1\,\mathrm{k\Omega}'),
        ('R', 'Rc2', ('t', 'mA'), r'1\,\mathrm{k\Omega}'),
        ('V', 'V6', ('mB', 't'), r'6\,\mathrm{V}'),
        ('i', 'I2x', ('mR', 't'), r'2I_x'),
        ('R', 'Rm1', ('mL', 'mA'), r'1\,\mathrm{k\Omega}'),
        ('R', 'Rm2', ('mA', 'mB'), r'1\,\mathrm{k\Omega}'),
        ('R', 'Rm3', ('mB', 'mR'), r'1\,\mathrm{k\Omega}'),
        ('V', 'V12', ('mL', 'g'), r'12\,\mathrm{V}'),
        ('v', 'V2x', ('mA', 'g'), r'2V_x'),
        ('R', 'RIx', ('mB', 'g'), r'1\,\mathrm{k\Omega}'),
        ('R', 'RIo', ('mR', 'g'), r'1\,\mathrm{k\Omega}'),
        ('gnd', 'G1', ('g',), None),
    ],
    placement={
        'RVx': '(0,0)-(0,3)', 'Rc2': '(3,0)-(3,3)', 'V6': '(6,3)-(6,0)',
        'I2x': '(9,3)-(9,0)', 'Rm1': '(0,3)-(3,3)', 'Rm2': '(3,3)-(6,3)',
        'Rm3': '(6,3)-(9,3)', 'V12': '(0,3)-(0,6)', 'V2x': '(3,3)-(3,6)',
        'RIx': '(6,3)-(6,6)', 'RIo': '(9,3)-(9,6)', 'G1': '(6,6)-(6,6.8)',
        'W_top': '(0,0)-(9,0)', 'W_bot': '(0,6)-(9,6)',
    },
    annotations=[
        Voltage('RVx', 'V_x', side='left'),
        Current('RIx', 'I_x', at='n', side='right'),
        Current('RIo', 'I_o', at='n', side='right'),
    ],
)

# --- book-19: a series source pair driving a resistor network with a port --
CIRCUITS["book-19"] = dict(
    source="test19.jpg",
    note=None,
    netlist=[
        ('V', 'V1', ('t', 'L'), r'6\,\mathrm{V}'),
        ('I', 'Is', ('L', 'b'), r'2\,\mathrm{mA}'),
        ('R', 'R2kh', ('L', 'M'), r'2\,\mathrm{k\Omega}'),
        ('R', 'R4k', ('t', 'M'), r'4\,\mathrm{k\Omega}'),
        ('R', 'R2kv', ('M', 'b'), r'2\,\mathrm{k\Omega}'),
        ('R', 'R6k', ('t', 'b'), r'6\,\mathrm{k\Omega}'),
        ('port', 'P1', ('t', 'b'), None),
    ],
    placement={
        'V1': '(0,0)-(0,3)', 'Is': '(0,3)-(0,6)', 'R2kh': '(0,3)-(3,3)',
        'R4k': '(3,0)-(3,3)', 'R2kv': '(3,3)-(3,6)', 'R6k': '(6,0)-(6,6)',
        'P1': '(9,0)-(9,6)', 'W_top': '(0,0)-(9,0)', 'W_bot': '(0,6)-(9,6)',
    },
    annotations=[Voltage('P1', 'V_o', side='right')],
)

# --- book-20: a resistor with a shorted source, presented as a port ---------
CIRCUITS["book-20"] = dict(
    source="test20.png",
    note="the green border is a callout, not circuit art, and is dropped",
    netlist=[
        ('R', 'RTh', ('a', 'p'), r'R_{Th}'),
        ('port', 'P1', ('p', 'a'), None),
    ],
    placement={
        'RTh': '(0,0)-(3,0)', 'W1': '(0,0)-(0,3)', 'W2': '(0,3)-(3,3)',
        'P1': '(3,0)-(3,3)',
    },
)

# --- book-26: an RLC ladder with a shunt current source ---------------------
CIRCUITS["book-26"] = dict(
    source="test26.jpg",
    note=None,
    netlist=[
        ('V', 'V1', ('a', 'g'), r'9\,\mathrm{V}'),
        ('R', 'R1', ('a', 'b'), r'6\,\Omega'),
        ('L', 'L1', ('b', 'c'), r'L_1=2\,\mathrm{mH}'),
        ('C', 'C1', ('b', 'g'), r'C_1=20\,\mu\mathrm{F}'),
        ('I', 'Is', ('c', 'g'), r'3\,\mathrm{A}'),
        ('R', 'R2', ('c', 'd'), r'3\,\Omega'),
        ('L', 'L2', ('d', 'e'), r'L_2=4\,\mathrm{mH}'),
        ('C', 'C2', ('e', 'g'), r'C_2=50\,\mu\mathrm{F}'),
        ('R', 'R3', ('e', 'g'), r'6\,\Omega'),
    ],
    placement={
        'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'L1': '(3,0)-(6,0)',
        'C1': '(3,0)-(3,3)', 'Is': '(6,0)-(6,3)', 'R2': '(6,0)-(9,0)',
        'L2': '(9,0)-(12,0)', 'C2': '(12,0)-(12,3)', 'W_e': '(12,0)-(15,0)',
        'R3': '(15,0)-(15,3)', 'W_bot': '(0,3)-(15,3)',
    },
)

# --- book-31: an RL loop driven by a phasor source ------------------------
CIRCUITS["book-31"] = dict(
    source="test31.jpg",
    netlist=[
        ('V', 'V1', ('a', 'b'), r'v(t)=V_M\cos\omega t'),
        ('R', 'R1', ('a', 'c'), r'R'),
        ('L', 'L1', ('c', 'b'), r'L'),
    ],
    placement={
        'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,0)', 'L1': '(3,0)-(3,3)',
        'W_bot': '(3,3)-(0,3)',
    },
    label_sides={'V1': 'left'},
    annotations=[Current('R1', 'i(t)', at='p', side='above')],
)

# --- book-35: a source driving a labelled block ------------------------------
CIRCUITS["book-34"] = dict(
    source="test34.jpg",
    note="the book draws the network as a grey irregular blob, here a "
         "rectangle; its terminals are hollow black rings, here the dots a "
         "black port draws",
    netlist=[
        ('port', 'P1', ('a', 'b'), None),
        ('L', 'L1', ('a', 'b'), r'L'),
    ],
    placement={
        'N': Box(right='(2,0)-(2,3)', fill=BOX_GREY, depth=0.8),
        'W_in_top': '(2,0)-(4,0)', 'W_in_bot': '(4,3)-(2,3)',
        'P1': '(4,0)-(4,3)',
        'W_top': '(4,0)-(9,0)', 'W_bot': '(9,3)-(4,3)',
        'L1': '(9,0)-(9,3)',
    },
    annotations=[
        Current('W_top', 'i(t)', side='above'),
        Voltage('P1', r'v(t) = L\frac{di(t)}{dt}', side='right',
                span='ends'),
    ],
)

CIRCUITS["book-35"] = dict(
    source="test35.jpg",
    note="the impedance arrow Z/theta_z is a note beside the circuit, not a "
         "wire, and is dropped",
    netlist=[
        ('V', 'V1', ('a', 'b'), r'V_M\angle\theta_v'),
    ],
    placement={
        'V1': '(0,0)-(0,3)',
        'W_top': '(0,0)-(4,0)', 'W_bot': '(0,3)-(4,3)',
        # A network box: only in the placement, sized off its one port.
        'N': Box(left='(4,0)-(4,3)', label=(r'\mathrm{ac}', r'\mathrm{circuit}'),
                 fill=BOX_GREY, depth=4.5,
                 style=TextStyle(font='dejavusans', italic=False)),
    },
    label_sides={'V1': 'left'},
    annotations=[Current('W_top', r'I_M\angle\theta_i', side='above')],
)

# --- book-36: parallel R, L, C driven by a current source -------------------
CIRCUITS["book-36"] = dict(
    source="test36.jpg",
    note="the bare node label "
         "'V' (no circle) is dropped, matching node-number circles",
    netlist=[
        ('I', 'Is', ('t', 'g'), r'\mathbf{I}_S'),
        ('R', 'R1', ('t', 'g'), r'R'),
        ('L', 'L1', ('t', 'g'), r'j\omega L'),
        ('C', 'C1', ('t', 'g'), r'\frac{1}{j\omega C}'),
        ('gnd', 'G1', ('g',), None),
    ],
    placement={
        'Is': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)', 'L1': '(6,0)-(6,3)',
        'C1': '(9,0)-(9,3)', 'G1': '(4.5,3)-(4.5,3.8)',
        'W_top': '(0,0)-(9,0)', 'W_bot': '(0,3)-(9,3)',
    },
    annotations=[
        Current('R1', r'\mathbf{I}_R', at='p', side='right'),
        Current('L1', r'\mathbf{I}_L', at='p', side='right'),
        Current('C1', r'\mathbf{I}_C', at='p', side='right'),
    ],
)

# --- book-37: a phasor ladder with a shunt source -------------------------
CIRCUITS["book-37"] = dict(
    source="test37.jpg",
    note="wire current arrow I_o omitted; bare node labels V1, V2 (no "
         "circle) dropped, matching node-number circles",
    netlist=[
        ('R', 'Rleft', ('a', 'g'), r'1\,\Omega'),
        ('L', 'L1', ('a', 'v1'), r'j1\,\Omega'),
        ('I', 'Is', ('v1', 'g'), r'2\angle 0^\circ\,\mathrm{A}'),
        ('V', 'Vsrc', ('v2', 'v1'), r'6\angle 0^\circ\,\mathrm{V}'),
        ('R', 'Rmid', ('v2', 'g'), r'1\,\Omega'),
        ('R', 'Rright', ('v2', 'e'), r'1\,\Omega'),
        ('C', 'C1', ('e', 'g'), r'-j1\,\Omega'),
        ('gnd', 'G1', ('g',), None),
    ],
    placement={
        'Rleft': '(0,0)-(0,3)', 'L1': '(0,0)-(3,0)', 'Is': '(3,0)-(3,3)',
        'Vsrc': '(6,0)-(3,0)', 'Rmid': '(6,0)-(6,3)',
        'Rright': '(6,0)-(9,0)', 'C1': '(9,0)-(9,3)',
        'G1': '(6,3)-(6,3.8)', 'W_bot': '(0,3)-(9,3)',
    },
)

# --- book-39: a bridge with a dependent current source, feeding a port ------
CIRCUITS["book-39"] = dict(
    source="test39.jpg",
    note=None,
    netlist=[
        ('C', 'C1', ('t', 'm1'), r'-j1\,\Omega'),
        ('i', 'I2x', ('m1', 'g'), r'2I_x'),
        ('V', 'V1', ('t', 'm2'), r'12\angle 0^\circ\,\mathrm{V}'),
        ('R', 'Ra', ('m1', 'm2'), r'1\,\Omega'),
        ('L', 'Lj1', ('m2', 'g'), r'j1\,\Omega'),
        ('R', 'Rb', ('m2', 'm3'), r'1\,\Omega'),
        ('port', 'P1', ('m3', 'g'), None),
        ('I', 'Is4', ('t', 'm3'), r'4\angle 0^\circ\,\mathrm{A}'),
        ('R', 'Rright', ('m3', 'g'), r'1\,\Omega'),
    ],
    placement={
        'C1': '(0,0)-(0,3)', 'I2x': '(0,3)-(0,6)', 'V1': '(3,0)-(3,3)',
        'Ra': '(0,3)-(3,3)', 'Lj1': '(3,3)-(3,6)', 'Rb': '(3,3)-(6,3)',
        'P1': '(7,3)-(7,6)', 'Is4': '(6,0)-(6,3)', 'Rright': '(6,3)-(6,6)',
        'W_top': '(0,0)-(6,0)', 'W_bot': '(0,6)-(7,6)',
    },
    label_sides={'Rright': 'left'},
    annotations=[Voltage('P1', 'V_o', side='right'),
                 Current('Lj1', r'\mathbf{I}_x', at='n', side='right')],
)

# --- book-15: 4mA + 2mA current sources, 2k/4k(x2)/6k resistors, port ------
CIRCUITS["book-15"] = dict(
    netlist=[
        ('I', 'Is1', ('t', 'a'), r'4\,\mathrm{mA}'),
        ('R', 'R2k', ('t', 'm'), r'2\,\mathrm{k\Omega}'),
        ('R', 'R4kh', ('a', 'm'), r'4\,\mathrm{k\Omega}'),
        ('R', 'R4kv', ('m', 'g'), r'4\,\mathrm{k\Omega}'),
        ('I', 'Is2', ('g', 'a'), r'2\,\mathrm{mA}'),
        ('R', 'R6k', ('t', 'p'), r'6\,\mathrm{k\Omega}'),
        ('V', 'V1', ('g', 'p'), r'3\,\mathrm{V}'),
        ('gport', 'P1', ('t', 'g'), None),
    ],
    placement={
        'Is1': '(3,0)-(0,0)', 'R2k': '(3,0)-(3,3)', 'R4kh': '(0,3)-(3,3)',
        'R4kv': '(3,3)-(3,6)', 'Is2': '(0,6)-(0,3)',
        'R6k': '(6,0)-(6,3)', 'V1': '(6,6)-(6,3)',
        'P1': '(9,0)-(9,6)',
        'W_left': '(0,0)-(0,3)', 'W_top': '(3,0)-(6,0)', 'W_bot': '(0,6)-(6,6)',
        # Split at the last component so the grey stops there, as it does in
        # the figure: past this point the run-out belongs to the port.
        'W_out_top': '(6,0)-(9,0)', 'W_out_bot': '(6,6)-(9,6)',
    },
    # Keep the source and resistor labels out of the meshes, where the loop
    # labels go -- which is where the figure puts them too.
    label_sides={'Is2': 'left', 'R4kh': 'below'},
    annotations=[
        Voltage('P1', 'V_o', side='right', span='ends'),
        Mesh((1.5, 1.5), 'I_1'),
        Mesh((1.5, 4.5), 'I_2'),
        Mesh((4.5, 3.0), 'I_3'),
    ],
    source="test15.jpg",
)

# --- book-16: 2/k A x2, dependent source 2Vx, Vx branch, Vo branch, 4V -----
CIRCUITS["book-16"] = dict(
    netlist=[
        ('I', 'Is1', ('t', 'g'), r'\frac{2}{k}\,\mathrm{A}'),
        ('v', 'Vd', ('t', 'm'), r'2V_x'),
        ('R', 'Rx', ('m', 'g'), r'1\,\mathrm{k\Omega}'),
        ('R', 'Rmid', ('m', 'n'), r'1\,\mathrm{k\Omega}'),
        ('R', 'Rvo', ('t', 'n'), r'1\,\mathrm{k\Omega}'),
        ('I', 'Is2', ('n', 'g'), r'\frac{2}{k}\,\mathrm{A}'),
        ('R', 'R1k_r', ('t', 'gr'), r'1\,\mathrm{k\Omega}'),
        ('V', 'V1', ('gr', 'g'), r'4\,\mathrm{V}'),
    ],
    placement={
        'Is1': '(0,0)-(0,6)', 'Vd': '(3,0)-(3,3)', 'Rx': '(3,3)-(3,6)',
        'Rmid': '(3,3)-(6,3)', 'Rvo': '(6,0)-(6,3)', 'Is2': '(6,3)-(6,6)',
        'R1k_r': '(9,0)-(9,3)', 'V1': '(9,3)-(9,6)',
        'W_t': '(0,0)-(9,0)', 'W_g': '(0,6)-(9,6)',
    },
    label_sides={'Rx': 'right', 'Rvo': 'right'},
    label_offsets={'Vd': (0, -0.95)},
    annotations=[
        Voltage('Rx', 'V_x', side='left'),
        Voltage('Rvo', 'V_o', side='left'),
        Mesh((1.5, 3.0), 'I_1'),
        Mesh((4.5, 1.5), 'I_2'),
        Mesh((4.5, 4.5), 'I_3'),
    ],
    source="test16.png",
    note="Chinese caption omitted; I4 omitted too -- it is a supermesh drawn "
         "as one long open path around two meshes, not a loop",
)

# --- book-17: 2x2 ladder of meshes, dependent sources 2Vx & 2Ix, 12V, 6V ----
CIRCUITS["book-17"] = dict(
    netlist=[
        ('R', 'RVx', ('t', 'n1'), r'1\,\mathrm{k\Omega}'),
        ('V', 'V12', ('n1', 'g'), r'12\,\mathrm{V}'),
        ('R', 'R2', ('t', 'n2'), r'1\,\mathrm{k\Omega}'),
        ('v', 'Vd2', ('n2', 'g'), r'2V_x'),
        ('V', 'V6', ('n3', 't'), r'6\,\mathrm{V}'),
        ('R', 'R3', ('n3', 'g'), r'1\,\mathrm{k\Omega}'),
        ('i', 'Id', ('n4', 't'), r'2I_x'),
        ('R', 'R4', ('n4', 'g'), r'1\,\mathrm{k\Omega}'),
        ('R', 'Rm1', ('n1', 'n2'), r'1\,\mathrm{k\Omega}'),
        ('R', 'Rm2', ('n2', 'n3'), r'1\,\mathrm{k\Omega}'),
        ('R', 'Rm3', ('n3', 'n4'), r'1\,\mathrm{k\Omega}'),
    ],
    placement={
        'RVx': '(0,0)-(0,3)', 'V12': '(0,3)-(0,6)',
        'R2': '(4.5,0)-(4.5,3)', 'Vd2': '(4.5,3)-(4.5,6)',
        'V6': '(9,3)-(9,0)', 'R3': '(9,3)-(9,6)',
        'Id': '(13.5,3)-(13.5,0)', 'R4': '(13.5,3)-(13.5,6)',
        'Rm1': '(0,3)-(4.5,3)', 'Rm2': '(4.5,3)-(9,3)', 'Rm3': '(9,3)-(13.5,3)',
        'W_t': '(0,0)-(13.5,0)', 'W_g': '(0,6)-(13.5,6)',
    },
    # Component labels go on the far side from the mesh they sit beside, so
    # they do not land on the loop labels -- as the figure has them.
    label_sides={'V12': 'left', 'Vd2': 'left', 'V6': 'left'},
    annotations=[
        Voltage('RVx', 'V_x', side='left'),
        Mesh((2.25, 1.5), 'I_1'), Mesh((6.75, 1.5), 'I_2'),
        Mesh((11.25, 1.5), 'I_3'), Mesh((2.25, 4.5), 'I_4'),
        Mesh((6.75, 4.5), 'I_5'), Mesh((11.25, 4.5), 'I_6'),
        Current('R3', 'I_x', side='right'),
        Current('R4', 'I_o', side='right'),
    ],
    source="test17.png",
    note="Chinese caption omitted",
)

# --- book-21: two-port with dependent source aIx, R1, R2 -------------------
CIRCUITS["book-21"] = dict(
    netlist=[
        ('R', 'R1', ('x', 'a'), r'R_1'),
        ('v', 'Vd', ('x', 'b'), r'aI_x'),
        ('R', 'R2', ('a', 'b'), r'R_2'),
        ('tap', 'Ta', ('a',), 'a'),
        ('tap', 'Tb', ('b',), 'b'),
    ],
    placement={
        'R1': '(0,0)-(3,0)', 'Vd': '(0,0)-(0,3)', 'R2': '(3,0)-(3,3)',
        'W_bot': '(0,3)-(3,3)',
        'W_a': '(3,0)-(4.5,0)', 'Ta': '(4.5,0)',
        'W_b': '(3,3)-(4.5,3)', 'Tb': '(4.5,3)',
    },
    label_sides={'Ta': 'right', 'Tb': 'right'},
    annotations=[Current('R2', 'I_x', at='p', side='left')],
    source="test21.jpg",
    note="Ix is drawn as the usual small black triangle; the figure gives it a "
         "long blue shaft, which is a second arrow style not implemented",
)

# --- book-22: 2000Ix dependent source, 12V, 1k/2k/2k/1k/1k ladder, port ----
CIRCUITS["book-22"] = dict(
    netlist=[
        ('v', 'Vd', ('g', 'tl'), r'2000I_x'),
        ('R', 'R1k_a', ('tl', 't1'), r'1\,\mathrm{k\Omega}'),
        ('R', 'R2k_a', ('t1', 'g'), r'2\,\mathrm{k\Omega}'),
        ('V', 'V12', ('t1', 't2'), r'12\,\mathrm{V}'),
        ('R', 'R2k_b', ('t2', 'g'), r'2\,\mathrm{k\Omega}'),
        ('R', 'R1k_b', ('t2', 't3'), r'1\,\mathrm{k\Omega}'),
        ('R', 'R1k_c', ('t3', 'g'), r'1\,\mathrm{k\Omega}'),
        ('port', 'P1', ('t3', 'g'), None),
    ],
    placement={
        'Vd': '(0,3)-(0,0)', 'R1k_a': '(0,0)-(3,0)', 'R2k_a': '(3,0)-(3,3)',
        'V12': '(3,0)-(6,0)', 'R2k_b': '(6,0)-(6,3)', 'R1k_b': '(6,0)-(9,0)',
        'R1k_c': '(9,0)-(9,3)', 'P1': '(12,0)-(12,3)',
        'W_top': '(9,0)-(12,0)', 'W_bot': '(0,3)-(12,3)',
    },
    annotations=[Voltage('P1', 'V_o', side='right'),
                 Current('R2k_b', 'I_x', at='n', side='right')],
    source="test22.jpg",
    note="point markers A/B omitted",
)

# --- book-23: 5A source, 4ohm(Vx), 2Vx dependent, 2ohm mid, 6ohm, 2ohm+port
CIRCUITS["book-23"] = dict(
    netlist=[
        ('I', 'Is', ('m', 'g'), r'5\,\mathrm{A}'),
        ('R', 'Rx', ('m', 'g'), r'4\,\Omega'),
        ('R', 'Rmid', ('m', 'n'), r'2\,\Omega'),
        ('v', 'Vd', ('n', 'm'), r'2V_x'),
        ('R', 'R6', ('n', 'g'), r'6\,\Omega'),
        ('R', 'Ra', ('n', 'a_node'), r'2\,\Omega'),
        ('port', 'P1', ('a_node', 'g'), None),
    ],
    placement={
        'Is': '(-1.5,0)-(-1.5,3)', 'Rx': '(2,0)-(2,3)', 'Rmid': '(2,0)-(5,0)',
        'Vd': '(5,0)-(5,-3)', 'R6': '(5,0)-(5,3)', 'Ra': '(5,0)-(8,0)',
        'P1': '(8,0)-(8,3)',
        # The first mesh is wider than the rest: it holds a loop, and the
        # V_x mark on its right-hand side, as the figure does.
        'W_m': '(-1.5,0)-(2,0)', 'W_g': '(-1.5,3)-(8,3)',
        'W_vd_up': '(2,0)-(2,-3)', 'W_vd_across': '(2,-3)-(5,-3)',
    },
    annotations=[
        Voltage('Rx', 'V_x', side='left'),
        Voltage('P1', 'V_{oc}', side='right'),
        Mesh((0.25, 1.5), 'I_1'),
        Mesh((3.5, 1.5), 'I_2'),
        Mesh((3.5, -1.5), 'I_3'),
    ],
    source="test23.jpg",
)

# --- book-24: 6V+1k left branch, 2V'x dependent, V'x(1k), 1k+2/kA, port ----
CIRCUITS["book-24"] = dict(
    netlist=[
        ('V', 'V6', ('t', 'mL'), r'6\,\mathrm{V}'),
        ('R', 'R1k_L', ('mL', 'g'), r'1\,\mathrm{k\Omega}'),
        ('v', 'Vd', ('t', 'n'), r"2V_x'"),
        ('R', 'Rx', ('n', 'g'), r'1\,\mathrm{k\Omega}'),
        ('R', 'R1k_r', ('n', 'p'), r'1\,\mathrm{k\Omega}'),
        ('I', 'Is', ('p', 'g'), r'\frac{2}{k}\,\mathrm{A}'),
        ('port', 'P1', ('t', 'p'), None),
        ('gnd', 'G1', ('g',), None),
    ],
    placement={
        'V6': '(0,0)-(0,3)', 'R1k_L': '(0,3)-(0,6)',
        'Vd': '(3,0)-(3,3)', 'Rx': '(3,3)-(3,6)', 'R1k_r': '(3,3)-(6,3)',
        'Is': '(6,3)-(6,6)', 'P1': '(9,0)-(9,3)', 'G1': '(3,6)-(3,6.8)',
        'W_top': '(0,0)-(9,0)', 'W_bot': '(0,6)-(6,6)', 'W_p': '(6,3)-(9,3)',
    },
    annotations=[Voltage('Rx', "V_x'", side='left')],
    source="test24.jpg",
    note="dashed supernode loop around V1/2V'x and bare node label V1 omitted",
)

# --- book-25: rectangular Wheatstone bridge, RL bridge arm open (a port) ---
CIRCUITS["book-25"] = dict(
    netlist=[
        ('V', 'Vs', ('t', 'g'), r'V_s'),
        ('R', 'R1', ('t', 'mL'), r'R_1'),
        ('R', 'R2', ('mL', 'g'), r'R_2'),
        ('R', 'R3', ('t', 'mR'), r'R_3'),
        ('R', 'R4', ('mR', 'g'), r'R_4'),
        ('R', 'RL', ('mL', 'mR'), r'R_L'),
    ],
    placement={
        'Vs': '(0,0)-(0,6)', 'R1': '(3,0)-(3,3)', 'R2': '(3,3)-(3,6)',
        'R3': '(9,0)-(9,3)', 'R4': '(9,3)-(9,6)', 'RL': '(3,3)-(9,3)',
        'W_top': '(0,0)-(9,0)', 'W_bot': '(0,6)-(9,6)',
    },
    source="test25.png",
    note="RL drawn open (two terminal dots, no galvanometer/resistor art for a broken bridge arm)",
)

# --- book-28: 24V, v(t) across 4ohm, 6ohm, 12ohm+4H loop, switch, 1ohm+2ohm
CIRCUITS["book-28"] = dict(
    netlist=[
        ('V', 'V24', ('a', 'g'), r'24\,\mathrm{V}'),
        ('R', 'R4', ('a', 'n1'), r'4\,\Omega'),
        ('R', 'R6', ('n1', 'g'), r'6\,\Omega'),
        ('R', 'R12', ('n1', 'n2'), r'12\,\Omega'),
        ('L', 'L4', ('n1', 'n2'), r'4\,\mathrm{H}'),
        ('switch', 'Sw', ('n2', 'g'), r't=0'),
        ('R', 'R1', ('n2', 'n3'), r'1\,\Omega'),
        ('R', 'R2', ('n3', 'g'), r'2\,\Omega'),
    ],
    placement={
        'V24': '(0,0)-(0,3)', 'R4': '(0,0)-(3,0)', 'R6': '(3,0)-(3,3)',
        'L4': '(3,0)-(6,0)', 'Sw': '(6,0)-(6,3)',
        'R1': '(6,0)-(9,0)', 'R2': '(9,0)-(9,3)',
        'W_12up': '(3,0)-(3,-3)', 'R12': '(3,-3)-(6,-3)',
        'W_12down': '(6,-3)-(6,0)',
        'W_bot': '(0,3)-(9,3)',
    },
    label_sides={'R4': 'below'},
    annotations=[Voltage('R4', 'v(t)', side='above')],
    source="test28.jpg",
    note="the switch is always drawn open; it closes at t=0",
)

# --- book-29: SPDT switch (drawn at "1"/12V), 4ohm, 3H, 6ohm, dep. 2iA, port
CIRCUITS["book-29"] = dict(
    netlist=[
        ('switch', 'Sw', ('n1', 'b'), r't=0'),
        ('V', 'V12', ('b', 'g'), r'12\,\mathrm{V}'),
        ('R', 'R4', ('n1', 'g'), r'4\,\Omega'),
        ('L', 'L3', ('n1', 'n2'), r'3\,\mathrm{H}'),
        ('R', 'R6', ('n2', 'g'), r'6\,\Omega'),
        ('v', 'Vd', ('g', 'n2'), r'2i_A'),
        ('port', 'P1', ('n2', 'g'), None),
    ],
    placement={
        'Sw': '(0,0)-(0,3)', 'V12': '(0,3)-(0,6)',
        'R4': '(3,0)-(3,6)', 'L3': '(3,0)-(6,0)', 'R6': '(6,0)-(6,6)',
        'Vd': '(9,6)-(9,0)', 'P1': '(12,0)-(12,6)',
        'W_n1': '(0,0)-(3,0)', 'W_n2a': '(6,0)-(9,0)', 'W_n2b': '(9,0)-(12,0)',
        'W_bot': '(0,6)-(12,6)',
    },
    annotations=[Voltage('P1', 'v_o(t)', side='right')],
    source="test29.jpg",
    note=(
        "the switch's other throw (2ohm to a 36V source) is not redrawn "
        "-- the switch is drawn two-pin, as its "
        "closed throw (position 1, the 12V branch), matching the blade in "
        "the image"
    ),
)

# --- book-40: SPDT switch (drawn at 12V), L, R1, C with v_C(0), R2, port ---
CIRCUITS["book-40"] = dict(
    netlist=[
        ('switch', 'Sw', ('n1', 'b'), r't=0'),
        ('V', 'V12', ('b', 'g'), r'12\,\mathrm{V}'),
        ('L', 'L1', ('n1', 'n2'), r'L'),
        ('R', 'R1', ('n2', 'n3'), r'R_1'),
        ('C', 'C1', ('n3', 'g'), r'C'),
        ('R', 'R2', ('n3', 'g'), r'R_2'),
        ('port', 'P1', ('n3', 'g'), None),
    ],
    placement={
        'Sw': '(0,0)-(0,3)', 'V12': '(0,3)-(0,6)',
        'L1': '(0,0)-(3,0)', 'R1': '(3,0)-(6,0)',
        'C1': '(6,0)-(6,6)', 'R2': '(9,0)-(9,6)', 'P1': '(12,0)-(12,6)',
        'W_top1': '(6,0)-(9,0)', 'W_top2': '(9,0)-(12,0)',
        'W_bot': '(0,6)-(12,6)',
    },
    annotations=[
        Voltage('C1', 'v_C(0)', side='left'),
        Voltage('P1', 'v(t)', side='right'),
        Current('R1', 'i(t)', at='n', side='above'),
        Current('L1', 'i_L(0)', at='n', side='below'),
    ],
    source="test40.jpg",
    note=(
        "the switch's other throw (to a 24V source) is not redrawn "
        "-- the switch is drawn two-pin, as its "
        "closed throw (the 12V branch), matching the blade in the image; "
        "the image"
    ),
)

# --- book-13: four-branch ladder with a dependent source ---------------------
CIRCUITS["book-13"] = dict(
    netlist=[
        ('I', 'I1', ('top', 'gnd'), r'2\,\mathrm{mA}'),
        ('v', 'E1', ('top', 'm1'), r'2V_x'),
        ('R', 'R1', ('m1', 'gnd'), r'1\,\mathrm{k\Omega}'),
        ('R', 'R2', ('top', 'm2'), r'1\,\mathrm{k\Omega}'),
        ('I', 'I2', ('m2', 'gnd'), r'2\,\mathrm{mA}'),
        ('R', 'R3', ('m1', 'm2'), r'1\,\mathrm{k\Omega}'),
        ('R', 'R4', ('top', 'r'), r'1\,\mathrm{k\Omega}'),
        ('V', 'V1', ('r', 'gnd'), r'4\,\mathrm{V}'),
        ('gnd', 'G1', ('gnd',), None),
    ],
    placement={
        'I1': '(0,0)-(0,6)',
        'E1': '(3,0)-(3,3)', 'R1': '(3,3)-(3,6)',
        'R2': '(6,0)-(6,3)', 'I2': '(6,3)-(6,6)',
        'R3': '(3,3)-(6,3)',
        'R4': '(9,0)-(9,3)', 'V1': '(9,3)-(9,6)',
        'G1': '(6,6)-(6,6.8)',
        'W_top': '(0,0)-(9,0)', 'W_bot': '(0,6)-(9,6)',
    },
    label_sides={
        'I1': 'left', 'E1': 'right', 'R1': 'right', 'R2': 'left',
        'I2': 'right', 'R3': 'below', 'R4': 'right', 'V1': 'right',
    },
    annotations=[
        Voltage('R1', 'V_x', side='left'),
        Voltage('R2', 'V_o', side='right'),
    ],
    source="test13.jpg",
    note=None,
)

# --- book-30: series RLC loop -----------------------------------------------
CIRCUITS["book-30"] = dict(
    netlist=[
        ('V', 'V1', ('a', 'd'), r'v_S(t)'),
        ('R', 'R1', ('a', 'b'), r'R'),
        ('Cpol', 'C1', ('b', 'c'), r'C'),
        ('L', 'L1', ('c', 'd'), r'L'),
    ],
    placement={
        'V1': '(0,0)-(0,3)', 'R1': '(2,0)-(3,0)', 'C1': '(5,0)-(6,0)',
        'L1': '(8,1)-(8,2)',
        'Wa': '(0,0)-(2,0)', 'Wb': '(3,0)-(5,0)',
        'Wc1': '(6,0)-(8,0)', 'Wc2': '(8,0)-(8,1)',
        'Wd1': '(8,2)-(8,3)', 'Wd2': '(8,3)-(0,3)',
    },
    source="test30.jpg",
    note=None,
)


#: Figures in the book that are not drawn at all, and why.
SKIPPED = {
    "book-18": "a potentiometer and a motor -- neither exists as a component "
               "type",
    "book-27": "a KCL equation with two arrows, not a schematic",
}


def names() -> list[str]:
    """Every figure, in the book's order."""
    return sorted(CIRCUITS, key=lambda n: int(n.removeprefix("book-")))


def figure(name: str) -> Diagram:
    """One entry as a :class:`Diagram`, with all of its dressing."""
    entry = CIRCUITS[name]
    return Diagram(entry["netlist"], entry["placement"],
                   title=name.replace("-", " "),
                   label_sides=entry.get("label_sides"),
                   annotations=entry.get("annotations", ()),
                   text=entry.get("text"),
                   label_styles=entry.get("label_styles"),
                   label_offsets=entry.get("label_offsets"),
                   component_scale=entry.get("component_scale", 1.0))


def caption(name: str) -> str:
    """What was left out of a figure, as one line, or ``""``."""
    note = CIRCUITS[name].get("note")
    if not note:
        return ""
    return note if isinstance(note, str) else "; ".join(note)


def build(out: Path) -> list[tuple[str, str, list]]:
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in names():
        fig = figure(name)
        fig.save(str(out / f"{name}.svg"))
        rows.append((f"{name}.svg", name, fig.problems()))
    return rows
