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
    figure; one left out is as each was drawn with. Nothing is written unless all
    of them can be drawn.

    Settings:

        figures: {'step1.svg': Diagram(...), 'step2.svg': Diagram(...)}
        kw: the settings of Diagram.save()
    """
    from io import BytesIO

    from .diagram import Diagram, _check_file_type, _check_folder
    from .export import FORMATS, check_dpi, suffix_of, write
    from .style import SCALE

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

    dpi = kw.pop("dpi", None)
    given = {path: {**f._output, **kw} for path, f in figures.items()}
    scales = {SCALE if g["scale"] is None else g["scale"] for g in given.values()}
    if len(scales) > 1:
        raise ValueError(
            f"the figures were drawn at different sizes, scale="
            f"{' and '.join(f'{s:g}' for s in sorted(scales))}, and a series has "
            f"one: give save_series the scale= for all of them")
    pages = [f._page(given[path]["grid"]) for path, f in figures.items()]
    sheet = (min(p[0] for p in pages), min(p[1] for p in pages),
             max(p[2] for p in pages), max(p[3] for p in pages))
    drawn = {path: f._on(sheet, **given[path]) for path, f in figures.items()}
    made = {}                               # all of them, before the first is written
    for path, figure in figures.items():
        if suffix_of(path) in FORMATS:
            made[path] = BytesIO()
            write(drawn[path], path, figure._dpi if dpi is None else dpi, made[path])
    for path, svg in drawn.items():
        if path in made:
            with open(path, "wb") as fh:
                fh.write(made[path].getvalue())
        else:
            write(svg, path)


__all__ = ["save_series"]
