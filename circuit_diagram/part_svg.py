"""Reading a user's part from an SVG drawing, and the file to start one from.

The drawing's page is its ``viewBox``, and one unit of it is one unit of a
:class:`~circuit_diagram.part.Part`. Two things are read from it:

* **pins** -- an element called ``pin1-p`` marks the first pin, named ``p``, at
  its centre. Markers are not part of the shape.
* **the shape** -- everything else that is drawn. What has a stroke becomes a
  line and what has a fill becomes solid; how thick or what colour they were
  does not matter, because every symbol in a figure is drawn alike. A white fill
  is a hollow shape.

Only geometry is taken. Nothing else a file may hold -- scripts, links, styles,
metadata -- reaches a figure. What cannot be turned into an outline is refused
with what to do about it, rather than left out of the drawing without a word.

The ``<svg>`` element may carry the part's settings, so that a file is complete
on its own: ``data-like``, ``data-color`` and ``data-replace="true"``.
"""
from __future__ import annotations

import math
import re
from pathlib import Path
from xml.etree import ElementTree

from . import outline
from .part import SIZE, UNIT, Part, PartError

#: How far, in drawing units, a pin marker may be off its edge and be put right:
#: a marker placed by eye in a drawing program is rarely exact.
SNAP = 0.3

#: The group in the starter file that is only there to draw next to.
REFERENCE = "reference"

_PIN = re.compile(r"pin([0-9]+)-([A-Za-z][A-Za-z0-9_]*)")

_SHAPES = {"path", "line", "polyline", "polygon", "rect", "circle", "ellipse"}
_GROUPS = {"g", "a"}
_SKIPPED = {"defs", "title", "desc", "metadata", "style", "script"}

#: What to do about an element that has no outline of its own.
_REFUSED = {
    "text": "turn the text into paths first (Inkscape: Path > Object to Path; "
            "Figma: Flatten)",
    "image": "a picture has no outline: trace it, or draw over it",
    "use": "replace the clone with a real copy (Inkscape: Edit > Clone > "
           "Unlink Clone)",
    "foreignObject": "only drawn shapes can be read",
    "svg": "take the inner drawing out of its own <svg>",
    "symbol": "draw the shape itself in place of the symbol",
}

Matrix = tuple[float, float, float, float, float, float]
_SAME: Matrix = (1, 0, 0, 1, 0, 0)


# --- the front doors --------------------------------------------------------

def from_svg(name: str, svg: str, *, like: str | None = None,
             color: str | None = None, width: float | None = None,
             replace: bool | None = None) -> Part:
    """See :meth:`Part.from_svg`."""
    def fail(why: str):
        raise PartError(f"part {name!r}: {why}")

    if re.search(r"<!(DOCTYPE|ENTITY)", svg, re.I):
        fail("the SVG has a <!DOCTYPE ...> line. Delete it, or save the file "
             "again as plain SVG")
    try:
        root = ElementTree.fromstring(svg.strip())
    except ElementTree.ParseError as error:
        fail(f"this is not an SVG that can be read: {error}")
    if _tag(root) != "svg":
        fail(f"expected an <svg> drawing, not <{_tag(root)}>")

    x, y, w, h = _page(root, fail)
    if width is not None:
        try:
            scale = float(width) / w
        except (TypeError, ValueError):
            scale = 0.0
        if not 0 < scale < math.inf:
            fail(f"width must be a number above zero, not {width!r}")
    else:
        scale = 1.0
    reader = _Reader(fail, _rules(root, fail), (x, y, w, h),
                     {e.get("id"): e for e in root.iter() if e.get("id")})
    try:
        reader.walk(root, (scale, 0, 0, scale, -x * scale, -y * scale),
                    _painted({}, reader._own(root)))
    except RecursionError:
        fail("its groups are nested too deep. Ungroup the drawing")
    w, h = w * scale, h * scale

    if replace is None:
        replace = (root.get("data-replace") or "").lower() == "true"
    return Part(name, reader.placed_pins(w, h),
                path=outline.text(reader.lines) or None,
                solid=outline.text(reader.solids) or None,
                width=w, height=h,
                like=like if like is not None else root.get("data-like"),
                color=color if color is not None else root.get("data-color"),
                replace=replace, upright=reader.marks or None)


def load(file, *, name: str | None = None, **settings) -> Part:
    """See :meth:`Part.load`."""
    path = Path(file)
    try:
        svg = path.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise PartError(f"cannot read the part file {str(file)!r}: "
                        f"{error.strerror or error}") from None
    except UnicodeDecodeError:
        raise PartError(f"{str(file)!r} is not an SVG file: it is not "
                        f"text") from None
    try:
        return from_svg(name if name is not None else path.stem, svg, **settings)
    except PartError as error:
        raise PartError(f"{path.name}: {error}") from None


def load_folder(folder: Path) -> list[Part]:
    """Every ``.svg`` in a folder, by file name."""
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() == ".svg")
    if not files:
        raise PartError(f"there are no .svg files in {str(folder)!r}")
    return [load(p) for p in files]


# --- reading ----------------------------------------------------------------

def _tag(element) -> str:
    """A tag without its namespace; another program's own tags come out empty."""
    tag = element.tag if isinstance(element.tag, str) else ""
    space, _, local = tag.rpartition("}")
    return local if not space or space == "{http://www.w3.org/2000/svg" else ""


def _length(text: str | None, fail, default: float = 0.0) -> float:
    if text is None:
        return default
    match = re.fullmatch(r"\s*([-+]?[\d.]+(?:[eE][-+]?\d+)?)\s*(px)?\s*", text)
    if match is None:
        fail(f"cannot read the length {text!r}: inside the drawing, lengths are "
             f"plain numbers")
    try:
        return float(match.group(1))
    except ValueError:
        fail(f"cannot read the length {text!r}")


def _page(root, fail) -> tuple[float, float, float, float]:
    box = root.get("viewBox")
    if box:
        try:
            x, y, w, h = (float(v) for v in re.split(r"[\s,]+", box.strip()))
        except ValueError:
            fail(f"cannot read viewBox={box!r}: it is four numbers, as "
                 f"\"0 0 10 10\"")
    else:
        sizes = [re.match(r"\s*([\d.]+)", root.get(k) or "")
                 for k in ("width", "height")]
        if None in sizes:
            fail("the <svg> needs a viewBox, which says how big the drawing "
                 "is: viewBox=\"0 0 10 10\"")
        x, y = 0.0, 0.0
        w, h = (_length(m.group(1), fail) for m in sizes)
    if not (0 < w < math.inf and 0 < h < math.inf
            and math.isfinite(x) and math.isfinite(y)):
        fail("the drawing's page has no size: check its viewBox")
    return x, y, w, h


def _rules(root, fail) -> dict[str, dict[str, str]]:
    """The paint a ``<style>`` sheet gives: to every element (``*``), a kind of
    element, a class (``.name``) or an id (``#name``)."""
    out: dict[str, dict[str, str]] = {}
    for sheet in root.iter():
        if _tag(sheet) != "style":
            continue
        css = re.sub(r"/\*.*?\*/", "", sheet.text or "", flags=re.S)
        for names, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            given = _declared(body)
            if not set(given) & {*_PAINT, *_SEEN}:
                continue                        # a font, a cursor: not paint
            for name in names.split(","):
                name = name.strip()
                if not re.fullmatch(r"\*|[.#]?[\w-]+", name):
                    fail(f"its <style> has a rule for {name!r}, which is more "
                         f"than can be followed. Put the fill and stroke on the "
                         f"shapes themselves, or save as plain SVG")
                out.setdefault(name, {}).update(given)
    return out


def _declared(style: str) -> dict[str, str]:
    pairs = (item.split(":", 1) for item in style.split(";") if ":" in item)
    return {k.strip(): re.sub(r"\s*!\s*important\s*$", "", v).strip()
            for k, v in pairs}


#: Properties that say how a thing is painted, and pass down to what is inside.
_PAINT = ("fill", "stroke", "fill-opacity", "stroke-opacity", "stroke-width",
          "stroke-dasharray", "visibility", "fill-rule")

#: The others that decide whether a thing shows.
_SEEN = ("display", "opacity", "mask", "filter", "clip-path")


def _painted(paint: dict, own: dict) -> dict:
    """``paint`` as it reaches an element with this presentation of its own."""
    return {**paint, **{k: v for k, v in own.items()
                        if k in _PAINT and v.strip() != "inherit"}}


class _Reader:
    def __init__(self, fail, rules, page, ids) -> None:
        self.fail, self.rules, self.page, self.ids = fail, rules, page, ids
        self.lines: outline.Segments = []
        self.solids: outline.Segments = []
        #: What is in the group called ``upright``: one entry for each mark.
        self.marks: list[dict[str, str]] = []
        self.pins: dict[int, tuple[str, outline.Point]] = {}

    def walk(self, parent, matrix: Matrix, paint: dict) -> None:
        for element in parent:
            tag = _tag(element)
            if not tag or tag in _SKIPPED or tag.endswith("Gradient"):
                continue
            own = self._own(element)
            if (element.get("id") == REFERENCE
                    or own.get("display") == "none"
                    or _zero(own.get("opacity"))):
                continue
            if tag in ("clipPath", "mask", "pattern", "marker", "filter"):
                continue                # only does something where it is used
            if tag in _REFUSED:
                self.fail(f"the drawing holds a <{tag}>, which has no outline "
                          f"to take: {_REFUSED[tag]}")
            if tag not in _SHAPES | _GROUPS:
                self.fail(f"cannot read a <{tag}> element")
            self._check_effects(own)
            here = _times(matrix, self._transform(element.get("transform")))
            below = _painted(paint, own)
            if self._pin(element, tag, here) or self._upright(
                    element, tag, here, below):
                continue
            if tag in _GROUPS:
                self.walk(element, here, below)
            else:
                self._take(element, tag, here, below)

    def _own(self, element) -> dict[str, str]:
        """An element's own presentation: attributes, then the style sheet from
        the general to the particular, then its ``style``."""
        out = {k: v for k, v in element.attrib.items() if "}" not in k}
        for name in ("*", _tag(element),
                     *(f".{c}" for c in (element.get("class") or "").split()),
                     f"#{element.get('id')}"):
            out.update(self.rules.get(name, {}))
        out.update(_declared(element.get("style") or ""))
        return out

    def _check_effects(self, own) -> None:
        for effect in ("mask", "filter"):
            if own.get(effect, "none") != "none":
                self.fail(f"the drawing uses a {effect}, which an outline "
                          f"cannot show. Remove it")
        clip = re.search(r"#([^)\"']+)", own.get("clip-path", ""))
        if clip and not self._clips_nothing(self.ids.get(clip.group(1))):
            self.fail("part of the drawing is cut off by a clip path. Release "
                      "the clip, and draw only what should show")

    def _clips_nothing(self, clip) -> bool:
        """Figma clips every frame to itself, which hides nothing."""
        shapes = list(clip) if clip is not None else []
        if len(shapes) != 1 or _tag(shapes[0]) != "rect":
            return clip is None
        x, y, w, h = self.page
        size = [_length(shapes[0].get(k), self.fail) for k in ("width", "height")]
        return size[0] >= w - 1e-6 and size[1] >= h - 1e-6

    # --- pins ---------------------------------------------------------------

    def _pin(self, element, tag: str, matrix: Matrix) -> bool:
        """Take an element as a pin marker, if its name says it is one."""
        label = next((v for k, v in element.attrib.items()
                      if k.endswith("}label")), None)
        names = [n for n in (element.get("id"), label) if n]
        found = next((m for n in names if (m := _PIN.fullmatch(n))), None)
        if found is None:
            near = next((n for n in names if re.match(r"pin[\d\s_-]", n, re.I)
                         or n.lower() == "pin"), None)
            if near:
                self.fail(f"{near!r} looks like a pin marker, but they are "
                          f"called pin1-p, pin2-n and so on: the number is the "
                          f"pin's place in the netlist row, and what follows is "
                          f"its name")
            return False
        number, name = int(found.group(1)), found.group(2)
        if number in self.pins:
            self.fail(f"two markers are called pin{number}")
        if tag in ("circle", "ellipse"):
            at = _at(matrix, (_length(element.get("cx"), self.fail),
                              _length(element.get("cy"), self.fail)))
        else:
            part = _Reader(self.fail, self.rules, self.page, self.ids)
            if tag in _GROUPS:
                part.walk(element, matrix, {"stroke": "black"})
            else:
                part._take(element, tag, matrix, {"stroke": "black"})
            runs = outline.lines(part.lines + part.solids)
            if not runs:
                self.fail(f"the marker pin{number}-{name} is empty")
            x0, y0, x1, y1 = outline.bounds(runs)
            at = (x0 + x1) / 2, (y0 + y1) / 2
        self.pins[number] = (name, at)
        return True

    def _upright(self, element, tag: str, matrix: Matrix, paint: dict) -> bool:
        """Take an element as upright marks, if it is called ``upright``: each
        thing directly inside a group is one, and a shape on its own is one."""
        names = [element.get("id")] + [v for k, v in element.attrib.items()
                                       if k.endswith("}label")]
        if "upright" not in names:
            return False
        for one in (list(element) if tag in _GROUPS else [element]):
            part = _Reader(self.fail, self.rules, self.page, self.ids)
            holder = ElementTree.Element("g")
            copy = ElementTree.Element(one.tag, {
                k: v for k, v in one.attrib.items()
                if not (one is element and (k in ("id", "transform")
                                            or k.endswith("}label")))})
            copy.extend(one)
            holder.append(copy)
            part.walk(holder, matrix, paint)
            if part.pins:
                self.fail("a pin marker is inside the group called 'upright'. "
                          "Move it out: it belongs to the shape")
            mark = {kind: outline.text(segments) for kind, segments in
                    (("path", part.lines), ("solid", part.solids)) if segments}
            if mark:
                self.marks.append(mark)
        return True

    def placed_pins(self, w: float, h: float) -> dict[str, outline.Point]:
        """The pins in order, each put exactly on the edge it is next to."""
        if not self.pins:
            self.fail("no pins are marked. Put a small circle where each wire "
                      "touches, and give it the id pin1-p, pin2-n and so on")
        numbers = sorted(self.pins)
        if numbers != list(range(1, len(numbers) + 1)):
            self.fail(f"the pins are numbered "
                      f"{', '.join(map(str, numbers))}, but they count from 1 "
                      f"with none left out")
        out: dict[str, outline.Point] = {}
        for number in numbers:
            name, (x, y) = self.pins[number]
            if name in out:
                self.fail(f"two pins are called {name!r}")
            middle = (0.0 if number == 1 else w, h / 2)
            if len(numbers) == 2 and math.dist(middle, (x, y)) <= SNAP:
                x, y = middle               # a part that lies along its wire
            else:
                x = min((0.0, w, x), key=lambda v: (abs(v - x) > SNAP,
                                                    v == x, abs(v - x)))
                y = min((0.0, h, y), key=lambda v: (abs(v - y) > SNAP,
                                                    v == y, abs(v - y)))
            out[name] = (x, y)
        return out

    # --- shapes -------------------------------------------------------------

    def _take(self, element, tag: str, matrix: Matrix, paint: dict) -> None:
        if paint.get("visibility") in ("hidden", "collapse"):
            return
        stroke, fill = paint.get("stroke", "none"), paint.get("fill", "black")
        for value in (stroke, fill):
            if "url(" in value:
                self.fail("the drawing uses a gradient or a pattern. Give the "
                          "shape a plain colour, or none")
        lined = not (_clear(stroke) or _zero(paint.get("stroke-opacity"))
                     or _zero(paint.get("stroke-width")))
        filled = not (_clear(fill) or _white(fill)
                      or _zero(paint.get("fill-opacity")) or tag == "line")
        if not lined and not filled:
            return
        if lined and re.search(r"[1-9]", paint.get("stroke-dasharray", "")):
            self.fail("the drawing has a dashed line, which would come out "
                      "solid. Draw each dash as a line of its own")
        d = self._outline(element, tag)
        if d is None:
            return
        try:
            read = outline.parse(d)
        except outline.PathError as error:
            self.fail(str(error))
        segments = outline.moved(read, lambda p: _at(matrix, p))
        if lined:
            self.lines += segments
        if filled:
            self.solids += outline.wound(
                segments, paint.get("fill-rule", "").strip() == "evenodd")

    def _outline(self, element, tag: str) -> str | None:
        """Any of the shapes, as path data. ``None`` draws nothing."""
        def n(key: str, default: float = 0.0) -> float:
            return _length(element.get(key), self.fail, default)

        if tag == "path":
            return element.get("d") or None
        if tag == "line":
            return f"M {n('x1')},{n('y1')} L {n('x2')},{n('y2')}"
        if tag in ("polyline", "polygon"):
            points = (element.get("points") or "").strip()
            return f"M {points}{' Z' if tag == 'polygon' else ''}" if points else None
        if tag == "rect":
            x, y, w, h = n("x"), n("y"), n("width"), n("height")
            if not (w and h):
                return None
            rx = n("rx", n("ry"))
            ry = min(n("ry", rx), h / 2)
            rx = min(rx, w / 2)
            if not (rx and ry):
                return f"M {x},{y} H {x + w} V {y + h} H {x} Z"
            arc = f"A {rx},{ry} 0 0 1"
            return (f"M {x + rx},{y} H {x + w - rx} {arc} {x + w},{y + ry} "
                    f"V {y + h - ry} {arc} {x + w - rx},{y + h} H {x + rx} "
                    f"{arc} {x},{y + h - ry} V {y + ry} {arc} {x + rx},{y} Z")
        cx, cy = n("cx"), n("cy")
        rx, ry = (n("r"),) * 2 if tag == "circle" else (n("rx"), n("ry"))
        if not (rx and ry):
            return None
        return (f"M {cx - rx},{cy} A {rx},{ry} 0 0 1 {cx + rx},{cy} "
                f"A {rx},{ry} 0 0 1 {cx - rx},{cy} Z")

    def _transform(self, text: str | None) -> Matrix:
        out = _SAME
        left = text or ""
        for name, inside in re.findall(r"(\w+)\s*\(([^)]*)\)", left):
            v = [float(t) for t in re.findall(
                r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", inside)]
            try:
                out = _times(out, _MAKERS[name](*v))
            except (KeyError, TypeError, ValueError, OverflowError):
                self.fail(f"cannot read transform={text!r}")
        if text and out is _SAME and text.strip():
            self.fail(f"cannot read transform={text!r}")
        return out


def _rotate(a: float, cx: float = 0.0, cy: float = 0.0) -> Matrix:
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return c, s, -s, c, cx - c * cx + s * cy, cy - s * cx - c * cy


_MAKERS = {
    "matrix": lambda a, b, c, d, e, f: (a, b, c, d, e, f),
    "translate": lambda x, y=0.0: (1, 0, 0, 1, x, y),
    "scale": lambda x, y=None: (x, 0, 0, x if y is None else y, 0, 0),
    "rotate": _rotate,
    "skewX": lambda a: (1, 0, math.tan(math.radians(a)), 1, 0, 0),
    "skewY": lambda a: (1, math.tan(math.radians(a)), 0, 1, 0, 0),
}


def _times(m: Matrix, n: Matrix) -> Matrix:
    a, b, c, d, e, f = m
    g, h, i, j, k, l = n  # noqa: E741
    return (a * g + c * h, b * g + d * h, a * i + c * j, b * i + d * j,
            a * k + c * l + e, b * k + d * l + f)


def _at(m: Matrix, p: outline.Point) -> outline.Point:
    return (m[0] * p[0] + m[2] * p[1] + m[4], m[1] * p[0] + m[3] * p[1] + m[5])


def _clear(paint: str) -> bool:
    return paint.strip().lower() in ("none", "transparent", "")


def _white(paint: str) -> bool:
    return re.sub(r"\s", "", paint.lower()) in (
        "white", "#fff", "#ffffff", "rgb(255,255,255)", "rgb(100%,100%,100%)")


def _zero(value: str | None) -> bool:
    try:
        return value is not None and float(value.rstrip("px% ")) == 0
    except ValueError:
        return False


# --- writing ----------------------------------------------------------------

#: The pins a starter file marks: name, and where, as fractions of the page.
_STARTERS = {
    1: [("p", 0.5, 0.0)],
    2: [("p", 0.0, 0.5), ("n", 1.0, 0.5)],
    3: [("a", 0.0, 0.5), ("b", 0.6, 0.0), ("c", 0.6, 1.0)],
}


def template(file, pins: int = 2, width: float = SIZE,
             height: float = SIZE) -> Path:
    """See :meth:`Part.template`."""
    if pins not in _STARTERS:
        raise PartError(f"a starter file has 1, 2 or 3 pins, not {pins!r}. Add "
                        f"more to it as circles named pin4-..., pin5-...")
    if not (width > 0 and height > 0):
        raise PartError("a part's width and height are numbers above zero")
    path = Path(file)
    if path.suffix.lower() != ".svg":
        raise PartError(f"{str(file)!r}: a part file ends in .svg")
    if path.exists():
        raise PartError(f"{str(file)!r} is there already, and would be lost. "
                        f"Pick another name, or delete it first")
    marks = "\n".join(
        f'  <circle id="pin{i}-{name}" cx="{x * width:g}" cy="{y * height:g}" '
        f'r="0.5" fill="#d85a30"/>'
        for i, (name, x, y) in enumerate(_STARTERS[pins], 1))
    cx, cy = width / 2, height / 2
    show = 40.0
    path.write_text(f'''\
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}"
     width="{width * show:g}" height="{height * show:g}" overflow="visible">
  <!-- Draw your part on this page. 10 units here are 1 unit in a figure. -->

  <!-- Only to draw next to, and never part of the result: the page, a voltage
       source and a resistor at their real size. -->
  <g id="{REFERENCE}" fill="none" stroke="#378add" stroke-width="0.2" opacity="0.5">
    <rect width="{width:g}" height="{height:g}" stroke-dasharray="0.5"/>
    {_reference("V", cx, cy)}
    {_reference("R", cx, cy)}
  </g>

  <!-- Where each wire touches. The number is the pin's place in the netlist row,
       and the word after it is the pin's name. -->
{marks}

  <!-- Your shape: it has to touch every pin. -->

</svg>
''', encoding="utf-8")
    return path


def _reference(kind: str, cx: float, cy: float) -> str:
    """A built-in symbol's outline at real size, centred on a point."""
    shape = _bodies(kind)[0]
    if hasattr(shape, "r"):
        return f'<circle cx="{cx:g}" cy="{cy:g}" r="{shape.r / UNIT:.4g}"/>'
    moved = outline.moved(outline.parse(shape.d), lambda p: (
        cx + p[0] / UNIT, cy + p[1] / UNIT))
    return f'<path d="{outline.text(moved)}"/>'


def _bodies(kind: str) -> list:
    """A built-in symbol's primitives without its leads."""
    from .model import parse_netlist
    from .symbols import BUILDERS, TOLD_ANGLE

    comp = parse_netlist([(kind, "X", ("a", "b"), None)]).components["X"]
    build = BUILDERS[kind]
    # They are shown lying flat, which a source's signs have to be told.
    return build(comp, 0.0, **({"angle": 0.0} if build in TOLD_ANGLE else {}))


#: Built-in symbols to compare a part with, and their size in drawing units.
SIZES = {"R": (7, 3), "D": (3, 5), "L": (8, 4), "C": (2, 6),
         "square": (7, 7), "amp": (7, 7),
         "V": (9, 9), "I": (9, 9), "v": (11, 11), "i": (11, 11)}


def preview(part: Part, beside=("R", "C", "V"), sizes: bool = False) -> str:
    """The part on its page with its pins marked, next to built-in symbols at the
    same scale. ``sizes`` writes the symbols' own size under them as well."""
    from .style import BLACK, LINECAP, STROKE

    px = 16.0                                       # to one drawing unit
    row = [(kind, max(SIZES[kind][0], 5.0 if sizes else 0)) for kind in beside]
    gap, top, left = 4.0, 5.0, 6.0
    tall = max(part.height, 10.0, *(SIZES[kind][1] for kind in beside))
    middle = top + tall / 2
    out = []

    def text(x: float, y: float, words: str, size: float = 1.3,
             color: str = "#555") -> None:
        size *= 1.35 if sizes else 1.0          # shown smaller, in the docs
        out.append(f'<text x="{x:.4g}" y="{y:.4g}" font-size="{size:.3g}" '
                   f'fill="{color}" text-anchor="middle" '
                   f'font-family="sans-serif">{words}</text>')

    def shape(prims, x: float, y: float) -> None:
        for p in prims:
            style = (f'stroke="{p.stroke}" stroke-width="{p.width:.4g}" '
                     f'fill="{p.fill}" stroke-linejoin="round" stroke-linecap='
                     f'"{getattr(p, "linecap", LINECAP)}"')
            body = (f'<path d="{p.d}" {style}/>' if hasattr(p, "d") else
                    f'<circle cx="{p.cx:g}" cy="{p.cy:g}" r="{p.r:g}" {style}/>')
            out.append(f'<g transform="translate({x:.5g},{y:.5g}) '
                       f'scale({1 / UNIT:g})">{body}</g>')

    # Drawn as it is on its page, whichever way it would be turned in a figure.
    x, y = left, middle - part.height / 2
    out.append(f'<rect x="{x:g}" y="{y:g}" width="{part.width:g}" '
               f'height="{part.height:g}" fill="none" stroke="#bbb" '
               f'stroke-width="0.12" stroke-dasharray="0.6"/>')
    color = part.type.color
    for segments, solid in ((part._solids, True), (part._lines, False),
                            *((given, solid) for lines, solids, _at in part._marks
                              for given, solid in ((solids, True), (lines, False)))):
        if segments:
            d = outline.text(outline.moved(segments,
                                           lambda p: (p[0] + x, p[1] + y)))
            paint = (f'fill="{color}"' if solid else
                     f'fill="none" stroke="{color}" '
                     f'stroke-width="{STROKE / UNIT:.4g}" '
                     f'stroke-linejoin="round" stroke-linecap="round"')
            out.append(f'<path d="{d}" {paint}/>')
    off = {"left": (-1.8, 0.45), "right": (1.8, 0.45),
           "top": (0, -1.1), "bottom": (0, 2.0)}
    for i, (pin, (a, b)) in enumerate(part.pins.items(), 1):
        out.append(f'<circle cx="{x + a:.5g}" cy="{y + b:.5g}" r="0.55" '
                   f'fill="#d85a30"/>')
        dx, dy = off[part.edge(pin)]
        far = 1.3 if sizes else 1.0
        text(x + a + far * dx, y + b + far * dy, f"{i} {pin}", color="#b0431c")
    foot = top + tall + 4.2
    text(x + part.width / 2, foot, part.name, 1.5, BLACK)
    text(x + part.width / 2, foot + (2.3 if sizes else 1.8), f"{part.width:g} × {part.height:g}")

    x += part.width + gap + 2
    for kind, wide in row:
        shape(_bodies(kind), x + wide / 2, middle)
        text(x + wide / 2, foot, kind, 1.5, BLACK)
        if sizes:
            text(x + wide / 2, foot + 2.3, "{} × {}".format(*SIZES[kind]))
        x += wide + gap
    w, h = x, foot + 3.2
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.5g} '
            f'{h:.5g}" width="{w * px:.5g}" height="{h * px:.5g}">\n'
            f'<rect width="100%" height="100%" fill="#ffffff"/>\n'
            + "\n".join(out) + "\n</svg>\n")


__all__ = ["from_svg", "load", "load_folder", "preview", "template"]
