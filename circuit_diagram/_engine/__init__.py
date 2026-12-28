"""
circuitdraw - random circuit topologies, drawn on a grid without crossings.

The model, in one sentence: a topology **node** is a connected region of grid
points, and a **component** is the single grid edge where two regions touch.
Everything in the package follows from that.

The pipeline, and the module that owns each step:

    topology.py     generate a random topology, save it, load it back
    planarity.py    refuse it if it cannot be drawn without crossings
    visibility.py   the construction: nodes become horizontal bars,
                    components become vertical segments - plus compaction,
                    the layout search, and the boundary constraints
    contracted.py   the pass that produces *horizontal* components, by
                    contracting paths before layout and expanding after
    chords.py       components inside one contracted row, arced over it
    orthogonal.py   the entry point that puts those together
    compact.py      a search that squeezes that drawing into a smaller grid
    octilinear.py   an optional refinement pass allowing 45 degree wires
    verify.py       an independent check that the drawing is what it claims
    svg.py          draw the result

Import what you need from here rather than from the modules; where a name
lives is an implementation detail and has already changed once.

    from circuitdraw import generate_topology, build_orthogonal_layout, render_svg
"""

from .compact import Ask, build_compact_layout
from .model import Blob, Grid, RoutedEdge, edge_key, simple_pairs
from .octilinear import build_octilinear_layout
from .orthogonal import build_orthogonal_layout, orthogonal_candidates
from .planarity import check_planar_topology, find_rail, rail_excess
from .svg import node_colors, render_comparison, render_svg
from .topology import (TOPOLOGY_FORMAT_VERSION, TopoEdge, generate_topology,
                       load_topology, save_topology)
from .verify import verify_drawing
from .visibility import (SEARCH_LEVELS, Constraints, LayoutError,
                         set_search_level)

__all__ = [
    "Ask", "Blob", "Constraints", "Grid", "LayoutError", "RoutedEdge",
    "SEARCH_LEVELS", "TOPOLOGY_FORMAT_VERSION", "TopoEdge",
    "build_compact_layout", "build_octilinear_layout",
    "build_orthogonal_layout",
    "check_planar_topology", "edge_key", "find_rail", "generate_topology",
    "load_topology", "node_colors", "orthogonal_candidates", "rail_excess",
    "render_comparison", "render_svg", "save_topology", "set_search_level", "simple_pairs",
    "verify_drawing",
]
