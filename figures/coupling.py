"""Mutual inductance in whole circuits.

A ``K`` row couples two coils and draws the mark between them; a ``Coupling``
says where the polarity dots go, and moves the mark. What to look for: both
coils' bumps face each other, each dot sits at the end it names, and the mark
and its label stay clear of the wires.
"""
from __future__ import annotations

from pathlib import Path

from circuit_diagram import (Coupling, Current, Diagram, Mesh, Note, Switch,
                             Voltage)


def _transformer(dots, title, **kw) -> Diagram:
    """A source and a load on either side of a coupled pair."""
    netlist = [('V', 'V1', ('s', 'a0'), r'V_s'), ('R', 'R1', ('s', 'a'), r'R_1'),
               ('L', 'L1', ('a', 'a0'), r'L_1'), ('L', 'L2', ('b', 'b0'), r'L_2'),
               ('R', 'RL', ('b', 'b0'), r'R_L'), ('K', 'M1', ('L1', 'L2'), r'M')]
    placement = {
        'V1': '(0,0)-(0,2.5)', 'R1': 'V1.p-(2.5,V1.p)',
        'L1': 'R1.n-(R1.n,V1.n)', 'W1': 'V1.n-L1.n',
        'L2': '(3.5,L1.p)-(3.5,L1.n)', 'RL': '(5.5,L2.p)-(5.5,L2.n)',
        'W2': 'L2.p-RL.p', 'W3': 'L2.n-RL.n',
    }
    return Diagram(netlist, placement, title=title,
                   labels={'V1': 'left'},
                   annotations=[Coupling('M1', dots=dots)] if dots else [], **kw)


def no_dots() -> Diagram:
    return _transformer(None, "a K row alone")


def dots_same() -> Diagram:
    return _transformer(('p', 'p'), "dots at the same ends")


def dots_opposite() -> Diagram:
    return _transformer(('p', 'n'), "dots at opposite ends")


def phasor() -> Diagram:
    """The usual textbook problem: impedances, and a current in each mesh."""
    netlist = [('V', 'V1', ('s', 'a0'), r'10\angle 0^\circ\,\mathrm{V}'),
               ('R', 'R1', ('s', 'a'), r'4\,\Omega'),
               ('L', 'L1', ('a', 'a0'), r'j8\,\Omega'),
               ('L', 'L2', ('b', 'b0'), r'j6\,\Omega'),
               ('C', 'C1', ('b', 'o'), r'-j2\,\Omega'),
               ('R', 'RL', ('o', 'b0'), r'5\,\Omega'),
               ('K', 'M1', ('L1', 'L2'), r'j3\,\Omega')]
    placement = {
        'V1': '(0,0)-(0,3)', 'R1': 'V1.p-(4,V1.p)', 'L1': 'R1.n-(R1.n,V1.n)',
        'W1': 'V1.n-L1.n', 'L2': '(5,L1.p)-(5,L1.n)', 'C1': 'L2.p-(8,L2.p)',
        'RL': 'C1.n-(C1.n,L2.n)', 'W2': 'L2.n-RL.n',
    }
    return Diagram(netlist, placement, title="a phasor-domain circuit",
                   labels={'V1': 'left'}, annotations=[
                       Coupling('M1', dots=('p', 'p')),
                       Mesh((1.6, 1.7), r'\mathbf{I}_1'),
                       Mesh((7.05, 1.7), r'\mathbf{I}_2')])


def grounded() -> Diagram:
    """Both windings on one reference, each side drawing its own ground."""
    netlist = [('I', 'I1', ('a', '0'), r'i_1'), ('L', 'L1', ('a', '0'), r'L_1'),
               ('L', 'L2', ('b', '0'), r'L_2'), ('gport', 'P1', ('b', '0'), None),
               ('gnd', 'G1', ('0',), None), ('gnd', 'G2', ('0',), None),
               ('K', 'M1', ('L1', 'L2'), r'M')]
    placement = {
        'I1': '(0,0)-(0,2.5)', 'L1': '(2,0)-(2,2.5)', 'W1': 'I1.p-L1.p',
        'W2': 'I1.n-L1.n', 'G1': 'L1.n', 'L2': '(3,0)-(3,2.5)',
        'P1': '(5,0)-(5,2.5)', 'W3': 'L2.p-P1.p', 'W4': 'L2.n-P1.n',
        'G2': 'L2.n',
    }
    return Diagram(netlist, placement, title="each side grounded",
                   labels={'I1': 'left'}, annotations=[
                       Coupling('M1', dots=('p', 'p')),
                       Voltage('P1', r'v_2', side='right', span='ends')])


def _series(dots, title) -> Diagram:
    netlist = [('V', 'V1', ('s', '0'), r'v(t)'), ('L', 'L1', ('s', 'm'), r'L_1'),
               ('L', 'L2', ('m', 'o'), r'L_2'), ('R', 'R1', ('o', '0'), r'R'),
               ('K', 'M1', ('L1', 'L2'), r'M')]
    placement = {
        'V1': '(0,0)-(0,2.5)', 'L1': 'V1.p-(2.2,V1.p)', 'L2': 'L1.n-(4.4,L1.n)',
        'R1': 'L2.n-(L2.n,V1.n)', 'W1': 'V1.n-R1.n',
    }
    return Diagram(netlist, placement, title=title,
                   labels={'V1': 'left'},
                   annotations=[Coupling('M1', dots=dots),
                                Current('W1', r'i', toward='p', side='below')])


def series_aiding() -> Diagram:
    return _series(('p', 'p'), "series coils, aiding")


def series_opposing() -> Diagram:
    return _series(('p', 'n'), "series coils, opposing")


def parallel() -> Diagram:
    """Both coils across the same two nodes."""
    netlist = [('I', 'I1', ('t', '0'), r'i_s'), ('L', 'L1', ('t', '0'), r'L_1'),
               ('L', 'L2', ('t', '0'), r'L_2'), ('R', 'R1', ('t', '0'), r'R'),
               ('K', 'M1', ('L1', 'L2'), r'M')]
    placement = {
        'I1': '(0,0)-(0,2.5)', 'L1': '(2,0)-(2,2.5)', 'L2': '(3.6,0)-(3.6,2.5)',
        'R1': '(5.6,0)-(5.6,2.5)', 'W1': 'I1.p-R1.p', 'W2': 'I1.n-R1.n',
    }
    return Diagram(netlist, placement, title="coils in parallel",
                   labels={'I1': 'left'},
                   annotations=[Coupling('M1', dots=('p', 'p'))])


def shared_branch() -> Diagram:
    """Two meshes sharing a capacitor, with a coil of each coupled across it."""
    netlist = [('V', 'V1', ('s', '0'), r'V_1'), ('L', 'L1', ('s', 'm'), r'L_1'),
               ('C', 'C1', ('m', '0'), r'C'), ('L', 'L2', ('m', 'o'), r'L_2'),
               ('R', 'R1', ('o', '0'), r'R'), ('gnd', 'G1', ('0',), None),
               ('K', 'M1', ('L1', 'L2'), r'M')]
    placement = {
        'V1': '(0,0)-(0,3.4)', 'L1': 'V1.p-(2.8,V1.p)',
        'C1': 'L1.n-(L1.n,V1.n)', 'L2': 'L1.n-(5.6,L1.n)',
        'R1': 'L2.n-(L2.n,V1.n)', 'W1': 'V1.n-R1.n', 'G1': 'C1.n',
    }
    return Diagram(netlist, placement, title="coupled across a shared branch",
                   labels={'V1': 'left'},
                   annotations=[Coupling('M1', dots=('p', 'n')),
                                Mesh((1.5, 2.1), r'i_1'),
                                Mesh((4.45, 2.1), r'i_2')])


def autotransformer() -> Diagram:
    """One winding, tapped: two coils on a line, the load across the lower."""
    netlist = [('V', 'V1', ('s', '0'), r'V_s'), ('L', 'L1', ('s', 't'), r'L_1'),
               ('L', 'L2', ('t', '0'), r'L_2'), ('R', 'RL', ('t', '0'), r'R_L'),
               ('K', 'M1', ('L1', 'L2'), r'M')]
    placement = {
        'V1': '(0,0)-(0,4)', 'L1': '(2.5,0)-(2.5,2)', 'L2': 'L1.n-(L1.n,4)',
        'W1': 'V1.p-L1.p', 'W2': 'V1.n-L2.n', 'RL': '(4.5,L2.p)-(4.5,L2.n)',
        'W3': 'L2.p-RL.p', 'W4': 'L2.n-RL.n',
    }
    return Diagram(netlist, placement, title="autotransformer",
                   labels={'V1': 'left'},
                   annotations=[Coupling('M1', dots=('p', 'p'))])


def centre_tap() -> Diagram:
    """One primary, two secondaries in series: two marks from one coil."""
    netlist = [('V', 'V1', ('s', 'a0'), r'V_s'), ('L', 'L1', ('s', 'a0'), r'L_1'),
               ('L', 'L2', ('x', 'c'), r'L_2'), ('L', 'L3', ('c', 'y'), r'L_3'),
               ('R', 'R1', ('x', 'c'), r'R_1'), ('R', 'R2', ('c', 'y'), r'R_2'),
               ('K', 'M12', ('L1', 'L2'), r'M_{12}'),
               ('K', 'M13', ('L1', 'L3'), r'M_{13}')]
    placement = {
        'V1': '(0,0)-(0,4)', 'L1': '(2,0)-(2,4)', 'W1': 'V1.p-L1.p',
        'W2': 'V1.n-L1.n', 'L2': '(3.6,0)-(3.6,2)', 'L3': 'L2.n-(L2.n,4)',
        'R1': '(5.6,0)-(5.6,2)', 'R2': 'R1.n-(R1.n,4)', 'W3': 'L2.p-R1.p',
        'W4': 'L2.n-R1.n', 'W5': 'L3.n-R2.n',
    }
    return Diagram(netlist, placement, title="centre-tapped secondary",
                   labels={'V1': 'left'}, annotations=[
                       Coupling('M12', dots=('p', 'p'), side='above'),
                       Coupling('M13', dots=('p', 'p'), side='below')])


def three_coils() -> Diagram:
    """Every pair of three coils coupled: three marks that must not collide."""
    netlist = [('V', 'V1', ('a', 'a0'), r'V_1'), ('L', 'L1', ('a', 'a0'), r'L_1'),
               ('L', 'L2', ('b', 'b0'), r'L_2'), ('R', 'R2', ('b', 'b0'), r'R_2'),
               ('L', 'L3', ('c', 'c0'), r'L_3'), ('R', 'R3', ('c', 'c0'), r'R_3'),
               ('K', 'M12', ('L1', 'L2'), r'M_{12}'),
               ('K', 'M23', ('L2', 'L3'), r'M_{23}'),
               ('K', 'M13', ('L1', 'L3'), r'M_{13}')]
    placement = {
        'V1': '(0,0)-(0,2.5)', 'L1': '(1.8,0)-(1.8,2.5)', 'W1': 'V1.p-L1.p',
        'W2': 'V1.n-L1.n', 'L2': '(3.4,0)-(3.4,2.5)', 'R2': '(5,0)-(5,2.5)',
        'W3': 'L2.p-R2.p', 'W4': 'L2.n-R2.n', 'L3': '(6.6,0)-(6.6,2.5)',
        'R3': '(8.2,0)-(8.2,2.5)', 'W5': 'L3.p-R3.p', 'W6': 'L3.n-R3.n',
    }
    return Diagram(netlist, placement, title="three coils, three couplings",
                   labels={'V1': 'left'}, annotations=[
                       Coupling('M12'), Coupling('M23'),
                       Coupling('M13', side='below')])


def cascade() -> Diagram:
    """Two transformers in a row, joined by a middle loop."""
    netlist = [('V', 'V1', ('a', 'a0'), r'V_s'), ('L', 'L1', ('a', 'a0'), r'L_1'),
               ('L', 'L2', ('b', 'b0'), r'L_2'), ('R', 'R1', ('b', 'c'), r'R_1'),
               ('L', 'L3', ('c', 'b0'), r'L_3'), ('L', 'L4', ('d', 'd0'), r'L_4'),
               ('R', 'RL', ('d', 'd0'), r'R_L'),
               ('K', 'Ma', ('L1', 'L2'), r'M_a'), ('K', 'Mb', ('L3', 'L4'), r'M_b')]
    placement = {
        'V1': '(0,0)-(0,2.5)', 'L1': '(1.8,0)-(1.8,2.5)', 'W1': 'V1.p-L1.p',
        'W2': 'V1.n-L1.n', 'L2': '(2.8,0)-(2.8,2.5)', 'R1': 'L2.p-(5.8,L2.p)',
        'L3': 'R1.n-(R1.n,2.5)', 'W3': 'L2.n-L3.n', 'L4': '(6.8,0)-(6.8,2.5)',
        'RL': '(8.6,0)-(8.6,2.5)', 'W4': 'L4.p-RL.p', 'W5': 'L4.n-RL.n',
    }
    return Diagram(netlist, placement, title="two transformers in cascade",
                   labels={'V1': 'left'},
                   annotations=[Coupling('Ma', dots=('p', 'p')),
                                Coupling('Mb', dots=('p', 'n'))])


def resonant_link() -> Diagram:
    """Coils far apart, as in wireless power: the mark turns to arrows."""
    netlist = [('V', 'V1', ('s', 'a0'), r'V_s'), ('C', 'C1', ('s', 'a'), r'C_1'),
               ('L', 'L1', ('a', 'a0'), r'L_1'), ('L', 'L2', ('b', 'b0'), r'L_2'),
               ('C', 'C2', ('b', 'o'), r'C_2'), ('R', 'RL', ('o', 'b0'), r'R_L'),
               ('K', 'M1', ('L1', 'L2'), r'k')]
    placement = {
        'V1': '(0,0)-(0,2.5)', 'C1': 'V1.p-(2.2,V1.p)',
        'L1': 'C1.n-(C1.n,V1.n)', 'W1': 'V1.n-L1.n', 'L2': '(5.6,0)-(5.6,2.5)',
        'C2': 'L2.p-(7.8,L2.p)', 'RL': 'C2.n-(C2.n,L2.n)', 'W2': 'L2.n-RL.n',
    }
    return Diagram(netlist, placement, title="a resonant link",
                   labels={'V1': 'left'},
                   annotations=[Coupling('M1', dots=('p', 'p'))])


def stacked() -> Diagram:
    """Flat coils, one above the other."""
    netlist = [('V', 'V1', ('a', 'a0'), r'V_s'), ('L', 'L1', ('a', 'a0'), r'L_1'),
               ('L', 'L2', ('b', 'b0'), r'L_2'), ('R', 'RL', ('b', 'b0'), r'R_L'),
               ('K', 'M1', ('L1', 'L2'), r'M')]
    placement = {
        'V1': '(0,0)-(3,0)', 'L1': '(0,1.8)-(3,1.8)', 'W1': 'V1.p-L1.p',
        'W2': 'V1.n-L1.n', 'L2': '(0,3)-(3,3)', 'RL': '(0,4.8)-(3,4.8)',
        'W3': 'L2.p-RL.p', 'W4': 'L2.n-RL.n',
    }
    return Diagram(netlist, placement, title="flat coils, one above the other",
                   labels={'RL': 'below'},
                   annotations=[Coupling('M1', dots=('p', 'p'))])


def square() -> Diagram:
    """One coil flat and one upright, in the arms of a filter."""
    netlist = [('V', 'V1', ('s', '0'), r'V_s'), ('L', 'L1', ('s', 'o'), r'L_1'),
               ('L', 'L2', ('o', 'm'), r'L_2'), ('C', 'C1', ('m', '0'), r'C'),
               ('R', 'RL', ('o', '0'), r'R_L'), ('K', 'M1', ('L1', 'L2'), r'M')]
    placement = {
        'V1': '(0,0)-(0,4)', 'L1': 'V1.p-(3,V1.p)', 'L2': 'L1.n-(L1.n,2)',
        'C1': 'L2.n-(L2.n,4)', 'RL': '(5,0)-(5,4)', 'W1': 'L1.n-RL.p',
        'W2': 'V1.n-RL.n',
    }
    return Diagram(netlist, placement, title="coils at right angles",
                   labels={'V1': 'left'},
                   annotations=[Coupling('M1', dots=('p', 'p'))])


def switched() -> Diagram:
    """A flyback: a two-way switch charges the primary, or lets it go."""
    netlist = [('V', 'V1', ('in', '0'), r'V_{in}'),
               ('switch', 'S1', ('a', 'in', 'f'), r'S_1'),
               ('R', 'R1', ('f', '0'), r'R_1'), ('L', 'L1', ('a', '0'), r'L_1'),
               ('L', 'L2', ('b', 'b0'), r'L_2'), ('C', 'C1', ('b', 'b0'), r'C'),
               ('R', 'RL', ('b', 'b0'), r'R_L'), ('K', 'M1', ('L1', 'L2'), r'M')]
    placement = {
        'V1': '(0,S1.a)-(0,3.5)',
        'S1': Switch(at='(2.6,0)', facing='left', p='L1.p', a='V1.p',
                     b='R1.p'),
        'R1': '(1.6,1.5)-(1.6,3.5)', 'L1': '(4.2,S1.p)-(4.2,3.5)',
        'W1': 'V1.n-L1.n', 'L2': '(5.2,L1.p)-(5.2,L1.n)',
        'C1': '(7,L2.p)-(7,L2.n)', 'RL': '(8.8,L2.p)-(8.8,L2.n)',
        'W2': 'L2.p-RL.p', 'W3': 'L2.n-RL.n',
    }
    return Diagram(netlist, placement, title="a switched primary",
                   labels={'V1': 'left'},
                   annotations=[Coupling('M1', dots=('p', 'n'))])


def pair_captions() -> Diagram:
    """Two versions of one circuit in a figure, told apart by their dots."""
    netlist, placement, sides, notes = [], {}, {}, []
    for i, (tag, dots, sign) in enumerate((('a', ('p', 'p'), '+'),
                                           ('b', ('p', 'n'), '-'))):
        x = 7.0 * i
        a, b = f'{tag}1', f'{tag}2'
        netlist += [('I', f'I{a}', (f'n{a}', f'g{a}'), r'i_1'),
                    ('L', f'L{a}', (f'n{a}', f'g{a}'), r'L_1'),
                    ('L', f'L{b}', (f'n{b}', f'g{b}'), r'L_2'),
                    ('port', f'P{b}', (f'n{b}', f'g{b}'), None),
                    ('K', f'M{tag}', (f'L{a}', f'L{b}'), 'M')]
        placement |= {
            f'I{a}': f'({x},0)-({x},2.5)', f'L{a}': f'({x + 1.8},0)-({x + 1.8},2.5)',
            f'W{a}': f'I{a}.p-L{a}.p', f'V{a}': f'I{a}.n-L{a}.n',
            f'L{b}': f'({x + 2.8},0)-({x + 2.8},2.5)',
            f'P{b}': f'({x + 4.4},0)-({x + 4.4},2.5)',
            f'W{b}': f'L{b}.p-P{b}.p', f'V{b}': f'L{b}.n-P{b}.n'}
        sides |= {f'I{a}': 'left'}
        notes += [Coupling(f'M{tag}', dots=dots),
                  Voltage(f'P{b}', r'v_2', side='right', span='ends'),
                  Note((x + 2.2, 3.1), rf'v_2 = {sign}M\,di_1/dt')]
    return Diagram(netlist, placement, title="what the dots decide",
                   labels=sides, annotations=notes)


def scaled() -> Diagram:
    return _transformer(('p', 'p'), "component_scale = 1.3", component_scale=1.3)


def auto_two_circuits() -> Diagram:
    """No placement: two separate circuits, coupled."""
    netlist = [('V', 'V1', ('s', '0a'), r'V_s'), ('R', 'R1', ('s', 'a'), r'R_1'),
               ('L', 'L1', ('a', '0a'), r'L_1'), ('L', 'L2', ('b', '0b'), r'L_2'),
               ('R', 'RL', ('b', '0b'), r'R_L'), ('K', 'M1', ('L1', 'L2'), r'M')]
    return Diagram(netlist, title="worked out: two circuits",
                   annotations=[Coupling('M1', dots=('p', 'p'))])


def auto_one_circuit() -> Diagram:
    """No placement: both coils in one circuit."""
    netlist = [('V', 'V1', ('s', '0'), r'V_s'), ('L', 'L1', ('s', 'm'), r'L_1'),
               ('C', 'C1', ('m', '0'), r'C'), ('L', 'L2', ('m', 'o'), r'L_2'),
               ('R', 'RL', ('o', '0'), r'R_L'), ('gnd', 'G1', ('0',), None),
               ('K', 'M1', ('L1', 'L2'), r'M')]
    return Diagram(netlist, title="worked out: one circuit",
                   annotations=[Coupling('M1', dots=('p', 'n'))])


#: Each figure, and the line written under it.
def _ohm(value: str) -> str:
    return rf'{value}\,\Omega'


def transformer() -> Diagram:
    """An ideal transformer between a source and a load."""
    netlist = [
        ('V', 'V1', ('a', '0'), r'24\angle 0^\circ\,\mathrm{V}'),
        ('R', 'R1', ('a', 'b'), _ohm('3')), ('Cpol', 'C1', ('b', 'c'), _ohm('-j2')),
        ('L', 'L1', ('c', '0'), None), ('L', 'L2', ('d', 'e'), None),
        ('square', 'Z1', ('d', 'e'), r'\mathbf{Z}_L'),
        ('T', 'T1', ('L1', 'L2'), '1{:}2')]
    placement = {
        'V1': '(0,0)-(0,3)', 'R1': '(0,0)-(2.2,0)', 'C1': '(2.2,0)-(4.4,0)',
        'W1': '(4.4,0)-(5,0)', 'L1': '(5,0)-(5,3)', 'W2': '(0,3)-(5,3)',
        'L2': '(5.86,0)-(5.86,3)', 'W3': '(5.86,0)-(8.9,0)',
        'Z1': '(8.9,0)-(8.9,3)', 'W4': '(5.86,3)-(8.9,3)'}
    return Diagram(netlist, placement, labels={'V1': 'left'}, annotations=[
        Coupling('T1', dots=('p', 'p')),
        Current('W1', r'\mathbf{I}_1', side='above'),
        Current('W3', r'\mathbf{I}_2', side='above'),
        Voltage('L1', r'\mathbf{V}_1', side='left'),
        Voltage('L2', r'\mathbf{V}_2', side='right')])


def auto_transformer() -> Diagram:
    """The same kind of link in a circuit two levels tall, laid out: the second
    circuit is set level with the winding that feeds it."""
    netlist = [
        ('V', 'V1', ('a', '0'), r'32\angle 0^\circ\,\mathrm{V}'),
        ('R', 'R1', ('t', 'a'), _ohm('1.6')), ('Cpol', 'C1', ('t', 'u'), _ohm('-j1.2')),
        ('L', 'L1', ('u', 'm'), None), ('R', 'R2', ('a', 'm'), _ohm('2')),
        ('R', 'R3', ('m', 'k'), _ohm('2')), ('Cpol', 'C2', ('0', 'k'), _ohm('-j2')),
        ('L', 'L2', ('p', 'q'), None), ('Cpol', 'C3', ('p', 'o'), _ohm('-j16')),
        ('R', 'R4', ('o', 'g'), _ohm('10')), ('R', 'R5', ('q', 'g'), _ohm('6')),
        ('port', 'P1', ('o', 'g'), r'\mathbf{V}_o'),
        ('T', 'T1', ('L1', 'L2'), '1{:}2')]
    return Diagram(netlist, annotations=[Coupling('T1', dots=('p', 'n'))])


def by_hand() -> Diagram:
    """The mark, its label, and the word at a core, each given by hand."""
    netlist = [('V', 'V1', ('s', 'a0'), r'V_s'), ('L', 'L1', ('s', 'a0'), r'L_1'),
               ('L', 'L2', ('b', 'b0'), r'L_2'), ('L', 'L3', ('b', 'b0'), None),
               ('L', 'L4', ('c', 'c0'), None), ('R', 'RL', ('c', 'c0'), r'R_L'),
               ('K', 'M1', ('L1', 'L2'), r'M'), ('T', 'T1', ('L3', 'L4'), r'1{:}n')]
    placement = {
        'V1': '(0,0)-(0,3)', 'L1': '(3,0)-(3,3)', 'L2': '(4,0)-(4,3)',
        'L3': '(7,0)-(7,3)', 'L4': '(8,0)-(8,3)', 'RL': '(11,0)-(11,3)'}
    return Diagram(netlist, placement, title="marks set by hand",
                   labels={'V1': 'left'},
                   annotations=[Coupling('M1', r'k = 0.9', mark='arrows'),
                                Coupling('T1', word=r'\mathrm{Iron}')])


FIGURES = {
    "no-dots": (no_dots, "a K row and nothing else"),
    "dots-same": (dots_same, "dots=('p', 'p')"),
    "dots-opposite": (dots_opposite, "dots=('p', 'n')"),
    "what-dots-decide": (pair_captions, "the same circuit with either sign of M"),
    "phasor": (phasor, "impedances, and a current in each mesh"),
    "grounded": (grounded, "each winding on its own ground symbol"),
    "series-aiding": (series_aiding, "one loop, dots the same way round"),
    "series-opposing": (series_opposing, "one loop, dots facing"),
    "parallel": (parallel, "both coils across the same nodes"),
    "shared-branch": (shared_branch, "two meshes with a capacitor between"),
    "autotransformer": (autotransformer, "one tapped winding"),
    "centre-tap": (centre_tap, "one primary, two secondaries"),
    "three-coils": (three_coils, "every pair coupled"),
    "cascade": (cascade, "two transformers in a row"),
    "resonant-link": (resonant_link, "coils far apart: arrows, not an arc"),
    "stacked": (stacked, "flat coils, one above the other"),
    "right-angle": (square, "one coil flat, one upright"),
    "switched": (switched, "with a two-way switch"),
    "scaled": (scaled, "component_scale=1.3"),
    "auto-two-circuits": (auto_two_circuits, "from the netlist alone"),
    "auto-one-circuit": (auto_one_circuit, "from the netlist alone"),
    "transformer": (transformer, "a T row: an ideal transformer"),
    "auto-transformer": (auto_transformer, "from the netlist alone"),
    "by-hand": (by_hand, "mark='arrows' with a label of its own, and word="),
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
