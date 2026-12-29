"""What every symbol looks like, held to a stored copy.

The other tests check sizes and joints. These catch a symbol that is wrong and
the right size: an arrow the other way round, a ``+`` and ``-`` swapped, a diamond
drawn as a circle. After changing the art on purpose, look at the gallery, then
store the new shapes::

    python tests/test_shapes.py
"""
import json
import re
from pathlib import Path

import pytest

from circuit_diagram import OpAmp, Switch
from circuit_diagram.model import parse_netlist
from circuit_diagram.place import parse_placement
from circuit_diagram.components import PLACE_ONLY, TYPES
from circuit_diagram.layout import build
from circuit_diagram.symbols import Circle

STORED = Path(__file__).with_name("shapes.json")

CASES = {kind: ((kind, "X", ("a", "b"), None), "(0,0)-(3,0)")
         for kind, t in TYPES.items() if len(t.pins) == 2 and not t.relation
         and kind not in PLACE_ONLY}
CASES["switch"] = (("switch", "X", ("a", "b"), None), "(0,0)-(3,0)")
CASES |= {kind: ((kind, "X", ("a",), None), "(0,0)")
          for kind, t in TYPES.items() if len(t.pins) == 1}
for facing in ("right", "left"):
    for flip in (False, True):
        CASES[f"opamp {facing}{' flipped' * flip}"] = (
            ("opamp", "X", ("p", "n", "o", "c"), None),         # ee left out
            OpAmp("(3,3)", facing=facing, flip=flip))
for facing in ("right", "left", "up", "down"):
    CASES[f"two-way {facing}"] = (
        ("switch", "X", ("p", "a", "b"), None), Switch("(3,3)", facing=facing))
CASES["two-way to b"] = (
    ("switch", "X", ("p", "a", "b"), None), Switch("(3,3)", to="b"))


def drawn(case: str) -> list:
    row, place = CASES[case]
    circuit = parse_netlist([row])
    [item] = build(circuit, parse_placement({"X": place}, circuit)).items
    return [["at", item.cx, item.cy, item.angle]] + [
        ["circle", p.cx, p.cy, p.r, p.fill, p.stroke, p.width]
        if isinstance(p, Circle) else ["path", p.d, p.fill, p.stroke, p.width]
        for p in item.primitives]


def _numbers(shape: list) -> tuple[list, list[float]]:
    """A shape's words and its numbers, so that the last digit may differ."""
    text = json.dumps(shape)
    number = r"-?\d+\.?\d*(?:e-?\d+)?"
    hexes = re.sub(r"#[0-9a-fA-F]+", lambda m: "#" + "".join(
        chr(ord("g") + int(c, 16)) for c in m.group()[1:]), text)
    return re.split(number, hexes), [float(n) for n in re.findall(number, hexes)]


@pytest.mark.parametrize("case", CASES)
def test_a_symbol_is_drawn_as_it_was(case):
    stored = json.loads(STORED.read_text(encoding="utf-8"))
    (words, values), (old_words, old) = _numbers(drawn(case)), _numbers(stored[case])
    assert words == old_words
    assert values == pytest.approx(old, abs=2e-5)


def test_every_symbol_is_stored():
    assert set(json.loads(STORED.read_text(encoding="utf-8"))) == set(CASES)


# --- and what the shapes mean -----------------------------------------------

def _middle(d: str) -> float:
    xs = [float(x) for x in re.findall(r"(-?[\d.]+),", d)]
    return sum(xs) / len(xs)


def test_a_current_source_points_at_its_first_pin():
    for kind in ("I", "i"):
        [head] = [s for s in drawn(kind) if s[0] == "path" and s[2] != "none"]
        assert _middle(head[1]) < 0                 # the first pin is at -1.5


def test_a_voltage_sources_plus_is_at_its_first_pin():
    for kind in ("V", "v"):
        glyphs = [s for s in drawn(kind)[2:] if s[0] == "path"
                  and s[3] != "#000000"]            # leads are black
        places = sorted(_middle(g[1]) for g in glyphs)
        assert places[0] < 0 < places[-1]
        assert len([p for p in places if p > 0]) == 1        # the lone minus


if __name__ == "__main__":
    STORED.write_text("{\n" + ",\n".join(
        f"{json.dumps(case)}: {json.dumps(drawn(case))}" for case in CASES)
        + "\n}\n", encoding="utf-8", newline="\n")
    print(f"{len(CASES)} shapes stored in {STORED}")
