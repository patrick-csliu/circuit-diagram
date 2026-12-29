"""The circuit model, built from a netlist.

The netlist is the required, authoritative statement of topology. It assigns
every component's name and label; ``place`` and ``annotate`` refer back to those
names and never restate them.

A netlist row is a uniform 4-slot tuple::

    (type, name, nodes, label)

``nodes`` is always a tuple, in the pin order declared by the component type.
``label`` is a LaTeX string, or ``None``. An empty string is the same as
``None``: no label. A label running to several lines is written either with
newlines in that string or as a sequence of strings, one per line; both are
kept as a tuple of lines.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from . import components
from .components import ComponentType


class NetlistError(ValueError):
    """A netlist row is malformed, or the netlist as a whole is inconsistent."""


@dataclass
class Component:
    """One named component and the nets its pins connect to."""

    type: ComponentType
    name: str
    #: One entry per pin in :attr:`pins`. An optional pin may be ``None``,
    #: meaning it is neither connected nor drawn.
    nodes: tuple[str | None, ...]
    #: A LaTeX string, a tuple of them (one line each), or ``None``.
    label: str | tuple[str, ...] | None = None

    @property
    def pins(self) -> tuple[str, ...]:
        """Pin names in play, given how many nodes were supplied.

        Arity decides how far into the type's pin list we reach; a ``None``
        entry then suppresses an individual optional pin. Both are needed: an
        op-amp may carry a negative rail and no positive one, which arity alone
        cannot express because optional pins trail.
        """
        return self.type.pins[: len(self.nodes)]

    @property
    def connected_pins(self) -> tuple[str, ...]:
        """Pins that are actually attached to a net, and so actually drawn."""
        return tuple(p for p, n in zip(self.pins, self.nodes) if n is not None)

    @property
    def is_relation(self) -> bool:
        return self.type.relation

    def net_of(self, pin: str) -> str:
        """The net attached to ``pin``.

        Raises :class:`KeyError` if the pin does not exist or is suppressed.
        """
        try:
            net = self.nodes[self.pins.index(pin)]
        except ValueError:
            raise KeyError(
                f"{self.name} ({self.type.name}) has no pin {pin!r}; "
                f"pins are {', '.join(self.pins)}"
            ) from None
        if net is None:
            raise KeyError(f"{self.name}: pin {pin!r} is not connected")
        return net

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<{self.type.name} {self.name} {'-'.join(n or '·' for n in self.nodes)}>"


@dataclass
class Net:
    """An electrical node, and every pin attached to it."""

    name: str
    #: ``(component_name, pin_name)`` pairs, in netlist order.
    connections: list[tuple[str, str]] = field(default_factory=list)

    @property
    def degree(self) -> int:
        return len(self.connections)


@dataclass
class Circuit:
    """A parsed netlist: components, the nets joining them, and relations."""

    components: dict[str, Component] = field(default_factory=dict)
    nets: dict[str, Net] = field(default_factory=dict)
    #: The types this figure's ``parts=`` added, by name.
    types: dict[str, ComponentType] = field(default_factory=dict)

    @property
    def relations(self) -> list[Component]:
        """Components that name other components rather than nets, e.g. ``K``."""
        return [c for c in self.components.values() if c.is_relation]

    @property
    def placeable(self) -> list[Component]:
        """Components with geometry of their own -- everything but relations."""
        return [c for c in self.components.values() if not c.is_relation]

    def of_type(self, type_name: str) -> list[Component]:
        return [c for c in self.components.values() if c.type.name == type_name]

    def behaving(self, *behaviours: str) -> list[Component]:
        """The components layout treats this way (``components.BEHAVIOURS``)."""
        return [c for c in self.components.values()
                if c.type.behaviour in behaviours]

    def __getitem__(self, name: str) -> Component:
        try:
            return self.components[name]
        except KeyError:
            raise KeyError(f"no component named {name!r}") from None


def _check_row(
    row: object, index: int
) -> tuple[str, str, object, str | tuple[str, ...] | None]:
    """Unpack and shape-check one netlist row."""
    where = f"netlist row {index}"
    if not isinstance(row, (tuple, list)):
        raise NetlistError(f"{where}: expected a tuple, got {type(row).__name__}")
    if len(row) != 4:
        raise NetlistError(
            f"{where}: expected 4 slots (type, name, nodes, label), got {len(row)}"
            f" -- {row!r}. Pass None for an absent label."
        )
    type_name, name, nodes, label = row
    if not isinstance(type_name, str) or not isinstance(name, str):
        raise NetlistError(f"{where}: type and name must both be strings -- {row!r}")
    if not name.strip():
        raise NetlistError(f"{where}: the name is empty -- {row!r}")
    if label is not None and not isinstance(label, str):
        # A multi-line label may also arrive as a sequence of lines, which is
        # the same thing as a string with newlines in it.
        if (not isinstance(label, (tuple, list))
                or not all(isinstance(line, str) for line in label)):
            raise NetlistError(
                f"{where}: label must be a string, a sequence of strings "
                f"(one per line) or None, got {type(label).__name__}"
            )
        label = tuple(label)
    # An empty label is no label: '' and ('', '') both mean None.
    if label == "" or (isinstance(label, tuple) and not any(label)):
        label = None
    return type_name, name, nodes, label


def _check_nodes(
    nodes: object, name: str, ctype: ComponentType
) -> tuple[str | None, ...]:
    """Validate the ``nodes`` field and normalise it to a tuple.

    ``None`` is permitted at an optional pin's position, suppressing that pin.
    """
    if isinstance(nodes, str):
        # A bare string is iterable, so accepting it would silently split a
        # multi-character net name into one net per character.
        raise NetlistError(
            f"{name}: nodes must be a tuple, not the string {nodes!r}. "
            f"Write ({nodes!r},) for a single node."
        )
    if not isinstance(nodes, (tuple, list)):
        raise NetlistError(
            f"{name}: nodes must be a tuple, got {type(nodes).__name__}"
        )
    nodes = tuple(nodes)
    if not ctype.accepts(len(nodes)):
        pins = ", ".join(ctype.pins)
        raise NetlistError(
            f"{name}: {ctype.name} takes {ctype.arity_text()} nodes "
            f"({pins}), got {len(nodes)} -- {nodes!r}"
        )

    # Node numbers are natural for a ladder, so accept ints and name the net
    # after the digits. bool is an int subclass, and never a sensible net name.
    nodes = tuple(
        str(n) if isinstance(n, int) and not isinstance(n, bool) else n
        for n in nodes
    )

    required = set(ctype.required_pins)
    for pin, node in zip(ctype.pins, nodes):
        if isinstance(node, str):
            continue
        if node is None:
            if ctype.relation:
                raise NetlistError(f"{name}: a {ctype.name} target cannot be None")
            if pin in required:
                raise NetlistError(
                    f"{name}: pin {pin!r} is required and cannot be None"
                )
            continue
        raise NetlistError(
            f"{name}: node for pin {pin!r} must be a string, or None for an "
            f"optional pin -- got {node!r}"
        )
    return nodes


def parse_netlist(rows, parts=None) -> Circuit:
    """Build a :class:`Circuit` from netlist tuples.

    ``parts`` are component types of the user's own, as
    :class:`~circuit_diagram.part.Part` objects.

    Raises :class:`NetlistError` with a message naming the offending row.
    """
    from .part import types_of

    circuit = Circuit(types=types_of(parts))
    if rows is None or isinstance(rows, (str, bytes)) or not hasattr(
            rows, "__iter__"):
        raise NetlistError(
            f"the netlist must be a list of rows (type, name, nodes, label), "
            f"got {type(rows).__name__}")

    for index, row in enumerate(rows, start=1):
        type_name, name, raw_nodes, label = _check_row(row, index)

        if type_name in components.PLACE_ONLY:
            raise NetlistError(
                f"netlist row {index}: {type_name!r} may only appear in the placement. "
                f"A wire is electrically a short, so it adds drawn corners "
                f"without changing topology."
            )
        try:
            ctype = components.get(type_name, circuit.types)
        except KeyError as exc:
            raise NetlistError(f"netlist row {index}: {exc.args[0]}") from None

        if name in circuit.components:
            raise NetlistError(
                f"netlist row {index}: duplicate component name {name!r}"
            )

        nodes = _check_nodes(raw_nodes, name, ctype)
        circuit.components[name] = Component(ctype, name, nodes, label)

    _join_ground_names(circuit)
    _link_nets(circuit)
    _check_relations(circuit)
    return circuit


#: The names that mean the ground. They are one node, whichever is written.
GROUND_NAMES = ("0", "gnd", "GND")


def _join_ground_names(circuit: Circuit) -> None:
    """Make a netlist that writes the ground in two ways mean one node: the
    way it is written first."""
    used = [n for c in circuit.components.values() if not c.is_relation
            for n in c.nodes if n in GROUND_NAMES]
    if len(set(used)) < 2:
        return
    for name, comp in circuit.components.items():
        if not comp.is_relation and any(n in GROUND_NAMES for n in comp.nodes):
            circuit.components[name] = replace(comp, nodes=tuple(
                used[0] if n in GROUND_NAMES else n for n in comp.nodes))


def _link_nets(circuit: Circuit) -> None:
    """Attach each non-relation pin to its net, creating nets on first use."""
    for comp in circuit.components.values():
        if comp.is_relation:
            continue
        for pin, net_name in zip(comp.pins, comp.nodes):
            if net_name is None:
                continue  # suppressed optional pin: not connected, not drawn
            net = circuit.nets.get(net_name)
            if net is None:
                net = circuit.nets[net_name] = Net(net_name)
            net.connections.append((comp.name, pin))


def _check_relations(circuit: Circuit) -> None:
    """A relation's nodes name components, so resolve and type-check them."""
    for rel in circuit.relations:
        for target in rel.nodes:
            other = circuit.components.get(target)
            if other is None:
                raise NetlistError(
                    f"{rel.name}: names {target!r}, which is not a component. "
                    f"A {rel.type.name} couples two components, not two nets."
                )
            if other.type.name != "L":
                raise NetlistError(
                    f"{rel.name}: couples {target!r}, which is a "
                    f"{other.type.name}, not an inductor"
                )
        if len(set(rel.nodes)) != len(rel.nodes):
            raise NetlistError(f"{rel.name}: cannot couple {rel.nodes[0]!r} to itself")
