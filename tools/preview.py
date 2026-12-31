# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools==4.69.1"]
# ///
"""Draw the two README specimens from the built OTF outlines."""
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
PAPER, INK, GOLD = "#f8f6ee", "#102b24", "#ffcf5c"


def line(text, x, baseline, module, color, style=""):
    """Center a sample on x. These samples have no ligatures or kerning pairs."""
    with TTFont(ROOT / "fonts" / f"EpopsType{style}.otf") as font:
        scale = module / (128 if "Mono" in style else 120)
        glyphs = font.getGlyphSet()
        cmap = font.getBestCmap()
        names = [cmap[ord(c)] for c in text]
        left = x - scale * sum(glyphs[n].width for n in names) / 2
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
    (ROOT / "docs" / f"{name}.svg").write_text("\n".join(data) + "\n", encoding="utf-8")


specimen("scripts", "EpopsType · Flight · Полёт · Թռիչք", 368, INK,
         line("EpopsType", 464, 160, 18, PAPER),
         line("♥♡", 1032, 150, 14, GOLD),
         '<path stroke="#45625a" stroke-width="2" d="M60 224H1140 M420 260v68 M780 260v68"/>',
         *(line(word, center, 316, 10, PAPER) for word, center in
           [("Flight", 240), ("Полёт", 600), ("Թռիչք", 960)]))

samples = []
for center, label in zip((150, 450, 750, 1050), ("Regular", "Shade", "Mono", "Mono Shade")):
    style = "" if label == "Regular" else label.replace(" ", "")
    samples.append(line(label, center, 48, 3.5, "#527063"))
    samples.append(line("Gate 07", center, 118, 6, INK, style))
specimen("styles", "Gate 07 · Regular, Shade, Mono, Mono Shade", 156, PAPER,
         '<path stroke="#c5cec2" stroke-width="2" d="M300 24v108 M600 24v108 M900 24v108"/>',
         *samples)
