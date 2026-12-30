"""Everything a reader is invited to copy: scripts, notebooks and the README."""
import json
import re
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / 'examples'


@pytest.mark.parametrize('script', sorted(EXAMPLES.glob('*.py')),
                         ids=lambda p: p.name)
def test_a_script_runs_from_any_folder(script, tmp_path):
    import os
    done = subprocess.run([sys.executable, str(script)], cwd=tmp_path,
                          env={**os.environ, 'PYTHONPATH': str(ROOT)},
                          capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stderr
    assert list(tmp_path.rglob('*.svg'))


@pytest.fixture
def notebook(monkeypatch, tmp_path):
    """Enough of a notebook for its cells to run in: ``display`` and ``SVG``."""
    display = types.ModuleType('IPython.display')
    display.display = lambda *things, **kw: None
    display.SVG = display.HTML = display.Markdown = lambda data=None, **kw: data
    fake = types.ModuleType('IPython')
    fake.display, fake.get_ipython = display, lambda: None
    fake.version_info = (9, 0)                  # matplotlib asks
    monkeypatch.setitem(sys.modules, 'IPython', fake)
    monkeypatch.setitem(sys.modules, 'IPython.display', display)
    monkeypatch.chdir(tmp_path)
    return {'__name__': '__main__', 'display': display.display}


@pytest.mark.parametrize('path', sorted(EXAMPLES.glob('*.ipynb')),
                         ids=lambda p: p.name)
def test_a_notebook_runs_and_is_tidy(path, notebook):
    data = json.loads(path.read_text(encoding='utf-8'))
    for cell in data['cells']:
        if cell['cell_type'] == 'code':
            code = ''.join(cell['source'])
            if not code.lstrip().startswith('%'):
                exec(compile(code, path.name, 'exec'), notebook)
    saved = json.dumps([c.get('outputs') for c in data['cells']])
    assert not re.search(r'[A-Z]:\\\\\\\\?Users|/home/|/Users/', saved)


def test_the_readme_runs_and_shows_what_it_draws(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    text = (ROOT / 'README.md').read_text(encoding='utf-8')
    names = {'__name__': '__main__'}
    blocks = re.findall(r'^```python\n(.*?)^```', text, re.S | re.M)
    assert blocks
    for code in blocks:
        exec(compile(code, 'README.md', 'exec'), names)
    [printed] = re.findall(r'^```text\n(.*?)^```', text, re.S | re.M)
    assert capsys.readouterr().out == printed
    # Its pictures are stored: `python figures/readme.py` draws them again.
    shown = set(re.findall(r'images/readme/([\w-]+\.svg)', text))
    stored = {p.name for p in (ROOT / 'docs/images/readme').glob('*.svg')}
    assert shown == stored == {p.name for p in tmp_path.glob('*.svg')}
