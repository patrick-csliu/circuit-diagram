"""Generate textbook-style circuit diagrams as SVG.

A circuit is described in up to three layers:

1. a **netlist** -- required, and authoritative for topology, names and labels
2. **placement** -- optional, and authoritative for geometry when given
3. **annotations** -- optional, anchored to component names

Because topology is stated rather than inferred, the drawing can be
cross-checked against the circuit: a missing wire or a component placed
end-for-end is caught, not silently drawn.

Start here::

    from circuit_diagram import draw

    draw(netlist, placement, "figure.svg", title="Figure 1")

Everything a caller needs is importable from this package directly -- see
``__all__`` below. The modules are its inside and may change. The art (palette,
proportions, joints, corner rounding) is fixed in code and is never a
parameter; see docs/art.md. README.md is the introduction; docs/index.md is
the front page of the documentation, and docs/api.md the full API reference.
"""
__version__ = "0.2.0"

from .annotate import AnnotationError, Coupling, Current, Mesh, Note, Voltage
from .at import At
from .autoplace import LayoutError
from .box import Box
from .diagram import Diagram, draw
from .model import NetlistError
from .opamp import OpAmp
from .part import Part, PartError
from .place import PlacementError
from .schematic import SchematicError, draw_schematic, load_schematic
from .series import save_series
from . import sketch
from .switch import Switch
from .text import Label, LabelError, LabelWarning, TextStyle
from .topology import PlanarityError, TopologyError
from .validate import ValidationError
from .wires import RoutingError

__all__ = [
    # figures
    "draw", "Diagram", "save_series", "draw_schematic", "load_schematic",
    # marks and labels
    "Voltage", "Current", "Mesh", "Note", "Coupling", "Label", "TextStyle",
    # parts that need more than a line in the placement
    "OpAmp", "Switch", "At", "Box",
    # component types of your own
    "Part",
    # what can go wrong
    "NetlistError", "PlacementError", "ValidationError", "SchematicError",
    "TopologyError", "PlanarityError", "LayoutError", "RoutingError",
    "PartError", "LabelError", "AnnotationError", "LabelWarning",
]

#: What was public in 0.1.0 and is not any more, and what to use for it.
_MOVED = {
    "parse_netlist": "Diagram(netlist).circuit",
    "parse_placement": "Diagram(netlist, placement).placements",
    "problems": "figure.problems()",
    "check": "figure.check()",
    "Issue": "figure.problems(), which lists them",
    "sketch": "figure.sketch(), or figure.sketch('sketch.svg') for a file",
    "write_sketch": "figure.sketch('sketch.svg')",
    "save_schematic": "draw(netlist, schematic_path='fig.json'), or "
                      "figure.save_schematic('fig.json')",
    "Circuit": "figure.circuit",
    "Component": "figure.circuit['R1']",
    "Net": "figure.circuit.nets['a']",
    "Placement": "figure.placements['R1']",
    "Point": "figure.placements['R1'].start",
    "Drawing": "figure.build()",
    "COMPONENT_TYPES": "the table in docs/components.md; the types of one "
                       "figure are on its components, "
                       "figure.circuit['R1'].type",
}

# A module of that name is in the package too, and would be found instead.
del sketch


def __getattr__(name):
    if name in _MOVED:
        raise ImportError(f"circuit_diagram.{name} is no longer public; "
                          f"use {_MOVED[name]}")
    raise AttributeError(f"module 'circuit_diagram' has no attribute {name!r}")


def __dir__():
    return [*__all__, "__version__"]
