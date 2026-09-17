"""Exercise every component type in one network, series and shunt.

Each stage k hangs one component from node k down to the ground rail (shunt) and
runs another from node k to node k+1 along the top rail (series), so every type
is drawn in both orientations. The last node is left open.

Excluded: ``opamp``, which has more than two terminals and so does not fit a
ladder stage, and ``port``, which is an open circuit and would leave the rung it
sits on disconnected.
"""


#: One stage per type, in the order they appear along the ladder.
TYPES = ['V', 'I', 'R', 'L', 'C', 'Cpol', 'v', 'i', 'square', 'xbox', 'amp', 'switch']

#: Grid: node k sits at x = PITCH*(k-1) on the top rail; ground rail at y = DROP.
PITCH = 3
DROP = 3

netlist = []
placement = {}

for k, kind in enumerate(TYPES, start=1):
    x = PITCH * (k - 1)
    shunt, series = f"{kind}_sh{k}", f"{kind}_se{k}"

    # Shunt: node k down to the ground rail. Series: node k to node k+1.
    netlist.append((kind, shunt, (k, 0), None))
    netlist.append((kind, series, (k, k + 1), None))

    placement[shunt] = f"({x},0)-({x},{DROP})"
    placement[series] = f"({x},0)-({x + PITCH},0)"

last = len(TYPES) + 1
end_x = PITCH * (last - 1)

# The two inductors of the L stage are magnetically coupled. K names components
# rather than nets and has no placement of its own.
netlist.append(('K', 'M1', ('L_sh4', 'L_se4'), 'M'))

# Ground reference, and the rail every shunt returns to.
netlist.append(('gnd', 'G1', (0,), None))
placement['G1'] = f"(0,{DROP})-(0,{DROP + 0.8})"
placement['W_gnd'] = f"(0,{DROP})-({PITCH * (len(TYPES) - 1)},{DROP})"

# Open circuit at the end: a stub off the last node, terminating in nothing.
placement['W_open'] = f"({end_x},0)-({end_x + 1.5},0)"
