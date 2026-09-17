"""
Independent verification that a drawing really is the model it claims to be.

This deliberately does NOT call visibility.check_model. It re-derives
the rules from the project's own definition of the model - a topology node is
a connected region of grid points, a component is the single grid edge where
two regions touch - so that a bug in the layout's own validator cannot hide
behind it. The two agreeing is evidence; one of them agreeing with itself is
not.

It is also stricter than check_model, which works on the internal geometry:
this works on the finished Grid/Blob/RoutedEdge output that the renderer sees,
and additionally checks region connectivity, grid bounds, and that the drawn
components match the topology that was asked for.
"""


def verify_drawing(n, edges, grid, blobs, routed, octilinear=False):
    """Returns a list of human-readable problems; empty means correct.

    octilinear allows 45-degree steps, which brings in one rule the
    orthogonal model never needed - see _diagonals_do_not_cross.
    """
    bad = []
    bad += _one_owner_per_point(blobs)
    bad += _regions_connected(blobs, octilinear)
    bad += _inside_grid(grid, blobs, routed)
    bad += _components_match_topology(edges, routed)
    bad += _paths_are_walks(routed, octilinear)
    bad += _components_own_their_edge(routed, octilinear)
    bad += _endpoints_on_the_right_nodes(blobs, routed)
    if octilinear:
        bad += _diagonals_do_not_cross(blobs, routed)
    return bad


def _steps(points):
    """Consecutive (from, to) pairs along a run of points."""
    return [(points[k], points[k + 1]) for k in range(len(points) - 1)]


def _is_step(p, q, octilinear):
    dx, dy = abs(p[0] - q[0]), abs(p[1] - q[1])
    return max(dx, dy) == 1 if octilinear else dx + dy == 1


def _diagonals_do_not_cross(blobs, routed):
    """The one rule diagonals add.

    On an orthogonal grid two wires can only cross by sharing a grid point,
    which is why single ownership of points was sufficient on its own. A cell's
    two diagonals break that: (c,r)->(c+1,r+1) and (c+1,r)->(c,r+1) cross at
    the centre of the cell without sharing any point. Horizontal and vertical
    edges run along cell boundaries and cannot be crossed this way, so this is
    the only addition needed.
    """
    bad, used = [], {}
    runs = [(f"N{node}", blob.points) for node, blob in blobs.items()]
    runs += [(f"component {re.id}", re.path) for re in routed]
    for owner, points in runs:
        for p, q in _steps(points):
            if p[0] == q[0] or p[1] == q[1]:
                continue                        # not a diagonal
            cell = (min(p[0], q[0]), min(p[1], q[1]))
            if cell in used and used[cell] != (owner, p, q):
                other, op, oq = used[cell]
                if {p, q} != {op, oq}:
                    bad.append(
                        f"{other} ({op}-{oq}) and {owner} ({p}-{q}) cross "
                        f"inside cell {cell}"
                    )
            used[cell] = (owner, p, q)
    return bad


def _owner_map(blobs):
    owner = {}
    for node, blob in blobs.items():
        for p in blob.points:
            owner[p] = node
    return owner


def _one_owner_per_point(blobs):
    """Two nodes sharing a grid point would be one node, not two - and on a
    grid two wires can only cross by sharing a point, so this is also what
    rules out crossings."""
    bad, owner = [], {}
    for node, blob in blobs.items():
        for p in blob.points:
            if p in owner and owner[p] != node:
                bad.append(f"point {p} is claimed by both N{owner[p]} and N{node}")
            owner[p] = node
    return bad


def _neighbours(p, octilinear):
    x, y = p
    out = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    if octilinear:
        out += [(x + 1, y + 1), (x + 1, y - 1), (x - 1, y + 1), (x - 1, y - 1)]
    return out


def _regions_connected(blobs, octilinear=False):
    """A node is one connected region, not scattered pieces."""
    bad = []
    for node, blob in blobs.items():
        pts = set(blob.points)
        if not pts:
            continue
        seen, stack = set(), [next(iter(pts))]
        while stack:
            p = stack.pop()
            if p in seen:
                continue
            seen.add(p)
            for q in _neighbours(p, octilinear):
                if q in pts and q not in seen:
                    stack.append(q)
        if seen != pts:
            bad.append(f"N{node}'s region is in "
                       f"{_pieces(pts, octilinear)} disconnected pieces")
    return bad


def _pieces(pts, octilinear=False):
    remaining, count = set(pts), 0
    while remaining:
        count += 1
        stack = [remaining.pop()]
        while stack:
            p = stack.pop()
            for q in _neighbours(p, octilinear):
                if q in remaining:
                    remaining.discard(q)
                    stack.append(q)
    return count


def _inside_grid(grid, blobs, routed):
    bad = []
    for node, blob in blobs.items():
        for (x, y) in blob.points:
            if not (0 <= x < grid.width and 0 <= y < grid.height):
                bad.append(f"N{node} point ({x}, {y}) is outside the "
                           f"{grid.width}x{grid.height} grid")
    for re in routed:
        for (x, y) in re.path:
            if not (0 <= x < grid.width and 0 <= y < grid.height):
                bad.append(f"component {re.id} runs through ({x}, {y}), "
                           f"outside the {grid.width}x{grid.height} grid")
    return bad


def _components_match_topology(edges, routed):
    """Exactly the components that were asked for, joining the nodes they
    were asked to join."""
    bad = []
    if len(routed) != len(edges):
        bad.append(f"{len(routed)} components drawn for {len(edges)} topology edges")
    wanted = {e.id: e for e in edges}
    for re in routed:
        e = wanted.get(re.id)
        if e is None:
            bad.append(f"component {re.id} is not in the topology")
        elif {re.u, re.v} != {e.u, e.v}:
            bad.append(f"component {re.id} joins N{re.u}-N{re.v}, "
                       f"but the topology says N{e.u}-N{e.v}")
    for eid in wanted:
        if not any(re.id == eid for re in routed):
            bad.append(f"topology edge {eid} was never drawn")
    return bad


def _paths_are_walks(routed, octilinear=False):
    """Every step is one grid edge, and no grid edge carries two components -
    without the second rule a whole shunt bundle can collapse onto one edge
    and draw every square on top of every other."""
    bad, used = [], {}
    for re in routed:
        for p, q in _steps(re.path):
            if not _is_step(p, q, octilinear):
                bad.append(f"component {re.id} steps {p} -> {q}, "
                           f"which is not one grid edge")
            key = tuple(sorted((p, q)))
            if key in used:
                bad.append(f"components {used[key]} and {re.id} both use grid edge {key}")
            used[key] = re.id
    return bad


def _components_own_their_edge(routed, octilinear=False):
    """The square sits on exactly one grid edge, and that edge is on the
    component's own path."""
    bad = []
    for re in routed:
        p, q = re.component_edge
        if not _is_step(p, q, octilinear):
            bad.append(f"component {re.id}'s square spans {p}-{q}, not a single grid edge")
            continue
        want = tuple(sorted((p, q)))
        on_path = any(tuple(sorted((re.path[k], re.path[k + 1]))) == want
                      for k in range(len(re.path) - 1))
        if not on_path:
            bad.append(f"component {re.id}'s square at {want} is not on its own path")
    return bad


def _endpoints_on_the_right_nodes(blobs, routed):
    bad, owner = [], _owner_map(blobs)
    for re in routed:
        start, end = owner.get(re.path[0]), owner.get(re.path[-1])
        if start != re.u:
            bad.append(f"component {re.id} should start on N{re.u} "
                       f"but {re.path[0]} belongs to {_name(start)}")
        if end != re.v:
            bad.append(f"component {re.id} should end on N{re.v} "
                       f"but {re.path[-1]} belongs to {_name(end)}")
    return bad


def _name(node):
    return "no node" if node is None else f"N{node}"
