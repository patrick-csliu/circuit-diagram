"""Filling in the wires when every component is already placed."""

import pytest

from circuit_diagram import Diagram
from circuit_diagram.model import parse_netlist
from circuit_diagram.place import parse_placement
from circuit_diagram.validate import problems
from circuit_diagram.wires import complete
import sample_circuits


def _components_only(mod):
    circuit = parse_netlist(mod.netlist)
    bare = {k: v for k, v in mod.placement.items() if k in circuit.components}
    return circuit, bare


@pytest.mark.parametrize("name", ['jpa', 'test13', 'test30', 'jpa_lumped',
                                  'jpa_equivalent', 'jpa_two_junction'])
def test_components_without_wires_are_completed(name):
    """The case that prompted this: every component placed, the wiring left
    out. It used to be taken as authoritative and fail validation with split
    nets."""
    circuit, bare = _components_only(sample_circuits.get(name))
    placed = parse_placement(bare, circuit)
    assert problems(circuit, placed), "this placement should start incomplete"

    extra = complete(circuit, placed)
    whole = parse_placement(dict(bare) | extra, circuit)
    assert problems(circuit, whole) == []


@pytest.mark.parametrize("name", ['jpa', 'test13', 'ladder', 'test30'])
def test_a_fully_wired_placement_gets_nothing_added(name):
    """Nothing is added where nothing is missing -- which is what keeps the
    hand-placed examples byte-identical."""
    mod = sample_circuits.get(name)
    circuit = parse_netlist(mod.netlist)
    assert complete(circuit, parse_placement(mod.placement, circuit)) == {}


def test_components_are_never_moved():
    from sample_circuits import jpa
    circuit, bare = _components_only(jpa)
    d = Diagram(jpa.netlist, bare)
    for name, text in bare.items():
        start, end = d.placements[name].start, d.placements[name].end
        assert f"({start.x:g},{start.y:g})-({end.x:g},{end.y:g})" == text


def test_a_corner_is_routed_for_two_pins():
    """Two pins out of line get an L, through whichever corner is clear."""
    netlist = [('V', 'V1', ('a', 'b'), None), ('R', 'R1', ('a', 'b'), None)]
    placement = {'V1': '(0,0)-(0,3)', 'R1': '(4,1)-(4,4)'}
    circuit = parse_netlist(netlist)
    placed = parse_placement(placement, circuit)
    extra = complete(circuit, placed)
    whole = parse_placement(dict(placement) | extra, circuit)
    assert problems(circuit, whole) == []
    assert len(extra) == 4                      # two nets, an elbow each


def test_three_scattered_pins_are_joined():
    """It used to be refused, as a judgement about where the wire should run."""
    netlist = [('R', 'R1', ('a', 'b'), None), ('R', 'R2', ('a', 'c'), None),
               ('R', 'R3', ('a', 'd'), None)]
    placement = {'R1': '(0,0)-(0,3)', 'R2': '(4,1)-(4,4)', 'R3': '(8,2)-(8,5)'}
    circuit = parse_netlist(netlist)
    extra = complete(circuit, parse_placement(placement, circuit))
    whole = parse_placement(placement | extra, circuit)
    assert problems(circuit, whole) == []


def test_diagram_completes_the_wires():
    from sample_circuits import jpa
    circuit, bare = _components_only(jpa)
    d = Diagram(jpa.netlist, bare, title="wires filled in")
    assert not d.auto                           # coordinates were authoritative
    assert d.problems() == []
    assert d.svg().startswith("<svg")
    assert len(d.placements) > len(bare)        # wires were added
