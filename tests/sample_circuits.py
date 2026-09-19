"""The circuits the unit tests run the whole pipeline over.

The unit tests mostly exercise one function on a two-line netlist. These are
the real circuits they also need -- where auto-placement, wire completion,
topology and rendering all meet -- and each is here because it is hard in its
own way:

``test13``            a bridge: the middle branches are joined, so the network
                      is not series-parallel, and six branches meet at dots
``test30``            one loop of degree-2 nets: corners and no dots at all
``jpa``               a port, a series capacitor and a junction ``xbox``
``jpa_lumped``,       the same amplifier modelled three ways, each a different
``jpa_equivalent``,   mix of series and shunt parts
``jpa_two_junction``
``ladder``            every two-terminal type, shunt and series, plus a coupling
``auto_ladder``       a five-stage LC ladder given as a netlist alone
``auto_bridge``,      ``test13`` and ``jpa`` given as netlists alone
``auto_jpa``

Each is a namespace with the attributes a test reads: ``netlist`` always,
``placement`` when it has one, and ``label_sides`` / ``annotations`` / the
ladder's ``TYPES`` and ``DROP`` where they matter. ``get(name)`` returns one by
name, for tests parametrised over several.
"""
from types import SimpleNamespace

from circuit_diagram import Voltage

# --- test13: a four-branch ladder with a dependent source and a bridge ------
#
# Branches at x = 0, 3, 6, 9; rails at y = 0 and 6; the bridge R3 at y = 3.
# The rails are single wires, so each branch top is a T-junction.

OHM = r'1\,\mathrm{k\Omega}'
MA = r'2\,\mathrm{mA}'

test13 = SimpleNamespace(
    netlist=[
        ('I', 'I1', ('top', 'gnd'), MA),
        ('v', 'E1', ('top', 'm1'), r'2V_x'),
        ('R', 'R1', ('m1', 'gnd'), OHM),
        ('R', 'R2', ('top', 'm2'), OHM),
        ('I', 'I2', ('m2', 'gnd'), MA),
        ('R', 'R3', ('m1', 'm2'), OHM),                 # the bridge
        ('R', 'R4', ('top', 'r'), OHM),
        ('V', 'V1', ('r', 'gnd'), r'4\,\mathrm{V}'),
        ('gnd', 'G1', ('gnd',), None),
    ],
    placement={
        'I1': '(0,0)-(0,6)', 'E1': '(3,0)-(3,3)', 'R1': '(3,3)-(3,6)',
        'R2': '(6,0)-(6,3)', 'I2': '(6,3)-(6,6)', 'R3': '(3,3)-(6,3)',
        'R4': '(9,0)-(9,3)', 'V1': '(9,3)-(9,6)',
        'G1': '(6,6)-(6,6.8)',
        'W_top': '(0,0)-(9,0)', 'W_bot': '(0,6)-(9,6)',
    },
    label_sides={'I1': 'left', 'E1': 'right', 'R1': 'right', 'R2': 'left',
                 'I2': 'right', 'R3': 'below', 'R4': 'right', 'V1': 'right'},
    annotations=[Voltage('R1', 'V_x', side='left'),
                 Voltage('R2', 'V_o', side='right')],
)

# --- test30: one RLC loop -----------------------------------------------------
#
# Every net joins exactly two parts, so there is no junction dot; nets c and d
# each turn a corner, which takes two wires.

test30 = SimpleNamespace(
    netlist=[
        ('V', 'V1', ('a', 'd'), 'v_S(t)'),
        ('R', 'R1', ('a', 'b'), 'R'),
        ('C', 'C1', ('b', 'c'), 'C'),
        ('L', 'L1', ('c', 'd'), 'L'),
    ],
    placement={
        'V1': '(0,0)-(0,3)', 'R1': '(2,0)-(3,0)', 'C1': '(5,0)-(6,0)',
        'L1': '(8,1)-(8,2)',
        'Wa': '(0,0)-(2,0)', 'Wb': '(3,0)-(5,0)',
        'Wc1': '(6,0)-(8,0)', 'Wc2': '(8,0)-(8,1)',
        'Wd1': '(8,2)-(8,3)', 'Wd2': '(8,3)-(0,3)',
    },
)

# --- jpa: a Josephson parametric amplifier, lumped ----------------------------
#
# Converted from a circuit-solver netlist: node 0 ground, 1 the port node, 2
# the junction node. The junction's inductance is drawn as an ``xbox``.

jpa = SimpleNamespace(
    netlist=[
        ('port', 'P1', ('1', '0'), 'P'),
        ('R', 'R1', ('1', '0'), 'R'),
        ('C', 'C1', ('1', '2'), 'C_c'),
        ('xbox', 'Lj1', ('2', '0'), 'L_j'),
        ('C', 'C2', ('2', '0'), 'C_j'),
    ],
    placement={
        'P1': '(0,0)-(0,3)', 'W_in': '(0,0)-(3,0)', 'R1': '(3,0)-(3,3)',
        'C1': '(3,0)-(6,0)', 'Lj1': '(6,0)-(6,3)', 'W_2': '(6,0)-(9,0)',
        'C2': '(9,0)-(9,3)', 'W_gnd': '(0,3)-(9,3)',
    },
    label_sides={'P1': 'left', 'R1': 'left', 'C1': 'above', 'Lj1': 'left',
                 'C2': 'right'},
)

# --- the same amplifier, modelled three more ways -----------------------------

jpa_lumped = SimpleNamespace(
    netlist=[
        ('port', 'P1', ('1', '0'), 'P'),
        ('R', 'Z0', ('1', '0'), 'Z_0'),
        ('C', 'Cc', ('1', '2'), 'C_c'),
        ('xbox', 'Lj', ('2', '0'), r'L_J(\varphi)'),
        ('C', 'Csig', ('2', '0'), r'C_\Sigma'),
    ],
    placement={
        'P1': '(0,0)-(0,3)', 'W_in': '(0,0)-(3,0)', 'Z0': '(3,0)-(3,3)',
        'Cc': '(3,0)-(6,0)', 'Lj': '(6,0)-(6,3)', 'Csig': '(9,0)-(9,3)',
        'W1': '(6,0)-(9,0)', 'Wgnd': '(0,3)-(9,3)',
    },
)

# Everything in parallel on one node: the external loading and the tank reduced
# to a single RLC.
jpa_equivalent = SimpleNamespace(
    netlist=[
        ('port', 'P1', ('1', '0'), 'P'),
        ('R', 'Rext', ('1', '0'), r'R_{ext}'),
        ('xbox', 'Lj', ('1', '0'), 'L_J'),
        ('C', 'Csig', ('1', '0'), r'C_\Sigma'),
    ],
    placement={
        'P1': '(0,0)-(0,3)', 'Rext': '(3,0)-(3,3)', 'Lj': '(6,0)-(6,3)',
        'Csig': '(9,0)-(9,3)', 'Wtop': '(0,0)-(9,0)', 'Wgnd': '(0,3)-(9,3)',
    },
)

# Two junctions, joined through a linear inductor: C1 and L1 are the series
# parts, everything else shunts to ground.
jpa_two_junction = SimpleNamespace(
    netlist=[
        ('port', 'P1', ('1', '0'), 'P'),
        ('R', 'R1', ('1', '0'), 'R'),
        ('C', 'C1', ('1', '2'), 'C_c'),
        ('xbox', 'Lj1', ('2', '0'), 'L_J'),
        ('C', 'C2', ('2', '0'), 'C_p'),
        ('L', 'L1', ('2', '3'), r'L_\ell'),
        ('xbox', 'Lj2', ('3', '0'), 'L_J'),
    ],
    placement={
        'P1': '(0,0)-(0,3)', 'W_in': '(0,0)-(3,0)', 'R1': '(3,0)-(3,3)',
        'C1': '(3,0)-(6,0)', 'C2': '(6,0)-(6,3)', 'W2': '(6,0)-(9,0)',
        'Lj1': '(9,0)-(9,3)', 'L1': '(9,0)-(12,0)', 'Lj2': '(12,0)-(12,3)',
        'Wgnd': '(0,3)-(12,3)',
    },
)


# --- ladder: every two-terminal type, shunt and series -------------------------
#
# Stage k hangs one part from node k to the ground rail and runs another from
# node k to node k+1, so every type is drawn at 90 and at 0 degrees. The L
# stage's two inductors are coupled by a K, which has no placement. The last
# node is left open on a stub.

def _ladder() -> SimpleNamespace:
    types = ['V', 'I', 'R', 'L', 'C', 'Cpol', 'v', 'i', 'square', 'xbox',
             'amp', 'switch']
    pitch, drop = 3, 3
    netlist, placement = [], {}
    for k, kind in enumerate(types, start=1):
        x = pitch * (k - 1)
        shunt, series = f"{kind}_sh{k}", f"{kind}_se{k}"
        netlist.append((kind, shunt, (k, 0), None))
        netlist.append((kind, series, (k, k + 1), None))
        placement[shunt] = f"({x},0)-({x},{drop})"
        placement[series] = f"({x},0)-({x + pitch},0)"
    end_x = pitch * len(types)
    netlist.append(('K', 'M1', ('L_sh4', 'L_se4'), 'M'))
    netlist.append(('gnd', 'G1', (0,), None))
    placement['G1'] = f"(0,{drop})-(0,{drop + 0.8})"
    placement['W_gnd'] = f"(0,{drop})-({pitch * (len(types) - 1)},{drop})"
    placement['W_open'] = f"({end_x},0)-({end_x + 1.5},0)"
    return SimpleNamespace(netlist=netlist, placement=placement,
                           TYPES=types, DROP=drop)


ladder = _ladder()


# --- netlists alone, for automatic placement -----------------------------------

def _auto_ladder(stages: int = 5) -> SimpleNamespace:
    """Series inductors, shunt capacitors, a resistor at each end."""
    netlist = [('R', 'Rs', ('in', '1'), r'R_s')]
    netlist += [('L', f'L{k}', (str(k), str(k + 1)), f'L_{k}')
                for k in range(1, stages)]
    netlist += [('C', f'C{k}', (str(k), '0'), f'C_{k}')
                for k in range(1, stages + 1)]
    netlist += [('V', 'V1', ('in', '0'), r'V_\mathrm{in}'),
                ('R', 'RL', (str(stages), '0'), r'R_L'),
                ('gnd', 'G1', ('0',), None)]
    return SimpleNamespace(netlist=netlist)


auto_ladder = _auto_ladder()
auto_bridge = SimpleNamespace(netlist=test13.netlist)
auto_jpa = SimpleNamespace(netlist=jpa.netlist)


def get(name: str) -> SimpleNamespace:
    """A circuit by name, for a test parametrised over several."""
    try:
        return globals()[name]
    except KeyError:
        raise KeyError(f"no sample circuit {name!r}") from None
