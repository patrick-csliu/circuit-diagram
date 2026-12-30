# Vendored: `circuitdraw`

A **verbatim copy** of the `circuitdraw` package from `circuit-diagram-network`, a
separate project by the same author, under the same MIT license as this one. First taken 2026-09-15 and last re-synced 2026-12-30.

Nothing in this directory is edited — not for style, not to fix
a bug we hit here. A bug found here is fixed *there*, and then re-synced. That
is what keeps the diff below meaningful: if it prints nothing, this copy is the
upstream algorithm exactly, and any difference in behaviour is in our adapter.

## Sync history

- **2026-09-15** — first copy.
- **2026-09-17** — pin-aware path covers. A net pinned to the left or right may
  only sit at the end of a contracted row, and when there are side pins the
  search also offers covers made of a single path. Before this, the engine only
  ever built maximal flattenings, so a K4 with its source pinned left (the
  Wheatstone bridge, the lattice) could never be a ladder and fell back to a 4×4
  staircase. Rows are now also laid out in the direction a pinned member needs.
  Every public name used here is unchanged; the new parameters are optional.
- **2026-12-24** — `compact.py`, the compact search, and `build_compact_layout`.
  The construction builds a drawing out of rows; measured against the provably
  smallest drawing of 160 random topologies it was 29% too large. The search
  works on the model itself - a node is any connected region - starting from
  the construction's drawing, and replaces it only with a smaller one that
  passes the verifier. `visibility.py` gains `SEARCH_LEVEL`, the level's name.
  This package now calls `build_compact_layout` in place of
  `build_orthogonal_layout`.
- **2026-12-24, second** — the compact search again. `prefer` (`shape`,
  `balanced`, `compact`) says what a smaller drawing may cost, and a trim gives
  up points no component needs. Above the `fast` level the search starts from
  several of the construction's drawings, and each preference is also given
  what the stricter ones found, so a looser preference is never worse than a
  stricter one. Drawings of up to 600 points are searched (it was 150); above
  150 with the `fast` budget. `svg.py`, unused here, gains pin marks and a
  side-by-side picture.
- **2026-12-24, third** — the several starts kept to the rule one search
  already had: a result takes another's place only by meeting a pin or being
  smaller, never by being tidier at the same size, and the search from the
  best candidate comes first. Without it the twin-T was swapped for a drawing
  of the same size with a capacitor lying in the ground row.
- **2026-12-28** — `Ask` and `build_compact_layout(..., asks=[...])`: single
  components that are to stand upright or lie flat, one way round, and in an
  order. It is what draws a placement that names some of the parts. And a
  quicker "balanced" level: a quick construction, more and shorter attempts,
  and no grid tried again that another search of the same topology failed on.
  The same sizes on the 24 figures and 53 random circuits, in a fifth of the
  time.
- **2026-12-29** — `wishes.py`, and `build_compact_layout(..., wishes=[...])`:
  what each way of drawing a component is worth, in grid points, added to size
  and bends in one sum. With wishes each candidate is also tried turned left to
  right, the search looks at every number of rows, and it begins from the nodes
  laid in order above the bottom one. A loop is no longer tried on a single row.
  Without wishes nothing is drawn differently.
- **2026-12-29, second** — wishes again. Of drawings that cost the same, the one
  where components run straight on into one another more is taken, and a
  component that fits in two places goes where it does. Two starts of different
  shapes, a row less tried before a column less, and more tries on the last
  shape. The search itself is a third quicker. Without wishes nothing is drawn
  differently.
- **2026-12-30** — `wishes` may be given together with `asks`. The asks are kept
  and the wishes decide the rest; before, they were left out. With only one of
  the two nothing is drawn differently.

## Re-sync

```bash
cp ../circuit-diagram-network/circuitdraw/*.py circuit_diagram/_engine/
```

## Check it is still a faithful copy

```bash
diff -r --exclude=__pycache__ --exclude=README.md \
    circuit_diagram/_engine ../circuit-diagram-network/circuitdraw
```

## Why a copy rather than an import

An earlier version loaded the sibling project by file path. That project was
then restructured — `visibility_layout.py` and `orthogonal_layout.py` became the
`circuitdraw` package — and every automatic placement in this project broke at
once. A layout engine is not something to reach across a directory boundary for.

Every import inside these modules is relative, so the copy needs no edits at all.

## What this package is used for

`circuit_diagram/network_layout.py`, `reading.py` and `partial.py` are the only callers, and use
seven names:

| name | for |
|---|---|
| `check_planar_topology` | the planarity gate, with a Kuratowski certificate |
| `Constraints` | ground at the bottom |
| `wishes.Wish` | what each way of drawing a component is worth |
| `compact.Ask` | how a component has to stand, for a hint in `arrange=` |
| `build_compact_layout` | the drawing of lowest cost: size, bends and wishes |
| `set_search_level` | how hard to search for a tight one |
| `verify_drawing` | an independent check, used by the tests |

**`octilinear.py` is never called.** It allows 45-degree wires; this project's
art is orthogonal, and a diagonal segment is not a thing any figure here may
contain. It is copied only so that the diff above stays clean.

`svg.py` and `cases.py` are likewise unused — this package renders its own art
and generates its own test corpus.

## What it needs

`networkx`, and nothing else beyond the standard library.
