"""A placement that names only some of the components: what it asks for.

The numbers in such a placement are not positions. They say **how each part
stands** -- flat or upright, and which end is uppermost -- and **how the parts
sit to one another**: upright ones from left to right, flat ones from top to
bottom. ``'left'`` and ``'right'`` ask for an edge of the figure instead.

This module reads that, says whether a finished drawing keeps it, and turns a
drawing the way round it was written. Finding the drawing is the business of
:mod:`circuit_diagram.autoplace` and :mod:`circuit_diagram.network_layout`.
"""
from __future__ import annotations

from .model import Circuit
from .place import PlacementError, parse_segment

#: The edges a part may be asked to stand at.
WORDS = ("left", "right")

_EPS = 1e-6


def is_word(value) -> bool:
    return isinstance(value, str) and value.strip().lower() in WORDS


def _two_pin(comp) -> bool:
    return (comp is not None and not comp.is_relation
            and len(comp.connected_pins) == 2)


def check_words(circuit: Circuit, placement: dict | None) -> bool:
    """Are there edges asked for? Raises where they are asked for wrongly.

    One component may be given a word, and two may be given one each. With
    more, or with a coordinate beside it, coordinates say it all.
    """
    if not placement:
        return False
    worded = {n: v.strip().lower() for n, v in placement.items() if is_word(v)}
    if not worded:
        return False
    for name, word in worded.items():
        comp = circuit.components.get(name)
        if comp is None:
            raise PlacementError(f"{name!r} is not in the netlist, so it cannot "
                                 f"go to the {word}")
        if not _two_pin(comp):
            raise PlacementError(
                f"{name}: only a part with two pins can stand at the {word} "
                f"edge; place a {comp.type.name} by its coordinates")
    others = [n for n in placement if n not in worded]
    if others:
        raise PlacementError(
            f"{', '.join(worded)} is given by a word and {', '.join(others)} by "
            f"a coordinate. Use 'left' and 'right' for one or two parts on "
            f"their own, or coordinates for all of them")
    if len(worded) > 2 or len(set(worded.values())) < len(worded):
        raise PlacementError(
            f"{', '.join(f'{n} {w!r}' for n, w in worded.items())}: one part "
            f"can stand at each edge. For more parts give coordinates, such as "
            f"'(0,0)-(0,3)'")
    return True


def words(placement: dict) -> dict[str, str]:
    """``{"left": name, "right": name}`` for the edges asked for."""
    return {v.strip().lower(): n for n, v in placement.items() if is_word(v)}


def spans(circuit: Circuit, placement: dict) -> dict:
    """Each two-pin component that has coordinates, as its two end points."""
    return {name: parse_segment(text, name) for name, text in placement.items()
            if _two_pin(circuit.components.get(name))
            and isinstance(text, str) and not is_word(text)}


def _stands(a, b) -> bool:
    return abs(b.y - a.y) >= abs(b.x - a.x)


def _middle(ends, axis: int) -> float:
    a, b = ends
    return (a.x + b.x) / 2.0 if axis == 0 else (a.y + b.y) / 2.0


def check_level(circuit: Circuit, placement: dict) -> None:
    """A figure that is laid out has no slanted parts, so none can be asked for."""
    for name, (a, b) in spans(circuit, placement).items():
        if abs(a.x - b.x) > _EPS and abs(a.y - b.y) > _EPS:
            raise PlacementError(
                f"{name}: {a}-{b} is at a slant, and a figure that is laid out has "
                f"parts that stand or lie. Ask for one of those, or place every "
                f"part with placement=, where it may slant")


def check_apart(circuit: Circuit, placement: dict) -> None:
    """Two parts given the same place cannot both be there."""
    asked = spans(circuit, placement)
    names = sorted(asked)
    for i, one in enumerate(names):
        for two in names[i + 1:]:
            (a, b), (c, d) = asked[one], asked[two]
            up = _stands(a, b)
            if up != _stands(c, d) or abs(
                    _middle((a, b), 0 if up else 1)
                    - _middle((c, d), 0 if up else 1)) > _EPS:
                continue
            p, q, r, s = ((a.y, b.y, c.y, d.y) if up else (a.x, b.x, c.x, d.x))
            if min(max(p, q), max(r, s)) - max(min(p, q), min(r, s)) > _EPS:
                raise PlacementError(
                    f"{one} and {two} are given the same place, "
                    f"{placement[one]} and {placement[two]}. Move one of them")


def missed(circuit: Circuit, placement: dict, solved: dict) -> tuple[list[str], int]:
    """What the drawing ``solved`` does not keep: in words, and how many of
    the lesser wishes besides.

    The first must hold. The lesser ones are which way along the page a flat
    part runs, and the order of flat parts at one height: they are kept where
    they can be, and a drawing is not refused for them.
    """
    drawn = spans(circuit, {n: v for n, v in solved.items()
                            if n in circuit.components})
    asked = spans(circuit, placement)
    out, lesser = [], 0
    xs = [p.x for ends in drawn.values() for p in ends]
    for side, name in words(placement).items():
        a, b = drawn[name]
        edge = min(xs) if side == "left" else max(xs)
        if not _stands(a, b) or abs(a.x - edge) > _EPS:
            out.append(f"{name} at the {side} edge")
    for name, (a, b) in asked.items():
        c, d = drawn[name]
        up = _stands(a, b)
        if up != _stands(c, d) or (up and (a.y < b.y) != (c.y < d.y)):
            out.append(_wish(circuit, name, a, b))
        elif not up and (a.x < b.x) != (c.x < d.x):
            lesser += 1
    for axis, upright in ((0, True), (1, False)):
        names = sorted(n for n, ends in asked.items() if _stands(*ends) == upright)
        for i, one in enumerate(names):
            for two in names[i + 1:]:
                was = _middle(asked[one], axis) - _middle(asked[two], axis)
                now = _middle(drawn[one], axis) - _middle(drawn[two], axis)
                if abs(was) > _EPS:
                    if was * now <= _EPS * _EPS:
                        first, second = (one, two) if was < 0 else (two, one)
                        out.append(f"{first} {'left of' if upright else 'above'} "
                                   f"{second}")
                elif upright and abs(now) > _EPS:
                    out.append(f"{one} and {two} in one column")
                elif not upright:
                    along = ((_middle(asked[one], 0) - _middle(asked[two], 0))
                             * (_middle(drawn[one], 0) - _middle(drawn[two], 0)))
                    lesser += along < -_EPS
    return out, lesser


def _wish(circuit: Circuit, name: str, a, b) -> str:
    if not _stands(a, b):
        return f"{name} flat"
    nets = [n for n in circuit[name].nodes if n is not None]
    return f"{name} upright with {nets[0] if a.y < b.y else nets[1]!r} on top"


def wishes(circuit: Circuit, placement: dict) -> str:
    """Everything ``placement`` asks for, in words, for a message."""
    asked = spans(circuit, placement)
    out = [f"{n} at the {side} edge" for side, n in words(placement).items()]
    out += [_wish(circuit, n, a, b) for n, (a, b) in asked.items()]
    for axis, upright, said in ((0, True, "from left to right"),
                                (1, False, "from top to bottom")):
        names = sorted((n for n, ends in asked.items()
                        if _stands(*ends) == upright),
                       key=lambda n: _middle(asked[n], axis))
        levels = {round(_middle(asked[n], axis), 6) for n in names}
        if len(levels) > 1:
            out.append(f"{', '.join(names)} {said}")
    return "; ".join(out)


def may_mirror(circuit: Circuit) -> bool:
    """A part of the user's own that hangs from one point is drawn to face
    one way only, so a figure with one has no mirror image."""
    return not any(c.type.art is not None and c.type.hang
                   for c in circuit.components.values())


def misread(circuit: Circuit, placement: dict, solved: dict) -> int:
    """How much of ``solved`` is not where a reader looks for it: the start of
    the circuit at the left border, its end at the right one, and nothing lying
    in the ground wire. What the placement asks for is not counted."""
    from .reading import read
    from .topology import net_graph

    drawn = spans(circuit, {n: v for n, v in solved.items()
                            if n in circuit.components})
    xs = [p.x for ends in drawn.values() for p in ends]
    reading = read(circuit, net_graph(circuit))
    sent = set(words(placement).values())
    lying = sum(
        reading.rail in c.nodes and c.name in drawn and c.name not in placement
        and drawn[c.name][0].y == drawn[c.name][1].y
        for c in circuit.placeable if len(c.connected_pins) == 2)
    astray = sum(
        name is not None and name in drawn and name not in sent
        and any(p.x != edge for p in drawn[name])
        for name, edge in ((reading.start, min(xs, default=0)),
                           (reading.end, max(xs, default=0))))
    return lying + astray


def as_written(circuit: Circuit, placement: dict, solved: dict) -> dict:
    """``solved``, or its mirror image where that is what was written.

    Left and right are a free choice to whatever made the drawing, and not to
    whoever wrote the placement. So the one that keeps more of it is used, and
    of two that keep as much the one that is :func:`misread` less.
    """
    from .network_layout import _turned

    if not may_mirror(circuit):
        return solved
    other = _turned(solved, True, False)

    def rank(drawing) -> tuple:
        broken, lesser = missed(circuit, placement, drawing)
        return len(broken), lesser, misread(circuit, placement, drawing)

    return other if rank(other) < rank(solved) else solved


def engine_asks(circuit: Circuit, placement: dict, edges: list, index: dict,
                along: bool = True) -> list:
    """The placement as the layout engine's ``Ask``s.

    ``edges`` are the engine's, as ``(component, net, net)`` in the order of
    their numbers, and ``index`` numbers the nets. ``along`` also asks which
    way along the page each flat part runs.
    """
    from ._engine.compact import Ask

    asked = spans(circuit, placement)
    number = {name: i for i, (name, _u, _v) in enumerate(edges)}
    out = []
    for upright, axis in ((True, 0), (False, 1)):
        names = [n for n, ends in asked.items() if _stands(*ends) == upright]
        levels = sorted({round(_middle(asked[n], axis), 6) for n in names})
        for name in names:
            a, b = asked[name]
            nets = [n for n in circuit[name].nodes if n is not None]
            ahead = a.y < b.y if upright else a.x < b.x
            first = index[nets[0] if ahead else nets[1]]
            out.append(Ask(number[name], upright,
                           first if upright or along else None,
                           levels.index(round(_middle(asked[name], axis), 6))))
    return out
