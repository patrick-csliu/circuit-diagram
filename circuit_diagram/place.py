"""Placement: where components sit.

Placement is optional, but authoritative when given. Each entry states a
component's endpoints; the first endpoint is the component's first-listed pin,
which for a two-terminal part is ``p``, the ``+`` terminal.

Corners come from ``wire`` components that appear only here. A wire is
electrically a short, so it gives a net its drawn geometry without altering the
topology the netlist declares.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

from .model import Circuit, Component

#: Coordinates within this distance are the same point. Placement is written by
#: hand on a nominal integer grid, so the tolerance only has to absorb the
#: rounding in values like 0.1+0.2 -- not any real modelling slack.
EPS = 1e-6


class PlacementError(ValueError):
    """A placement entry is malformed or inconsistent with the netlist."""


@dataclass(frozen=True)
class Point:
    x: float
    y: float

    def __sub__(self, other: "Point") -> tuple[float, float]:
        return self.x - other.x, self.y - other.y

    def distance(self, other: "Point") -> float:
        return math.hypot(*(self - other))

    def key(self) -> tuple[int, int]:
        """Quantised identity, so coincident endpoints hash together."""
        q = 1.0 / EPS
        return round(self.x * q), round(self.y * q)

    def __str__(self) -> str:
        def n(v: float) -> str:
            return f"{v:g}"
        return f"({n(self.x)},{n(self.y)})"


@dataclass
class Placement:
    """One component's drawn segment."""

    name: str
    start: Point
    end: Point
    #: Set for wires, which exist only here and have no netlist row.
    virtual: bool = False
    #: How a part with more pins than a segment has ends was placed: the
    #: ``OpAmp`` or ``Switch`` the caller wrote. Its pins come from this, not from the
    #: segment, which only says where the symbol goes and which way it faces.
    spec: object = None
    #: A ground placed at a point: its stem is art, hanging from ``start``, so
    #: it keeps its length whatever the scale. ``end`` was never written.
    hung: bool = False

    @property
    def length(self) -> float:
        return self.start.distance(self.end)

    @property
    def angle(self) -> float:
        """Direction from start to end, in radians."""
        dx, dy = self.end - self.start
        return math.atan2(dy, dx)

    def endpoints(self) -> tuple[Point, Point]:
        return self.start, self.end

    @property
    def is_point(self) -> bool:
        """A tap is placed at one point, so its start and end coincide."""
        return self.start.key() == self.end.key()


_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_SEG = re.compile(
    rf"^\s*\(\s*({_NUM})\s*,\s*({_NUM})\s*\)\s*-\s*\(\s*({_NUM})\s*,\s*({_NUM})\s*\)\s*$"
)
_PT = re.compile(rf"^\s*\(\s*({_NUM})\s*,\s*({_NUM})\s*\)\s*$")


def is_point_type(comp: Component) -> bool:
    """A one-pin open terminal -- a tap -- is placed at a point, not along a
    segment: it is only a mark on a net, with no lead of its own."""
    return comp.type.behaviour == "tap"


def _hung(name: str, at: Point, comp: Component) -> Placement:
    """A one-pin symbol hanging from ``at`` the way its type says, as long as
    its art makes it: a ground straight down, on a stem of fixed length."""
    dx, dy = comp.type.hang
    return Placement(name, at, Point(at.x + dx, at.y + dy), hung=True)


def _is_point_text(text: object) -> bool:
    """Is a placement entry one point, rather than a segment?"""
    if isinstance(text, str):
        return _PT.match(text) is not None
    return (isinstance(text, (tuple, list)) and len(text) == 2
            and not any(isinstance(v, (tuple, list, str)) for v in text))


def did_you_mean(name: str, known) -> str:
    """The end of a message about a name that is not there: the nearest one."""
    from difflib import get_close_matches
    known = [str(k) for k in known]
    near = ([k for k in known if k.lower() == str(name).lower()]
            or get_close_matches(str(name), known, 1, 0.5))
    return f". Did you mean {near[0]!r}?" if near else ""


def fresh(name: str, *taken) -> str:
    """``name``, or the first of ``name_2``, ``name_3`` ... that none of the
    collections ``taken`` holds: a wire made here never replaces another."""
    out, n = name, 1
    while any(out in names for names in taken):
        n += 1
        out = f"{name}_{n}"
    return out


def _finite(name: str, *values: float) -> None:
    if not all(map(math.isfinite, values)):
        raise PlacementError(f"{name}: a coordinate has to be an ordinary "
                             f"number, not {', '.join(map(str, values))}")


def parse_point(text: object, name: str) -> Point:
    """Parse ``"(x,y)"``, or a coordinate pair."""
    if isinstance(text, str):
        m = _PT.match(text)
        if not m:
            raise PlacementError(
                f'{name}: write a single point, "(x,y)", not {text!r}')
        x, y = float(m.group(1)), float(m.group(2))
    else:
        try:
            x, y = (float(v) for v in text)  # type: ignore[union-attr]
        except (TypeError, ValueError):
            raise PlacementError(
                f'{name}: write a single point, "(x,y)" or (x, y), not '
                f"{text!r}") from None
    _finite(name, x, y)
    return Point(x, y)


def parse_segment(text: object, name: str) -> tuple[Point, Point]:
    """Parse ``"(x1,y1)-(x2,y2)"``, or a pair of coordinate pairs."""
    if isinstance(text, str):
        m = _SEG.match(text)
        if not m:
            raise PlacementError(
                f"{name}: cannot read placement {text!r}; "
                f'expected "(x1,y1)-(x2,y2)"'
            )
        x1, y1, x2, y2 = (float(g) for g in m.groups())
    else:
        try:
            (x1, y1), (x2, y2) = text  # type: ignore[misc]
            x1, y1, x2, y2 = float(x1), float(y1), float(x2), float(y2)
        except (TypeError, ValueError) as exc:
            raise PlacementError(
                f"{name}: cannot read placement {text!r}; expected "
                f'"(x1,y1)-(x2,y2)" or ((x1,y1),(x2,y2))'
            ) from exc

    _finite(name, x1, y1, x2, y2)
    start, end = Point(x1, y1), Point(x2, y2)
    if start.distance(end) < EPS:
        raise PlacementError(
            f"{name}: placement is zero-length at {start}"
        )
    return start, end


def ends(text: object, name: str) -> tuple[Point, ...]:
    """The points of a placement entry: one, or a segment's two."""
    if _is_point_text(text):
        return (parse_point(text, name),)
    return parse_segment(text, name)


def as_text(entry, name: str):
    """A placement entry given as numbers, written the way text is."""
    if not isinstance(entry, (tuple, list)):
        return entry
    return "-".join(f"({p.x!r},{p.y!r})" for p in ends(entry, name))


def parse_placement(entries: dict, circuit: Circuit) -> dict[str, Placement]:
    """Build placements from ``{name: segment}``.

    Names not in the netlist are taken to be wires, which is the only kind of
    component that may appear here and nowhere else. An op-amp is written as an
    :class:`~circuit_diagram.opamp.OpAmp` and a two-way switch as a
    :class:`~circuit_diagram.switch.Switch` instead of a segment, and each
    brings its own lead wires with it. Any coordinate may name a pin of another
    entry, as ``R1.n`` (:mod:`circuit_diagram.pinref`).
    """
    from .at import bind
    from .pinref import resolved

    if not hasattr(entries, "items"):
        raise PlacementError(
            f"a placement maps each name to where it goes, as "
            f"{{'R1': '(0,0)-(3,0)'}}, not {type(entries).__name__}")
    entries = resolved(bind(entries, circuit), circuit)
    parts = spec_kinds()

    placements: dict[str, Placement] = {}

    for name, text in entries.items():
        if not isinstance(name, str):
            raise PlacementError(f"placement key must be a string, got {name!r}")
        comp = circuit.components.get(name)
        if isinstance(text, tuple(parts.values())):
            placements.update(_place_spec(name, text, comp))
            continue
        if comp is not None and comp.type.name == "opamp":
            raise PlacementError(
                f"{name}: an op-amp has five pins, so it is not placed along a "
                f"segment -- write OpAmp(at=..., inp=..., ...), which says "
                f"where the triangle goes and where each wire runs to")
        if (comp is not None and comp.type.name == "switch"
                and len(comp.connected_pins) > 2):
            raise PlacementError(
                f"{name}: a two-way switch has three pins, so it is not placed "
                f"along a segment -- write Switch(at=..., p=..., a=..., "
                f"b=...), which says where the symbol goes and where each wire "
                f"runs to")
        if (comp is not None and comp.type.art is not None
                and comp.type.art.placed_by_at):
            pins = ", ".join(f"{pin}=..." for pin in comp.type.pins)
            why = (f"{len(comp.type.pins)} pins" if len(comp.type.pins) > 2 else
                   "two pins that are not opposite each other")
            raise PlacementError(
                f"{name}: a {comp.type.name} has {why}, so it is not placed along "
                f"a segment -- write At('(x,y)', {pins}), which says where the "
                f"middle of it goes and where each wire runs to")
        if comp is not None and is_point_type(comp):
            point = parse_point(text, name)
            placements[name] = Placement(name, point, point)
            continue
        if (comp is not None and comp.type.hang is not None
                and _is_point_text(text)):
            placements[name] = _hung(name, parse_point(text, name), comp)
            continue
        if isinstance(text, str) and _PT.match(text):
            raise PlacementError(
                f"{name}: only a ground or a tap is placed at a single point; "
                f'{"a wire" if comp is None else "a " + comp.type.name} needs '
                f'a segment "(x1,y1)-(x2,y2)"')
        start, end = parse_segment(text, name)

        if comp is None:
            # Not in the netlist, so it must be a wire adding corners.
            placements[name] = Placement(name, start, end, virtual=True)
            continue

        if comp.is_relation:
            raise PlacementError(
                f"{name}: a {comp.type.name} is a relation between components "
                f"and has no placement of its own; it is drawn from the "
                f"placements of {' and '.join(comp.nodes)}"
            )
        _check_length(comp, start, end)
        placements[name] = Placement(name, start, end)

    return placements


def spec_kinds() -> dict[str, type]:
    """The objects that place a part with more pins than a segment has ends,
    by the component type each one places. ``"part"`` stands for every type of
    the user's own: a schematic file keys its entry by that, not by the type's
    name, which might be any word."""
    from .at import At
    from .opamp import OpAmp
    from .switch import Switch
    return {"opamp": OpAmp, "switch": Switch, "part": At}


def corner_along(start: Point, way: tuple[float, float], target: Point) -> Point:
    """Where a wire that leaves ``start`` going ``way`` turns onto ``target``."""
    return (Point(target.x, start.y) if way[0] else Point(start.x, target.y))


def _place_spec(name: str, spec, comp: Component | None
                ) -> dict[str, Placement]:
    """An ``OpAmp`` or a ``Switch`` as its symbol's segment plus the leads it
    asks for."""
    if spec_kinds()["part"] is type(spec):
        spec.check(name)                    # bound to its part, so it fits
        return _spec_placements(name, spec, comp)
    cls = type(spec).__name__
    kind = next(t for t, c in spec_kinds().items() if isinstance(spec, c))
    a_part = {"opamp": "an op-amp", "switch": "a two-way switch"}[kind]
    if comp is None:
        raise PlacementError(
            f"{name}: {cls}(...) places {a_part}, but {name!r} is not in the "
            f"netlist. Add ({kind!r}, {name!r}, (...), None) to it.")
    if comp.type.name != kind:
        raise PlacementError(
            f"{name}: {cls}(...) places {a_part}, and {name!r} is a "
            f"{comp.type.name}")
    if kind == "switch" and len(comp.connected_pins) < 3:
        raise PlacementError(
            f"{name}: Switch(...) places a two-way switch, and {name!r} has "
            f"only two pins -- place it along a segment, \"(x1,y1)-(x2,y2)\"")
    spec.check(name)
    return _spec_placements(name, spec, comp)


def _spec_placements(name: str, spec, comp: Component) -> dict[str, Placement]:
    start, end = spec.axis(name)
    out = {name: Placement(name, start, end, spec=spec)}
    for lead, (a, b) in spec.leads(name, comp.connected_pins).items():
        out[lead] = Placement(lead, a, b, virtual=True)
    return out


def _check_length(comp: Component, start: Point, end: Point) -> None:
    """A segment must be long enough to hold the symbol's fixed-length body."""
    # A one-pin marker -- a ground, a tap -- hangs off a single point, so its
    # segment is a stub whose length says only which way the symbol faces. One
    # of the user's own is drawn whole at the far end of it.
    if len(comp.type.pins) == 1 and comp.type.art is None:
        return
    length = start.distance(end)
    if length + EPS < comp.type.body:
        raise PlacementError(
            f"{comp.name}: segment {start}-{end} is {length:g} units long, "
            f"shorter than the {comp.type.body:g}-unit body of a "
            f"{comp.type.name}. Body length is fixed by the art; leads absorb "
            f"slack, so a segment cannot be shorter than its body."
            + (" If its drawing is in pixels or millimetres, load it with "
               "width=10 or so." if comp.type.art is not None else "")
        )


def lead_names(placements: dict[str, Placement], circuit: Circuit) -> set[str]:
    """The wires that parts placed by an object made for themselves."""
    return {lead for n, p in placements.items() if p.spec is not None
            for lead in p.spec.leads(n, circuit[n].connected_pins)}


def scaled(placements: dict[str, Placement], circuit: Circuit,
           factor: float, named: dict | None = None) -> dict[str, Placement]:
    """Every placement with its coordinates multiplied by ``factor``.

    How ``component_scale`` is drawn: the grid shrinks while the art does not,
    so each segment is checked again against the body it has to hold.

    A part placed by an object keeps its size too, so its pins do not move with
    the grid: its leads are worked out again rather than scaled, and a wire
    drawn straight to a pin's own coordinates cannot follow it and is refused.
    ``named`` holds the entries that name such a pin instead, already looked up
    at this scale.
    """
    out: dict[str, Placement] = {}
    named = named or {}
    parts = {n: p.spec for n, p in placements.items() if p.spec is not None}
    made = lead_names(placements, circuit)
    pins = {point.key(): f"{n}.{pin}" for n, spec in parts.items()
            for pin, point in pin_points(circuit[n], placements[n]).items()}
    for name, p in placements.items():
        if p.spec is not None:
            spec = named.get(name) or p.spec.scaled(factor)
            out.update(_spec_placements(name, spec, circuit[name]))
            continue
        if name in made:
            continue                        # a lead: worked out again above
        if factor != 1.0 and name not in named:
            for point in p.endpoints():
                if point.key() in pins:
                    pin = pins[point.key()]
                    raise PlacementError(
                        f"{name} ends on {pin}'s own coordinates, which do "
                        f"not move with the grid, so component_scale="
                        f"{1 / factor:g} would pull them apart. Write {pin} "
                        f"in place of the numbers, so that it follows the pin.")
        if p.hung:
            out[name] = _hung(name, parse_point(named[name], name)
                              if name in named else
                              Point(p.start.x * factor, p.start.y * factor),
                              circuit[name])
            continue
        if name not in named:
            start = Point(p.start.x * factor, p.start.y * factor)
            end = Point(p.end.x * factor, p.end.y * factor)
        elif p.is_point:
            start = end = parse_point(named[name], name)
        else:
            start, end = parse_segment(named[name], name)
        comp = circuit.components.get(name)
        if comp is not None and not p.virtual:
            try:
                _check_length(comp, start, end)
            except PlacementError as error:
                raise PlacementError(
                    f"{error} -- component_scale={1 / factor:g} shrinks the "
                    f"grid that far; use a smaller scale or a longer "
                    f"segment") from None
        out[name] = Placement(name, start, end, virtual=p.virtual)
    return out


def pin_points(comp: Component, placement: Placement) -> dict[str, Point]:
    """Map each connected pin of ``comp`` to a drawn point.

    Two-terminal parts run first-pin to second-pin along the segment. A part
    with more pins was placed by an object, which knows where its art puts them.
    """
    if placement.spec is not None:
        placed = placement.spec.pins(comp.name)
        return {pin: placed[pin] for pin in comp.connected_pins
                if pin in placed}
    pins = comp.connected_pins
    if not pins:
        return {}
    points = {pins[0]: placement.start}
    if len(pins) > 1:
        points[pins[1]] = placement.end
    return points


def is_wire(name: str, circuit: Circuit) -> bool:
    return name not in circuit.components


__all__ = [
    "EPS",
    "Placement",
    "PlacementError",
    "Point",
    "is_wire",
    "parse_placement",
    "parse_segment",
    "pin_points",
]
