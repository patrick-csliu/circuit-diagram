"""JPA lumped model: external Z_0, coupling C_c, and the tank (L_J, C_J, C_s
in parallel). L_J is xbox, matching jpa.py -- the junction is a nonlinear
inductor, not a plain coil.
"""


netlist = [
    ('port', 'P1',  ('1', '0'), 'P'),
    ('R',    'Z0', ('1', '0'), 'Z_0'),
    ('C',    'Cc', ('1', '2'), 'C_c'),
    ('xbox', 'Lj', ('2', '0'), r'L_J(\varphi)'),
    ('C',    'Csig', ('2', '0'), r'C_\Sigma'),
]

# Branches at x = 0, 3, 6, 9; top rail y = 0, ground rail y = 3. Cc is the only
# series element -- everything past it (Lj, Cj, Cs) shares net '2' over plain
# wire, same as the "JPA Core" being one tank node in the ASCII.
placement = {
    'P1': '(0,0)-(0,3)',
    'W_in': '(0,0)-(3,0)',
    'Z0': '(3,0)-(3,3)',
    'Cc': '(3,0)-(6,0)',
    'Lj': '(6,0)-(6,3)',
    'Csig': '(9,0)-(9,3)',
    'W1': '(6,0)-(9,0)',
    'Wgnd': '(0,3)-(9,3)',
}
