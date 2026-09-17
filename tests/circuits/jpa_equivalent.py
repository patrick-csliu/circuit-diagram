"""JPA single-mode equivalent: R_ext, C_p, L_J, and C_Sigma (= C_J + C_s) all
in parallel on one node -- the "Equivalent" reduction of jpa_lumped.py's
external loading and tank into a single RLC. Grounds are one shared bus, not
one symbol per branch.
"""


netlist = [
    ('port', 'P1',  ('1', '0'), 'P'),
    ('R',    'Rext', ('1', '0'), r'R_{ext}'),
    ('xbox', 'Lj',   ('1', '0'), 'L_J'),
    ('C',    'Csig', ('1', '0'), r'C_\Sigma'),
]

# All four branches shunt the same node '1' -- a single wire per rail is enough.
placement = {
    'P1':   '(0,0)-(0,3)',
    'Rext': '(3,0)-(3,3)',
    'Lj':   '(6,0)-(6,3)',
    'Csig': '(9,0)-(9,3)',
    'Wtop': '(0,0)-(9,0)',
    'Wgnd': '(0,3)-(9,3)',
}
