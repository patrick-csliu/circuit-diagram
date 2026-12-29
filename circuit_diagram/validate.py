"""Cross-check the drawing against the netlist.

Topology is stated in the netlist and geometry is stated in ``place``, so the two
can be compared. Build the drawn graph -- placed components plus the virtual
wires that supply corners -- split it into connected pieces, and require an exact
correspondence with the netlist's nets.

This catches what a drawing tool with no electrical model cannot: a wire you
forgot, and a wire you did not mean to draw.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from .components import JOINED
from .model import Circuit
from .place import EPS, Placement, Point, is_wire, pin_points


class ValidationError(ValueError):
    """The drawing and the netlist disagree."""


@dataclass(frozen=True)
class Issue:
    kind: str
    message: str

    def __str__(self) -> str:
        return self.message


class _Union:
    """Union-find over quantised points."""

    def __init__(self) -> None:
        self._parent: dict[tuple[int, int], tuple[int, int]] = {}

    def add(self, p: Point) -> tuple[int, int]:
        k = p.key()
        self._parent.setdefault(k, k)
        return k

    def find(self, k):
        parent = self._parent
        root = k
        while parent[root] != root:
            root = parent[root]
        while parent[k] != root:  # path compression
            parent[k], k = root, parent[k]
        return root

    def union(self, a: Point, b: Point) -> None:
        ra, rb = self.find(self.add(a)), self.find(self.add(b))
        if ra != rb:
            self._parent[rb] = ra


def problems(circuit: Circuit, placements: dict[str, Placement],
             boxes: dict | None = None) -> list[Issue]:
    """Every inconsistency between ``circuit`` and ``placements``.

    Returns an empty list when the drawing matches the netlist. Reports all
    problems at once rather than stopping at the first. ``boxes`` are network
    boxes: they join no nets, so the only thing checked is that every port
    terminal has something ending on it.
    """
    if not placements:
        return []

    found: list[Issue] = []

    # Placement is all-or-nothing for connectivity: an unplaced component leaves
    # holes that would masquerade as disconnected nets, so report and stop.
    unplaced = [c.name for c in circuit.placeable if c.name not in placements]
    if unplaced:
        found.append(Issue(
            "unplaced",
            f"{len(unplaced)} component(s) in the netlist have no placement: "
            f"{', '.join(sorted(unplaced))}. Place all of them, or none."
        ))
        return found

    union, nets_at, pin_locations = _connectivity(circuit, placements)

    found += _same_place(circuit, placements)
    found += _shorts(nets_at)
    found += _landed_on(circuit, placements, union, nets_at)
    found += _split_nets(circuit, union, pin_locations)
    found += _dangling(circuit, placements, union, nets_at)
    if boxes:
        from .box import unattached
        found += [Issue("dangling", message)
                  for message in unattached(boxes, placements)]
    return found


def _same_place(circuit, placements) -> list[Issue]:
    """Two parts between the same two points: one is drawn over the other."""
    at: dict = {}
    for name, p in placements.items():
        comp = circuit.components.get(name)
        if comp is None or p.virtual or comp.type.open_terminal or p.is_point \
                or p.hung:
            continue                    # nothing drawn there, or only a mark
        at.setdefault(frozenset(e.key() for e in p.endpoints()), []).append(name)
    return [Issue("overlap",
                  f"{' and '.join(names)} are in the same place, "
                  f"{placements[names[0]].start}-{placements[names[0]].end}, so "
                  f"one is drawn over the other. Move one of them")
            for names in at.values() if len(names) > 1]


def _connectivity(circuit: Circuit, placements: dict[str, Placement]):
    """Work out what is joined to what.

    Returns the union-find over drawn points, ``root -> {net: [pins there]}``,
    and ``net -> [pin points]``. Split out so :func:`pieces` and
    :func:`problems` share one notion of connectivity -- including the
    T-junction rule, which is easy to get subtly different if written twice.
    """
    union = _Union()
    nets_at: dict[tuple[int, int], dict[str, list[str]]] = defaultdict(
        lambda: defaultdict(list))
    pin_locations: dict[str, list[Point]] = defaultdict(list)

    # Coincident points are the same electrical place; a wire additionally joins
    # its own two ends. A component never joins its own pins.
    for name, placement in placements.items():
        union.add(placement.start)
        union.add(placement.end)
        if placement.virtual or is_wire(name, circuit):
            union.union(placement.start, placement.end)
        elif placement.spec is not None:
            # A part with more pins than ends -- an op-amp -- puts them where
            # its own art does, which is not either end of its segment.
            for point in pin_points(circuit[name], placement).values():
                union.add(point)

    _join_tees(circuit, placements, union)
    _join_leads(circuit, placements, union)
    _join_grounds(circuit, placements, union)

    for name, placement in placements.items():
        if placement.virtual or is_wire(name, circuit):
            continue
        comp = circuit[name]
        for pin, point in pin_points(comp, placement).items():
            net = comp.net_of(pin)
            nets_at[union.find(point.key())][net].append(f"{name}.{pin}")
            pin_locations[net].append(point)
    return union, nets_at, pin_locations


def pieces(circuit: Circuit,
           placements: dict[str, Placement]) -> dict[str, list[list[Point]]]:
    """Each net's pin points, grouped into the connected pieces they are drawn
    in. One piece per net means the net is fully wired; more means wires are
    missing, and which points to join.
    """
    union, _, pin_locations = _connectivity(circuit, placements)
    out: dict[str, list[list[Point]]] = {}
    for net, points in sorted(pin_locations.items()):
        groups: dict[tuple[int, int], list[Point]] = defaultdict(list)
        seen: set[tuple[int, int]] = set()
        for point in points:
            if point.key() in seen:
                continue                       # two pins on one spot
            seen.add(point.key())
            groups[union.find(point.key())].append(point)
        out[net] = list(groups.values())
    return out


def _interior(p: Point, a: Point, b: Point) -> bool:
    """Does ``p`` lie strictly between ``a`` and ``b`` on the segment ``ab``?"""
    abx, aby = b - a
    apx, apy = p - a
    length = math.hypot(abx, aby)
    if length < EPS:
        return False
    # Perpendicular distance from the line, then position along it.
    if abs(abx * apy - aby * apx) / length > EPS:
        return False
    t = (apx * abx + apy * aby) / (length * length)
    return EPS < t < 1.0 - EPS


def _join_tees(circuit, placements, union) -> None:
    """Union any point landing on a wire's interior with that wire.

    A pin or corner touching the middle of a wire is a T-junction and is
    connected, which is what lets one rail serve several branches. Two segments
    merely crossing are *not* joined -- only an endpoint meeting a wire's
    interior counts, so an X crossing stays unconnected as schematic convention
    requires.
    """
    wires = [
        pl for name, pl in placements.items()
        if pl.virtual or is_wire(name, circuit)
    ]
    if not wires:
        return
    points = [p for pl in placements.values() for p in pl.endpoints()]
    points += [point for name, pl in placements.items() if pl.spec is not None
               for point in pin_points(circuit[name], pl).values()]
    for wire in wires:
        for point in points:
            if _interior(point, wire.start, wire.end):
                union.union(point, wire.start)


def _lead_at(comp, placement: Placement, point: Point) -> Point | None:
    """The end of ``placement`` whose lead ``point`` lies on, if it is on one.

    A two-pin component is a lead, a body and a lead. A lead is a wire in all
    but name, so something ending on one is joined to that pin; the body
    joins nothing.
    """
    from .symbols import lead_stop

    if (placement.virtual or placement.spec is not None
            or len(comp.connected_pins) != 2
            or comp.type.behaviour in ("port", "grey port", "tap")
            or not _interior(point, placement.start, placement.end)):
        return None
    stops = [s or 0.0 for s in lead_stop(comp) or (0.0, 0.0)]
    at = placement.start.distance(point) - placement.length / 2.0
    if at < -stops[0] - EPS:
        return placement.start
    if at > stops[1] + EPS:
        return placement.end
    return None


def _join_leads(circuit, placements, union) -> None:
    """Union a wire's end that lands on a component's lead with that pin.

    It is drawn joined there, dot and all, so it is joined. Whether the two
    belong together is then the ordinary question of which nets meet.
    """
    wires = [pl for name, pl in placements.items()
             if pl.virtual or is_wire(name, circuit)]
    if not wires:
        return
    for name, placement in placements.items():
        comp = circuit.components.get(name)
        if comp is None or placement.virtual:
            continue
        for wire in wires:
            for point in wire.endpoints():
                pin = _lead_at(comp, placement, point)
                if pin is not None:
                    union.union(point, pin)


def _join_grounds(circuit, placements, union) -> None:
    """Every ground symbol on a net is the same node, wire or no wire.

    That is the schematic convention: a figure holding two circuits gives each
    its own ground rather than running a wire between them, and the two are
    still one net. Without this, such a figure reads as a net drawn in two
    pieces -- and wire completion would helpfully join them.
    """
    grounds: dict[str, list[Point]] = defaultdict(list)
    for name, placement in placements.items():
        if placement.virtual or is_wire(name, circuit):
            continue
        comp = circuit[name]
        if comp.type.behaviour not in JOINED:
            continue
        for pin, point in pin_points(comp, placement).items():
            grounds[comp.net_of(pin)].append(point)
    for points in grounds.values():
        for point in points[1:]:
            union.union(points[0], point)


def shorts(circuit: Circuit, placements: dict[str, Placement]) -> list[Issue]:
    """Only the nets that are drawn joined and should not be."""
    return _shorts(_connectivity(circuit, placements)[1])


def _shorts(nets_at) -> list[Issue]:
    """One drawn piece carrying pins of more than one net is a short."""
    out = []
    for _, nets in nets_at.items():
        if len(nets) > 1:
            names = sorted(nets)
            detail = "; ".join(
                f"{n}: {', '.join(sorted(nets[n]))}" for n in names)
            out.append(Issue(
                "short",
                f"nets {' and '.join(repr(n) for n in names)} are drawn joined, "
                f"but the netlist keeps them separate ({detail})"
            ))
    return out


def _landed_on(circuit, placements, union, nets_at) -> list[Issue]:
    """Something ends partway along a component, which draws it joined there.

    On a lead that is only wrong when the lead belongs to another net. On the
    body it is always wrong: there is nothing there to join.
    """
    from .symbols import lead_stop

    ends = []
    for name, p in placements.items():
        comp = circuit.components.get(name)
        if p.virtual or comp is None:
            ends += [(name, name, point) for point in p.endpoints()]
        else:
            ends += [(name, f"{name}.{pin}", point)
                     for pin, point in pin_points(comp, p).items()]
    out = []
    for name, p in placements.items():
        comp = circuit.components.get(name)
        if (comp is None or p.virtual or p.spec is not None
                or comp.type.behaviour in ("port", "grey port", "tap")):
            continue                            # nothing is drawn between ends
        nets = [comp.net_of(pin) for pin in comp.connected_pins]
        if len(nets) == 1:
            nets *= 2                           # a ground is one net throughout
            stops = (0.0, 0.0)
        else:
            stops = [s or 0.0 for s in lead_stop(comp) or (0.0, 0.0)]
        seen = set()
        for owner, what, point in ends:
            if (owner == name or point.key() in seen
                    or not _interior(point, p.start, p.end)):
                continue
            here = set(nets_at.get(union.find(point.key()), ()))
            if not here:
                continue                        # a loose wire, reported as one
            at = p.start.distance(point) - p.length / 2.0
            lead = (nets[0] if at < -stops[0] + EPS else
                    nets[1] if at > stops[1] - EPS else None)
            if lead is not None and here == {lead}:
                continue
            seen.add(point.key())
            out.append(Issue(
                "short",
                f"{what} at {point} lands on {name!r}, between its ends, so "
                f"the two are drawn joined. Move one of them, or end it on "
                f"one of {name!r}'s own pins"))
    return out


def _split_nets(circuit, union, pin_locations) -> list[Issue]:
    """A net whose pins land in several pieces is missing wires."""
    out = []
    for net_name, points in sorted(pin_locations.items()):
        roots = {union.find(p.key()) for p in points}
        if len(roots) > 1:
            groups = defaultdict(list)
            for p in points:
                groups[union.find(p.key())].append(str(p))
            where = "; ".join(
                "{" + ", ".join(sorted(set(g))) + "}" for g in groups.values())
            out.append(Issue(
                "split",
                f"net {net_name!r} is drawn in {len(roots)} disconnected "
                f"pieces: {where}. Add wire(s) in the placement to join them."
            ))
    return out


def _dangling(circuit, placements, union, nets_at) -> list[Issue]:
    """A wire touching no component pin connects nothing."""
    out = []
    for name, placement in placements.items():
        if not (placement.virtual or is_wire(name, circuit)):
            continue
        root = union.find(placement.start.key())
        if not nets_at.get(root):
            out.append(Issue(
                "dangling",
                f"wire {name!r} at {placement.start}-{placement.end} touches no "
                f"component pin"
            ))
    return out


def check(circuit: Circuit, placements: dict[str, Placement],
          boxes: dict | None = None) -> None:
    """Raise :class:`ValidationError` if the drawing disagrees with the netlist."""
    raise_for(problems(circuit, placements, boxes))


def raise_for(found: list[Issue]) -> None:
    """Raise :class:`ValidationError` if anything was found."""
    if found:
        bullets = "\n".join(f"  - {issue}" for issue in found)
        raise ValidationError(
            f"{len(found)} problem(s) between the netlist and the placement:\n{bullets}"
        )


__all__ = ["Issue", "ValidationError", "check", "pieces", "problems",
           "raise_for", "shorts"]
