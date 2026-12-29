"""The symbol sheet: every two-terminal component as a unit square.

Four of the same component joined into one closed square -- a single grid cell
-- going round ``a -> b -> c -> d -> a``. So every direction appears exactly once
in one picture:

          0 deg, rightward
        a ---------------- b
        |                  |
  270 deg, up        90 deg, down
        |                  |
        d ---------------- c
          180 deg, leftward

Side by side like that, an orientation bug stands out: a symbol that flips when
it should not, a polarity mark on the wrong end, a lead that does not reach the
corner. And because a square is a closed loop, each one is a real circuit and is
validated like any other figure.

Only two-terminal types can close a square, which is what decides this sheet's
contents rather than what is drawable: ``gnd`` has one pin, an ``opamp`` has
five and is placed by an ``OpAmp`` rather than a segment, ``K`` and ``T`` are
relations with no placement of their own, and ``wire`` exists only in placements.
The switch is drawn in its two-pin (SPST) form; the two-way one, placed by a
``Switch``, is on the dressing sheet.
"""
from __future__ import annotations

from circuit_diagram import Diagram
from circuit_diagram.autoplace import PITCH
from circuit_diagram.components import TYPES

#: Cannot close a square: too few pins, too many, or not a symbol at all.
SKIP = {"opamp", "K", "T", "wire"}

#: The four sides, going round: (name, from, to, start, end, label side).
#: One grid cell each, the same grid both solvers draw on.
G = PITCH
SIDES = [
    ("X0",   "a", "b", (0, 0), (G, 0), "above", r"0^\circ"),
    ("X90",  "b", "c", (G, 0), (G, G), "right", r"90^\circ"),
    ("X180", "c", "d", (G, G), (0, G), "below", r"180^\circ"),
    ("X270", "d", "a", (0, G), (0, 0), "left",  r"270^\circ"),
]


def two_terminal() -> list[str]:
    """Types that can close a square, in registry order."""
    return [name for name, t in TYPES.items()
            if name not in SKIP and not t.relation
            and len(t.required_pins) == 2]


def square(type_name: str) -> Diagram:
    """Four of ``type_name`` joined corner to corner, one per direction."""
    netlist, placement, sides = [], {}, {}
    for name, u, v, (x1, y1), (x2, y2), side, label in SIDES:
        nodes = (u, v, None) if type_name == "switch" else (u, v)
        netlist.append((type_name, name, nodes, label))
        placement[name] = f"({x1:g},{y1:g})-({x2:g},{y2:g})"
        sides[name] = side
    return Diagram(netlist, placement, label_sides=sides, title=type_name)


def build(out) -> list[tuple[str, str, list]]:
    """Write one square per type under ``out``. Returns (filename, type,
    problems), the same shape as the other gallery sections."""
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for rank, type_name in enumerate(two_terminal(), start=1):
        # Numbered because the type name alone is not a safe filename: `V` and
        # `v` are different components but the same file on a case-insensitive
        # filesystem. The number also puts the directory in sheet order.
        name = f"{rank:02d}-{type_name}.svg"
        figure = square(type_name)
        (out / name).write_text(figure.svg(), encoding="utf-8")
        written.append((name, type_name, figure.problems()))
    (out / "index.html").write_text(_page(written), encoding="utf-8")
    return written


def _page(written) -> str:
    cells = "".join(
        f'<figure class="{"bad" if problems else ""}">'
        f'<img src="{name}" alt="{type_name}">'
        f'<figcaption><code>{type_name}</code></figcaption></figure>'
        for name, type_name, problems in written
    )
    return f"""<!doctype html>
<meta charset="utf-8">
<title>Component symbols</title>
<style>
  body {{ font: 14px system-ui, sans-serif; margin: 2rem; background: #fafafa;
          color: #222; }}
  h1 {{ font-size: 1.3rem; }}
  p.note {{ color: #666; max-width: 46rem; }}
  .grid {{ display: grid; gap: .75rem;
           grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); }}
  figure {{ margin: 0; padding: .5rem; background: #fff; border-radius: 6px;
            border: 1px solid #e4e4e7; text-align: center; }}
  figure.bad {{ border-color: #b91c1c; }}
  img {{ width: 100%; aspect-ratio: 1; object-fit: contain; }}
  figcaption {{ font-size: .85rem; }}
</style>
<h1>Component symbols</h1>
<p class="note">Every two-terminal type as a unit square: four of the same
component joined corner to corner, going round, so each of 0, 90, 180 and 270
degrees appears once. Each square is a closed loop and is validated like any
other circuit. <code>gnd</code> has one pin and cannot close a square.</p>
<div class="grid">{cells}</div>
"""
