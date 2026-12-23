"""Pin names as coordinates: ``U1.inn`` in place of a number."""
import sys
from pathlib import Path

import pytest

from circuit_diagram import (Box, Diagram, Mesh, Note, OpAmp, PlacementError,
                             Switch)
from circuit_diagram.schematic import load_schematic, to_schematic

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from figures import opamps                                       # noqa: E402

NET = [('V', 'V1', ('in', '0'), r'V_s'), ('R', 'R1', ('in', 'n'), r'R_1'),
       ('R', 'Rf', ('n', 'o'), r'R_f'),
       ('opamp', 'U1', ('0', 'n', 'o'), None), ('gnd', 'G1', ('0',), None)]
U1 = OpAmp(at='(9,6)', flip=True, inp='(7.5,9)', out='(12,6)')
PLACE = {'U1': U1, 'V1': '(0,U1.inn)-(0,9)', 'R1': '(0,U1.inn)-(3,U1.inn)',
         'W1': '(3,U1.inn)-U1.inn', 'W2': '(6,U1.inn)-(6,3)',
         'Rf': '(6,3)-(12,3)', 'W3': '(12,3)-(12,6)', 'W4': '(0,9)-(7.5,9)',
         'G1': '(7.5,9)-(7.5,9.8)'}


def inverting(scale=1.0, **changes):
    return Diagram(NET, PLACE | changes, component_scale=scale)


def ends(placement):
    return [(p.x, p.y) for p in placement.endpoints()]


def test_a_name_is_the_pins_x_or_y_or_the_pin_itself():
    figure = inverting()
    pin = U1.pins()['inn']
    assert ends(figure.placements['R1']) == [(0, pin.y), (3, pin.y)]
    assert ends(figure.placements['W1']) == [(3, pin.y), (pin.x, pin.y)]
    assert figure.problems() == []


def test_a_name_in_the_x_slot_is_the_x():
    place = opamps.rails(1.0).placements
    pin = place['U1'].spec.pins()['cc']
    assert ends(place['U1~cc'])[1] == (pin.x, 0)


@pytest.mark.parametrize('scale', [1.0, 1.25, 1.3, 1.5, 2.0])
def test_what_is_level_with_a_pin_stays_level_at_any_scale(scale):
    """The point of naming it: the grid shrinks and the triangle does not."""
    drawn, _, _ = inverting(scale)._drawn()
    pin = drawn['U1'].spec.pins()['inn']
    level = [y for _x, y in ends(drawn['R1']) + ends(drawn['W1'])]
    assert level == [pin.y] * 4                     # exactly, not nearly
    assert ends(drawn['W1'])[1] == (pin.x, pin.y)
    assert ends(drawn['Rf'])[1] == pytest.approx((12 / scale, 3 / scale))


@pytest.mark.parametrize('name', opamps.FIGURES)
def test_no_wire_steps_on_its_way_to_a_pin(name):
    """The figures are the check on the idea. A step is a lead that turns to
    make up a small difference in level: its second piece is that short."""
    drawn, _, _ = opamps.FIGURES[name][0]()._drawn()
    steps = {n: p.length for n, p in drawn.items()
             if '~' in n and n.endswith('1') and p.length < 0.5}
    assert steps == {}


@pytest.mark.parametrize('name', opamps.FIGURES)
def test_the_tight_figures_keep_their_labels_apart(name):
    """Drawn close together, a label must still clear every other label and
    every symbol but its own."""
    from circuit_diagram.layout import _body_box, _hits
    figure = opamps.FIGURES[name][0]()
    drawing, (placed, _, _) = figure.build(), figure._drawn()
    bodies = {n: _body_box(figure.circuit[n], p) for n, p in placed.items()
              if n in figure.circuit.components}
    labels = drawing.labels
    clashes = [(a.name, b.name) for i, a in enumerate(labels)
               for b in labels[i + 1:] if _hits(a.bounds(), b.bounds())]
    clashes += [(a.name, n) for a in labels for n, box in bodies.items()
                if n != a.name and not a.name.startswith(n)
                and _hits(a.bounds(), box)]
    wires = [(p.start, p.end) for p in placed.values() if p.virtual]
    clashes += [(a.name, 'wire') for a in labels for s, e in wires
                if _hits(a.bounds(), (min(s.x, e.x) - .03, min(s.y, e.y) - .03,
                                      max(s.x, e.x) + .03, max(s.y, e.y) + .03))]
    assert clashes == []


def test_a_lead_may_name_its_own_pin_to_run_straight():
    spec = opamps.follower().placements
    assert 'U1~inp' in spec and 'U1~inp1' not in spec


def test_a_switch_contact_can_be_named():
    net = [('switch', 'S1', ('i', 'a', 'b'), None), ('tap', 'P', ('i',), None),
           ('R', 'R1', ('a', '0'), None), ('R', 'R2', ('b', '0'), None)]
    figure = Diagram(net, {'S1': Switch(at='(3,0)', p='(0,0)'), 'P': '(0,0)',
                           'R1': 'S1.a-(9,S1.a)', 'R2': 'S1.b-(6,S1.b)',
                           'W1': '(6,S1.b)-(6,3)', 'W2': '(6,3)-(9,3)',
                           'W3': '(9,3)-(9,S1.a)'}, component_scale=1.2)
    assert figure.problems() == []
    drawn, _, _ = figure._drawn()
    contact = drawn['S1'].spec.pins()['a']
    assert ends(drawn['R1'])[0] == (contact.x, contact.y)


def test_one_part_can_be_placed_level_with_anothers_pin():
    net = [('opamp', 'U1', ('a', 'b', 'c'), None),
           ('opamp', 'U2', ('d', 'e', 'f'), None)]
    place = {'U2': OpAmp(at='(9,U1.inp)'), 'U1': OpAmp(at='(3,3)')}
    figure = Diagram(net, place)
    assert figure.placements['U2'].spec.centre().y == (
        place['U1'].pins()['inp'].y)


def test_pairs_may_name_pins_too():
    text, pairs = inverting(), inverting(R1=((0, 'U1.inn'), (3, 'U1.inn')))
    assert pairs.svg() == text.svg()


def test_annotations_and_boxes_may_name_pins():
    note = Note('x', at='(3,U1.inn)')
    mesh = Mesh((3, 'U1.inn'), 'i')
    figure = Diagram(NET, PLACE, annotations=[note, mesh], component_scale=1.5)
    drawn, (n, m), _ = figure._drawn()
    y = drawn['U1'].spec.pins()['inn'].y
    assert n.at == m.centre == pytest.approx((2, y))

    boxed = Diagram(NET, PLACE | {
        'N': Box(left='(3,U1.inn)-(3,9)', right='(6,U1.inn)-(6,9)')},
        component_scale=1.5)
    _, _, dress = boxed._drawn()
    top, bottom = dress['boxes']['N'].ports()['left']
    assert (top.x, top.y, bottom.y) == pytest.approx((2, y, 6))


def test_an_ordinary_note_still_moves_with_the_grid():
    figure = Diagram(NET, PLACE, annotations=[Note('x', at=(3, 6))],
                     component_scale=1.5)
    assert figure._drawn()[1][0].at == (2, 4)


# --- wires filled in ----------------------------------------------------------

def test_a_wire_left_out_is_filled_in_to_the_pin_and_follows_it():
    net = [('R', 'R1', ('in', 'n'), None), ('tap', 'Ti', ('in',), None),
           ('opamp', 'U1', ('p', 'n', 'o'), None)]
    place = {'U1': OpAmp(at='(9,6)', flip=True), 'Ti': '(0,U1.inn)',
             'R1': '(0,U1.inn)-(3,U1.inn)'}
    for scale in (1.0, 1.5):
        figure = Diagram(net, place, component_scale=scale)
        assert figure.problems() == []
        drawn, _, _ = figure._drawn()
        pin = drawn['U1'].spec.pins()['inn']
        wire = next(p for n, p in drawn.items() if n.startswith('W_n'))
        assert (pin.x, pin.y) in ends(wire)
        parts = load_schematic(to_schematic(figure))
        again = Diagram(parts['netlist'], parts['placement'],
                        component_scale=scale)
        assert again.svg() == figure.svg()


# --- files --------------------------------------------------------------------

@pytest.mark.parametrize('name', opamps.FIGURES)
def test_names_survive_a_schematic_file(name, tmp_path):
    from circuit_diagram import draw_schematic
    figure = opamps.FIGURES[name][0]()
    path = tmp_path / 'f.json'
    figure.save_schematic(path)
    assert 'U1.in' in path.read_text(encoding='utf-8')    # kept as written
    assert draw_schematic(path).svg() == figure.svg()


def test_the_file_holds_what_was_written():
    data = to_schematic(inverting())['placement']
    assert data['R1'] == '(0,U1.inn)-(3,U1.inn)'
    assert data['Rf'] == '(6,3)-(12,3)'


# --- refusals -----------------------------------------------------------------

@pytest.mark.parametrize('entry, says', [
    ('(0,U1.inx)-(3,U1.inx)', "no pin 'inx'; its pins are inp, inn, out"),
    ('(0,U9.inn)-(3,3)', "'U9', which is not in the placement"),
    ('(0,Rf.p)-(3,3)', "'Rf', which is not placed by one"),
    ('(0,five)-(3,U1.inn)', "cannot read the coordinate 'five'"),
    ('(0,five)-(3,3)', 'cannot read placement'),
])
def test_a_bad_name_is_refused_by_name(entry, says):
    with pytest.raises(PlacementError, match=says):
        inverting(R1=entry)


def test_a_part_placed_by_its_own_pin_is_refused():
    with pytest.raises(PlacementError, match='U1 -> U1'):
        inverting(U1=OpAmp(at='(9,U1.inn)'))
    net = [('opamp', 'U1', ('a', 'b', 'c'), None),
           ('opamp', 'U2', ('d', 'e', 'f'), None)]
    with pytest.raises(PlacementError, match='U2 -> U1 -> U2'):
        Diagram(net, {'U1': OpAmp(at='(0,U2.out)'), 'U2': OpAmp(at='(5,U1.out)')})
