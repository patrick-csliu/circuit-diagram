"""A schematic: a circuit *and* how it is drawn, in one JSON file.

The three layers a figure is made of -- netlist, placement, annotations -- are
normally passed as Python objects and exist only for the length of a call. A
schematic is those same layers written down, so a figure becomes a file you can
keep, diff, edit by hand and draw again later.

It is not a placement, and deliberately not called one. A *placement* is the
geometry mapping and nothing else; it cannot draw a circuit on its own, because
what makes ``R1`` a resistor is the netlist. A *schematic* carries both, which
is what the word means in EDA, and so is the thing that draws alone::

    draw_schematic("jpa.schematic.json", "jpa.svg")

The format is ordinary JSON with no cleverness in it:

    {
      "version": 2,
      "title": "Josephson parametric amplifier",
      "netlist": [["port", "P1", ["1", "0"], "P"],
                  ["R", "R1", ["1", "0"], "R"]],
      "placement": {"P1": "(0,0)-(0,3)", "R1": "(3,0)-(3,3)"},
      "labels": {"R1": "left"},
      "annotations": [{"kind": "voltage", "component": "R1",
                       "label": "v_1", "side": "left"}]
    }

``placement`` is **exactly** the mapping you would pass to :class:`Diagram`, so
a list and a file are interchangeable -- which is the point of writing it this
way rather than as a list of records. ``netlist`` rows are JSON arrays rather
than tuples, and ``parse_netlist`` already accepts those unchanged.

Only ``version``, ``netlist`` and ``placement`` are required. ``version`` is
checked on load so that a later format change fails by name instead of drawing
something subtly wrong.
"""
from __future__ import annotations

import json
import math
import os
import re
from dataclasses import MISSING, fields
from pathlib import Path

from .annotate import KINDS
from .model import Circuit

#: Bumped only for a change an old reader could not survive. Adding an optional
#: key is not such a change.
SCHEMATIC_VERSION = 2

_REQUIRED = ("netlist", "placement")


class SchematicError(ValueError):
    """A schematic file is malformed, or is a version this cannot read."""


# --- building one -----------------------------------------------------------

def netlist_rows(circuit: Circuit) -> list[list]:
    """The netlist, back in the form it was written in.

    Rebuilt from the parsed circuit rather than kept as handed in, so what gets
    written is what was actually understood -- node names normalised to
    strings, every optional pin explicit.
    """
    return [[c.type.name, c.name, list(c.nodes), c.label]
            for c in circuit.components.values()]


def _annotation_rows(annotations) -> list[dict]:
    """One row per annotation: its kind, then its own fields as written.

    Fields left at their default are left out, so a row carries only what was
    actually said -- and a default that changes later is not frozen into every
    file ever written.
    """
    by_class = {cls: kind for kind, cls in KINDS.items()}
    rows = []
    for note in annotations:
        kind = by_class.get(type(note))
        if kind is None:
            raise SchematicError(
                f"cannot write a {type(note).__name__} annotation: the kinds "
                f"this version knows are {', '.join(sorted(KINDS))}."
            )
        row = {"kind": kind}
        for f in fields(note):
            value = getattr(note, f.name)
            if f.default is MISSING or value != f.default:
                row[f.name] = _json(value)
        rows.append(row)
    return rows


def _json(value):
    """A field value as JSON can hold it: tuples as lists, styles as dicts."""
    if isinstance(value, tuple):
        return list(value)
    if hasattr(value, "as_dict"):
        return value.as_dict()
    return value


def _a(kind, value, where: str):
    """``value``, if it is the kind of thing the file should hold there."""
    names = {dict: "an object", list: "a list", str: "text"}
    if not isinstance(value, (kind, tuple) if kind is list else kind):
        raise SchematicError(f"{where} must be {names[kind]}, not "
                             f"{json.dumps(value, default=repr)[:60]}")
    return value


def _style_from(data, where: str):
    from .text import TextStyle
    if data is None or isinstance(data, TextStyle):
        return data
    try:
        return TextStyle(**_a(dict, data, where))
    except (TypeError, ValueError) as error:
        raise SchematicError(f"cannot read the text style in {where}: "
                             f"{error}") from None


def _placement_from(entries: dict) -> dict:
    """The placement, with a network box, an op-amp or a two-way switch turned
    back into its own object."""
    from .box import Box
    from .place import spec_kinds
    parts = spec_kinds()
    out = {}
    for name, value in entries.items():
        kind = next((k for k in parts if isinstance(value, dict)
                     and k in value), None)
        if kind is not None:
            spec = dict(_a(dict, value[kind], f"{kind} {name!r}"))
            for key, point in spec.items():
                if isinstance(point, list):
                    spec[key] = tuple(point)
            try:
                out[name] = parts[kind](**spec)
            except (TypeError, ValueError) as error:
                raise SchematicError(
                    f"cannot read {kind} {name!r}: {error}") from None
            continue
        if isinstance(value, dict) and "box" in value:
            spec = dict(_a(dict, value["box"], f"box {name!r}"))
            if "style" in spec:
                spec["style"] = _style_from(spec["style"], f"box {name!r}")
            if isinstance(spec.get("label"), list):
                spec["label"] = tuple(spec["label"])
            try:
                value = Box(**spec)
            except (TypeError, ValueError) as error:
                raise SchematicError(
                    f"cannot read box {name!r}: {error}") from None
        out[name] = value
    return out


def _pair(value, where: str) -> tuple[float, float]:
    try:
        x, y = (float(v) for v in value)
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ValueError
        return x, y
    except (TypeError, ValueError):
        raise SchematicError(f"{where} must be two numbers, as [0.2, 0], not "
                             f"{value!r}") from None


def _parts_from(rows) -> list:
    """The component types of the user's own that a file carries."""
    from .part import Part, PartError
    out = []
    for row in rows:
        if isinstance(row, Part):
            out.append(row)          # already one: this function's own output,
            continue                 # handed back in
        try:
            out.append(Part(**_a(dict, row, "each of 'parts'")))
        except (TypeError, PartError) as error:
            raise SchematicError(f"cannot read the parts: {error}") from None
    return out


def _check_note(given: dict, where: str) -> None:
    """The fields that are drawn with as they stand."""
    if given.get("offset") is not None:
        given["offset"] = _pair(given["offset"], f"'offset' in {where}")
    for key in ("radius", "distance"):
        value = given.get(key)
        if value is not None and (isinstance(value, bool)
                                  or not isinstance(value, (int, float))
                                  or not math.isfinite(value)):
            raise SchematicError(f"{key!r} in {where} must be a number, not "
                                 f"{value!r}")
    label = given.get("label")
    lines = label if isinstance(label, tuple) else (label,)
    if label is not None and not all(isinstance(t, str) for t in lines):
        raise SchematicError(f"'label' in {where} must be text, or a list of "
                             f"lines, not {label!r}")


def _label_from(value, where: str):
    """One entry of ``labels``: a side alone, or an object with more."""
    from .text import Label
    if isinstance(value, (str, Label)):
        return value
    given = dict(_a(dict, value, where))
    extra = set(given) - {"side", "offset", "style"}
    if extra:
        raise SchematicError(f"{where} has no {', '.join(sorted(extra))}; it "
                             f"takes side, offset and style")
    if given.get("side") is not None:
        _a(str, given["side"], f"'side' in {where}")
    if given.get("offset") is not None:
        given["offset"] = _pair(given["offset"], f"'offset' in {where}")
    given["style"] = _style_from(given.get("style"), where)
    return Label(**given)


#: How version 1 named the label of each kind of annotation: by the part it is
#: on, or by its place in the list.
_LABEL_NAMES = {"voltage": ("component", "v"), "current": ("segment", "i"),
                "coupling": ("relation", "k")}


def _from_version_1(data: dict) -> dict:
    """A file of circuit-diagram 0.1.0 as one of today.

    Labels were told in three mappings, by side, offset and style, and the
    offset of an annotation's label was among them, under a made-up name.
    """
    data = dict(data)
    told = {}
    for key in ("label_sides", "label_offsets", "label_styles"):
        given = data.pop(key, None)
        told[key] = {} if given is None else _a(dict, given, f"{key!r}")
    offsets = dict(told["label_offsets"])
    rows = []
    for i, row in enumerate(_a(list, data.get("annotations") or [],
                               "'annotations'")):
        if not isinstance(row, dict) or not isinstance(
                row.get("kind", ""), str):
            rows.append(row)                    # refused below, by name
            continue
        row, kind = dict(row), row.get("kind", "voltage")
        if kind == "voltage":
            row.setdefault("side", "left")
            if "offset" in row:
                row["distance"] = row.pop("offset")
        elif kind == "current" and "at" in row:
            row["spot"] = row.pop("at")
        field, letter = _LABEL_NAMES.get(kind, (None, None))
        name = f"{row.get(field)}-{letter}" if field else f"{kind}-{i}"
        if name in offsets:
            row["offset"] = offsets.pop(name)
        rows.append(row)
    if rows:
        data["annotations"] = rows
    _exchange_supplies(data)
    rows = list(data.get("annotations") or [])
    for row in data.get("netlist") or []:       # one that drew itself
        name = f"{row[1]}-k" if isinstance(row, (list, tuple)) and len(
            row) > 1 and row[0] in ("K", "T") else None
        if name in offsets:
            rows.append({"kind": "coupling", "relation": row[1],
                         "offset": offsets.pop(name)})
    if rows:
        data["annotations"] = rows
    labels: dict = {}
    for key, given in (("side", told["label_sides"]), ("offset", offsets),
                       ("style", told["label_styles"])):
        for name, value in given.items():
            labels.setdefault(name, {})[key] = value
    if labels:
        data["labels"] = {n: v["side"] if set(v) == {"side"} else v
                          for n, v in labels.items()}
    data["version"] = SCHEMATIC_VERSION
    return data


def _exchange_supplies(data: dict) -> None:
    """Keep the picture of a flipped op-amp with supplies.

    In version 1 ``flip`` turned the supplies over with the inputs. Now the upper
    one is always ``cc``, so the two exchange names, and nets with them, wherever
    the file writes them. The stubs look alike, and the drawing is the same."""
    place, rows = data.get("placement"), data.get("netlist")
    if not isinstance(place, dict) or not isinstance(rows, (list, tuple)):
        return
    turned = {n for n, v in place.items() if isinstance(v, dict)
              and isinstance(v.get("opamp"), dict) and v["opamp"].get("flip")}
    supplied = {row[1] for row in rows if isinstance(row, (list, tuple))
                and len(row) == 4 and row[0] == "opamp" and row[1] in turned
                and isinstance(row[2], (list, tuple)) and len(row[2]) > 3}
    if not supplied:
        return
    other = {"cc": "ee", "ee": "cc"}
    pin = re.compile(rf"(?<![^\s(),-])({'|'.join(map(re.escape, supplied))})"
                     rf"([.~])(cc|ee)(?!\w*[A-Za-z_])")

    def renamed(value):
        if isinstance(value, str):
            return pin.sub(lambda m: m[1] + m[2] + other[m[3]], value)
        if isinstance(value, (list, tuple)):
            return [renamed(v) for v in value]
        if isinstance(value, dict):
            return {k: v if k == "label" else renamed(v) for k, v in value.items()}
        return value

    place = {n: renamed(v) for n, v in place.items()}
    for name in supplied:
        place[name] = {"opamp": {other.get(k, k): v
                                 for k, v in place[name]["opamp"].items()}}
    data["placement"] = place
    if data.get("annotations"):
        data["annotations"] = [renamed(row) for row in data["annotations"]]

    def exchanged(row):
        if not isinstance(row, (list, tuple)) or len(row) != 4 \
                or row[1] not in supplied:
            return row
        nodes = [*row[2], None][:5]
        nodes = [*nodes[:3], nodes[4], nodes[3]]
        return [row[0], row[1], nodes[:4] if nodes[4] is None else nodes, row[3]]

    data["netlist"] = [exchanged(row) for row in rows]


def _annotations_from(rows) -> tuple:
    out = []
    for row in rows:
        if isinstance(row, tuple(KINDS.values())):
            out.append(row)          # already an annotation: load_schematic's
            continue                 # own output, handed back in
        kind = _a(dict, row, "each of 'annotations'").get("kind", "voltage")
        cls = KINDS.get(_a(str, kind, "an annotation's 'kind'"))
        if cls is None:
            raise SchematicError(
                f"unknown annotation kind {kind!r}; this version understands "
                f"{', '.join(sorted(KINDS))}."
            )
        names = {f.name for f in fields(cls)}
        extra = set(row) - names - {"kind"}
        if extra:
            raise SchematicError(
                f"annotation kind {kind!r} has no field(s) "
                f"{', '.join(sorted(extra))}."
            )
        kwargs = {k: v for k, v in row.items() if k != "kind"}
        for key in ("centre", "at", "dots"):    # JSON has no tuples
            if isinstance(kwargs.get(key), list):
                kwargs[key] = tuple(kwargs[key])
        if isinstance(kwargs.get("label"), list):
            kwargs["label"] = tuple(kwargs["label"])
        if "style" in kwargs:
            kwargs["style"] = _style_from(kwargs["style"],
                                          f"a {kind!r} annotation")
        _check_note(kwargs, f"a {kind!r} annotation")
        try:
            out.append(cls(**kwargs))
        except (TypeError, ValueError) as error:
            raise SchematicError(
                f"cannot read a {kind!r} annotation: {error}") from None
    return tuple(out)


def _point(p) -> str:
    """A point as the file stores it: exactly, not to ``Point``'s six figures.

    A wire drawn to an op-amp's pin ends where the art put that pin, which is
    rarely a round number. Rounded here, it would come back a few millionths
    off the lead generated from the ``OpAmp`` -- and read as a net in two
    pieces.
    """
    def n(v: float) -> str:
        return f"{v:.0f}" if float(v).is_integer() else repr(float(v))
    return f"({n(p.x)},{n(p.y)})"


def to_schematic(figure) -> dict:
    """A :class:`~circuit_diagram.diagram.Diagram` as a JSON-ready dict."""
    from .place import lead_names, spec_kinds
    out = {"version": SCHEMATIC_VERSION}
    if figure.title is not None:
        out["title"] = figure.title
    # The shape of every type of the user's own, so that the file draws the same
    # figure wherever it is opened.
    used = {c.type.name for c in figure.circuit.components.values()}
    own = [t.art.as_dict() for name, t in figure.circuit.types.items()
           if name in used]
    if own:
        out["parts"] = own
    out["netlist"] = netlist_rows(figure.circuit)
    # An op-amp or a two-way switch writes the object it was placed by, not the
    # lead wires that were generated from it -- those come back when the file is read.
    generated = lead_names(figure.placements, figure.circuit)
    out["placement"] = {}
    # Wires filled in to reach one are left out too: written as numbers they
    # could not follow its pins at another scale. Reading fills them in again.
    if any(p.spec is not None for p in figure.placements.values()):
        generated |= figure._filled
    for name, p in figure.placements.items():
        if name in generated:
            continue
        written = figure._named.get(name)       # one that names a pin
        if p.spec is not None:
            out["placement"][name] = {
                next(k for k, cls in spec_kinds().items()
                     if isinstance(p.spec, cls)): (written or p.spec).as_dict()}
        elif written is not None:
            out["placement"][name] = _json(written)
        elif p.is_point or p.hung:
            out["placement"][name] = _point(p.start)
        else:
            out["placement"][name] = f"{_point(p.start)}-{_point(p.end)}"
    for name, box in getattr(figure, "boxes", {}).items():
        written = figure._named.get(name, box)
        out["placement"][name] = {"box": written.as_dict()}
    found = sorted(n for n in figure._filled if n in out["placement"])
    if found:
        out["found"] = found
    if getattr(figure, "component_scale", 1.0) != 1.0:
        out["component_scale"] = figure.component_scale
    if getattr(figure, "crossing", "plain") != "plain":
        out["crossing"] = figure.crossing
    if getattr(figure, "look", "color") != "color":
        out["look"] = figure.look
    if getattr(figure, "text", None) is not None:
        out["text"] = figure.text.as_dict()
    if figure.labels:
        from .text import Label
        out["labels"] = {n: Label.of(n, v).as_dict()
                         for n, v in figure.labels.items()}
    if figure.annotations:
        out["annotations"] = _annotation_rows(figure.annotations)
    return out


# --- reading and writing ----------------------------------------------------

def load_schematic(source) -> dict:
    """The parts of a schematic, ready to pass on.

    ``source`` is a path, or an already-loaded dict -- so a caller can edit one
    in memory without a round trip through the disk. The result always has
    ``netlist`` and ``placement``; ``title``, ``parts``, ``labels`` and
    ``annotations`` appear only if the file carried them.

    Settings:

        source: a saved file, 'fig.json', or a dict in its form
    """
    if isinstance(source, dict):
        data, where = source, "<dict>"
    else:
        where = os.fspath(source)
        try:
            with open(where, encoding="utf-8") as fh:
                data = json.load(fh)
        except FileNotFoundError:
            raise SchematicError(f"no schematic at {where}") from None
        except json.JSONDecodeError as exc:
            raise SchematicError(f"{where} is not valid JSON: {exc}") from None
        except UnicodeDecodeError:
            raise SchematicError(f"{where} is not valid JSON: it is not UTF-8 "
                                 f"text") from None
        except RecursionError:
            raise SchematicError(f"{where} is nested too deep") from None

    if not isinstance(data, dict):
        raise SchematicError(
            f"{where}: a schematic is a JSON object with 'netlist' and "
            f"'placement' keys, not a {type(data).__name__}."
        )
    try:
        return _read(data, where)
    except SchematicError as error:
        if str(error).startswith(f"{where}: "):
            raise
        raise SchematicError(f"{where}: {error}") from None


def _read(data: dict, where: str) -> dict:
    """:func:`load_schematic`, once the file is open. Errors need not say which
    file: the caller adds it."""
    version = data.get("version")
    if version is None and not any(k in data for k in _REQUIRED):
        raise SchematicError(
            f"{where}: schematic is missing version, netlist, placement. A "
            f"bare mapping of names to segments is a *placement*, not a "
            f"schematic; pass it as one, alongside its netlist."
        )
    if version not in range(1, SCHEMATIC_VERSION + 1) or isinstance(version, bool):
        raise SchematicError(
            f"{where}: schematic version {version!r}, but this reads versions "
            f"1 to {SCHEMATIC_VERSION}."
        )
    missing = [k for k in _REQUIRED if k not in data]
    if missing:
        raise SchematicError(
            f"{where}: schematic is missing {', '.join(missing)}. A bare "
            f"mapping of names to segments is a *placement*, not a schematic; "
            f"pass it as one, alongside its netlist."
        )
    if version == 1:
        data = _from_version_1(data)
    unknown = sorted(str(k) for k in set(data) - set(_ORDER))
    if unknown:
        from .place import did_you_mean
        raise SchematicError(f"there is no key {unknown[0]!r} in a schematic"
                             f"{did_you_mean(unknown[0], _ORDER)}")
    if not hasattr(data["netlist"], "components"):
        _a(list, data["netlist"], "'netlist'")
    _a(dict, data["placement"], "'placement'")
    if data.get("labels") is not None:
        _a(dict, data["labels"], "'labels'")
    for key in ("parts", "annotations", "found"):
        if key in data:
            _a(list, data[key], f"{key!r}")
    if data.get("title") is not None:
        _a(str, data["title"], "'title'")
    # The version is kept, so what this returns can be edited and handed
    # straight back -- to this, or to draw_schematic.
    out = {"version": SCHEMATIC_VERSION, "netlist": data["netlist"],
           "placement": _placement_from(data["placement"])}
    for key in ("title", "found", "component_scale", "crossing", "look"):
        if key in data:
            out[key] = data[key]
    if "parts" in data:
        out["parts"] = _parts_from(data["parts"])
    if "text" in data:
        out["text"] = _style_from(data["text"], "'text'")
    if data.get("labels"):
        out["labels"] = {n: _label_from(v, f"labels[{n!r}]")
                         for n, v in data["labels"].items()}
    if "annotations" in data:
        out["annotations"] = _annotations_from(data["annotations"])
    return out


#: Stands in for a list of rows while the rest of the document is formatted.
#: A NUL cannot appear in a JSON string, so it cannot collide with a title.
_HOLE = chr(0) + "row" + chr(0)

#: The order keys are written in: what the figure *is*, then where it goes,
#: then how it is dressed.
_ORDER = ("version", "title", "parts", "netlist", "placement", "found",
          "component_scale", "crossing", "look", "text", "labels", "annotations")

#: Written one per line rather than one field per line.
_BY_ROW = ("parts", "netlist", "annotations")


def write_schematic(path, data: dict) -> None:
    """Write a schematic dict to ``path``, formatted to be read and diffed.

    Plain ``indent=2`` puts every string of every netlist row on its own line,
    which turns a five-component circuit into eighty lines and makes a diff
    unreadable. A row is the unit that changes, so a row gets a line.
    """
    shell = {key: data[key] for key in _ORDER if key in data}
    rows = {key: shell[key] for key in _BY_ROW if key in shell}
    text = json.dumps({**shell, **dict.fromkeys(rows, _HOLE)},
                      indent=2, ensure_ascii=False)
    for key, value in rows.items():
        lines = ",\n".join("    " + json.dumps(row, ensure_ascii=False)
                           for row in value)
        block = "[\n" + lines + "\n  ]" if value else "[]"
        text = text.replace(json.dumps(_HOLE), block, 1)
    text += "\n"
    text.encode("utf-8")                # first: if it raises, the old file stays
    Path(path).write_text(text, encoding="utf-8")


# --- drawing from one -------------------------------------------------------

class Loaded:
    """What a file held, given to ``Diagram`` in place of the file."""

    def __init__(self, data: dict) -> None:
        self.data = data


def draw_schematic(source, path=None, *, sketch: bool = False, **kw):
    """Draw a schematic: the circuit, or the placement behind it.

    ``sketch=False`` draws the circuit; ``sketch=True`` draws the *placement*
    view instead -- every segment named and measured, which is what to look at
    when a figure comes out wrong. Both come from the one file.

    Returns the :class:`~circuit_diagram.diagram.Diagram` whether or not
    ``path`` was given. Extra keywords go on to
    :meth:`~circuit_diagram.diagram.Diagram.save` or
    :meth:`~circuit_diagram.diagram.Diagram.sketch`.

    Settings:

        source: a saved file, 'fig.json', or what load_schematic gave
        path: the picture to write, 'fig.svg', 'fig.pdf' or 'fig.png'
        sketch: True draws the layout view instead
        kw: the settings of Diagram.save(), or of Diagram.sketch()
    """
    from .diagram import Diagram

    loaded = load_schematic(source)
    figure = Diagram(loaded["netlist"], Loaded(loaded))
    if path is not None:
        if sketch:
            figure.sketch(path, **kw)
        else:
            figure.save(path, **kw)
    return figure
