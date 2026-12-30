"""Fill in the wires when every component is already placed.

Giving every component's coordinates and leaving the wiring out is a normal way
to draw a circuit: the components are where you want them, and the wires between
them are bookkeeping. This works that bookkeeping out, with :mod:`.routing`.

Nothing here moves a component, or a wire that was written. All that is added is
wire between pins that the netlist says are the same net and the drawing has left
apart. Supply all the wires yourself and nothing is added.
"""
from __future__ import annotations

from .model import Circuit
from .place import Placement, Point, fresh, pin_points
from .routing import find


class RoutingError(ValueError):
    """There is no way for a wire that is needed. ``found`` are the wires that
    could be drawn, as :func:`complete` returns them."""

    def __init__(self, message: str, found: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.found = found or {}


def complete(circuit: Circuit, placements: dict[str, Placement],
             boxes: dict | None = None) -> dict[str, str]:
    """Wires to add so every net is drawn in one piece.

    Returns ``{name: "(x1,y1)-(x2,y2)"}``, empty when nothing is missing.
    Raises :class:`RoutingError` when two pins cannot be reached from one
    another. ``boxes`` are network boxes, which a wire goes round.
    """
    wires, apart = find(circuit, placements, [
        (box.rect(name), [((p.x, p.y), side) for side, p in box.terminals(name)])
        for name, box in (boxes or {}).items()])
    added: dict[str, str] = {}
    for net, runs in wires.items():
        for i, (x1, y1, x2, y2) in enumerate(runs):
            # repr, not six figures: an op-amp's pin is rarely a round number,
            # and a wire rounded short of it would not be joined to it.
            added[fresh(f"W_{net}_{i}", placements, circuit.components, added)] = (
                f"({x1!r},{y1!r})-({x2!r},{y2!r})")
    if apart:
        pins = {point.key(): f"{comp.name}.{pin}" for comp in circuit.placeable
                for pin, point in pin_points(comp, placements[comp.name]).items()}

        def name(at) -> str:
            point = Point(*at)
            return pins.get(point.key(), str(point))

        raise RoutingError("; ".join(
            f"no way was found for the wire from {name(a)} to {name(b)} (net "
            f"{net!r})" for net, (a, b) in apart.items())
            + ". Something is in between: move a part, or write that wire in the "
              "placement yourself", added)
    return added


__all__ = ["RoutingError", "complete"]
