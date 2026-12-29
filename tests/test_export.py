"""PDF and PNG: the figure's SVG, drawn again by matplotlib."""
import io
import re
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from circuit_diagram import (Diagram, TextStyle, ValidationError, draw,
                             save_series)
from circuit_diagram.export import DPI, write

NET = [("V", "V1", ("a", "0"), "V_s"), ("R", "R1", ("a", "b"), "R"),
       ("C", "C1", ("b", "0"), "C"), ("gport", "P1", ("b", "0"), "v_o")]
AT = {"V1": "(0,0)-(0,3)", "R1": "(0,0)-(3,0)", "C1": "(3,0)-(3,3)",
      "P1": "(5,0)-(5,3)", "W1": "(3,0)-(5,0)", "W2": "(0,3)-(5,3)"}


def _size(svg: str) -> tuple[float, float]:
    return tuple(float(v) for v in re.search(
        r'width="([\d.]+)" height="([\d.]+)"', svg).groups())


def test_a_png_is_as_large_on_the_page_as_the_svg(tmp_path):
    figure = draw(NET, AT, tmp_path / "a.png")
    for name, dpi in (("a.png", DPI), ("b.png", 150)):
        if name == "b.png":
            figure.save(tmp_path / name, dpi=dpi)
        with Image.open(tmp_path / name) as im:
            for dots, units in zip(im.size, _size(figure.svg())):
                assert 0 <= dots - units / 96 * dpi < 1
            assert im.info["dpi"][0] == pytest.approx(dpi, abs=0.1)


def test_a_pdf_is_as_large_on_the_page_as_the_svg(tmp_path):
    figure = draw(NET, AT, tmp_path / "a.pdf", title="A filter")
    data = (tmp_path / "a.pdf").read_bytes()
    assert data.startswith(b"%PDF") and b"A filter" in data
    box = re.search(rb"/MediaBox \[ 0 0 ([\d.]+) ([\d.]+) \]", data)
    for points, units in zip(box.groups(), _size(figure.svg())):
        assert float(points) == pytest.approx(units / 96 * 72, abs=0.3)


@pytest.mark.parametrize("name", ["a.svg", "a.pdf", "a.png", "a.PNG"])
def test_the_same_figure_is_the_same_file(tmp_path, name):
    draw(NET, AT, tmp_path / name)
    first = (tmp_path / name).read_bytes()
    draw(NET, AT, tmp_path / name)
    assert (tmp_path / name).read_bytes() == first


@pytest.mark.parametrize("name", ["a.svg", "a.pdf"])
def test_dpi_is_for_a_png(tmp_path, name):
    with pytest.raises(ValueError, match="dpi is for a .png"):
        draw(NET, AT, tmp_path / name, dpi=150)
    with pytest.raises(ValueError, match="dpi is for a .png"):
        save_series({tmp_path / name: Diagram(NET, AT)}, dpi=150)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("dpi", [0, -1, "300", True, float("nan")])
def test_a_dpi_that_is_not_one_is_refused(tmp_path, dpi):
    with pytest.raises(ValueError, match="dpi must be a positive number"):
        draw(NET, AT, tmp_path / "a.png", dpi=dpi)


def test_a_figure_remembers_its_dpi_for_another_png_only(tmp_path):
    figure = draw(NET, AT, tmp_path / "a.png", dpi=100)
    figure.save(tmp_path / "b.png")
    figure.save(tmp_path / "b.svg")
    assert (tmp_path / "a.png").read_bytes() == (tmp_path / "b.png").read_bytes()


def test_the_figures_of_a_series_are_of_one_size(tmp_path):
    small = {k: v for k, v in AT.items() if k not in ("P1", "W1")}
    small["W2"] = "(0,3)-(3,3)"
    save_series({tmp_path / "a.png": Diagram(NET, AT),
                 tmp_path / "b.png": Diagram(NET[:3], small)}, dpi=100)
    with Image.open(tmp_path / "a.png") as a, Image.open(tmp_path / "b.png") as b:
        assert a.size == b.size


def test_the_background_is_the_page(tmp_path):
    figure = Diagram(NET, AT)
    for background, corner in ((None, (0, 0, 0, 0)), ("#ff0000", (255, 0, 0, 255)),
                               ("rgb(0, 50%, 0)", (0, 128, 0, 255))):
        figure.save(tmp_path / "a.png", background=background)
        with Image.open(tmp_path / "a.png") as im:
            seen = im.convert("RGBA")
            for at in ((0, 0), (im.width - 1, im.height - 1)):
                got = seen.getpixel(at)
                assert got == corner or got[3] == corner[3] == 0


def test_a_wrong_drawing_writes_no_picture(tmp_path):
    wrong = {**AT, "W3": "(0,0)-(0,3)"}
    for name in ("a.png", "a.pdf"):
        with pytest.raises(ValidationError):
            draw(NET, wrong, tmp_path / name)
    assert not list(tmp_path.iterdir())
    draw(NET, wrong, tmp_path / "a.png", validate=False)


def test_the_layout_view_is_an_svg_only(tmp_path):
    with pytest.raises(ValueError, match="layout view is written as SVG only"):
        Diagram(NET, AT).sketch(tmp_path / "a.png")


def test_what_it_cannot_draw_is_an_error_and_not_a_gap(tmp_path):
    svg = Diagram(NET, AT).svg()
    for more in ('<text x="1">a</text>', '<use href="#a"/>',
                 '<g transform="skewX(3)"/>'):
        with pytest.raises(ValueError, match="cannot write"):
            write(svg.replace("</svg>", more + "</svg>"), tmp_path / "a.png")
    odd = Diagram(NET, AT, text=TextStyle(color="lab(50% 40 59)"))
    with pytest.raises(ValueError, match="cannot be written as PDF or PNG"):
        odd.save(tmp_path / "a.png")


# --- the same picture as the SVG ---------------------------------------------------

def _gallery() -> list[Path]:
    """The figures of the gallery, where it has been built."""
    out = Path(__file__).parents[1] / "out"
    return [f for f in sorted(out.rglob("*.svg"))
            if "<text" not in f.read_text(encoding="utf-8")]


def _seen(image) -> np.ndarray:
    page = Image.new("RGB", image.size, "white")
    page.paste(image, mask=image.split()[3])
    return np.asarray(page).astype(np.int16)


def _differs(svg: str) -> int:
    """How many places the PNG and an SVG renderer's picture of the figure
    differ in by more than the shading of an edge: two dots by two."""
    resvg = pytest.importorskip("resvg_py", reason="pip install -e .[dev]")
    ours = io.BytesIO()
    width, height = _size(svg)
    # Whole dots, so that both draw the same page.
    page = re.sub(r'width="[\d.]+" height="[\d.]+" viewBox="0 0 [\d.]+ [\d.]+"',
                  f'width="{int(width) + 1}" height="{int(height) + 1}" '
                  f'viewBox="0 0 {int(width) + 1} {int(height) + 1}"', svg, count=1)
    write(page, "a.png", 192, into=ours)
    theirs = resvg.svg_to_bytes(svg_string=page, zoom=2)
    a, b = (_seen(Image.open(io.BytesIO(d)).convert("RGBA"))
            for d in (ours.getvalue(), bytes(theirs)))
    assert a.shape == b.shape
    off = np.abs(a - b).max(2) > 60
    return int((off[:-1, :-1] & off[1:, :-1] & off[:-1, 1:] & off[1:, 1:]).sum())


@pytest.mark.parametrize("look", ["color", "black", "dark"])
@pytest.mark.parametrize("background", ["#ffffff", None])
def test_a_png_is_the_picture_the_svg_is(look, background):
    every = [("V", "V1", ("a", "0"), "V_s"), ("switch", "S1", ("a", "b"), "t=0"),
             ("R", "R1", ("b", "c"), r"R_1"), ("L", "L1", ("c", "d"), "L"),
             ("D", "D1", ("d", "e"), "D"), ("Cpol", "C1", ("e", "0"), "C"),
             ("i", "I1", ("e", "0"), "g v"), ("oport", "P1", ("e", "0"), "v_o")]
    assert _differs(Diagram(every, look=look).svg(background=background)) == 0


@pytest.mark.parametrize("part", range(8))
def test_every_gallery_figure_is_the_same_as_png(part):
    """New art has to be drawn by both."""
    figures = _gallery()[part::8]
    if not figures:
        pytest.skip("python figures/build.py makes the gallery")
    assert {f.name: n for f in figures
            if (n := _differs(f.read_text(encoding="utf-8")))} == {}
