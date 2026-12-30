"""The README banner: circuits of the docs gallery packed into one wide mosaic.

    python figures/banner.py            # writes docs/images/banner.svg
    python figures/banner.py --seed 7   # another arrangement

The rectangle is cut into tiles of random sizes -- each cut splits the largest
tile across its longer side -- so squares and rectangles fill it with no gaps.
Each tile then takes one of ``CIRCUITS``, largest tile first: the one that, fitted
into the tile, comes out nearest one common scale -- so every circuit is drawn
at about the same size, and a busy circuit gets a big tile. Seeded, so the same
seed always gives the same banner.
"""
from __future__ import annotations

import argparse
import math
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import docs_hooks  # noqa: E402

WIDTH, HEIGHT = 1800, 600
#: What is shown: the pages of ``docs/gallery/``, and the figures taken of each.
CIRCUITS = {
    "basic": ("rectifier", "supply"),
    "labels": ("meshes",),
    "opamps": ("summing",),
    "switches": ("two-way",),
    "coupling": ("centre-tap",),
    "sources": ("transistor",),
    "parts": ("in-a-line", "push-pull", "pair", "chip"),
}
TILES = sum(map(len, CIRCUITS.values()))
#: No tile is cut narrower than this, so every circuit stays readable.
MIN_SIDE = 170
#: The widths over heights a tile may have. Circuits are mostly wider than
#: tall, so a tall, thin tile would only shrink one.
ASPECT = (0.8, 3.2)
#: Blank space kept round a circuit inside its tile, as a share of the tile.
PAD = 0.06
LINE = "#d0d4d8"
#: Of 6000 tried, among the few in which the smallest circuit is largest.
SEED = 5934
OUT = ROOT / "docs" / "images" / "banner.svg"


def tiles(rng: random.Random) -> list[tuple[float, float, float, float]]:
    """Cut the canvas into ``TILES`` rectangles ``(x, y, w, h)``.

    Each step picks a tile -- the larger, the likelier -- and cuts it at a
    random point, across its longer side if that leaves two usable tiles, else
    across the other.
    """
    def usable(part):
        _, _, pw, ph = part
        return min(pw, ph) >= MIN_SIDE and ASPECT[0] <= pw / ph <= ASPECT[1]

    def cut(tile, across_width, ratio):
        x, y, w, h = tile
        if across_width:
            a = w * ratio
            return [(x, y, a, h), (x + a, y, w - a, h)]
        a = h * ratio
        return [(x, y, w, a), (x, y + a, w, h - a)]

    out = [(0.0, 0.0, float(WIDTH), float(HEIGHT))]
    for _ in range(2000):
        if len(out) >= TILES:
            break
        i = rng.choices(range(len(out)), weights=[w * h for *_, w, h in out])[0]
        _, _, w, h = out[i]
        ratio = rng.uniform(0.35, 0.65)
        for across_width in ((w >= h), (w < h)):
            parts = cut(out[i], across_width, ratio)
            if all(usable(p) for p in parts):
                out[i:i + 1] = parts
                break
    return out


def circuits() -> dict[str, str]:
    """Each circuit's SVG by its name, from the code the gallery shows."""
    out = {}
    for page, names in CIRCUITS.items():
        text = (ROOT / "docs" / "gallery" / f"{page}.md").read_text(encoding="utf-8")
        for code in re.findall(r"^```python draw\n(.*?)^```", text, re.S | re.M):
            if any(f'"{name}.svg"' in code for name in names):
                file, svg, _ = docs_hooks.run(code)
                out[file.removesuffix(".svg")] = svg
    return out


def figure_svg(text: str) -> tuple[float, float, str, str]:
    """A figure as ``(width, height, viewBox, body)``, with no page."""
    head = re.match(r"<svg[^>]*>", text).group(0)
    view = re.search(r'viewBox="([^"]+)"', head).group(1)
    _, _, w, h = (float(v) for v in view.split())
    body = text[len(head):text.rindex("</svg>")]
    body = re.sub(r"<title>.*?</title>", "", body, flags=re.S)
    body = re.sub(r"<rect [^>]*/>", "", body, count=1)      # its page
    return w, h, view, body.strip()


def banner(seed: int = SEED) -> str:
    rng = random.Random(seed)
    cells = sorted(tiles(rng), key=lambda t: t[2] * t[3], reverse=True)
    drawn = {n: figure_svg(svg) for n, svg in circuits().items()}
    names = list(drawn)
    rng.shuffle(names)                  # ties go to a random figure

    # The one scale every figure should come out near: the tiles' drawable
    # area spread over the figures' own area, as if each had its share.
    room = sum(w * h for _, _, w, h in cells) * (1 - 2 * PAD) ** 2
    ink = sum(drawn[n][0] * drawn[n][1] for n in names) / len(names) * len(cells)
    target = math.sqrt(room / ink)

    def fitted(name, w, h):
        fw, fh = drawn[name][0], drawn[name][1]
        return min(w * (1 - 2 * PAD) / fw, h * (1 - 2 * PAD) / fh)

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" '
             f'height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}">',
             "<title>Circuit figures drawn with circuit-diagram</title>",
             f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#ffffff"/>']
    for x, y, w, h in cells:
        # The unused figure that, fitted here, lands nearest the target scale.
        name = min(names, key=lambda n: abs(math.log(fitted(n, w, h) / target)))
        names.remove(name)
        _, _, view, body = drawn[name]
        px, py = w * PAD, h * PAD
        parts.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" '
                     f'fill="#ffffff" stroke="{LINE}" stroke-width="1.5"/>')
        parts.append(f'<svg x="{x + px:g}" y="{y + py:g}" '
                     f'width="{w - 2 * px:g}" height="{h - 2 * py:g}" '
                     f'viewBox="{view}" preserveAspectRatio="xMidYMid meet">'
                     f'{body}</svg>')
    parts.append(f'<rect width="{WIDTH}" height="{HEIGHT}" fill="none" '
                 f'stroke="{LINE}" stroke-width="3"/>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(banner(args.seed), encoding="utf-8")
    print(f"wrote {args.out} ({args.out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
