"""
What a drawing should look like, as prices.

compact.py looks for the drawing with the lowest cost: its grid points plus
its bends. That says how large and how plain a drawing is, not how it reads. A
`Wish` adds the reading: for one component, what each way of standing costs,
and what it costs not to be at the left or the right border. The prices are in
grid points, so they are weighed against size and bends in one sum, and no
wish is a rule: where it would cost more than it is worth, it is not kept.

This module knows nothing of circuits. Whoever calls it knows which component
is a source or an output, and says so in prices.
"""

#: What each row of a drawing costs beyond the two that any loop needs.
LEVEL = 4

#: The ways a component between nodes u and v can stand, in the order a wish
#: prices them.
OVER, UNDER, BEFORE, AFTER = range(4)       # u over v, under it, left, right

#: The same ways seen from v.
_TURNED = (UNDER, OVER, AFTER, BEFORE)


class Wish:
    """The prices of one component, `edge` its id. `ways` are those of u
    standing over v, under it, left of it and right of it; `left` and `right`
    what it costs not to stand upright on that border."""

    __slots__ = ("edge", "ways", "left", "right")

    def __init__(self, edge, ways=(0, 0, 0, 0), left=0, right=0):
        self.edge, self.ways, self.left, self.right = edge, tuple(ways), left, right


class Wishes:
    """The wishes of a drawing, by the pair of nodes they are about.

    Components between the same two nodes share the grid edges those nodes
    touch along, so they are priced together: the one with the most to lose
    chooses first."""

    def __init__(self, wishes, edges):
        by_id = {e.id: e for e in edges}
        #: The pairs of nodes that have a component between them.
        self.need = {(min(e.u, e.v), max(e.u, e.v)) for e in edges if e.u != e.v}
        self.pairs, self.borders = {}, []
        self._settled = {}                  # the same few come up all the time
        for wish in wishes:
            e = by_id[wish.edge]
            if e.u == e.v:
                continue
            pair = (min(e.u, e.v), max(e.u, e.v))
            ways = (wish.ways if e.u == pair[0]
                    else tuple(wish.ways[_TURNED[k]] for k in range(4)))
            self.pairs.setdefault(pair, []).append((ways, wish.edge))
            for side, price in (("left", wish.left), ("right", wish.right)):
                if price:
                    self.borders.append((side, pair, price, wish.edge))
        for asked in self.pairs.values():
            asked.sort(key=lambda it: (min(it[0]) - max(it[0]), it[1]))

    def room(self, width, height):
        """What a grid costs before anything is drawn on it."""
        return width * height + LEVEL * max(0, height - 2)

    def settle(self, pair, there):
        """(price, {edge id: way}) for the components of `pair`, `there` being
        how many grid edges the two nodes have for each way."""
        key = (pair, *there)
        if key in self._settled:
            return self._settled[key]
        left, price, given = list(there), 0, {}
        for ways, eid in self.pairs[pair]:
            free = [k for k in range(4) if left[k] > 0]
            if not free:
                break                   # a contact missing, which costs far more
            k = min(free, key=lambda k: (ways[k], k))
            left[k] -= 1
            price += ways[k]
            given[eid] = k
        self._settled[key] = price, given
        return price, given

    def price(self, pair, there):
        """What `settle` says the components of `pair` cost."""
        found = self._settled.get((pair, *there))
        return (found or self.settle(pair, there))[0]

    def of(self, rows):
        """(price, {edge id: way}) of a whole grid of owners."""
        height, width = len(rows), len(rows[0])
        there, stands = {}, set()
        for y in range(height):
            for x in range(width):
                v = rows[y][x]
                for upright, p, q in ((False, x + 1, y), (True, x, y + 1)):
                    if v < 0 or p >= width or q >= height:
                        continue
                    w = rows[q][p]
                    if w < 0 or w == v:
                        continue
                    pair = (min(v, w), max(v, w))
                    k = (OVER if v < w else UNDER) if upright else (
                        BEFORE if v < w else AFTER)
                    there.setdefault(pair, [0] * 4)[k] += 1
                    if upright:
                        stands.add((x, pair))
        price, given = 0, {}
        for pair in self.pairs:
            more, ways = self.settle(pair, there.get(pair, (0,) * 4))
            price += more
            given.update(ways)
        for side, pair, cost, _eid in self.borders:
            if (0 if side == "left" else width - 1, pair) not in stands:
                price += cost
        return price, given
