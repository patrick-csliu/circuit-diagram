"""Circuits with only some of their parts placed.

What is asked for is in the caption. What to look for: the parts named there
stand as they were asked to, and the rest reads as a circuit somebody would
draw -- no wire going round the houses, nothing hanging loose.
"""
from __future__ import annotations

from pathlib import Path

from circuit_diagram import Diagram


def _row(kind, name, a, b, label=None):
    return (kind, name, (a, b), label or f"{name[0]}_{name[1:]}")


GROUND = ('gnd', 'G', ('0',), None)
FILTER = [_row('V', 'V1', 'a', '0'), _row('R', 'R1', 'a', 'b'),
          _row('C', 'C1', 'b', '0'), _row('R', 'R2', 'b', 'c'),
          _row('C', 'C2', 'c', '0'), GROUND]
BRIDGE = [_row('V', 'V1', 't', '0'), _row('R', 'R1', 't', 'l'),
          _row('R', 'R2', 't', 'r'), _row('R', 'R3', 'l', '0'),
          _row('R', 'R4', 'r', '0'), _row('R', 'R5', 'l', 'r')]
PARALLEL = [_row('V', 'V1', 'a', '0'), _row('R', 'R1', 'a', '0'),
            _row('R', 'R2', 'a', '0'), GROUND]
SERIES = [_row('V', 'V1', 'a', '0'), _row('R', 'R1', 'a', 'b'),
          _row('L', 'L1', 'b', 'c'), _row('C', 'C1', 'c', '0'), GROUND]
LADDER = [_row('V', 'V1', 'a', '0'), _row('R', 'R1', 'a', 'b'),
          _row('R', 'R2', 'b', '0'), _row('R', 'R3', 'b', 'c'),
          _row('R', 'R4', 'c', '0'), _row('R', 'R5', 'c', 'd'),
          _row('R', 'R6', 'd', '0'), GROUND]

CASES = {
    "nothing": (FILTER, None),
    "one-flat": (FILTER, {'R2': '(3,0)-(6,0)'}),
    "one-upright": (BRIDGE, {'R1': '(0,0)-(0,3)'}),
    "source-flat": (PARALLEL, {'V1': '(0,0)-(3,0)'}),
    "upside-down": (LADDER, {'V1': '(0,3)-(0,0)'}),
    "right": (FILTER, {'V1': 'right'}),
    "left-and-right": (LADDER, {'V1': 'right', 'R6': 'left'}),
    "a-row": (SERIES, {'R1': '(0,0)-(3,0)', 'L1': '(3,0)-(6,0)',
                       'C1': '(6,0)-(6,3)'}),
    "order": (FILTER, {'C1': '(0,0)-(0,3)', 'V1': '(3,0)-(3,3)',
                       'C2': '(6,0)-(6,3)'}),
    "two-rows": (BRIDGE, {'R1': '(0,0)-(3,0)', 'R3': '(3,0)-(6,0)',
                          'R2': '(0,3)-(3,3)', 'R4': '(3,3)-(6,3)'}),
    "a-square": (BRIDGE, {'R1': '(3,0)-(3,3)', 'R2': '(6,0)-(6,3)',
                          'R3': '(3,3)-(3,6)', 'R4': '(6,3)-(6,6)',
                          'R5': '(3,3)-(6,3)'}),
    "a-u": (SERIES, {'R1': '(0,0)-(0,3)', 'L1': '(0,3)-(3,3)',
                     'C1': '(3,3)-(3,0)'}),
}


def _said(placement) -> str:
    if not placement:
        return "nothing placed"
    return ", ".join(f"{name}: {at}" for name, at in placement.items())


FIGURES = {
    stem: (lambda net=net, at=at, stem=stem: Diagram(
        net, arrange=at, title=stem.replace("-", " ")), _said(at))
    for stem, (net, at) in CASES.items()}


def captions() -> dict[str, str]:
    return {name: text for name, (_make, text) in FIGURES.items()}


def build(out: Path) -> list[tuple[str, str, list]]:
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, (make, _text) in FIGURES.items():
        figure = make()
        figure.save(str(out / f"{name}.svg"))
        written.append((f"{name}.svg", name, figure.problems()))
    return written
