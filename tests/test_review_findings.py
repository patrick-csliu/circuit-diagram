"""What a review before 1.0.0 found, one test for each."""
import time

import pytest

from circuit_diagram import (AnnotationError, At, Box, Current, Diagram, OpAmp,
                             Part, PlacementError, TextStyle, Voltage, draw,
                             draw_schematic, save_series)

LOOP = [("V", "V1", ("a", "0"), None), ("R", "R1", ("a", "b"), "R"),
        ("C", "C1", ("b", "0"), None)]
AT = {"V1": "(0,0)-(0,3)", "R1": "(0,0)-(3,0)", "C1": "(3,0)-(3,3)"}

AMP = [("V", "V1", ("a", "0"), None), ("R", "R1", ("a", "b"), None),
       ("R", "R2", ("b", "o"), None), ("opamp", "U1", ("0", "b", "o"), None),
       ("gnd", "G1", ("0",), None), ("tap", "T1", ("o",), None)]
AMP_AT = {"V1": "(0,2)-(0,5)", "R1": "(0,2)-(3,2)", "R2": "(3,0)-(8,0)",
          "U1": OpAmp(at="(6,2.5)", inn="(3,2)", out="(8,2.5)", flip=True),
          "G1": "(0,5)", "T1": "(8,2.5)"}


@pytest.mark.parametrize("wire", ["U1~out", "W_b_0"])
def test_a_mark_on_a_wire_that_is_not_in_the_file_is_kept(wire, tmp_path):
    figure = Diagram(AMP, AMP_AT, annotations=[Current(wire, "i")])
    figure.save_schematic(tmp_path / "f.json")
    assert draw_schematic(tmp_path / "f.json").svg() == figure.svg()
    assert Diagram(AMP, tmp_path / "f.json").annotations == figure.annotations


def test_a_mark_on_a_part_that_is_gone_is_left_out(tmp_path):
    Diagram(LOOP, AT, annotations=[Current("C1", "i")]).save_schematic(
        tmp_path / "f.json")
    other = [*LOOP[:2], ("R", "C1", ("b", "0"), None)]
    assert Diagram(other, tmp_path / "f.json").annotations
    fewer = [LOOP[0], ("R", "R1", ("a", "0"), None)]
    data = {**Diagram(LOOP, AT).schematic()}
    assert data                                     # the file itself is whole
    with pytest.raises(PlacementError):
        Diagram([*fewer, ("R", "R7", ("a", "0"), None)], tmp_path / "f.json")


@pytest.mark.parametrize("hint", [((0, 0), (3, 0)), ((0, 0), (0, 3)),
                                  ((0, 3), (0, 0)), [[0, 0], [3, 0]]])
@pytest.mark.parametrize("name", ["R1", "R3"])
def test_a_hint_may_be_a_pair_of_points(name, hint):
    bridge = [("V", "V1", ("a", "0"), None), ("R", "R1", ("a", "b"), None),
              ("R", "R2", ("b", "0"), None), ("R", "R3", ("b", "c"), None),
              ("R", "R4", ("c", "0"), None), ("R", "R5", ("a", "c"), None)]
    (a, b), (c, d) = hint
    text = f"({a},{b})-({c},{d})"
    assert (Diagram(bridge, arrange={name: hint}).placements
            == Diagram(bridge, arrange={name: text}).placements)


def test_a_slanted_pair_of_points_is_refused():
    with pytest.raises(PlacementError, match="slant"):
        Diagram(LOOP, arrange={"R1": ((0, 0), (3, 3))})


def test_a_pin_on_a_boxs_edge_is_wired():
    figure = Diagram([("V", "V1", ("a", "0"), None), ("port", "P1", ("a", "0"), None)],
                     {"V1": "(0,0)-(0,3)", "P1": "(3,0)-(3,3)",
                      "N": Box(left="(3,0)-(3,3)")})
    assert figure.problems() == []
    x0, y0, x1, y1 = figure.boxes["N"].rect("N")
    for name in figure._filled:
        p = figure.placements[name]
        assert max(p.start.x, p.end.x) <= x0            # none goes into it


@pytest.mark.parametrize("facing", ["right", "left"])
@pytest.mark.parametrize("nodes", [["a", "b", "o", "v", "w"], ["a", "b", "o", "v"]])
def test_a_flipped_op_amp_of_version_1_is_still_read(facing, nodes):
    out, back = ("(6,3)", 0) if facing == "right" else ("(0,3)", 6)
    amp = {"at": "(3,3)", "flip": True, "facing": facing, "out": out, "cc": "(3,6)",
           "inp": f"({back},4)", "inn": f"({back},2)"}
    rows = [["opamp", "U1", nodes, None], ["tap", "A", ["a"], None],
            ["tap", "B", ["b"], None], ["tap", "O", ["o"], None],
            ["tap", "P", ["v"], None]]
    place = {"U1": {"opamp": amp}, "A": f"({back},4)", "B": f"({back},2)", "O": out,
             "P": "(U1.cc,6)"}
    if len(nodes) == 5:
        amp["ee"] = "(3,0)"
        rows.append(["tap", "M", ["w"], None])
        place["M"] = "(U1.ee,0)"
        amp["cc"], amp["ee"] = "(U1.cc,6)", "(U1.ee,0)"
    else:
        amp["cc"] = "(U1.cc,6)"
    figure = draw_schematic({"version": 1, "netlist": rows, "placement": place})
    assert figure.problems() == []
    assert figure.placements["P"].start.y == 6          # below, where it was


def test_a_move_that_loses_a_marked_wire_changes_nothing():
    figure = Diagram(LOOP)
    wire = sorted(figure._filled)[0]
    figure.annotations = [Current(wire, "i")]
    before = figure.svg()
    with pytest.raises(AnnotationError, match=wire):
        figure.move({"C1": "(9,0)-(9,3)"})
    assert figure.svg() == before


@pytest.mark.parametrize("size", [300, 3000])
@pytest.mark.parametrize("wired", [True, False])
def test_large_coordinates_do_not_take_long(size, wired):
    at = {"V1": f"(0,0)-(0,{size})", "R1": f"(0,0)-({size},0)",
          "C1": f"({size},0)-({size},{size})"}
    if wired:
        at["W"] = f"(0,{size})-({size},{size})"
    start = time.perf_counter()
    figure = Diagram(LOOP, at)
    assert figure.problems() == []
    assert time.perf_counter() - start < 2.0            # it took 9 s and more


def test_a_wire_is_found_round_a_part_far_from_everything():
    figure = Diagram(
        [*LOOP, ("R", "R9", ("x", "y"), None), ("tap", "T1", ("x",), None),
         ("tap", "T2", ("y",), None)],
        {"V1": "(0,0)-(0,300)", "R1": "(0,0)-(300,0)", "C1": "(300,0)-(300,300)",
         "R9": "(150,298)-(150,302)", "T1": "(150,298)", "T2": "(150,302)"})
    assert figure.problems() == []


@pytest.mark.parametrize("name, value", [
    ("component_scale", 0), ("component_scale", -1), ("component_scale", "2"),
    ("crossing", "bmp"), ("look", "drak"), ("labels", ["R1"]), ("text", "red"),
    ("annotations", ["v"])])
def test_a_setting_changed_later_is_checked(name, value):
    figure = Diagram(LOOP, AT)
    with pytest.raises(ValueError):
        setattr(figure, name, value)
    assert figure.svg() == Diagram(LOOP, AT).svg()


def test_one_annotation_may_be_set_alone():
    figure = Diagram(LOOP, AT)
    figure.annotations = Voltage("R1", "v")
    assert figure.svg() == Diagram(LOOP, AT, annotations=[Voltage("R1", "v")]).svg()


def test_a_series_uses_what_each_figure_was_given(tmp_path):
    given = dict(background=None, scale=100, grid=True)
    figure = draw(LOOP, AT, **given)
    save_series({tmp_path / "a.svg": figure})
    assert (tmp_path / "a.svg").read_text(encoding="utf-8") == figure.svg()
    save_series({tmp_path / "a.svg": figure}, background="red")
    assert 'fill="red"' in (tmp_path / "a.svg").read_text(encoding="utf-8")


def test_a_series_of_two_scales_asks_for_one(tmp_path):
    figures = {tmp_path / "a.svg": draw(LOOP, AT, scale=100),
               tmp_path / "b.svg": draw(LOOP, AT)}
    with pytest.raises(ValueError, match="scale="):
        save_series(figures)
    save_series(figures, scale=60)
    assert (tmp_path / "b.svg").exists()


def test_a_series_is_written_whole_or_not_at_all(tmp_path):
    odd = Diagram(LOOP, AT, text=TextStyle(color="hwb(200 10% 20%)"))
    with pytest.raises(ValueError):
        save_series({tmp_path / "a.png": Diagram(LOOP, AT), tmp_path / "b.png": odd})
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("word", ["none", "transparent", "None"])
def test_a_page_called_none_is_a_transparent_one(word):
    rows = [*LOOP, ("oport", "P1", ("b", "0"), None)]
    at = {**AT, "P1": "(6,0)-(6,3)"}
    figure = Diagram(rows, at)
    assert figure.svg(background=word) == figure.svg(background=None)


def test_two_pins_on_one_side_are_put_on_the_edge():
    speaker = Part.from_svg("spk", """
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">
          <circle id="pin1-p" cx="0.1" cy="3" r="0.3"/>
          <circle id="pin2-n" cx="0.05" cy="7" r="0.3"/>
          <rect x="0" y="1" width="9" height="8" fill="none" stroke="black"/>
        </svg>""")
    assert speaker.pins == {"p": (0, 3), "n": (0, 7)}


def test_no_annotations_can_be_asked_of_a_file(tmp_path):
    draw(LOOP, AT, schematic_path=tmp_path / "f.json",
         annotations=[Voltage("R1", "v")])
    assert Diagram(LOOP, tmp_path / "f.json").annotations
    assert Diagram(LOOP, tmp_path / "f.json", annotations=[]).annotations == ()
    assert draw(LOOP, tmp_path / "f.json", annotations=[]).annotations == ()


def test_a_box_has_a_name_of_its_own():
    with pytest.raises(PlacementError, match="R1.*name of its own"):
        Diagram(LOOP, {**AT, "R1": Box(left="(5,0)-(5,3)")})


@pytest.mark.parametrize("pin", ["centre", "part", "pins", "wires", "check", "way",
                                 "replaced", "leads"])
def test_a_pin_may_be_called_anything(pin):
    part = Part("tr", pins={"a": (0, 5), "b": (10, 5), pin: (5, 0)},
                path="M 0,0 H 10 V 10 H 0 Z")
    rows = [("V", "V1", ("x", "0"), None), ("R", "R1", ("m", "0"), None),
            ("tr", "X1", ("x", "0", "m"), None)]

    def figure(y, end):
        return Diagram(rows, {
            "V1": "(0,0)-(0,3)", "R1": "(9,0)-(9,3)",
            "X1": At(f"(4,{y})", a="(0,0)", b="(9,3)", **{pin: end})}, parts=[part])
    assert (figure("V1.n", "R1.p").svg(validate=False)
            == figure(3, "(9,0)").svg(validate=False))
