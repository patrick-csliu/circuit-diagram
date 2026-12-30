"""Op-amp circuits, placed by hand with pin names.

Every placement here is written in plain numbers and pin names -- ``U1.inn`` for
the level of an op-amp's input -- and never with a pin's own coordinates, so
each doubles as an example of how to write one. What to look for: every wire
runs straight into its pin, with no small step on the way.

They are drawn tight: about 2 units for a component with its leads and 1 to 1.5
between parallel wires, rather than the 3-unit cell the solvers use. ``rails`` is
written on the 3-unit grid instead, and closed up by ``component_scale``.
"""
from __future__ import annotations

from pathlib import Path

from circuit_diagram import Diagram, Note, OpAmp, Switch, Voltage


def follower() -> Diagram:
    netlist = [('V', 'V1', ('in', '0'), r'V_s'),
               ('opamp', 'U1', ('in', 'o', 'o'), None),
               ('R', 'RL', ('o', '0'), r'R_L'), ('gnd', 'G1', ('0',), None)]
    placement = {
        'U1': OpAmp(at='(2.5,1.5)', inp='(0,U1.inp)', inn='(1.4,2.6)',
                    out='(3.8,1.5)'),
        'V1': '(0,U1.inp)-(0,3.5)',
        'W_fb': '(1.4,2.6)-(3.8,2.6)', 'W_o': '(3.8,2.6)-(3.8,1.5)',
        'W_l': '(3.8,1.5)-(5,1.5)', 'RL': '(5,1.5)-(5,3.5)',
        'W_g': '(0,3.5)-(5,3.5)', 'G1': '(2.5,3.5)',
    }
    return Diagram(netlist, placement, title="voltage follower",
                   labels={'V1': 'left'})


def inverting() -> Diagram:
    netlist = [('V', 'V1', ('in', '0'), r'V_s'),
               ('R', 'R1', ('in', 'n'), r'R_1'),
               ('R', 'Rf', ('n', 'o'), r'R_f'),
               ('opamp', 'U1', ('0', 'n', 'o'), None),
               ('gport', 'P1', ('o', '0'), None), ('gnd', 'G1', ('0',), None)]
    placement = {
        'U1': OpAmp(at='(4,2)', flip=True, inp='(2.8,4)', out='(5.5,2)'),
        'V1': '(0,U1.inn)-(0,4)', 'R1': '(0,U1.inn)-(2,U1.inn)',
        'W_n': '(2,U1.inn)-U1.inn', 'W_up': '(2,U1.inn)-(2,0.5)',
        'Rf': '(2,0.5)-(5.5,0.5)', 'W_dn': '(5.5,0.5)-(5.5,2)',
        'W_o': '(5.5,2)-(7,2)', 'P1': '(7,2)-(7,4)',
        'W_g': '(0,4)-(7,4)', 'G1': '(2.8,4)',
    }
    return Diagram(netlist, placement, title="inverting amplifier",
                   labels={'V1': 'left'},
                   annotations=[Voltage('P1', r'V_o', side='right',
                                        span='ends')])


def noninverting() -> Diagram:
    netlist = [('V', 'V1', ('in', '0'), r'V_s'),
               ('opamp', 'U1', ('in', 'n', 'o'), None),
               ('R', 'Rf', ('n', 'o'), r'R_f'), ('R', 'R1', ('n', '0'), r'R_1'),
               ('gport', 'P1', ('o', '0'), None), ('gnd', 'G1', ('0',), None)]
    placement = {
        'U1': OpAmp(at='(2.8,1.5)', inp='(0,U1.inp)', inn='(1.5,3)',
                    out='(4.3,1.5)'),
        'V1': '(0,U1.inp)-(0,4.8)', 'Rf': '(1.5,3)-(4.3,3)',
        'R1': '(1.5,3)-(1.5,4.8)', 'W_dn': '(4.3,1.5)-(4.3,3)',
        'W_o': '(4.3,1.5)-(5.8,1.5)', 'P1': '(5.8,1.5)-(5.8,4.8)',
        'W_g': '(0,4.8)-(5.8,4.8)', 'G1': '(1.5,4.8)',
    }
    return Diagram(netlist, placement, title="non-inverting amplifier",
                   labels={'V1': 'left'},
                   annotations=[Voltage('P1', r'V_o', side='right',
                                        span='ends')])


def summing() -> Diagram:
    netlist = [('tap', 'T1', ('v1',), r'v_1'), ('tap', 'T2', ('v2',), r'v_2'),
               ('tap', 'T3', ('v3',), r'v_3'), ('tap', 'To', ('o',), r'v_o'),
               ('R', 'R1', ('v1', 'n'), r'R_1'), ('R', 'R2', ('v2', 'n'), r'R_2'),
               ('R', 'R3', ('v3', 'n'), r'R_3'), ('R', 'Rf', ('n', 'o'), r'R_f'),
               ('opamp', 'U1', ('0', 'n', 'o'), None),
               ('gnd', 'G1', ('0',), None)]
    placement = {
        'U1': OpAmp(at='(4.6,3)', flip=True, inp='(3.4,4.2)', out='(6,3)'),
        'T1': '(0,0.2)', 'R1': '(0,0.2)-(1.8,0.2)',
        'T2': '(0,1.4)', 'R2': '(0,1.4)-(1.8,1.4)',
        'T3': '(0,U1.inn)', 'R3': '(0,U1.inn)-(1.8,U1.inn)',
        'W_bus': '(1.8,0.2)-(1.8,U1.inn)', 'W_n': '(1.8,U1.inn)-U1.inn',
        'W_up': '(2.8,U1.inn)-(2.8,1.4)', 'Rf': '(2.8,1.4)-(6,1.4)',
        'W_dn': '(6,1.4)-(6,3)', 'W_o': '(6,3)-(6.8,3)', 'To': '(6.8,3)',
        'G1': '(3.4,4.2)',
    }
    return Diagram(netlist, placement, title="summing amplifier",
                   labels={'T1': 'left', 'T2': 'left', 'T3': 'left'})


def integrator() -> Diagram:
    netlist = [('tap', 'Ti', ('in',), r'v_i'), ('tap', 'To', ('o',), r'v_o'),
               ('R', 'R1', ('in', 'n'), r'R'), ('C', 'C1', ('n', 'o'), r'C'),
               ('switch', 'S1', ('n', 'o'), r'\mathrm{reset}'),
               ('opamp', 'U1', ('0', 'n', 'o'), None),
               ('gnd', 'G1', ('0',), None)]
    placement = {
        'U1': OpAmp(at='(3.6,3)', flip=True, inp='(2.4,4.2)', out='(5.2,3)'),
        'Ti': '(0,U1.inn)', 'R1': '(0,U1.inn)-(1.8,U1.inn)',
        'W_n': '(1.8,U1.inn)-U1.inn', 'W_up': '(1.8,U1.inn)-(1.8,0)',
        'C1': '(1.8,1.4)-(5.2,1.4)', 'S1': '(1.8,0)-(5.2,0)',
        'W_dn': '(5.2,0)-(5.2,3)', 'W_o': '(5.2,3)-(6,3)', 'To': '(6,3)',
        'G1': '(2.4,4.2)',
    }
    return Diagram(netlist, placement, title="integrator with a reset switch",
                   labels={'Ti': 'left'})


def difference() -> Diagram:
    netlist = [('tap', 'T1', ('v1',), r'v_1'), ('tap', 'T2', ('v2',), r'v_2'),
               ('tap', 'To', ('o',), r'v_o'),
               ('R', 'R1', ('v1', 'n'), r'R_1'), ('R', 'R2', ('n', 'o'), r'R_2'),
               ('R', 'R3', ('v2', 'p'), r'R_1'), ('R', 'R4', ('p', '0'), r'R_2'),
               ('opamp', 'U1', ('p', 'n', 'o'), None),
               ('gnd', 'G1', ('0',), None)]
    placement = {
        'U1': OpAmp(at='(4,2)', flip=True, inp='(2,3.4)', out='(5.5,2)'),
        'T1': '(0,U1.inn)', 'R1': '(0,U1.inn)-(2,U1.inn)',
        'W_n': '(2,U1.inn)-U1.inn', 'W_up': '(2,U1.inn)-(2,0.5)',
        'R2': '(2,0.5)-(5.5,0.5)', 'W_dn': '(5.5,0.5)-(5.5,2)',
        'T2': '(0,3.4)', 'R3': '(0,3.4)-(2,3.4)',
        'R4': '(2,3.4)-(2,5)', 'G1': '(2,5)',
        'W_o': '(5.5,2)-(6.3,2)', 'To': '(6.3,2)',
    }
    return Diagram(netlist, placement, title="difference amplifier",
                   labels={'T1': 'left', 'T2': 'left'})


def sallen_key() -> Diagram:
    netlist = [('tap', 'Ti', ('in',), r'v_i'), ('tap', 'To', ('o',), r'v_o'),
               ('R', 'R1', ('in', 'x'), r'R_1'), ('R', 'R2', ('x', 'p'), r'R_2'),
               ('C', 'C1', ('x', 'o'), r'C_1'), ('C', 'C2', ('p', '0'), r'C_2'),
               ('opamp', 'U1', ('p', 'o', 'o'), None),
               ('gnd', 'G1', ('0',), None)]
    placement = {
        'U1': OpAmp(at='(5,2)', inn='(4,3.1)', out='(6.4,2)'),
        'Ti': '(0,U1.inp)', 'R1': '(0,U1.inp)-(1.7,U1.inp)',
        'R2': '(1.7,U1.inp)-(3.4,U1.inp)', 'W_p': '(3.4,U1.inp)-U1.inp',
        'C2': '(3.4,U1.inp)-(3.4,3.5)', 'G1': '(3.4,3.5)',
        'W_x': '(1.7,U1.inp)-(1.7,0.4)', 'C1': '(1.7,0.4)-(6.4,0.4)',
        'W_dn': '(6.4,0.4)-(6.4,2)', 'W_fb': '(4,3.1)-(6.4,3.1)',
        'W_o2': '(6.4,3.1)-(6.4,2)', 'W_o': '(6.4,2)-(7.2,2)', 'To': '(7.2,2)',
    }
    return Diagram(netlist, placement, title="Sallen-Key low-pass filter",
                   labels={'Ti': 'left', 'C2': 'left'})


def instrumentation() -> Diagram:
    netlist = [
        ('tap', 'T1', ('v1',), r'v_1'), ('tap', 'T2', ('v2',), r'v_2'),
        ('tap', 'To', ('o',), r'v_o'),
        ('opamp', 'U1', ('v1', 'g1', 'a'), None),
        ('opamp', 'U2', ('v2', 'g2', 'b'), None),
        ('opamp', 'U3', ('p', 'n', 'o'), None),
        ('R', 'Rg', ('g1', 'g2'), r'R_G'),
        ('R', 'Ra', ('g1', 'a'), r'R_1'), ('R', 'Rb', ('g2', 'b'), r'R_1'),
        ('R', 'R1', ('a', 'n'), r'R_2'), ('R', 'R2', ('n', 'o'), r'R_3'),
        ('R', 'R3', ('b', 'p'), r'R_2'), ('R', 'R4', ('p', '0'), r'R_3'),
        ('gnd', 'G1', ('0',), None)]
    placement = {
        'U1': OpAmp(at='(2.6,1.2)', inp='(0,U1.inp)', inn='(1.3,2.6)',
                    out='(4,1.2)'),
        'U2': OpAmp(at='(2.6,5.6)', flip=True, inp='(0,U2.inp)',
                    inn='(1.3,4.2)', out='(4,5.6)'),
        'T1': '(0,U1.inp)', 'T2': '(0,U2.inp)',
        'Rg': '(1.3,2.6)-(1.3,4.2)',
        'Ra': '(1.3,2.6)-(4,2.6)', 'Rb': '(1.3,4.2)-(4,4.2)',
        'W_a': '(4,1.2)-(4,2.6)', 'W_b': '(4,4.2)-(4,5.6)',
        'R1': '(4,1.2)-(5.8,1.2)', 'R2': '(5.8,1.2)-(8.7,1.2)',
        'R3': '(4,5.6)-(5.8,5.6)', 'R4': '(5.8,5.6)-(8.7,5.6)',
        'G1': '(8.7,5.6)',
        'U3': OpAmp(at='(7.3,3.4)', flip=True, inn='(5.8,1.2)',
                    inp='(5.8,5.6)', out='(8.7,3.4)'),
        'W_dn': '(8.7,1.2)-(8.7,3.4)', 'W_o': '(8.7,3.4)-(9.5,3.4)',
        'To': '(9.5,3.4)',
    }
    return Diagram(netlist, placement, title="instrumentation amplifier",
                   labels={'T1': 'left', 'T2': 'left', 'Rg': 'left'})


def switched_gain() -> Diagram:
    """An op-amp and a switch in one figure, each named by its pins."""
    netlist = [('V', 'V1', ('in', '0'), r'v_i'), ('R', 'R1', ('in', 'n'), r'R_1'),
               ('R', 'Ra', ('n', 'fa'), r'10\,\mathrm{k\Omega}'),
               ('R', 'Rb', ('n', 'fb'), r'100\,\mathrm{k\Omega}'),
               ('switch', 'S1', ('o', 'fa', 'fb'), r'S_1'),
               ('opamp', 'U1', ('0', 'n', 'o'), None),
               ('gport', 'P1', ('o', '0'), None), ('gnd', 'G1', ('0',), None)]
    placement = {
        'U1': OpAmp(at='(4.2,3.4)', flip=True, inp='(3,5.4)', out='(5.8,3.4)'),
        'V1': '(0,U1.inn)-(0,5.4)', 'R1': '(0,U1.inn)-(1.9,U1.inn)',
        'W_n': '(1.9,U1.inn)-U1.inn', 'W_up': '(1.9,U1.inn)-(1.9,S1.a)',
        'S1': Switch(at='(4.8,0.5)', facing='left', p='(5.8,3.4)',
                     a='(3.9,S1.a)', b='(3.9,1.7)'),
        'Ra': '(1.9,S1.a)-(3.9,S1.a)', 'Rb': '(1.9,1.7)-(3.9,1.7)',
        'W_o': '(5.8,3.4)-(7.3,3.4)', 'P1': '(7.3,3.4)-(7.3,5.4)',
        'W_g': '(0,5.4)-(7.3,5.4)', 'G1': '(3,5.4)',
    }
    return Diagram(netlist, placement, title="gain chosen by a switch",
                   labels={'V1': 'left'},
                   annotations=[Voltage('P1', r'v_o', side='right',
                                        span='ends')])


def rails(scale: float) -> Diagram:
    """A follower with its supplies run out to names set at their ends."""
    netlist = [('V', 'V1', ('in', '0'), r'V_S'),
               ('opamp', 'U1', ('in', 'o', 'o', 'cc', 'ee'), None),
               ('gport', 'P1', ('o', '0'), None),
               ('gnd', 'G1', ('0',), None), ('gnd', 'G2', ('0',), None)]
    placement = {
        'U1': OpAmp(at='(7.5,3)', inp='(0,U1.inp)', inn='(4.5,7.5)',
                    out='(10.5,3)', cc='(U1.cc,0)', ee='(U1.ee,6)'),
        'V1': '(0,U1.inp)-(0,7.5)', 'G1': '(0,7.5)',
        'W_fb': '(4.5,7.5)-(10.5,7.5)', 'W_o': '(10.5,3)-(10.5,7.5)',
        'W_p': '(10.5,3)-(13.5,3)', 'P1': '(13.5,3)-(13.5,7.5)',
        'G2': '(13.5,7.5)',
    }
    return Diagram(netlist, placement, component_scale=scale,
                   title=f"supply rails, component_scale = {scale:g}",
                   labels={'V1': 'left'}, annotations=[
                       Note('(U1.cc,0)', r'V_{CC}', side='above'),
                       Note('(U1.ee,6)', r'V_{EE}', side='below'),
                       Voltage('P1', r'V_o', side='right', span='ends')])


#: Each figure, and the line written under it.
def feeding_back() -> Diagram:
    """A follower that faces left, in the path under the block."""
    return Diagram([
        ('R', 'R1', ('in', 'e'), r'R_1'), ('square', 'B1', ('e', 'out'), 'G'),
        ('V', 'V1', ('in', '0'), r'V_s'), ('R', 'RL', ('out', '0'), r'R_L'),
        ('opamp', 'U1', ('out', 'f', 'f'), None), ('R', 'R2', ('e', 'f'), r'R_2')],
        {'V1': '(0,0)-(0,5)', 'R1': '(0,0)-(3,0)', 'B1': '(3,0)-(7,0)',
         'RL': '(9,0)-(9,5)', 'R2': '(3,0)-(3,U1.out)',
         'U1': OpAmp('(5.5,3)', facing='left')},
        title="a follower facing left", labels={'V1': 'left'},
        annotations=[Note('V1.p', r'\mathrm{in}', side='left'),
                     Note('RL.p', r'\mathrm{out}', side='right')])


FIGURES = {
    "follower": (follower, "the output fed straight back"),
    "inverting": (inverting, "R1 and its source level with the - input"),
    "non-inverting": (noninverting, "feedback divided by R_f and R_1"),
    "summing": (summing, "three inputs onto one node"),
    "integrator": (integrator, "a two-pin switch across the capacitor"),
    "difference": (difference, "both inputs driven"),
    "sallen-key": (sallen_key, "a second-order filter: two loops"),
    "instrumentation": (instrumentation, "three op-amps"),
    "switched-gain": (switched_gain, "with a two-way switch"),
    "rails-1.5": (lambda: rails(1.5), "supplies named where their wires end; "
                  "component_scale=1.5"),
    "rails-2": (lambda: rails(2.0), "the same placement at "
                "component_scale=2: the wires still meet the pins"),
    "facing-left": (feeding_back, "a follower that faces left, wires found"),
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
