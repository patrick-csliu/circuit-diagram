"""circuit_img_test/test30.jpg -- a series RLC loop.

A source, a resistor, a capacitor and an inductor around one loop. Every net is
degree 2, so the figure carries no junction dots at all -- a useful contrast
with tests/circuits/test13.py, where six branches meet and six dots are drawn.
"""


# --- topology --------------------------------------------------------------
#
# One loop, so four nets, each joining exactly two components:
#
#   a  source top    -> resistor
#   b  resistor      -> capacitor
#   c  capacitor     -> inductor   (around the top-right corner)
#   d  inductor      -> source bottom

netlist = [
    ('V', 'V1', ('a', 'd'), 'v_S(t)'),
    ('R', 'R1', ('a', 'b'), 'R'),
    ('C', 'C1', ('b', 'c'), 'C'),
    ('L', 'L1', ('c', 'd'), 'L'),
]

# --- geometry --------------------------------------------------------------
#
# A 8 x 3 loop. y grows downward, so each component's p pin is its upper or
# leftward end. Net 'c' turns a corner, which takes two wires; net 'd' likewise.

placement = {
    'V1': '(0,0)-(0,3)',        # left side, + at top
    'R1': '(2,0)-(3,0)',        # along the top
    'C1': '(5,0)-(6,0)',
    'L1': '(8,1)-(8,2)',        # down the right side

    'Wa':  '(0,0)-(2,0)',
    'Wb':  '(3,0)-(5,0)',
    'Wc1': '(6,0)-(8,0)',       # net 'c' turns the top-right corner
    'Wc2': '(8,0)-(8,1)',
    'Wd1': '(8,2)-(8,3)',       # net 'd' turns the bottom-right corner
    'Wd2': '(8,3)-(0,3)',
}
