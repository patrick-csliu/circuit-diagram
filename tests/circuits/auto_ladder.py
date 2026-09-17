"""A five-stage LC ladder with **no placement** -- a case that could not be
drawn at all before.

``ladder.py`` spells out where every component goes. Here only the topology is
given and the geometry is worked out -- a circuit the old rails-and-branches
solver refused outright, because a ladder is a long series chain and its
contraction heuristic could not resolve the ordering.

It comes out **flat**: the series parts lie along one row with the shunts
hanging off it, which is the shape ``ladder.svg`` draws by hand. A visibility
representation gives every net its own row and so would climb a staircase; the
engine contracts a path into a single row first and expands it afterwards,
which is what lets a component be drawn horizontally at all.
"""


STAGES = 5

# Series inductors along the signal path, shunt capacitors down to ground, and
# a resistive termination at each end.
netlist = [('R', 'Rs', ('in', '1'), r'R_s')]
netlist += [('L', f'L{k}', (str(k), str(k + 1)), f'L_{k}')
            for k in range(1, STAGES)]
netlist += [('C', f'C{k}', (str(k), '0'), f'C_{k}')
            for k in range(1, STAGES + 1)]
netlist += [
    ('V',   'V1', ('in', '0'), r'V_\mathrm{in}'),
    ('R',   'RL', (str(STAGES), '0'), r'R_L'),
    ('gnd', 'G1', ('0',), None),
]
