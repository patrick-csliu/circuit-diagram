"""Seeing a figure without saving it: in a notebook, and from a script."""
import sys
import types
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

import pytest

from circuit_diagram import Diagram, ValidationError, draw, screen

NET = [('V', 'V1', ('a', '0'), 'V_s'), ('R', 'R1', ('a', '0'), 'R')]
WRONG = {'V1': '(0,3)-(0,0)', 'R1': '(3,0)-(3,3)',          # V1 upside down
         'W1': '(0,0)-(3,0)', 'W2': '(0,3)-(3,3)'}


@pytest.fixture
def browser(monkeypatch, tmp_path):
    """The pages opened, with the temporary folder and the browser replaced."""
    opened = []

    def open_page(url):
        opened.append(Path(url2pathname(urlparse(url).path)))
        return True

    monkeypatch.setattr(screen.tempfile, 'tempdir', str(tmp_path))
    monkeypatch.setattr(screen.webbrowser, 'open', open_page)
    monkeypatch.setattr(screen, 'in_notebook', lambda: False)
    return opened


@pytest.fixture
def notebook(monkeypatch):
    """What a notebook was asked to display."""
    shown = []
    display = types.ModuleType('IPython.display')
    display.SVG, display.display = (lambda svg: svg), shown.append
    ipython = types.ModuleType('IPython')
    ipython.display = display
    ipython.get_ipython = lambda: types.SimpleNamespace(kernel=object())
    monkeypatch.setitem(sys.modules, 'IPython', ipython)
    monkeypatch.setitem(sys.modules, 'IPython.display', display)
    return shown


def test_a_notebook_draws_a_figure_as_it_was_asked_for():
    figure = draw(NET, background=None, scale=40, grid=True)
    assert figure._repr_svg_() == figure.svg(background=None, scale=40, grid=True)
    assert Diagram(NET)._repr_svg_() == Diagram(NET).svg()


def test_a_wrong_figure_is_not_shown_unless_asked_for():
    with pytest.raises(ValidationError):
        draw(NET, WRONG)._repr_svg_()
    assert draw(NET, WRONG, validate=False)._repr_svg_().startswith('<svg')


def test_drawing_without_a_path_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    draw(NET)._repr_svg_()
    assert list(tmp_path.iterdir()) == []


def test_a_script_shows_a_figure_in_the_browser(browser, tmp_path):
    figure = draw(NET, title='A < B \u03a9', background=None)
    assert figure.show() is None
    [page] = browser
    assert page.parent == tmp_path
    text = page.read_text(encoding='utf-8')
    head, _svg = text.split('<svg', 1)                  # the page's own title
    assert '<title>A &lt; B \u03a9</title>' in head
    assert '<meta charset="utf-8">' in head
    assert text.endswith(figure.svg(background=None))


def test_show_takes_settings_of_its_own(browser):
    figure = draw(NET, background=None)
    figure.show(grid=True)
    figure.show(sketch=True)
    grid, layout = (p.read_text(encoding='utf-8') for p in browser)
    assert grid.endswith(figure.svg(background=None, grid=True))
    assert layout.endswith(figure.sketch())


def test_with_no_browser_it_says_where_the_figure_is(browser, monkeypatch, capsys):
    monkeypatch.setattr(screen.webbrowser, 'open', lambda url: False)
    draw(NET).show()
    path = capsys.readouterr().out.split(' is in ')[1].strip()
    assert Path(path).is_file()


def test_show_in_a_notebook_opens_no_browser(notebook, monkeypatch):
    monkeypatch.setattr(screen.webbrowser, 'open', pytest.fail)
    figure = draw(NET)
    figure.show()
    assert notebook == [figure.svg()]


def test_an_ipython_prompt_is_not_a_notebook(notebook, monkeypatch):
    assert screen.in_notebook()
    monkeypatch.setattr(sys.modules['IPython'], 'get_ipython', lambda: object())
    assert not screen.in_notebook()
    monkeypatch.delitem(sys.modules, 'IPython')
    assert not screen.in_notebook()
