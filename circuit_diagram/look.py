"""The look of a whole figure: in colour, all black, or light on a dark page.

A symbol says what each of its strokes is, in the colours of ``style.py``. The
look is laid over that when the figure is written, so nothing before it knows of
looks, and the geometry is the same in all of them.

The page is a setting of its own. What is hollow -- a ring, a switch's contact, a
network box -- is filled with :data:`~circuit_diagram.style.PAPER`, whatever the
page turns out to be.
"""
from __future__ import annotations

import colorsys
import re

from .style import BLACK, PAPER
from .text import check_color

#: The looks a figure can have; the first is the default.
LOOKS = ("color", "black", "dark")

#: The page each is drawn on, unless one is given.
PAGES = {"color": "#ffffff", "black": "#ffffff", "dark": "#1e1e1e"}

#: How light a line is on the dark page: black becomes ``_LIGHTEST``, and a
#: colour is raised until it is at least ``_LIGHT``.
_LIGHTEST, _LIGHT = 0.90, 0.68

#: Not a colour, so there is nothing to change.
_NOTHING = ("none", "transparent", "currentcolor")


class _OfTheLook:
    """What ``background`` is when left out."""

    def __repr__(self) -> str:
        return "the look's own"


OF_THE_LOOK = _OfTheLook()


def check_look(look) -> None:
    if look not in LOOKS:
        raise ValueError(f"look={look!r} must be one of "
                         f"{', '.join(map(repr, LOOKS))}")


def read_color(value: str) -> tuple[float, float, float, float] | None:
    """A colour as red, green, blue and opacity, each from 0 to 1. ``None`` for
    one written in a way this does not read."""
    from matplotlib.colors import to_rgba

    text = value.strip().lower()
    if text in ("none", "transparent"):
        return 0.0, 0.0, 0.0, 0.0
    found = re.fullmatch(r"(rgb|hsl)a?\((.*)\)", text)
    if not found:
        try:
            return to_rgba(text)
        except ValueError:
            return None
    parts = re.split(r"[\s,/]+", found[2].strip())
    try:
        a = _share(parts[3], 1) if len(parts) == 4 else 1.0
        if found[1] == "rgb":
            r, g, b = (_share(p, 255) for p in parts[:3])
        else:
            hue = float(parts[0].removesuffix("deg")) / 360 % 1
            r, g, b = colorsys.hls_to_rgb(hue, _share(parts[2], 100),
                                          _share(parts[1], 100))
    except (ValueError, IndexError):
        return None
    return r, g, b, a


def _share(text: str, whole: float) -> float:
    """``50%`` or a number of ``whole``, as a share between 0 and 1."""
    value = float(text[:-1]) / 100 if text.endswith("%") else float(text) / whole
    return max(0.0, min(1.0, value))


def _with_lightness(color: str, change) -> str:
    seen = read_color(color)
    if seen is None:
        return color
    h, light, s = colorsys.rgb_to_hls(*seen[:3])
    rgb = (*colorsys.hls_to_rgb(h, change(light), s), seen[3])
    return "#" + "".join(f"{round(255 * v):02x}"
                         for v in rgb[:3 if seen[3] == 1 else 4])


class Paint:
    """What each colour of a figure becomes, in one look on one page."""

    def __init__(self, look: str = "color", background=OF_THE_LOOK) -> None:
        check_look(look)
        self.look = look
        #: The page's colour, or ``None`` for a transparent one.
        self.page = (PAGES[look] if background is OF_THE_LOOK
                     else background or None)
        check_color(self.page, "background")
        if self.page and self.page.strip().lower() in ("none", "transparent"):
            self.page = None

    def ink(self, color: str) -> str:
        """A line, a letter, or a shape filled in the colour of its outline."""
        if color == PAPER:
            return self.page or "none"
        if self.look == "color" or color.lower() in _NOTHING:
            return color
        if self.look == "black":
            return BLACK
        return _with_lightness(
            color, lambda v: _LIGHTEST if v < 0.05 else max(v, _LIGHT))

    def area(self, color: str) -> str:
        """The inside of a shape, which something is read on: light in print,
        and so dark on the dark page."""
        if color == PAPER or self.look != "dark" or color.lower() in _NOTHING:
            return self.ink(color) if color == PAPER else color
        return _with_lightness(color, lambda v: 0.12 + (1 - v) * 0.8)


__all__ = ["LOOKS", "OF_THE_LOOK", "PAGES", "Paint", "check_look", "read_color"]
