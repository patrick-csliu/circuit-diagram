"""MkDocs hooks: draw the pictures from the code that is shown.

A code block whose fence says ``draw`` is run when the site is built, and the
figure it writes is put above it::

    ```python draw
    from circuit_diagram import draw
    ...
    draw(netlist, path="divider.svg")
    ```

So a picture cannot fall out of step with its code, and an example that stops
working stops the build. A ``row`` block holds a single netlist row and is drawn
as one component.

To show what an option does, a ``base`` block (a ``draw`` block that names its
``netlist`` and ``placement``) is followed by ``compare`` blocks. Each line of
one is drawn on the base circuit, side by side with the others::

    ```python compare
    Voltage('R1', 'v', side='above')
    Voltage('R1', 'v', side='below')
    ```

A line holds annotations; settings of ``draw``; a netlist row, which replaces the
base's row of that name or is added; or a mapping of names to places, which does
the same to the placement. Options longer than a line are parted by blank lines.

``step`` blocks are one session, run in order down the page as a reader would.
Each shows the figures it writes, if any, and what it prints.

A block that opens ` ```xml diode.svg ` is a file of that name, there for every
block on the page to load. ``<!-- sizes -->`` becomes a picture of the built-in
symbols beside a part, at one scale.

``<!-- concept: name -->`` becomes that figure of ``docs_figures.py``: an idea
drawn, with no code shown for how.

``<!-- gallery -->`` becomes a card for every figure on the
gallery pages.
"""
from __future__ import annotations

import contextlib
import io
import os
import re
import tempfile
from dataclasses import dataclass
from html import escape
from pathlib import Path

#: Pages whose figures make up the gallery's front page, in order.
GALLERY = ("basic", "placing", "labels", "opamps", "switches", "coupling",
           "sources", "parts")

_FENCE = re.compile(r"^```python (draw|row|base|compare|step)\n(.*?)^```$", re.S | re.M)
_FILE = re.compile(r"^```xml (\S+\.svg)\n(.*?)^```$", re.S | re.M)
_CONCEPT = re.compile(r"<!-- concept: ([\w-]+) -->")
_HEADING = re.compile(r"^##+ (.+)$", re.M)


@dataclass(frozen=True)
class Example:
    """One drawn code block on one page."""

    page: str                   # "gallery/basic"
    title: str                  # the heading it stands under
    name: str                   # "divider.svg"
    code: str
    svg: str

    @property
    def uri(self) -> str:
        return f"figures/{self.page.replace('/', '-')}-{self.name}"


@dataclass(frozen=True)
class Block:
    """One fenced block that is run: its figures, and what it printed."""

    kind: str
    code: str
    figures: tuple[Example, ...]
    printed: str = ""


def _put(files: dict[str, str], folder: Path) -> None:
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")


def run(code: str, files: dict[str, str] | None = None
        ) -> tuple[str, str, dict]:
    """Run an example as a reader would.

    Returns the figure's name, its SVG and the names the example defined.
    """
    names = {"__name__": "__main__"}
    with tempfile.TemporaryDirectory() as folder:
        _put(files or {}, Path(folder))
        written, _printed = run_step(code, names, Path(folder), files or {})
    if len(written) != 1:
        raise ValueError(f"an example must write one figure, not "
                         f"{len(written)}:\n{code}")
    return *written[0], names


def run_step(code: str, names: dict, folder: Path, given=()):
    """Run one block in `folder`, with and into `names`.

    Returns the figures it wrote, as (file name, SVG) in the order the code
    names them, and what it printed. ``given`` are files the page put there.
    """
    for old in folder.glob("*.svg"):
        if old.name not in given:
            old.unlink()
    home, printed = os.getcwd(), io.StringIO()
    os.chdir(folder)                    # an example writes where it is run
    try:
        with contextlib.redirect_stdout(printed):
            exec(compile(code, "<example>", "exec"), names)
    finally:
        os.chdir(home)
    written = sorted((f for f in folder.glob("*.svg") if f.name not in given),
                     key=lambda f: code.find(f.name))
    return ([(f.name, f.read_text(encoding="utf-8")) for f in written],
            printed.getvalue())


def run_row(code: str) -> tuple[str, str]:
    """Draw one netlist row on its own."""
    from circuit_diagram import Diagram
    row = eval(code)                            # our own docs, not input
    points = 1 if len(row[2]) == 1 else 2
    figure = Diagram([row], {row[1]: "(0,0)" if points == 1 else "(0,0)-(2,0)"})
    # `V` and `v` are different parts and the same file name on Windows.
    kind = row[0] if row[0].islower() else row[0] + "-upper"
    return f"{kind}.svg", figure.svg()


def options(code: str) -> list[str]:
    """A ``compare`` block's options: its lines, or its paragraphs if it has any."""
    code = code.strip("\n")
    return re.split(r"\n\n+", code) if "\n\n" in code else code.split("\n")


def run_option(base: dict, option: str) -> str:
    """Draw one option of a ``compare`` block on the base circuit."""
    import circuit_diagram
    from circuit_diagram.style import BOX_GREY

    def figure(*given, **settings):
        rows = {row[1]: row for row in given if isinstance(row, tuple)}
        netlist = [rows.pop(row[1], row) for row in base["netlist"]]
        placement = base.get("placement")
        for places in given:
            if isinstance(places, dict):
                placement = {**(placement or {}), **places}
        settings.setdefault("placement", placement)
        settings.setdefault("parts", base.get("parts"))
        drawn = {row[1] for row in [*netlist, *rows.values()]}
        settings["label_sides"] = {
            **{n: side for n, side in base.get("label_sides", {}).items()
               if n in drawn}, **settings.get("label_sides", {})}
        output = {name: settings.pop(name) for name in
                  ("scale", "background", "grid", "validate") if name in settings}
        return circuit_diagram.Diagram(
            netlist + list(rows.values()),
            annotations=[g for g in given if not isinstance(g, (tuple, dict))],
            **settings).svg(**output)

    return eval(f"_figure({option}\n)", {**vars(circuit_diagram),
                                       "BOX_GREY": BOX_GREY,
                                       "_figure": figure})


def blocks(page: str, markdown: str) -> list[Block]:
    """Run every block on a page, in order."""
    out, base, session, count = [], None, {"__name__": "__main__"}, 0
    files = dict(_FILE.findall(markdown))
    with tempfile.TemporaryDirectory() as folder:
        _put(files, Path(folder))
        for match in _FENCE.finditer(markdown):
            kind, code = match.groups()
            above = _HEADING.findall(markdown[:match.start()])
            title, printed = above[-1] if above else page, ""
            if kind == "compare":
                if base is None:
                    raise ValueError(f"{page}: a compare block needs a base first")
                drawn = [(f"option-{count + i}.svg", option, run_option(base, option))
                         for i, option in enumerate(options(code))]
            elif kind == "step":
                written, printed = run_step(code, session, Path(folder),
                                            files)
                drawn = [(f"{len(out)}-{name}", name, svg) for name, svg in written]
            elif kind == "row":
                name, svg = run_row(code)
                drawn = [(name, title, svg)]
            else:
                name, svg, names = run(code, files)
                drawn = [(name, title, svg)]
                if kind == "base":
                    base = names
            count += len(drawn)
            out.append(Block(kind, code, tuple(
                Example(page, label, name, code, svg)
                for name, label, svg in drawn), printed))
    names = [e.name for block in out for e in block.figures]
    if len(set(names)) != len(names):
        raise ValueError(f"{page}: two examples write the same file name")
    return out


def examples(page: str, markdown: str) -> list[Example]:
    """Every figure drawn on a page, in order."""
    return [e for block in blocks(page, markdown) for e in block.figures]


def sizes() -> str:
    """Our own symbols and the page's diode at one scale, drawn from the symbols
    themselves so that it cannot go out of date."""
    from circuit_diagram.part import Part
    from circuit_diagram.part_svg import preview

    diode = Part.load(Path(__file__).parent / "examples/parts/diode.svg",
                      name="your-part")
    return preview(diode, ("R", "C", "L", "square", "V", "v"), sizes=True)


def _concept_figures() -> dict:
    import sys

    here = str(Path(__file__).parent)
    if here not in sys.path:                    # MkDocs loads this by its path
        sys.path.insert(0, here)
    import docs_figures
    return docs_figures.FIGURES


def concepts() -> dict[str, str]:
    """Every concept figure, drawn."""
    return {name: make() for name, make in _concept_figures().items()}


def concept_says(name: str) -> str:
    """What a concept figure shows, for a reader who cannot see it."""
    known = _concept_figures()
    if name not in known:
        raise ValueError(f"there is no concept figure {name!r} in "
                         f"docs_figures.py; there are {', '.join(known)}")
    return known[name].__doc__.strip().split("\n")[0]


# --- MkDocs -----------------------------------------------------------------

_drawn: dict[str, list[Block]] = {}


def on_files(files, config):
    """Draw everything first, so that the front page can show it all."""
    from mkdocs.structure.files import File

    _drawn.clear()
    for file in list(files.documentation_pages()):
        page = os.path.splitext(file.src_uri)[0]
        found = blocks(page, Path(file.abs_src_path).read_text(encoding="utf-8"))
        if found:
            _drawn[page] = found
        for example in (e for block in found for e in block.figures):
            files.append(File.generated(config, example.uri, content=example.svg))
    files.append(File.generated(config, "figures/sizes.svg", content=sizes()))
    for name, svg in concepts().items():
        files.append(File.generated(config, f"figures/concept-{name}.svg",
                                    content=svg))
    return files


#: Pages that have moved, and where to.
MOVED = {"input": "netlist", "validation": "troubleshooting"}


def on_post_build(config):
    """Leave a page at each old address that sends the reader on."""
    for old, new in MOVED.items():
        folder = Path(config["site_dir"], old)
        folder.mkdir(exist_ok=True)
        (folder / "index.html").write_text(
            f'<!DOCTYPE html>\n<meta charset="utf-8">\n<title>Moved</title>\n'
            f'<meta http-equiv="refresh" content="0; url=../{new}/">\n'
            f'<a href="../{new}/">This page has moved.</a>\n', encoding="utf-8")


def on_page_markdown(markdown, page, config, files):
    here = os.path.splitext(page.file.src_uri)[0]
    up = "../" * here.count("/")

    # In the repository these pages link to code; the site does not carry it.
    markdown = re.sub(r"^\[← documentation index\]\(index\.md\)\n", "",
                      markdown, flags=re.M)
    markdown = markdown.replace("(../README.md)", "(index.md)")
    markdown = re.sub(r"\[([^\]]+)\]\(\.\./(?:figures|examples)/[^)]*\)", r"\1",
                      markdown)

    # A link written as its file name reads better as the page's title.
    def titled(match):
        path = Path(config["docs_dir"], *here.split("/")[:-1], match.group(1))
        if not path.is_file():
            return match.group(0)
        title = path.read_text(encoding="utf-8").split("\n", 1)[0].lstrip("# ")
        return f"[{title}]({match.group(1)}"

    markdown = re.sub(r"\[([\w-]+\.md)\]\(\1", titled, markdown)

    drawn = iter(_drawn.get(here, ()))

    def picture(match):
        block = next(drawn)
        if block.kind == "compare":
            return _side_by_side(block.figures, up, "python")
        code = f"```python\n{block.code}```"
        if block.kind == "step":                # the result follows the code
            if block.printed:
                code += f"\n\nIt prints:\n\n``` {{ .text .printed }}\n{block.printed.rstrip()}\n```"
            if len(block.figures) > 1:
                return f"{code}\n\n{_side_by_side(block.figures, up, 'text')}"
            return "\n\n".join([code, *(_image(e, up) for e in block.figures)])
        shown = f"{_image(block.figures[0], up)}\n\n{code}"
        if block.kind == "row":                 # picture and line side by side
            return f'<div class="part" markdown>\n\n{shown}\n\n</div>'
        return shown

    markdown = _FENCE.sub(picture, markdown)
    markdown = _FILE.sub(r'```xml title="\1"\n\2```', markdown)
    markdown = _CONCEPT.sub(
        lambda m: f"![{concept_says(m.group(1))}]({up}figures/concept-"
                  f"{m.group(1)}.svg){{ .figure .concept }}", markdown)
    markdown = markdown.replace(
        "<!-- sizes -->", f"![Built-in symbols and a part at one scale]({up}"
        f"figures/sizes.svg){{ .figure .wide }}")
    return markdown.replace("<!-- gallery -->", _cards(up))


def _image(example: Example, up: str, style: str = "") -> str:
    alt = "" if style else example.title
    return f"![{alt}]({up}{example.uri}){{ .figure{style} }}"


def _side_by_side(figures, up: str, language: str) -> str:
    """Figures in a row, each over its title, all drawn at one scale."""
    sizes = [tuple(map(float, re.search(r'viewBox="0 0 (\S+) (\S+)"', e.svg)
                       .groups())) for e in figures]
    # A card's picture is 10.5rem high and at least as wide.
    largest = max(max(size) for size in sizes)
    cards = "\n\n".join(
        f'<div class="option{" clear" if "background=None" in e.title else ""}"'
        " markdown>\n\n"
        + _image(e, up, f' style="width: {10.5 * width / largest:.2f}rem"')
        + f"\n\n```{language}\n{e.title}\n```\n\n</div>"
        for e, (width, _height) in zip(figures, sizes))
    return f'<div class="options" markdown>\n\n{cards}\n\n</div>'


def _cards(up: str) -> str:
    """A thumbnail for every figure, linked to its code."""
    from markdown.extensions.toc import slugify

    out = []
    for name in GALLERY:
        found = [e for block in _drawn.get(f"gallery/{name}", ())
                 for e in block.figures]
        cards = "".join(
            f'<a class="card" href="{name}/#{slugify(_plain(e.title), "-")}">'
            f'<img src="{up}{e.uri}" alt="" loading="lazy">'
            f'<span>{escape(_plain(e.title))}</span></a>' for e in found)
        title = {"opamps": "Op-amps", "basic": "Basic circuits",
                 "placing": "Placing parts", "labels": "Labels and marks",
                 "coupling": "Mutual inductance",
                 "sources": "Sources and boxes",
                 "parts": "Your own parts"}.get(name, name.capitalize())
        out.append(f'## [{title}]({name}.md)\n\n<div class="cards">{cards}</div>\n')
    return "\n".join(out)


def _plain(title: str) -> str:
    return title.replace("`", "")
