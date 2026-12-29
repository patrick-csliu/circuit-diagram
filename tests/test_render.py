"""Layout and SVG rendering."""
import xml.etree.ElementTree as ET

import pytest

from circuit_diagram.model import parse_netlist as parse
from circuit_diagram.layout import build, junction_points
from circuit_diagram.place import parse_placement as place
from circuit_diagram.render import to_svg
from circuit_diagram.validate import ValidationError


def loop():
    c = parse([
        ('V', 'V1', ('a', 'b'), '12 V'),
        ('R', 'R1', ('a', 'b'), None),
    ])
    p = place({
        'V1': '(0,0)-(0,3)',
        'R1': '(4,0)-(4,3)',
        'W1': '(0,0)-(4,0)',
        'W2': '(0,3)-(4,3)',
    }, c)
    return c, p


def test_renders_valid_xml():
    c, p = loop()
    root = ET.fromstring(to_svg(c, p))
    assert root.tag.endswith("svg")
    assert root.get("viewBox")


def test_every_component_becomes_a_group():
    """One item per placed segment, wires included. Corner rounding
    shortens a trimmed lead in place, so nothing drops out of items."""
    c, p = loop()
    drawing = build(c, p)
    assert {i.name for i in drawing.items} == {'V1', 'R1', 'W1', 'W2'}
    assert not drawing.skipped

def test_corners_are_not_junctions():
    """A plain corner has two segment ends, so it carries no dot."""
    c, p = loop()
    assert junction_points(c, p) == []
    assert build(c, p).dots == []


def test_branch_on_a_rail_is_a_junction():
    """A rail passing through a point contributes two ends, so a tee dots."""
    c = parse([
        ('R', 'R1', ('t', 'g'), None),
        ('R', 'R2', ('t', 'g'), None),
        ('R', 'R3', ('t', 'g'), None),
    ])
    p = place({
        'R1': '(0,0)-(0,3)', 'R2': '(3,0)-(3,3)', 'R3': '(6,0)-(6,3)',
        'W_top': '(0,0)-(6,0)', 'W_bot': '(0,3)-(6,3)',
    }, c)
    # Only the middle branch tees into each rail; the outer two are corners.
    assert len(junction_points(c, p)) == 2


def test_body_is_fixed_and_leads_absorb_slack():
    """A longer segment grows its leads, never its symbol."""
    c = parse([('R', 'R1', ('a', 'b'), None)])
    short = build(c, place({'R1': '(0,0)-(0,1)'}, c)).items[0]
    long = build(c, place({'R1': '(0,0)-(0,5)'}, c)).items[0]
    zig_short = short.primitives[0].d
    zig_long = long.primitives[0].d
    assert zig_short == zig_long          # identical body
    assert len(long.primitives) > 1       # and leads were added


def test_rotation_follows_the_segment():
    c = parse([('R', 'R1', ('a', 'b'), None)])
    horiz = build(c, place({'R1': '(0,0)-(3,0)'}, c)).items[0]
    vert = build(c, place({'R1': '(0,0)-(0,3)'}, c)).items[0]
    assert horiz.angle == pytest.approx(0)
    assert vert.angle == pytest.approx(90)
    assert (vert.cx, vert.cy) == pytest.approx((0, 1.5))


def test_validation_runs_by_default():
    c, p = loop()
    del p['W2']
    with pytest.raises(ValidationError):
        to_svg(c, p)
    to_svg(c, p, validate=False)  # opt out for debugging


def test_background_is_white_by_default():
    c, p = loop()
    assert 'fill="#ffffff"' in to_svg(c, p)
    assert 'fill="#ffffff"' not in to_svg(c, p, background=None)


def test_unsupported_type_is_reported_not_crashed(monkeypatch):
    """Every type has a symbol today, so one is taken away to prove that a
    type without one is reported rather than crashing the drawing."""
    from circuit_diagram import symbols

    monkeypatch.delitem(symbols.BUILDERS, 'amp')
    c = parse([
        ('amp', 'A1', ('a', 'b'), None),
        ('R', 'R1', ('a', 'b'), None),
    ])
    drawing = build(c, place({'A1': '(0,0)-(2,0)', 'R1': '(0,2)-(2,2)'}, c))
    assert drawing.skipped == ['A1 (amp)']
    assert [i.name for i in drawing.items] == ['R1']


def test_reference_figure_test13():
    """sample_circuits.test13 draws as the book's figure 13 does."""
    from sample_circuits import test13

    c = parse(test13.netlist)
    p = place(test13.placement, c)
    drawing = build(c, p)
    assert not drawing.skipped
    assert len(drawing.items) == len(test13.placement)
    # Two dots per rail and two in the middle, as in the figure.
    assert len(drawing.dots) == 6
    ET.fromstring(to_svg(c, p))


# --- paint order -------------------------------------------------------------

def test_wires_are_drawn_before_component_bodies():
    """A body must sit over every wire, including one that ends on another
    component's own ink -- which the per-item `under` sort cannot reach.
    """
    c, p = loop()
    names = [i.name for i in build(c, p).items]
    assert set(names[:2]) == {'W1', 'W2'}
    assert set(names[2:]) == {'V1', 'R1'}

def test_corner_group_precedes_the_component_groups():
    """drawing.corners holds the shortened lead stubs of corner-trimmed
    components as well as the fillet arcs, so it has to paint underneath the
    bodies those stubs belong to."""
    c, p = loop()
    svg = to_svg(c, p)
    assert '<g id="corners">' in svg
    assert svg.index('<g id="corners">') < svg.index('<g id="V1"')


def test_corner_fillets_and_trimmed_stubs_are_round_capped():
    c, p = loop()
    drawing = build(c, p)
    assert drawing.corners
    assert all(prim.linecap == "round" for prim in drawing.corners)


def _group(svg, gid):
    body = svg[svg.index(f'<g id="{gid}"'):]
    body = body[:body.index("</g>")]
    return [ln.split()[0].lstrip("<") for ln in body.splitlines()
            if ln.startswith("<path") or ln.startswith("<circle")]


def test_a_components_leads_and_body_are_separate_layers():
    """Leads go in `S1-leads`, painted in the wiring layer; the body keeps the
    plain id and comes after every piece of wiring in the figure."""
    c = parse([('switch', 'S1', ('a', 'b'), None)])
    svg = to_svg(c, place({'S1': '(0,0)-(0,3)'}, c), validate=False)
    assert _group(svg, "S1-leads") == ["path", "path"]
    assert _group(svg, "S1") == ["path", "circle", "circle"]   # blade, contacts
    assert svg.index('<g id="S1-leads"') < svg.index('<g id="S1"')


def test_no_wire_or_lead_is_painted_over_any_component_body():
    """The two-port drew a lead over a port terminal: Rs starts on P1's
    terminal and was painted after P1. Ordering only inside each component
    cannot prevent that, so every piece of wiring now precedes every body."""
    import re
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from figures.topologies import two_port
    from circuit_diagram import Diagram

    svg = Diagram(two_port()).svg()
    groups = re.findall(r'<g id="([^"]+)" transform', svg)
    wiring = [i for i, g in enumerate(groups) if g.endswith("-leads")
              or g.startswith("W_")]
    bodies = [i for i, g in enumerate(groups) if not (g.endswith("-leads")
              or g.startswith("W_"))]
    assert wiring and bodies
    assert max(wiring) < min(bodies)
    assert groups.index("P1") > groups.index("Rs-leads")


def test_no_junction_dot_covers_a_port_terminal():
    """Three segment-ends on a port's terminal make a junction, but a filled
    dot painted there would hide the hollow terminal -- the port stays on top."""
    from circuit_diagram import Diagram
    netlist = [('port', 'P1', ('1', '0'), 'P'), ('R', 'R1', ('1', '0'), None),
               ('R', 'R2', ('1', '0'), None)]
    placement = {'P1': '(0,0)-(0,3)', 'R1': '(0,0)-(3,3)',
                 'R2': '(3,0)-(3,3)', 'W1': '(0,0)-(3,0)', 'W2': '(0,3)-(3,3)'}
    figure = Diagram(netlist, placement)
    assert not figure.problems()
    dots = {(round(d.cx, 6), round(d.cy, 6)) for d in figure.build().dots}
    assert (0, 0) not in dots and (0, 3) not in dots
    assert (3, 3) in dots, "an ordinary junction still gets its dot"


def test_a_ground_under_a_port_ring_is_painted_beneath_it():
    """A ground's stub is a lead: the ring it runs into covers it, whichever
    of the two the netlist lists first."""
    c = parse([
        ('V', 'V1', ('a', '0'), None),
        ('gport', 'P1', ('a', '0'), None),
        ('gnd', 'G1', ('0',), None),
    ])
    p = place({
        'V1': '(0,0)-(0,3)', 'P1': '(3,0)-(3,3)', 'G1': '(3,3)-(3,3.8)',
        'W1': '(0,0)-(3,0)', 'W2': '(0,3)-(3,3)',
    }, c)
    ids = [g.get("id") for g in ET.fromstring(to_svg(c, p)).iter()
           if g.tag.endswith("g")]
    assert ids.index("G1-leads") < ids.index("P1")
