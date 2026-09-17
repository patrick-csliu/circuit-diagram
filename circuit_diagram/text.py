"""LaTeX labels, rendered to SVG outlines.

The book sets every label in an italic serif with real mathematical notation, so
labels are typeset rather than written as plain SVG ``<text>``: the result has
to look the same wherever it is opened, with no font dependency.

The previous project shelled out to ``mathtext.math_to_image`` and then parsed
the resulting SVG document. ``TextPath`` gives the same typesetting directly as
outlines, which avoids the parse and the ``<use>``/``<defs>`` indirection that
made the old output awkward to embed.
"""
from __future__ import annotations

from dataclasses import dataclass

import matplotlib
from matplotlib.font_manager import FontProperties
from matplotlib.path import Path as MPath
from matplotlib.textpath import TextPath

#: The book's labels are Times-like. STIX is the closest maths font shipped
#: with matplotlib; 'cm' (Computer Modern) is the other reasonable choice.
matplotlib.rcParams["mathtext.fontset"] = "stix"
matplotlib.rcParams["mathtext.default"] = "it"

_FONT = FontProperties(family="STIXGeneral")


@dataclass(frozen=True)
class Label:
    """A typeset label: outline path data plus the box it occupies."""

    d: str
    width: float
    height: float
    #: Offset from the typesetting origin to the box's top-left corner.
    x0: float
    y0: float

    @property
    def empty(self) -> bool:
        return not self.d


def _wrap(latex: str) -> str:
    """Put bare text into math mode, leaving explicit ``$...$`` alone."""
    s = latex.strip()
    if s.startswith("$") and s.endswith("$") and len(s) > 1:
        return s
    return f"${s}$"


def _to_svg_path(path: MPath) -> str:
    """Convert a matplotlib path to SVG path data, flipping to y-down."""
    out, verts, codes = [], path.vertices, path.codes
    if codes is None:
        return ""
    i = 0
    while i < len(codes):
        code = codes[i]
        if code == MPath.MOVETO:
            x, y = verts[i]
            out.append(f"M {x:.4g},{-y:.4g}")
            i += 1
        elif code == MPath.LINETO:
            x, y = verts[i]
            out.append(f"L {x:.4g},{-y:.4g}")
            i += 1
        elif code == MPath.CURVE3:
            (cx, cy), (x, y) = verts[i], verts[i + 1]
            out.append(f"Q {cx:.4g},{-cy:.4g} {x:.4g},{-y:.4g}")
            i += 2
        elif code == MPath.CURVE4:
            (c1x, c1y), (c2x, c2y), (x, y) = verts[i], verts[i + 1], verts[i + 2]
            out.append(f"C {c1x:.4g},{-c1y:.4g} {c2x:.4g},{-c2y:.4g} "
                       f"{x:.4g},{-y:.4g}")
            i += 3
        elif code == MPath.CLOSEPOLY:
            out.append("Z")
            i += 1
        else:  # pragma: no cover - matplotlib emits nothing else here
            i += 1
    return " ".join(out)


_cache: dict[tuple[str, float], Label] = {}


def typeset(latex: str | None, size: float) -> Label:
    """Typeset ``latex`` at ``size`` (the em height, in grid units)."""
    if not latex:
        return Label("", 0.0, 0.0, 0.0, 0.0)
    key = (latex, size)
    if key in _cache:
        return _cache[key]

    tp = TextPath((0, 0), _wrap(latex), size=size, prop=_FONT)
    d = _to_svg_path(tp)
    ext = tp.get_extents()
    # y is flipped, so the box's top edge is -ymax.
    label = Label(d, float(ext.width), float(ext.height),
                  float(ext.x0), float(-ext.y1))
    _cache[key] = label
    return label
