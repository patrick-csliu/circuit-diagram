"""The book figures (figures/book.py) as unit tests.

Each is a real circuit, drawn the way the book draws it, with the dressing the
art was measured against. Two things are asserted about every one: it agrees
with its netlist, and no label lands on anything -- another label, an
annotation's mark, or another component's symbol. A change that breaks either
in any book figure fails here rather than waiting to be noticed in the gallery.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from circuit_diagram.layout import _body_box, _hits  # noqa: E402
from circuit_diagram.style import STROKE  # noqa: E402
from figures import book  # noqa: E402


@pytest.mark.parametrize("name", book.names())
def test_a_book_figure_agrees_with_its_netlist(name):
    assert book.figure(name).problems() == []


def overlaps(fig) -> list[str]:
    """Every label that lands on something, as a readable list.

    A label may sit *inside* a mark -- a mesh loop's or a box's own label does
    -- but not across one. A component's label may sit on its own symbol's box
    (it never does, but its body box is not an obstacle to it). A junction dot,
    with the wire's half stroke around it, is an obstacle to every label.
    """
    drawing = fig.build()
    placements, _, _ = fig._drawn()
    bodies = {n: _body_box(fig.circuit.components[n], p)
              for n, p in placements.items() if n in fig.circuit.components}
    reach = STROKE / 2.0
    dots = [(d.cx - d.r - reach, d.cy - d.r - reach,
             d.cx + d.r + reach, d.cy + d.r + reach) for d in drawing.dots]
    found = []
    labels = drawing.labels
    for i, a in enumerate(labels):
        box = a.bounds()
        for b in labels[i + 1:]:
            if _hits(box, b.bounds()):
                found.append(f"label {a.name} on label {b.name}")
        for m in drawing.marks:
            inside = (m[0] <= box[0] and m[1] <= box[1]
                      and box[2] <= m[2] and box[3] <= m[3])
            if not inside and _hits(box, m):
                found.append(f"label {a.name} on a mark at "
                             f"{tuple(round(v, 2) for v in m)}")
        for dot in dots:
            if _hits(box, dot):
                found.append(f"label {a.name} on the dot at "
                             f"({(dot[0] + dot[2]) / 2:g}, "
                             f"{(dot[1] + dot[3]) / 2:g})")
        for n, body in bodies.items():
            own = n == a.name or a.name.startswith(n + "-")
            if not own and _hits(box, body):
                found.append(f"label {a.name} on {n}")
    return found


@pytest.mark.parametrize("name", book.names())
def test_no_label_in_a_book_figure_lands_on_anything(name):
    assert overlaps(book.figure(name)) == []


def test_every_figure_names_the_scan_it_came_from():
    for name, entry in book.CIRCUITS.items():
        assert entry["source"].startswith(
            "test" + name.removeprefix("book-") + "."), name


def test_a_skipped_figure_is_not_also_drawn():
    assert not set(book.SKIPPED) & set(book.CIRCUITS)
