"""What a programmer sees: the public names, and the help for each."""
import inspect
import re

import pytest

import circuit_diagram as cd

FIGURE = ["svg", "save", "show", "sketch", "save_schematic"]
HELPED = [getattr(cd, name) for name in cd.__all__
          if not name.endswith(("Error", "Warning"))]
HELPED += [getattr(cd.Diagram, name) for name in FIGURE]


def test_few_names_are_public():
    names = [n for n in cd.__all__ if not n.endswith(("Error", "Warning"))]
    assert len(names) == 17
    assert set(dir(cd)) == {*cd.__all__, "__version__"}


@pytest.mark.parametrize("name", sorted(cd._MOVED))
def test_a_name_that_was_public_says_what_to_use(name):
    with pytest.raises(ImportError, match="no longer public; use ") as said:
        exec(f"from circuit_diagram import {name}", {})
    assert name in str(said.value)
    with pytest.raises(ImportError):
        getattr(cd, name)


def test_what_to_use_instead_works(tmp_path):
    netlist = [("V", "V1", ("a", "0"), None), ("R", "R1", ("a", "0"), None)]
    figure = cd.Diagram(netlist)
    names = {"Diagram": cd.Diagram, "netlist": netlist, "figure": figure,
             "placement": {"V1": "(0,0)-(0,3)", "R1": "(3,0)-(3,3)"}}
    for told in ("parse_netlist", "parse_placement", "problems", "check",
                 "Circuit", "Component", "Net", "Placement", "Point", "Drawing"):
        eval(cd._MOVED[told], names)


def test_an_unknown_name_is_an_ordinary_error():
    assert not hasattr(cd, "resistor")
    with pytest.raises(ImportError, match="cannot import name"):
        exec("from circuit_diagram import resistor", {})


@pytest.mark.parametrize("thing", HELPED, ids=lambda it: it.__qualname__)
def test_every_setting_has_a_line_of_help(thing):
    """Those the signature has, all of them and in its order."""
    said = inspect.getdoc(thing).split("Settings:\n", 1)
    assert len(said) == 2, "no Settings: in the docstring"
    lines = [line for line in said[1].splitlines() if line.strip()]
    given = [re.match(r"    (\w+): \S", line) for line in lines]
    assert all(given), [n for n, m in zip(lines, given) if not m]
    params = [p for p in inspect.signature(thing).parameters
              if p not in ("self", "unknown")]
    assert [m[1] for m in given] == params
