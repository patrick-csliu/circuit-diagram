"""The gallery builds, and every figure in it agrees with its own netlist.

`figures/` is the other kind of test -- the one you look at rather than run. It
is still worth one assertion here, because a figure that stops drawing should
fail the suite rather than wait to be noticed on the page.

Everything is built into `tmp_path`: this must never write into `out/`, which
is the point of keeping the two kinds apart.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from figures import build as builder                       # noqa: E402
from figures import components                             # noqa: E402


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("gallery")
    return out, builder.build(out)


def test_every_section_produced_figures(built):
    _out, made = built
    assert len(made["components"]) == len(components.two_terminal())
    assert len(made["topologies"]) >= 20
    assert made["octilinear"]


def test_every_circuit_agrees_with_its_netlist(built):
    """Every section, the component squares included: a square is a closed
    loop, so it is a real circuit and validated like the rest."""
    _out, made = built
    bad = [(name, [i.kind for i in problems])
           for rows in made.values()
           for name, _title, problems in rows if problems]
    assert not bad, bad


def test_no_two_figures_share_a_filename_even_case_insensitively(built):
    """`V` and `v` are different components but the same file on Windows, so
    the dependent sources overwrote the independent ones and eight cells of the
    symbol sheet were silently wrong. Any type pair differing only by case
    would do it again."""
    out, made = built
    for folder in ("components", "topologies", "octilinear"):
        names = [p.name.lower() for p in (out / folder).iterdir()]
        assert len(names) == len(set(names)), folder
    written = [name for name, _t, _p in made["components"]]
    assert len(written) == len({n.lower() for n in written})


def test_every_file_the_index_names_exists(built):
    out, _made = built
    index = (out / "index.html").read_text(encoding="utf-8")
    import re
    for ref in set(re.findall(r'(?:src|href)="([^"]+)"', index)):
        assert (out / ref).is_file(), ref


def test_the_components_sheet_covers_every_two_terminal_type(built):
    out, made = built
    names = {t for _f, t, _p in made["components"]}
    assert names == set(components.two_terminal())
    assert {"R", "V", "v", "amp", "port", "switch"} <= names
    assert "gnd" not in names, "one pin cannot close a square"
    assert "opamp" not in names and "K" not in names, (
        "neither can close a square: five pins, and a relation")
    assert (out / "components" / "index.html").is_file()


def test_a_square_uses_each_direction_once():
    """Going round a -> b -> c -> d -> a, every side points a different way:
    right, down, left, up -- 0, 90, 180 and 270 degrees."""
    import math
    figure = components.square("R")
    angles = sorted(round(math.degrees(p.angle)) % 360
                    for n, p in figure.placements.items()
                    if n in figure.circuit.components)
    assert angles == [0, 90, 180, 270]
    assert not figure.problems()


def test_every_octilinear_diagonal_is_one_grid_cell_each_way():
    """The diagonal rule: one orthogonal grid cell in x and in y, so the edge
    is the grid times sqrt(2) -- no longer, no shorter."""
    from circuit_diagram.autoplace import PITCH
    from figures import octilinear
    diagonals = 0
    for _stem, _title, netlist, placement in octilinear.catalogue():
        figure = __import__("circuit_diagram").Diagram(netlist, placement)
        for name, p in figure.placements.items():
            dx, dy = abs(p.end.x - p.start.x), abs(p.end.y - p.start.y)
            if dx and dy:
                diagonals += 1
                assert (dx, dy) == pytest.approx((PITCH, PITCH)), name
    assert diagonals, "the octilinear figures must actually contain diagonals"


def test_nothing_was_written_into_the_project(built):
    """`tests/` asserts; `figures/` draws. Keeping that line is the refactor."""
    out, _made = built
    assert ROOT not in out.parents and out != ROOT
    started = out.parent.stat().st_ctime
    fresh = [p for folder in ("figures", "circuit_diagram", "docs", "examples")
             for p in (ROOT / folder).rglob("*.svg")
             if p.stat().st_mtime > started]
    assert fresh == []


def test_the_seeded_circuits_are_the_same_every_build():
    """The one place the gallery could vary is `random_planar`, so that is what
    this pins. Rendering itself is already deterministic -- the layout engine's
    budget is a count, not a clock, and
    test_network_layout.test_the_same_netlist_always_draws_the_same_figure
    holds it to that -- so building twice and diffing the SVGs would cost half
    a minute to re-prove what is covered.
    """
    from figures import topologies
    first = [(stem, netlist) for stem, _t, netlist in topologies.catalogue()]
    second = [(stem, netlist) for stem, _t, netlist in topologies.catalogue()]
    assert first == second
    assert any(stem.startswith("random-") for stem, _n in first), \
        "the seeded circuits are what this is guarding"


# --- diagonals added to the automatic schematics ------------------------------

def test_every_orthogonal_case_gets_a_diagonal_variant(built):
    from figures import topologies
    _out, made = built
    stems = {name.replace("-diagonal.svg", "") for name, _t, _p in made["variants"]}
    assert stems == {stem for stem, _t, _n in topologies.catalogue()}


def test_a_variant_keeps_every_solver_placement_and_only_adds_diagonals():
    """The starting point is the real automatic schematic: nothing it placed
    moves, and everything added is one grid cell each way."""
    import circuit_diagram.network_layout as engine
    from circuit_diagram import Diagram
    from circuit_diagram._engine import set_search_level
    from circuit_diagram.autoplace import PITCH
    from figures import octilinear, topologies

    # Both drawings compared here are solved in this test, so the cheapest
    # search level is fine: the question is whether they agree, not how tight
    # they are.
    set_search_level("fast")
    engine._TUNED = True
    try:
        _check_variants(Diagram, PITCH, octilinear, topologies)
    finally:
        set_search_level(engine.SEARCH)


def _check_variants(Diagram, PITCH, octilinear, topologies):
    for stem, title, netlist in topologies.catalogue():
        if stem in octilinear.HAND_DRAWN:
            continue                        # redrawn, not added to
        base = Diagram(netlist, title=title).schematic()
        book, added = octilinear.with_diagonals(netlist, title)
        assert 1 <= len(added) <= octilinear.PER_CIRCUIT, stem
        for name, seg in base["placement"].items():
            assert book["placement"][name] == seg, f"{stem}: {name} moved"
        figure = Diagram(book["netlist"], book["placement"])
        for name in added:
            p = figure.placements[name]
            assert (abs(p.end.x - p.start.x), abs(p.end.y - p.start.y)) == \
                pytest.approx((PITCH, PITCH)), f"{stem}: {name}"
            comp = figure.circuit.components[name]
            assert comp.nodes[0] != comp.nodes[1], f"{stem}: {name} shorts itself"
        assert not figure.problems(), stem


def test_the_added_diagonals_cover_every_type_in_the_cycle(built):
    """So every symbol is actually seen at 45 degrees somewhere on the page."""
    import json
    out, made = built
    kinds = set()
    for name, _t, _p in made["variants"]:
        book = json.loads((out / "octilinear" /
                           name.replace(".svg", ".schematic.json")).read_text())
        kinds |= {row[0] for row in book["netlist"] if row[1].startswith("Dg")}
    from figures import octilinear
    assert kinds == set(octilinear.CYCLE)


def test_a_saved_variant_redraws_identically(built):
    """Each variant's schematic is written beside it, and is the whole figure."""
    from circuit_diagram import draw_schematic
    out, made = built
    name = made["variants"][0][0]
    svg = (out / "octilinear" / name).read_text(encoding="utf-8")
    again = draw_schematic(out / "octilinear" / name.replace(".svg", ".schematic.json"))
    assert again.svg() == svg


def test_the_wheatstone_variant_is_a_diamond_with_nothing_added(built):
    """Same netlist as the orthogonal case, drawn by hand: four diagonal arms
    one grid cell each way, the detector horizontal across the middle."""
    import json
    from circuit_diagram import Diagram
    from circuit_diagram.autoplace import PITCH
    from figures.topologies import wheatstone

    out, made = built
    book = json.loads((out / "octilinear" /
                       "wheatstone-diagonal.schematic.json").read_text())
    original = Diagram(wheatstone()).schematic()["netlist"]
    assert book["netlist"] == original, "no component added or changed"

    figure = Diagram(book["netlist"], book["placement"])
    assert not figure.problems()
    for arm in ("R1", "R2", "R3", "R4"):
        p = figure.placements[arm]
        assert (abs(p.end.x - p.start.x), abs(p.end.y - p.start.y)) ==             pytest.approx((PITCH, PITCH)), arm
    rg = figure.placements["Rg"]
    assert rg.start.y == rg.end.y, "the detector runs straight across"
