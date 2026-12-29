"""
Squeeze a finished drawing into a smaller grid.

    build_compact_layout - the orthogonal drawing, then made as small as a
                           search can make it

The construction in visibility.py draws every planar topology, and
contracted.py lays its chains flat. Both build a drawing out of rows: a node
is a horizontal bar, and a drawing is as tall as its longest chain of bars.
Measured against the provably smallest drawing of 160 random topologies, that
is the smallest one time in five and 31% too large on average - a chain that
could turn a corner is drawn straight, and the corner it leaves is empty.

The model never asked for rows. It says a node is a connected *region* of grid
points and a component is one grid edge where two regions touch. So this
module searches that model directly:

    a drawing is a grid whose points are each owned by one node or by nobody;
    it is right when every node's points are connected, and every pair of
    nodes touches along at least as many grid edges as it has components.

A grid edge between two nodes can only ever serve that pair, so components
never compete for an edge and there is nothing to route: once the regions
touch often enough, the components are simply put on the edges.

The search is simulated annealing over who owns each point. One move gives a
point to the node next to it, or to nobody; a move that would cut a node in
two or leave it with no point is not made. It is asked whether the topology
fits a given smaller grid, starting from the drawing it already has with one
row or column squeezed out, and from scratch. A smaller grid that it fills
becomes the new drawing and the squeezing goes on from there.

Three things keep it honest:

- **Rule one is untouched.** The orthogonal drawing is built first and is the
  answer unless something better is found. Everything found is checked by
  verify.py before it is believed.
- **It is deterministic.** The budget is a count of moves, never a time, and
  the random numbers are seeded from the topology, so a topology always draws
  the same way.
- **Pins outrank size**, as everywhere else. A pin is met as visibility.py
  measures it. For the bottom pin the search asks for more than that: the
  node is drawn on the bottom row and nowhere else. "Touches the bottom row"
  is enough for a construction whose bottom node is always a bar down there,
  but a free search will meet it with a ladder folded round a rail that
  reaches the bottom at one point. The pin says where the rail is: along the
  bottom. Other nodes may stand on that row beside it, so a node with two
  components pinned there costs a corner and not a row.

- **A bend costs a point.** Ranked on size alone, four components in
  parallel fold into a 3 x 3 block - one point less than the 5 x 2 bank, with
  both rails bent into combs. So a drawing is ranked on its points plus the
  bends in its nodes' regions, and has to be smaller by more than the bends it
  adds. Every drawing found is then searched again, on the same grid, for one
  with fewer bends and less wire.

A search that fails proves nothing, so this is not the best drawing, only a
better one.
"""

import math
import random
from collections import Counter

from . import visibility
from .chords import _walk
from .model import Blob, Grid, RoutedEdge, edge_key
from .orthogonal import orthogonal_candidates
from .verify import verify_drawing
from .visibility import Constraints, _constraint_report
from .wishes import AFTER, BEFORE, OVER, UNDER, Wishes

# (moves per grid point for one attempt, fresh starts per grid, grids that may
# fail before the search stops). Counts, so a topology always draws the same.
# An attempt that works out does so early; one that does not spends all it is
# given. So "balanced" makes more short attempts rather than fewer long ones:
# measured on 24 circuits, the same sizes in a quarter of the time.
LEVELS = {
    "fast": (600, 1, 2),
    "balanced": (600, 3, 4),
    "thorough": (6000, 3, 8),
}

#: How many of the construction's candidates the search is started from. More
#: than one also hands each preference the results of the stricter ones - see
#: build_compact_layout.
STARTS = {"fast": 1, "balanced": 3, "thorough": 3}

#: The level the construction itself is searched at. What it leaves loose the
#: squeezing takes back, so below "thorough" a quick one does as well.
BUILD = {"fast": "fast", "balanced": "fast", "thorough": "thorough"}

#: What a bend costs, in grid points, by what the caller prefers. "shape" asks
#: for more than a price can say - see `compact`.
PREFER = {"shape": 100, "balanced": 1, "compact": 0}

#: Grids larger than this are left as the construction drew them.
MAX_POINTS = 600

#: Grids larger than this are searched with the "fast" budget from a single
#: candidate, whatever the search level: a move costs more on a large grid,
#: and the construction leaves so much room there that the first attempt
#: already takes most of it back.
LARGE = 150

#: The least a drawing has to be better by, and with wishes, whose prices may
#: be halves.
STEP, FINE_STEP = 1, 0.5

#: With wishes many more grids are worth a try, so the effort goes there: this
#: many times as many may fail before the search stops, each with at most this
#: many fresh starts, and it is run from at most this many candidates. Measured
#: on 36 circuits, more of the last two costs twice the time and helps one.
WISH_PATIENCE, WISH_FRESH, WISH_STARTS = 2, 1, 2

#: And at the end this many more fresh starts, on the shape of the best drawing:
#: that is most likely right by then, and what is on it may not be.
WISH_LAST = 6

#: Of drawings that cost the same, the one where components run straight on into
#: one another more is taken. Across, the way a drawing is read, counts for more
#: than down.
ACROSS, DOWN = 3, 2

#: What one missing contact, missed pin or point of the bottom node off its row
#: costs, against a bend and against a point of wire.
WRONG, BEND, POINT = 10.0, 0.4, 0.1

#: The temperature a search starts and ends at.
HOT, COLD = 3.0, 0.15


# --------------------------------------------------------------------------
# asking for components to stand a certain way
# --------------------------------------------------------------------------

class Ask:
    """How one component is to be drawn: `edge` its id, `upright` or flat,
    `first` the node at its upper or left end (None: either), and `rank` its
    place among the others that stand the same way - upright ones from left to
    right, flat ones from top to bottom. Upright components of one rank share
    a column; flat ones of one rank ask nothing of each other."""

    __slots__ = ("edge", "upright", "first", "rank")

    def __init__(self, edge, upright, first=None, rank=0):
        self.edge, self.upright, self.first, self.rank = edge, upright, first, rank


class _Asks:
    """The asks of a drawing, sorted, and how many of them a grid meets.

    A `spot` is a grid edge between two nodes, told apart by the way it runs
    and which node is at its upper or left end; what counts is how many there
    are in each column, for the upright ones, or each row."""

    def __init__(self, asks, edges):
        by_id = {e.id: e for e in edges}
        self.groups = {True: [], False: []}
        self.pairs = set()
        for upright in (True, False):
            ranks = {}
            for a in asks:
                if a.upright == upright:
                    u, v = by_id[a.edge].u, by_id[a.edge].v
                    self.pairs.add((min(u, v), max(u, v)))
                    if a.first is None:
                        ways = ((upright, u, v), (upright, v, u))
                    else:
                        ways = ((upright, a.first, v if a.first == u else u),)
                    ranks.setdefault(a.rank, []).append((a.edge, ways))
            # The hardest to please first: those that take one way only.
            self.groups[upright] = [sorted(ranks[r], key=lambda it: (len(it[1]), it[0]))
                                    for r in sorted(ranks)]

    def settle(self, spots):
        """(how much is not met, {edge id: (way, column or row)}). The place
        nearest the left or the top is always taken, which leaves the most
        room for what comes after it."""
        missed, given, used = 0, {}, Counter()

        def way_at(ways, at):
            for way in ways:
                if spots.get(way, {}).get(at, 0) > used[way, at]:
                    return way
            return None

        def places(ways, after):
            return sorted({at for way in ways for at, k in spots.get(way, {}).items()
                           if k > used[way, at] and at > after})

        for upright, groups in self.groups.items():
            after = -1
            for group in groups:
                if upright and len(group) > 1:          # all in one column
                    done = None
                    for at in places(group[0][1], after):
                        took = []
                        for eid, ways in group:
                            way = way_at(ways, at)
                            if way is None:
                                break
                            used[way, at] += 1
                            took.append((eid, way))
                        if len(took) == len(group):
                            done = at
                            given.update((eid, (way, at)) for eid, way in took)
                            break
                        for _eid, way in took:
                            used[way, at] -= 1
                    if done is not None:
                        after = done
                        continue
                    missed += sum(1 if places(ways, -1) else 2 for _e, ways in group)
                    continue
                furthest = after
                for eid, ways in group:
                    there = places(ways, after)
                    if there:
                        way = way_at(ways, there[0])
                        used[way, there[0]] += 1
                        given[eid] = (way, there[0])
                        furthest = max(furthest, there[0])
                    else:
                        missed += 1 if places(ways, -1) else 2
                after = furthest
        return missed, given


def _spots_of(rows, pairs):
    """The spots of a grid of owners, for the pairs of nodes asked about."""
    spots = {}
    height, width = len(rows), len(rows[0])
    for y in range(height):
        for x in range(width):
            v = rows[y][x]
            if v < 0:
                continue
            for upright, q in ((False, (x + 1, y)), (True, (x, y + 1))):
                if q[0] < width and q[1] < height:
                    w = rows[q[1]][q[0]]
                    if w >= 0 and w != v and (min(v, w), max(v, w)) in pairs:
                        at = spots.setdefault((upright, v, w), Counter())
                        at[x if upright else y] += 1
    return spots


# --------------------------------------------------------------------------
# the drawing being searched
# --------------------------------------------------------------------------

class _State:
    """Who owns each point of a W x H grid, and how wrong that is.

    Points are numbered along the rows. Everything the cost needs is kept up
    to date by `give`, so that asking for it costs nothing.
    """

    def __init__(self, n, need, width, height, cons, border=(), allow=None,
                 asks=None, wishes=None, weight=1):
        self.asks = asks
        self.wishes, self.weight = wishes, weight
        # What is counted for a pair of nodes u < v is at u * n + v.
        self.pairs = [None] * (n * n)
        self.ways, self.prices = [None] * (n * n), [0] * (n * n)
        for u, v in (wishes.pairs if wishes else ()):
            self.pairs[u * n + v], self.ways[u * n + v] = (u, v), [0] * 4
        self.price = 0                      # of the ways components stand
        #: Points where one component runs straight on into the next, and what
        #: they count for together. Only a right drawing is asked, so it is
        #: kept from `follow` on.
        self.through, self.straight = None, 0
        self.watched = asks.pairs if asks else ()
        self.spots, self._unasked = {}, None
        self.n, self.width, self.height = n, width, height
        self.count = width * height
        self.near, self.beside, self.over = [], [], []
        for i in range(self.count):
            x, y = i % width, i // width
            self.beside.append([j for j, ok in ((i - 1, x > 0),
                                                (i + 1, x < width - 1)) if ok])
            self.over.append([j for j, ok in ((i - width, y > 0),
                                              (i + width, y < height - 1)) if ok])
            self.near.append(self.beside[i] + self.over[i])
        #: Points where a node's region turns or branches; and what bends and
        #: wishes may cost together (None: anything).
        self.bent = [0] * self.count
        self.bends, self.allow = 0, allow
        self.need = need                    # (u, v), u < v  ->  components
        self.owner = [-1] * self.count
        self.size = [0] * n
        self.wanted = [0] * (n * n)
        for (u, v), k in need.items():
            self.wanted[u * n + v] = k
        self.touch = [0] * (n * n)          # grid edges between two nodes
        self.missing = sum(need.values())
        self.points = 0
        self.bottom = -1 if cons.bottom is None else cons.bottom
        self.left, self.right = tuple(cons.left), tuple(cons.right)
        self.on_left, self.on_right = [0] * n, [0] * n
        self.on_bottom = [0] * n
        # (column, pair) for each component that has to stand on a border, and
        # how many upright grid edges that pair has in that column.
        self.border = [(0 if side == "left" else width - 1, pair)
                       for side, pair in border]
        #: The same for those only wished there, with the price of each.
        self.longing = [((0 if side == "left" else width - 1, pair), price)
                        for side, pair, price, _eid in
                        (wishes.borders if wishes else ())]
        self.upright = Counter()

    def give(self, i, b):
        """Make point i belong to node b, or to nobody (-1)."""
        a = self.owner[i]
        if a == b:
            return
        owner, touch, wanted, n = self.owner, self.touch, self.wanted, self.n
        width, all_ways = self.width, self.ways
        x, bottom_row = i % width, i >= self.count - width
        edge = ((self.border or self.longing)
                and (x == 0 or x == width - 1))
        changed = []
        for j in self.near[i]:
            c = owner[j]
            if c < 0:
                continue
            tall = j - i == width or i - j == width
            stands = edge and tall
            if self.watched:
                for node, step in ((a, -1), (b, 1)):
                    if node >= 0 and c != node and (
                            (node, c) if node < c else (c, node)) in self.watched:
                        upright = abs(j - i) == self.width
                        lo, hi = (node, c) if i < j else (c, node)
                        at = min(i, j)
                        at = at % self.width if upright else at // self.width
                        here = self.spots.setdefault((upright, lo, hi), Counter())
                        here[at] += step
                        self._unasked = None
            if a >= 0 and c != a:
                key = a * n + c if a < c else c * n + a
                had = touch[key]
                touch[key] = had - 1
                if had <= wanted[key]:
                    self.missing += 1
                if stands:
                    self.upright[x, (a, c) if a < c else (c, a)] -= 1
                there = all_ways[key]
                if there is not None:
                    ahead = (i < j) == (a < c)
                    there[(OVER if ahead else UNDER) if tall else
                          (BEFORE if ahead else AFTER)] -= 1
                    changed.append(key)
            if b >= 0 and c != b:
                key = b * n + c if b < c else c * n + b
                had = touch[key]
                touch[key] = had + 1
                if had < wanted[key]:
                    self.missing -= 1
                if stands:
                    self.upright[x, (b, c) if b < c else (c, b)] += 1
                there = all_ways[key]
                if there is not None:
                    ahead = (i < j) == (b < c)
                    there[(OVER if ahead else UNDER) if tall else
                          (BEFORE if ahead else AFTER)] += 1
                    changed.append(key)
        for key in changed:
            now = self.wishes.price(self.pairs[key], all_ways[key])
            if now != self.prices[key]:
                self.price += now - self.prices[key]
                self.prices[key] = now
        for node, step in ((a, -1), (b, 1)):
            if node < 0:
                continue
            self.size[node] += step
            self.points += step
            if x == 0:
                self.on_left[node] += step
            if x == self.width - 1:
                self.on_right[node] += step
            if bottom_row:
                self.on_bottom[node] += step
        owner[i] = b
        bent, beside, over = self.bent, self.beside, self.over
        for k in (i, *self.near[i]):
            c = owner[k]
            now = 0
            if c >= 0:
                for j in beside[k]:
                    if owner[j] == c:
                        for j in over[k]:
                            if owner[j] == c:
                                now = 1
                                break
                        break
            if now != bent[k]:
                self.bends += now - bent[k]
                bent[k] = now
        if self.through is not None:
            for k in (i, *self.near[i]):
                now = self._through(k)
                self.straight += now - self.through[k]
                self.through[k] = now

    def _through(self, k):
        """What point k counts for one component running on into another."""
        owner, wanted, n = self.owner, self.wanted, self.n
        c, much = owner[k], 0
        if c >= 0:
            for line, worth in ((self.beside[k], ACROSS), (self.over[k], DOWN)):
                if len(line) == 2:
                    p, q = owner[line[0]], owner[line[1]]
                    if (p >= 0 and q >= 0 and p != c and q != c
                            and wanted[p * n + c if p < c else c * n + p]
                            and wanted[q * n + c if q < c else c * n + q]):
                        much += worth
        return much

    def follow(self):
        """From now on keep count of what runs straight on, for `plain`."""
        if self.wishes and self.through is None:
            self.through = [self._through(k) for k in range(self.count)]
            self.straight = sum(self.through)

    def can_lose(self, i):
        """May the owner of point i give it up and stay in one piece?"""
        a = self.owner[i]
        if self.size[a] <= 1:
            return False
        mine = [j for j in self.near[i] if self.owner[j] == a]
        if len(mine) <= 1:
            return True
        owner, near = self.owner, self.near
        seen, stack = {mine[0]}, [mine[0]]
        while stack:
            p = stack.pop()
            for q in near[p]:
                if q != i and owner[q] == a and q not in seen:
                    seen.add(q)
                    stack.append(q)
        return all(j in seen for j in mine)

    def pins_missed(self):
        missed = sum(1 for v in self.left if not self.on_left[v])
        missed += sum(1 for v in self.right if not self.on_right[v])
        if self.bottom >= 0:
            missed += not self.on_bottom[self.bottom]
        for where in self.border:
            missed += self.upright[where] <= 0
        return missed

    def unasked(self):
        """How much of what was asked of single components is not met."""
        if self.asks is None:
            return 0
        if self._unasked is None:
            self._unasked = self.asks.settle(self.spots)[0]
        return self._unasked

    def astray(self):
        """Points of the bottom node that are not on the bottom row."""
        if self.bottom < 0:
            return 0
        return self.size[self.bottom] - self.on_bottom[self.bottom]

    def wrong(self):
        wrong = self.missing + self.pins_missed() + self.astray() + self.unasked()
        if self.allow is not None:
            over = self.weight * self.bends + self.unwished() - self.allow
            if over > 0:
                wrong += over / self.weight
        return wrong

    def unwished(self):
        """What the wishes that are not kept cost."""
        if not self.wishes:
            return 0
        return self.price + sum(price for where, price in self.longing
                                if self.upright[where] <= 0)

    def plain(self):
        """How well a right drawing reads: bends and wishes, then how much of
        it runs straight on, then wire."""
        return self.bends + self.unwished(), -self.straight, self.points

    def cost(self):
        return (WRONG * self.wrong() + BEND * (self.bends + self.unwished())
                + POINT * self.points)


def _anneal(state, moves, rng):
    """Search from `state`. True, and stops, as soon as the drawing is right."""
    if not state.wrong():
        return True
    cost = state.cost()
    count, owner, near = state.count, state.owner, state.near
    bottom, above = state.bottom, state.count - state.width
    chance = rng.random
    cooling = (COLD / HOT) ** (1.0 / moves)
    heat = HOT
    for _ in range(moves):
        heat *= cooling
        i = int(chance() * count)
        a = owner[i]
        if chance() < 0.2:
            b = -1
        else:
            around = near[i]
            b = owner[around[int(chance() * len(around))]]
        if a == b or (a >= 0 and not state.can_lose(i)):
            continue
        if b == bottom and i < above and b >= 0:
            continue                            # the rail keeps to its row
        state.give(i, b)
        after = state.cost()
        if after <= cost or chance() < math.exp((cost - after) / heat):
            cost = after
            if not state.missing and not state.wrong():
                return True
        else:
            state.give(i, a)
    return not state.wrong()


def _polish(state, moves, rng):
    """Go on searching a right drawing for one with fewer bends and less wire,
    on the same grid. Ends on the best right drawing it passed through."""
    state.follow()
    best, keep = state.plain(), list(state.owner)
    cost = state.cost()
    count, owner, near = state.count, state.owner, state.near
    bottom, above = state.bottom, state.count - state.width
    chance = rng.random
    heat, cooling = 0.6, (0.05 / 0.6) ** (1.0 / max(moves, 1))
    for _ in range(moves):
        heat *= cooling
        i = int(chance() * count)
        a = owner[i]
        if chance() < 0.3:
            b = -1
        else:
            around = near[i]
            b = owner[around[int(chance() * len(around))]]
        if a == b or (a >= 0 and not state.can_lose(i)):
            continue
        if b == bottom and i < above and b >= 0:
            continue
        state.give(i, b)
        after = state.cost()
        if after <= cost or chance() < math.exp((cost - after) / heat):
            cost = after
            if state.plain() < best and not state.wrong():
                best, keep = state.plain(), list(owner)
        else:
            state.give(i, a)
    for i, v in enumerate(keep):
        state.give(i, v)


def _tidy(state):
    """Give up every point the drawing does not need: the same size, and
    shorter wires."""
    changed = True
    while changed:
        changed = False
        # Wire ends first: a point with one neighbour of its own node.
        order = sorted(range(state.count), key=lambda i: (
            sum(state.owner[j] == state.owner[i] for j in state.near[i]), i))
        for i in order:
            a = state.owner[i]
            if a < 0 or not state.can_lose(i):
                continue
            plain = state.plain()[0]
            state.give(i, -1)
            if state.wrong() or state.plain()[0] > plain:
                state.give(i, a)
            else:
                changed = True


# --------------------------------------------------------------------------
# where a search starts from
# --------------------------------------------------------------------------

def _fresh(state, n, need, rng):
    """One point for each node along a snake through the grid, in an order
    that keeps neighbours in the topology near each other."""
    around = {v: [] for v in range(n)}
    for u, v in sorted(need):
        around[u].append(v)
        around[v].append(u)
    first = int(rng.random() * n)
    order, seen = [first], {first}
    for v in order:
        rest = [w for w in around[v] if w not in seen]
        while rest:
            w = rest.pop(int(rng.random() * len(rest)))
            if w not in seen:
                seen.add(w)
                order.append(w)
    order += [v for v in range(n) if v not in seen]

    width, height = state.width, state.height
    snake = [y * width + (x if y % 2 == 0 else width - 1 - x)
             for y in range(height) for x in range(width)]
    step = len(snake) / n
    spot = {v: snake[int(k * step)] for k, v in enumerate(order)}
    # A pinned node starts where its pin wants it: it changes places with
    # whichever node the snake put nearest that border.
    wanted = [(state.bottom, lambda i: i // width == height - 1)] * (state.bottom >= 0)
    wanted += [(v, lambda i: i % width == 0) for v in state.left]
    wanted += [(v, lambda i: i % width == width - 1) for v in state.right]
    for column, pair in state.border:
        wanted += [(v, lambda i, column=column: i % width == column) for v in pair]
    held = set()
    for v, there in wanted:
        if v in held or there(spot[v]):
            held.add(v)
            continue
        here = (spot[v] % width, spot[v] // width)
        others = [w for w in order if w not in held and w != v and there(spot[w])]
        if others:
            w = min(others, key=lambda w: (abs(spot[w] % width - here[0])
                                           + abs(spot[w] // width - here[1]), w))
            spot[v], spot[w] = spot[w], spot[v]
        else:
            free = [i for i in range(state.count)
                    if there(i) and i not in spot.values()]
            if free:
                spot[v] = min(free, key=lambda i: (abs(i % width - here[0])
                                                   + abs(i // width - here[1]), i))
        held.add(v)
    for v in order:
        state.give(spot[v], v)


def _in_order(n, need, width, height, bottom, first):
    """A grid of owners to start from: the bottom node along its row, and the
    others in the rows above it, each next to one it has a component with as
    far as that goes. Back and forth, from `first` at the left just above the
    bottom. None where they do not fit. Moving one point at a time hardly ever
    leads to a long loop laid flat; this begins with it."""
    others = n - 1
    if bottom < 0 or height < 2 or others > (height - 1) * width:
        return None
    around = {v: [] for v in range(n)}
    for u, v in sorted(need):
        around[u].append(v)
        around[v].append(u)
    order, seen = [], {bottom}
    for root in (first, *range(n)):
        stack = [root]
        while stack:
            v = stack.pop()
            if v not in seen:
                seen.add(v)
                order.append(v)
                stack += reversed(around[v])
    rows = [[-1] * width for _ in range(height - 1)] + [[bottom] * width]
    for k, v in enumerate(order):
        at = k * width // others if others < width else k
        row, x = divmod(at, width)
        rows[height - 2 - row][x if row % 2 == 0 else width - 1 - x] = v
    return rows


def _without_line(rows, across, index):
    """A grid of owners with one row or column squeezed out: what was on it
    moves onto the free points next to it."""
    if across:                                  # a row: work on the transpose
        rows = [list(col) for col in zip(*rows)]
    out = []
    for row in rows:
        kept = row[:index] + row[index + 1:]
        lost = row[index]
        if lost >= 0 and kept:
            for x in (index - 1, index):
                if 0 <= x < len(kept) and kept[x] < 0:
                    kept[x] = lost
                    break
        out.append(kept)
    if across:
        out = [list(col) for col in zip(*out)]
    return out


def _with_columns(rows, extra):
    return [row + [-1] * extra for row in rows]


def _load(state, rows, n, need):
    """Put a grid of owners into `state`, repaired: each node keeps only its
    largest piece, and a node left with nothing is given a point. False if
    there is no point to give it, and then `state` is no place to start."""
    width = state.width
    cells = {}
    for y, row in enumerate(rows):
        for x, v in enumerate(row):
            if v >= 0:
                cells.setdefault(v, set()).add(y * width + x)
    for v, mine in sorted(cells.items()):
        if v == state.bottom:                   # only what is on its row
            mine = {i for i in mine if i >= state.count - width}
        best, left = [], set(mine)
        while left:
            start = min(left)
            piece, stack = {start}, [start]
            left.discard(start)
            while stack:
                p = stack.pop()
                for q in state.near[p]:
                    if q in left:
                        left.discard(q)
                        piece.add(q)
                        stack.append(q)
            if len(piece) > len(best):
                best = sorted(piece)
        for i in best:
            state.give(i, v)

    around = {v: set() for v in range(n)}
    for u, v in need:
        around[u].add(v)
        around[v].add(u)
    for v in range(n):
        if state.size[v]:
            continue
        free = [i for i in range(state.count) if state.owner[i] < 0
                and (v != state.bottom or i >= state.count - width)]
        if free:
            spot = max(free, key=lambda i: (
                sum(state.owner[j] in around[v] for j in state.near[i]), -i))
        else:                                   # full: take a point somebody can spare
            spare = [i for i in range(state.count) if state.can_lose(i)
                     and (v != state.bottom or i >= state.count - width)]
            if not spare:
                return False
            spot = spare[0]
        state.give(spot, v)
    return True


def _grid_of(state):
    width = state.width
    return [state.owner[y * width:(y + 1) * width] for y in range(state.height)]


# --------------------------------------------------------------------------
# which grids to try
# --------------------------------------------------------------------------

def _could_fit(n, need, degree, width, height):
    """False only when a width x height grid certainly cannot hold the
    topology. A node with d components needs a region with d grid edges
    leaving it, and a region of k points has at most 2k + 2."""
    points = sum(max(1, math.ceil((degree[v] - 2) / 2)) for v in range(n))
    if width * height < points:
        return False
    if 2 * width * height - width - height < sum(need.values()) + points - n:
        return False
    if min(width, height) == 1 and (max(degree.values(), default=0) > 2
                                    or sum(need.values()) >= n):      # a loop
        return False
    return True


def _allowance(cost, area, weight, step=STEP):
    """What the bends and the wishes of a drawing on `area` points may cost if
    it is to cost less than `cost`, a bend costing `weight` points. None when
    bends are free."""
    if not weight:
        return None
    left = cost - step - area
    return left if step != STEP else left // weight * weight


def _covers(failed_width, failed_height, width, height, step):
    """Does a grid that failed speak for this one?"""
    if step != STEP:
        return (width, height) == (failed_width, failed_height)
    return width <= failed_width and height <= failed_height


def _targets(width, height, cost, failed, symmetric, fits, weight=1, within=None,
             step=STEP, room=lambda w, h: w * h):
    """Smaller grids that could hold a drawing costing less than `cost` - its
    points plus its bends - the likeliest first: one row or column less, then
    the others from the largest down.

    What a grid leaves for bends is `_allowance`. One that failed rules out
    every grid no larger that allows no more bends. `within` is a width and a
    height no grid may pass. With a finer `step` there are wishes to keep, and
    then a grid of the same size or a larger one can be worth it too, and one
    that failed rules out only itself: a narrower grid may be just what the
    wishes need. `room` is what a grid costs."""
    def no_more(allow, than):
        return than is None or (allow is not None and allow <= than)

    out = []
    area = width * height if step == STEP else math.ceil(cost)
    for w in range(1, area):
        for h in range(1, area // w + 1):
            if w * h >= area or not fits(w, h):
                continue
            if within and (w > within[0] or h > within[1]):
                continue
            if symmetric and (h, w) in out:
                continue
            allow = _allowance(cost, room(w, h), weight, step)
            if allow is not None and allow < 0:
                continue
            if any(_covers(fw, fh, w, h, step) and no_more(allow, fa)
                   for fw, fh, fa in failed):
                continue
            if symmetric and any(h <= fw and w <= fh and no_more(allow, fa)
                                 for fw, fh, fa in failed):
                continue
            out.append((w, h))
    near = [(width - 1, height), (width, height - 1),
            (height - 1, width), (height, width - 1)]
    if step != STEP:
        # One row or column less is the likeliest to work out, and of the two
        # the one that saves more is tried first. But the best
        # shape may be far from this one, a long row where the drawing is a
        # tower. So then every number of rows gets its turn, first with the
        # width that leaves about as much for bends and wishes as is spent now.
        less = near[:2]
        spent = cost - room(width, height)
        return sorted(out, key=lambda s: (s not in less, room(*s) if s in less else
                                          abs(cost - step - room(*s) - spent),
                                          s[1], s[0]))
    return sorted(out, key=lambda s: (s not in near, -s[0] * s[1],
                                      abs(s[0] - s[1]), s[1]))     # the wider first


def _starts(rows, width, height):
    """Grids of owners to start a search for width x height from, made from the
    drawing `rows`: every way of squeezing out the rows or columns in the way."""
    have_w, have_h = len(rows[0]), len(rows)
    if width > have_w:
        rows = _with_columns(rows, width - have_w)
    if height > have_h:
        rows = rows + [[-1] * len(rows[0]) for _ in range(height - have_h)]
    out = [rows]
    for across, want in ((False, width), (True, height)):
        while (len(out[0]) if across else len(out[0][0])) > want:
            size = len(out[0]) if across else len(out[0][0])
            out = [_without_line(grid, across, k) for grid in out[:6]
                   for k in range(size)]
    return out


# --------------------------------------------------------------------------
# the search
# --------------------------------------------------------------------------

def _squeeze(n, need, cons, border, rows, level, seed, prefer="balanced",
             asks=None, known=None, wishes=None):
    """The smallest right drawing found, as rows of owners, starting from the
    right drawing `rows`. Returns `rows` itself if nothing smaller turned up.

    `known` is a list shared by the searches of one topology: the grids that
    failed, with the bends they allowed. One that an earlier search has tried
    from scratch and in vain is not tried again."""
    per_point, fresh_starts, patience = LEVELS[level]
    degree = Counter()
    for (u, v), k in need.items():
        degree[u] += k
        degree[v] += k
    weight = PREFER[prefer]
    # Shape first: the figure is never made wider or taller to save points.
    within = (len(rows[0]), len(rows)) if prefer == "shape" else None
    symmetric = (cons.is_empty() and not border and within is None
                 and asks is None and wishes is None)
    step = FINE_STEP if wishes else STEP
    room = wishes.room if wishes else lambda w, h: w * h
    if wishes:
        patience *= WISH_PATIENCE
        fresh_starts = min(fresh_starts, WISH_FRESH)

    def fits(w, h):
        return _could_fit(n, need, degree, w, h)

    failed = []
    while True:
        width, height = len(rows[0]), len(rows)
        cost = room(width, height) + weight * _bends(rows)
        cost += wishes.of(rows)[0] if wishes else 0
        found, failures = None, 0           # patience starts again after a success
        for w, h in _targets(width, height, cost, failed, symmetric, fits,
                             weight, within, step, room):
            allow = _allowance(cost, room(w, h), weight, step)
            if known is not None and any(
                    _covers(kw, kh, w, h, step) and (ka is None or (
                        allow is not None and allow <= ka))
                    for kw, kh, ka in known):
                failed.append((w, h, allow))
                failures += 1
                if failures >= patience:
                    break
                continue
            found = _fill(n, need, cons, border, rows, w, h, per_point,
                          fresh_starts,
                          random.Random(int(seed * 1000003 + w * 1009 + h + cost * 7)),
                          allow, symmetric, asks, wishes, weight or 1)
            if found is not None:
                break
            failed.append((w, h, allow))
            if known is not None:
                known.append((w, h, allow))
            failures += 1
            if failures >= patience:
                break
        if found is None:
            break
        rows = found
    return rows


def _bends(rows):
    """The points where a node's region turns or branches."""
    width, height = len(rows[0]), len(rows)
    bends = 0
    for y, row in enumerate(rows):
        for x, v in enumerate(row):
            if v < 0:
                continue
            flat = (x > 0 and row[x - 1] == v) or (x + 1 < width and row[x + 1] == v)
            tall = ((y > 0 and rows[y - 1][x] == v)
                    or (y + 1 < height and rows[y + 1][x] == v))
            bends += flat and tall
    return bends


def _straight(rows, need):
    """How much of a drawing runs straight on: the points of a node with a
    component on either side of it, across or down."""
    width, height = len(rows[0]), len(rows)

    def meets(v, x, y):
        w = rows[y][x]
        return w >= 0 and w != v and (min(v, w), max(v, w)) in need

    return sum(ACROSS * (0 < x < width - 1
                         and meets(v, x - 1, y) and meets(v, x + 1, y))
               + DOWN * (0 < y < height - 1
                         and meets(v, x, y - 1) and meets(v, x, y + 1))
               for y, row in enumerate(rows) for x, v in enumerate(row) if v >= 0)


def _fill(n, need, cons, border, rows, width, height, per_point, fresh_starts,
          rng, allow=None, turn=False, asks=None, wishes=None, weight=1):
    """A right drawing on a width x height grid whose bends and wishes cost at
    most `allow`, or None. Without `rows` it is searched for from scratch. One that is found is then polished: fewer bends, less wire. `turn`
    says the drawing may also be started from on its side."""
    moves = per_point * width * height
    sources = [rows]
    if turn and rows and len(rows) != len(rows[0]):
        sources.append([list(col) for col in zip(*rows)])      # and on its side

    grids = [grid for source in sources if source
             for grid in _starts(source, width, height)]
    if wishes:
        first = next((v for side, pair, _price, _eid in wishes.borders
                      if side == "left" for v in pair if v != cons.bottom), 0)
        laid = _in_order(n, need, width, height,
                         -1 if cons.bottom is None else cons.bottom, first)
        grids += [laid] if laid else []
    warm = []
    for grid in grids:
        state = _State(n, need, width, height, cons, border, allow, asks,
                       wishes, weight)
        if _load(state, grid, n, need):
            warm.append((state.cost(), len(warm), state))
    warm.sort(key=lambda entry: entry[:2])

    def finished(state):
        _tidy(state)
        _polish(state, moves // 2, rng)
        _tidy(state)
        return _grid_of(state)

    for _cost, _k, state in warm[:2]:
        if _anneal(state, moves, rng):
            return finished(state)
    for _ in range(fresh_starts):
        state = _State(n, need, width, height, cons, border, allow, asks,
                       wishes, weight)
        _fresh(state, n, need, rng)
        if _anneal(state, moves, rng):
            return finished(state)
    return None


# --------------------------------------------------------------------------
# to and from the drawings the rest of the package uses
# --------------------------------------------------------------------------

def _rows_of(grid, blobs, routed, bottom=None):
    """A finished drawing as rows of owners. A component's wire belongs to the
    node it leads from, up to the grid edge its square is on - except a wire
    of the `bottom` node, which is given whole to the node at its other end:
    the square could as well sit next to the rail, and then the rail is
    nothing but its row."""
    rows = [[-1] * grid.width for _ in range(grid.height)]
    for node, blob in blobs.items():
        for x, y in blob.points:
            rows[y][x] = node
    for re in routed:
        at = next(k for k in range(len(re.path) - 1)
                  if edge_key(re.path[k], re.path[k + 1]) == re.component_edge)
        if re.u == bottom:
            at = 0
        elif re.v == bottom:
            at = len(re.path) - 2
        for k, (x, y) in enumerate(re.path):
            rows[y][x] = re.u if k <= at else re.v
    return rows


def _on_border(rows, column, pair):
    """The upright grid edges between the two nodes of `pair` in a column."""
    out = []
    for y in range(len(rows) - 1):
        if {rows[y][column], rows[y + 1][column]} == set(pair):
            out.append(((column, y), (column, y + 1)))
    return out


def _drawing(n, edges, cons, rows, sides=None, asks=None, wishes=None):
    """Rows of owners as (Grid, blobs, routed, report), each component on a
    grid edge between its two nodes - and one named in `sides` on an upright
    edge of its border, where there is one."""
    width, height = len(rows[0]), len(rows)
    cells, free = {}, {}
    for y, row in enumerate(rows):
        for x, v in enumerate(row):
            if v < 0:
                continue
            cells.setdefault(v, []).append((x, y))
            for q in ((x + 1, y), (x, y + 1)):
                if q[0] < width and q[1] < height:
                    w = rows[q[1]][q[0]]
                    if w >= 0 and w != v:
                        free.setdefault((min(v, w), max(v, w)), []).append(((x, y), q))
    blobs = {v: Blob(node=v, points=_walk(pts)) for v, pts in sorted(cells.items())}
    placed, standing = {}, []
    by_id = {e.id: e for e in edges}
    unasked = 0
    if asks is not None:
        unasked, given = asks.settle(_spots_of(rows, asks.pairs))
        for eid, ((upright, first, second), at) in sorted(given.items()):
            pair = (min(first, second), max(first, second))
            there = [c for c in free.get(pair, ())
                     if (c[0][0] == c[1][0]) == upright
                     and c[0][0 if upright else 1] == at
                     and rows[c[0][1]][c[0][0]] == first]
            free[pair].remove(there[0])
            placed[eid] = there[0]
    for side, ids in sorted((sides or {}).items()):
        column = 0 if side == "left" else width - 1
        for eid in ids:
            pair = (min(by_id[eid].u, by_id[eid].v), max(by_id[eid].u, by_id[eid].v))
            there = [c for c in _on_border(rows, column, pair) if c in free.get(pair, ())]
            if there:
                free[pair].remove(there[0])
                placed[eid] = there[0]
            standing.append((side, eid, bool(there)))
    if wishes:
        _grant(wishes, rows, free, placed)
    routed = []
    for e in edges:
        p, q = placed.get(e.id) or free[(min(e.u, e.v), max(e.u, e.v))].pop(0)
        if rows[p[1]][p[0]] != e.u:
            p, q = q, p
        routed.append(RoutedEdge(id=e.id, u=e.u, v=e.v, path=[p, q],
                                 component_edge=edge_key(p, q)))
    bars = {v: blob.points for v, blob in blobs.items()}
    lines, unmet = _constraint_report(cons, bars, width, height)
    warnings = [f"could not pin N{v} to the {side} border" for side, v in unmet]
    report = {"lines": lines, "warnings": warnings}
    if sides:
        report["border"] = standing
    if asks is not None:
        report["unasked"] = unasked
    return Grid(width=width, height=height), blobs, routed, report


def _grant(wishes, rows, free, placed):
    """Put each component where its wish has it, into `placed`, and take that
    grid edge from `free`. First those wished onto a border, the dearest first.

    Two nodes often touch in more places than they have components, and then
    the same wires can carry a component standing or lying. Of the places that
    cost least it goes where it runs on into others, at one end or at both;
    where that is equal it stands, and else to the left."""
    height, width = len(rows), len(rows[0])

    def owner(x, y):
        return rows[y][x] if 0 <= x < width and 0 <= y < height else -1

    def runs_on(edge):
        """At how many of its ends a component there runs on into another."""
        (x, y), (p, q) = edge
        on = 0
        for (a, b), (c, d) in (((x, y), (2 * x - p, 2 * y - q)),
                               ((p, q), (2 * p - x, 2 * q - y))):
            v, w = owner(a, b), owner(c, d)
            on += w >= 0 and w != v and (min(v, w), max(v, w)) in wishes.need
        return on

    column = {"left": 0, "right": width - 1}
    for side, pair, _price, eid in sorted(wishes.borders,
                                          key=lambda it: -it[2]):
        there = [c for c in _on_border(rows, column[side], pair)
                 if c in free.get(pair, ())]
        if there and eid not in placed:
            free[pair].remove(there[0])
            placed[eid] = there[0]
    for pair, asked in sorted(wishes.pairs.items()):
        for ways, eid in asked:
            if eid in placed or not free.get(pair):
                continue

            def cost(edge):
                (x, y), (p, _q) = edge
                ahead = rows[y][x] == pair[0]
                way = (OVER if ahead else UNDER) if x == p else (
                    BEFORE if ahead else AFTER)
                return ways[way], -runs_on(edge), x != p, edge

            best = min(free[pair], key=cost)
            free[pair].remove(best)
            placed[eid] = best


def _key(cons, rows, report, border=(), weight=1, wishes=None):
    """How good a drawing is: pins, then whether the bottom node keeps to its
    row, then size plus bends, then wire. A component that should stand on a
    border and does not counts as a pin missed.

    A bend costs what a grid point costs. Size alone folds a bank of parallel
    components into a block: one point smaller, and both rails turned into
    combs. A drawing has to be smaller by more than the bends it adds."""
    unmet = sum(1 for line in report.get("lines", ()) if not line[2])
    unmet += report.get("unasked", 0)
    for side, pair in border:
        unmet += not _on_border(rows, 0 if side == "left" else len(rows[0]) - 1, pair)
    astray = cons.bottom is not None and any(
        v == cons.bottom for row in rows[:-1] for v in row)
    bends = _bends(rows)
    width, height = len(rows[0]), len(rows)
    cost = wishes.room(width, height) + wishes.of(rows)[0] if wishes else width * height
    if wishes:
        return (unmet, int(astray), cost + weight * bends,
                -_straight(rows, wishes.need), bends,
                sum(v >= 0 for row in rows for v in row))
    return (unmet, int(astray), cost + weight * bends, bends,
            sum(v >= 0 for row in rows for v in row))


def _seed(n, edges):
    seed = n
    for e in edges:
        seed = (seed * 31 + e.u * 7 + e.v) % 2147483647
    return seed


def _trimmed(n, edges, need, cons, pairs, sides, rows, drawing, key, start_key,
             asks=None):
    """`drawing` with every point it does not need given up, nothing moved and
    no bend added: a component that hung from a long wire is pulled in to the
    rail. `drawing` itself when there is nothing to give up."""
    state = _State(n, dict(need), len(rows[0]), len(rows), cons, pairs, None, asks)
    if not _load(state, rows, n, need) or state.wrong():
        return drawing
    points = state.points
    _tidy(state)
    if state.points >= points:
        return drawing
    found = _drawing(n, edges, cons, _grid_of(state), sides, asks)
    if (key(_grid_of(state), found[3])[:2] > start_key[:2]
            or verify_drawing(n, edges, found[0], found[1], found[2])):
        return drawing
    found[3]["trimmed"] = points - state.points
    return found


def compact(n, edges, constraints, drawing, border=None, prefer="balanced",
            asks=None, known=None):
    """`drawing` squeezed. Returns a (Grid, blobs, routed, report) that is
    better by `_key`, or `drawing` itself. `border` and `prefer` are as for
    build_compact_layout."""
    if prefer not in PREFER:
        raise ValueError(f"unknown preference {prefer!r}; expected one of "
                         f"{', '.join(PREFER)}")
    grid, blobs, routed, report = drawing
    cons = constraints or Constraints()
    need = Counter((min(e.u, e.v), max(e.u, e.v)) for e in edges if e.u != e.v)
    if (not need or len(blobs) != n or grid.width * grid.height > MAX_POINTS
            or any(e.u == e.v for e in edges)):
        return drawing
    by_id = {e.id: e for e in edges}
    sides = {side: tuple(ids) for side, ids in (border or {}).items() if ids}
    pairs = [(side, (min(by_id[i].u, by_id[i].v), max(by_id[i].u, by_id[i].v)))
             for side, ids in sorted(sides.items()) for i in ids]

    def key(rows, report):
        return _key(cons, rows, report, pairs, PREFER[prefer])

    rows = _rows_of(grid, blobs, routed, cons.bottom)
    given = rows
    if asks:
        asks = _Asks(asks, edges)
        report = dict(report, unasked=asks.settle(_spots_of(rows, asks.pairs))[0])
    else:
        asks = None
    level = getattr(visibility, "SEARCH_LEVEL", "thorough")
    if grid.width * grid.height > LARGE:
        level = "fast"
    start_key = key(rows, report)
    if start_key[:2] != (0, 0):
        # A pin is missed, or the bottom node strays from its row: a drawing of
        # the same size that puts that right is better, so the search may stay
        # put.
        state = _State(n, dict(need), grid.width, grid.height, cons, pairs, None, asks)
        moves = LEVELS[level][0] * state.count
        if _load(state, rows, n, need) and _anneal(
                state, moves, random.Random(_seed(n, edges))):
            _tidy(state)
            rows = _grid_of(state)
    if key(rows, _drawing(n, edges, cons, rows, None, asks)[3])[:2] != (0, 0):
        # Not at this size. Pins outrank size, so a little more room is tried
        # before giving up; the squeeze below takes back what it can.
        per_point, fresh_starts, _patience = LEVELS[level]
        room = ((1, 0), (0, 1), (1, 1), (2, 0), (2, 1))
        if asks is not None:
            room += ((1, 2), (2, 2), (3, 1), (3, 2), (1, 3), (2, 3))
        for wider, taller in room:
            width, height = grid.width + wider, grid.height + taller
            if width * height > MAX_POINTS:
                continue
            found = _fill(n, dict(need), cons, pairs, rows, width, height,
                          per_point, fresh_starts,
                          random.Random(_seed(n, edges) + 7 * wider + taller),
                          asks=asks)
            if found is not None:
                rows = found
                break
    if key(rows, _drawing(n, edges, cons, rows, None, asks)[3])[:2] == (0, 0):
        rows = _squeeze(n, dict(need), cons, pairs, rows, level, _seed(n, edges),
                        prefer, asks, known)
    if (cons.is_empty() and not pairs and asks is None and prefer != "shape"
            and len(rows) > len(rows[0])):
        rows = [list(col) for col in zip(*rows)]        # wider than tall

    found = _drawing(n, edges, cons, rows, sides, asks)
    found_key = key(rows, found[3])
    if asks is not None and start_key <= found_key:
        # The drawing it began with asks for nothing more: the same figure,
        # with the components that were asked about on the places that suit.
        found = _drawing(n, edges, cons, given, sides, asks)
        if verify_drawing(n, edges, found[0], found[1], found[2]):
            return drawing
        return _trimmed(n, edges, need, cons, pairs, sides, given, found,
                        key, start_key, asks)
    smaller = found[0].width * found[0].height < grid.width * grid.height
    if found_key >= start_key or (found_key[:2] == start_key[:2] and not smaller):
        # No better - or only tidier at the same size, and the construction's
        # drawing has an order to it that counting bends does not see: its
        # chains run along rows. It is given up for room, not for tidiness.
        # What it can still lose is wire: points no component needs.
        return _trimmed(n, edges, need, cons, pairs, sides, given, drawing,
                        key, start_key, asks)
    if verify_drawing(n, edges, found[0], found[1], found[2]):
        return drawing                          # never believed unchecked
    found[3]["compact"] = (grid.width * grid.height, found[0].width * found[0].height)
    return found


def _as_wished(n, edges, cons, candidates, border, pairs, wishes, prefer, level,
               asks=None, found=None):
    """The drawing of lowest cost, wishes and all, or None if no candidate
    meets the pins.

    `compact` gives up the construction's order only for room. Here the wishes
    say what order is worth, so the lowest cost simply wins, whatever its
    size. Each candidate is also tried turned left to right, which costs the
    construction nothing and is all some drawings need.

    With `asks` every drawing considered meets them all: they are not weighed
    against the wishes. `found` is one that does, to begin from, since the
    construction knows nothing of them."""
    if any(e.u == e.v for e in edges):
        return None
    wishes, weight = Wishes(wishes, edges), PREFER[prefer]
    need = dict(Counter((min(e.u, e.v), max(e.u, e.v)) for e in edges))
    sides = {side: tuple(ids) for side, ids in (border or {}).items() if ids}
    asks = _Asks(asks, edges) if asks else None

    def drawn(rows):
        return _drawing(n, edges, cons, rows, sides, asks, wishes)

    def cost(rows):
        return _key(cons, rows, drawn(rows)[3], pairs, weight, wishes)

    starts = []
    for drawing in [*candidates, *([found] if found else [])]:
        rows = _rows_of(*drawing[:3], cons.bottom)
        for way in (rows, [row[::-1] for row in rows]):
            if way not in starts and cost(way)[:2] == (0, 0):
                starts.append(way)
    starts.sort(key=cost)                       # stable: the construction's order
    # The best of each number of rows first: a second start of the same shape
    # ends where the first did.
    shapes = [len(rows) for rows in starts]
    starts = [starts[i] for i in sorted(range(len(starts)),
                                        key=lambda i: (shapes[:i].count(shapes[i]), i))]
    known, best = [], None

    def squeezed(rows):
        if len(rows) * len(rows[0]) > MAX_POINTS:
            return rows
        return _squeeze(n, need, cons, pairs, rows,
                        "fast" if len(rows) * len(rows[0]) > LARGE else level,
                        _seed(n, edges), prefer, asks, known, wishes)

    for rows in starts[:min(STARTS.get(level, 1), WISH_STARTS)]:
        rows = squeezed(rows)
        if best is None or cost(rows) < cost(best):
            best = rows
    while best is not None and weight and len(best) * len(best[0]) <= LARGE:
        width, height = len(best[0]), len(best)
        now = cost(best)[2]
        rng = random.Random(int(_seed(n, edges) + now))

        def again(rows, fresh, allow):
            return _fill(n, need, cons, pairs, rows, width, height,
                         LEVELS[level][0], fresh, rng, allow, False, asks,
                         wishes, weight)

        left = _allowance(now, wishes.room(width, height), weight, FINE_STEP)
        found = again(best, WISH_LAST, left) if left >= 0 else None
        if found:
            best = squeezed(found)
            continue
        # None is cheaper. Of those that cost the same the plainest is taken.
        tries = [again(None, 1, now - wishes.room(width, height))
                 for _ in range(WISH_LAST)]
        best = min([best, *(rows for rows in tries if rows)], key=cost)
        break
    if best is None:
        return None
    found = drawn(best)
    if verify_drawing(n, edges, found[0], found[1], found[2]):
        return None                             # never believed unchecked
    found[3]["cost"] = cost(best)[2]
    return found


def build_compact_layout(n, edges, constraints=None, border=None,
                         prefer="balanced", asks=None, wishes=None):
    """The orthogonal drawing, squeezed. Same arguments and return shape as
    build_orthogonal_layout; call it only after check_planar_topology.

    It starts from the orthogonal candidate that is best by this module's own
    ranking, which puts the bottom node keeping to its row before size. The
    construction's plain drawing always has it as a bar down there, and
    squeezing that one keeps it so.

    `border` asks for more than a pin can: {"left": [edge ids], "right":
    [edge ids]} names components that should stand upright on that border, as
    a port or a source does at the edge of a circuit. Pinning their nodes
    only brings each node to the border somewhere. It ranks with the pins.

    `asks` is a list of `Ask`s: single components that are to stand upright
    or lie flat, one way round, and in an order. They rank with the pins, and
    report["unasked"] is how much of them the drawing misses - 0 when it
    keeps them all. A drawing is then searched for from one candidate, and on
    somewhat larger grids too if it does not come out at this size.

    `wishes` is a list of `wishes.Wish`es: what each way a component can stand
    is worth, in grid points. The drawing is then the one whose points, bends
    and unkept wishes cost least together, and report["cost"] is that sum. A
    wish is weighed, not obeyed; what has to hold belongs in the pins, or in
    `asks`: given both, the asks are kept and the wishes decide the rest.

    `prefer` says what a smaller drawing is worth:

        "shape"     nothing that changes how the figure reads: it gets no
                    wider, no taller, and no node gains a bend
        "balanced"  a bend costs a grid point
        "compact"   size comes first and bends are free

    Pins rank first whichever it is. A drawing of more than LARGE grid points
    is searched with the "fast" budget, and one of more than MAX_POINTS not
    at all. Above the "fast" search level the search
    is run from several candidates, and each preference is also given what
    the stricter ones found. The search from the best candidate comes first,
    and another result takes its place only by meeting a pin or being
    smaller, never by being tidier at the same size. So "compact" is never
    larger than "balanced", and "balanced" is never both larger than "shape"
    and costlier in size plus bends.

    report["compact"] is (area before, area after) when the search found
    something better, and absent when the orthogonal drawing stands.
    report["border"] is [(side, edge id, met)] when `border` was given and the
    drawing is the search's.
    """
    cons = constraints or Constraints()
    by_id = {e.id: e for e in edges}
    pairs = [(side, (min(by_id[i].u, by_id[i].v), max(by_id[i].u, by_id[i].v)))
             for side, ids in sorted((border or {}).items()) for i in ids]
    if prefer not in PREFER:
        raise ValueError(f"unknown preference {prefer!r}; expected one of "
                         f"{', '.join(PREFER)}")
    level = getattr(visibility, "SEARCH_LEVEL", "thorough")
    visibility.set_search_level(BUILD.get(level, level))
    try:
        candidates = orthogonal_candidates(n, edges, constraints)
    finally:
        visibility.set_search_level(level)
    starts = STARTS.get(level, 1)
    if wishes and not asks:
        found = _as_wished(n, edges, cons, candidates, border, pairs, wishes,
                           prefer, level)
        if found is not None:
            return found
    large = min(d[0].width * d[0].height for d in candidates) > LARGE
    if large:
        starts = 1

    def key(drawing, weight):
        return _key(cons, _rows_of(*drawing[:3], cons.bottom), drawing[3],
                    pairs, weight)

    def pick(found, weight):
        """The first of `found`, unless a later one is better by the
        preference's own measure and also meets a pin the first misses or is
        smaller. Not for being tidier at the same size: that is the rule
        `compact` keeps for one search, kept here across several. A drawing
        reached from another start is as much a stranger to the
        construction's order as one the search made itself."""
        def rank(drawing):
            k = key(drawing, weight)
            return k[:3] + (drawing[0].width * drawing[0].height,) + k[3:]
        best = found[0]
        for drawing in found[1:]:
            mine, its = rank(best), rank(drawing)
            if its < mine and (its[:2] < mine[:2] or its[3] < mine[3]):
                best = drawing
        return best

    known = []                  # grids that failed, shared by every search

    def squeezed(stage):
        """The search run from each of the best few candidates, best first.
        "shape" has one start: it promises a figure no wider or taller than
        the one it began with, and that means little from a second one."""
        weight = PREFER[stage]
        ranked = sorted(range(len(candidates)),
                        key=lambda i: (key(candidates[i], weight), i))
        return [compact(n, edges, constraints, candidates[i], border, stage,
                        known=known)
                for i in ranked[:1 if stage == "shape" else starts]]

    if asks:
        first = min(range(len(candidates)),
                    key=lambda i: (key(candidates[i], PREFER[prefer]), i))
        asked = compact(n, edges, constraints, candidates[first], border,
                        prefer, asks)
        if wishes and not asked[3].get("unasked"):
            wished = _as_wished(n, edges, cons, candidates, border, pairs, wishes,
                                prefer, level, asks, asked)
            if wished is not None and not wished[3].get("unasked"):
                return wished
        return asked
    if starts == 1 and not large:
        return squeezed(prefer)[0]          # "fast": one search, nothing more

    # Where the search ends depends on where it starts, and each preference
    # ranks the candidates its own way - so "compact" could come out larger
    # than "shape". Each preference is therefore also given what the stricter
    # ones before it found, and is searched once more from there: whatever
    # "shape" reaches is open to "balanced", and both to "compact". Its own
    # first search comes first all the same - the one "fast" would return -
    # and gives way only as `pick` says.
    best = None
    for stage in PREFER:
        found = squeezed(stage)
        if best is not None:
            again = [] if large else [compact(n, edges, constraints, best,
                                              border, stage, known=known)]
            found = found + [best] + again
        best = pick(found, PREFER[stage])
        if stage == prefer:
            return best
