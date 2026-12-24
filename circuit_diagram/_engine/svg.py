"""
Drawing a finished layout to SVG.

Everything here is presentation: the background grid, each node's region in
its own colour, the wires in the colour of whichever node they are still
leading out from, the component squares, the labels, and the small topology
panel in the corner. It is handed a Grid, the Blobs and the RoutedEdges and
asks no questions about how they were arrived at.

The canvas is sized to whichever is widest of the drawing, the topology panel
and the title, so a narrow circuit cannot clip the things drawn beside it.
"""

import colorsys
import math

from .model import edge_key

def node_colors(n):
    colors = {}
    for i in range(n):
        h = i / max(n, 1)
        r, g, b = colorsys.hsv_to_rgb(h, 0.65, 0.85)
        colors[i] = "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))
    return colors


def _panel_radius(n):
    """Radius of the reference panel's node circle. Depends only on the node
    count, so the canvas can be sized to fit the panel before anything is
    drawn."""
    return min(max(70, 22 * n), 260)


def _panel_width(n):
    """How wide the reference panel needs the canvas to be: the circle, plus a
    node radius on each side, plus room for the Nx labels."""
    return 2 * (_panel_radius(n) + 14) + 40


def _text_width(text, font_size):
    """Upper-bound estimate of rendered text width. No font metrics are
    available here, and the estimate only has to be generous enough that
    nothing gets clipped."""
    return len(text) * font_size * 0.55


def _topology_panel(n, edges, colors, canvas_width, y_offset, pins=None):
    """Plain reference diagram of the raw topology (not grid-constrained) -
    nodes evenly spaced on a circle, so the user can independently verify
    the grid drawing above actually matches the generated topology. Nodes
    reuse the same colors as the main diagram for cross-reference. Parallel
    components between the same pair fan out as separate offset lines,
    mirroring the shunt-component model directly instead of a count label.
    A pinned node carries the name of its border under it.
    Returns (svg_element_strings, total_panel_height).
    """
    cx = canvas_width / 2
    radius = _panel_radius(n)
    cy = y_offset + 40 + radius
    positions = {
        i: (cx + radius * math.cos(2 * math.pi * i / n - math.pi / 2),
            cy + radius * math.sin(2 * math.pi * i / n - math.pi / 2))
        for i in range(n)
    }

    parts = [
        f'<text x="{cx}" y="{y_offset + 16}" font-size="14" '
        f'text-anchor="middle" fill="#222">topology (reference)</text>'
    ]

    by_pair = {}
    for e in edges:
        by_pair.setdefault(frozenset((e.u, e.v)), []).append(e)

    parts.append('<g stroke="#9aa0a8" stroke-width="1.6">')
    for pair, es in by_pair.items():
        u, v = tuple(pair)
        ux, uy = positions[u]
        vx, vy = positions[v]
        dx, dy = vx - ux, vy - uy
        length = math.hypot(dx, dy) or 1.0
        perp_x, perp_y = -dy / length, dx / length
        k = len(es)
        for i in range(k):
            off = (i - (k - 1) / 2) * 6
            ox, oy = perp_x * off, perp_y * off
            parts.append(f'<line x1="{ux+ox}" y1="{uy+oy}" x2="{vx+ox}" y2="{vy+oy}"/>')
    parts.append('</g>')

    r = 14
    for i in range(n):
        x, y = positions[i]
        parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{colors[i]}" stroke="#1b1b1b" stroke-width="1.5"/>')
        parts.append(f'<text x="{x}" y="{y + 4}" font-size="11" text-anchor="middle" fill="#1b1b1b">N{i}</text>')
        sides = [side for side, node, *_rest in pins or () if node == i]
        if sides:
            parts.append(
                f'<text x="{x}" y="{y + r + 12}" font-size="11" font-weight="bold" '
                f'text-anchor="middle" fill="#c0392b" stroke="#ffffff" '
                f'stroke-width="3" paint-order="stroke">{" + ".join(sides)}</text>')

    total_height = (cy + radius + 30) - y_offset
    return parts, total_height


def _cells(blobs, routed):
    """Every grid point of each node: its region, and the wires that are still
    leading out from it."""
    cells = {node: set(blob.points) for node, blob in blobs.items()}
    for re in routed:
        at = next(k for k in range(len(re.path) - 1)
                  if edge_key(re.path[k], re.path[k + 1]) == re.component_edge)
        cells.setdefault(re.u, set()).update(re.path[:at + 1])
        cells.setdefault(re.v, set()).update(re.path[at + 1:])
    return cells


def _pin_marks(grid, blobs, routed, colors, pins, X, Y, px):
    """The boundary constraints, drawn on the borders they name.

    `pins` is the layout report's lines: (side, node, met, ...). The bottom pin is a
    dashed line under the bottom row in its node's colour. A left or right pin
    is a dashed line down that border with the node's name beside the row
    where the node reaches it. An unmet pin is named in red with a cross."""
    if not pins:
        return []
    parts = []
    cells = _cells(blobs, routed)
    low, wide = grid.height - 1, grid.width - 1
    gap = px * 0.45

    def name(x, y, anchor, node, side, met):
        """The pin's name with a swatch of its node's colour before it."""
        text = f"N{node} {side}" + ("" if met else " \u2717")
        w = _text_width(text, 11)
        lo = x - w if anchor == "end" else x - w / 2 if anchor == "middle" else x + 14
        parts.append(f'<rect x="{lo - 14}" y="{y - 9}" width="10" height="10" '
                     f'fill="{colors[node]}" stroke="#1b1b1b" stroke-width="0.8"/>')
        parts.append(f'<text x="{lo}" y="{y}" font-size="11" font-weight="bold" '
                     f'fill="{"#1b1b1b" if met else "#c0392b"}">{text}</text>')

    used = {"left": {}, "right": {}}
    for side, node, met, *_rest in pins:
        if side == "bottom":
            y = Y(low) + max(px * 0.7, 30)      # below the node labels there
            parts.append(
                f'<line x1="{X(0) - gap / 2}" y1="{y}" x2="{X(wide) + gap / 2}" '
                f'y2="{y}" stroke="{colors[node]}" stroke-width="3" '
                f'stroke-dasharray="7 4"/>')
            name((X(0) + X(wide)) / 2 + 7, y + 16, "middle", node, side, met)
            continue
        col = 0 if side == "left" else wide
        x = X(col) - (px * 0.62 if side == "left" else -px * 0.62)
        if not used[side]:
            parts.append(
                f'<line x1="{x}" y1="{Y(0) - gap / 2}" x2="{x}" '
                f'y2="{Y(low) + gap / 2}" stroke="#6b7280" stroke-width="3" '
                f'stroke-dasharray="7 4"/>')
        rows = sorted(r for (c, r) in cells.get(node, ()) if c == col)
        row = rows[len(rows) // 2] if rows else low / 2
        while row in used[side].values():
            row += 0.3
        used[side][node] = row
        name(x - 5 if side == "left" else x + 5, Y(row) + 4,
             "end" if side == "left" else "start", node, side, met)
    return parts


def _drawing(grid, blobs, routed, colors, px, octilinear, X, Y):
    """The grid, the regions, the wires, the labels and the component squares
    of one layout, as SVG elements. X and Y turn a column and a row into
    pixels, so the caller decides where on the canvas the drawing goes."""
    parts = []
    # background grid: light lines + point dots. An octilinear drawing also
    # gets the 45-degree guides, in a paler grey so they sit behind the
    # orthogonal ones rather than competing with them.
    if octilinear:
        parts.append('<g stroke="#f0f2f4" stroke-width="1">')
        for slope in (1, -1):
            offsets = (range(-(grid.height - 1), grid.width) if slope == 1
                       else range(grid.width + grid.height - 1))
            for k in offsets:
                rows = [r for r in range(grid.height)
                        if 0 <= (k + r if slope == 1 else k - r) < grid.width]
                if len(rows) < 2:
                    continue
                r0, r1 = rows[0], rows[-1]
                c0 = k + r0 if slope == 1 else k - r0
                c1 = k + r1 if slope == 1 else k - r1
                parts.append(f'<line x1="{X(c0)}" y1="{Y(r0)}" '
                             f'x2="{X(c1)}" y2="{Y(r1)}"/>')
        parts.append('</g>')

    parts.append('<g stroke="#e3e6ea" stroke-width="1">')
    for c in range(grid.width):
        parts.append(f'<line x1="{X(c)}" y1="{Y(0)}" x2="{X(c)}" y2="{Y(grid.height - 1)}"/>')
    for r in range(grid.height):
        parts.append(f'<line x1="{X(0)}" y1="{Y(r)}" x2="{X(grid.width - 1)}" y2="{Y(r)}"/>')
    parts.append('</g>')
    parts.append('<g fill="#c7ccd3">')
    for c in range(grid.width):
        for r in range(grid.height):
            parts.append(f'<circle cx="{X(c)}" cy="{Y(r)}" r="1.6"/>')
    parts.append('</g>')

    # coordinate axes: column indices along the top, row indices down the
    # left, so positions in a drawing can be referred to directly
    parts.append('<g fill="#9aa0a8" font-size="10">')
    for c in range(grid.width):
        # clear of the node labels, which sit just above their own bar
        parts.append(f'<text x="{X(c)}" y="{Y(0) - 26}" text-anchor="middle">{c}</text>')
    for r in range(grid.height):
        parts.append(f'<text x="{X(0) - 9}" y="{Y(r) + 4}" text-anchor="end">{r}</text>')
    parts.append('</g>')

    # blob internal wires (colored) — drawn under everything else colored
    parts.append('<g stroke-width="4" stroke-linecap="round">')
    for node, blob in blobs.items():
        col = colors[node]
        for k in range(len(blob.points) - 1):
            a, b = blob.points[k], blob.points[k + 1]
            parts.append(f'<line x1="{X(a[0])}" y1="{Y(a[1])}" x2="{X(b[0])}" y2="{Y(b[1])}" stroke="{col}"/>')
    parts.append('</g>')

    # routed wires: every segment belongs to whichever node it's still
    # leading out from - u's color up to the component, v's color after it.
    # The component-holding segment is where the two regions actually meet,
    # so it's split at its own midpoint (right where the component square
    # sits): first half u's color, second half v's. There is no separate
    # "wire" color - a segment is always some node's color.
    parts.append('<g stroke-width="4" stroke-linecap="round">')
    for re in routed:
        comp_idx = next(
            k for k in range(len(re.path) - 1)
            if edge_key(re.path[k], re.path[k + 1]) == re.component_edge
        )
        col_u, col_v = colors[re.u], colors[re.v]
        for k in range(len(re.path) - 1):
            a, b = re.path[k], re.path[k + 1]
            if k < comp_idx:
                parts.append(f'<line x1="{X(a[0])}" y1="{Y(a[1])}" x2="{X(b[0])}" y2="{Y(b[1])}" stroke="{col_u}"/>')
            elif k > comp_idx:
                parts.append(f'<line x1="{X(a[0])}" y1="{Y(a[1])}" x2="{X(b[0])}" y2="{Y(b[1])}" stroke="{col_v}"/>')
            else:
                mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
                parts.append(f'<line x1="{X(a[0])}" y1="{Y(a[1])}" x2="{X(mx)}" y2="{Y(my)}" stroke="{col_u}"/>')
                parts.append(f'<line x1="{X(mx)}" y1="{Y(my)}" x2="{X(b[0])}" y2="{Y(b[1])}" stroke="{col_v}"/>')
    parts.append('</g>')

    # node blobs: label only (wire color already identifies the node - see above).
    #
    # Finding somewhere to put the label is the whole job. A tight drawing has
    # a component square on most grid edges and its neighbours' labels close
    # by, and a label dropped on either hides something. So each node gets a
    # list of candidate spots in order of preference - above one of its own
    # points, below one, off either end of the bar, in the gap between two
    # squares - and takes the first that collides with neither a square nor a
    # label already placed. Labels are placed in node order so the choice is
    # deterministic. If every candidate collides it takes the first anyway,
    # where the white halo at least keeps the text readable.
    LABEL_SIZE = 13
    comp_above, comp_below = set(), set()
    for re in routed:
        (c1, r1), (c2, r2) = re.component_edge
        if c1 == c2:
            comp_above.add((c1, max(r1, r2)))
            comp_below.add((c1, min(r1, r2)))
    taken = {p for blob in blobs.values() for p in blob.points}
    taken |= {p for re in routed for p in re.path}

    def box(x, y, anchor, text):
        w = _text_width(text, LABEL_SIZE)
        lo = x - w if anchor == "end" else x - w / 2 if anchor == "middle" else x
        return (lo, lo + w, y - LABEL_SIZE, y)

    placed = []

    def free(b):
        return not any(b[0] < o[1] and o[0] < b[1] and b[2] < o[3] and o[2] < b[3]
                       for o in placed)

    for node in sorted(blobs):
        pts = blobs[node].points
        mid = len(pts) // 2
        central = sorted(pts, key=lambda p: abs(pts.index(p) - mid))
        row = pts[0][1]
        lo = min(x for (x, _y) in pts)
        hi = max(x for (x, _y) in pts)

        spots = [(X(c), Y(r) - 12, "middle") for (c, r) in central
                 if (c, r) not in comp_above]
        spots += [(X(c), Y(r) + 21, "middle") for (c, r) in central
                  if (c, r) not in comp_below]
        if lo - 1 >= 0 and (lo - 1, row) not in taken:
            spots.append((X(lo - 1) + px / 2 - 2, Y(row) + 4, "end"))
        if hi + 1 < grid.width and (hi + 1, row) not in taken:
            spots.append((X(hi + 1) - px / 2 + 2, Y(row) + 4, "start"))
        if len(pts) > 1:
            # squares sit at column centres, so between two of them is clear
            c, r = pts[mid]
            spots.append((X(c) + (px / 2 if c < hi else -px / 2), Y(r) - 12, "middle"))
        spots.append((X(pts[mid][0]), Y(row) - 12, "middle"))

        text = f"N{node}"
        x, y, anchor = next((s for s in spots if free(box(*s, text))), spots[0])
        placed.append(box(x, y, anchor, text))
        parts.append(
            f'<text x="{x}" y="{y}" font-size="{LABEL_SIZE}" '
            f'text-anchor="{anchor}" fill="#1b1b1b" stroke="#ffffff" '
            f'stroke-width="3" paint-order="stroke">{text}</text>'
        )

    # component squares at the midpoint of their grid edge, sized to 1/3 of a grid unit
    parts.append('<g>')
    s = px / 6  # half-side; full side = px/3
    for re in routed:
        (c1, r1), (c2, r2) = re.component_edge
        mx, my = X((c1 + c2) / 2), Y((r1 + r2) / 2)
        # Turn the box to sit square-on to the wire it interrupts, the way a
        # schematic symbol does. Horizontal and vertical edges are unaffected
        # (a square turned by 90 degrees is the same square); only the
        # diagonals of an octilinear drawing actually rotate.
        angle = math.degrees(math.atan2(Y(r2) - Y(r1), X(c2) - X(c1)))
        turn = f' transform="rotate({angle:.0f} {mx} {my})"' if angle % 90 else ""
        parts.append(
            f'<rect x="{mx - s}" y="{my - s}" width="{2*s}" height="{2*s}"'
            f'{turn} fill="#ffffff" stroke="#2b2f36" stroke-width="2"/>'
        )
    parts.append('</g>')
    return parts


def render_svg(grid, blobs, routed, colors, out_path, px=28, title="", n=None,
               topo_edges=None, octilinear=False, pins=None):
    """One layout as an SVG file. `pins` is the layout report's "lines"; given,
    the boundary constraints are drawn on their borders and named in the
    topology panel."""
    margin = 2
    grid_W = (grid.width - 1 + 2 * margin) * px
    grid_H = (grid.height - 1 + 2 * margin) * px + 40

    # The title and the reference panel do not scale with the grid, so a
    # narrow circuit used to have both of them running off the edge of the
    # image - the panel is centred on the canvas and can be 580px across,
    # while a 2-node drawing is 140px wide. Size the canvas to whichever of
    # the three needs the most room, then centre each of them in it.
    has_panel = n is not None and topo_edges is not None
    W = max(grid_W,
            _panel_width(n) if has_panel else 0,
            _text_width(title, 16) + 2 * margin * px if title else 0)
    offset_x = (W - grid_W) / 2

    panel_parts, panel_H = ([], 0)
    if has_panel:
        panel_parts, panel_H = _topology_panel(n, topo_edges, colors, W,
                                               grid_H + 20, pins)
    H = grid_H + (20 + panel_H if panel_H else 0)

    def X(c):
        return offset_x + (c + margin) * px

    def Y(r):
        return (r + margin) * px + 40

    parts = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" font-family="Helvetica,Arial,sans-serif">'
    )
    parts.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>')
    if title:
        parts.append(f'<text x="{W / 2}" y="24" font-size="16" '
                     f'text-anchor="middle" fill="#222">{title}</text>')

    parts.extend(_drawing(grid, blobs, routed, colors, px, octilinear, X, Y))
    parts.extend(_pin_marks(grid, blobs, routed, colors, pins, X, Y, px))

    parts.extend(panel_parts)

    parts.append('</svg>')

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))


def render_comparison(panels, colors, out_path, n, topo_edges, px=28, title=""):
    """Several layouts of one topology side by side in one SVG file: the
    topology first, then each layout under its own caption.

    `panels` is [(caption, grid, blobs, routed, pins)], with `pins` the layout
    report's "lines". The pins are named in the topology panel, listed under
    the title, and drawn on the borders of every layout."""
    margin, gutter, top = 2, 24, 64
    pins = panels[0][4] if panels else []
    wanted = ", ".join(f"N{node} {side}" for side, node, *_rest in pins)
    summary = f"constraints: {wanted}" if wanted else "constraints: none"

    panel_parts, panel_H = _topology_panel(n, topo_edges, colors,
                                           _panel_width(n), 0, pins)
    widths = [_panel_width(n)]
    heights = [panel_H]
    for caption, grid, _blobs, _routed, _pins in panels:
        widths.append(max((grid.width - 1 + 2 * margin) * px,
                          _text_width(caption, 14) + 20))
        heights.append((grid.height - 1 + 2 * margin) * px + 40)
    W = max(sum(widths) + gutter * (len(widths) + 1),
            _text_width(title, 16) + 40, _text_width(summary, 12) + 40)
    H = top + max(heights) + 16

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" font-family="Helvetica,Arial,sans-serif">',
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>',
        f'<text x="{W / 2}" y="24" font-size="16" text-anchor="middle" '
        f'fill="#222">{title}</text>',
        f'<text x="{W / 2}" y="44" font-size="12" text-anchor="middle" '
        f'fill="{"#c0392b" if wanted else "#6b7280"}">{summary}</text>',
    ]
    x = gutter
    parts.append(f'<g transform="translate({x} {top})">')
    parts.extend(panel_parts)
    parts.append('</g>')
    x += widths[0] + gutter
    for (caption, grid, blobs, routed, lines), width in zip(panels, widths[1:]):
        inner = (grid.width - 1 + 2 * margin) * px
        left = (width - inner) / 2

        def X(c, left=left):
            return left + (c + margin) * px

        def Y(r):
            return (r + margin) * px + 40

        parts.append(f'<line x1="{x - gutter / 2}" y1="{top}" x2="{x - gutter / 2}" '
                     f'y2="{H - 12}" stroke="#e3e6ea" stroke-width="1"/>')
        parts.append(f'<g transform="translate({x} {top})">')
        parts.append(f'<text x="{width / 2}" y="16" font-size="14" '
                     f'text-anchor="middle" fill="#222">{caption}</text>')
        parts.extend(_drawing(grid, blobs, routed, colors, px, False, X, Y))
        parts.extend(_pin_marks(grid, blobs, routed, colors, lines, X, Y, px))
        parts.append('</g>')
        x += width + gutter
    parts.append('</svg>')

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
