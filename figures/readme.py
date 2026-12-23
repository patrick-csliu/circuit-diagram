"""The README's pictures, drawn by running the README's own code.

    python figures/readme.py            # writes docs/images/readme/

They are committed, because GitHub and PyPI show the README without running
anything. Run this after changing the README's code or the art.
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

OUT = ROOT / "docs" / "images" / "readme"


def pictures() -> dict[str, str]:
    """Each figure the README's code writes, by file name."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    names: dict = {"__name__": "__main__"}
    home = os.getcwd()
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)
        try:
            for code in re.findall(r"^```python\n(.*?)^```", text, re.S | re.M):
                exec(compile(code, "README.md", "exec"), names)
        finally:
            os.chdir(home)
        return {p.name: p.read_text(encoding="utf-8")
                for p in sorted(Path(folder).glob("*.svg"))}


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, svg in pictures().items():
        (OUT / name).write_text(svg, encoding="utf-8", newline="\n")
        print(OUT / name)
