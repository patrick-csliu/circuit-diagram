"""The documentation's drawn examples: every one runs, and says little.

The site draws its pictures by running the code it shows (``docs_hooks.py``), so
these need only that module and not MkDocs.
"""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import docs_hooks                                               # noqa: E402

DOCS = ROOT / "docs"
PAGES = {p.relative_to(DOCS).with_suffix("").as_posix():
         p.read_text(encoding="utf-8") for p in DOCS.rglob("*.md")}
DRAWN = [(page, m.group(1), m.group(2)) for page, text in sorted(PAGES.items())
         for m in docs_hooks._FENCE.finditer(text)]


@pytest.mark.parametrize("page", [p for p, t in PAGES.items()
                                  if docs_hooks._FENCE.search(t)])
def test_every_example_on_a_page_draws(page):
    found = docs_hooks.examples(page, PAGES[page])
    assert found and all(e.svg.startswith("<svg") for e in found)


def test_no_page_loses_a_picture_to_a_mistyped_fence():
    for page, text in PAGES.items():
        fences = re.findall(r"^```python (\w+)", text, re.M)
        assert set(fences) <= {"draw", "row", "base", "compare", "step"}, page
        assert len(fences) == len(docs_hooks._FENCE.findall(text)), page


def test_the_gallery_shows_every_gallery_page():
    pages = {p.split("/")[1] for p in PAGES if p.startswith("gallery/")}
    assert pages == set(docs_hooks.GALLERY) | {"index", "components"}


def test_every_one_line_component_is_shown():
    from circuit_diagram.components import PLACE_ONLY, TYPES
    shown = {eval(code)[0] for _page, kind, code in DRAWN if kind == "row"}
    elsewhere = {"opamp", "K", "T"}                  # more than one line to place
    assert shown == set(TYPES) - PLACE_ONLY - elsewhere


def test_gallery_examples_stay_short_enough_to_read():
    for page, kind, code in DRAWN:
        lines = code.strip().split("\n")
        assert len(lines) <= 35, (page, lines[0])
        assert max(map(len, lines)) <= 80, page
        if kind in ("draw", "base"):                      # complete: paste it and run it
            assert lines[0].startswith("from circuit_diagram import"), page


@pytest.mark.parametrize("page", [p for p, t in PAGES.items()
                                  if "```python compare" in t])
def test_options_shown_side_by_side_look_different(page):
    for block in docs_hooks.blocks(page, PAGES[page]):
        if block.kind == "compare":
            assert len(block.figures) > 1, block.code
            assert len({e.svg for e in block.figures}) == len(block.figures), \
                block.code


def test_an_option_replaces_or_adds_to_the_base_circuit():
    base = {"netlist": [("R", "R1", ("a", "b"), "R")],
            "placement": {"R1": "(0,0)-(3,0)"}}
    from circuit_diagram import Diagram

    def same(option, netlist, placement):
        return docs_hooks.run_option(base, option) == \
            Diagram(netlist, placement).svg()

    other = ("C", "R1", ("a", "b"), "C")
    more = ("C", "C1", ("b", "c"), "C")
    assert same(repr(other), [other], base["placement"])
    assert same(f"{more}, {{'C1': '(3,0)-(6,0)'}}", [*base["netlist"], more],
                {**base["placement"], "C1": "(3,0)-(6,0)"})
    assert same("placement={'R1': '(0,0)-(0,3)'}", base["netlist"],
                {"R1": "(0,0)-(0,3)"})


def test_steps_share_one_session_and_show_what_they_print():
    text = ("```python step\nx = 2\n```\n\n```python step\nprint(x + 1)\n```\n")
    first, second = docs_hooks.blocks("page", text)
    assert (first.printed, second.printed) == ("", "3\n")


def test_the_site_lists_every_page():
    config = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    listed = set(re.findall(r"([\w/-]+)\.md", config.split("\nnav:")[1]))
    assert listed == set(PAGES)


def test_every_concept_figure_is_drawn_and_used():
    asked = {name for text in PAGES.values()
             for name in docs_hooks._CONCEPT.findall(text)}
    drawn = docs_hooks.concepts()
    assert asked == set(drawn)
    assert all(svg.startswith("<svg") for svg in drawn.values())
    assert all(docs_hooks.concept_says(name) for name in drawn)


def test_the_guide_does_not_talk_about_the_engine():
    guide = ("netlist", "components", "layout", "placement", "annotations",
             "settings", "schematic", "troubleshooting", "parts", "tutorial")
    for page in guide:
        for word in ("engine", "planar", "embedding", "_layout.py", "autoplace"):
            assert word not in PAGES[page].lower(), (page, word)


def test_old_addresses_lead_somewhere(tmp_path):
    docs_hooks.on_post_build({"site_dir": str(tmp_path)})
    for old, new in docs_hooks.MOVED.items():
        assert old not in PAGES and new in PAGES
        assert f"../{new}/" in (tmp_path / old / "index.html").read_text(
            encoding="utf-8")
