# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools==4.69.1"]
# ///
"""Собрать два OTF командой uv run build.py. Сетка и метрики — opencode.ai/font."""
from pathlib import Path
from unicodedata import normalize

from fontTools.agl import UV2AGL
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen

ROOT = Path(__file__).resolve().parent
UNIT = 120
BEARING = UNIT // 2


def alphabet():
    # Символ, вынос ниже базовой линии, строки от верхнего края к нижнему.
    letters = {" ": (3, set()), "\u00a0": (3, set())}
    for line in (ROOT / "glyphs.txt").read_text(encoding="utf-8").splitlines():
        char, descent, pattern = line.split()
        rows = pattern.split("/")
        width = len(rows[0])
        assert char not in letters and len(char) == 1
        assert all(len(r) == width and set(r) <= set(".#") for r in rows), line
        ink = {(x, y) for y, row in enumerate(reversed(rows), -int(descent))
               for x, pixel in enumerate(row) if pixel == "#"}
        letters[char] = width, ink
    for src, dst in zip("ABCEHKMOPTXaceopxyIiJjSs", "АВСЕНКМОРТХасеорхуІіЈјЅѕ", strict=True):
        letters[dst] = letters[src]
    for char in "ÀÁÄÈÉËÌÍÒÓÖÙÚÜÝàáäèéëìíòóöùúüýÿЀѐЍѝ":
        base, accent = normalize("NFD", char)
        width, ink = letters[base]
        if base == "i":
            width, ink = 3, {(1, y) for y in range(5)}
        top = max(y for _, y in ink) + 1
        mid = (width - 1) // 2
        marks = {"\u0300": {(mid, top + 1), (mid + 1, top)},
                 "\u0301": {(mid + 1, top + 1), (mid, top)},
                 "\u0308": {(0, top + 1), (width - 1, top + 1)}}
        letters[char] = width, ink | marks[accent]
    return letters


def contours(cells):
    # Удалить общие рёбра. В месте касания углами оставить два контура.
    edges = set()
    for x, y in cells:
        corners = [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1), (x, y)]
        for a, b in zip(corners, corners[1:]):
            if (b, a) in edges:
                edges.remove((b, a))
            else:
                edges.add((a, b))
    while edges:
        a, b = min(edges)
        start = a
        points = []
        while True:
            edges.remove((a, b))
            dx, dy = b[0] - a[0], b[1] - a[1]
            for u, v in [(-dy, dx), (dx, dy), (dy, -dx)]:
                c = b[0] + u, b[1] + v
                if b == start or (b, c) in edges:
                    break
            if (dx, dy) != (u, v):
                points.append((b[0] * UNIT + BEARING, b[1] * UNIT))
            if b == start:
                break
            a, b = b, c
        yield points


def shading(width, ink):
    # У OpenCode тень заполняет нижние просветы, оставляя один ряд света.
    shade = set()
    for y in range(3):
        row = [x for x in range(width) if (x, y) in ink]
        if not row:
            continue
        for x in range(min(row) + 1, width):
            if (x, y) in ink:
                continue
            enclosed = any((x, i) in ink for i in range(y + 1, 6)) and any(
                (x, i) in ink for i in range(y))
            if x < max(row) or enclosed:
                shade.add((x, y))
    return shade


def charstring(advance, cells, dots=()):
    pen = T2CharStringPen(advance, None)
    for first, *rest in contours(cells):
        pen.moveTo(first)
        for point in rest:
            pen.lineTo(point)
        pen.closePath()
    for x, y in sorted(dots):
        x, y = x * UNIT + BEARING + 30, y * UNIT + 30
        pen.moveTo((x, y))
        pen.lineTo((x + 60, y))
        pen.lineTo((x + 60, y + 60))
        pen.lineTo((x, y + 60))
        pen.closePath()
    return pen.getCharString()


def build(letters, shaded):
    family = "Camoding Shade" if shaded else "Camoding"
    stem = family.replace(" ", "")
    postscript = stem + "-Regular"
    chars, metrics, cmap, layers = {}, {}, {}, {}

    def add(name, width, ink, dots=()):
        advance = (width + 1) * UNIT
        glyph = charstring(advance, ink, dots)
        chars[name] = glyph
        metrics[name] = advance, min((x * UNIT + BEARING for x, _ in ink), default=0)

    add(".notdef", 4, {(x, y) for x in range(4) for y in range(6)
                       if x in (0, 3) or y in (0, 5) or (x, y) == (1, 2)})
    for char in sorted(letters):
        width, ink = letters[char]
        name = UV2AGL.get(ord(char), f"uni{ord(char):04X}")
        cmap[ord(char)] = name
        shade = shading(width, ink) if shaded and (char.isalnum() or char == "♡") else set()
        add(name, width, ink, shade)
        if shade:
            # В одноцветном выводе остаются квадраты. В COLR — сплошной серый слой.
            add(name + ".ink", width, ink)
            add(name + ".shade", width, shade)
            layers[name] = [(name + ".shade", 0), (name + ".ink", 0xFFFF)]

    fb = FontBuilder(1000, isTTF=False)
    fb.setupGlyphOrder(list(chars))
    fb.setupCharacterMap(cmap)
    fb.setupCFF(postscript, dict(FamilyName=family, FullName=family, Weight="Regular"), chars, {})
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=960, descent=-240, lineGap=60)
    fb.setupNameTable(dict(familyName=family, styleName="Regular", fullName=family,
                           uniqueFontIdentifier=postscript + "-1.000", psName=postscript,
                           version="Version 1.000", description="Modular lettering for LC70. "
                           "Based on the OpenCode wordmark grid (https://opencode.ai/font)."))
    fb.setupOS2(sTypoAscender=960, sTypoDescender=-240, sTypoLineGap=60,
                usWinAscent=960, usWinDescent=240, sxHeight=600, sCapHeight=720,
                fsType=0, fsSelection=0x40)
    fb.setupPost()
    if layers:
        fb.font["COLR"] = buildCOLR(layers, version=0, glyphMap=fb.font.getReverseGlyphMap())
        fb.font["CPAL"] = buildCPAL([[(0.53, 0.53, 0.53, 1.0)]])
    fb.font.recalcTimestamp = False
    fb.font["head"].created = fb.font["head"].modified = 3881520000
    fb.save(ROOT / (stem + ".otf"))


if __name__ == "__main__":
    glyphs = alphabet()
    for shade in (False, True):
        build(glyphs, shade)
