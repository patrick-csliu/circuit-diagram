"""Netlist parsing and validation."""
import pytest

from circuit_diagram import NetlistError
from circuit_diagram.model import parse_netlist as parse


# --- basics ----------------------------------------------------------------

def test_simple_loop():
    """test1.png: a 12 V source and a 2k resistor across two nets."""
    c = parse([
        ('V', 'V1', ('a', 'b'), '12 V'),
        ('R', 'R1', ('a', 'b'), r'2\,k\Omega'),
    ])
    assert set(c.nets) == {'a', 'b'}
    assert c.nets['a'].degree == 2
    assert c['R1'].net_of('p') == 'a'
    assert c['R1'].net_of('n') == 'b'
    assert c['R1'].label == r'2\,k\Omega'


def test_diamond_bridge():
    """test11.png: 6 resistors and a source over 5 nets."""
    c = parse([
        ('V', 'V1', ('n1', 'n4'), 'V_1'),
        ('R', 'R1', ('n2', 'n1'), 'R_1'),
        ('R', 'R2', ('n1', 'n3'), 'R_2'),
        ('R', 'R3', ('n2', 'n3'), 'R_3'),
        ('R', 'R4', ('n2', 'n5'), 'R_4'),
        ('R', 'R5', ('n3', 'n5'), 'R_5'),
        ('R', 'R6', ('n4', 'n5'), 'R_6'),
    ])
    assert len(c.components) == 7
    assert len(c.nets) == 5


# --- optional pins ---------------------------------------------------------

@pytest.mark.parametrize("nodes,expected", [
    (('p', 'm', 'o'), ('inp', 'inn', 'out')),
    (('p', 'm', 'o', 'cc'), ('inp', 'inn', 'out', 'cc')),
    (('p', 'm', 'o', 'cc', 'ee'), ('inp', 'inn', 'out', 'cc', 'ee')),
])
def test_opamp_arity(nodes, expected):
    c = parse([('opamp', 'U1', nodes, None)])
    assert c['U1'].connected_pins == expected


def test_opamp_negative_rail_only():
    """IMG_5466 grounds ee and omits cc.

    Arity alone cannot express this, because the optional pins trail; it needs
    an explicit None at the cc position.
    """
    c = parse([('opamp', 'U1', ('p', 'm', 'o', None, 'gnd'), None)])
    assert c['U1'].connected_pins == ('inp', 'inn', 'out', 'ee')
    assert set(c.nets) == {'p', 'm', 'o', 'gnd'}
    with pytest.raises(KeyError, match="not connected"):
        c['U1'].net_of('cc')


def test_switch_poles():
    assert parse([('switch', 'S1', ('a', 'b'), None)])['S1'].connected_pins == ('p', 'a')
    assert parse([('switch', 'S2', ('a', 'b', 'c'), None)])['S2'].connected_pins == (
        'p', 'a', 'b')


@pytest.mark.parametrize("row,msg", [
    (('opamp', 'U1', ('a', 'b', 'c', 'd', 'e', 'f'), None), "takes 3-5 nodes"),
    (('opamp', 'U1', (None, 'b', 'c'), None), "required and cannot be None"),
    (('R', 'R1', ('a', None), None), "required and cannot be None"),
])
def test_bad_arity(row, msg):
    with pytest.raises(NetlistError, match=msg):
        parse([row])


# --- the nodes field -------------------------------------------------------

def test_single_node_component():
    assert parse([('gnd', 'G1', ('b',), None)])['G1'].nodes == ('b',)


@pytest.mark.parametrize("nodes", ['b', 'gnd'])
def test_bare_string_nodes_rejected(nodes):
    """A string is iterable, so accepting it would split a name per character."""
    with pytest.raises(NetlistError, match="not the string"):
        parse([('gnd', 'G1', nodes, None)])


# --- coupling relations ----------------------------------------------------

def _coupled():
    return [
        ('L', 'L1', ('a', 'b'), r'j4\,\Omega'),
        ('L', 'L2', ('c', 'd'), r'j6\,\Omega'),
        ('K', 'M1', ('L1', 'L2'), 'M'),
    ]


def test_coupling_names_components_not_nets():
    c = parse(_coupled())
    assert [r.name for r in c.relations] == ['M1']
    assert len(c.placeable) == 2
    assert set(c.nets) == {'a', 'b', 'c', 'd'}


@pytest.mark.parametrize("rows,msg", [
    ([('L', 'L1', ('a', 'b'), None),
      ('K', 'M1', ('L1', 'L9'), None)], "not a component"),
    ([('L', 'L1', ('a', 'b'), None),
      ('R', 'R1', ('c', 'd'), None),
      ('K', 'M1', ('L1', 'R1'), None)], "not an inductor"),
    ([('L', 'L1', ('a', 'b'), None),
      ('K', 'M1', ('L1', 'L1'), None)], "itself"),
])
def test_bad_coupling(rows, msg):
    with pytest.raises(NetlistError, match=msg):
        parse(rows)


# --- malformed rows --------------------------------------------------------

@pytest.mark.parametrize("rows,msg", [
    ([('R', 'R1', ('a', 'b'))], "expected 4 slots"),
    ([('Z', 'Z1', ('a', 'b'), None)], "unknown component type"),
    ([('R', 'R1', ('a', 'b'), None),
      ('R', 'R1', ('b', 'c'), None)], "duplicate"),
    ([('R', 'R1', ('a', 'b'), 42)], "label must be"),
])
def test_malformed(rows, msg):
    with pytest.raises(NetlistError, match=msg):
        parse(rows)


def test_wire_is_placement_only():
    """A wire is electrically a short, so it never carries topology."""
    with pytest.raises(NetlistError, match=r"only appear in the placement"):
        parse([('wire', 'W1', ('a', 'b'), None)])


@pytest.mark.parametrize("empty", ['', ('',), ('', '')])
def test_an_empty_label_is_no_label(empty):
    circuit = parse([("R", "R1", ("a", "b"), empty)])
    assert circuit['R1'].label is None
