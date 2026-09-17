"""Josephson parametric amplifier: a lumped-element model.

Converted from a circuit-solver netlist:

    ("P1",  "1", "0", 1)      port
    ("R1",  "1", "0", R)      environment impedance, shunt
    ("C1",  "1", "2", Cc)     coupling capacitor, series
    ("Lj1", "2", "0", Lj)     Josephson inductance, shunt
    ("C2",  "2", "0", Cj)     junction capacitance, shunt

The conversion is almost one-to-one. Two things change:

* the solver's ``(name, node+, node-, value)`` becomes our uniform
  ``(type, name, nodes, label)``, with the *type* made explicit -- a solver
  infers it from the name prefix, which we do not
* the value becomes a LaTeX label, since this draws a figure rather than solving
  one. ``Lj1`` is drawn as ``xbox``, the crossed box used for a junction.
"""


# --- topology --------------------------------------------------------------
#
# Node 0 is ground, 1 the port node, 2 the junction node. The port is a genuine
# open circuit: two terminals with nothing between them.

netlist = [
    ('port', 'P1',  ('1', '0'), 'P'),
    ('R',    'R1',  ('1', '0'), 'R'),
    ('C',    'C1',  ('1', '2'), 'C_c'),
    ('xbox', 'Lj1', ('2', '0'), 'L_j'),
    ('C',    'C2',  ('2', '0'), 'C_j'),
]

# --- geometry --------------------------------------------------------------
#
# Port at the left, then the shunt R, the series coupling capacitor, and the
# junction's L and C in parallel to ground. y grows downward, so every shunt
# runs from the top rail down to the ground rail and its p pin is the upper end.

placement = {
    'P1':   '(0,0)-(0,3)',      # open terminals, top and bottom
    'W_in': '(0,0)-(3,0)',      # port to node 1

    'R1':   '(3,0)-(3,3)',
    'C1':   '(3,0)-(6,0)',      # series along the top rail

    'Lj1':  '(6,0)-(6,3)',
    'W_2':  '(6,0)-(9,0)',      # node 2 continues to the second shunt
    'C2':   '(9,0)-(9,3)',

    'W_gnd': '(0,3)-(9,3)',
}

label_sides = {
    'P1':  'left',
    'R1':  'left',
    'C1':  'above',
    'Lj1': 'left',
    'C2':  'right',
}
