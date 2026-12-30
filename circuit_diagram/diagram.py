"""The front door: one object that carries a figure from netlist to SVG.

Everything below this module is layered -- parse the netlist, parse the
placement, cross-check the two, lay out primitives, emit SVG -- and a caller
who just wants a figure should not have to know that, nor which module holds
which verb. :class:`Diagram` runs the pipeline; :func:`draw` is the one-liner.

Art is never a parameter here. Corner rounding, stroke widths, the palette,
where a lead stops: all fixed in ``style.py`` and ``symbols.py``, documented in
``docs/art.md``. What a caller does choose is content (``title``,
``labels``, ``annotations``) and output (``scale``, ``background``,
``validate``).
"""
from __future__ import annotations

from numbers import Real

from .export import FORMATS, check_dpi, suffix_of
from .layout import Drawing, build
from .look import OF_THE_LOOK, check_look
from .model import Circuit, parse_netlist
from .place import Placement, parse_placement
from .render import page, to_svg
from .style import SCALE
from .validate import Issue, ValidationError, raise_for


class _Unset:
    """The default of an output setting: as the figure was drawn."""

    def __repr__(self) -> str:
        return "as drawn"


AS_DRAWN = _Unset()

#: How a figure is written when nothing else was said.
_PLAIN = {"scale": None, "background": OF_THE_LOOK, "validate": True,
          "grid": False}


class Diagram:
    """One figure: a netlist, optionally a placement, and what they render to.

    ``netlist`` is the required, authoritative statement of topology -- see
    ``docs/input.md``. Where everything goes is said in one of three ways:

    * ``placement`` names every component, and those coordinates are
      authoritative -- nothing moves -- and any wires the drawing still needs
      are filled in;
    * ``arrange`` names some, as hints: their orientation, which net is above and
      their left-to-right order are kept, and the rest is laid out around them;
    * with neither the whole geometry is worked out, by the layout engine
      vendored at :mod:`circuit_diagram._engine` -- every planar circuit
      draws, and ladders and grids come out flat.

    ``.auto`` says whether the solver ran, so it is true for ``arrange`` as well
    as for no placement at all.

    ``labels`` says where single labels go and how they are set;
    ``annotations`` are anchored by component name, never by coordinate.
    ``parts`` are component types of your own (:class:`~circuit_diagram.Part`).
    ``crossing`` is how two wires that cross unjoined are drawn: ``"plain"``,
    ``"gap"`` or ``"bump"``. ``look`` is the colours of the whole figure.

    Settings:

        netlist: rows of (type, name, nodes, label)
        placement: where every part goes, {'R1': '(0,0)-(3,0)', ...}
        arrange: hints for a figure laid out for you, {'R2': 'left'}
        title: the file's title, for whoever opens it; it is not drawn
        labels: where part labels go, {'R1': 'below'} or {'R1': Label(...)}
        annotations: a list of Voltage, Current, Mesh, Note and Coupling
        text: a TextStyle for all the text in the figure
        component_scale: how dense the grid is; 2 halves the wires, symbols stay
        parts: your own parts: a list of Part or of SVG files, or a folder
        crossing: how wires cross unjoined: 'plain', 'gap' or 'bump'
        look: 'color', 'black' for print, or 'dark' for a dark page
    """

    def __init__(self, netlist, placement=None, *, arrange: dict | None = None,
                 title: str | None = None,
                 labels: dict | None = None, annotations=None, text=None,
                 component_scale: float | None = None, parts=None,
                 crossing: str | None = None, look: str | None = None,
                 **unknown) -> None:
        _refuse(unknown, Diagram.__init__)
        kept: dict = {}                         # what a file says beside it
        its_own = False                         # is the netlist the file's too?
        if placement is not None and not hasattr(placement, "keys"):
            _not_a_figure_file(placement)
            import os

            from .schematic import Loaded, load_schematic
            if not isinstance(placement, (str, os.PathLike, Loaded)):
                from .place import PlacementError
                raise PlacementError(
                    f"a placement maps each part's name to where it goes, as "
                    f"{{'R1': '(0,0)-(3,0)'}}, not a "
                    f"{type(placement).__name__}")
            # Not a mapping, so it names a schematic file. Its placement is
            # what we want; its netlist is the caller's business, and if the
            # two disagree `validate` will say so rather than this guessing.
            its_own = isinstance(placement, Loaded)
            loaded = (placement.data if its_own
                      else load_schematic(placement))
            placement = loaded["placement"]
            if parts is None:
                parts = loaded.get("parts")     # it says what they look like
            kept = loaded
        title = kept.get("title") if title is None else title
        text = kept.get("text") if text is None else text
        if component_scale is None:
            component_scale = kept.get("component_scale", 1.0)
        if crossing is None:
            crossing = kept.get("crossing", "plain")
        from .crossings import check_crossing
        check_crossing(crossing)
        if look is None:
            look = kept.get("look", "color")
        check_look(look)
        _check_scale(component_scale)
        from .at import bind
        from .box import split
        from .pinref import names_pins, resolved
        #: The placement as written, and the entries in it that name a pin:
        #: those are looked up again at each scale, and saved as written.
        self.circuit: Circuit = parse_netlist(netlist, parts)
        kept_labels = labels is None and kept.get("labels")
        kept_marks = annotations is None and kept.get("annotations")
        labels = kept_labels or labels
        annotations = _several(kept_marks or annotations)
        _check_kinds(labels, text, annotations)
        if arrange is not None:
            _check_hints(self.circuit, placement, arrange)
            placement = arrange or None
        else:
            _check_whole(self.circuit, placement)
        placement = bind(placement, self.circuit)
        self._entries = dict(placement or {})
        self._named = {n: v for n, v in self._entries.items() if names_pins(v)}
        placement, self.boxes = split(resolved(placement, self.circuit))
        #: The wires that were not written but found, by name, and what is wrong
        #: where one could not be.
        self._filled: set[str] = set()
        self._no_way: ValueError | None = None
        self._no_way_drawn: ValueError | None = None    # at component_scale
        if placement and arrange is None:
            # Every component placed: those coordinates are authoritative and
            # nothing moves. Wires are bookkeeping, so any the drawing still
            # needs are found -- and none are, if you wrote them all.
            self._wire_up(placement, kept.get("found", ()))
            self.auto = False
        elif placement:
            # Some hints. Those components are read as relations --
            # orientation, which net is above, left-to-right order -- and the
            # rest is worked out around them.
            from .autoplace import solve
            self._take_solved(solve(self.circuit, placement))
        else:
            # Nothing placed: the netlist is the whole input. This goes to
            # the vendored layout engine, which draws every planar topology
            # without exception -- see network_layout. A circuit that needs a
            # crossing raises, because crossings are not implemented.
            from .network_layout import solve
            self._take_solved(solve(self.circuit))
        if not its_own:
            # The caller's netlist need not have every part the file has. A file
            # does not hold an op-amp's own wires, so they are looked for here.
            there = {*self.circuit.components, *self.placements, *self.boxes}
            if kept_labels:
                labels = {n: v for n, v in labels.items() if n in there}
            if kept_marks:
                annotations = tuple(a for a in annotations
                                    if _anchor_of(a) in (None, *there))
        self.title = title
        self.labels = labels
        self.annotations = annotations
        self.text = text
        self.component_scale = float(component_scale)
        self.crossing = crossing
        self.look = look
        self._drawing: Drawing | None = None
        self._drawn_from = ""
        #: How the figure is written: what `draw` was given, over the usual.
        self._output: dict = dict(_PLAIN)
        self._dpi: float | None = None
        self._made = True

    #: What a caller may change on a figure that is made. It is drawn again.
    SETTINGS = ("title", "labels", "annotations", "text", "component_scale",
                "crossing", "look")

    def __setattr__(self, name: str, value) -> None:
        if (getattr(self, "_made", False) and not name.startswith("_")
                and name not in self.SETTINGS):
            from .place import did_you_mean
            if name in _RENAMED:
                raise AttributeError(f"{name} is now labels: write "
                                     f"figure.labels = ...")
            if name in self.__dict__ or name in ("netlist", "placement"):
                raise AttributeError(
                    f"a figure's {name} cannot be changed once it is made. "
                    f"Make a new figure")
            raise AttributeError(f"a figure has no setting {name!r}"
                                 f"{did_you_mean(name, self.SETTINGS)}")
        if getattr(self, "_made", False) and name in self.SETTINGS:
            value = _checked(name, value)
        super().__setattr__(name, value)

    def _wire_up(self, placement: dict, found=()) -> None:
        """Take ``placement`` as it is, and find the wires it leaves out.

        ``found`` are those in it that a saved file says were found. They stay
        while they fit, so that a file draws what it was saved from. Once a part
        in the file has been moved they do not, and are found again."""
        from .validate import problems
        from .wires import RoutingError, complete

        self.placements: dict[str, Placement] = parse_placement(
            placement, self.circuit)
        there = set(found) & set(self.placements)
        if there:
            if not problems(self.circuit, self.placements, self.boxes):
                self._filled = there
                return
            placement = {n: v for n, v in placement.items() if n not in there}
            self._entries = {n: v for n, v in self._entries.items()
                             if n not in there}
            self.placements = parse_placement(placement, self.circuit)
        try:
            extra = complete(self.circuit, self.placements, self.boxes)
        except RoutingError as error:
            self._no_way, extra = error, error.found
        self._filled = set(extra)
        if extra:
            self.placements = parse_placement(
                dict(placement) | extra, self.circuit)

    def move(self, placement: dict) -> "Diagram":
        """Put some parts of the figure somewhere else, and find its wires again.

        ``placement`` is written as for :func:`draw`, for the parts that move::

            figure = draw(netlist)
            figure.move({"R2": "(6,0)-(6,3)"}).save("fig.svg")

        Everything else stays where it is, also in a figure that was laid out for
        you, and so do the wires you wrote. The other wires are found again.
        Returns the figure. If the placement cannot be read, or a mark is on a wire
        that would be found again under another name, it is left as it was.

        Settings:

            placement: where the parts go that move, {'R2': '(6,0)-(6,3)'}
        """
        from .partial import check_words
        from .place import PlacementError, did_you_mean
        from .schematic import netlist_rows

        if not hasattr(placement, "keys"):
            raise PlacementError(
                f"move takes the parts that move, with where they go, as "
                f"{{'R1': '(0,0)-(3,0)'}}, not a {type(placement).__name__}")
        there = {**self._entries, **self.placements}
        for name in placement:
            if name not in there:
                raise PlacementError(f"there is no {name!r} in the figure"
                                     f"{did_you_mean(name, there)}")
        if check_words(self.circuit, dict(placement)):
            raise PlacementError("move takes points, as '(0,0)-(3,0)'; 'left' and "
                                 "'right' are for a figure that is laid out")
        entries = {n: v for n, v in self._entries.items() if n not in self._filled}
        moved = Diagram(netlist_rows(self.circuit), {**entries, **placement},
                        component_scale=self.component_scale,
                        parts=[t.art for t in self.circuit.types.values()])
        self._check_marks_on(moved)
        for name in ("placements", "boxes", "auto", "_entries", "_named",
                     "_filled", "_no_way", "_drawing"):
            self.__dict__[name] = moved.__dict__[name]
        return self

    def _check_marks_on(self, moved: "Diagram") -> None:
        """Refuse a move that takes away a wire a mark is on, or names."""
        from .annotate import AnnotationError
        from .pinref import Resolver
        from .place import PlacementError

        names = Resolver(moved._entries, moved.circuit)
        for mark in _several(self.annotations):
            on = _anchor_of(mark)
            lost = on if on in self.placements and on not in moved.placements \
                else None
            try:
                _scaled_note(mark, 1.0, names)
            except PlacementError:
                lost = getattr(mark, "at", None) or getattr(mark, "centre", None)
            if lost is not None:
                raise AnnotationError(
                    f"a {type(mark).__name__} is on {lost!r}, a wire that was found "
                    f"for you, and after the move that wire is found again under "
                    f"another name. Take the mark off first, or write the wire in "
                    f"the placement, under a name of your own")

    def _take_solved(self, solved: dict) -> None:
        """Use a geometry that was worked out. A pinned component may have
        moved, so names now mean where things are, not where they were put.

        The solvers give a ground its stem as a segment. It is hung from its
        point instead, as one placed by hand is, so the stem stays full length
        at any scale and a saved file holds only the point."""
        from .network_layout import lead_out
        solved = lead_out(self.circuit, solved)
        solved = {n: text.split(")-(")[0] + ")"
                  if ")-(" in text and n in self.circuit.components
                  and self.circuit[n].type.hang else text
                  for n, text in solved.items()}
        self.placements = parse_placement(solved, self.circuit)
        self._entries, self._named = dict(solved), {}
        self._filled = {n for n in solved if n not in self.circuit.components}
        self.auto = True

    # --- checking ----------------------------------------------------------

    def problems(self) -> list[Issue]:
        """Every disagreement between the netlist and the placement, at once.

        Empty when they match. Never raises, so a caller can report and decide
        -- see :meth:`check` for the strict form.
        """
        from .validate import problems
        found = problems(self.circuit, self.placements, self.boxes)
        if self._no_way is not None:
            # Said instead of the pieces the net is in, which follow from it.
            # It follows itself from two nets that are drawn joined.
            found = [i for i in found if i.kind != "split"]
            if not any(i.kind in ("short", "overlap") for i in found):
                found.insert(0, Issue("no way", str(self._no_way)))
        if found or self.component_scale == 1.0 or not self.placements:
            return found
        # The art keeps its size while the grid shrinks under it, so a figure
        # can be right as written and wrong as drawn.
        at = f"at component_scale={self.component_scale:g}: "
        try:
            placements, _annotations, dress = self._drawn()
        except ValueError as error:
            return [Issue("scale", at + str(error))]
        if self._no_way_drawn is not None:
            return [Issue("scale", at + str(self._no_way_drawn))]
        return [Issue(issue.kind, at + issue.message) for issue in
                problems(self.circuit, placements, dress["boxes"])]

    def check(self) -> None:
        """Raise :class:`ValidationError` if the drawing contradicts the
        netlist, or :class:`RoutingError` if all that is wrong is a wire that no
        way was found for."""
        found = self.problems()
        if [i.kind for i in found] == ["no way"]:
            raise self._no_way
        raise_for(found)

    # --- rendering ---------------------------------------------------------

    def build(self) -> Drawing:
        """Positioned primitives, junction dots, labels and corner geometry.

        Cached until something it is drawn from is changed: the layout is
        deterministic, and callers reach for it to report what was drawn
        (``len(drawing.items)``) or skipped.
        """
        now = repr((self.labels, self.annotations, self.text,
                    self.component_scale, self.crossing))
        if self._drawing is None or self._drawn_from != now:
            self._require_placement()
            _check_kinds(self.labels, self.text, _several(self.annotations))
            placements, annotations, dress = self._drawn()
            self._drawing = build(self.circuit, placements, self.labels,
                                  annotations, **dress)
            self._drawn_from = now
        return self._drawing

    def _drawn(self):
        """What is actually drawn: the placement at ``component_scale``.

        ``self.placements`` stays in the caller's coordinates, which validation,
        the sketch and the schematic file all use. Only the drawing shrinks the
        grid -- and with it every coordinate an annotation carries.
        """
        dress = {"text": self.text, "boxes": self.boxes,
                 "crossing": self.crossing}
        from .pinref import Resolver
        self._no_way_drawn = None
        k = self.component_scale
        f = 1.0 / k
        names = Resolver(self._entries, self.circuit, f)
        annotations = tuple(_scaled_note(a, f, names)
                            for a in self.annotations)
        if k == 1.0:
            return self.placements, annotations, dress
        from .place import scaled
        named = {n: names.entry(v, n) for n, v in self._named.items()}
        placed = self.placements
        # Wires that were filled in to reach an op-amp or a switch are filled
        # in again, since the pins they reach do not move with the grid.
        refill = self._filled and any(p.spec is not None
                                      for p in placed.values())
        if refill:
            placed = {n: p for n, p in placed.items() if n not in self._filled}
        placements = scaled(placed, self.circuit, f, named)
        if refill:
            from .wires import RoutingError, complete
            boxes = {n: named.get(n) or b.scaled(f) for n, b in self.boxes.items()}
            try:
                extra = complete(self.circuit, placements, boxes)
            except RoutingError as error:       # `problems` says so
                self._no_way_drawn, extra = error, error.found
            placements |= parse_placement(extra, self.circuit)
        dress["boxes"] = {n: named.get(n) or b.scaled(f)
                          for n, b in self.boxes.items()}
        return placements, annotations, dress

    def svg(self, *, scale: float | None = AS_DRAWN,
            background: str | None = AS_DRAWN, validate: bool = AS_DRAWN,
            grid: bool = AS_DRAWN) -> str:
        """The SVG document, as a string.

        A setting that is left out is as :func:`draw` was given it.

        ``scale`` is SVG user units per grid unit and so sets the output's pixel
        size. The art is fixed in grid units, so at any ``component_scale`` a
        component comes out the same size -- only the wires shorten.
        ``background`` is the look's own when left out: white, or dark grey for
        ``look="dark"``. Pass ``None`` for a transparent document.
        ``validate=False`` renders anyway when the netlist and the placement
        disagree, which is occasionally what you want (a deliberately dangling
        stub, say). ``grid=True`` puts a numbered coordinate grid behind the
        figure, in the coordinates the placement was written in; for the names
        of the wires and pins as well, see :meth:`sketch`.

        Settings:

            scale: size of one grid unit in the file, 54 unless given
            background: page colour, or None for transparent
            validate: False draws even if the drawing does not match the netlist
            grid: True puts numbered coordinates behind the figure
        """
        given = {"scale": scale, "background": background,
                 "validate": validate, "grid": grid}
        return self._on(None, **{**self._output, **{
            k: v for k, v in given.items() if v is not AS_DRAWN}})

    def _page(self, grid: bool = False) -> tuple[float, float, float, float]:
        """The corners of the sheet the figure takes, in drawn units."""
        self._require_placement()
        return page(self.circuit, self._drawn()[0], self.build(), grid)

    def _on(self, sheet, *, scale=None, background=OF_THE_LOOK, validate=True,
            grid=False) -> str:
        """:meth:`svg`, on a ``sheet`` that may be larger than it needs."""
        self._require_placement()
        if scale is None:
            scale = SCALE
        elif (isinstance(scale, bool) or not isinstance(scale, Real)
                or not 0 < scale < float("inf")):
            raise ValueError(
                f"scale must be a positive number, the SVG units to one grid "
                f"unit ({SCALE:g} when left out), got {scale!r}")
        if validate:
            self.check()
        placements, annotations, dress = self._drawn()
        return to_svg(self.circuit, placements, scale=scale,
                      title=self.title, validate=False,
                      background=background, look=self.look, labels=self.labels,
                      annotations=annotations,
                      grid=self.component_scale if grid else None,
                      sheet=sheet, **dress)

    def sketch(self, path=None, **kw) -> str:
        """The layout view: the *placement* you wrote, not what it draws.

        On a numbered grid, every wire by name, every component as a box with
        its pins on it, every net tagged, and whatever :meth:`problems` reports
        captioned underneath. Unlike
        :meth:`svg` it never validates and never raises, because the placement
        worth looking at is usually the one that does not validate.

        Settings:

            path: a file to write it to as well, 'sketch.svg'
            kw: scale, the size of one grid unit
        """
        from .sketch import sketch
        if path is not None:
            _check_file_type(path, drawn=False)
        out = sketch(self.circuit, self.placements, title=self.title,
                     boxes=self.boxes,
                     issues=None if self._no_way is None else self.problems(),
                     **{"generated": set() if self.auto else self._filled, **kw})
        if path is not None:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(out)
        return out

    def save(self, path, *, dpi: float | None = AS_DRAWN, **kw) -> Drawing:
        """Write the picture to ``path``, as what its ending says: ``.svg``,
        ``.pdf`` or ``.png``. Returns the :class:`Drawing`, so the caller can
        report what was drawn or skipped. Takes :meth:`svg`'s keywords; one left
        out is as :func:`draw` was given it.

        The size on the page is the same in all three. ``dpi`` is how finely a
        PNG is made, 300 dots to the inch unless given.

        Settings:

            path: the file to write, 'fig.svg', 'fig.pdf' or 'fig.png'
            dpi: dots to the inch, for a PNG
            kw: the settings of svg()
        """
        from .export import write
        _check_file_type(path)
        if dpi is AS_DRAWN:
            dpi = self._dpi
        else:
            check_dpi(dpi, path)
        svg = self.svg(**kw)            # first: if it raises, the old file stays
        write(svg, path, dpi)
        return self.build()

    # --- on screen ---------------------------------------------------------

    def _repr_svg_(self) -> str:
        """The picture, for a notebook: Jupyter calls this when a figure is a
        cell's last value."""
        return self.svg()

    def show(self, *, sketch: bool = False, **kw) -> None:
        """Show the figure, without saving it.

        In a notebook it appears under the cell. Anywhere else it opens in the
        web browser, from a file in the system's temporary folder. Takes
        :meth:`svg`'s keywords; one left out is as :func:`draw` was given it.
        ``sketch=True`` shows the layout view instead, and takes
        :meth:`sketch`'s.

        Settings:

            sketch: True shows the layout view instead
            kw: the settings of svg(), or of sketch()
        """
        from .screen import show
        show(self.sketch(**kw) if sketch else self.svg(**kw), self.title)

    # --- as a file ---------------------------------------------------------

    def schematic(self) -> dict:
        """This figure as a JSON-ready dict: circuit, geometry and labels.

        Everything needed to draw it again, so it survives the process that
        made it. See :mod:`circuit_diagram.schematic` for the format.
        """
        from .schematic import to_schematic
        return to_schematic(self)

    def save_schematic(self, path, *, validate: bool = AS_DRAWN) -> dict:
        """Write :meth:`schematic` to ``path``. Returns what it wrote.

        A drawing that does not match its netlist is not written, as
        :meth:`save` does not write one. ``validate=False`` writes it as it is,
        to go on with later.

        Settings:

            path: the file to write, 'fig.json'
            validate: False saves even if the drawing does not match the netlist
        """
        from .schematic import write_schematic
        if validate is AS_DRAWN:
            validate = self._output["validate"]
        if validate:
            try:
                self.check()
            except ValidationError as error:
                raise ValidationError(
                    f"{error}\nNothing was written. To save an unfinished "
                    f"drawing, write validate=False") from None
            self.build()                        # its labels can be typeset
        data = self.schematic()
        write_schematic(path, data)
        return data

    # --- internal ----------------------------------------------------------

    def _require_placement(self) -> None:
        if self.placements:
            return
        names = ", ".join(c.name for c in self.circuit.placeable)
        raise ValueError(
            f"nothing to draw: no placement was given, so none of "
            f"{names or 'the netlist'} has any geometry. Pass a placement "
            f"mapping each component name to a segment, e.g. "
            f"{{'R1': '(0,0)-(0,3)'}} -- see docs/input.md."
        )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"<Diagram {len(self.circuit.components)} components, "
                f"{len(self.placements)} placed>")


#: What a figure is not written as, so that a name ending in one is a mistake.
_NOT_WRITTEN = (".jpg", ".jpeg", ".gif", ".eps", ".ps", ".tif", ".tiff", ".bmp",
                ".webp")


def _check_file_type(path, drawn: bool = True) -> None:
    """Refuse a file name that promises a format this does not write. The layout
    view, which is not ``drawn``, is an SVG and nothing else."""
    import os
    name, suffix = os.fspath(path), suffix_of(path)
    if suffix == ".json":
        raise ValueError(
            f"{name!r}: a figure is written as a picture, and a .json "
            f"file is a schematic. To write one, use "
            f"schematic_path={name!r}")
    if not drawn and suffix in (*FORMATS, *_NOT_WRITTEN):
        raise ValueError(f"{name!r}: the layout view is written as SVG only. "
                         f"Name it .svg")
    if suffix in _NOT_WRITTEN:
        raise ValueError(
            f"{name!r}: a figure is written as .svg, .pdf or .png, not as "
            f"{suffix}. A .png is as sharp and goes in the same places")


def _check_folder(path) -> None:
    """Refuse a path whose folder is not there."""
    import os
    folder = os.path.dirname(os.fspath(path))
    if folder and not os.path.isdir(folder):
        raise FileNotFoundError(
            f"cannot write {os.fspath(path)!r}: there is no folder {folder!r}. "
            f"Make it first")
    if os.path.isdir(path):
        raise IsADirectoryError(
            f"cannot write {os.fspath(path)!r}: it is a folder. Add a file name")


def _not_a_figure_file(placement) -> None:
    """Say so when the placement is the name of a figure to write.

    ``draw(netlist, "fig.svg")`` reads naturally and is wrong: the second
    argument is the placement, and a file name there means a schematic.
    """
    import os
    try:
        name = os.fspath(placement)
    except TypeError:
        return
    suffix = os.path.splitext(name)[1].lower()
    if suffix in (".svg", *FORMATS, *_NOT_WRITTEN):
        from .place import PlacementError
        raise PlacementError(
            f"{name!r} was given as the placement, which is the second "
            f"argument. To write the figure there, name the argument: "
            f"path={name!r}")


def _check_whole(circuit, placement) -> None:
    """A placement is exact, so it has every component, and points for each."""
    from difflib import get_close_matches

    from .partial import is_word
    from .place import PlacementError
    if not placement:
        return
    from .box import Box
    from .place import spec_kinds
    for name, value in placement.items():
        if isinstance(value, Box) and name in circuit.components:
            raise PlacementError(
                f"{name}: a network box is not a part, and {name!r} is one in the "
                f"netlist. Give the box a name of its own")
    by_hand = [n for n, v in placement.items()
               if isinstance(v, (Box, *spec_kinds().values()))]
    hints = (f"A figure with {by_hand[0]} in it is not laid out for you"
             if by_hand else
             "To say only where some parts go, and have the rest laid out round "
             "them, write arrange= in place of placement=")
    worded = [n for n, v in placement.items() if is_word(v)]
    if worded:
        raise PlacementError(
            f"{worded[0]}: {placement[worded[0]]!r} is not a point, and a "
            f"placement says exactly where a part goes. {hints}")
    missing = [c.name for c in circuit.placeable if c.name not in placement]
    if not missing:
        return
    strangers = [n for n in placement if n not in circuit.components]
    lowered = {n.lower(): n for n in strangers}
    typed = []
    for name in missing:
        near = lowered.get(name.lower()) or next(iter(
            get_close_matches(name, strangers, n=1, cutoff=0.75)), None)
        if near is not None:
            typed.append(f"{near!r} is not in the netlist -- did you mean "
                         f"{name!r}? ")
    raise PlacementError(
        f"{', '.join(missing)} {'is' if len(missing) == 1 else 'are'} not in the "
        f"placement, which needs every part. {''.join(typed)}{hints}")


def _check_hints(circuit, placement, arrange) -> None:
    """Hints are for a figure that is laid out, and name components only."""
    from .place import PlacementError, did_you_mean, spec_kinds
    if not hasattr(arrange, "keys"):
        raise PlacementError(
            f"arrange maps some parts' names to a hint each, as {{'R2': 'left'}} "
            f"or {{'R1': '(0,0)-(3,0)'}}, not a {type(arrange).__name__}")
    if placement:
        raise PlacementError(
            "a figure is either placed or laid out: give placement= with every "
            "part, or arrange= with a few hints, not both")
    from .box import Box
    from .partial import is_word
    for name, value in arrange.items():
        if isinstance(value, Box):
            raise PlacementError(
                f"arrange: {name} is a network box, and a figure with one is not "
                f"laid out for you. Place every part, with placement=")
        if name not in circuit.components:
            raise PlacementError(
                f"arrange: {name!r} is not in the netlist, and the wires are laid "
                f"out too, so they take no hints"
                f"{did_you_mean(name, circuit.components)}")
        if isinstance(value, str) and value.strip().isalpha() and not is_word(value):
            raise PlacementError(
                f"arrange: {name}: {value!r} is not a hint. Write 'left' or "
                f"'right' for an edge, or two points for how it stands, as "
                f"'(0,0)-(0,3)'")
        if isinstance(value, tuple(spec_kinds().values())):
            raise PlacementError(
                f"arrange: {name} is placed by {type(value).__name__}(...), and "
                f"a figure with one is not laid out for you. Place every part, "
                f"with placement=")


#: Settings that have another name now, and how to write them.
_RENAMED = {
    "label_sides": "labels={'R1': 'below'}",
    "label_offsets": "labels={'R1': Label(offset=(0, 0.2))}, or offset= on the "
                     "mark whose label it moves",
    "label_styles": "labels={'R1': Label(style=TextStyle(color='red'))}",
}


def _refuse(unknown: dict, function) -> None:
    """Say what is wrong with a keyword that is not one."""
    from inspect import signature
    from .place import did_you_mean
    for name in unknown:
        if name in _RENAMED:
            raise TypeError(f"{name}= is now labels=: write {_RENAMED[name]}")
        known = [p for p in signature(function).parameters
                 if p not in ("self", "unknown")]
        raise TypeError(f"there is no setting {name!r}"
                        f"{did_you_mean(name, known)}")


def _anchor_of(mark) -> str | None:
    """The name a mark hangs on, if it hangs on one."""
    return next((getattr(mark, field) for field in
                 ("component", "segment", "relation") if hasattr(mark, field)),
                None)


def _check_scale(value) -> None:
    if (isinstance(value, bool) or not isinstance(value, Real)
            or not 0 < value < float("inf")):
        raise ValueError(f"component_scale must be a positive number, got {value!r}")


def _checked(name: str, value):
    """A setting changed on a figure that is made, held to the same rules."""
    from .crossings import check_crossing

    if name == "component_scale":
        _check_scale(value)
        return float(value)
    if name == "annotations":
        value = _several(value)
    if name in ("labels", "text", "annotations"):
        _check_kinds(**{"labels": None, "text": None, "annotations": (),
                        name: value})
    elif name == "crossing":
        check_crossing(value)
    elif name == "look":
        check_look(value)
    return value


def _check_kinds(labels, text, annotations) -> None:
    """Refuse a setting that is not the kind of thing it takes.

    Only the kind is looked at. What was meant instead is not guessed: every
    message shows one example of how it is written.
    """
    from .annotate import AnnotationError
    from .text import Label, LabelError, TextStyle

    def style(value, where: str) -> None:
        if value is not None and not isinstance(value, TextStyle):
            raise LabelError(f"{where} must be a TextStyle, not {value!r}. For "
                             f"example: TextStyle(color='red', size=0.5)")

    style(text, "text=")
    if labels is not None:
        if not hasattr(labels, "items"):
            raise LabelError(f"labels= maps a part's name to where its label "
                             f"goes, not {labels!r}. For example: "
                             f"labels={{'R1': 'below'}}")
        for name, value in labels.items():
            style(Label.of(name, value).style, f"{name}: a label's style")
    for mark in annotations:
        if not hasattr(mark, "draw"):
            raise AnnotationError(
                f"annotations= takes a list of marks, and {mark!r} is not one. "
                f"For example: annotations=[Voltage('R1', 'v')]")
        style(getattr(mark, "style", None),
              f"{type(mark).__name__}: a mark's style")


def _several(annotations) -> tuple:
    """The annotations as a tuple; one given alone is a list of one."""
    if annotations is None:
        return ()
    if isinstance(annotations, str):
        return (annotations,)
    try:
        return tuple(annotations)
    except TypeError:
        return (annotations,)


def _scaled_note(note, f: float, names):
    """An annotation with every grid position it carries multiplied by ``f``,
    and any pin its point names looked up.

    A mesh centre, a note's point and a voltage column's ``distance`` are places
    on the grid, so they move with it; everything else is art, or a name.
    """
    from dataclasses import replace

    from .annotate import Mesh, Note
    from .place import parse_point

    for kind, field in ((Mesh, "centre"), (Note, "at")):
        if isinstance(note, kind):
            where = f"{kind.__name__}.{field}"
            p = parse_point(names.entry(getattr(note, field), where), where)
            return replace(note, **{field: (p.x, p.y)})
    if getattr(note, "distance", None) is not None:
        return replace(note, distance=note.distance * f)
    return note


def draw(netlist, placement=None, path=None, *, arrange: dict | None = None,
         title: str | None = None,
         labels: dict | None = None, annotations=None, text=None,
         component_scale: float | None = None, parts=None,
         crossing: str | None = None, look: str | None = None,
         schematic_path=None, scale: float | None = None,
         background: str | None = OF_THE_LOOK, validate: bool = True,
         grid: bool = False, dpi: float | None = None, **unknown) -> Diagram:
    """Render a circuit, and write whichever outputs you name.

    There are two, and they are independent -- ask for either or both::

        draw(netlist, path="fig.svg")                            # the figure
        draw(netlist, schematic_path="fig.json")                 # the file
        draw(netlist, path="fig.svg", schematic_path="fig.json") # both

    ``schematic_path`` writes the circuit *and* its geometry, so a worked-out
    placement can be kept, edited and drawn again rather than being recomputed
    every time -- see :mod:`circuit_diagram.schematic`.

    With neither, nothing is written, and the figure can still be seen: it is
    drawn under a notebook cell that ends with it, and :meth:`Diagram.show`
    opens it from a script.

    Returns the :class:`Diagram` in every case, so the figure stays available::

        d = draw(netlist, placement, "figure.svg", title="Figure 1")
        print(len(d.build().items), "symbols")

    For the SVG as a string, use ``Diagram(...).svg()``.

    Settings:

        netlist: rows of (type, name, nodes, label)
        placement: where every part goes, {'R1': '(0,0)-(3,0)', ...}
        path: the picture to write, 'fig.svg', 'fig.pdf' or 'fig.png'
        arrange: hints for a figure laid out for you, {'R2': 'left'}
        title: the file's title, for whoever opens it; it is not drawn
        labels: where part labels go, {'R1': 'below'} or {'R1': Label(...)}
        annotations: a list of Voltage, Current, Mesh, Note and Coupling
        text: a TextStyle for all the text in the figure
        component_scale: how dense the grid is; 2 halves the wires, symbols stay
        parts: your own parts: a list of Part or of SVG files, or a folder
        crossing: how wires cross unjoined: 'plain', 'gap' or 'bump'
        look: 'color', 'black' for print, or 'dark' for a dark page
        schematic_path: the editable file to write, 'fig.json'
        scale: size of one grid unit in the file, 54 unless given
        background: page colour, or None for transparent
        validate: False draws even if the drawing does not match the netlist
        grid: True puts numbered coordinates behind the figure
        dpi: dots to the inch, for a PNG; 300 unless given
    """
    _refuse(unknown, draw)
    check_dpi(dpi, path)
    # Before the layout, which may take a while, rather than after it.
    if path is not None:
        _check_file_type(path)
        _check_folder(path)
    if schematic_path is not None:
        _check_folder(schematic_path)
    diagram = Diagram(netlist, placement, arrange=arrange, title=title,
                      labels=labels, annotations=annotations, text=text,
                      component_scale=component_scale, parts=parts,
                      crossing=crossing, look=look)
    diagram._output = dict(scale=scale, background=background,
                           validate=validate, grid=grid)
    diagram._dpi = dpi
    if path is not None:
        diagram.save(path)
    if schematic_path is not None:
        diagram.save_schematic(schematic_path)
    return diagram
