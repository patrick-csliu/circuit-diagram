"""The gallery of the docs shows everything there is, in real circuits.

A new component type, a new option of a mark or of a part: it has to be drawn in
some example. The list of symbols, ``gallery/components.md``, does not count.
"""
import re
import sys
from dataclasses import MISSING, fields
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

import docs_hooks  # noqa: E402
from circuit_diagram import (At, Box, Coupling, Current, Diagram, Label, Mesh,  # noqa: E402
                             Note, OpAmp, Part, Switch, Voltage)
from circuit_diagram.annotate import NOTE_SIDES, SIDES  # noqa: E402
from circuit_diagram.components import PLACE_ONLY, TYPES  # noqa: E402
from circuit_diagram.part import LIKE  # noqa: E402


@pytest.fixture(scope='module')
def shown() -> list[Diagram]:
    """Every figure of the gallery's circuits."""
    made, old = [], Diagram.__init__

    def init(self, *args, **kw):
        old(self, *args, **kw)
        made.append(self)

    Diagram.__init__ = init
    try:
        for page in sorted((ROOT / 'docs/gallery').glob('*.md')):
            if page.stem != 'components':
                text = page.read_text(encoding='utf-8')
                for code in re.findall(r'^```python draw\n(.*?)^```', text,
                                       re.S | re.M):
                    docs_hooks.run(code)
    finally:
        Diagram.__init__ = old
    return made


def _marks(shown, kind) -> list:
    return [m for f in shown for m in f.annotations if isinstance(m, kind)]


def _specs(shown, kind) -> list:
    return [p.spec for f in shown for p in f.placements.values()
            if isinstance(p.spec, kind)]


def _own(shown) -> list[Part]:
    return [c.type.art for f in shown for c in f.circuit.components.values()
            if c.type.art is not None]


def _never_set(kind, given: list, but=()) -> set[str]:
    """The options of ``kind`` that every one of ``given`` leaves out."""
    options = {f.name: f.default for f in fields(kind)
               if f.default is not MISSING and f.name not in but}
    return {name for name, usual in options.items()
            if all(getattr(one, name) == usual for one in given)}


def test_every_component_is_in_a_circuit(shown):
    used = {c.type.name for f in shown for c in f.circuit.components.values()
            if c.type.art is None}
    assert set(TYPES) - PLACE_ONLY - used == set()


def test_every_way_an_op_amp_and_a_switch_stand(shown):
    amps = _specs(shown, OpAmp)
    assert {a.flip for a in amps} == {True, False}
    assert {a.facing for a in amps} == {'right', 'left'}
    assert any(a.cc and a.ee for a in amps)
    switches = _specs(shown, Switch)
    assert {s.to for s in switches} == {'a', 'b'}
    assert len({s.facing for s in switches}) > 1
    pins = {len(c.connected_pins) for f in shown
            for c in f.circuit.components.values() if c.type.name == 'switch'}
    assert pins == {2, 3}


@pytest.mark.parametrize('kind', [Voltage, Current, Mesh, Note, Coupling])
def test_every_option_of_a_mark(shown, kind):
    # Any mark takes the last two alike, so one that shows them is enough.
    assert _never_set(kind, _marks(shown, kind), but=('offset', 'style')) == set()


def test_what_every_mark_takes_and_where_labels_go(shown):
    marks = _marks(shown, (Voltage, Current, Mesh, Note, Coupling))
    assert any(m.offset for m in marks) and any(m.style for m in marks)
    labels = [Label.of(n, v) for f in shown for n, v in (f.labels or {}).items()]
    assert {v.side for v in labels} >= set(SIDES)
    assert any(v.offset for v in labels) and any(v.style for v in labels)
    assert {n.side for n in _marks(shown, Note)} == set(NOTE_SIDES)
    assert {m.direction for m in _marks(shown, Mesh)} == {'cw', 'ccw'}
    segments = {m.segment in f.circuit.components for f in shown
                for m in f.annotations if isinstance(m, Current)}
    assert segments == {True, False}            # on a part, and on a wire


def test_every_kind_of_part_of_your_own(shown):
    own = _own(shown)
    assert {len(p.pins) for p in own} >= {1, 2, 3, 4}
    assert any(len(p.pins) == 2 and p.placed_by_at for p in own)    # a speaker
    assert {p.like for p in own} == {None, *(k for n in LIKE.values() for k in n)}
    assert _never_set(Part, own) == set()
    placed = _specs(shown, At)
    assert any(a.flip for a in placed) and any(a.facing != 'right' for a in placed)


def test_a_network_box_on_one_side_and_on_two(shown):
    boxes = [b for f in shown for b in f.boxes.values() if isinstance(b, Box)]
    assert {len(b.ports()) for b in boxes} == {1, 2}
    assert any(b.fill for b in boxes) and any(b.depth for b in boxes)
