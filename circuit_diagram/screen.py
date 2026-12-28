"""Putting a finished SVG on the screen, for :meth:`Diagram.show`.

Nothing here is needed to draw, and nothing extra is installed for it: a
notebook brings its own display, and everywhere else the web browser is one.
"""
from __future__ import annotations

import sys
import tempfile
import time
import webbrowser
from html import escape
from pathlib import Path


def show(svg: str, title: str | None = None) -> None:
    """Show ``svg`` under the notebook cell, or in the web browser."""
    if in_notebook():
        from IPython.display import SVG, display
        display(SVG(svg))
        return
    # A page rather than a bare .svg, which may open in a drawing program. The
    # browser reads the file after this returns, so it cannot be deleted here:
    # the ones from earlier calls are, once a browser has long had them.
    _clear_old()
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False,
                                     prefix="circuit-diagram-",
                                     suffix=".html") as page:
        page.write(f'<!DOCTYPE html>\n<meta charset="utf-8">\n'
                   f"<title>{escape(title or 'circuit-diagram')}</title>\n{svg}")
    if not webbrowser.open(Path(page.name).as_uri()):
        print(f"No web browser could be opened. The figure is in {page.name}")


#: How long a page is left for the browser, in seconds.
_KEEP = 3600.0


def _clear_old() -> None:
    """Delete the pages earlier calls left in the temporary folder."""
    now = time.time()
    for page in Path(tempfile.gettempdir()).glob("circuit-diagram-*.html"):
        try:
            if now - page.stat().st_mtime > _KEEP:
                page.unlink()
        except OSError:
            pass                    # someone else's, or open: leave it


def in_notebook() -> bool:
    """Is this a Jupyter kernel? A plain IPython prompt cannot show a picture."""
    ipython = sys.modules.get("IPython")        # never imported just to ask
    shell = ipython.get_ipython() if ipython else None
    return hasattr(shell, "kernel")
