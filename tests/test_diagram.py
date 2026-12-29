"""The package front door: draw(), Diagram, and the exported namespace."""
import xml.etree.ElementTree as ET

import pytest

import circuit_diagram as cd
from circuit_diagram import Diagram, ValidationError, Voltage, draw
from circuit_diagram.model import parse_netlist
from circuit_diagram.place import parse_placement
from circuit_diagram.validate import Issue

NETLIST = [
    ('V', 'V1', ('a', 'b'), '12 V'),
    ('R', 'R1', ('a', 'b'), None),
]
PLACEMENT = {
    'V1': '(0,0)-(0,3)',
    'R1': '(4,0)-(4,3)',
    'W1': '(0,0)-(4,0)',
    'W2': '(0,3)-(4,3)',
}


# --- the exported namespace -------------------------------------------------

def test_every_exported_name_resolves():
    missing = [n for n in cd.__all__ if not hasattr(cd, n)]
    assert missing == []


def test_no_duplicate_exports():
    assert len(cd.__all__) == len(set(cd.__all__))


def test_the_two_parsers_no_longer_collide():
    """`parse` used to mean the netlist parser or the placement parser
    depending on which module it came from. Flat, both are unambiguous."""
    circuit = parse_netlist(NETLIST)
    placed = parse_placement(PLACEMENT, circuit)
    assert set(placed) == set(PLACEMENT)
    assert not hasattr(cd, 'parse')


# --- Diagram ---------------------------------------------------------------

def test_diagram_parses_both_layers():
    d = Diagram(NETLIST, PLACEMENT)
    assert set(d.circuit.components) == {'V1', 'R1'}
    assert set(d.placements) == set(PLACEMENT)


def test_diagram_renders_valid_svg():
    root = ET.fromstring(Diagram(NETLIST, PLACEMENT).svg())
    assert root.tag.endswith("svg")


def test_title_reaches_the_output():
    svg = Diagram(NETLIST, PLACEMENT, title="Figure 1").svg()
    assert "<title>Figure 1</title>" in svg


def test_scale_sets_the_output_size():
    small = Diagram(NETLIST, PLACEMENT).svg(scale=10)
    big = Diagram(NETLIST, PLACEMENT).svg(scale=20)
    width = lambda s: float(ET.fromstring(s).get("width"))
    assert width(big) == pytest.approx(2 * width(small))


def test_background_can_be_dropped():
    assert 'fill="#ffffff"' in Diagram(NETLIST, PLACEMENT).svg()
    assert 'fill="#ffffff"' not in Diagram(NETLIST, PLACEMENT).svg(
        background=None)


def test_validate_defaults_on_and_can_be_turned_off():
    """R1 placed end-for-end swaps its nets, which reads as a short."""
    flipped = dict(PLACEMENT, R1='(4,3)-(4,0)')
    with pytest.raises(ValidationError):
        Diagram(NETLIST, flipped).svg()
    assert Diagram(NETLIST, flipped).svg(validate=False).startswith("<svg")


def test_problems_reports_without_raising():
    flipped = dict(PLACEMENT, R1='(4,3)-(4,0)')
    found = Diagram(NETLIST, flipped).problems()
    assert found and all(isinstance(i, Issue) for i in found)
    assert Diagram(NETLIST, PLACEMENT).problems() == []


def test_build_is_cached():
    d = Diagram(NETLIST, PLACEMENT)
    assert d.build() is d.build()


def test_annotations_and_labels_reach_the_drawing():
    d = Diagram(NETLIST, PLACEMENT, labels={'R1': 'left'},
                annotations=[Voltage('R1', 'V_x', side='right')])
    drawing = d.build()
    assert drawing.overlay                      # the +/- marks
    assert any(t.name == 'R1-v' for t in drawing.labels)


# --- a netlist with no placement --------------------------------------------

def test_a_bare_netlist_is_placed_automatically():
    """This used to raise "nothing to draw". A circuit diagram generator that
    cannot place a circuit was the gap; now the geometry is worked out."""
    d = Diagram(NETLIST)
    assert set(d.circuit.nets) == {'a', 'b'}
    assert d.auto and set(d.placements) >= {'V1', 'R1'}
    assert d.svg().startswith("<svg")


def test_a_given_placement_is_still_authoritative():
    d = Diagram(NETLIST, PLACEMENT)
    assert not d.auto
    assert set(d.placements) == set(PLACEMENT)


def test_a_netlist_that_cannot_be_placed_says_why():
    """An op-amp is not an edge between two nets, so the layout cannot model
    it -- and it has no symbol either."""
    from circuit_diagram.topology import TopologyError
    with pytest.raises(TopologyError, match="U1"):
        Diagram([('opamp', 'U1', ('a', 'b', 'c'), None)])


def test_a_netlist_needing_a_crossing_says_why():
    from circuit_diagram.topology import PlanarityError
    k33 = [('R', f'R{i}', (u, v), None)
           for i, (u, v) in enumerate((u, v) for u in 'abc' for v in 'xyz')]
    with pytest.raises(PlanarityError, match="without a crossing"):
        Diagram(k33)


# --- draw() ----------------------------------------------------------------

def test_draw_writes_a_file_and_returns_the_diagram(tmp_path):
    out = tmp_path / "figure.svg"
    d = draw(NETLIST, PLACEMENT, out, title="Figure 1")
    assert isinstance(d, Diagram)
    assert out.read_text(encoding="utf-8").startswith("<svg")
    assert "<title>Figure 1</title>" in out.read_text(encoding="utf-8")


def test_draw_without_a_path_writes_nothing(tmp_path):
    d = draw(NETLIST, PLACEMENT)
    assert list(tmp_path.iterdir()) == []
    assert d.svg().startswith("<svg")


def test_save_returns_the_drawing(tmp_path):
    drawing = Diagram(NETLIST, PLACEMENT).save(tmp_path / "f.svg")
    assert drawing.items and not drawing.skipped


def test_draw_matches_the_low_level_path(tmp_path):
    """The front door is a shortcut, not a different renderer."""
    from circuit_diagram.render import to_svg
    circuit = parse_netlist(NETLIST)
    placed = parse_placement(PLACEMENT, circuit)
    assert Diagram(NETLIST, PLACEMENT, title="x").svg() == to_svg(
        circuit, placed, title="x")


def test_corner_rounding_is_not_a_parameter():
    """It is art: always on, at style.CORNER_RADIUS, and no caller sets it."""
    import inspect
    from circuit_diagram.render import to_svg
    for func in (Diagram.svg, Diagram.save, draw, to_svg):
        assert 'corner_radius' not in inspect.signature(func).parameters
    assert Diagram(NETLIST, PLACEMENT).build().corners
