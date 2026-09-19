"""Component type registry.

Each entry declares a component type's pins and how it is drawn. Pin order is
fixed per type and is the order used in the netlist tuple's ``nodes`` field, and
also the order in which ``place`` endpoints are matched.

Trailing pins may be optional: an op-amp may be written with three pins (no
supply rails) or five. Optional pins are always at the end, so arity alone
determines which are present.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .style import (
    BLACK,
    CAPACITOR,
    CURRENT_DEP,
    CURRENT_INDEP,
    GREY,
    INDUCTOR,
    OPAMP,
    RESISTOR,
    VOLTAGE,
)


@dataclass(frozen=True)
class ComponentType:
    """Declaration of one kind of circuit component.

    ``pins`` lists every pin in netlist order. The first ``len(pins) -
    len(optional_pins)`` are required. ``terminal`` types occupy a segment
    between two points; non-terminal types (the op-amp, a ground) have their own
    placement rules handled by the symbol builder.
    """

    name: str
    pins: tuple[str, ...]
    color: str
    optional_pins: tuple[str, ...] = ()
    #: A relation names other components rather than nets. It has no geometry of
    #: its own and is drawn as an annotation between the components it names.
    relation: bool = False
    #: An open terminal marks a net rather than joining one net to another: a
    #: port's pair, or a single tap. Its own art already marks the point, so no
    #: junction dot is drawn over it and a free end of one is not a loose wire.
    open_terminal: bool = False
    aliases: tuple[str, ...] = field(default=())

    @property
    def required_pins(self) -> tuple[str, ...]:
        if not self.optional_pins:
            return self.pins
        return self.pins[: len(self.pins) - len(self.optional_pins)]

    @property
    def two_terminal(self) -> bool:
        return len(self.pins) == 2 and not self.relation

    def accepts(self, count: int) -> bool:
        """Is ``count`` a legal number of nodes for this type?"""
        return len(self.required_pins) <= count <= len(self.pins)

    def arity_text(self) -> str:
        lo, hi = len(self.required_pins), len(self.pins)
        return str(lo) if lo == hi else f"{lo}-{hi}"


def _t(name, pins, color, **kw) -> ComponentType:
    return ComponentType(name=name, pins=tuple(pins), color=color, **kw)


#: Every supported component type, keyed by the string used in a netlist tuple.
#:
#: Source colours split by *quantity*, not by dependence: voltage sources are red
#: whether independent or dependent, current sources dark red. Independent is
#: drawn as a circle, dependent as a diamond. See docs/art.md.
TYPES: dict[str, ComponentType] = {
    t.name: t
    for t in (
        _t("R", ("p", "n"), RESISTOR),
        _t("L", ("p", "n"), INDUCTOR),
        _t("C", ("p", "n"), CAPACITOR),
        # Polarized capacitor: n-side plate curves outward (a bow). Same pins,
        # same colour, as plain C -- see docs/art.md for the bow's provisional
        # depth.
        _t("Cpol", ("p", "n"), CAPACITOR),
        # Independent sources: circle.
        _t("V", ("p", "n"), VOLTAGE),
        _t("I", ("p", "n"), CURRENT_INDEP),
        # Dependent sources: diamond. Lowercase, matching the old project.
        _t("v", ("p", "n"), VOLTAGE),
        _t("i", ("p", "n"), CURRENT_DEP),
        # Supply rails are optional and trailing, so a 3-tuple means no rails.
        _t("opamp", ("inp", "inn", "out", "cc", "ee"), OPAMP,
           optional_pins=("cc", "ee")),
        _t("amp", ("in", "out"), OPAMP),
        _t("square", ("p", "n"), BLACK),
        _t("xbox", ("p", "n"), BLACK),
        _t("gnd", ("p",), BLACK),
        # An open terminal pair. Nothing is drawn between the two terminals --
        # a port *is* an open circuit. Black terminals are filled dots the size
        # of a junction dot (test20, test21); `gport` is a pair of hollow grey
        # rings, the way test15 draws a port held back from the circuit.
        _t("port", ("p", "n"), BLACK, open_terminal=True),
        _t("gport", ("p", "n"), GREY, open_terminal=True),
        # One terminal on its own, labelled: the 'a' and 'b' of a two-terminal
        # network. A dot, or a grey ring for `gtap`.
        _t("tap", ("p",), BLACK, open_terminal=True),
        _t("gtap", ("p",), GREY, open_terminal=True),
        # SPDT carries a third pin; SPST omits it.
        _t("switch", ("p", "a", "b"), BLACK, optional_pins=("b",)),
        # Mutual coupling names two inductors, not two nets.
        _t("K", ("l1", "l2"), INDUCTOR, relation=True),
        # Placement-only wire. Electrically a short, so it never appears in a
        # netlist -- it exists to give a net its drawn corners.
        _t("wire", ("p", "n"), BLACK),
    )
}

#: Types that may not be written in a netlist, only in ``place``.
PLACE_ONLY = frozenset({"wire"})


def get(type_name: str) -> ComponentType:
    """Look up a component type, raising a helpful error if unknown."""
    try:
        return TYPES[type_name]
    except KeyError:
        known = ", ".join(sorted(t for t in TYPES if t not in PLACE_ONLY))
        raise KeyError(
            f"unknown component type {type_name!r}; known types: {known}"
        ) from None
