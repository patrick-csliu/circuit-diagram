"""The JPA circuit with **no placement**: the geometry is worked out.

The same netlist as ``jpa.py``, which spells its placement out by hand. Here
only the topology is given and :mod:`circuit_diagram.autoplace` decides the
rest -- planarity first, then rails and branches.
"""


netlist = [
    ('port', 'P1',  ('1', '0'), 'P'),
    ('R',    'R1',  ('1', '0'), 'R'),
    ('C',    'C1',  ('1', '2'), 'C_c'),
    ('xbox', 'Lj1', ('2', '0'), 'L_j'),
    ('C',    'C2',  ('2', '0'), 'C_j'),
]
