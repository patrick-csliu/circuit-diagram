"""
Components across a contracted row - the chords, or "bridges".

Contracting a path turns it into one row of sub-bars, and every component
between two *neighbouring* members lies flat on the edge between them. A
component between two members that are not neighbours - a bridging (n, n+2) in
a ladder, and in general any chord of the contracted path - has nowhere to go
along the row. Until this module, the cover was simply refused, which split the
chain into pieces and cost a row each: `one-bridge` came out 7x5 with nothing
flat, against the 6x3 it should be.

A chord is drawable because a node is a connected *region* of grid points, not
a bar, and a wire is a walk, not a straight line. So the chord leaves the row,
runs across above it, and comes back down:

     1  1  3  .  .  .      N1 goes up and across, N3 comes back up
     1  2  3  4  5  6      the row
     0  0  0  0  0  0      the rail

Nothing here is new machinery: that U is an ordinary path, the square sits on
one of its edges like any other, and the cells on each side of the square
become their own node's region exactly as a straight wire's do.

**How many rows it takes.** This is the familiar picture of arcs over a spine.
Two chords whose column spans are disjoint sit on the same level; a chord
nested inside another sits below it, so the number of levels is the nesting
depth, for any number of chords. Two chords that *cross* can never share a
side - one would have to run through the other's riser - so they are refused
and the caller falls back. That is the whole rule, and it does not care
whether the topology is a ladder.

**Which side.** The levels need empty rows, so they are inserted next to the
row, and the side is the one with fewer bar rows beyond it - for a ladder over
a rail, the side away from the rail. Wires already crossing that side would be
crossed by a chord running over them; rather than reason about that here, the
result goes through the same model check every expansion does, and a cover
that cannot be drawn this way is refused like any other.
"""

from .model import RoutedEdge, edge_key


def add_chords(bars, routed, chords):
    """Draw each chord as a flat run above its row.

    `bars` is {node: [points]} with every bar flat, `routed` the components
    placed so far, and `chords` the components whose two nodes share a row but
    are not neighbours along it. Returns (bars, routed), where the bars of the
    nodes a chord reaches have grown a riser, or None if the chords cannot be
    laid out.

    The riser is part of the **node**, not of the wire, and that is the whole
    trick. A node is a connected region of grid points, so it may turn a
    corner; the chord itself is then just an ordinary flat component between
    the tops of two risers, the same shape as a component between two
    neighbouring members. Routing the riser as part of the wire instead looks
    equivalent and is not: two chords meeting at one member would each want to
    run a wire up that member's single column, and two components may not
    share a grid edge. As part of the region they simply share the node's own
    cells, which is what they are.
    """
    if not chords:
        return bars, routed

    by_row = {}
    for e in chords:
        pts_u, pts_v = bars.get(e.u), bars.get(e.v)
        if not pts_u or not pts_v:
            return None
        rows = {y for (_x, y) in pts_u} | {y for (_x, y) in pts_v}
        if len(rows) != 1:
            return None                    # not a flat row; nothing to arc over
        by_row.setdefault(rows.pop(), []).append(e)

    plans = []
    for row in sorted(by_row):
        plan = _plan_row(bars, by_row[row], row)
        if plan is None:
            return None
        plans.append(plan)

    # Every band goes in before any riser does. A riser is a vertical run
    # inside a node's region, and an insertion later on could land in the
    # middle of one and break the region in two - the one thing the model
    # does not allow. Opening all the room first means no insertion ever
    # crosses something this module put there.
    for plan in plans:
        cut = plan["row"] + 1 if plan["step"] > 0 else plan["row"]
        bars, routed = _insert_rows(bars, routed, cut, plan["depth"])
        for other in plans:
            if other["row"] >= cut:
                other["row"] += plan["depth"]

    for plan in plans:
        placed = _draw_row(bars, routed, plan)
        if placed is None:
            return None
        bars, routed = placed
    return bars, routed


def _plan_row(bars, chords, row):
    """Where one row's chords go: their spans, their levels and which side."""
    spans = {}
    for e in chords:
        left, right = sorted((e.u, e.v), key=lambda v: bars[v][0][0])
        spans[e.id] = (max(x for (x, _y) in bars[left]),
                       min(x for (x, _y) in bars[right]), left, right)

    levels = _levels(spans)
    if levels is None:
        return None                        # two chords cross; cannot be drawn
    return {"row": row, "step": _side(bars, row), "spans": spans,
            "levels": levels, "depth": max(levels.values())}


def _draw_row(bars, routed, plan):
    """The risers and the flat runs, once the room for them exists."""
    row, step, spans, levels = (plan["row"], plan["step"],
                                plan["spans"], plan["levels"])

    # A node's risers are as tall as its deepest chord. Chords reaching the
    # same end of a node share one riser; a node that is the left end of one
    # chord and the right end of another gets a riser at each end of its bar,
    # and its region is then a U - still one connected region, joined along
    # the bar it started as.
    height, column = {}, {}
    for eid, (lo, hi, left, right) in spans.items():
        for node, col in ((left, lo), (right, hi)):
            height[node] = max(height.get(node, 0), levels[eid])
            column.setdefault(node, set()).add(col)

    bars = dict(bars)
    for node, tall in height.items():
        risers = [(col, row + step * i)
                  for col in column[node] for i in range(1, tall + 1)]
        bars[node] = _walk(set(bars[node]) | set(risers))
        if bars[node] is None:
            return None

    routed = list(routed)
    for eid, (lo, hi, left, right) in sorted(spans.items()):
        top = row + step * levels[eid]
        path = [(x, top) for x in range(lo, hi + 1)]
        if path[0] not in bars[left] or path[-1] not in bars[right]:
            return None
        routed.append(RoutedEdge(id=eid, u=left, v=right, path=path,
                                 component_edge=_square(path)))
    return bars, routed


def _levels(spans):
    """Which level each chord runs on, or None if two of them cross.

    A chord nested inside another has to run below it, so a chord's level is
    one more than the deepest chord it contains. Chords with disjoint spans
    never constrain each other and share a level.
    """
    order = sorted(spans, key=lambda i: (spans[i][1] - spans[i][0], i))
    levels = {}
    for i in order:
        lo, hi, _l, _r = spans[i]
        inside = 0
        for j, level in levels.items():
            a, b, _l2, _r2 = spans[j]
            if lo <= a and b <= hi:
                inside = max(inside, level)
            elif lo < a < hi < b or a < lo < b < hi:
                return None                # partial overlap: they cross
        levels[i] = inside + 1
    return levels


def _side(bars, row):
    """+1 or -1: which way the levels go.

    Outward, meaning towards whichever edge of the drawing is nearer, so that
    the inserted rows are as clear of the rest of the drawing as possible. For
    a ladder that is away from the rail.
    """
    rows = [y for pts in bars.values() for (_x, y) in pts]
    above = sum(1 for y in rows if y < row)
    below = sum(1 for y in rows if y > row)
    return -1 if above <= below else 1


def _walk(cells):
    """The cells of a region in an order where each is next to the one before.

    A bar used to be a straight run, so listing its cells left to right was
    already such an order and nothing had to say so. A region with risers is a
    corner or a T, and circuitdraw.svg.render_svg draws a line between each
    consecutive pair of a node's cells - so listed in any other order it would
    draw a stroke straight across the drawing.

    A T has no path through it that visits every cell once, so this walks the
    region's spanning tree and comes back through cells it has already passed,
    which draws each stroke of the region and nothing else. Returns None if
    the cells are not one connected region, which nothing should ever hand it.
    """
    cells = set(cells)
    adjacent = {p: sorted(q for q in ((p[0] + 1, p[1]), (p[0] - 1, p[1]),
                                      (p[0], p[1] + 1), (p[0], p[1] - 1))
                          if q in cells)
                for p in cells}
    start = min(cells, key=lambda p: (len(adjacent[p]), p))

    out, seen, stack = [], {start}, [(start, iter(adjacent[start]))]
    while stack:
        node, rest = stack[-1]
        if not out or out[-1] != node:
            out.append(node)
        nxt = next((q for q in rest if q not in seen), None)
        if nxt is None:
            stack.pop()
            continue
        seen.add(nxt)
        stack.append((nxt, iter(adjacent[nxt])))
    if seen != cells:
        return None

    # Everything after the last cell reached for the first time is the walk
    # retracing its way home, which draws nothing that is not already drawn.
    first, last = set(), 0
    for i, p in enumerate(out):
        if p not in first:
            first.add(p)
            last = i
    return out[:last + 1]


def _square(path):
    """The edge the component sits on: the middle of the flat run, so the
    square reads as a component lying across the row rather than as part of a
    riser."""
    flat = [k for k in range(len(path) - 1)
            if path[k][1] == path[k + 1][1]]
    k = flat[len(flat) // 2] if flat else (len(path) - 1) // 2
    return edge_key(path[k], path[k + 1])


def _insert_rows(bars, routed, cut, count):
    """Open `count` empty rows at `cut`, stretching whatever spans them.

    The row analogue of contracted._insert_columns, and it has to do
    one thing more. A column insertion only ever shifts a path, because every
    path runs in a single column; a row insertion is across the direction the
    paths run, so a path spanning the cut gets *longer*. Its square keeps its
    place unless the cut lands inside it, and then it moves to the next edge
    along - a component may sit on any edge of its own path, which is all
    either checker asks.
    """
    if count <= 0:
        return bars, routed

    def move(y):
        return y + count if y >= cut else y

    new_bars = {node: [(x, move(y)) for (x, y) in pts]
                for node, pts in bars.items()}

    new_routed = []
    for re in routed:
        path = _stretch([(x, move(y)) for (x, y) in re.path])
        (p, q) = re.component_edge
        square = edge_key((p[0], move(p[1])), (q[0], move(q[1])))
        if square[0] not in path or square[1] not in path or \
                abs(square[0][0] - square[1][0]) + abs(square[0][1] - square[1][1]) != 1:
            square = _square(path)
        new_routed.append(RoutedEdge(id=re.id, u=re.u, v=re.v, path=path,
                                     component_edge=square))
    return new_bars, new_routed


def _stretch(path):
    """Fill in the cells an insertion opened up, so the path is a walk again."""
    out = [path[0]]
    for (x, y) in path[1:]:
        px, py = out[-1]
        if x == px and abs(y - py) > 1:
            direction = 1 if y > py else -1
            out += [(x, py + direction * i) for i in range(1, abs(y - py))]
        out.append((x, y))
    return out
