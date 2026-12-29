"""A figure written down: netlist, placement and dressing in one JSON file."""
import json

import pytest

from circuit_diagram import (Current, Diagram, Mesh, SchematicError, Voltage,
                             draw, draw_schematic, load_schematic)
from circuit_diagram.schematic import (
    SCHEMATIC_VERSION, to_schematic, write_schematic,
)

JPA = [('port', 'P1', ('1', '0'), 'P'), ('R', 'R1', ('1', '0'), 'R'),
       ('C', 'C1', ('1', '2'), 'C_c'), ('xbox', 'Lj1', ('2', '0'), 'L_j'),
       ('C', 'C2', ('2', '0'), 'C_j')]


@pytest.fixture
def figure():
    return Diagram(JPA, title="JPA", labels={'R1': 'left'},
                   annotations=[Voltage('R1', 'v_1', side='left')])


# --- the round trip ---------------------------------------------------------

def test_a_schematic_reloads_as_what_was_written(tmp_path, figure):
    path = tmp_path / "f.json"
    written = figure.save_schematic(path)
    back = load_schematic(path)
    assert back["placement"] == written["placement"]
    assert back["netlist"] == written["netlist"]
    assert back["title"] == "JPA"
    assert back["labels"] == {'R1': 'left'}
    assert back["annotations"] == (Voltage('R1', 'v_1', side='left'),)


def test_drawing_from_the_file_matches_drawing_directly(tmp_path, figure):
    """The file has to be the whole figure, not most of it -- so the two SVGs
    are compared byte for byte rather than merely both being valid."""
    path = tmp_path / "f.json"
    figure.save_schematic(path)
    assert draw_schematic(path).svg() == figure.svg()


def test_writing_it_twice_gives_the_same_bytes(tmp_path, figure):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    figure.save_schematic(a)
    draw_schematic(a).save_schematic(b)
    assert a.read_bytes() == b.read_bytes()


def test_a_netlist_row_survives_as_a_json_array(tmp_path, figure):
    """JSON has no tuples. `parse_netlist` takes the arrays back unchanged,
    which is why there is no conversion layer to get wrong."""
    path = tmp_path / "f.json"
    figure.save_schematic(path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["netlist"][0] == ["port", "P1", ["1", "0"], "P"]
    assert Diagram(raw["netlist"], raw["placement"]).problems() == []


def test_optional_pins_round_trip(tmp_path):
    """A `None` node means a suppressed optional pin, and null is the JSON for
    it -- so a three-pin switch written out comes back a three-pin switch."""
    netlist = [('switch', 'S1', ('1', '0'), None), ('R', 'R1', ('1', '0'), None)]
    placed = {'S1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)',
              'W1': '(0,0)-(3,0)', 'W2': '(0,3)-(3,3)'}
    path = tmp_path / "f.json"
    Diagram(netlist, placed).save_schematic(path)
    assert draw_schematic(path).circuit['S1'].nodes == ('1', '0')


# --- the three outputs ------------------------------------------------------

def test_draw_writes_either_output_or_both(tmp_path):
    svg, js = tmp_path / "f.svg", tmp_path / "f.json"

    draw(JPA, path=svg)
    assert svg.exists() and not js.exists()
    svg.unlink()

    draw(JPA, schematic_path=js)
    assert js.exists() and not svg.exists()

    draw(JPA, path=svg, schematic_path=js)
    assert svg.exists() and js.exists()


def test_a_schematic_draws_its_own_placement_view(tmp_path, figure):
    """Point 7: the file also draws the debug view, not only the art."""
    path, out = tmp_path / "f.json", tmp_path / "s.svg"
    figure.save_schematic(path)
    draw_schematic(path, out, sketch=True)
    text = out.read_text(encoding="utf-8")
    assert text.startswith("<svg")
    assert "R1" in text and text != draw_schematic(path).svg()


def test_a_netlist_alone_becomes_a_file(tmp_path):
    """No placement given: it is worked out, then written down."""
    path = tmp_path / "f.json"
    Diagram(JPA).save_schematic(path)
    assert len(load_schematic(path)["placement"]) == len(JPA) + 3   # + wires


# --- a placement may be given as a file -------------------------------------

def test_placement_may_be_a_path_instead_of_a_mapping(tmp_path, figure):
    path = tmp_path / "f.json"
    figure.save_schematic(path)
    by_file = Diagram(JPA, path, title="JPA", labels={'R1': 'left'},
                      annotations=[Voltage('R1', 'v_1', side='left')])
    assert by_file.svg() == figure.svg()
    assert not by_file.auto, "a file is a placement, so nothing is solved"


def test_a_loaded_dict_works_wherever_a_path_does(tmp_path, figure):
    """So a caller can edit one in memory without touching the disk."""
    path = tmp_path / "f.json"
    figure.save_schematic(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["title"] = "edited"
    assert draw_schematic(data).title == "edited"


# --- refusals ---------------------------------------------------------------

def test_a_future_version_is_refused_by_name(tmp_path, figure):
    path = tmp_path / "f.json"
    data = to_schematic(figure)
    data["version"] = SCHEMATIC_VERSION + 1
    write_schematic(path, data)
    with pytest.raises(SchematicError, match="version"):
        load_schematic(path)


def test_a_bare_placement_is_not_a_schematic(tmp_path):
    """The mistake worth naming: these are two different things, and the file
    that is only geometry cannot draw a circuit."""
    path = tmp_path / "f.json"
    path.write_text(json.dumps({"version": 1, "placement": {"R1": "(0,0)-(0,3)"}}),
                    encoding="utf-8")
    with pytest.raises(SchematicError, match="netlist"):
        load_schematic(path)


def test_a_missing_file_says_so(tmp_path):
    with pytest.raises(SchematicError, match="no schematic at"):
        load_schematic(tmp_path / "absent.json")


def test_broken_json_says_so(tmp_path):
    path = tmp_path / "f.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(SchematicError, match="not valid JSON"):
        load_schematic(path)


def test_an_unknown_annotation_kind_is_refused(tmp_path, figure):
    path = tmp_path / "f.json"
    data = to_schematic(figure)
    data["annotations"] = [{"kind": "flux", "component": "R1", "label": "phi"}]
    write_schematic(path, data)
    with pytest.raises(SchematicError, match="flux"):
        load_schematic(path)


def test_a_field_the_kind_does_not_have_is_refused(tmp_path, figure):
    """A current names a segment, not a component. Say so rather than
    dropping the key on the floor."""
    path = tmp_path / "f.json"
    data = to_schematic(figure)
    data["annotations"] = [{"kind": "current", "component": "R1", "label": "i"}]
    write_schematic(path, data)
    with pytest.raises(SchematicError, match="no field"):
        load_schematic(path)


@pytest.mark.parametrize("note", [
    Voltage('R1', 'V_x', side='right'),
    Mesh((1.5, 2.0), 'I_1'),
    Mesh((1.5, 2.0), 'I_2', direction='ccw', radius=0.8),
    Current('R1', 'i'),
    Current('R1', 'i_2', spot='p', toward='p', side='left'),
    Current('W_top', 'I', spot=3),
])
def test_every_annotation_kind_survives_the_round_trip(tmp_path, figure, note):
    path = tmp_path / "f.json"
    figure.annotations = (note,)
    figure.save_schematic(path, validate=False)
    assert load_schematic(path)["annotations"] == (note,)


def test_a_default_is_not_written_into_the_file(tmp_path, figure):
    """So a default that changes later is not frozen into every old file."""
    path = tmp_path / "f.json"
    figure.annotations = (Current('R1', 'i'),)
    figure.save_schematic(path)
    row = json.loads(path.read_text(encoding="utf-8"))["annotations"][0]
    assert row == {"kind": "current", "segment": "R1", "label": "i"}


# --- it has to stay readable ------------------------------------------------

def test_one_netlist_row_per_line(tmp_path, figure):
    """A row is the unit that changes, so a diff should show one line per
    changed component rather than a dozen."""
    path = tmp_path / "f.json"
    figure.save_schematic(path)
    lines = path.read_text(encoding="utf-8").splitlines()
    rows = [ln for ln in lines if ln.strip().startswith('["')]
    assert len(rows) == len(JPA)
    assert all(ln.strip().endswith(("],", "]")) for ln in rows)


def test_what_load_schematic_returns_can_be_edited_and_drawn(tmp_path):
    """schematic.md: load, move something, draw the dict -- annotations, styles
    and boxes included."""
    from circuit_diagram import Box, TextStyle
    path = tmp_path / "f.json"
    Diagram([('V', 'V1', ('a', 'b'), 'V'), ('R', 'R1', ('c', 'd'), 'R')], {
        'V1': '(0,0)-(0,3)', 'W_t': '(0,0)-(3,0)', 'W_b': '(0,3)-(3,3)',
        'N': Box(left='(3,0)-(3,3)', right='(5,0)-(5,3)', label='N'),
        'W_t2': '(5,0)-(8,0)', 'R1': '(8,0)-(8,3)', 'W_b2': '(5,3)-(8,3)'},
        text=TextStyle(font='cm'),
        annotations=[Voltage('R1', 'v', side='left')]).save_schematic(path)
    parts = load_schematic(path)
    parts["labels"] = {'V1': 'left'}
    again = draw_schematic(parts)
    assert again.problems() == []
    assert again.text == TextStyle(font='cm')
    assert again.annotations == (Voltage('R1', 'v', side='left'),)
    assert set(again.boxes) == {'N'}
    assert load_schematic(load_schematic(path)) == load_schematic(path)
