# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools==4.69.1"]
# ///
"""Draw the README specimens and link previews from EpopsType outlines."""
from pathlib import Path
from subprocess import run

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
PAPER, INK, GOLD = "#f8f6ee", "#102b24", "#ffcf5c"


def line(text, x, baseline, module, color, style="", *, align_left=False):
    """Place an unshaped sample by its center or its left edge."""
    with TTFont(ROOT / "fonts" / f"EpopsType{style}.otf") as font:
        scale = module / (128 if "Mono" in style else 120)
        glyphs = font.getGlyphSet()
        cmap = font.getBestCmap()
        names = [cmap[ord(c)] for c in text]
        left = x if align_left else x - scale * sum(glyphs[n].width for n in names) / 2
        layers = font["COLR"].ColorLayers if "COLR" in font else {}
        paths = []
        for name in names:
            parts = [(p.name, "#878787" if p.colorID == 0 else color) for p in layers.get(name, [])]
            for part, fill in parts or [(name, color)]:
                pen = SVGPathPen(glyphs)
                glyphs[part].draw(pen)
                if ink := pen.getCommands():
                    paths.append(f'<path fill="{fill}" transform="translate({left:g} {baseline}) '
                                 f'scale({scale:g} {-scale:g})" d="{ink}"/>')
            left += glyphs[name].width * scale
        return "\n".join(paths)


def specimen(name, title, height, background, *items):
    data = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}">',
            f'<title>{title}</title>', f'<rect width="1200" height="{height}" fill="{background}"/>',
            *items, "</svg>"]
    svg = "\n".join(data) + "\n"
    path = ROOT / "docs" / name
    if path.suffix == ".png":
        run(["rsvg-convert", "-o", path], input=svg.encode(), check=True)
    else:
        path.write_text(svg, encoding="utf-8")


def heart_grid(heart, cx, cy, unit, color, rule):
    # Seven columns of ink on a nine-column grid, six rows on eight.
    x, y = cx - 9 * unit // 2, cy - 4 * unit
    grid = "".join(f"M{x+i*unit} {y}v{8*unit}" for i in range(10))
    grid += "".join(f"M{x} {y+i*unit}h{9*unit}" for i in range(9))
    return (line(heart, cx, cy + 3 * unit, unit, color)
            + f'<path d="{grid}" fill="none" stroke="{rule}" stroke-opacity=".28"/>')


def greetings(y, color, heart):
    return [line(text, 59, y + 112 * row, 10, color, align_left=True)
            for row, text in enumerate(("Hello, world!", "Привет, мир!", f"Բարև, աշխարհ {heart}"))]


title = "EpopsType · Hello, world! · Привет, мир! · Բարև, աշխարհ ♥ ♡"
specimen("scripts.svg", title, 400, INK,
         *greetings(113, PAPER, "♡"),
         heart_grid("♥", 996, 196, 32, GOLD, "#a3c6b7"))

for dark in (True, False):
    bg, fg, accent, rule = ((INK, PAPER, GOLD, "#a3c6b7") if dark else
                            (PAPER, INK, "#ce4227", "#56766a"))
    heart, inline = ("♥", "♡") if dark else ("♡", "♥")
    specimen("preview.png" if dark else "glyphs.png", title, 630, bg,
             line("Epops", 61, 102, 6, fg, align_left=True),
             line("Type", 211, 102, 6, accent, align_left=True),
             f'<path d="M64 150H1136" stroke="{rule}" stroke-opacity=".45" stroke-width="2"/>',
             *greetings(278, fg, inline),
             heart_grid(heart, 992, 345, 32, accent, rule),
             line(f"U+{ord(heart):04X}", 992, 526, 4, fg, "Mono"))

samples = []
for center, label in zip((150, 450, 750, 1050), ("Regular", "Shade", "Mono", "Mono Shade")):
    style = "" if label == "Regular" else label.replace(" ", "")
    samples.append(line(label, center, 48, 3.5, "#527063"))
    samples.append(line("Aa Яя Աա", center, 114, 5, INK, style))
    samples.append(line("♥♡", center, 172, 5, "#ce4227", style))
specimen("styles.svg", "EpopsType · Regular, Shade, Mono, Mono Shade", 208, PAPER,
         '<path stroke="#c5cec2" stroke-width="2" d="M300 24v160 M600 24v160 M900 24v160"/>',
         *samples)
