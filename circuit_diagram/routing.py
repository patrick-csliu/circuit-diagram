"""Find the wires between parts that are all in place.

The parts are obstacles on a grid of lines: one through every pin and every wire
there is, and one at each whole unit between them. A net is joined up piece by
piece, each time along the way that costs least, and the nets are gone over again
until none can be laid better. What a way costs is how it reads:

=====================  ====================================================
length                 1 for a unit
a corner               ``BEND``
crossing another net   ``CROSS``: rather a detour of that length than one
a joint                ``JOINT``, so that a wire comes down on a dot there is
four ways at one dot   ``FOUR`` more: it can be taken for a crossing
beside something       ``CLOSE`` for a unit within ``NEAR`` of a part or wire
the ground, level      ``ABOVE`` for a unit that is not along the bottom
=====================  ====================================================

A wire never goes over a part, along another wire, or through another net's pin.
The search counts steps and not time, so the same parts get the same wires.
"""
from __future__ import annotations

import heapq
import math
import random
from collections import Counter

from .place import EPS, Placement, is_wire, pin_points
from .reading import rail
from .style import OPAMP_SIZE, STROKE, SWITCH_CONTACT

BEND, CROSS, JOINT, FOUR, CLOSE, ABOVE = 1.0, 4.0, 1.3, 1.5, 3.0, 1.5

#: How near a wire may come to the middle of a part, and how near costs more.
CLEAR, NEAR = 0.42, 0.62

#: Orders the nets are tried in, and rounds each is gone over again.
ORDERS, ROUNDS = 8, 4

#: Right, down, left, up. An edge of the grid is ``(i, j, 0)`` to the right of a
#: node or ``(i, j, 1)`` down from it.
_WAYS = ((1, 0), (0, 1), (-1, 0), (0, -1))

#: The way a wire leaves each side of a network box.
_FACES = {"right": 0, "bottom": 1, "left": 2, "top": 3}

#: A figure wider or taller than this has grid lines only round its pins, and as
#: many more, evenly spread: the grid does not grow with the numbers written.
WIDE, ROUND = 100, 3

Node = tuple[int, int]
Edge = tuple[int, int, int]


def _edge(node: Node, way: int) -> Edge:
    i, j = node
    dx, dy = _WAYS[way]
    return (i, j, way) if way < 2 else (i + dx, j + dy, way - 2)


def _end(edge: Edge) -> Node:
    i, j, d = edge
    return i + _WAYS[d][0], j + _WAYS[d][1]


def _apart(a, b, c, d) -> float:
    """The distance between the pieces of line ``a``-``b`` and ``c``-``d``."""
    def to(p, a, b):
        ux, uy = b[0] - a[0], b[1] - a[1]
        size = ux * ux + uy * uy
        t = 0.0 if size < EPS * EPS else max(0.0, min(1.0, (
            (p[0] - a[0]) * ux + (p[1] - a[1]) * uy) / size))
        return math.hypot(p[0] - a[0] - t * ux, p[1] - a[1] - t * uy)

    def turn(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    if turn(a, b, c) * turn(a, b, d) < -1e-12 and turn(c, d, a) * turn(c, d, b) < -1e-12:
        return 0.0
    return min(to(a, c, d), to(b, c, d), to(c, a, b), to(d, a, b))


def _same(p, q) -> bool:
    return abs(p[0] - q[0]) + abs(p[1] - q[1]) < EPS


class _Block:
    """The room of a part that is not a line: a rectangle, left only by a pin and
    the way that pin faces."""

    def __init__(self, rect, exits) -> None:
        self.rect = rect
        self.exits = exits                      # [(point, way)]

    def cost(self, a, b) -> float | None:
        x0, y0, x1, y1 = self.rect
        if (a[0] > x1 + EPS or b[0] < x0 - EPS
                or a[1] > y1 + EPS or b[1] < y0 - EPS):
            return 0.0
        inside = ((max(a[0], x0), max(a[1], y0)), (min(b[0], x1), min(b[1], y1)))
        if not _same(*inside):
            return None                         # it goes in, or along an edge
        way = 0 if abs(a[1] - b[1]) < EPS else 1
        for point, out in self.exits:
            if (_same(a, point) and out == way
                    or _same(b, point) and out == way + 2):
                return 0.0
        return None


class _Line:
    """The room of a part that lies along a line, from pin to pin."""

    def __init__(self, start, end, middle, reach: float, clear: float) -> None:
        self.ends = (start, end)
        self.body = middle
        self.clear = clear
        self.reach = max(reach, clear)

    def cost(self, a, b) -> float | None:
        away = _apart(a, b, *self.body)
        if away < self.clear - EPS:
            return None
        if _apart(a, b, *self.ends) < 0.02:
            # It touches the part's own wire: only at a pin, and leading off.
            on = [(p, q) for p, q in ((a, b), (b, a))
                  if any(_same(p, end) for end in self.ends)]
            if len(on) != 1:
                return None
            pin, far = on[0]
            half = ((pin[0] + far[0]) / 2, (pin[1] + far[1]) / 2)
            if min(_apart(p, p, *self.ends) for p in (far, half)) < 0.005:
                return None
            return 0.0
        return CLOSE * math.dist(a, b) if away < self.reach else 0.0


class _Slant:
    """A wire that is not level or upright: not to be touched."""

    def __init__(self, start, end) -> None:
        self.ends = (start, end)

    def cost(self, a, b) -> float | None:
        if _apart(a, b, *self.ends) >= 0.02:
            return 0.0
        return 0.0 if any(_same(p, q) for p in (a, b) for q in self.ends) else None


def _room(comp, placement: Placement):
    """What a wire has to keep clear of, for one part."""
    from .symbols import across_half, lead_stop

    p, q = ((v.x, v.y) for v in placement.endpoints())
    spec, kind = placement.spec, comp.type.name
    if spec is not None:
        pins = {n: (v.x, v.y) for n, v in pin_points(comp, placement).items()}
        c = spec.centre(comp.name)
        xs, ys = ([v[i] for v in pins.values()] for i in (0, 1))
        half = SWITCH_CONTACT
        if comp.type.art is not None:
            x0, y0, x1, y1 = comp.type.art.bounds_at(placement)
            ink = STROKE / 2                    # which reaches past its pins
            xs, ys, half = [*xs, x0 + ink, x1 - ink], [*ys, y0 + ink, y1 - ink], 0.0
        elif kind == "opamp":
            half = OPAMP_SIZE / 2
            xs, ys = [*xs, c.x - half, c.x + half], [*ys, c.y - half, c.y + half]
            half = 0.0
        # A contact is left from its middle, so its own width counts sideways
        # only.
        rect = [min(xs), min(ys), max(xs), max(ys)]
        ways = {n: _way(spec, kind, n) for n in pins}
        if half:
            i = 1 if _WAYS[ways["p"]][0] else 0
            rect[i], rect[i + 2] = rect[i] - half, rect[i + 2] + half
        return _Block(rect, [(at, ways[n]) for n, at in pins.items()])
    if placement.is_point:
        return None
    length = placement.length
    ux, uy = (q[0] - p[0]) / length, (q[1] - p[1]) / length
    if len(comp.connected_pins) == 1 or placement.hung:
        # A ground or a supply: its shape, from a little past the pin.
        wide = across_half(comp)
        rect = (comp.type.art.bounds_at(placement) if comp.type.art is not None
                else (min(p[0], q[0]) - wide * abs(uy), min(p[1], q[1]) - wide * abs(ux),
                      max(p[0], q[0]) + wide * abs(uy), max(p[1], q[1]) + wide * abs(ux)))
        x0, y0, x1, y1 = rect
        past = min(0.3, length / 2)
        if abs(ux) > EPS:
            x0, x1 = (max(x0, p[0] + past), x1) if ux > 0 else (x0, min(x1, p[0] - past))
        if abs(uy) > EPS:
            y0, y1 = (max(y0, p[1] + past), y1) if uy > 0 else (y0, min(y1, p[1] - past))
        return _Block((x0, y0, x1, y1), [])
    middle = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
    stops = lead_stop(comp)
    clear = max(CLEAR, across_half(comp) + STROKE)
    clear = min(clear, length / 2 - 2 * EPS)
    along = (max(stops) if stops else 0.8) - clear
    along = max(0.0, min(along, length / 2 - clear - 2 * EPS))
    return _Line(p, q, ((middle[0] - ux * along, middle[1] - uy * along),
                        (middle[0] + ux * along, middle[1] + uy * along)),
                 max(NEAR, clear + 0.1), clear)


def _way(spec, kind: str, pin: str) -> int:
    """The way a pin faces, on the figure."""
    if hasattr(spec, "way"):
        way = tuple(round(v) for v in spec.way(pin))
    elif kind == "opamp":
        out = 1 if spec.facing == "right" else -1
        way = {"cc": (0, -1), "ee": (0, 1), "out": (out, 0)}.get(pin, (-out, 0))
    else:
        from .switch import FACINGS
        x, y = FACINGS[spec.facing]
        way = (-x, -y) if pin == "p" else (x, y)
    return _WAYS.index(way)


class _Board:
    """The grid, with what every edge of it costs and who has it already."""

    def __init__(self, circuit, placements: dict[str, Placement],
                 boxes=()) -> None:
        from .validate import _connectivity, pieces

        groups = {net: [[(p.x, p.y) for p in g] for g in gs]
                  for net, gs in pieces(circuit, placements).items()}
        union, _, _ = _connectivity(circuit, placements)
        net_of = {}
        for net, gs in pieces(circuit, placements).items():
            for g in gs:
                net_of[union.find(g[0].key())] = net
        wires = [(name, p, net_of.get(union.find(p.start.key()), f"~{name}"))
                 for name, p in placements.items()
                 if is_wire(name, circuit) and not p.is_point]

        points = [p for gs in groups.values() for g in gs for p in g]
        points += [(v.x, v.y) for _, p, _ in wires for v in p.endpoints()]
        self.x, self.y = (self._lines(sorted(p[i] for p in points)) for i in (0, 1))
        self.groups = {net: [{self.node(p) for p in g} for g in gs]
                       for net, gs in sorted(groups.items())}
        # A wire that touches nothing is part of the net it is in line with.
        for k, (name, p, net) in enumerate(wires):
            whose = self._in_line(p, groups) if net == f"~{name}" else None
            if whose is not None:
                wires[k] = name, p, whose
                groups[whose].append([(v.x, v.y) for v in p.endpoints()])
                self.groups[whose].append(
                    {self.node((v.x, v.y)) for v in p.endpoints()})
        #: The nets with a pin at a node, and how many pins are there.
        self.nets_at: dict[Node, set[str]] = {}
        self.pins_at: Counter = Counter()
        for net, gs in self.groups.items():
            for node in {n for g in gs for n in g}:
                self.nets_at.setdefault(node, set()).add(net)
        rooms = [_Block(rect, [(at, _FACES[side]) for at, side in terminals])
                 for rect, terminals in boxes]
        for comp in circuit.placeable:
            p = placements[comp.name]
            for v in pin_points(comp, p).values():
                self.pins_at[self.node((v.x, v.y))] += 1
            room = _room(comp, p)
            if room is not None:
                rooms.append(room)

        #: The net along the bottom, and the row it has its lowest pin in.
        self.rail = rail(circuit)
        self.bottom = max((n[1] for g in self.groups.get(self.rail, ()) for n in g),
                          default=0)
        #: The edges that wires already there run along, by net.
        self.there: dict[str, set[Edge]] = {}
        own: dict[str, dict] = {}
        for _name, p, net in wires:
            a, b = ((v.x, v.y) for v in p.endpoints())
            if abs(a[0] - b[0]) > EPS and abs(a[1] - b[1]) > EPS:
                rooms.append(_Slant(a, b))
                nodes = [self.node(a), self.node(b)]
            else:
                nodes = self._along(self.node(a), self.node(b))
                self.there.setdefault(net, set()).update(
                    _between(m, n) for m, n in zip(nodes, nodes[1:]))
            for end in (nodes[0], nodes[-1]):   # nothing may cross just there
                self.nets_at.setdefault(end, set()).add(net)
            own.setdefault(net, {}).setdefault(
                union.find(p.start.key()), set()).update(nodes)
        # A wire can be joined anywhere, but not where another net goes over it.
        for net, by_piece in own.items():
            others = {n for m, es in self.there.items() if m != net
                      for e in es for n in (e[:2], _end(e))}
            for key, nodes in by_piece.items():
                for (points, mine) in zip(groups.get(net, ()),
                                          self.groups.get(net, ())):
                    if any(union.find(k) == key for k in map(_key, points)):
                        mine |= {n for n in nodes
                                 if n not in others or n in mine}
                        break

        self.cost: dict[Edge, float] = {}
        for i in range(len(self.x)):
            for j in range(len(self.y)):
                for d in (0, 1):
                    k = _end((i, j, d))
                    if k[0] >= len(self.x) or k[1] >= len(self.y):
                        continue
                    a, b = self.point((i, j)), self.point(k)
                    cost = math.dist(a, b)
                    for room in rooms:
                        more = room.cost(a, b)
                        if more is None:
                            break
                        cost += more
                    else:
                        self.cost[i, j, d] = cost
        self.beside = tuple(
            [[k for k, w in enumerate(v) if k != i and abs(w - u) < 0.5]
             for i, u in enumerate(v)] for v in (self.y, self.x))

    @staticmethod
    def _in_line(p: Placement, groups: dict) -> str | None:
        """The one net with pins on the line a loose wire is on, at both sides."""
        level = abs(p.start.y - p.end.y) < EPS
        if not level and abs(p.start.x - p.end.x) > EPS:
            return None
        along, across = (0, 1) if level else (1, 0)
        a, b = ((v.x, v.y) for v in p.endpoints())
        low, high = sorted((a[along], b[along]))
        found = []
        for net, gs in groups.items():
            on = [q[along] for g in gs for q in g if abs(q[across] - a[across]) < EPS]
            if on and min(on) < low and max(on) > high:
                found.append(net)
        return found[0] if len(found) == 1 else None

    @staticmethod
    def _lines(values: list[float]) -> list[float]:
        out: list[float] = []
        for v in values:
            if not out or v - out[-1] > 1e-4:
                out.append(v)
        low, high = math.floor(out[0]) - 2, math.ceil(out[-1]) + 2
        if high - low <= WIDE:
            whole = set(range(low, high + 1))
        else:
            whole = set(range(low, high + 1, math.ceil((high - low) / WIDE)))
            whole |= {k for v in out for k in range(
                max(low, math.floor(v) - ROUND), min(high, math.ceil(v) + ROUND) + 1)}
        return sorted(out + [float(k) for k in whole
                             if all(abs(k - v) > 0.05 for v in out)])

    def node(self, point) -> Node:
        return tuple(min(range(len(v)), key=lambda i: abs(v[i] - at))
                     for v, at in zip((self.x, self.y), point))

    def point(self, node: Node) -> tuple[float, float]:
        return self.x[node[0]], self.y[node[1]]

    @staticmethod
    def _along(a: Node, b: Node) -> list[Node]:
        way = 0 if a[1] == b[1] else 1
        step = 1 if b[way] >= a[way] else -1
        return [(k, a[1]) if way == 0 else (a[0], k)
                for k in range(a[way], b[way] + step, step)]

    def length(self, edge: Edge) -> float:
        return math.dist(self.point(edge[:2]), self.point(_end(edge)))

    def price(self, net: str, edge: Edge) -> float:
        """What an edge costs one net, whatever else is laid."""
        more = 0.0
        if edge[2] == 0:                        # of two corners, the upper one
            more = 1e-4 * edge[1] * self.length(edge)
            if net == self.rail and edge[1] != self.bottom:
                more += ABOVE * self.length(edge)
        return self.cost[edge] + more

    def parallel(self, edge: Edge) -> list[Edge]:
        """The edges that run beside this one, too near to look good."""
        i, j, d = edge
        return [(i, k, 0) if d == 0 else (k, j, 1)
                for k in self.beside[d][j if d == 0 else i]]


def _key(point) -> tuple[int, int]:
    from .place import Point
    return Point(*point).key()


def _between(a: Node, b: Node) -> Edge:
    (i, j), (k, m) = sorted((a, b))
    return (i, j, 0) if j == m else (i, j, 1)


def _join(board: _Board, net: str, laid: dict, rng):
    """The edges that join the pieces of ``net`` round what is ``laid``, or the
    piece that cannot be reached."""
    taken: dict[Edge, str] = {}
    others: dict[Node, dict[str, set[int]]] = {}
    for edges in (board.there, laid):
        for other, there in edges.items():
            if other == net:
                continue
            for e in there:
                taken[e] = other
                for node, way in ((e[:2], e[2]), (_end(e), e[2] + 2)):
                    others.setdefault(node, {}).setdefault(other, set()).add(way)
    left = [set(g) for g in board.groups[net]]
    rng.shuffle(left)
    tree, edges = left.pop(0), set()
    mine = board.there.get(net, set())
    while left:
        goal = {node: k for k, g in enumerate(left) for node in g}
        heap = [(0.0, k, node, -1, None) for k, node in enumerate(sorted(tree))]
        count = len(heap)
        came: dict = {}
        end = None
        while heap:
            so_far, _, node, way, before = heapq.heappop(heap)
            if (node, way) in came:
                continue
            came[node, way] = before
            if way >= 0 and node in goal:
                end = node, way
                break
            crossing = others.get(node)
            for turn in range(4):
                if way >= 0 and (turn == (way + 2) % 4 or crossing and turn != way):
                    continue
                e = _edge(node, turn)
                if e not in board.cost or e in taken:
                    continue
                cost = board.price(net, e)
                to = node[0] + _WAYS[turn][0], node[1] + _WAYS[turn][1]
                if ((to, turn) in came
                        or net not in board.nets_at.get(to, (net,))):
                    continue
                if way >= 0 and turn != way:
                    cost += BEND
                if way < 0:
                    out = [k for k in range(4)
                           if _edge(node, k) in edges or _edge(node, k) in mine]
                    if node not in board.pins_at:
                        cost += JOINT
                    if len(out) == 1 and (turn + 2) % 4 not in out:
                        cost += BEND
                met = others.get(to)
                if met:
                    if to in goal or len(met) > 1:
                        continue
                    [ways] = met.values()
                    if ways != {(turn + 1) % 4, (turn + 3) % 4}:
                        continue                # a corner or an end of it
                    cost += CROSS
                cost += CLOSE * board.length(e) * sum(
                    k in taken for k in board.parallel(e))
                count += 1
                heapq.heappush(heap, (so_far + cost, count, to, turn, (node, way)))
        if end is None:
            return None, min(left, key=sorted)
        reached = left.pop(goal[end[0]])
        while end is not None:
            before = came[end]
            tree.add(end[0])
            if before is not None:
                edges.add(_edge(before[0], end[1]))
            end = before
        tree |= reached
    return edges, None


def _price(board: _Board, laid: dict) -> float:
    """What the wires cost all together."""
    owner = {e: net for edges in (board.there, laid)
             for net, there in edges.items() for e in there}
    at: dict[Node, dict[str, set[int]]] = {}
    total = 0.0
    for e, net in owner.items():
        at.setdefault(e[:2], {}).setdefault(net, set()).add(e[2])
        at.setdefault(_end(e), {}).setdefault(net, set()).add(e[2] + 2)
        if e in laid.get(net, ()):
            total += board.price(net, e)
            total += CLOSE * board.length(e) / 2 * sum(
                owner.get(k, net) != net for k in board.parallel(e))
    for node, nets in at.items():
        total += CROSS * (len(nets) - 1)
        for net, ways in nets.items():
            if len(ways) == 2 and (min(ways) + 2) % 4 not in ways:
                total += BEND
            if len(ways) + board.pins_at[node] > 2:
                total += JOINT
            if len(ways) > 3:
                total += FOUR
    return total


def find(circuit, placements: dict[str, Placement], boxes=()):
    """The wires that join up every net, as ``{net: [(x1, y1, x2, y2), ...]}``,
    and for each net that has no way ``{net: (a pin's point, another's)}``.

    ``boxes`` are rectangles to keep clear of, each with its terminals and the
    sides they are on, where a wire may end.
    """
    if _whole(circuit, placements):
        return {}, {}
    board = _Board(circuit, placements, boxes)
    todo = [net for net, groups in board.groups.items() if len(groups) > 1]
    if not todo:
        return {}, {}
    rng = random.Random(1)

    def spread(net: str) -> float:
        nodes = [board.point(n) for g in board.groups[net] for n in g]
        return sum(max(p[i] for p in nodes) - min(p[i] for p in nodes)
                   for i in (0, 1))

    best, stuck = None, {}
    first = sorted(todo, key=spread)
    for k in range(ORDERS if len(todo) > 1 else 1):
        order = first if k == 0 else rng.sample(todo, len(todo))
        laid, failed = {}, {}
        for net in order:
            edges, lost = _join(board, net, laid, rng)
            if lost is None:
                laid[net] = edges
            else:
                failed[net] = lost
        price = _price(board, laid)
        for _ in range(ROUNDS):
            better = False
            for net in rng.sample(sorted(laid), len(laid)):
                rest = {n: e for n, e in laid.items() if n != net}
                for _ in range(3):
                    edges, lost = _join(board, net, rest, rng)
                    if lost is None:
                        other = _price(board, {**rest, net: edges})
                        if other < price - EPS:
                            laid[net], price, better = edges, other, True
            if not better:
                break
        if best is None or (len(failed), price) < (len(stuck), best[0] - EPS):
            best, stuck = (price, laid), failed
    apart = {}
    for net, lost in sorted(stuck.items()):
        rest = [n for g in board.groups[net] if g != lost for n in sorted(g)]
        apart[net] = (board.point(min(rest)), board.point(min(lost)))
    laid = best[1]
    return ({net: _runs(board, laid[net], board.there.get(net, set()))
             for net in sorted(laid)}, apart)


def _whole(circuit, placements: dict[str, Placement]) -> bool:
    """Is every net in one piece, with no loose wire that may be part of one?"""
    from .validate import _connectivity, pieces

    if any(len(groups) > 1 for groups in pieces(circuit, placements).values()):
        return False
    union, nets_at, _ = _connectivity(circuit, placements)
    return all(nets_at.get(union.find(p.start.key())) for name, p in
               placements.items() if is_wire(name, circuit) and not p.is_point)


def _runs(board: _Board, edges: set[Edge], there: set[Edge]) -> list[tuple]:
    """The edges as wires, each as long as it is straight. Where four ways meet,
    or one of the net's own wires is ``there``, the lines end, which is what
    makes it a joint and not a crossing."""
    def four(node: Node) -> bool:
        ways = [_edge(node, way) for way in range(4)]
        return all(e in edges for e in ways) or any(e in there for e in ways)

    out = []
    for d in (0, 1):
        for e in sorted(edges):
            before = (e[0] - _WAYS[d][0], e[1] - _WAYS[d][1], d)
            if e[2] != d or before in edges and not four(e[:2]):
                continue
            node = e[:2]
            while (*node, d) in edges:
                node = _end((*node, d))
                if four(node):
                    break
            out.append((*board.point(e[:2]), *board.point(node)))
    return out


__all__ = ["find"]
