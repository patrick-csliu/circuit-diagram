"""LaTeX labels, rendered to SVG outlines.

The book sets every label in an italic serif with real mathematical notation, so
labels are typeset rather than written as plain SVG ``<text>``: the result has
to look the same wherever it is opened, with no font dependency.

matplotlib's ``TextPath`` gives the typesetting directly as outlines, which go
into the drawing as they are.
"""
from __future__ import annotations

import logging
import re
import threading
from collections.abc import Sequence
from dataclasses import KW_ONLY, dataclass, fields
from numbers import Real

import matplotlib
from matplotlib.font_manager import FontProperties
from matplotlib.path import Path as MPath
from matplotlib.textpath import TextPath
from matplotlib.transforms import Affine2D

from .style import BLACK, LABEL_SIZE, LINE_HEIGHT

#: The maths fonts matplotlib ships. The book's labels are Times-like, which
#: STIX is closest to, so it is the default.
FONTS = ("stix", "stixsans", "cm", "dejavusans", "dejavuserif")


class LabelError(ValueError):
    """A label that is not LaTeX matplotlib can set."""


class LabelWarning(UserWarning):
    """A label that is drawn over something, with nowhere clear to put it."""


#: What a colour may be written as: ``#rgb`` and its longer forms, a name, or
#: ``rgb(...)`` and its relatives. It is written into the SVG as it stands, so
#: nothing else gets through -- a schematic or a part file may be a stranger's.
_COLOR = re.compile(r"#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})"
                    r"|(?:rgba?|hsla?|hwb|(?:ok)?lab|(?:ok)?lch)"
                    r"\([\w.,%/\s+-]+\)")

#: The words SVG takes for a colour, beside the named colours themselves.
_COLOR_WORDS = ("none", "transparent", "currentcolor")


def _named(value: str) -> bool:
    from matplotlib.colors import CSS4_COLORS
    return value.lower() in CSS4_COLORS or value.lower() in _COLOR_WORDS


def check_color(value, what: str = "color") -> None:
    """Raise :class:`ValueError` unless ``value`` is a colour, or ``None``."""
    if value is not None and not (
            isinstance(value, str) and (_COLOR.fullmatch(value.strip())
                                        or _named(value.strip()))):
        raise ValueError(f"{what} {value!r} is not a colour; write one as "
                         f"'#257eb8', 'red' or 'rgb(37,126,184)'")


@dataclass(frozen=True)
class TextStyle:
    """How a piece of text is set. ``None`` leaves a field to whatever it sits
    on top of -- see :meth:`over`.

    ``size`` is the em height in grid units, ``font`` one of :data:`FONTS`,
    ``color`` any SVG colour, and ``italic=False`` sets variables upright.

    Settings:

        size: the height of the letters, in grid units
        font: 'stix', 'stixsans', 'cm', 'dejavusans' or 'dejavuserif'
        color: any SVG colour, 'navy' or '#1f4e79'
        italic: False sets variables upright
    """

    size: float | None = None
    font: str | None = None
    color: str | None = None
    italic: bool | None = None

    def __post_init__(self) -> None:
        if self.font is not None and self.font not in FONTS:
            raise ValueError(
                f"font {self.font!r} must be one of {', '.join(FONTS)}")
        if self.size is not None and not (isinstance(self.size, Real)
                                          and 0 < self.size < float("inf")):
            raise ValueError(f"text size must be positive, got {self.size!r}")
        check_color(self.color, "text color")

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
    """How one part's label is placed and set, for ``labels={name: Label(...)}``.

    Whatever is left out is as it would have been. A side alone needs no
    ``Label``: ``labels={"R1": "below"}`` says the same.

    Settings:

        side: 'left', 'right', 'above' or 'below'
        offset: (dx, dy) in grid units, moves the label by hand
        style: a TextStyle for this label
    """

    #: ``"left"`` or ``"right"`` of an upright part, ``"above"`` or ``"below"`` a
    #: flat one.
    side: str | None = None
    _: KW_ONLY
    #: Moves the label by hand, ``(dx, dy)`` in grid units.
    offset: tuple[float, float] | None = None
    #: A ``TextStyle``, over the figure's own.
    style: TextStyle | None = None

    @classmethod
    def of(cls, name: str, value) -> "Label":
        """``value`` as a :class:`Label`: one already, or a side alone."""
        if isinstance(value, cls):
            return value
        if isinstance(value, str) or value is None:
            return cls(value)
        raise LabelError(f"labels[{name!r}] must be a side, as 'below', or a "
                        f"Label, as Label('below', offset=(0, 0.2)), not "
                        f"{value!r}")

    def as_dict(self):
        """What a schematic file stores: a side alone as text."""
        out = {"side": self.side} if self.side is not None else {}
        if self.offset is not None:
            out["offset"] = list(self.offset)
        if self.style is not None:
            out["style"] = self.style.as_dict()
        return self.side if set(out) == {"side"} else out


@dataclass(frozen=True)
class Typeset:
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
    signs = len(re.findall(r"(?<!\\)(?:\\\\)*\$", s))
    if signs and signs % 2 == 0 and s.startswith("$") and s.endswith("$"):
        return s
    if signs:
        raise LabelError(f"cannot typeset the label {latex!r}: it has a $ on its "
                         f"own. For a dollar sign write \\$, as r'5\\$'")
    # Only what is outside goes: a space that ends the label after a backslash
    # is the command "\ ", and without it the backslash would take the "$".
    return f"${latex.lstrip()}$" if s.endswith("\\") else f"${s}$"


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
           align: str) -> Typeset:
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

    return Typeset(" ".join(pieces),
                 max(rights) - min(lefts), max(bottoms) - min(tops),
                 min(lefts), min(tops))


_cache: dict[tuple, Typeset] = {}

#: matplotlib's maths parser and its settings belong to the whole process, so
#: one thread typesets at a time.
_lock = threading.RLock()

#: What matplotlib calls ordinary maths: italic variables, upright digits. Up
#: to 3.10 that is ``it``; from 3.11 ``it`` slants the digits as well.
_MATHS = ("normal" if matplotlib.rcParamsDefault["mathtext.default"] == "normal"
          else "it")


#: Fonts to look for when a label has letters the maths fonts lack, such as
#: Chinese: what Windows, macOS and Linux come with, in that order.
_WIDE_FONTS = (
    "Microsoft JhengHei", "Microsoft YaHei", "PingFang TC", "PingFang SC",
    "Heiti TC", "Noto Sans CJK TC", "Noto Sans CJK SC", "Noto Sans CJK JP",
    "Noto Sans TC", "Noto Sans SC", "Source Han Sans TC", "WenQuanYi Zen Hei",
    "SimSun", "Yu Gothic", "Hiragino Sans", "Malgun Gothic",
    "Apple SD Gothic Neo", "Arial Unicode MS", "Segoe UI", "Arial",
    "DejaVu Sans")


#: The letters each line was found to have that the maths fonts lack. They are
#: only told once: matplotlib remembers a line it has parsed.
_lacking: dict[str, list[str]] = {}


class _Missing(logging.Handler):
    """Notes the letters the maths fonts turned out not to have."""

    def __init__(self) -> None:
        super().__init__()
        self.letters: list[str] = []

    def emit(self, record) -> None:
        found = re.search(r"\[U\+([0-9a-fA-F]+)\]", record.getMessage())
        if found:
            self.letters.append(chr(int(found.group(1), 16)))


def _in_a_wide_font(line: str, size: float, letters: list[str]) -> MPath:
    """``line`` set as plain text in a font that has every letter of it.

    Only a line with no LaTeX in it can be: what would be maths, and what
    words, is not for this to guess."""
    from matplotlib import font_manager

    plain = line.strip()
    said = "".join(dict.fromkeys(letters))
    if re.search(r"[\\$^_{}]", plain):
        raise LabelError(
            f"cannot typeset the label {line!r}: the maths fonts have no "
            f"{said}. A line with such letters must be plain text; put the "
            f"LaTeX on a line of its own, as a tuple: ({said!r}, 'R_1')")
    there = {f.name: f.fname for f in font_manager.fontManager.ttflist}
    for name in _WIDE_FONTS:
        if name in there:
            face = font_manager.get_font(there[name])
            if all(c.isspace() or ord(c) in face.get_charmap() for c in plain):
                return TextPath((0, 0), plain, size=size,
                                prop=FontProperties(fname=there[name]))
    raise LabelError(
        f"cannot typeset the label {line!r}: no font on this computer that "
        f"this package knows of has {said}")


def _set(line: str, size: float, prop: FontProperties) -> MPath | None:
    """The line's outline, or ``None`` where it is only spacing (``\\,``)."""
    missing, log = _Missing(), logging.getLogger("matplotlib.mathtext")
    if not line.isascii():
        log.addHandler(missing)
        aloud, log.propagate = log.propagate, False
    try:
        path = TextPath((0, 0), _wrap(line), size=size, prop=prop)
        lacking = _lacking.setdefault(line, missing.letters)
        if lacking:
            path = _in_a_wide_font(line, size, lacking)
        return path if len(path.vertices) else None
    except LabelError:
        raise
    except AttributeError:
        return None         # matplotlib has no outline to build a path from
    except (ValueError, RuntimeError) as error:
        why = str(error).strip().splitlines()[-1].split("  (at char")[0]
        raise LabelError(
            f"cannot typeset the label {line!r}: {why}. A label is LaTeX maths, "
            f"so a plain %, # or $ is written \\%, \\# or \\$, and _ and ^ need "
            f"something after them") from None
    finally:
        if not line.isascii():
            log.removeHandler(missing)
            log.propagate = aloud


def typeset(latex: str | Sequence[str] | None, size: float,
            align: str = "left", font: str = "stix",
            italic: bool = True) -> Typeset:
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
        return Typeset("", 0.0, 0.0, 0.0, 0.0)
    lines = _split(latex)
    key = (tuple(lines), size, align, font, italic)
    if key in _cache:
        return _cache[key]

    prop = _font(font, italic)
    drawn = []
    with _lock, matplotlib.rc_context(
            {"mathtext.default": _MATHS if italic else "rm"}):
        for i, line in enumerate(lines):
            if not line.strip():
                continue
            path = _set(line, size, prop)
            if path is None:
                continue
            drawn.append((i, path, path.get_extents()))

    label = (_stack(drawn, LINE_HEIGHT * size, align) if drawn
             else Typeset("", 0.0, 0.0, 0.0, 0.0))
    _cache[key] = label
    return label
