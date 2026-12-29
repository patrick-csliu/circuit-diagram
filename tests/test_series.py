"""``save_series``: figures that belong together, on sheets of one size."""
import re

import pytest

from circuit_diagram import Diagram, ValidationError, save_series

V, R = ('V', 'V1', ('a', '0'), 'V_s'), ('R', 'R1', ('a', '0'), 'R_1')
ONE = Diagram([V, R], {'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)'})
TWO = Diagram([V, R, ('C', 'C1', ('a', '0'), 'C_1')],
              {'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)', 'C1': '(6,0)-(6,3)'},
              labels={'V1': 'left'})


def _size(svg):
    return re.search(r'viewBox="0 0 (\S+) (\S+)"', svg).groups()


def _origin(svg):
    return re.search(r'translate\(([-\d.]+),([-\d.]+)\)', svg).groups()


def _save(folder, figures, **kw):
    save_series({folder / name: f for name, f in figures.items()}, **kw)
    return [(folder / name).read_text(encoding='utf-8') for name in figures]


def test_the_sheets_are_one_size_and_the_origin_stays(tmp_path):
    one, two = _save(tmp_path, {'one.svg': ONE, 'two.svg': TWO})
    assert _size(one) == _size(two) and _origin(one) == _origin(two)
    # As small as holds both, and the figures themselves are as they were.
    w, h = map(float, _size(one))
    sizes = [tuple(map(float, _size(f.svg()))) for f in (ONE, TWO)]
    assert w >= max(s[0] for s in sizes) and h >= max(s[1] for s in sizes)
    assert w < sum(s[0] for s in sizes)
    assert one.split('<g id=', 1)[1] == ONE.svg().split('<g id=', 1)[1]


def test_a_series_of_one_is_the_figure_itself(tmp_path):
    assert _save(tmp_path, {'one.svg': ONE}) == [ONE.svg()]
    save_series({})


def test_the_settings_go_for_every_figure(tmp_path):
    plain = _save(tmp_path, {'a.svg': ONE, 'b.svg': TWO}, background=None)
    assert not any('<rect' in svg for svg in plain)
    grids = _save(tmp_path, {'a.svg': ONE, 'b.svg': TWO}, grid=True)
    assert _size(grids[0]) == _size(grids[1]) != _size(plain[0])


def test_a_tighter_figure_keeps_the_same_origin(tmp_path):
    tight = Diagram([V, R], {'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)'},
                    component_scale=1.5)
    a, b = _save(tmp_path, {'a.svg': ONE, 'b.svg': tight})
    assert _origin(a) == _origin(b)


def test_nothing_is_written_unless_all_can_be(tmp_path):
    shorted = Diagram([V, R], {'V1': '(0,0)-(0,3)', 'R1': '(3,0)-(3,3)',
                               'W1': '(0,0)-(3,0)', 'W2': '(3,0)-(0,3)'})
    with pytest.raises(ValidationError):
        _save(tmp_path, {'a.svg': ONE, 'b.svg': shorted})
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("figures, error, says", [
    ([ONE], TypeError, 'file names'),
    ({'a.svg': 'R1'}, TypeError, 'expected a Diagram'),
    ({'a.jpg': ONE}, ValueError, 'written as .svg, .pdf or .png'),
    ({'nowhere/a.svg': ONE}, FileNotFoundError, 'no folder'),
])
def test_what_it_cannot_take_is_said(figures, error, says):
    with pytest.raises(error, match=says):
        save_series(figures)
