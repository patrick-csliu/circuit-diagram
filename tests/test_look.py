"""The look of a whole figure, and the page it is drawn on."""
import re

import pytest

from circuit_diagram import (Box, Diagram, Note, TextStyle, draw, draw_schematic,
                             load_schematic)
from circuit_diagram.look import LOOKS, PAGES, read_color
from circuit_diagram.style import BOX_GREY, TERMINAL_RADIUS

NET = [("V", "V1", ("a", "0"), "V_s"), ("R", "R1", ("a", "b"), "R"),
       ("L", "L1", ("b", "0"), "L"), ("gport", "P1", ("b", "0"), "v_o")]


def _colors(svg: str) -> set[str]:
    return set(re.findall(r'(?:fill|stroke)="([^"]*)"', svg)) - {"none"}


def test_colour_is_what_a_figure_has_unless_told():
    assert Diagram(NET).svg() == Diagram(NET, look="color").svg()
    assert Diagram(NET).look == "color"


def test_black_leaves_only_black_and_the_page():
    svg = Diagram(NET, look="black", text=TextStyle(color="navy")).svg()
    assert _colors(svg) == {"#000000", "#ffffff"}


def test_dark_is_light_on_a_dark_page():
    svg = Diagram(NET, look="dark").svg()
    page = PAGES["dark"]
    assert re.search(r'<rect [^>]*fill="([^"]*)"', svg)[1] == page
    for color in _colors(svg) - {page}:
        r, g, b, _ = read_color(color)
        assert max(r, g, b) > 0.7, color


@pytest.mark.parametrize("look", LOOKS)
def test_the_look_changes_colours_only(look):
    def shape(svg):
        return re.sub(r'(fill|stroke)="[^"]*"', "", svg)
    assert shape(Diagram(NET, look=look).svg()) == shape(Diagram(NET).svg())


@pytest.mark.parametrize("look", LOOKS)
def test_a_page_that_is_given_wins_and_fills_the_rings(look):
    svg = Diagram(NET, look=look).svg(background="#ffeecc")
    assert re.search(r'<rect [^>]*fill="([^"]*)"', svg)[1] == "#ffeecc"
    rings = re.findall(rf'<circle [^>]*r="{TERMINAL_RADIUS:g}" fill="([^"]*)"', svg)
    assert rings == ["#ffeecc", "#ffeecc"]


BESIDE = {"R1": "(0,0)-(3,0)", "V1": "(0,0)-(0,3)", "L1": "(3,0)-(3,3)",
          "P1": "(5,0)-(5,3)", "W1": "(3,0)-(5,0)", "W2": "(0,3)-(5,3)"}


def _ends(svg: str) -> list[float]:
    """Where, along the top, straight wires end on the figure's own scale."""
    out = []
    for g in re.finditer(r'<g id="W1[^"]*" transform="translate\(([-\d.]+),([-\d.]+)\) '
                         r'rotate\(([-\d.]+)\)">(.*?)</g>', svg, re.S):
        for d in re.findall(r'd="(M [^"]*)"', g[4]):
            out += [float(g[1]) + float(x) for x in re.findall(r"([-\d.]+),", d)]
    return out


def test_on_a_transparent_page_the_wire_stops_at_the_ring():
    figure = Diagram(NET, BESIDE)
    assert max(_ends(figure.svg())) == pytest.approx(5)
    clear = figure.svg(background=None)
    assert max(_ends(clear)) == pytest.approx(5 - TERMINAL_RADIUS)
    assert "paper" not in clear and "<rect" not in clear


def test_a_wire_that_runs_on_through_a_ring_is_left_out_inside_it():
    net = [("V", "V1", ("a", "0"), None), ("R", "R1", ("a", "0"), None),
           ("otap", "T1", ("a",), "a")]
    at = {"V1": "(0,0)-(0,3)", "R1": "(6,0)-(6,3)", "W1": "(0,0)-(6,0)",
          "W2": "(0,3)-(6,3)", "T1": "(3,0)"}
    ends = _ends(Diagram(net, at).svg(background=None))
    assert sorted(ends)[1:3] == pytest.approx([3 - TERMINAL_RADIUS,
                                               3 + TERMINAL_RADIUS])


@pytest.mark.parametrize("crossing", ["gap", "bump"])
def test_a_wire_with_a_crossing_stops_at_the_ring_too(crossing):
    net = [("V", "V1", ("a", "0"), None), ("otap", "T1", ("a",), None),
           ("R", "R1", ("b", "0"), None), ("R", "R2", ("b", "0"), None)]
    at = {"V1": "(0,0)-(0,3)", "W1": "(0,0)-(5,0)", "T1": "(5,0)",
          "R1": "(3,-3)-(3,3)", "R2": "(8,-3)-(8,3)", "W3": "(3,-3)-(8,-3)",
          "W4": "(0,3)-(8,3)"}
    figure = Diagram(net, {**at, "R1": "(3,-6)-(3,-3)", "W5": "(3,-3)-(3,3)",
                           "R2": "(8,-6)-(8,3)", "W3": "(3,-6)-(8,-6)"},
                     crossing=crossing)
    svg = figure.svg(background=None)
    path = re.search(r'<g id="W1"[^>]*>\s*<path d="([^"]*)"', svg)[1]
    assert path.count("L") == 2                 # it still gives way
    last = float(re.findall(r"([-\d.]+),[-\d.e]+", path)[-1])
    assert last == pytest.approx(2.5 - TERMINAL_RADIUS, abs=1e-4)


def test_what_is_read_on_a_filled_box_stays_readable():
    net = [("V", "V1", ("a", "0"), None)]
    at = {"V1": "(0,0)-(0,3)", "W1": "(0,0)-(3,0)", "W2": "(0,3)-(3,3)",
          "N": Box(left="(3,0)-(3,3)", label="N", fill=BOX_GREY)}
    for look in LOOKS:
        svg = Diagram(net, at, look=look).svg()
        inside = re.search(r'<g id="N"[^>]*>\s*<path [^>]*?fill="([^"]*)"', svg)[1]
        letter = re.search(r'<g id="label-N"[^>]*><path [^>]*?fill="([^"]*)"', svg)[1]
        light = [sum(read_color(c)[:3]) / 3 for c in (inside, letter)]
        assert abs(light[0] - light[1]) > 0.4, look


def test_the_look_is_saved_with_the_figure(tmp_path):
    path = tmp_path / "fig.json"
    figure = draw(NET, schematic_path=path, look="dark")
    assert load_schematic(path)["look"] == "dark"
    assert draw_schematic(path).svg() == figure.svg()
    assert Diagram(NET, path).look == "dark"
    assert Diagram(NET, path, look="black").look == "black"
    Diagram(NET).save_schematic(path)
    assert "look" not in load_schematic(path)


def test_the_look_of_a_made_figure_can_be_changed():
    figure = Diagram(NET)
    figure.look = "black"
    assert figure.svg() == Diagram(NET, look="black").svg()


def test_a_look_there_is_not():
    with pytest.raises(ValueError, match="'color', 'black', 'dark'"):
        Diagram(NET, look="blue")
    figure = Diagram(NET)
    with pytest.raises(ValueError, match="'color', 'black', 'dark'"):
        figure.look = "blue"
    assert figure.look == "color"


@pytest.mark.parametrize("color, seen", [
    ("RED", (1, 0, 0, 1)), ("#00f", (0, 0, 1, 1)), ("rgb(255, 0, 0)", (1, 0, 0, 1)),
    ("rgba(0 100% 0 / 50%)", (0, 1, 0, 0.5)), ("hsl(120, 100%, 50%)", (0, 1, 0, 1)),
    ("none", (0, 0, 0, 0)), ("lab(50% 40 59)", None), ("rgb(1)", None)])
def test_colours_are_read_however_they_are_written(color, seen):
    got = read_color(color)
    assert got is None if seen is None else got == pytest.approx(seen)


def test_a_note_keeps_clear_the_same_in_every_look():
    marks = [Note("R1.p", "a", side="above")]
    boxes = [[(t.x, t.y) for t in Diagram(NET, annotations=marks, look=k)
              .build().labels] for k in LOOKS]
    assert boxes[0] == boxes[1] == boxes[2]
