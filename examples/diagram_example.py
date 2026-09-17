"""Draw a circuit with the `Diagram` class: check it first, then write it.

Writes into out/ in the current directory.
"""
from pathlib import Path

from circuit_diagram import Diagram, Voltage

netlist = [
    ('I',   'I1', ('top', 'gnd'), r'2\,\mathrm{mA}'),
    ('v',   'E1', ('top', 'm1'),  r'2V_x'),
    ('R',   'R1', ('m1', 'gnd'),  r'1\,\mathrm{k\Omega}'),
    ('R',   'R2', ('top', 'm2'),  r'1\,\mathrm{k\Omega}'),
    ('I',   'I2', ('m2', 'gnd'),  r'2\,\mathrm{mA}'),
    ('R',   'R3', ('m1', 'm2'),   r'1\,\mathrm{k\Omega}'),
    ('R',   'R4', ('top', 'r'),   r'1\,\mathrm{k\Omega}'),
    ('V',   'V1', ('r', 'gnd'),   r'4\,\mathrm{V}'),
    ('gnd', 'G1', ('gnd',),       None),
]

placement = {
    'I1': '(0,0)-(0,6)',
    'E1': '(3,0)-(3,3)', 'R1': '(3,3)-(3,6)',
    'R2': '(6,0)-(6,3)', 'I2': '(6,3)-(6,6)',
    'R3': '(3,3)-(6,3)',
    'R4': '(9,0)-(9,3)', 'V1': '(9,3)-(9,6)',
    'G1': '(6,6)-(6,6.8)',
    'W_top': '(0,0)-(9,0)',
    'W_bot': '(0,6)-(9,6)',
}

figure = Diagram(netlist, placement,
                 title="Dependent source circuit",
                 label_sides={'I1': 'left', 'R2': 'left', 'R3': 'below'},
                 annotations=[Voltage('R1', 'V_x', side='left'),
                              Voltage('R2', 'V_o', side='right')])

print(figure.problems())            # [] when the drawing matches the netlist
print(figure.circuit.nets)          # the parsed nets and what joins them

out = Path("out")
out.mkdir(exist_ok=True)

figure.save(out / "diagram.svg")                         # the circuit diagram
figure.sketch(out / "diagram_placement.svg")             # the placement diagram
figure.save_schematic(out / "diagram.schematic.json")    # circuit + geometry as JSON
