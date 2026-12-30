# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

`circuit_diagram`: a Python (3.10+) package that draws textbook-style circuit schematics from a netlist, as SVG, PDF or PNG. The netlist is authoritative; geometry (placement) is an optional separate layer referring to components by name, and the drawing is cross-checked against the netlist. The art (palette, proportions, strokes, joints, corner rounding) is fixed in code (`style.py`), never a user parameter — don't add style options (two exceptions, asked for by the owner: `crossing`, how unjoined wires that cross look, `crossings.py`; and `look`, the colours of the whole figure, `look.py`).

Full docs: `docs/architecture.md` (pipeline + module guide), `docs/development.md` (tests, gallery, engine re-sync), `docs/api.md`.

## Commands

```bash
pip install -e ".[dev]"                                  # editable install + pytest, pyflakes
python -m pytest                                         # unit tests (testpaths = tests)
python -m pytest tests/test_place.py::test_name          # single test
python -m pyflakes circuit_diagram/*.py tests figures    # lint (excludes vendored _engine)
python figures/build.py                                  # visual gallery -> out/, open out/index.html
mkdocs serve                                             # docs site (needs .[docs]); runs every ```python draw block
python figures/readme.py                                 # redraw the README's pictures after changing its code
python figures/banner.py                                 # regenerate docs/images/banner.svg after art changes
```

- Unit tests must never write into the project; drawings go to a temp dir.
- `figures/build.py` is the "circuit diagram tests": nothing asserted, each figure captioned with its `problems()`. It is deterministic (seeded), so diffing two builds shows exactly what a code change did to the drawings. After art/layout changes, build and inspect.
- `test_network_layout.py` is "rule 1": all 336 generated planar circuits must draw and pass both this package's validator and the engine's verifier, with no automatic diagonals. Corpus tests call `set_search_level("fast")`; the package default is stronger (`network_layout.SEARCH`).

## Architecture

Pipeline: `netlist -> model -> placement (given or worked out) -> validate -> layout -> render -> SVG` (`export.py` draws that SVG again as PDF or PNG). `Diagram`/`draw()` in `diagram.py` pick the placement engine from what the caller gave:

| given | engine | behaviour |
|---|---|---|
| neither | `network_layout.py` + `_engine/`, priced by `reading.py` | converts circuit to engine model (ground/port/source conventions), lays out components *and* wires |
| `arrange=`, some components | `partial.py`, `autoplace.py` + `topology.py`, or the engine with `asks` | hints, read as *relations* (orientation, which net is above, left-right order), so the parts may move |
| `placement=`, every component | `wires.py` + `routing.py` | nothing moves; missing wires are found round the parts, crossing at a price. `figure.move()` changes some parts and finds them again |

Then `place.py` (parses `"(x0,y0)-(x1,y1)"` segments / `"(x,y)"` taps; names not in the netlist are wires) → `validate.py` (`unplaced`, `overlap`, `short`, `split`, `dangling`; `Diagram` adds `no way` and `scale`) → `layout.py` (symbols rotated onto segments, corners, junction dots, labels) → `render.py` (layered: corners, all wires/leads, then all bodies, then dots/annotations/labels, so no wire covers a body).

Key conventions spanning modules:
- Netlist row is `(type, name, nodes, label)`; first node is the `+`/reference pin, and the first endpoint of a placement segment is the first pin. `y` grows downward.
- Component types live in the `components.py` registry (pins, optional trailing pins, colour, `relation`, `open_terminal`); each type has a symbol builder in `symbols.py` with a `lead_stop` that makes joints line up. The registry also holds each type's `behaviour` (how layout treats it) and measurements: other modules ask those, never `type.name`, unless the check really is about one symbol. Adding a type touches the registry, `symbols.py`, `style.py` for its measurements, and `docs/components.md`.
- Users' own types: `Part` (`part.py`, read from SVG by `part_svg.py`, measured by `outline.py`) becomes a `ComponentType` carrying itself as `art`. They live in `circuit.types`, per figure -- never add to `components.TYPES`, and pass `circuit.types` along when re-parsing a netlist. Parts that do not lie along a line (three or more pins, or two on one side) are placed by `At` (`at.py`).
- Placement-only objects (not netlist components): `Box` (`box.py`, network boxes), `OpAmp` (`opamp.py`) and `Switch` (`switch.py`, the three-pin switch) -- the last two are placed by where each pin's wire runs, and their leads are emitted as ordinary wires; `place.spec_kinds()` lists them. Any placement coordinate may name a pin of any component or wire (`R1.n`, `U1.inn`); `pinref.py` turns names into numbers before parsing, and again at each `component_scale`. Figures containing any of these must be placed in full, but for the wires.
- Labels are LaTeX typeset to SVG outlines via matplotlib (`text.py`) — no fonts in output.
- `schematic.py` saves/loads a figure (netlist + placement) as JSON; its `placement` key is the same mapping accepted in Python, and `found` names the wires that were found rather than written.
- Public names are few (`__init__.py`): what a user writes figures with. Everything else is reached from a figure or imported from its module. Each public docstring has a `Settings:` list, one line for each setting; `tests/test_public.py` holds it to the signature.
- Marks take what they are on, then the label, then options by name. The same option means the same in all of them (`tests/test_marks.py`).
- No layout makes wires cross: automatic placement refuses a non-planar circuit, naming the components. Placed by hand, wires may cross; they are not joined.

## `_engine/` is vendored — do not edit

`circuit_diagram/_engine/` is a verbatim copy of `circuitdraw` from the sibling project `../circuit-diagram-network`. Fix bugs upstream, then re-copy and record the change in `_engine/README.md` (procedure in `docs/development.md#re-syncing-the-layout-engine`). The package uses only `build_compact_layout`, `compact.Ask`, `wishes.Wish`, `check_planar_topology`, `Constraints`, `set_search_level`, `verify_drawing`, and never `octilinear.py`. `set_search_level` rebinds engine globals (process-wide).

## Other layout

- `tests/sample_circuits.py`: shared real circuits (data only) used by pipeline tests.
- `figures/book.py`: reference-book figures as data; `test_book.py` requires each agrees with its netlist and has no overlapping labels.
- `examples/`: scripts and notebooks (need `.[notebook]`), writing to `out/` where run.
- The gallery (`docs/gallery/`) shows every component, mark option and kind of own part in a real circuit; `tests/test_gallery.py` fails when a new one is missing.
- Docs are kept in step with code: when behaviour or API changes, update the matching `docs/*.md` page (and the `docs/architecture.md` module table for new modules).
