"""Draw a circuit with one call to `draw`.

Writes out/circuit.svg and out/circuit.schematic.json in the current directory.
"""
from pathlib import Path

from circuit_diagram import Voltage, draw

# (type, name, nodes, label) -- the first node is the + terminal.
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

# name -> "(x1,y1)-(x2,y2)"; y grows downward. Names not in the netlist are wires.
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

label_sides = {'I1': 'left', 'R2': 'left', 'R3': 'below'}

annotations = [
    Voltage('R1', 'V_x', side='left'),
    Voltage('R2', 'V_o', side='right'),
]

out = Path("out")
out.mkdir(exist_ok=True)

draw(netlist, placement,
     path=out / "circuit.svg",
     schematic_path=out / "circuit.schematic.json",
     title="Dependent source circuit",
     label_sides=label_sides,
     annotations=annotations)
