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

Everything a caller needs is importable from this package directly, whichever
module it happens to live in -- see ``__all__`` below. The art (palette,
proportions, joints, corner rounding) is fixed in code and is never a
parameter; see docs/art.md. README.md is the introduction; docs/index.md is
the front page of the documentation, and docs/api.md the full API reference.
"""
__version__ = "0.1.0"

from .components import TYPES as COMPONENT_TYPES
from .at import At
from .annotate import AnnotationError, Coupling, Current, Mesh, Note, Voltage
from .box import Box
from .opamp import OpAmp
from .part import Part, PartError
from .autoplace import LayoutError
from .diagram import Diagram, draw
from .layout import Drawing
from .model import Circuit, Component, Net, NetlistError, parse_netlist
from .place import Placement, PlacementError, Point, parse_placement
from .schematic import (SchematicError, draw_schematic, load_schematic,
                        save_schematic)
from .series import save_series
from .sketch import sketch, write_sketch
from .switch import Switch
from .text import Label, LabelError, LabelWarning, TextStyle
from .topology import PlanarityError, TopologyError
from .validate import Issue, ValidationError, check, problems
from .wires import RoutingError

__all__ = [
    # front door
    "draw", "Diagram", "save_series",
    # inputs
    "parse_netlist", "parse_placement",
    # annotations
    "Voltage", "Mesh", "Current", "Note", "Coupling",
    "OpAmp", "Switch",
    # component types of your own
    "Part", "At",
    # dressing and layout
    "TextStyle", "Label", "Box",
    # debugging a placement
    "sketch", "write_sketch",
    # schematics: a figure as a file
    "save_schematic", "load_schematic", "draw_schematic",
    # results worth inspecting
    "Circuit", "Component", "Net", "Placement", "Point", "Drawing", "Issue",
    # checking
    "problems", "check",
    # errors
    "NetlistError", "LabelError", "LabelWarning", "AnnotationError",
    "PlacementError", "ValidationError", "SchematicError",
    "TopologyError", "PlanarityError", "LayoutError", "RoutingError",
    "PartError",
    # reference
    "COMPONENT_TYPES",
]
