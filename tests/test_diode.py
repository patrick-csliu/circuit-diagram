"""The built-in diode, ``D``."""
import pytest

from circuit_diagram import Diagram, Part, draw_schematic
from circuit_diagram.style import (BLACK, DIODE_BAR, DIODE_HEIGHT, DIODE_LENGTH,
                                   STROKE)

NET = [('V', 'V1', ('a', '0'), None), ('D', 'D1', ('a', 'b'), 'D_1'),
       ('R', 'R1', ('b', '0'), None)]


def _parts(figure, name='D1'):
    [item] = [i for i in figure.build().items if i.name == name]
    return item, item.primitives


def test_it_points_from_its_first_node_to_its_second():
    figure = Diagram([('D', 'D1', ('a', 'b'), None)], {'D1': '(0,0)-(3,0)'})
    item, (triangle, bar, *leads) = _parts(figure)
    half = DIODE_LENGTH / 2
    assert triangle.d == (f"M {-half:g},{-DIODE_HEIGHT / 2:g} L {half:g},0 "
                          f"L {-half:g},{DIODE_HEIGHT / 2:g} Z")
    assert (triangle.fill, triangle.width) == (BLACK, 0)
    assert bar.d == f"M {half:g},{-DIODE_BAR / 2:g} L {half:g},{DIODE_BAR / 2:g}"
    assert bar.width == STROKE and len(leads) == 2
    assert (item.cx, item.cy, item.angle) == (1.5, 0, 0)


@pytest.mark.parametrize("ends", ['(3,0)-(0,0)', '(0,0)-(0,3)', '(0,0)-(3,3)'])
def test_it_is_drawn_any_way_round(ends):
    assert Diagram([('D', 'D1', ('a', 'b'), None)], {'D1': ends}).problems() == []


def test_a_rectifier_is_laid_out():
    figure = Diagram(NET)
    assert figure.problems() == []
    at = figure.placements
    assert at['D1'].start.x < at['D1'].end.x and at['V1'].start.x == 0


def test_it_can_be_replaced_and_is_saved(tmp_path):
    own = Part('D', pins={'p': (0, 5), 'n': (10, 5)}, replace=True,
               path="M 0,0 L 10,5 L 0,10 Z  M 10,0 V 10")
    assert Diagram(NET, parts=[own]).svg() != Diagram(NET).svg()
    figure = Diagram(NET)
    figure.save_schematic(tmp_path / 'd.json')
    assert draw_schematic(tmp_path / 'd.json').svg() == figure.svg()
