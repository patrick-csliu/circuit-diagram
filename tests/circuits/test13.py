"""circuit_img_test/test13.jpg -- a four-branch ladder with a dependent source.

Reproduces the reference figure as netlist plus placement, and cross-checks the
two. Run it directly::

The figure, left to right:

    * a 2 mA current source alone on the left branch
    * a dependent voltage source 2*Vx over a 1k resistor carrying Vx
    * a 1k resistor carrying Vo over a 2 mA source, with the ground reference
    * a 1k resistor over a 4 V source on the right branch
    * a 1k resistor bridging the two middle branches

Rendering does not exist yet, so this exercises the model, the placement, and
the netlist/drawing cross-check. See docs/input.md.
"""


from circuit_diagram import Voltage

# --- topology --------------------------------------------------------------
#
# Four nets carry current, plus the internal node between the right branch's
# resistor and its source:
#
#   top   the upper rail, spanning all four branches
#   m1    dependent source bottom / Vx resistor top / bridge left
#   m2    Vo resistor bottom / bridge right / right 2 mA source top
#   r     between the right 1k and the 4 V source (a plain series junction)
#   gnd   the lower rail, and the ground reference
#
# A dependent source's controlling variable is carried in its label only; the
# model does not relate 2*Vx back to the resistor Vx appears across, because
# nothing in the drawing depends on that relationship.

# Units are set roman with \mathrm; only variables stay italic. That is what the
# book does -- 'k\Omega' and 'mA' upright, the V of 2V_x sloped -- and it is the
# standard convention, so it is worth writing out rather than leaving to the
# default.
OHM = r'1\,\mathrm{k\Omega}'
MA = r'2\,\mathrm{mA}'

netlist = [
    ('I', 'I1', ('top', 'gnd'), MA),                # left branch, arrow up

    ('v', 'E1', ('top', 'm1'),  r'2V_x'),           # dependent source, + at top
    ('R', 'R1', ('m1', 'gnd'),  OHM),               # carries Vx

    ('R', 'R2', ('top', 'm2'),  OHM),               # carries Vo
    ('I', 'I2', ('m2', 'gnd'),  MA),                # arrow up

    ('R', 'R3', ('m1', 'm2'),   OHM),               # the bridge

    ('R', 'R4', ('top', 'r'),   OHM),
    ('V', 'V1', ('r', 'gnd'),   r'4\,\mathrm{V}'),  # + at top

    ('gnd', 'G1', ('gnd',), None),
]

# --- geometry --------------------------------------------------------------
#
# Branches at x = 0, 3, 6, 9; rails at y = 0 and y = 6; the bridge at y = 3.
# y grows downward, so each component's p pin -- its + terminal -- is the upper
# endpoint. The rails are single wires: a branch top landing on a rail's
# interior is a T-junction and connects, so they need no splitting.

placement = {
    'I1': '(0,0)-(0,6)',        # spans the whole left branch; leads absorb slack

    'E1': '(3,0)-(3,3)',
    'R1': '(3,3)-(3,6)',

    'R2': '(6,0)-(6,3)',
    'I2': '(6,3)-(6,6)',

    'R3': '(3,3)-(6,3)',

    'R4': '(9,0)-(9,3)',
    'V1': '(9,3)-(9,6)',

    'G1': '(6,6)-(6,6.8)',      # stub below the rail, pointing down

    'W_top': '(0,0)-(9,0)',
    'W_bot': '(0,6)-(9,6)',
}

# Where each label sits. The default is beside a vertical component and above a
# horizontal one; these are the places the book puts them instead.
label_sides = {
    'I1': 'left',       # '2 mA' outside the left branch
    'E1': 'right',      # '2Vx' clear of the diamond
    'R1': 'right',      # '1 kOhm', with Vx annotated on the other side
    'R2': 'left',       # '1 kOhm', with Vo on the other side
    'I2': 'right',
    'R3': 'below',      # the bridge, label underneath
    'R4': 'right',
    'V1': 'right',
}

# Voltages across the two labelled resistors, each with its + and - marks. The
# '+' goes at the component's first pin, so these cannot contradict the netlist:
# R1 runs m1 -> gnd, so + is at the top, which is what the book shows.
annotations = [
    Voltage('R1', 'V_x', side='left'),
    Voltage('R2', 'V_o', side='right'),
]
