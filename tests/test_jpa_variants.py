"""The JPA modelled three ways: jpa_lumped, jpa_equivalent and
jpa_two_junction, from sample_circuits."""

import pytest

from circuit_diagram.model import parse_netlist as parse
from circuit_diagram.layout import build
from circuit_diagram.place import parse_placement as place
import sample_circuits


def test_lumped_tank_is_one_net():
    """Lj and Csig are drawn as two stems but share the tank node."""
    from sample_circuits import jpa_lumped as m
    c = parse(m.netlist)
    assert {n for n, _ in c.nets['2'].connections} == {'Cc', 'Lj', 'Csig'}
    assert {n for n, _ in c.nets['1'].connections} == {'P1', 'Z0', 'Cc'}


def test_lumped_renders_clean():
    """5 real components + 3 placement-only wires (W1, W_in, Wgnd) = one item
    per placement."""
    from sample_circuits import jpa_lumped as m
    c = parse(m.netlist)
    d = build(c, place(m.placement, c))
    assert not d.skipped
    assert len(d.items) == len(m.placement)
    assert any(i.name == 'Lj' for i in d.items)


def test_equivalent_is_a_single_node():
    """P1, Rext, Lj and Csig all shunt the same net -- the point of 'Equivalent'."""
    from sample_circuits import jpa_equivalent as m
    c = parse(m.netlist)
    assert {n for n, _ in c.nets['1'].connections} == {
        'P1', 'Rext', 'Lj', 'Csig'}


def test_equivalent_renders_clean():
    from sample_circuits import jpa_equivalent as m
    c = parse(m.netlist)
    d = build(c, place(m.placement, c))
    assert not d.skipped
    assert len(d.labels) == 4  # every component, including the port's 'P'


@pytest.mark.parametrize("modname", ['jpa_lumped', 'jpa_equivalent'])
def test_josephson_inductance_is_xbox(modname):
    """L_J is nonlinear, so it stays xbox -- not a plain coil -- in both."""
    mod = sample_circuits.get(modname)
    lj = next(row for row in mod.netlist if row[1] == 'Lj')
    assert lj[0] == 'xbox'


# --- jpa_two_junction.py ----------------------------------------------------

def test_two_junction_topology_matches_the_source_netlist():
    from sample_circuits import jpa_two_junction as m
    c = parse(m.netlist)
    assert set(c.nets) == {'0', '1', '2', '3'}
    assert {n for n, _ in c.nets['2'].connections} == {'C1', 'Lj1', 'C2', 'L1'}
    assert {n for n, _ in c.nets['3'].connections} == {'L1', 'Lj2'}
    assert {n for n, _ in c.nets['1'].connections} == {'P1', 'R1', 'C1'}


def test_two_junction_renders_clean():
    from sample_circuits import jpa_two_junction as m
    c = parse(m.netlist)
    d = build(c, place(m.placement, c))
    assert not d.skipped
    assert len(d.labels) == 7  # every component, including the port's 'P'


def test_both_junctions_are_xbox_the_coupling_inductor_is_not():
    """Lj1 and Lj2 are nonlinear junctions; L1 is an ordinary linear coil."""
    from sample_circuits import jpa_two_junction as m
    types = {row[1]: row[0] for row in m.netlist}
    assert types['Lj1'] == types['Lj2'] == 'xbox'
    assert types['L1'] == 'L'
