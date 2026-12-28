"""Circuits with components of one's own, drawn in ``examples/parts/``.

Each part is an SVG file and is loaded as a reader would load it. What to look
for: a wire should meet every part with no gap and nothing showing inside it,
and the lines should be as thick as the built-in symbols' beside them.
"""
from __future__ import annotations

from pathlib import Path

from circuit_diagram import At, Diagram

PARTS = Path(__file__).resolve().parent.parent / "examples" / "parts"


def rectifier() -> Diagram:
    return Diagram([
        ('V', 'V1', ('in', '0'), r'V_s'), ('diode', 'D1', ('in', 'o'), r'D_1'),
        ('C', 'C1', ('o', '0'), r'C'), ('R', 'R1', ('o', '0'), r'R_L'),
        ('gnd', 'G1', ('0',), None)], parts=PARTS, title="rectifier",
        label_sides={'V1': 'left'})


def bridge() -> Diagram:
    netlist = [('V', 'V1', ('t', 'b'), r'V_s'),
               ('diode', 'D1', ('t', 'r'), r'D_1'), ('diode', 'D2', ('b', 'r'), r'D_2'),
               ('diode', 'D3', ('l', 't'), r'D_3'), ('diode', 'D4', ('l', 'b'), r'D_4'),
               ('R', 'R1', ('r', 'l'), r'R_L')]
    placement = {
        'D1': '(3,0)-(6,3)', 'D2': '(3,6)-(6,3)', 'D3': '(0,3)-(3,0)',
        'D4': '(0,3)-(3,6)', 'R1': '(6,3)-(0,3)', 'V1': '(-2,0)-(-2,6)',
        'W_t': '(-2,0)-(3,0)', 'W_b': '(-2,6)-(3,6)'}
    return Diagram(netlist, placement, parts=PARTS, title="bridge rectifier",
                   label_sides={'V1': 'left', 'D3': 'left', 'D4': 'left'})


def indicator() -> Diagram:
    return Diagram([
        ('battery', 'B1', ('a', '0'), r'9\,\mathrm{V}'),
        ('switch', 'S1', ('a', 'b'), None),
        ('R', 'R1', ('b', 'c'), r'470\,\Omega'),
        ('led', 'D1', ('c', '0'), r'D_1')], {
        'B1': '(0,0)-(0,3)', 'S1': '(0,0)-(3,0)', 'R1': '(3,0)-(6,0)',
        'D1': '(6,0)-(6,3)', 'W1': '(0,3)-(6,3)'}, parts=PARTS,
        title="indicator", label_sides={'B1': 'left', 'D1': 'left'})


def regulator() -> Diagram:
    return Diagram([
        ('V', 'V1', ('in', '0'), r'V_{in}'), ('R', 'R1', ('in', 'o'), r'R_s'),
        ('zener', 'D1', ('0', 'o'), r'V_Z'), ('lamp', 'E1', ('o', '0'), r'E_1'),
        ('gnd', 'G1', ('0',), None)], parts=PARTS, title="zener regulator",
        label_sides={'V1': 'left'})


def supplies() -> Diagram:
    return Diagram([
        ('vcc', 'P1', ('v',), r'V_{CC}'), ('R', 'R1', ('v', 'a'), r'R_1'),
        ('R', 'R2', ('a', '0'), r'R_2'), ('gnd', 'G1', ('0',), None),
        ('vcc', 'P2', ('v',), r'V_{CC}'), ('lamp', 'E1', ('v', 'b'), r'E_1'),
        ('switch', 'S1', ('b', '0'), r'S_1'), ('gnd', 'G2', ('0',), None)],
        parts=PARTS, title="shared supply")


def amplifier() -> Diagram:
    netlist = [('V', 'V1', ('in', '0'), r'V_s'), ('R', 'RB', ('in', 'b'), r'R_B'),
               ('npn', 'Q1', ('b', 'c', '0'), r'Q_1'),
               ('R', 'RC', ('v', 'c'), r'R_C'), ('vcc', 'P1', ('v',), r'V_{CC}'),
               ('tap', 'T1', ('c',), r'v_o'), ('gnd', 'G1', ('0',), None)]
    placement = {
        'Q1': At('(3,3)'), 'V1': '(0,Q1.b)-(0,5)', 'RB': '(0,Q1.b)-Q1.b',
        'RC': '(Q1.c,0)-(Q1.c,2)', 'W_c': '(Q1.c,2)-Q1.c', 'P1': '(Q1.c,0)',
        'W_o': '(Q1.c,2)-(4.5,2)', 'T1': '(4.5,2)',
        'W_e': 'Q1.e-(Q1.e,5)', 'W_g': '(0,5)-(Q1.e,5)', 'G1': '(Q1.e,5)'}
    return Diagram(netlist, placement, parts=PARTS, title="common emitter",
                   label_sides={'V1': 'left'})


def pair() -> Diagram:
    """Two of one transistor, the second facing the first."""
    netlist = [('npn', 'Q1', ('b1', 'c1', 'e'), r'Q_1'),
               ('npn', 'Q2', ('b2', 'c2', 'e'), r'Q_2'),
               ('R', 'R1', ('v', 'c1'), r'R_1'), ('R', 'R2', ('v', 'c2'), r'R_2'),
               ('I', 'I1', ('0', 'e'), r'I_E'), ('gnd', 'G1', ('0',), None),
               ('vcc', 'P1', ('v',), r'V_{CC}'), ('tap', 'T1', ('b1',), r'v_1'),
               ('tap', 'T2', ('b2',), r'v_2')]
    placement = {
        'Q1': At('(2,3)', b='(0.6,3)', e='(3.5,4.2)'),
        'Q2': At('(5,3)', facing='left', b='(6.4,3)', e='(3.5,4.2)'),
        'R1': '(Q1.c,0)-Q1.c', 'R2': '(Q2.c,0)-Q2.c',
        'W1': '(Q1.c,0)-(Q2.c,0)', 'P1': '(3.5,0)',
        'I1': '(3.5,6.2)-(3.5,4.2)', 'G1': '(3.5,6.2)',
        'T1': '(0.6,3)', 'T2': '(6.4,3)'}
    return Diagram(netlist, placement, parts=PARTS, title="differential pair",
                   label_sides={'T1': 'left', 'T2': 'right', 'R1': 'left'})


def rectangular() -> Diagram:
    return Diagram([
        ('V', 'V1', ('in', '0'), r'V_s'), ('R', 'R1', ('in', 'o'), r'R_1'),
        ('R', 'R2', ('o', '0'), r'R_2'), ('C', 'C1', ('o', '0'), r'C'),
        ('gnd', 'G1', ('0',), None)], parts=PARTS / "iec",
        title="rectangular resistors", label_sides={'V1': 'left'})


#: Each figure, and the line written under it.
def meters() -> Diagram:
    return Diagram([
        ('V', 'V1', ('a', '0'), r'V_s'), ('ammeter', 'A1', ('a', 'b'), None),
        ('R', 'R1', ('b', '0'), r'R_1'), ('voltmeter', 'M1', ('b', '0'), None),
        ('gnd', 'G1', ('0',), None)],
        {'A1': '(0,0)-(3,0)', 'M1': '(6,0)-(6,3)'}, parts=PARTS, title="meters",
        label_sides={'V1': 'left'})


FIGURES = {
    "rectifier": (rectifier, "laid out from its netlist"),
    "bridge": (bridge, "diodes on the slant"),
    "indicator": (indicator, "a battery, a switch and an LED"),
    "regulator": (regulator, "a zener diode and a lamp, laid out"),
    "supplies": (supplies, "one supply, two circuits, no wire between"),
    "amplifier": (amplifier, "an NPN transistor, placed by At"),
    "pair": (pair, "the second one with facing='left'"),
    "meters": (meters, "the letters stay level, flat or upright"),
    "rectangular": (rectangular, "the built-in R, replaced"),
}


def captions() -> dict[str, str]:
    return {name: text for name, (_make, text) in FIGURES.items()}


def build(out: Path) -> list[tuple[str, str, list]]:
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, (make, _text) in FIGURES.items():
        figure = make()
        figure.save(str(out / f"{name}.svg"))
        written.append((f"{name}.svg", name, figure.problems()))
    return written
