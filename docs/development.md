# Development

[← documentation index](index.md)

## Installing for development

```bash
pip install -e ".[dev]"
```

An editable install, plus what the tests need. Other extras, combinable:

| extra | adds | for |
|---|---|---|
| `dev` | `pytest`, `pyflakes`, `resvg-py` | running the tests and lint; `resvg` draws SVG files, to compare our PNGs with |
| `notebook` | `jupyter`, `nbformat`, `nbclient`, `ipython` | the example notebooks |
| `docs` | `mkdocs`, `mkdocs-material` | the documentation site |

```bash
pip install -e ".[dev,notebook]"
```

The runtime dependencies — `matplotlib` for typesetting labels, `networkx` for
planarity and layout — install with the package itself.

## The two kinds of test

They are kept apart on purpose: one kind asserts, the other is looked at.

### Unit tests

```bash
python -m pytest
```

Assertions about the code. They never write into the project: anything they draw
goes to a temporary directory. Among them:

- `test_network_layout.py` — **rule 1**: 336 generated planar circuits must all
  draw, checked by this package's validator *and* the engine's own independent
  verifier, with no diagonal ever placed automatically. It also pins the
  conventions (ground at the bottom, ports and a lone source at the borders) and
  the ladder shape of a K4 with its source pinned.
- `test_layout_sizes.py` — every figure the engine lays out for the gallery,
  written down: its size in grid cells, and a fingerprint of where each part
  and wire was put. After an engine re-sync a figure that grew, shrank or was
  rearranged fails by name: look at it, then update the tables.
- `test_book.py` — every book figure (`figures/book.py`) must agree with its
  netlist, and no label in it may land on another label, an annotation's mark
  or another component's symbol.
- `tests/sample_circuits.py` holds the real circuits several tests run the whole
  pipeline over — the JPA variants, a bridge, a loop, a ladder of every type —
  as data only, one namespace each.
- `test_figures.py` — builds the whole gallery into a temporary directory and
  requires every figure to agree with its netlist.
- `test_gallery.py` — the docs gallery shows every component, every option of a
  mark and every kind of part of your own in a real circuit. Something new has to be
  put there.
- `test_export.py` — a PNG is the picture the SVG is. Where `out/` has been built it
  compares every figure in it, so new art is taught to `export.py` as well.
- `test_public.py` — few names are public, and each has a line of help for every
  setting.
- `test_marks.py`, `test_routing.py`, `test_arrange.py` — the marks as one language,
  the wires that are found, and hints.
- `test_style.py`, `test_corners.py`, `test_art.py` — the art: joints,
  corner rounding, measured proportions.
- `test_schematic.py`, `test_box_text.py`, `test_render.py` and the rest — one
  file per concern.

The corpus tests run the engine at its cheapest search level, since they ask
whether a drawing is *correct*, not how tight it is. The package itself uses a
stronger one.

Lint, excluding the vendored engine:

```bash
python -m pyflakes circuit_diagram/*.py tests figures
```

### Circuit diagram tests

```bash
python figures/build.py
```

Figures to look at, not assertions. This writes `out/`:

| path | what |
|---|---|
| `out/index.html` | **the contact sheet** — every figure on one page, each captioned with its own `problems()` |
| `out/components/` | each two-terminal type as a unit square of four, one per direction, so 0°, 90°, 180° and 270° sit in one picture |
| `out/annotations/` | the dressing: voltage marks and their spans and offset, current arrows, mesh loops, notes, labels on several lines, terminals and the grey run-out, text styles, network boxes, the switches, black rings, crossings, `component_scale` |
| `out/opamps/` | op-amp circuits placed with pin names: every wire should run straight into its pin |
| `out/coupling/` | circuits with mutual inductance |
| `out/partial/` | circuits with hints for some parts: each stands as the caption asks, and the rest reads as a circuit |
| `out/parts/` | circuits with parts of your own, most from `examples/parts/`: every wire should meet them with no gap |
| `out/layouts/` | figures seen both ways: `sketch()`, and `svg(grid=True)` |
| `out/book/` | the reference book's figures redrawn, `book-N` for figure N, each captioned with what it leaves out |
| `out/topologies/` | 24 circuits placed from their netlists alone: chains, bundles, ladders with bridges, grids, a high-degree hub, a tree, a non-2-connected circuit, and seeded random planar circuits |
| `out/octilinear/` | hand-placed diagonal figures, and a diagonal variant of each topology — its automatic schematic with components added corner to corner — saved with its `.schematic.json` |

Open `out/index.html` in a browser. Some in-editor previews show HTML without
loading the images beside it; serving the folder avoids that:

```bash
cd out && python -m http.server
```

The build is deterministic — the random circuits are seeded — so two builds
produce identical files, and a diff between builds shows exactly what a code
change did to the drawings.

The sources live in `figures/`:

| module | builds |
|---|---|
| `figures/components.py` | the component squares |
| `figures/annotations.py` | the dressing sheets |
| `figures/opamps.py` | the op-amp circuits |
| `figures/coupling.py` | the mutual-inductance circuits |
| `docs_figures.py` | the concept figures of the docs, drawn when the site is built. A page asks for one in a comment, `concept: name` |
| `figures/partial.py` | circuits with hints for some of their parts |
| `figures/parts.py` | circuits with parts drawn in SVG files |
| `figures/layouts.py` | the coordinate views |
| `figures/book.py` | the book figures, as data, and `figure(name)` to draw one |
| `figures/topologies.py` | the circuit catalogue |
| `figures/octilinear.py` | hand-placed diagonals and the diagonal variants |
| `figures/build.py` | all of it, plus the index pages |
| `figures/readme.py` | the README's pictures, from the README's own code |
| `figures/banner.py` | the README banner, `docs/images/banner.svg`: circuits of the docs gallery, named in `CIRCUITS`, packed into a mosaic of random tiles |

The banner and the README's pictures are not part of the build, since they are
committed with the README. After changing the README's code, or the art, run
`python figures/readme.py`. Regenerate the banner after an art change, or try another arrangement:

```bash
python figures/banner.py            # the default, seeded arrangement
python figures/banner.py --seed 7   # a different one
```

## Examples

The examples import the package as a user would, so install it first
(`pip install -e .`). Each writes into an `out/` folder in the directory you run
it from, which is not stored.

| example | shows |
|---|---|
| `examples/draw_example.py` | a circuit with a dependent source, a bridge and voltage marks, drawn with one call to `draw` |
| `examples/diagram_example.py` | the same circuit through `Diagram`: check it, look at the parsed nets, then write the diagram, placement diagram and schematic |
| `examples/wheatstone.ipynb` | a Wheatstone bridge from netlist only, to your own placement (including diagonals), label sides, voltage annotations, `Diagram`, schematic files, the placement diagram, and errors |
| `examples/netlist_and_components.ipynb` | the netlist row, labels, pin order, every component type, terminals, netlist errors |
| `examples/annotations.ipynb` | each annotation and each of its arguments side by side; label placement; text styles |
| `examples/placement.ipynb` | laid out, with hints, or placed; found wires and moving a part; segments, wires, diagonals, taps, network boxes, `component_scale` |
| `examples/own_parts.ipynb` | components of your own: from a shape, from a file, replacing a built-in one, a transistor |
| `examples/draw_and_diagram.ipynb` | every argument of `draw`, every attribute and method of `Diagram`, schematic files, errors |

```bash
python examples/draw_example.py
python examples/diagram_example.py
```

The notebooks need the `notebook` extra.

## Re-syncing the layout engine

`circuit_diagram/_engine/` is a **verbatim copy** of the `circuitdraw` package
from `circuit-diagram-network`, a separate project by the same author. It is never
edited here: a bug found in it is fixed there, then copied across. With that
project in the folder next to this one:

```bash
cp ../circuit-diagram-network/circuitdraw/*.py circuit_diagram/_engine/
```

Check the copy is faithful — no output means identical:

```bash
diff -r --exclude=__pycache__ --exclude=README.md \
    circuit_diagram/_engine ../circuit-diagram-network/circuitdraw
```

Then record the date and what changed in `circuit_diagram/_engine/README.md`, and
before accepting a re-sync:

1. run the unit tests, which include the 336-circuit corpus and
   `test_layout_sizes.py`, which names each gallery figure that changed;
2. build the gallery before and after, and look at every figure that changed.

The package calls only public engine names — `build_compact_layout`, `Ask`, `Wish`,
`check_planar_topology`, `Constraints`, `set_search_level`, `verify_drawing` —
so an upstream change that keeps those signatures needs no change here.

## The documentation site

```bash
pip install -e ".[docs]"
mkdocs serve          # http://127.0.0.1:8000, rebuilt as you edit
mkdocs build          # writes site/, which is not stored
```

A code block that starts with ` ```python draw ` is **run when the site is
built**, and the figure it writes is put above it. So a picture is always made by
the code under it, and an example that breaks stops the build. `docs_hooks.py`
does this; `mkdocs.yml` holds the page list.

To add a figure to the gallery, add a heading and a `draw` block to a page in
`docs/gallery/`. It appears on the gallery's front page by itself. Keep it to the
least code that draws it, and complete enough to paste and run.

To show what an option does, put a ` ```python base ` block on the page (a `draw`
block that names its `netlist` and `placement`), then a ` ```python compare `
block. **Each line** of it is drawn on the base circuit, side by side with the
others. A line holds annotations, settings of `draw`, a netlist row or a mapping
of places; a row or a place takes over the base's one of that name, or is added.
Options longer than a line are parted by blank lines.

A block that opens ` ```xml diode.svg ` is a file of that name, which the blocks on
its page can load. `<!-- sizes -->` is a picture of the built-in symbols at one
scale. Both are for `docs/parts.md`.

The tutorial is made of ` ```python step ` blocks: **one session**, run from top to
bottom, each showing the figures it writes and what it prints.

**What puts it online** (`.github/workflows/site.yml`):

- **a release**, as its last step, so the site describes what `pip install` gives;
- **`[docs]` in a commit message**, for a correction that should not wait. It counts
  in the last commit of a push to `master`, and publishes all of `master`, with
  anything not released yet:

    ```bash
    git commit -m "Fix a typo [docs]"
    ```

- **by hand**: **Actions › site › Run workflow**.

## Releasing

A version number can be used on PyPI **once**. A release can be hidden there
afterwards, not replaced, so rehearse it first.

**Once, before the first release.** PyPI has to be told that this repository may
upload. Nothing secret is stored on GitHub.

1. Make an account on [PyPI](https://pypi.org), and a separate one on
   [TestPyPI](https://test.pypi.org), with two-factor sign-in.
2. On each, under **Your account › Publishing**, add a *pending publisher* for
   GitHub:

    | field | PyPI | TestPyPI |
    |---|---|---|
    | project name | `circuit-diagram` | `circuit-diagram` |
    | owner | `patrick-csliu` | `patrick-csliu` |
    | repository | `circuit-diagram` | `circuit-diagram` |
    | workflow | `release.yml` | `release.yml` |
    | environment | `pypi` | `testpypi` |

**For each release:**

1. Set the version in `circuit_diagram/__init__.py`. Give it a date in
   `CHANGELOG.md`.
2. Commit, push, and wait for the tests to pass.
3. **Rehearse**, if you set up TestPyPI. In the **Actions** tab run the **release** workflow by hand. It
   uploads to TestPyPI. Then try it in a new environment:

    ```bash
    pip install --index-url https://test.pypi.org/simple/ --extra-index-url https://pypi.org/simple/ circuit-diagram
    ```

4. **Release.** On GitHub, **Releases › Draft a new release**. Make a tag that is
   `v` and the version, as `v1.0.0`, copy in the entry from `CHANGELOG.md`, and
   publish.

Publishing starts one chain, `.github/workflows/release.yml`. Each step waits for
the one before, and a failure stops the rest:

1. **all the tests**, unless this commit has passed them already;
2. **the build**, which stops if the tag is not the version, and is installed and
   tried;
3. **the upload to PyPI**;
4. **the documentation site**, built from the tag.

## Project layout

| path | holds |
|---|---|
| `circuit_diagram/` | the package — module guide in [architecture.md](architecture.md#the-modules) |
| `circuit_diagram/_engine/` | the vendored layout engine |
| `tests/` | unit tests, and `sample_circuits.py`, the circuits they share |
| `figures/` | the circuit diagram tests, including the book figures |
| `out/` | generated by `figures/build.py` |
| `examples/` | example scripts and notebooks |
| `docs/` | this documentation; `docs/gallery/` is the picture gallery |
| `mkdocs.yml`, `docs_hooks.py` | the documentation site |
| `pyproject.toml` | packaging and dependencies |
