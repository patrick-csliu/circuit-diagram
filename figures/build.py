"""Build every figure into ``out/`` and write the page that indexes them.

    python figures/build.py

These are the *circuit diagram* tests: they are not assertions, they are things
to look at. The unit tests in ``tests/`` never write an SVG; this never asserts
anything. What it does report is each figure's ``problems()`` beside it on the
index, so a figure that disagrees with its own netlist is visible without
opening it.

Deterministic: the random circuits are seeded, so two builds give the same
bytes.
"""
from __future__ import annotations

import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from figures import (annotations, book, components,   # noqa: E402
                     coupling, layouts, octilinear, opamps, partial, parts,
                     topologies)


def build(out: Path) -> dict:
    """Write everything under ``out``. Returns what was written, per section."""
    made = {
        "components": components.build(out / "components"),
        "annotations": annotations.build(out / "annotations"),
        "opamps": opamps.build(out / "opamps"),
        "partial": partial.build(out / "partial"),
        "coupling": coupling.build(out / "coupling"),
        "parts": parts.build(out / "parts"),
        "layouts": layouts.build(out / "layouts"),
        "book": book.build(out / "book"),
        "topologies": topologies.build(out / "topologies"),
        "octilinear": octilinear.build(out / "octilinear"),
    }
    made["variants"], without = octilinear.build_variants(
        out / "octilinear", topologies.catalogue())
    (out / "index.html").write_text(_index(made, without), encoding="utf-8")
    return made


def _tiles(folder, rows, captions=None) -> str:
    """One tile per figure. ``captions`` maps a title to a second, smaller
    caption line -- what a book figure leaves out, say."""
    captions = captions or {}
    out = []
    for name, title, problems in rows:
        flag = ("" if not problems else
                f'<p class="bad">{len(problems)} problem'
                f'{"s" if len(problems) > 1 else ""}: '
                f'{problems[0].kind}</p>')
        extra = captions.get(title)
        extra = f'<p class="small">{escape(extra)}</p>' if extra else ""
        out.append(
            f'<figure class="{"bad" if problems else ""}">'
            f'<a href="{folder}/{name}"><img src="{folder}/{name}" alt="{title}"></a>'
            f'<figcaption>{title}{extra}{flag}</figcaption></figure>'
        )
    return "".join(out)


def _pairs(rows) -> str:
    """Each diagonal variant beside the automatic figure it was made from."""
    out = []
    for name, title, problems in rows:
        original = name.replace("-diagonal.svg", ".svg")
        schematic = name.replace(".svg", ".schematic.json")
        flag = ("" if not problems else
                f'<p class="bad">{len(problems)} problem'
                f'{"s" if len(problems) > 1 else ""}: {problems[0].kind}</p>')
        out.append(
            f'<div class="pair{" bad" if problems else ""}">'
            f'<figure><a href="topologies/{original}"><img src="topologies/{original}" '
            f'alt="automatic"></a><figcaption>automatic</figcaption></figure>'
            f'<figure><a href="octilinear/{name}"><img src="octilinear/{name}" '
            f'alt="{title}"></a><figcaption>{title} &middot; '
            f'<a class="plain" href="octilinear/{schematic}">schematic</a>'
            f'{flag}</figcaption></figure></div>'
        )
    return "".join(out)


def _index(made: dict, without=()) -> str:
    bad = sum(1 for rows in made.values() for _n, _t, p in rows if p)
    counted = sum(len(rows) for rows in made.values())
    verdict = (f'<p class="ok">All {counted} circuits agree with their '
               f'netlists.</p>' if not bad else
               f'<p class="bad">{bad} of {counted} circuits disagree with '
               f'their netlist &mdash; see the red captions.</p>')
    book_notes = {name: book.caption(name) for name in book.names()}
    skipped = "; ".join(f"{name} ({escape(why)})"
                        for name, why in book.SKIPPED.items())
    return f"""<!doctype html>
<meta charset="utf-8">
<title>Circuit diagram figures</title>
<style>
  body {{ font: 14px system-ui, sans-serif; margin: 2rem; background: #fafafa;
          color: #222; }}
  h1 {{ font-size: 1.4rem; margin-bottom: .25rem; }}
  h2 {{ font-size: 1.05rem; margin: 2rem 0 .25rem; }}
  p.note {{ color: #666; max-width: 48rem; }}
  p.ok {{ color: #15803d; font-weight: 600; }}
  p.bad {{ color: #b91c1c; font-weight: 600; margin: .2rem 0 0; font-size: .8rem; }}
  .grid {{ display: grid; gap: .75rem;
           grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); }}
  figure {{ margin: 0; padding: .5rem; background: #fff; border-radius: 6px;
            border: 1px solid #e4e4e7; }}
  figure.bad {{ border-color: #b91c1c; }}
  img {{ width: 100%; height: 170px; object-fit: contain; }}
  figcaption {{ font-size: .8rem; color: #444; text-align: center;
                margin-top: .35rem; }}
  a.plain {{ color: #2563eb; }}
  p.small {{ margin: .2rem 0 0; font-size: .72rem; color: #777; }}
  .pairs {{ display: grid; gap: .75rem;
            grid-template-columns: repeat(auto-fill, minmax(460px, 1fr)); }}
  .pair {{ display: grid; grid-template-columns: 1fr 1fr; gap: .5rem; }}
  .pair.bad figure {{ border-color: #b91c1c; }}
</style>

<h1>Circuit diagram figures</h1>
<p class="note">Built by <code>python figures/build.py</code>. Nothing here
asserts anything &mdash; these are for looking at. Each circuit's
<code>problems()</code> is reported under it, so a figure that disagrees with
its own netlist shows up without being opened.</p>
{verdict}

<h2>Component symbols</h2>
<p class="note">Every two-terminal type as a unit square &mdash; four of the
same component joined corner to corner, so 0, 90, 180 and 270 degrees each appear
once. The sheet that shows an orientation bug at a glance.
<a class="plain" href="components/index.html">Open it on its own</a>.</p>
<div class="grid">{_tiles("components", made["components"])}</div>

<h2>Labels and annotations</h2>
<p class="note">The dressing: what is drawn beside a circuit rather than in it.
A voltage mark on each side and the three spans it can take, a current arrow at
every spot it can take, mesh loops turning both ways, labels on several lines,
the open terminals with the grey run-out that reaches one, text styles, network
boxes, a two-way switch facing each way, wires that cross, black rings and a closed
switch, and one circuit drawn at two component scales.</p>
<div class="grid">{_tiles("annotations", made["annotations"])}</div>

<h2>Op-amp circuits</h2>
<p class="note">Placed by hand and drawn tight, naming a pin
&mdash; <code>U1.inn</code> &mdash; wherever a wire has to be level with one.
Every wire should run straight into its pin, with no small step on the way; the
last two are one placement at two component scales. The sources are in
<code>figures/opamps.py</code>.</p>
<div class="grid">{_tiles("opamps", made["opamps"], opamps.captions())}</div>

<h2>Hints for some of the parts</h2>
<p class="note">The parts named under each figure were given in
<code>arrange=</code> and the rest was worked out. Each should stand as it was asked to, and the whole should still
read as a circuit. The sources are in <code>figures/partial.py</code>.</p>
<div class="grid">{_tiles("partial", made["partial"], partial.captions())}</div>

<h2>Mutual inductance</h2>
<p class="note">A <code>K</code> row couples two coils and draws the mark
between them; <code>Coupling</code> adds the polarity dots. Both coils' bumps
should face each other, and every label should stand clear of the marks. The last
two are worked out from their netlists alone. The sources are in
<code>figures/coupling.py</code>.</p>
<div class="grid">{_tiles("coupling", made["coupling"], coupling.captions())}</div>

<h2>Components of your own</h2>
<p class="note">Types drawn in SVG files, in <code>examples/parts/</code>, or given
in code, and used like the built-in ones. A wire should meet each with no gap and nothing
showing inside it, and its lines should match the symbols beside it. The sources
are in <code>figures/parts.py</code>.</p>
<div class="grid">{_tiles("parts", made["parts"], parts.captions())}</div>

<h2>Coordinates</h2>
<p class="note">Two ways to read a figure's coordinates.
<code>figure.sketch()</code> is the layout view: components as boxes, with every
pin, wire and net named. <code>figure.svg(grid=True)</code> is the finished
figure with only a numbered grid behind it.</p>
<div class="grid">{_tiles("layouts", made["layouts"])}</div>

<h2>Book figures</h2>
<p class="note">The reference book's circuits, redrawn from
<code>figures/book.py</code>: the features above working together in real
circuits, and the figures the art was measured against. <code>book-N</code> is
the book's figure N; what a figure leaves out is noted under it. Not drawn at
all: {skipped}. Every one is also a unit test (<code>tests/test_book.py</code>):
it must agree with its netlist and no label may land on anything.</p>
<div class="grid">{_tiles("book", made["book"], book_notes)}</div>

<h2>Topologies &mdash; placed automatically</h2>
<p class="note">Each of these is a netlist and nothing else: the geometry is
worked out. Chains, bundles, ladders, bridges, grids, a high-degree hub, a
tree, a circuit that is not 2-connected, and seeded random planar circuits.</p>
<div class="grid">{_tiles("topologies", made["topologies"])}</div>

<h2>Octilinear &mdash; placed by hand</h2>
<p class="note">Automatic placement never produces a diagonal; these are all
hand-placed. A diagonal edge spans one grid cell in each axis &mdash; the
orthogonal grid times &radic;2 &mdash; and the component itself is the same
size. Compare the last two: the same loop, square and turned.</p>
<div class="grid">{_tiles("octilinear", made["octilinear"])}</div>

<h2>Diagonals added to the automatic schematics</h2>
<p class="note">Each circuit above, solved as usual, with up to two components
added corner to corner across empty grid cells. The starting point is the real
automatic schematic, and nothing the solver placed moves; a cell qualifies only
when both corners are already on the drawing, belong to different nets, and the
diagonal crosses nothing. The added types cycle through every symbol, so each is
seen at 45&deg;. Each variant's schematic is saved beside it. The one exception
is the Wheatstone bridge: nothing is added to it, and it is redrawn by hand as
the diamond everybody knows, from the same netlist.</p>
{('<p class="bad">No room for a diagonal in: ' + ', '.join(without) + '</p>')
 if without else ''}
<div class="pairs">{_pairs(made["variants"])}</div>
"""


if __name__ == "__main__":
    out = ROOT / "out"
    made = build(out)
    for section, rows in made.items():
        print(f"{section:12} {len(rows):3} figures")
    problems = [(n, p) for rows in made.values() for n, _t, p in rows if p]
    print("problems:", problems or "none")
    print("open", (out / "index.html"))
