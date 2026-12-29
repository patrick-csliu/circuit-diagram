"""A finished figure as PDF or PNG.

The SVG is the figure. This reads it back and draws the same shapes with
matplotlib, which the package needs for its labels anyway, so nothing more has to
be installed.

A figure's SVG holds paths, circles and rectangles in plain colours, its labels
being outlines, and only those are drawn here. Something else in it is an error
rather than a gap in the picture. The layout view is written with real text, so
it stays an SVG.
"""
from __future__ import annotations

import math
import os
import re
import xml.etree.ElementTree as ET
from numbers import Real

from .look import read_color
from .outline import parse

#: The endings written here; everything else is written as SVG.
FORMATS = (".pdf", ".png")

#: Dots to the inch of a PNG, unless it is told.
DPI = 300

#: An SVG unit is a CSS pixel, 96 to the inch.
_PER_INCH = 96.0

#: What a shape takes from the group it is in.
_INHERITED = ("fill", "stroke", "stroke-width", "stroke-linecap",
              "stroke-linejoin")

_CAPS = {"round": "round", "square": "projecting"}


def suffix_of(path) -> str:
    return os.path.splitext(os.fspath(path))[1].lower()


def check_dpi(dpi, path=None) -> None:
    """``dpi`` is a number, and for a picture made of dots."""
    if dpi is None:
        return
    if (isinstance(dpi, bool) or not isinstance(dpi, Real)
            or not 0 < dpi < float("inf")):
        raise ValueError(f"dpi must be a positive number, the dots to the inch "
                         f"of a PNG ({DPI} when left out), got {dpi!r}")
    if path is not None and suffix_of(path) != ".png":
        raise ValueError(f"dpi is for a .png, which is made of dots; "
                         f"{os.fspath(path)!r} has none. For a bigger figure use "
                         f"scale=")


def write(svg: str, path, dpi: float | None = None, into=None) -> None:
    """Write ``svg``, a figure's, to ``path`` in the format its ending says, or
    ``into`` an open file instead."""
    kind = suffix_of(path)
    if kind not in FORMATS:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(svg)
        return
    figure, title = _figure(ET.fromstring(svg), dpi or DPI)
    # No date, so that the same figure is the same file.
    about = {"Title": title} if title else {}
    about |= {"CreationDate": None} if kind == ".pdf" else {"Software": None}
    figure.savefig(into or path, format=kind[1:], dpi=dpi or DPI, metadata=about,
                   facecolor=figure.get_facecolor(), edgecolor="none")


def _figure(root, dpi: float):
    from matplotlib.figure import Figure

    width, height = (float(root.get(k)) for k in ("width", "height"))
    # A whole number of dots, or matplotlib would cut the page to one and the
    # shapes would be a hair off its edges.
    across, down = (math.ceil(v / _PER_INCH * dpi - 1e-6) for v in (width, height))
    figure = Figure((across / dpi, down / dpi))
    figure.patch.set_alpha(0.0)
    axes = figure.add_axes((0, 0, 1, 1))
    axes.set_axis_off()
    axes.set_xlim(0, across / dpi * _PER_INCH)
    axes.set_ylim(down / dpi * _PER_INCH, 0)
    title = None
    for tag, shape, given, matrix in _shapes(root):
        if tag == "title":
            title = shape.text
        elif (tag == "rect" and shape.get("x") is None
              and float(shape.get("width")) == width):
            figure.patch.set_alpha(None)
            figure.set_facecolor(_color(given["fill"]))
        else:
            axes.add_patch(_patch(tag, shape, given, matrix, len(axes.patches)))
    return figure, title


def _shapes(root):
    """Every shape with what it inherits and where it stands, in order."""
    waiting = [(child, {}, (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)) for child in root]
    while waiting:
        node, given, matrix = waiting.pop(0)
        tag = node.tag.rsplit("}", 1)[-1]
        given = {**given, **{k: node.get(k) for k in _INHERITED if node.get(k)}}
        matrix = _times(matrix, node.get("transform", ""))
        if tag == "g":
            waiting = [(child, given, matrix) for child in node] + waiting
        elif tag in ("path", "circle", "rect", "title"):
            yield tag, node, given, matrix
        else:
            raise ValueError(f"cannot write a <{tag}> as PDF or PNG")


def _times(m, transform: str):
    """The matrix ``m`` with an SVG transform after it."""
    for name, inside in re.findall(r"(\w+)\(([^)]*)\)", transform):
        v = [float(n) for n in re.split(r"[\s,]+", inside.strip())]
        if name == "translate":
            n = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0.0)
        elif name == "scale":
            n = (v[0], 0, 0, v[-1], 0, 0)
        elif name == "rotate" and len(v) == 1:
            c, s = math.cos(math.radians(v[0])), math.sin(math.radians(v[0]))
            n = (c, s, -s, c, 0, 0)
        else:
            raise ValueError(f"cannot write {name}({inside}) as PDF or PNG")
        a, b, c, d, e, f = m
        m = (a * n[0] + c * n[1], b * n[0] + d * n[1],
             a * n[2] + c * n[3], b * n[2] + d * n[3],
             a * n[4] + c * n[5] + e, b * n[4] + d * n[5] + f)
    return m


def _patch(tag: str, shape, given: dict, matrix, order: int):
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path

    if tag == "path":
        points, codes = [], []
        for s in parse(shape.get("d")):
            if s[0] == "Z":
                points.append(points[-1])
                codes.append(Path.CLOSEPOLY)
                continue
            points += s[1:]
            codes += {"M": [Path.MOVETO], "L": [Path.LINETO],
                      "C": [Path.CURVE4] * 3}[s[0]]
        path = Path(points, codes)
    elif tag == "circle":
        path = Path.circle((float(shape.get("cx", 0)), float(shape.get("cy", 0))),
                           float(shape.get("r")))
    else:
        x, y, w, h = (float(shape.get(k, 0)) for k in ("x", "y", "width", "height"))
        path = Path([(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)],
                    [Path.MOVETO, *[Path.LINETO] * 3, Path.CLOSEPOLY])
    a, b, c, d, e, f = matrix
    x, y = path.vertices.T
    path = Path([*zip(a * x + c * y + e, b * x + d * y + f)], path.codes)
    stroke = _color(given.get("stroke", "none"))
    size = math.sqrt(abs(a * d - b * c))
    return PathPatch(
        path, facecolor=_color(given.get("fill", "#000000")), edgecolor=stroke,
        linewidth=(float(given.get("stroke-width", 1)) * size / _PER_INCH * 72
                   if stroke[3] else 0.0),
        capstyle=_CAPS.get(given.get("stroke-linecap"), "butt"),
        joinstyle=given.get("stroke-linejoin", "miter"),
        zorder=order, clip_on=False, snap=False)


def _color(value: str):
    seen = read_color(value)
    if seen is None:
        raise ValueError(f"the colour {value!r} cannot be written as PDF or PNG; "
                         f"write it as '#257eb8'")
    return seen


__all__ = ["DPI", "FORMATS", "check_dpi", "suffix_of", "write"]
