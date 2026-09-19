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

from collections.abc import Sequence
from dataclasses import dataclass, fields

import matplotlib
from matplotlib.font_manager import FontProperties
from matplotlib.path import Path as MPath
from matplotlib.textpath import TextPath
from matplotlib.transforms import Affine2D

from .style import BLACK, LABEL_SIZE, LINE_HEIGHT

#: The maths fonts matplotlib ships. The book's labels are Times-like, which
#: STIX is closest to, so it is the default.
FONTS = ("stix", "stixsans", "cm", "dejavusans", "dejavuserif")


@dataclass(frozen=True)
class TextStyle:
    """How a piece of text is set. ``None`` leaves a field to whatever it sits
    on top of -- see :meth:`over`.

    ``size`` is the em height in grid units, ``font`` one of :data:`FONTS`,
    ``color`` any SVG colour, and ``italic=False`` sets variables upright.
    """

    size: float | None = None
    font: str | None = None
    color: str | None = None
    italic: bool | None = None

    def __post_init__(self) -> None:
        if self.font is not None and self.font not in FONTS:
            raise ValueError(
                f"font {self.font!r} must be one of {', '.join(FONTS)}")
        if self.size is not None and self.size <= 0:
            raise ValueError(f"text size must be positive, got {self.size!r}")

    def over(self, base: "TextStyle") -> "TextStyle":
        """This style's set fields laid over ``base``'s."""
        return TextStyle(**{
            f.name: getattr(self, f.name) if getattr(self, f.name) is not None
            else getattr(base, f.name) for f in fields(self)})

    def as_dict(self) -> dict:
        """The fields that are set -- how a schematic file stores a style."""
        return {f.name: getattr(self, f.name) for f in fields(self)
                if getattr(self, f.name) is not None}


#: What every label starts from.
DEFAULT_TEXT = TextStyle(size=LABEL_SIZE, font="stix", color=BLACK, italic=True)


def resolve(*styles: "TextStyle | None") -> TextStyle:
    """Lay styles over :data:`DEFAULT_TEXT`, first the most general."""
    out = DEFAULT_TEXT
    for style in styles:
        if style is not None:
            out = style.over(out)
    return out


def _font(font: str, italic: bool) -> FontProperties:
    """The font for one typesetting call.

    ``math_fontfamily`` picks the maths font without touching global state.
    ``style`` does nothing to the maths itself, but matplotlib caches parses by
    font, not by the ``mathtext.default`` that makes variables italic -- so the
    style is what gives upright text a cache entry of its own.
    """
    return FontProperties(family="STIXGeneral", math_fontfamily=font,
                          style="normal" if italic else "oblique")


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


def _split(latex: str | Sequence[str]) -> list[str]:
    """A label's lines: a string breaks on newlines, a sequence is already split."""
    if isinstance(latex, str):
        return latex.split("\n")
    return [str(line) for line in latex]


def _stack(drawn: list[tuple[int, MPath, object]], gap: float,
           align: str) -> Label:
    """Lay typeset lines one under another, flush on one edge.

    Every offset is measured from the *first* line, so a single-line label is
    left exactly where it has always been -- same path data, same box. Only a
    second line can move anything.
    """
    def edge(ext) -> float:
        if align == "right":
            return ext.x0 + ext.width
        if align == "center":
            return ext.x0 + ext.width / 2.0
        return ext.x0

    anchor = edge(drawn[0][2])
    pieces, lefts, rights, tops, bottoms = [], [], [], [], []
    for i, path, ext in drawn:
        dx = anchor - edge(ext)
        dy = i * gap
        if dx or dy:
            # y is flipped on the way out, so moving down means -dy here.
            path = path.transformed(Affine2D().translate(dx, -dy))
        pieces.append(_to_svg_path(path))
        lefts.append(float(ext.x0 + dx))
        rights.append(float(ext.x0 + ext.width + dx))
        tops.append(float(-ext.y1 + dy))
        bottoms.append(float(-ext.y0 + dy))

    return Label(" ".join(pieces),
                 max(rights) - min(lefts), max(bottoms) - min(tops),
                 min(lefts), min(tops))


_cache: dict[tuple, Label] = {}


def typeset(latex: str | Sequence[str] | None, size: float,
            align: str = "left", font: str = "stix",
            italic: bool = True) -> Label:
    """Typeset ``latex`` at ``size`` (the em height, in grid units).

    A label may run to several lines, written either as one string with
    newlines in it or as a sequence of strings. mathtext has no line break of
    its own, so each line is typeset separately and the results are stacked
    ``LINE_HEIGHT`` ems apart. ``align`` -- ``"left"``, ``"right"`` or
    ``"center"`` -- is the edge the lines line up on, and should be the edge
    nearest whatever the label belongs to, so a label to a component's right
    reads flush left, the way test2 sets its two lines.

    A blank line takes up its space and draws nothing. ``font`` and
    ``italic`` are as in :class:`TextStyle`.
    """
    if not latex:
        return Label("", 0.0, 0.0, 0.0, 0.0)
    lines = _split(latex)
    key = (tuple(lines), size, align, font, italic)
    if key in _cache:
        return _cache[key]

    prop = _font(font, italic)
    drawn = []
    with matplotlib.rc_context({"mathtext.default": "it" if italic else "rm"}):
        for i, line in enumerate(lines):
            if not line.strip():
                continue
            path = TextPath((0, 0), _wrap(line), size=size, prop=prop)
            drawn.append((i, path, path.get_extents()))

    label = (_stack(drawn, LINE_HEIGHT * size, align) if drawn
             else Label("", 0.0, 0.0, 0.0, 0.0))
    _cache[key] = label
    return label
