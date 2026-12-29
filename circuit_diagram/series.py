"""Several figures that belong together, on sheets of one size.

Each figure is normally cropped to its own content, so two steps of the same
circuit come out as pictures of two sizes, and shown at one width the smaller
circuit looks the larger. Here every figure of a series is drawn on the smallest
sheet that holds them all, with ``(0,0)`` in the same place on each. Nothing is
stretched: what a figure does not fill stays blank.
"""
from __future__ import annotations

from collections.abc import Mapping


def save_series(figures, **kw) -> None:
    """Write each of ``figures`` to its file, all on sheets of one size.

    ``figures`` maps a file name to its :class:`~circuit_diagram.Diagram`::

        save_series({"source.svg": step1, "with-load.svg": step2})

    The keywords are :meth:`~circuit_diagram.Diagram.save`'s and go for every
    figure. Nothing is written unless all of them can be drawn.

    Settings:

        figures: {'step1.svg': Diagram(...), 'step2.svg': Diagram(...)}
        kw: the settings of Diagram.save()
    """
    from .diagram import _PLAIN, Diagram, _check_file_type, _check_folder
    from .export import check_dpi, write

    if not isinstance(figures, Mapping):
        raise TypeError("save_series takes the file names with their figures, as "
                        "{'one.svg': figure, 'two.svg': another}")
    for path, figure in figures.items():
        if not isinstance(figure, Diagram):
            raise TypeError(f"{path!r}: expected a Diagram, got "
                            f"{type(figure).__name__}")
        _check_file_type(path)
        _check_folder(path)
        check_dpi(kw.get("dpi"), path)
    if not figures:
        return

    pages = [f._page(kw.get("grid", False)) for f in figures.values()]
    sheet = (min(p[0] for p in pages), min(p[1] for p in pages),
             max(p[2] for p in pages), max(p[3] for p in pages))
    dpi = kw.pop("dpi", None)
    kw = {**_PLAIN, **kw}
    drawn = {path: f._on(sheet, **kw) for path, f in figures.items()}
    for path, svg in drawn.items():
        write(svg, path, dpi)


__all__ = ["save_series"]
