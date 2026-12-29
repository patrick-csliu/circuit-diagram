"""Hand-placed diagonal figures, on the same grid as everything else.

Automatic placement never produces a diagonal -- that is deliberate and tested.
A diagonal appears only where someone puts one, so every figure here is placed
by hand.

The rule every figure follows: **a diagonal edge spans one orthogonal grid cell
in each axis**, so it is the grid times sqrt(2) long and lands on grid points,
and the component body does not change. The grid is the one both solvers emit,
so these sit at the same scale as the automatically placed topologies beside
them on the page.
"""
from __future__ import annotations

from circuit_diagram import Diagram, draw_schematic
from circuit_diagram.autoplace import PITCH
from circuit_diagram.place import Point, is_wire
from circuit_diagram.schematic import write_schematic
from circuit_diagram.validate import _connectivity, _interior
from circuit_diagram.place import EPS

#: One grid cell. A diagonal steps exactly this far in x and in y.
D = PITCH


def _orient(v: float) -> float:
    return 0.0 if abs(v) < EPS else (1.0 if v > 0 else -1.0)


def _crosses(a, b) -> bool:
    """Do two segments meet anywhere but a shared endpoint or a T-junction?

    The same rule the drawing is held to everywhere else: touching end to end is
    a connection, an endpoint landing on another segment's interior is a
    T-junction, and anything else is a crossing.
    """
    def side(px, py, qx, qy, rx, ry):
        return _orient((qx - px) * (ry - py) - (qy - py) * (rx - px))

    def on(px, py, ax, ay, bx, by):
        if side(ax, ay, bx, by, px, py):
            return False
        dot = (px - ax) * (bx - ax) + (py - ay) * (by - ay)
        return -EPS <= dot <= (bx - ax) ** 2 + (by - ay) ** 2 + EPS

    ax, ay, bx, by = a
    cx, cy, dx, dy = b
    o = [side(ax, ay, bx, by, cx, cy), side(ax, ay, bx, by, dx, dy),
         side(cx, cy, dx, dy, ax, ay), side(cx, cy, dx, dy, bx, by)]
    hit = (o[0] != o[1] and o[2] != o[3]) or any(
        [o[0] == 0 and on(cx, cy, ax, ay, bx, by),
         o[1] == 0 and on(dx, dy, ax, ay, bx, by),
         o[2] == 0 and on(ax, ay, cx, cy, dx, dy),
         o[3] == 0 and on(bx, by, cx, cy, dx, dy)])
    if not hit:
        return False
    ends_a = {(ax, ay), (bx, by)}
    ends_b = {(cx, cy), (dx, dy)}
    if ends_a & ends_b:
        return False
    tee = (any(on(px, py, cx, cy, dx, dy) for px, py in ends_a)
           or any(on(px, py, ax, ay, bx, by) for px, py in ends_b))
    return not tee


def _seg(x1, y1, x2, y2):
    return f"({x1:g},{y1:g})-({x2:g},{y2:g})"


def diamond():
    """A Wheatstone bridge drawn the way it is usually taught: a diamond with
    four diagonal arms and the detector across the middle."""
    netlist = [('R', 'R1', ('t', 'l'), 'R_1'), ('R', 'R2', ('t', 'r'), 'R_2'),
               ('R', 'R3', ('l', 'b'), 'R_3'), ('R', 'R4', ('r', 'b'), 'R_4'),
               ('R', 'Rg', ('l', 'r'), 'R_g')]
    placement = {
        'R1': _seg(D, 0, 0, D),      'R2': _seg(D, 0, 2 * D, D),
        'R3': _seg(0, D, D, 2 * D),  'R4': _seg(2 * D, D, D, 2 * D),
        'Rg': _seg(0, D, 2 * D, D),
    }
    return "Wheatstone diamond", netlist, placement


def hub():
    """Four components radiating from one node at 45 degrees, into a square ring.

    This is the shape a high-degree node wants and an orthogonal grid cannot
    give it: a point has four sides, so a fifth wire has to go somewhere else.
    On the diagonal the node stays a point and the wires fan out around it.
    """
    netlist = [('R', f'R{k}', ('hub', 'ring'), None) for k in range(1, 5)]
    corners = [(-D, -D), (D, -D), (D, D), (-D, D)]
    placement = {f'R{k}': _seg(0, 0, dx, dy)
                 for k, (dx, dy) in enumerate(corners, start=1)}
    # The ring: a square joining the four far ends, corner to corner, so no
    # run passes through a corner it does not end at.
    for i, (a, b) in enumerate(zip(corners, corners[1:] + corners[:1])):
        placement[f'W{i}'] = _seg(a[0], a[1], b[0], b[1])
    return "Diagonal hub: four in parallel", netlist, placement


def zigzag():
    """A chain that changes direction at every component: each segment is a
    45-degree step, so every joint is a 90-degree corner turned on its side."""
    netlist = [('R', f'R{k}', (str(k), str(k + 1)), None) for k in range(1, 5)]
    netlist += [('V', 'V1', ('5', '1'), None)]
    placement = {}
    x = y = 0.0
    for k in range(1, 5):
        dy = D if k % 2 else -D
        placement[f'R{k}'] = _seg(x, y, x + D, y + dy)
        x, y = x + D, y + dy
    low = D + PITCH                     # clear of the corners at the bottom
    placement['V1'] = _seg(x, low, 0, low)
    placement['Wa'] = _seg(x, y, x, low)
    placement['Wb'] = _seg(0, low, 0, 0)
    return "Diagonal chain", netlist, placement


def both_ways():
    """The same circuit twice: orthogonal, then with its arms on the diagonal.

    Each orthogonal side is one grid cell; each turned side is one cell in each
    axis, so sqrt(2) longer. The resistors themselves are the same size in both
    -- only the wire either side grows.
    """
    netlist = [('R', 'R1', ('a', 'b'), 'R_1'), ('R', 'R2', ('b', 'c'), 'R_2'),
               ('R', 'R3', ('c', 'd'), 'R_3'), ('R', 'R4', ('d', 'a'), 'R_4')]
    square = {
        'R1': _seg(0, 0, PITCH, 0), 'R2': _seg(PITCH, 0, PITCH, PITCH),
        'R3': _seg(PITCH, PITCH, 0, PITCH), 'R4': _seg(0, PITCH, 0, 0),
    }
    turned = {
        'R1': _seg(D, 0, 2 * D, D), 'R2': _seg(2 * D, D, D, 2 * D),
        'R3': _seg(D, 2 * D, 0, D), 'R4': _seg(0, D, D, 0),
    }
    return [("Square, orthogonal", netlist, square),
            ("The same loop, turned 45 degrees", netlist, turned)]


def catalogue():
    out = [("diamond",) + diamond(), ("hub",) + hub(), ("zigzag",) + zigzag()]
    for stem, (title, netlist, placement) in zip(("square", "square-turned"),
                                                 both_ways()):
        out.append((stem, title, netlist, placement))
    return out


def build(out) -> list[tuple[str, str, list]]:
    """Write every figure under ``out``. Returns (filename, title, problems)."""
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for stem, title, netlist, placement in catalogue():
        figure = Diagram(netlist, placement, title=title)
        name = f"{stem}.svg"
        (out / name).write_text(figure.svg(),
                                encoding="utf-8")
        written.append((name, title, figure.problems()))
    return written


# --- diagonals added to the automatic schematics ------------------------------
#
# The hand-drawn figures above show what a diagonal *can* look like. These show
# diagonals living inside a real drawing: each orthogonal topology is solved as
# usual, its schematic taken as the starting point, and a few components added
# corner to corner across empty grid cells. Nothing the solver placed moves.

#: How many diagonals to add to one circuit, at most.
PER_CIRCUIT = 2

#: The types the added diagonals cycle through, so every symbol is drawn at 45
#: degrees somewhere on the page.
CYCLE = ['R', 'L', 'C', 'Cpol', 'V', 'I', 'v', 'i', 'amp', 'square', 'xbox']

#: Only the box carries text inside it, so give it some to show that at 45.
BOX_LABEL = r'H(s)'

#: Circuits whose diagonal version is drawn by hand instead of having parts
#: added: ``stem -> (title, placement)``. The netlist is left exactly as the
#: orthogonal case has it -- nothing is added -- and only the geometry changes.
#:
#: The Wheatstone bridge is the reason this exists. Its automatic orthogonal
#: drawing is correct but plain, and it is the one circuit everybody knows as a
#: diamond: four arms on the diagonals, the detector across the middle, the
#: source outside. Each arm is one grid cell each way.
HAND_DRAWN = {
    "wheatstone": ("Wheatstone bridge, drawn as a diamond", {
        'R1': _seg(D, 0, 0, D),         'R2': _seg(D, 0, 2 * D, D),
        'R3': _seg(0, D, D, 2 * D),     'R4': _seg(2 * D, D, D, 2 * D),
        'Rg': _seg(0, D, 2 * D, D),
        'V1': _seg(-D, 0, -D, 2 * D),
        'W_top': _seg(-D, 0, D, 0),     'W_bottom': _seg(-D, 2 * D, D, 2 * D),
    }),
}


def _net_of(circuit, placements):
    """A function from a grid point to the net drawn there, or ``None``.

    A point counts when it is a pin, a wire end, or the middle of a wire -- the
    last makes a T-junction, which the validator accepts. The middle of a
    *component* never counts: nothing may be tapped out of a resistor's side.
    """
    union, nets_at, _pins = _connectivity(circuit, placements)
    known = set(union._parent)
    net_of_root = {root: next(iter(nets)) for root, nets in nets_at.items()
                   if len(nets) == 1}
    wires = [pl for name, pl in placements.items()
             if pl.virtual or is_wire(name, circuit)]
    components = [pl for name, pl in placements.items()
                  if not (pl.virtual or is_wire(name, circuit))]

    def net(x, y):
        point = Point(x, y)
        if point.key() in known:
            return net_of_root.get(union.find(point.key()))
        if any(_interior(point, pl.start, pl.end) for pl in components):
            return None
        for pl in wires:
            if _interior(point, pl.start, pl.end):
                return net_of_root.get(union.find(pl.start.key()))
        return None

    return net


def with_diagonals(netlist, title, start=0):
    """The automatic schematic of ``netlist`` with up to ``PER_CIRCUIT``
    diagonal components added. Returns ``(schematic dict, added)``, where
    ``added`` names the new components; ``start`` offsets the type cycle."""
    base = Diagram(netlist, title=title)
    book = base.schematic()
    placements = dict(base.placements)
    net = _net_of(base.circuit, placements)
    drawn = [(pl.start.x, pl.start.y, pl.end.x, pl.end.y)
             for pl in placements.values()]

    xs = [v for s in drawn for v in (s[0], s[2])]
    ys = [v for s in drawn for v in (s[1], s[3])]
    cols = range(int(round(min(xs) / D)), int(round(max(xs) / D)))
    rows = range(int(round(min(ys) / D)), int(round(max(ys) / D)))

    added = []
    for r in rows:
        for c in cols:
            x0, y0 = c * D, r * D
            for a, b in (((x0, y0), (x0 + D, y0 + D)),
                         ((x0 + D, y0), (x0, y0 + D))):
                if len(added) == PER_CIRCUIT:
                    break
                na, nb = net(*a), net(*b)
                if na is None or nb is None or na == nb:
                    continue
                seg = (a[0], a[1], b[0], b[1])
                if any(_crosses(seg, other) for other in drawn):
                    continue
                kind = CYCLE[(start + len(added)) % len(CYCLE)]
                name = f"Dg{len(added) + 1}"
                label = BOX_LABEL if kind == 'square' else None
                book["netlist"].append([kind, name, [na, nb], label])
                book["placement"][name] = _seg(a[0], a[1], b[0], b[1])
                drawn.append(seg)
                added.append(name)
    return book, added


def build_variants(out, catalogue) -> tuple[list, list]:
    """A diagonal variant of every circuit in ``catalogue`` that has room for
    one. Writes each as an SVG and as its schematic, beside each other.

    Returns ``(rows, without)``: rows are ``(filename, title, problems)`` like
    every other section, and ``without`` titles the circuits that had no
    qualifying cell, so the page can say so rather than drop them silently.
    """
    out.mkdir(parents=True, exist_ok=True)
    rows, without, turn = [], [], 0
    for stem, title, netlist in catalogue:
        if stem in HAND_DRAWN:
            drawn_title, placement = HAND_DRAWN[stem]
            book = Diagram(netlist, placement, title=drawn_title).schematic()
        else:
            book, added = with_diagonals(netlist, f"{title}, with diagonals",
                                         turn)
            if not added:
                without.append(title)
                continue
            turn += len(added)
        name = f"{stem}-diagonal.svg"
        figure = draw_schematic(book)
        (out / name).write_text(figure.svg(), encoding="utf-8")
        write_schematic(out / f"{stem}-diagonal.schematic.json", book)
        rows.append((name, book["title"], figure.problems()))
    return rows, without
