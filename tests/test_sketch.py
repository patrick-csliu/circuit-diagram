"""The placement debug view."""
import xml.etree.ElementTree as ET

from circuit_diagram import Diagram, parse_netlist, parse_placement, sketch

NETLIST = [
    ('V', 'V1', ('a', 'b'), '12 V'),
    ('R', 'R1', ('a', 'b'), None),
]
GOOD = {
    'V1': '(0,0)-(0,3)', 'R1': '(4,0)-(4,3)',
    'W1': '(0,0)-(4,0)', 'W2': '(0,3)-(4,3)',
}
#: W2 missing, so net 'b' is drawn in two pieces.
BROKEN = {k: v for k, v in GOOD.items() if k != 'W2'}


def _svg(placement):
    c = parse_netlist(NETLIST)
    return sketch(c, parse_placement(placement, c))


def test_renders_valid_xml():
    assert ET.fromstring(_svg(GOOD)).tag.endswith("svg")


def test_names_every_segment():
    out = _svg(GOOD)
    for name in GOOD:
        assert f">{name}<" in out


def test_labels_the_nets_at_the_endpoints():
    out = _svg(GOOD)
    assert ">a<" in out and ">b<" in out


def test_a_broken_placement_renders_rather_than_raising():
    """The whole point: the placement worth looking at is the one that fails
    validation, so this must never validate or raise."""
    out = _svg(BROKEN)
    assert ET.fromstring(out).tag.endswith("svg")


def test_problems_are_captioned():
    c = parse_netlist(NETLIST)
    p = parse_placement(BROKEN, c)
    out = sketch(c, p)
    from circuit_diagram import problems
    found = problems(c, p)
    assert found
    for issue in found:
        assert f"[{issue.kind}]" in out


def test_loose_ends_are_ringed_and_sound_ones_are_not():
    assert _svg(GOOD).count('stroke="#d12938"') == 0
    assert _svg(BROKEN).count('stroke="#d12938"') > 0


def test_a_ground_stub_is_not_a_loose_end():
    """A gnd stub's far end terminates in the air by design -- ringing it red
    would cry wolf on a correct drawing."""
    net = NETLIST + [('gnd', 'G1', ('b',), None)]
    c = parse_netlist(net)
    p = parse_placement(dict(GOOD, G1='(2,3)-(2,3.8)'), c)
    assert sketch(c, p).count('stroke="#d12938"') == 0


def test_a_t_junction_is_not_a_loose_end():
    """A branch landing on a rail's interior connects, so it must not read as
    a loose end -- the first cut of this got that wrong."""
    net = NETLIST + [('R', 'R2', ('a', 'b'), None)]
    c = parse_netlist(net)
    p = parse_placement({
        'V1': '(0,0)-(0,3)', 'R1': '(4,0)-(4,3)', 'R2': '(2,0)-(2,3)',
        'W1': '(0,0)-(4,0)', 'W2': '(0,3)-(4,3)',
    }, c)
    assert sketch(c, p).count('stroke="#d12938"') == 0


def test_diagram_sketch_writes_a_file(tmp_path):
    out = tmp_path / "sketch.svg"
    Diagram(NETLIST, GOOD, title="x").sketch(out)
    assert out.read_text(encoding="utf-8").startswith("<svg")


def test_sketch_needs_no_placement_to_be_useful():
    """An empty placement still draws (an empty grid), rather than raising the
    way svg() does."""
    c = parse_netlist(NETLIST)
    assert sketch(c, {}).startswith("<svg")
