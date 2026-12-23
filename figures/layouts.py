"""The two ways to see a figure's coordinates.

``layout`` is ``Diagram.sketch``: boxes for the components, with the pins, the
wires and the nets all named. ``grid`` is the finished figure with nothing added
but a numbered background, ``Diagram.svg(grid=True)``. Both carry the numbers a
placement is written in, whatever its ``component_scale``.
"""
from __future__ import annotations

from pathlib import Path

from circuit_diagram import Diagram

from . import annotations, opamps


def named_pins() -> Diagram:
    """An RC low-pass where only ``V1`` is placed by numbers alone: every other
    part starts from a pin of the one before it."""
    netlist = [('V', 'V1', ('in', '0'), r'V_s'), ('R', 'R1', ('in', 'out'), r'R'),
               ('C', 'C1', ('out', '0'), r'C'), ('gnd', 'G1', ('0',), None)]
    placement = {
        'V1': '(0,0)-(0,3)',
        'R1': 'V1.p-(3,V1.p)',          # from V1's + pin, level with it
        'C1': 'R1.n-(R1.n,V1.n)',       # from R1's end, down level with V1's -
        'W1': 'V1.n-C1.n',
        'G1': 'C1.n',                   # a ground needs only its point
    }
    return Diagram(netlist, placement, title="placed by pin names",
                   label_sides={'V1': 'left'})


#: The figures shown both ways: a page of op-amp wiring, a three-pin switch, and
#: a placement closed up by ``component_scale``.
FIGURES = {
    "named-pins": named_pins,
    "inverting": opamps.inverting,
    "instrumentation": opamps.instrumentation,
    "switch": annotations.switch,
    "rails": lambda: opamps.rails(2.0),
}


def build(out: Path) -> list[tuple[str, str, list]]:
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, make in FIGURES.items():
        figure = make()
        figure.sketch(str(out / f"{name}-layout.svg"))
        figure.save(str(out / f"{name}-grid.svg"), grid=True)
        for view in ("layout", "grid"):
            title = f"{name}-{view}"
            written.append((f"{title}.svg", title, figure.problems()))
    return written
