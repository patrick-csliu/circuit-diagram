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
    AMP_APEX_INSET,
    BLACK,
    BODY_LENGTH,
    DIODE_BAR,
    DIODE_LENGTH,
    CAP_GAP,
    CAP_GAP_STRAIGHT,
    CAP_PLATE_LENGTH,
    CAPACITOR,
    CURRENT_DEP,
    CURRENT_INDEP,
    DIAMOND_HALF,
    GREY,
    GROUND_BAR_1,
    GROUND_STEM,
    INDUCTOR,
    INDUCTOR_HEIGHT,
    INDUCTOR_JOG,
    INDUCTOR_LENGTH,
    NODE_RADIUS,
    OPAMP,
    OPAMP_SIZE,
    R_AMPLITUDE,
    RESISTOR,
    SOURCE_RADIUS,
    STROKE,
    WINDING_STROKE,
    SWITCH_CONTACT,
    SWITCH_OPEN_HALF,
    SWITCH_OPEN_REACH,
    TERMINAL_RADIUS,
    VOLTAGE,
)

#: What layout does with a type, apart from what it looks like.
#:
#: * ``plain`` -- nothing special;
#: * ``source`` -- goes on the left when it is the circuit's only one;
#: * ``ground`` -- its net goes at the bottom, and every one on a net is the
#:   same node with no wire between them;
#: * ``supply`` -- joined the same way, but not sent to the bottom;
#: * ``port`` -- goes to the left and right borders;
#: * ``grey port`` -- a port held back from the circuit: the wires out to it
#:   are grey, and it is not sent to a border;
#: * ``tap`` -- marks a net at one point, on the end of a short lead.
BEHAVIOURS = ("plain", "source", "ground", "supply", "port", "grey port", "tap")

#: Behaviours whose symbols on one net are one node, wire or no wire.
JOINED = frozenset({"ground", "supply"})


@dataclass(frozen=True)
class ComponentType:
    """Declaration of one kind of circuit component.

    ``pins`` lists every pin in netlist order. The first ``len(pins) -
    len(optional_pins)`` are required. ``terminal`` types occupy a segment
    between two points; non-terminal types (the op-amp, a ground) have their own
    placement rules handled by the symbol builder.

    The rest is what the other modules need to know about a type, so that none
    of them has to go by its name: how layout treats it, and how big it is.
    Lengths are in grid units.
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
    #: A link between two coils that is drawn as the core between them.
    core: bool = False
    aliases: tuple[str, ...] = field(default=())
    #: One of :data:`BEHAVIOURS`.
    behaviour: str = "plain"
    #: Where each lead stops, from the symbol's centre: see
    #: ``symbols.lead_stop``, which is the way to ask. ``None`` is no leads.
    stops: tuple[float, float] | None = None
    #: Half the symbol's extent across its axis: ``symbols.across_half``.
    across: float = BODY_LENGTH / 2.0
    #: The shortest segment that holds it.
    body: float = BODY_LENGTH
    #: For a one-pin symbol placed at a point: where its far end is from there.
    hang: tuple[float, float] | None = None
    #: The user's own shape, a ``part.Part``, where the type has one.
    art: object = field(default=None, compare=False)

    @property
    def required_pins(self) -> tuple[str, ...]:
        if not self.optional_pins:
            return self.pins
        return self.pins[: len(self.pins) - len(self.optional_pins)]

    def accepts(self, count: int) -> bool:
        """Is ``count`` a legal number of nodes for this type?"""
        return len(self.required_pins) <= count <= len(self.pins)

    def arity_text(self) -> str:
        lo, hi = len(self.required_pins), len(self.pins)
        return str(lo) if lo == hi else f"{lo}-{hi}"


def _t(name, pins, color, **kw) -> ComponentType:
    return ComponentType(name=name, pins=tuple(pins), color=color, **kw)


#: Half the length most bodies share, and how far a round cap carries ink past
#: its own endpoint -- which is how far a lead meeting a flat edge holds out.
#: Measure a body's actual ink at the joint before giving it that: see
#: ``symbols.lead_stop``.
_HALF = BODY_LENGTH / 2.0
_EDGE = STROKE / 2.0
_BLOCK = (_HALF + _EDGE,) * 2
_CIRCLE = (SOURCE_RADIUS + _EDGE,) * 2
#: A 90 degree vertex, not a flat edge: the arms cover the cap on their own.
_DIAMOND = (DIAMOND_HALF,) * 2


#: Every supported component type, keyed by the string used in a netlist tuple.
#:
#: Source colours split by *quantity*, not by dependence: voltage sources are red
#: whether independent or dependent, current sources dark red. Independent is
#: drawn as a circle, dependent as a diamond. See docs/art.md.
TYPES: dict[str, ComponentType] = {
    t.name: t
    for t in (
        _t("R", ("p", "n"), RESISTOR, stops=(_HALF, _HALF),
           across=R_AMPLITUDE + WINDING_STROKE / 2.0),
        # The coil's own baseline sits INDUCTOR_JOG away from the leads'
        # centreline (which labels are measured from), so its perpendicular
        # extent grows by that same jog.
        _t("L", ("p", "n"), INDUCTOR,
           stops=(INDUCTOR_LENGTH * BODY_LENGTH / 2.0,) * 2,
           across=INDUCTOR_JOG + INDUCTOR_HEIGHT * BODY_LENGTH),
        _t("C", ("p", "n"), CAPACITOR,
           stops=(CAP_GAP_STRAIGHT / 2.0 + _EDGE,) * 2,
           across=CAP_PLATE_LENGTH / 2.0),
        # Polarized capacitor: n-side plate curves outward (a bow). Same pins,
        # same colour, as plain C -- see docs/art.md for the bow's provisional
        # depth.
        _t("Cpol", ("p", "n"), CAPACITOR,
           stops=(CAP_GAP / 2.0 + _EDGE,) * 2,
           across=CAP_PLATE_LENGTH / 2.0),
        # Conducts from p, its anode, to n, its cathode. Both leads run into
        # solid ink of their own colour.
        _t("D", ("p", "n"), BLACK, stops=(DIODE_LENGTH / 2.0,) * 2,
           across=DIODE_BAR / 2.0),
        # Independent sources: circle.
        _t("V", ("p", "n"), VOLTAGE, behaviour="source", stops=_CIRCLE,
           across=SOURCE_RADIUS),
        _t("I", ("p", "n"), CURRENT_INDEP, behaviour="source", stops=_CIRCLE,
           across=SOURCE_RADIUS),
        # Dependent sources: diamond. Lowercase.
        _t("v", ("p", "n"), VOLTAGE, stops=_DIAMOND, across=DIAMOND_HALF),
        _t("i", ("p", "n"), CURRENT_DEP, stops=_DIAMOND, across=DIAMOND_HALF),
        # Supply rails are optional and trailing, so a 3-tuple means no rails.
        _t("opamp", ("inp", "inn", "out", "cc", "ee"), OPAMP,
           optional_pins=("cc", "ee"), across=OPAMP_SIZE / 2.0),
        # The in-side is the flat back edge (held out); the out-side is the apex.
        _t("amp", ("in", "out"), OPAMP,
           stops=(_HALF + _EDGE, _HALF - AMP_APEX_INSET)),
        _t("square", ("p", "n"), BLACK, stops=_BLOCK),
        _t("xbox", ("p", "n"), BLACK, stops=_BLOCK),
        # One continuous line down to the bars, the widest of which sets how
        # far it reaches across.
        _t("gnd", ("p",), BLACK, behaviour="ground", stops=(0.0, 0.0),
           across=GROUND_BAR_1 / 2.0, hang=(0.0, GROUND_STEM)),
        # An open terminal pair. Nothing is drawn between the two terminals --
        # a port *is* an open circuit. Black terminals are filled dots the size
        # of a junction dot (test20, test21); `gport` is a pair of hollow grey
        # rings, the way test15 draws a port held back from the circuit.
        _t("port", ("p", "n"), BLACK, open_terminal=True, behaviour="port",
           across=NODE_RADIUS),
        _t("gport", ("p", "n"), GREY, open_terminal=True,
           behaviour="grey port", across=TERMINAL_RADIUS),
        # The same rings in black, on black wires.
        _t("oport", ("p", "n"), BLACK, open_terminal=True, behaviour="port",
           across=TERMINAL_RADIUS),
        # One terminal on its own, labelled: the 'a' and 'b' of a two-terminal
        # network. A dot, or a ring for `gtap` and `otap`.
        _t("tap", ("p",), BLACK, open_terminal=True, behaviour="tap",
           across=NODE_RADIUS),
        _t("gtap", ("p",), GREY, open_terminal=True, behaviour="tap",
           across=TERMINAL_RADIUS),
        _t("otap", ("p",), BLACK, open_terminal=True, behaviour="tap",
           across=TERMINAL_RADIUS),
        # SPDT carries a third pin; SPST omits it.
        _t("switch", ("p", "a", "b"), BLACK, optional_pins=("b",),
           # The lead ends at the middle of a filled contact, not at an edge.
           stops=(SWITCH_OPEN_HALF,) * 2, across=SWITCH_OPEN_REACH,
           body=2.0 * (SWITCH_OPEN_HALF + SWITCH_CONTACT)),
        # The two-pin switch, closed; its pins are named as when it is open.
        _t("cswitch", ("p", "a"), BLACK, stops=(SWITCH_OPEN_HALF,) * 2,
           across=SWITCH_CONTACT,
           body=2.0 * (SWITCH_OPEN_HALF + SWITCH_CONTACT)),
        # Mutual coupling names two inductors, not two nets.
        _t("K", ("l1", "l2"), INDUCTOR, relation=True),
        # An ideal transformer: its two windings are coils of the netlist, and
        # this is the core between them.
        _t("T", ("l1", "l2"), INDUCTOR, relation=True, core=True),
        # Placement-only wire. Electrically a short, so it never appears in a
        # netlist -- it exists to give a net its drawn corners.
        _t("wire", ("p", "n"), BLACK),
    )
}

#: Types that may not be written in a netlist, only in ``place``.
PLACE_ONLY = frozenset({"wire"})


def get(type_name: str,
        own: dict[str, ComponentType] | None = None) -> ComponentType:
    """Look up a component type, raising a helpful error if unknown.

    ``own`` are the types a figure's ``parts=`` added. They are looked up first,
    which is how a part takes over a built-in type's shape.
    """
    own = own or {}
    if type_name in own:
        return own[type_name]
    try:
        return TYPES[type_name]
    except KeyError:
        known = ", ".join(sorted({*own, *TYPES} - PLACE_ONLY))
        raise KeyError(
            f"unknown component type {type_name!r}; known types: {known}. "
            f"To use one of your own, give it to the figure with parts=[...]"
        ) from None
