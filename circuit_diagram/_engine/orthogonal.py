"""
The orthogonal entry point: turn a planar topology into a grid drawing.

    build_orthogonal_layout - the drawing
    orthogonal_candidates   - every drawing worth considering, best first

Why a visibility representation underneath: this project's model is that a
topology node is a connected *region* of grid points and a component is the
single grid edge where two regions touch. A visibility representation matches
that directly - nodes become horizontal bars, components become vertical
segments between them - so a shunt bundle turns into a ladder and a series
chain into a straight column, both without special-casing. See visibility.py
for the construction and its guarantees, and contracted.py for the pass that
adds the horizontal components the construction cannot produce on its own.

An earlier version modelled a node as a *point* and routed components between
points (classic Topology-Shape-Metrics). That mismatch was the root of every
layout problem this project hit: nodes needed splitting into "blobs" because a
point has only four sides, bundles of parallel components spiralled instead of
forming a ladder, and the compaction staircased blobs diagonally. It was
replaced wholesale rather than patched further.
"""

from .contracted import build_flat_layout
from .model import Blob, Grid, RoutedEdge, edge_key
from .visibility import build_layout


def build_orthogonal_layout(n, edges, constraints=None):
    """Call only after check_planar_topology confirms the topology is
    planar. Returns (Grid, {node: Blob}, [RoutedEdge], report) ready for
    circuitdraw.svg.render_svg.

    constraints is an optional Constraints pinning named nodes to the bottom,
    left or right border. It is best-effort by design: every topology still
    draws, and report["warnings"] says what could not be honoured.
    """
    return orthogonal_candidates(n, edges, constraints)[0]


def orthogonal_candidates(n, edges, constraints=None):
    """Every orthogonal drawing worth considering, best by _score_layout first.

    There are two: the construction's own, and the same topology with some
    components drawn horizontally, which the construction can never do on its
    own (see contracted.py). The flat one is only ever an extra candidate -
    `plain` is always available, so it can improve a drawing and never cost one.

    Both are handed out rather than only the winner because the octilinear
    stage wants its own say. It refines the drawing it is given and cannot
    refine a flat component at all, so the better orthogonal drawing is
    sometimes the worse thing to start from: a five-spoke star draws one bar
    cell smaller when a spoke is contracted, and then the hub can no longer be
    repacked into the single point that makes it a star.
    """
    plain = _build_plain(n, edges, constraints)
    flat = build_flat_layout(n, edges, constraints, _build_plain, _score_layout)
    if flat is None:
        return [plain]
    return sorted([plain, flat], key=_score_layout)


def _build_plain(n, edges, constraints=None, order_hint=None, pin_hint=None):
    bars, routed_raw, width, height, report = build_layout(n, edges, constraints,
                                                           order_hint, pin_hint)
    blobs = {node: Blob(node=node, points=pts) for node, pts in bars.items()}
    routed = [
        RoutedEdge(id=rid, u=u, v=v, path=path,
                   component_edge=edge_key(comp[0], comp[1]))
        for (rid, u, v, path, comp) in routed_raw
    ]
    return Grid(width=width, height=height), blobs, routed, report


def _score_layout(result):
    """(unmet pins, area, bar cells) - the same ordering the rest of the
    project uses, so a flatter drawing has to earn its place."""
    grid, blobs, _routed, report = result
    unmet = sum(1 for line in report.get("lines", ()) if not line[2])
    bars = sum(len(b.points) for b in blobs.values())
    return (unmet, grid.width * grid.height, bars)
