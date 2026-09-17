"""A `square` box carries its label inside it, shrunk to fit a box that never grows."""
import math

import pytest

from circuit_diagram import Diagram
from circuit_diagram.layout import box_text_size
from circuit_diagram.style import BODY_LENGTH, BOX_TEXT_PAD, LABEL_SIZE, STROKE

INNER = BODY_LENGTH - STROKE - 2 * BOX_TEXT_PAD

SEGMENTS = {0: "(0,0)-(3,0)", 90: "(0,0)-(0,3)", 45: "(0,0)-(3,3)"}


def _box(text, degrees=0):
    seg = SEGMENTS[degrees]
    a, b = seg.split("-")
    figure = Diagram([('square', 'U1', ('a', 'b'), text),
                      ('R', 'R9', ('b', 'a'), None)],
                     {'U1': seg, 'R9': f"{b}-{a}"})
    label = next(t for t in figure.build().labels if t.name == 'U1')
    return figure, figure.placements['U1'], label


@pytest.mark.parametrize("degrees", [0, 90, 45])
@pytest.mark.parametrize("text", ['K', 'PID', r'G_c(s)', r'\frac{K}{1+sT}'])
def test_the_text_sits_inside_the_box_at_any_angle(text, degrees):
    """Upright text in a box that turns with its component: the rectangle must
    fit the inner square in the square's own frame."""
    _f, p, label = _box(text, degrees)
    c, s = abs(math.cos(p.angle)), abs(math.sin(p.angle))
    assert label.bw * c + label.bh * s <= INNER + 1e-6
    assert label.bw * s + label.bh * c <= INNER + 1e-6


@pytest.mark.parametrize("degrees", [0, 90, 45])
def test_the_text_is_centred_on_the_box(degrees):
    _f, p, label = _box(r'G_c(s)', degrees)
    cx, cy = (p.start.x + p.end.x) / 2, (p.start.y + p.end.y) / 2
    assert label.bx + label.bw / 2 == pytest.approx(cx)
    assert label.by + label.bh / 2 == pytest.approx(cy)


def test_short_text_stays_at_label_size():
    """The box never grows, and the text never grows either -- it only shrinks
    when it has to."""
    assert box_text_size(0.2, 0.2, 0.0) == LABEL_SIZE


def test_long_text_shrinks_and_a_45_degree_box_shrinks_it_more():
    """A turned box offers less upright room than a level one."""
    flat = box_text_size(0.86, 0.36, 0.0)
    turned = box_text_size(0.86, 0.36, math.pi / 4)
    assert turned < flat < LABEL_SIZE


def test_a_box_label_is_not_placed_beside_it():
    """The label is the box's content, so it does not also appear outside, and
    a requested side is simply not needed."""
    figure = Diagram([('square', 'U1', ('a', 'b'), 'K'),
                      ('R', 'R9', ('b', 'a'), None)],
                     {'U1': '(0,0)-(3,0)', 'R9': '(3,0)-(0,0)'},
                     label_sides={'U1': 'above'})
    labels = [t for t in figure.build().labels if t.name == 'U1']
    assert len(labels) == 1
    p = figure.placements['U1']
    assert labels[0].by + labels[0].bh / 2 == pytest.approx(p.start.y)


def test_the_box_itself_does_not_change_size():
    """Only the text adapts. Same primitives with a label or without one."""
    def prims(label):
        figure = Diagram([('square', 'U1', ('a', 'b'), label),
                          ('R', 'R9', ('b', 'a'), None)],
                         {'U1': '(0,0)-(3,0)', 'R9': '(3,0)-(0,0)'})
        return [p.d for p in next(i for i in figure.build().items
                                  if i.name == 'U1').primitives]
    assert prims(None) == prims(r'\frac{K}{1+sT}')


def test_an_xbox_keeps_its_label_outside():
    """Its cross runs through the middle, so text there would be unreadable."""
    figure = Diagram([('xbox', 'X1', ('a', 'b'), 'L_j'),
                      ('R', 'R9', ('b', 'a'), None)],
                     {'X1': '(0,0)-(3,0)', 'R9': '(3,0)-(0,0)'})
    label = next(t for t in figure.build().labels if t.name == 'X1')
    assert label.by + label.bh < 0, "above the box, not inside it"
