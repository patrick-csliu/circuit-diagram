"""JPA two-junction variant: R1 loading and C1 coupling into a chain of Lj1
(node 2), L1 (linear inductor to node 3), and Lj2 (node 3), all shunting to
ground. Both Josephson elements are xbox, matching jpa_lumped.py; L1 is a plain
coil since it is not a junction.
"""


netlist = [
    ('port', 'P1',  ('1', '0'), 'P'),
    ('R',    'R1',  ('1', '0'), 'R'),
    ('C',    'C1',  ('1', '2'), 'C_c'),
    ('xbox', 'Lj1', ('2', '0'), 'L_J'),
    ('C',    'C2',  ('2', '0'), 'C_p'),
    ('L',    'L1',  ('2', '3'), r'L_\ell'),
    ('xbox', 'Lj2', ('3', '0'), 'L_J'),
]

# Branches at x = 0, 3, 6, 9, 12; top rail y = 0, ground rail y = 3. C1 and L1
# are the two series elements; everything else shunts to ground.
placement = {
    'P1':   '(0,0)-(0,3)',
    'W_in': '(0,0)-(3,0)',
    'R1':   '(3,0)-(3,3)',
    'C1':   '(3,0)-(6,0)',
    'C2':  '(6,0)-(6,3)',
    'W2':   '(6,0)-(9,0)',
    'Lj1':   '(9,0)-(9,3)',
    'L1':   '(9,0)-(12,0)',
    'Lj2':  '(12,0)-(12,3)',
    'Wgnd': '(0,3)-(12,3)',
}
