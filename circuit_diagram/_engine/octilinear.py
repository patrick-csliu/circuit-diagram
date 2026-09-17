"""
Octilinear layout: horizontal, vertical and 45-degree diagonals.

This is a refinement pass over the orthogonal layout, not a second engine.
build_orthogonal_layout already produces a drawing that is known correct for
every planar topology, so starting from it and only ever keeping validated
improvements makes rule 1 free: the worst case is the orthogonal drawing,
unchanged.

Why a refinement is the right shape here rather than a native octilinear
construction: measured over 80 corpus topologies, node bars are 58% of all
drawn length and 88% of components already span exactly one row. There are no
staircases left to smooth - compaction reduced almost every component to a
single edge between adjacent bars. What diagonals actually buy is freedom at
the *endpoints*: a wire that leaves its bar at 45 degrees lets that bar stop a
column earlier. So the move set aims at bar ends, which is where the ink is.

    node       -> a horizontal run of grid points (unchanged from orthogonal;
                   with diagonal_regions it may also step diagonally)
    component  -> a path whose steps may be horizontal, vertical or diagonal
    square     -> still one grid edge, now possibly a diagonal one

The one new rule, and the reason this file has its own validation: on an
orthogonal grid two wires can only cross by sharing a grid point. A cell's two
diagonals break that - (c,r)->(c+1,r+1) and (c+1,r)->(c,r+1) cross at the
centre of the cell without sharing any point. See _problems.
"""

import math
from dataclasses import dataclass, field

from .model import Blob, Grid, RoutedEdge, edge_key
from .orthogonal import orthogonal_candidates
from .visibility import (Constraints, _constraint_report,
                               _solve_difference_constraints)

DIAG = math.sqrt(2)


# --------------------------------------------------------------------------
# the working state: the point model, which is what the renderer and the
# checker both consume. visibility.py's internal geometry gives every
# component a single column, which a diagonal cannot express, so none of it
# is reused here.
# --------------------------------------------------------------------------

@dataclass
class _State:
    bars: dict = field(default_factory=dict)    # node -> [point, ...]
    paths: dict = field(default_factory=dict)   # edge id -> [point, ...]
    ends: dict = field(default_factory=dict)    # edge id -> (u, v)

    def copy(self):
        return _State({k: list(v) for k, v in self.bars.items()},
                      {k: list(v) for k, v in self.paths.items()},
                      dict(self.ends))

    def rows(self):
        return {node: pts[0][1] for node, pts in self.bars.items() if pts}

    def endpoints_of(self, node):
        """(edge id, index into its path) for every component meeting node."""
        out = []
        for eid, (u, v) in self.ends.items():
            if u == node:
                out.append((eid, 0))
            if v == node:
                out.append((eid, len(self.paths[eid]) - 1))
        return out

    def extent(self):
        pts = [p for pts in self.bars.values() for p in pts]
        pts += [p for path in self.paths.values() for p in path]
        return (max(x for (x, _y) in pts) + 1, max(y for (_x, y) in pts) + 1)


def _from_orthogonal(blobs, routed):
    return _State(bars={node: list(b.points) for node, b in blobs.items()},
                  paths={re.id: list(re.path) for re in routed},
                  ends={re.id: (re.u, re.v) for re in routed})


# --------------------------------------------------------------------------
# validation - independent of checker.py, which the tests use instead
# --------------------------------------------------------------------------

def _step_ok(p, q):
    return max(abs(p[0] - q[0]), abs(p[1] - q[1])) == 1


def _steps(points):
    return [(points[k], points[k + 1]) for k in range(len(points) - 1)]


def _problems(state, diagonal_regions=False):
    """Returns a list of problems; empty means the drawing is valid."""
    bad = []

    owner = {}
    for node, pts in state.bars.items():
        if not diagonal_regions:
            rows = {y for (_x, y) in pts}
            if len(rows) > 1:
                bad.append(f"N{node}'s bar is not on one row")
        for p in pts:
            if p in owner and owner[p] != node:
                bad.append(f"point {p} claimed by N{owner[p]} and N{node}")
            owner[p] = node
        if _pieces(pts) != 1:
            bad.append(f"N{node}'s region is not connected")

    used_edges, interior = {}, {}
    for eid, path in state.paths.items():
        u, v = state.ends[eid]
        if path[0] not in state.bars.get(u, []):
            bad.append(f"component {eid} does not start on N{u}")
        if path[-1] not in state.bars.get(v, []):
            bad.append(f"component {eid} does not end on N{v}")
        for p, q in _steps(path):
            if not _step_ok(p, q):
                bad.append(f"component {eid} step {p}->{q} is not one grid edge")
            key = tuple(sorted((p, q)))
            if key in used_edges:
                bad.append(f"components {used_edges[key]} and {eid} share edge {key}")
            used_edges[key] = eid
        for p in path[1:-1]:
            if p in owner:
                bad.append(f"component {eid} runs through N{owner[p]}'s point {p}")
            if p in interior and interior[p] != eid:
                bad.append(f"components {interior[p]} and {eid} cross at {p}")
            interior[p] = eid

    bad += _crossing_diagonals(state)
    return bad


def _crossing_diagonals(state):
    """The rule the orthogonal model never needed: a cell's two diagonals
    cross at its centre without sharing a grid point, so a cell may carry at
    most one of them."""
    bad, used = [], {}
    runs = [(f"N{node}", pts) for node, pts in state.bars.items()]
    runs += [(f"component {eid}", path) for eid, path in state.paths.items()]
    for who, points in runs:
        for p, q in _steps(points):
            if p[0] == q[0] or p[1] == q[1]:
                continue
            cell = (min(p[0], q[0]), min(p[1], q[1]))
            if cell in used:
                other, op, oq = used[cell]
                if {p, q} != {op, oq}:
                    bad.append(f"{other} and {who} cross inside cell {cell}")
            used[cell] = (who, p, q)
    return bad


def _pieces(pts):
    remaining, count = set(pts), 0
    while remaining:
        count += 1
        stack = [remaining.pop()]
        while stack:
            x, y = stack.pop()
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1),
                      (x + 1, y + 1), (x + 1, y - 1), (x - 1, y + 1), (x - 1, y - 1)):
                if q in remaining:
                    remaining.discard(q)
                    stack.append(q)
    return count


# --------------------------------------------------------------------------
# scoring
# --------------------------------------------------------------------------

def _length(state):
    """Geometric drawn length. A diagonal is sqrt(2) long, not 1 - counting it
    as a single step would make the search prefer diagonals for their own
    sake, and the goal here is a tighter drawing, not a slanted one."""
    total = 0.0
    for run in list(state.bars.values()) + list(state.paths.values()):
        for p, q in _steps(run):
            total += DIAG if (p[0] != q[0] and p[1] != q[1]) else 1.0
    return total


def _score(state, cons):
    """(unmet constraints, area, bar cells, drawn length), compared in order.

    Bar cells rank above wire length on purpose: that is what "a node with
    more than three wires should look like a star" means numerically.
    Collapsing a bar into a hub trades cheap bar cells for slightly longer
    diagonal wire, so an objective that only counted total length refused it -
    which is why hubs only appeared where they happened to be shorter anyway.

    Area still outranks both, so a hub can never cost a bigger grid.
    """
    width, height = state.extent()
    unmet = 0
    if cons is not None and not cons.is_empty():
        bars = {k: v for k, v in state.bars.items() if v}
        _lines, missing = _constraint_report(cons, bars, width, height)
        unmet = len(missing)
    bar_cells = sum(len(pts) for pts in state.bars.values())
    return (unmet, width * height, bar_cells, round(_length(state), 6))


# --------------------------------------------------------------------------
# moves
# --------------------------------------------------------------------------

def _rebuild_bars(state, diagonal_regions):
    """Every bar becomes the minimal run covering the endpoints that sit on
    it. This is what turns a slanted endpoint into a shorter bar - the trim
    falls out rather than being a separate move."""
    for node, pts in state.bars.items():
        attached = [state.paths[eid][i] for (eid, i) in state.endpoints_of(node)]
        if not attached:
            continue
        if diagonal_regions and len({y for (_x, y) in attached}) > 1:
            continue                      # a folded bar owns its own shape
        row = attached[0][1]
        if any(y != row for (_x, y) in attached):
            continue
        lo = min(x for (x, _y) in attached)
        hi = max(x for (x, _y) in attached)
        state.bars[node] = [(x, row) for x in range(lo, hi + 1)]


def _fit_window(group, lo, hi):
    """Assign this group of wires a column on the bar, inside [lo, hi].

    `group` is [(far_x, eid, index), ...] for wires leaving the bar in one
    direction - all up, or all down. Returns {eid: column} or None if they do
    not fit.

    Sorted by far_x and assigned monotonically non-decreasing (strictly
    increasing where far_x ties), which is what keeps the whole thing legal in
    one stroke:

      - no two of these wires cross, since crossing means their offsets take
        opposite signs
      - no two land on the same grid edge, since (column, far) pairs stay
        distinct
      - no cell ends up with both its diagonals, since that needs the column
        to fall while far_x rises

    Taking the leftmost legal column each time is optimal for feasibility: any
    solution can be shifted left to this one without breaking the order.
    """
    out = {}
    prev_col = prev_far = None
    for far_x, eid, _i in sorted(group):
        low = max(lo, far_x - 1)
        if prev_col is not None:
            low = max(low, prev_col + (1 if far_x == prev_far else 0))
        if low > min(hi, far_x + 1):
            return None
        out[eid] = low
        prev_col, prev_far = low, far_x
    return out


def _assign_node(state, node, lo, hi):
    """Place all of one node's endpoints inside [lo, hi]. Mutates only on
    success, so a caller can try windows until one fits."""
    pts = state.bars.get(node)
    if not pts:
        return False
    row = pts[0][1]
    if any(y != row for (_x, y) in pts):
        return False
    up, down = [], []
    for (eid, i) in state.endpoints_of(node):
        path = state.paths[eid]
        far = path[1] if i == 0 else path[-2]
        if far[1] == row:
            return False
        (up if far[1] < row else down).append((far[0], eid, i))
    cols = _fit_window(up, lo, hi)
    below = _fit_window(down, lo, hi)
    if cols is None or below is None:
        return False
    cols.update(below)
    for eid, col in cols.items():
        idx = 0 if state.ends[eid][0] == node else len(state.paths[eid]) - 1
        state.paths[eid][idx] = (col, row)
    return True


def _refit(state, node):
    """Re-place a node's endpoints in the narrowest window that still works,
    near where it already sits. Used after a neighbour moves out from under
    it."""
    pts = state.bars.get(node)
    if not pts:
        return True
    lo0 = min(x for (x, _y) in pts)
    hi0 = max(x for (x, _y) in pts)
    # Narrowest first, so a neighbour that can tighten does. Cutting this down
    # to a handful of shifts halved the runtime but cost about 3% of the area,
    # and per drawing the difference is a second - so the wider search stays
    # and the test suite carries smaller corpora instead.
    for width in range(1, hi0 - lo0 + 4):
        for lo in range(lo0 - 2, hi0 + 3):
            if _assign_node(state, node, lo, lo + width - 1):
                return True
    return False


def _translate_node(state, node, shift):
    """Slide one whole node sideways - its bar and every endpoint on it - then
    re-place its neighbours around the new position.

    Neither of the other moves can do this. _repack_node holds the far
    endpoints fixed, and _repack_pair only handles a pair whose wires all run
    between the two of them. But a node fanning three wires into one point
    cannot move on its own at all: the wire reaching it from two columns away
    would become a two-column step. Its neighbour has to come with it, which
    is what re-fitting afterwards does.
    """
    pts = state.bars.get(node)
    if not pts or any(y != pts[0][1] for (_x, y) in pts):
        return None

    out = state.copy()
    out.bars[node] = [(x + shift, y) for (x, y) in out.bars[node]]
    for (eid, i) in out.endpoints_of(node):
        x, y = out.paths[eid][i]
        out.paths[eid][i] = (x + shift, y)

    neighbours = set()
    for eid, (a, b) in out.ends.items():
        if a == node:
            neighbours.add(b)
        elif b == node:
            neighbours.add(a)
    for other in sorted(neighbours):
        if not _refit(out, other):
            return None
    _rebuild_bars(out, False)
    return _compact(out)


def _repack_node(state, node, width, diagonal_regions):
    """Re-assign every wire endpoint on one node's bar at once, into a window
    `width` columns wide - the move that actually makes a star.

    It has to be all of them together. A node sitting on a 3-cell bar that
    could sit on 2 gets there only if its endpoints move as a group; shifting
    any single one shortens nothing, so a one-at-a-time search rejects every
    step and never reaches the better arrangement.

    Six wires is the ceiling for a single-point hub, and it is a property of
    the layering rather than of this move: every neighbour sits on the row
    above or below, so a point has three ways up (NW, N, NE) and three down.
    """
    pts = state.bars.get(node)
    if not pts or len(pts) <= width:
        return None
    row = pts[0][1]
    if any(y != row for (_x, y) in pts):
        return None                        # already folded; leave it alone

    up, down = [], []
    for (eid, i) in state.endpoints_of(node):
        path = state.paths[eid]
        far = path[1] if i == 0 else path[-2]
        if far[1] == row:
            return None                    # sideways wire; not handled here
        (up if far[1] < row else down).append((far[0], eid, i))
    if not up and not down:
        return None

    far_xs = [f for (f, _e, _i) in up + down]
    best = None
    for lo in range(min(far_xs) - 1, max(far_xs) + 2 - width + 1):
        hi = lo + width - 1
        cols = _fit_window(up, lo, hi)
        if cols is None:
            continue
        down_cols = _fit_window(down, lo, hi)
        if down_cols is None:
            continue
        cols.update(down_cols)

        out = state.copy()
        for (eid, i) in out.endpoints_of(node):
            path = out.paths[eid]
            path[i] = (cols[eid], row)
            neighbour = path[1] if i == 0 else path[-2]
            if not _step_ok(path[i], neighbour):
                break
        else:
            _rebuild_bars(out, diagonal_regions)
            cand = _compact(out)
            if best is None:
                best = cand
    return best


def _staircase(k, lu, wu, lv, wv):
    """The k wires of a bundle, as (upper column, lower column) pairs.

    A bundle does not need a column per wire on both sides. The wires form a
    monotone staircase - each one advances either the upper side or the lower
    - so k wires fit in `wu + wv = k + 1` columns total, and both bars can be
    about half what a ladder costs. Returns None if the widths cannot carry k.

    Advancing whichever side is currently behind is what keeps every wire
    within one column of its partner, which is what makes it a legal
    45-degree step.
    """
    if wu + wv - 1 != k:
        return None
    b, t = lu, lv
    if abs(b - t) > 1:
        return None
    out = []
    for i in range(k):
        out.append((b, t))
        if i == k - 1:
            break
        # advance the side that has further to go, preferring to close the gap
        can_b, can_t = b < lu + wu - 1, t < lv + wv - 1
        if can_b and (not can_t or b < t):
            b += 1
        elif can_t:
            t += 1
        else:
            return None
        if abs(b - t) > 1:
            return None
    if (b, t) != (lu + wu - 1, lv + wv - 1):
        return None
    return out


def _repack_pair(state, u, v, wu, wv, lu, lv):
    """Re-lay the bundle between two bars, moving *both* ends at once.

    _repack_node can only ever narrow one side of a bundle: it holds every far
    endpoint fixed, so the partner bar pins it at full width. Laying the wires
    as a staircase and moving both bars together is what actually collapses a
    ladder - five wires drop from 5+5 cells to 3+3.

    Scoped to pairs where all of u's wires in v's direction go to v and all of
    v's wires toward u go to u. Wires in the same direction to other nodes
    would have to interleave with the staircase, which is a harder assignment;
    those pairs fall back to the per-node repack.
    """
    pts_u, pts_v = state.bars.get(u), state.bars.get(v)
    if not pts_u or not pts_v:
        return None
    row_u, row_v = pts_u[0][1], pts_v[0][1]
    if row_u >= row_v or any(y != row_u for (_x, y) in pts_u) \
            or any(y != row_v for (_x, y) in pts_v):
        return None

    bundle, other_u = [], []
    for (eid, i) in state.endpoints_of(u):
        path = state.paths[eid]
        far = path[1] if i == 0 else path[-2]
        if far[1] > row_u:                       # heading down, toward v
            if state.ends[eid][0] != v and state.ends[eid][1] != v:
                return None                      # down, but not to v
            if len(path) != 2:
                return None                      # bends; leave it alone
            bundle.append((eid, i))
        else:
            other_u.append((far[0], eid, i))
    other_v = []
    for (eid, i) in state.endpoints_of(v):
        path = state.paths[eid]
        far = path[1] if i == 0 else path[-2]
        if far[1] < row_v:                       # heading up, toward u
            if (eid, 0) not in bundle and (eid, len(path) - 1) not in bundle:
                return None
        else:
            other_v.append((far[0], eid, i))
    if len(bundle) < 2:
        return None

    steps = _staircase(len(bundle), lu, wu, lv, wv)
    if steps is None:
        return None
    if _fit_window(other_u, lu, lu + wu - 1) is None:
        return None
    if _fit_window(other_v, lv, lv + wv - 1) is None:
        return None

    out = state.copy()
    cols_u = _fit_window(other_u, lu, lu + wu - 1)
    cols_v = _fit_window(other_v, lv, lv + wv - 1)
    for (eid, _i), (bu, bv) in zip(sorted(bundle), steps):
        path = out.paths[eid]
        top, bot = (0, 1) if path[0][1] == row_u else (1, 0)
        path[top] = (bu, row_u)
        path[bot] = (bv, row_v)
    for eid, col in cols_u.items():
        idx = 0 if out.ends[eid][0] == u else len(out.paths[eid]) - 1
        out.paths[eid][idx] = (col, row_u)
    for eid, col in cols_v.items():
        idx = 0 if out.ends[eid][0] == v else len(out.paths[eid]) - 1
        out.paths[eid][idx] = (col, row_v)

    for eid, path in out.paths.items():
        for p, q in _steps(path):
            if not _step_ok(p, q):
                return None
    _rebuild_bars(out, False)
    return _compact(out)


def _straighten(state, eid, i):
    """Pull one endpoint into line with its partner, so a slanted wire becomes
    a straight one.

    _fit_window takes the leftmost legal column for each wire, which is what
    makes it optimal for *feasibility* - but it also leans every wire into a
    diagonal even where a vertical would have fitted. A diagonal is sqrt(2)
    long against 1, so straightening is free ink. It only happens when it
    costs nothing above it in the ordering: if reaching the partner's column
    would widen the bar, bar cells outrank length and the slant stays, which
    is what keeps a star's wires fanned out.
    """
    path = state.paths[eid]
    if len(path) < 2:
        return None
    p = path[i]
    far = path[1] if i == 0 else path[-2]
    if p[0] == far[0] or p[1] == far[1]:
        return None
    out = state.copy()
    out.paths[eid][i] = (far[0], p[1])
    _rebuild_bars(out, False)
    return _compact(out)


def _fold_bar_end(state, node, side, direction):
    """diagonal_regions only: let the end cell of a bar step diagonally
    instead of running flat, so a node can reach a component on the next row
    without spending a horizontal cell."""
    pts = state.bars.get(node)
    if not pts or len(pts) < 2:
        return None
    end = pts[0] if side == "left" else pts[-1]
    inner = pts[1] if side == "left" else pts[-2]
    if end[1] != inner[1]:
        return None                        # already folded
    moved = (end[0], end[1] + direction)

    out = state.copy()
    out.bars[node] = ([moved] + pts[1:]) if side == "left" else (pts[:-1] + [moved])
    for (eid, i) in out.endpoints_of(node):
        path = out.paths[eid]
        if path[i] != end:
            continue
        neighbour = path[1] if i == 0 else path[-2]
        if neighbour == moved:
            # the wire would double back onto the bar; drop that step instead
            if len(path) <= 2:
                return None
            del path[0 if i == 0 else -1]
            continue
        if not _step_ok(moved, neighbour):
            return None
        path[i] = moved
    return _compact(out)


# --------------------------------------------------------------------------
# exact compaction
#
# This is the part that matters. The orthogonal stage writes its placement
# problem as difference constraints - "B starts at least one column after A
# ends" - and solves it by longest path, which is the exact minimum for the
# current left-to-right order. The octilinear pass used to nudge things a
# column at a time instead, and every case it got wrong was a coordinated
# change that no single nudge expressed: a bundle three columns out of place,
# a node that could only move if its neighbour moved too. Searching harder
# does not help - a plateau-crossing search with 4,000 evaluations gained one
# bar cell - because the plateau is the wrong thing to walk.
#
# The octilinear model adds exactly one thing to the orthogonal constraint
# system: a wire's two endpoint columns may differ by one rather than being
# equal, and |b - t| <= 1 is two difference constraints. Everything else was
# already one. So the same solver applies, and answers the whole class at
# once.
# --------------------------------------------------------------------------

def _solve(n_vars, constraints):
    """Minimal non-negative solution of x[b] - x[a] >= w, by Bellman-Ford.

    Deliberately not visibility.py's solver. That one condenses strongly
    connected components into a single value, which is right for the
    orthogonal stage because every cycle there is zero-weight and genuinely
    means "these two are equal". Here the octilinear step `|top - bot| <= 1`
    is a two-cycle of weight -1, meaning "within one column of each other" -
    condensing it welds a wire's two ends together and flattens every
    staircase back into a vertical ladder, which is exactly what it did.

    Bellman-Ford handles negative weights directly: relax every constraint
    until nothing moves, and a relaxation still possible after n passes means
    a positive cycle, which is genuinely infeasible.
    """
    val = [0] * n_vars
    for _ in range(n_vars):
        changed = False
        for (a, b, w) in constraints:
            if val[a] + w > val[b]:
                val[b] = val[a] + w
                changed = True
        if not changed:
            return val
    for (a, b, w) in constraints:
        if val[a] + w > val[b]:
            return None                    # positive cycle: infeasible
    return val


def _axis_vars(state, axis):
    """A variable for every coordinate that can move on this axis.

    Bars get one per end; a wire gets one per row it touches, since an
    octilinear wire may sit at a different column on each row it passes
    through. `axis` picks which coordinate of a point is the variable.
    """
    idx = 0 if axis == "x" else 1
    var = {}

    def add(key):
        if key not in var:
            var[key] = len(var)
        return var[key]

    for node in sorted(state.bars):
        add(("bar", node, "lo"))
        add(("bar", node, "hi"))
    for eid in sorted(state.paths):
        for k in range(len(state.paths[eid])):
            add(("wire", eid, k))
    return var, idx


def compact_x(state, cons):
    """Exact minimum-width placement for the current ordering.

    Freezes two discrete things and solves the rest exactly:

      * the left-to-right order within each row, which is what turns "pass
        left of or right of this bar" into a plain longest-path problem - the
        same trick the orthogonal compaction uses
      * the staircase pattern in each row gap. Two wires in a gap must not
        collapse onto the same grid edge, and "not both equal" is a
        disjunction, not a difference constraint. The drawing in hand already
        says which of the two ends advances between consecutive wires, so
        requiring just that side to advance keeps every wire distinct. The
        pattern is known good, so the solve can only tighten it.
    """
    if any(len({y for (_x, y) in pts}) > 1 for pts in state.bars.values()):
        return None                        # a folded bar; not modelled here
    var, _idx = _axis_vars(state, "x")
    cons_list = []

    def V(key):
        return var[key]

    # a wire moves at most one column per row it crosses
    for eid, path in state.paths.items():
        for k in range(len(path) - 1):
            a, b = V(("wire", eid, k)), V(("wire", eid, k + 1))
            cons_list.append((a, b, -1))
            cons_list.append((b, a, -1))

    # every endpoint sits within its bar, and the bar is ordered
    for node, pts in state.bars.items():
        lo, hi = V(("bar", node, "lo")), V(("bar", node, "hi"))
        cons_list.append((lo, hi, 0))
        for (eid, i) in state.endpoints_of(node):
            w = V(("wire", eid, i))
            cons_list.append((lo, w, 0))
            cons_list.append((w, hi, 0))

    # separation within each row, in the order the drawing already has
    for _row, objs in _row_objects(state).items():
        objs.sort(key=lambda o: o[0])
        for k in range(len(objs) - 1):
            right_of_first = objs[k][2]
            left_of_next = objs[k + 1][1]
            cons_list.append((V(right_of_first), V(left_of_next), 1))

    # keep each row gap's wires distinct - see the docstring
    for _gap, wires in _gap_wires(state).items():
        wires.sort(key=lambda w: (w[0], w[1]))
        for k in range(len(wires) - 1):
            top_a, bot_a, ea, ta, ba = wires[k]
            top_b, _bot_b, eb, tb, bb = wires[k + 1]
            advance_top = 1 if top_b > top_a else 0
            cons_list.append((V(("wire", ea, ta)), V(("wire", eb, tb)), advance_top))
            cons_list.append((V(("wire", ea, ba)), V(("wire", eb, bb)), 1 - advance_top))

    sol = _solve(len(var), cons_list)
    if sol is None:
        return None
    return _apply_axis(state, var, sol, "x")


def compact_y(state, cons):
    """Exact minimum-height row assignment for the current vertical order.

    The missing axis. Every other octilinear move is horizontal, so after the
    bars narrow, the vertical constraints the orthogonal stage derived are
    stale: two bars that used to sit above one another and force a row between
    them may no longer overlap in columns at all. Nothing re-derived them,
    which is how a node ended up alone on a row that could have been merged.

    A wire needs at least as many rows as its two ends are columns apart -
    it can close one column per row - so `Y(below) - Y(above) >= max(1, |dc|)`.
    That is a difference constraint like the rest.
    """
    if any(len({y for (_x, y) in pts}) > 1 for pts in state.bars.values()):
        return None
    nodes = sorted(state.bars)
    if not nodes:
        return None
    idx = {v: i for i, v in enumerate(nodes)}
    rows = state.rows()
    spans = {v: (min(x for (x, _y) in pts), max(x for (x, _y) in pts))
             for v, pts in state.bars.items()}

    cons_list = []
    for eid, path in state.paths.items():
        u, v = state.ends[eid]
        if u not in rows or v not in rows or rows[u] == rows[v]:
            return None
        above, below = (u, v) if rows[u] < rows[v] else (v, u)
        col_u, col_v = path[0][0], path[-1][0]
        ca, cb = (col_u, col_v) if above == u else (col_v, col_u)
        cons_list.append((idx[above], idx[below], max(1, abs(ca - cb))))

    for i, u in enumerate(nodes):
        lu, hu = spans[u]
        for v in nodes[i + 1:]:
            lv, hv = spans[v]
            if hu < lv or hv < lu:
                continue                   # no column overlap: may share a row
            if rows[u] < rows[v]:
                cons_list.append((idx[u], idx[v], 1))
            elif rows[v] < rows[u]:
                cons_list.append((idx[v], idx[u], 1))

    sol = _solve(len(nodes), cons_list)
    if sol is None:
        return None
    new_row = {v: sol[idx[v]] for v in nodes}
    if new_row == rows:
        return None

    out = state.copy()
    out.bars = {v: [(x, new_row[v]) for (x, _y) in pts]
                for v, pts in state.bars.items()}
    for eid, path in state.paths.items():
        u, v = state.ends[eid]
        rebuilt = _rebuild_path(path[0][0], new_row[u], path[-1][0], new_row[v])
        if rebuilt is None:
            return None
        out.paths[eid] = rebuilt
    return out


def _rebuild_path(col_a, row_a, col_b, row_b):
    """A wire between two rows, closing its column difference one row at a
    time. None if the rows are too close to cover the columns."""
    steps = abs(row_b - row_a)
    if steps == 0 or steps < abs(col_b - col_a):
        return None
    dr = 1 if row_b > row_a else -1
    dc = (1 if col_b > col_a else -1) if col_b != col_a else 0
    out = [(col_a, row_a)]
    col, row = col_a, row_a
    for _ in range(steps):
        row += dr
        if col != col_b:
            col += dc
        out.append((col, row))
    return out


def _row_objects(state):
    """Per row, the things that must not overlap, as
    (current left position, left-edge variable, right-edge variable).

    A bar is one object spanning lo..hi. A wire contributes only the points
    where it *passes through* a row - its endpoints are already inside a bar,
    so constraining them again would push the bar off its own wire.
    """
    out = {}
    for node, pts in state.bars.items():
        row = pts[0][1]
        lo = min(x for (x, _y) in pts)
        out.setdefault(row, []).append(
            (lo, ("bar", node, "lo"), ("bar", node, "hi")))
    for eid, path in state.paths.items():
        for k in range(1, len(path) - 1):
            x, y = path[k]
            key = ("wire", eid, k)
            out.setdefault(y, []).append((x, key, key))
    return out


def _gap_wires(state):
    """Per pair of adjacent rows, the wire segments crossing it, as
    (top column, bottom column, edge id, top index, bottom index).

    Both indices are carried because a path may be stored running upward or
    downward - the step's first point is the top for one and the bottom for
    the other. Assuming one of them silently swapped half the constraints and
    flattened every staircase back into a ladder.
    """
    out = {}
    for eid, path in state.paths.items():
        for k in range(len(path) - 1):
            (x1, y1), (x2, y2) = path[k], path[k + 1]
            if y1 == y2:
                continue
            gap = min(y1, y2)
            if y1 < y2:
                out.setdefault(gap, []).append((x1, x2, eid, k, k + 1))
            else:
                out.setdefault(gap, []).append((x2, x1, eid, k + 1, k))
    return out


def _apply_axis(state, var, sol, axis):
    out = state.copy()
    for node, pts in state.bars.items():
        row = pts[0][1]
        lo = sol[var[("bar", node, "lo")]]
        hi = sol[var[("bar", node, "hi")]]
        out.bars[node] = [(x, row) for x in range(lo, hi + 1)]
    for eid, path in state.paths.items():
        out.paths[eid] = [(sol[var[("wire", eid, k)]], y)
                          for k, (_x, y) in enumerate(path)]
    return out


def _apply_pins(state, cons):
    """Widen a pinned bar back out to its border, where the cells are free.

    Without this a node pinned to *both* borders can never be repacked: its
    bar is the width of the drawing by definition, so narrowing it loses a pin
    and the move is refused - before the rest of the drawing has had a chance
    to narrow around it. Re-widening afterwards breaks that deadlock, and it
    mirrors what _apply_constraints already does for the orthogonal layout.

    Only ever widens, never moves anything else, and the result is validated
    like any other candidate.
    """
    if cons is None or cons.is_empty():
        return state
    width, _height = state.extent()
    taken = {p for pts in state.bars.values() for p in pts}
    taken |= {p for path in state.paths.values() for p in path}

    for side, v in cons.items():
        pts = state.bars.get(v)
        if not pts or side == "bottom":
            continue
        row = pts[0][1]
        if any(y != row for (_x, y) in pts):
            continue
        lo = min(x for (x, _y) in pts)
        hi = max(x for (x, _y) in pts)
        if side == "left":
            wanted = range(lo - 1, -1, -1)
        else:
            wanted = range(hi + 1, width)
        run = []
        for x in wanted:
            if (x, row) in taken:
                break
            run.append((x, row))
        if not run:
            continue
        if (side == "left" and min(x for (x, _y) in run) != 0) or \
           (side == "right" and max(x for (x, _y) in run) != width - 1):
            continue                       # would not actually reach the border
        state.bars[v] = sorted(set(pts) | set(run))
        taken |= set(run)
    return state


def _normalise(state):
    """Shift the drawing back so its lowest column and row are 0.

    A repack window may legitimately start at `far_x - 1`, which is -1 when
    the wire is already at the left edge, and sliding a component left does
    the same. Nothing else notices: `extent` reports `max + 1` as the width,
    so a drawing hanging off the left simply reported a width smaller than it
    was, and points landed outside the grid it claimed. Normalising here -
    where every move already ends - fixes all of them at once, and is why a
    move is free to build a candidate that is briefly off-origin.
    """
    pts = [p for pts in state.bars.values() for p in pts]
    pts += [p for path in state.paths.values() for p in path]
    dx = min(x for (x, _y) in pts)
    dy = min(y for (_x, y) in pts)
    if dx == 0 and dy == 0:
        return state
    state.bars = {k: [(x - dx, y - dy) for (x, y) in v] for k, v in state.bars.items()}
    state.paths = {k: [(x - dx, y - dy) for (x, y) in v] for k, v in state.paths.items()}
    return state


def _compact(state):
    """Close up every row and column the move just emptied.

    Folded into the moves rather than left as a separate candidate: sliding a
    bar end costs a little wire length and only repays it when the emptied
    column disappears. Scored one round apart, the slide looks like a loss and
    is rejected, so the drawing never reaches the smaller grid on the far side.
    """
    state = _normalise(state)
    xs, ys = set(), set()
    for run in list(state.bars.values()) + list(state.paths.values()):
        for (x, y) in run:
            xs.add(x)
            ys.add(y)
    width, height = state.extent()
    if len(xs) == width and len(ys) == height:
        return state

    # Every step moves at most one column, so nothing can span an empty one -
    # which means all the empty lines can be squeezed out in a single
    # renumbering instead of dropping one and rescanning, as this used to do.
    # That rescan was most of the cost of a candidate.
    col = {x: i for i, x in enumerate(sorted(xs))}
    row = {y: i for i, y in enumerate(sorted(ys))}
    state.bars = {k: [(col[x], row[y]) for (x, y) in v]
                  for k, v in state.bars.items()}
    state.paths = {k: [(col[x], row[y]) for (x, y) in v]
                   for k, v in state.paths.items()}
    return state


def _drop_line(state, value, axis):
    """Remove an empty row or column and close the gap. Steps never span more
    than one column or row, so an empty line cannot have anything crossing
    it - but the result is validated anyway."""
    idx = 0 if axis == "col" else 1
    for run in list(state.bars.values()) + list(state.paths.values()):
        for p in run:
            if p[idx] == value:
                return None

    def shift(p):
        return (p[0] - 1, p[1]) if axis == "col" and p[0] > value else \
               (p[0], p[1] - 1) if axis == "row" and p[1] > value else p

    out = state.copy()
    out.bars = {k: [shift(p) for p in v] for k, v in out.bars.items()}
    out.paths = {k: [shift(p) for p in v] for k, v in out.paths.items()}
    return out


def _solve_both(state, cons, rounds=6):
    """Compact exactly on both axes, alternating to a fixpoint.

    They feed each other: narrower bars free two nodes to share a row, and
    merged rows let wires that were sloping become straight, which narrows the
    bars again. Each pass is only kept when it validates and scores better, so
    the state handed in is always the floor.
    """
    best = _apply_pins(_compact(state.copy()), cons)
    best_score = _score(best, cons)
    for _ in range(rounds):
        improved = False
        for solve in (compact_x, compact_y):
            cand = solve(best, cons)
            if cand is None:
                continue
            cand = _apply_pins(_compact(cand), cons)
            if _problems(cand, False):
                continue
            score = _score(cand, cons)
            if score < best_score:
                best, best_score, improved = cand, score, True
        if not improved:
            break
    return best


def _refine(state, cons, diagonal_regions):
    """Propose, validate, keep if better - the same loop the orthogonal
    compaction uses. The drawing handed in is already valid and is the floor,
    so this can improve a drawing but never break one."""
    # Solve the starting drawing before anything else: the orthogonal layout
    # it comes from was compacted under stricter rules, so the exact
    # octilinear solve usually tightens it on its own.
    seeded = _solve_both(state, cons)
    if not _problems(seeded, diagonal_regions) and \
            _score(seeded, cons) < _score(state, cons):
        state = seeded

    best = state
    best_score = _score(best, cons)

    for _round in range(12):
        improved = False
        for raw in _candidates(best, diagonal_regions):
            if raw is None:
                continue
            # Every candidate is a *discrete* proposal - which cell a wire
            # leaves from, the shape of a staircase, which row a node is on.
            # Where things actually end up is decided exactly, by the solve,
            # rather than by where the move happened to put them.
            # One pass per axis while comparing candidates - enough to place a
            # proposal fairly, and the full alternation on every one of the
            # hundreds of candidates a round is most of the runtime. The
            # winner gets the full treatment below.
            cand = _solve_both(raw, cons, rounds=1)
            if cand.bars == best.bars and cand.paths == best.paths:
                continue                   # no-op; skip the validation cost
            cand = _apply_pins(_compact(cand), cons)
            if _problems(cand, diagonal_regions):
                continue
            score = _score(cand, cons)
            if score < best_score:
                best, best_score, improved = cand, score, True
        if improved:
            # The round's winner gets the axes alternated to a fixpoint:
            # narrower bars free two nodes to share a row, merged rows let
            # sloping wires straighten, and that narrows the bars again.
            settled = _solve_both(best, cons)
            if not _problems(settled, diagonal_regions) and \
                    _score(settled, cons) < best_score:
                best, best_score = settled, _score(settled, cons)
        else:
            break
    return best


def _candidates(state, diagonal_regions):
    for node in sorted(state.bars):
        # Narrowest first, but offer a few widths rather than only the
        # tightest: the smallest hub that fits geometrically can still be
        # refused for a reason this move cannot see - a node pinned to the
        # left border loses that pin if its hub does not reach column 0 - and
        # the next width up is often both legal and an improvement.
        offered = 0
        for width in range(1, len(state.bars[node])):
            cand = _repack_node(state, node, width, diagonal_regions)
            if cand is not None:
                yield cand
                offered += 1
                if offered == 3:
                    break
        for shift in (-1, 1):
            yield _translate_node(state, node, shift)
        if diagonal_regions:
            for side in ("left", "right"):
                for direction in (-1, 1):
                    yield _fold_bar_end(state, node, side, direction)
    for (u, v), k in sorted(_bundles(state).items()):
        # Narrowest first. k wires need wu + wv = k + 1, so the tightest pair
        # of widths is the balanced one; wider offsets are still offered
        # because a border pin can rule the tightest out.
        low = -(-(k + 1) // 2)
        for wu in range(low, min(low + 3, k + 1)):
            wv = k + 1 - wu
            if wv < 1 or abs(wu - wv) > 2:
                continue
            for lu in _offsets(state, u, wu):
                for lv in (lu - 1, lu, lu + 1):
                    yield _repack_pair(state, u, v, wu, wv, lu, lv)

    # Only moves that change the *structure* are worth proposing. Pure
    # translation used to be a move of its own; the exact solve now does it
    # optimally, so proposing it was work for nothing. Dropping empty lines
    # likewise happens inside every solve.
    for eid in sorted(state.paths):
        for i in (0, len(state.paths[eid]) - 1):
            yield _straighten(state, eid, i)


def _bundles(state):
    """{(upper node, lower node): wire count} for every pair joined by two or
    more wires - the ladders worth re-laying as a staircase."""
    rows = state.rows()
    counts = {}
    for eid, (a, b) in state.ends.items():
        if a not in rows or b not in rows or rows[a] == rows[b]:
            continue
        pair = (a, b) if rows[a] < rows[b] else (b, a)
        counts[pair] = counts.get(pair, 0) + 1
    return {pair: k for pair, k in counts.items() if k >= 2}


def _offsets(state, node, width):
    """Left edges worth trying for a bar of this width - anywhere across where
    it already sits, plus a column either side."""
    pts = state.bars[node]
    lo = min(x for (x, _y) in pts)
    hi = max(x for (x, _y) in pts)
    return range(lo - 1, max(lo, hi - width + 1) + 2)


# --------------------------------------------------------------------------
# entry point
# --------------------------------------------------------------------------

def _refine_candidate(candidate, constraints, diagonal_regions):
    """Refine one orthogonal drawing, if the moves here can start from it.

    Returns (state, the candidate, refined?) so the caller compares finished
    drawings rather than starting points, or None for a drawing with nothing
    in it.

    A candidate the moves cannot start from is **still returned**, unrefined.
    `_problems` asks for every bar on one row because that is what the moves
    assume, not because a drawing with a corner in it is invalid - every
    orthogonal drawing is a valid octilinear one. Discarding such a candidate
    let a worse one win: a Wheatstone bridge draws 3x3 orthogonally with its
    bridge arm arced over the row, which puts a riser in two regions, and
    throwing that drawing away left only a 4x4 to refine, which came out 3x4
    - an octilinear drawing larger than the orthogonal one it started from.
    """
    _grid, blobs, routed, _report = candidate
    if not routed:
        return None
    state = _from_orthogonal(blobs, routed)
    if _problems(state, diagonal_regions):
        return state, candidate, False

    state = _refine(state, constraints, False)
    if diagonal_regions:
        # More moves can still land in a worse local optimum: an early fold
        # that shortens a wire can block a later change that would have shrunk
        # the grid, and area outranks length. So refine both ways and keep the
        # better - the flag should never cost anything to turn on.
        folded = _refine(state, constraints, True)
        if _score(folded, constraints) < _score(state, constraints):
            state = folded
    return state, candidate, True


def build_octilinear_layout(n, edges, constraints=None, diagonal_regions=False):
    """Same signature and return shape as build_orthogonal_layout, so the two
    are interchangeable to main.py and render_svg.

    Returns (Grid, {node: Blob}, [RoutedEdge], report). The report carries the
    usual constraint lines and warnings, plus "diagonals": how many component
    steps ended up at 45 degrees.

    Every orthogonal candidate is refined and the best kept, rather than only
    the one that wins on the orthogonal score. The two rankings disagree,
    because none of the moves here can touch a horizontal component: a drawing
    with one is smaller to start with and then cannot be improved, so the
    better orthogonal drawing can be the worse thing to refine. A five-spoke
    star is the smallest case - contracting a spoke saves it a bar cell and
    costs it the single-point hub that makes it a star.
    """
    best = None
    for candidate in orthogonal_candidates(n, edges, constraints):
        finished = _refine_candidate(candidate, constraints, diagonal_regions)
        if finished is None:
            continue
        if best is None or _score(finished[0], constraints) < _score(best[0], constraints):
            best = finished
    if best is None or not best[2]:
        # Nothing to refine, or the best drawing is one the moves could not
        # touch: the orthogonal drawing stands exactly as it was built, and it
        # is always a valid octilinear one.
        grid, blobs, routed, report = (best[1] if best is not None else
                                       orthogonal_candidates(n, edges, constraints)[0])
        report["diagonals"] = 0
        return grid, blobs, routed, report

    state, (_grid, _blobs, routed, report), _refined = best
    width, height = state.extent()
    new_blobs = {node: Blob(node=node, points=pts)
                 for node, pts in state.bars.items()}
    new_routed = []
    diagonals = 0
    for re in routed:
        path = state.paths[re.id]
        mid = (len(path) - 1) // 2
        new_routed.append(RoutedEdge(id=re.id, u=re.u, v=re.v, path=path,
                                     component_edge=edge_key(path[mid], path[mid + 1])))
        diagonals += sum(1 for p, q in _steps(path)
                         if p[0] != q[0] and p[1] != q[1])

    cons = constraints or Constraints()
    lines, unmet = _constraint_report(cons, state.bars, width, height)
    warnings = [w for w in report["warnings"] if "could not pin" not in w]
    warnings += [f"could not pin N{v} to the {side} border" for side, v in unmet]
    return (Grid(width=width, height=height), new_blobs, new_routed,
            {"lines": lines, "warnings": warnings, "diagonals": diagonals})
