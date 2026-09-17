"""A bridge circuit with no placement -- the case a simple method cannot do.

This is ``test13.py``'s netlist. Its ``R3`` bridges the two middle branches,
which makes the network **not series-parallel**: no amount of collapsing
series and parallel pairs reduces it. Laying it out needs a real planar
embedding, which is what ``topology.py`` provides.
"""


OHM = r'1\,\mathrm{k\Omega}'
MA = r'2\,\mathrm{mA}'

netlist = [
    ('I', 'I1', ('top', 'gnd'), MA),
    ('v', 'E1', ('top', 'm1'),  r'2V_x'),
    ('R', 'R1', ('m1', 'gnd'),  OHM),
    ('R', 'R2', ('top', 'm2'),  OHM),
    ('I', 'I2', ('m2', 'gnd'),  MA),
    ('R', 'R3', ('m1', 'm2'),   OHM),          # the bridge
    ('R', 'R4', ('top', 'r'),   OHM),
    ('V', 'V1', ('r', 'gnd'),   r'4\,\mathrm{V}'),
    ('gnd', 'G1', ('gnd',), None),
]
