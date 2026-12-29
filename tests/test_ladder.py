"""Every component type, drawn both in series and as a shunt."""

import pytest

from circuit_diagram.model import parse_netlist as parse
from circuit_diagram.layout import build
from circuit_diagram.place import parse_placement as place
from circuit_diagram.style import BLACK, NODE_RADIUS
from sample_circuits import ladder


@pytest.fixture(scope="module")
def drawing():
    circuit = parse(ladder.netlist)
    placed = place(ladder.placement, circuit)
    return circuit, build(circuit, placed)


def test_int_node_names():
    """Node numbers are natural for a ladder, so ints are accepted."""
    c = parse([('R', 'R1', (1, 0), None)])
    assert c['R1'].nodes == ('1', '0')
    assert set(c.nets) == {'1', '0'}


def test_bool_is_not_a_node_name():
    from circuit_diagram import NetlistError
    with pytest.raises(NetlistError, match="must be a string"):
        parse([('R', 'R1', (True, 0), None)])


def test_every_type_draws_in_both_orientations(drawing):
    _, d = drawing
    by = {i.name: i for i in d.items}
    for k, kind in enumerate(ladder.TYPES, start=1):
        shunt, series = by[f"{kind}_sh{k}"], by[f"{kind}_se{k}"]
        assert shunt.primitives, f"{kind} shunt drew nothing"
        assert series.primitives, f"{kind} series drew nothing"
        assert shunt.angle == pytest.approx(90)
        assert series.angle == pytest.approx(0)


def test_a_coupling_is_drawn_although_it_has_no_placement(drawing):
    """A K has no placement, so the layout loop never visits it -- it is drawn
    as a mark between the two coils it couples instead."""
    _, d = drawing
    assert d.skipped == []
    assert any(t.name == 'M1-k' for t in d.labels)


def test_junction_dots_on_both_rails(drawing):
    """One per rail per interior branch. Node 1 and the open end are not
    junctions: each carries only its own stage's shunt and series arms."""
    _, d = drawing
    assert len(d.dots) == 2 * (len(ladder.TYPES) - 1)
    ys = sorted({round(dot.cy, 6) for dot in d.dots})
    assert ys == [0, ladder.DROP]


def test_open_end_is_degree_one(drawing):
    c, _ = drawing
    last = str(len(ladder.TYPES) + 1)
    assert c.nets[last].degree == 1


def test_ground_rail_collects_every_shunt(drawing):
    c, _ = drawing
    # Ten shunts plus the ground symbol.
    assert c.nets['0'].degree == len(ladder.TYPES) + 1


# --- the JPA example -------------------------------------------------------

@pytest.fixture(scope="module")
def jpa():
    from sample_circuits import jpa as mod
    circuit = parse(mod.netlist)
    placed = place(mod.placement, circuit)
    return mod, circuit, build(circuit, placed, mod.labels)


def test_jpa_topology_matches_the_solver_netlist(jpa):
    """Three nets, and each carries what the source netlist says."""
    _, c, _ = jpa
    assert set(c.nets) == {'0', '1', '2'}
    assert {n for n, _ in c.nets['1'].connections} == {'P1', 'R1', 'C1'}
    assert {n for n, _ in c.nets['2'].connections} == {'C1', 'Lj1', 'C2'}
    assert {n for n, _ in c.nets['0'].connections} == {'P1', 'R1', 'Lj1', 'C2'}


def test_jpa_draws_everything(jpa):
    _, _, d = jpa
    assert not d.skipped
    assert len(d.labels) == 5


def test_port_is_an_open_circuit(jpa):
    """Two terminals and nothing between: no body, no leads."""
    from circuit_diagram.symbols import Circle
    _, _, d = jpa
    port = next(i for i in d.items if i.name == 'P1')
    assert len(port.primitives) == 2
    assert all(isinstance(p, Circle) for p in port.primitives)


def test_port_terminals_are_junction_dots(jpa):
    """A black port marks its terminals as test20/test21 do: filled dots."""
    _, _, d = jpa
    port = next(i for i in d.items if i.name == 'P1')
    assert all(p.fill == BLACK and p.r == NODE_RADIUS for p in port.primitives)
