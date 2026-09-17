"""The front door: one object that carries a figure from netlist to SVG.

Everything below this module is layered -- parse the netlist, parse the
placement, cross-check the two, lay out primitives, emit SVG -- and a caller
who just wants a figure should not have to know that, nor which module holds
which verb. :class:`Diagram` runs the pipeline; :func:`draw` is the one-liner.

Art is never a parameter here. Corner rounding, stroke widths, the palette,
where a lead stops: all fixed in ``style.py`` and ``symbols.py``, documented in
``docs/art.md``. What a caller does choose is content (``title``,
``label_sides``, ``annotations``) and output (``scale``, ``background``,
``validate``).
"""
from __future__ import annotations

from .layout import Drawing, build
from .model import Circuit, parse_netlist
from .place import Placement, parse_placement
from .render import to_svg
from .style import SCALE
from .validate import Issue, check


class Diagram:
    """One figure: a netlist, optionally a placement, and what they render to.

    ``netlist`` is the required, authoritative statement of topology -- see
    ``docs/input.md``. ``placement`` is optional and may be partial:

    * name every component and those coordinates are authoritative -- nothing
      moves -- and any wires the drawing still needs are filled in;
    * name some of them and the rest is worked out around those, which are
      read as *relations* -- orientation, which net is above, left-to-right
      order -- rather than as literal coordinates, so a pinned component keeps
      its arrangement but may move;
    * name none and the whole geometry is worked out, by the layout engine
      vendored at :mod:`circuit_diagram._engine` -- every planar circuit
      draws, and ladders and grids come out flat.

    ``.auto`` says whether the solver ran, so it is true for a partial
    placement as well as for no placement at all.

    ``label_sides`` moves individual labels off their default side;
    ``annotations`` are anchored by component name, never by coordinate.
    """

    def __init__(self, netlist, placement=None, *, title: str | None = None,
                 label_sides: dict[str, str] | None = None,
                 annotations=()) -> None:
        if placement is not None and not hasattr(placement, "keys"):
            # Not a mapping, so it names a schematic file. Its placement is
            # what we want; its netlist is the caller's business, and if the
            # two disagree `validate` will say so rather than this guessing.
            from .schematic import load_schematic
            placement = load_schematic(placement)["placement"]
        self.circuit: Circuit = parse_netlist(netlist)
        named = set(placement or ())
        missing = [c.name for c in self.circuit.placeable if c.name not in named]
        if placement and not missing:
            # Every component placed: those coordinates are authoritative and
            # nothing moves. Wires are bookkeeping, so any the drawing still
            # needs are filled in -- and none are, if you wrote them all.
            from .wires import complete
            self.placements: dict[str, Placement] = parse_placement(
                placement, self.circuit)
            extra = complete(self.circuit, self.placements)
            if extra:
                self.placements = parse_placement(
                    dict(placement) | extra, self.circuit)
            self.auto = False
        elif placement:
            # Some of it placed. Those components are read as relations --
            # orientation, which net is above, left-to-right order -- and the
            # rest is worked out around them.
            from .autoplace import solve
            self.placements = parse_placement(
                solve(self.circuit, placement), self.circuit)
            self.auto = True
        else:
            # Nothing placed: the netlist is the whole input. This goes to
            # the vendored layout engine, which draws every planar topology
            # without exception -- see network_layout. A circuit that needs a
            # crossing raises, because crossings are not implemented.
            from .network_layout import solve
            self.placements = parse_placement(solve(self.circuit),
                                              self.circuit)
            self.auto = True
        self.title = title
        self.label_sides = label_sides
        self.annotations = tuple(annotations)
        self._drawing: Drawing | None = None

    # --- checking ----------------------------------------------------------

    def problems(self) -> list[Issue]:
        """Every disagreement between the netlist and the placement, at once.

        Empty when they match. Never raises, so a caller can report and decide
        -- see :meth:`check` for the strict form.
        """
        from .validate import problems
        return problems(self.circuit, self.placements)

    def check(self) -> None:
        """Raise :class:`ValidationError` if the drawing contradicts the
        netlist."""
        check(self.circuit, self.placements)

    # --- rendering ---------------------------------------------------------

    def build(self) -> Drawing:
        """Positioned primitives, junction dots, labels and corner geometry.

        Cached: the layout is deterministic, and callers reach for it to report
        what was drawn (``len(drawing.items)``) or skipped.
        """
        if self._drawing is None:
            self._require_placement()
            self._drawing = build(self.circuit, self.placements,
                                  self.label_sides, self.annotations)
        return self._drawing

    def svg(self, *, scale: float = SCALE, background: str | None = "#ffffff",
            validate: bool = True) -> str:
        """The SVG document, as a string.

        ``scale`` is SVG user units per grid unit and so sets the output's pixel
        size; ``background`` is white by default because the art is
        black-on-white -- pass ``None`` for a transparent document.
        ``validate=False`` renders anyway when the netlist and the placement
        disagree, which is occasionally what you want (a deliberately dangling
        stub, say).
        """
        self._require_placement()
        return to_svg(self.circuit, self.placements, scale=scale,
                      title=self.title, validate=validate,
                      background=background, label_sides=self.label_sides,
                      annotations=self.annotations)

    def sketch(self, path=None, **kw) -> str:
        """A debug view of the *placement* -- what you wrote, not what it draws.

        Every segment labelled, every endpoint marked, the grid visible, and
        whatever :meth:`problems` reports captioned underneath. Unlike
        :meth:`svg` it never validates and never raises, because the placement
        worth looking at is usually the one that does not validate.
        """
        from .sketch import sketch
        out = sketch(self.circuit, self.placements, title=self.title, **kw)
        if path is not None:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(out)
        return out

    def save(self, path, **kw) -> Drawing:
        """Write the SVG to ``path``. Returns the :class:`Drawing`, so the
        caller can report what was drawn or skipped. Takes :meth:`svg`'s
        keywords."""
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.svg(**kw))
        return self.build()

    # --- as a file ---------------------------------------------------------

    def schematic(self) -> dict:
        """This figure as a JSON-ready dict: circuit, geometry and labels.

        Everything needed to draw it again, so it survives the process that
        made it. See :mod:`circuit_diagram.schematic` for the format.
        """
        from .schematic import to_schematic
        return to_schematic(self)

    def save_schematic(self, path) -> dict:
        """Write :meth:`schematic` to ``path``. Returns what it wrote."""
        from .schematic import write_schematic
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


def draw(netlist, placement=None, path=None, *, title: str | None = None,
         label_sides: dict[str, str] | None = None, annotations=(),
         schematic_path=None, scale: float = SCALE,
         background: str | None = "#ffffff", validate: bool = True) -> Diagram:
    """Render a circuit, and write whichever outputs you name.

    There are two, and they are independent -- ask for either or both::

        draw(netlist, path="fig.svg")                            # the figure
        draw(netlist, schematic_path="fig.json")                 # the file
        draw(netlist, path="fig.svg", schematic_path="fig.json") # both

    ``schematic_path`` writes the circuit *and* its geometry, so a worked-out
    placement can be kept, edited and drawn again rather than being recomputed
    every time -- see :mod:`circuit_diagram.schematic`.

    Returns the :class:`Diagram` in every case, so the figure stays available::

        d = draw(netlist, placement, "figure.svg", title="Figure 1")
        print(len(d.build().items), "symbols")

    For the SVG as a string, use ``Diagram(...).svg()``.
    """
    diagram = Diagram(netlist, placement, title=title,
                      label_sides=label_sides, annotations=annotations)
    if path is not None:
        diagram.save(path, scale=scale, background=background,
                     validate=validate)
    if schematic_path is not None:
        diagram.save_schematic(schematic_path)
    return diagram
