# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools==4.69.1", "brotli==1.2.1"]
# ///
"""Собрать OTF, TTF и WOFF2 командой uv run build.py. Сетка и метрики — opencode.ai/font."""
from base64 import b64encode
from json import dumps
from pathlib import Path
from runpy import run_path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
from unicodedata import normalize

from fontTools.agl import UV2AGL
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.pens.t2CharStringPen import T2CharStringPen

ROOT = Path(__file__).resolve().parent
VERSION = "1.200"
SOURCE = ROOT / "src"
OUT = ROOT / "fonts"
DIST = ROOT / "dist"
BASELINE = ROOT / "archive/v1.100"
MONO_WIDTH = 6
CONTROLS = (*range(32), 127)


def read_glyphs(filename):
    # Символ, вынос ниже базовой линии, строки от верхнего края к нижнему.
    letters = {}
    for line in (SOURCE / filename).read_text(encoding="utf-8").splitlines():
        char, descent, pattern = line.split()
        rows = pattern.split("/")
        width = len(rows[0])
        assert char not in letters and len(char) == 1
        assert all(len(r) == width and set(r) <= set(".#") for r in rows), line
        ink = {(x, y) for y, row in enumerate(reversed(rows), -int(descent))
               for x, pixel in enumerate(row) if pixel == "#"}
        letters[char] = width, ink
    return letters


def mono_shape(shape):
    width, ink = shape
    # Расширить только одинаковые центральные столбцы. Сложные формы — в mono.txt.
    if width == 4 and {y for x, y in ink if x == 1} == {y for x, y in ink if x == 2}:
        ink = {(x + (x >= 2), y) for x, y in ink} | {(2, y) for x, y in ink if x == 1}
        width = 5
    assert width < MONO_WIDTH
    return width, ink


def alphabet(mono):
    letters = read_glyphs("glyphs.txt")
    letters.update(read_glyphs("controls.txt"))
    if mono:
        letters.update(read_glyphs("mono.txt"))
        letters = {char: mono_shape(shape) for char, shape in letters.items()}
    letters[" "] = letters["\u00a0"] = 3, set()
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


def contours(cells, unit, bearing):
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
                points.append((b[0] * unit + bearing, b[1] * unit))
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


def outline(advance, cells, dots, unit, bearing, truetype):
    target = TTGlyphPen(None) if truetype else T2CharStringPen(advance, None)
    # В TrueType внешний контур идёт по часовой стрелке, в CFF — против.
    pen = ReverseContourPen(target) if truetype else target
    for first, *rest in contours(cells, unit, bearing):
        pen.moveTo(first)
        for point in rest:
            pen.lineTo(point)
        pen.closePath()
    pad = unit // 4
    side = unit // 2
    for x, y in sorted(dots):
        x, y = x * unit + bearing + pad, y * unit + pad
        pen.moveTo((x, y))
        pen.lineTo((x + side, y))
        pen.lineTo((x + side, y + side))
        pen.lineTo((x, y + side))
        pen.closePath()
    return target.glyph() if truetype else target.getCharString()


def build(mono, shaded, *, truetype):
    letters = alphabet(mono)
    family = "EpopsType" + (" Mono" if mono else "") + (" Shade" if shaded else "")
    stem = family.replace(" ", "")
    postscript = stem + "-Regular"
    chars, metrics, cmap, layers = {}, {}, {}, {}
    # Для Mono один модуль занимает ровно 1/8 em, в том числе при растеризации.
    unit = 128 if mono else 120
    names = {c: UV2AGL.get(ord(c), f"uni{ord(c):04X}") for c in letters}

    def add(name, width, ink, shade=()):
        # Уменьшить поля V и v одинаково в контурах и в слоях тени.
        bearing = 0 if mono else unit // 2
        if not mono and name.partition(".")[0] in ("V", "v"):
            bearing = unit // 4
        advance = MONO_WIDTH * unit if mono else width * unit + 2 * bearing
        assert name not in chars and all(0 <= x < advance // unit for x, _ in ink)
        chars[name] = outline(advance, ink, shade, unit, bearing, truetype)
        metrics[name] = advance, min((x * unit + bearing for x, _ in ink), default=0)
        if shade:
            # Одноцветная печать использует точки, цветное отображение — два слоя.
            add(name + ".ink", width, ink)
            add(name + ".shade", width, shade)
            layers[name] = [(name + ".shade", 0), (name + ".ink", 0xFFFF)]

    def draw(name, shape, tint=True):
        width, ink = shape
        shadow = shading(width, ink) if shaded and tint else set()
        if mono:
            offset = (MONO_WIDTH - 1 - width) // 2
            ink = {(x + offset, y) for x, y in ink}
            shadow = {(x + offset, y) for x, y in shadow}
        add(name, width, ink, shadow)

    draw(".notdef", (4, {(x, y) for x in range(4) for y in range(6)
                         if x in (0, 3) or y in (0, 5) or (x, y) == (1, 2)}), False)
    # C0 и DEL не рисовать. Для показа использовать знаки U+2400…U+2421.
    chars["control"] = outline(0, set(), (), unit, 0, truetype)
    metrics["control"] = 0, 0
    cmap.update(dict.fromkeys(CONTROLS, "control"))
    for char in sorted(letters):
        cmap[ord(char)] = names[char]
        draw(names[char], letters[char], char.isalnum() or char == "♡")

    assert all(c in cmap for c in range(128))
    assert len({frozenset(letters[chr(c)][1]) for c in range(32, 127)}) == 95
    features = [f"languagesystem {script} dflt;" for script in ("DFLT", "latn", "cyrl", "armn")]
    for index, (char, shape) in enumerate(read_glyphs("variants.txt").items(), 1):
        feature = f"ss{index:02}"
        base = names[char]
        draw(base + "." + feature, mono_shape(shape) if mono else shape)
        features.append(f"feature {feature} {{ sub {base} by {base}.{feature}; }} {feature};")

    liga = []
    if mono:
        # Заменять части соединения внутри ячеек. Курсор не сдвигается на соседнюю колонку.
        def joined(char, suffix, extra):
            width, ink = letters[char]
            left = (MONO_WIDTH - 1 - width) // 2
            pixels = {(x + left, y) for x, y in ink} | extra
            name = names[char] + "." + suffix
            add(name, width, pixels, shading(5, pixels) if shaded else set())

        joined("i", "join", {(0, 3)})
        joined("l", "join", {(0, 5)})
        joined("f", "bar", {(5, 3)})
        joined("f", "roof", {(5, 5)})
        eh, yiwn = names["ե"], names["ւ"]
        joined("ե", "join", {(5, 0)})
        joined("ւ", "join", {(0, 0)})
        liga = ["lookup Right {", "sub f i' by i.join;", "sub f l' by l.join;",
                f"sub {eh} {yiwn}' by {yiwn}.join;", "} Right;",
                "lookup Left {", "sub f' [i.join f] by f.bar;", "sub f' l.join by f.roof;",
                f"sub {eh}' {yiwn}.join by {eh}.join;", "} Left;"]
    else:
        # У f общая перекладина с i и f, верхняя полка с l.
        for pair in ("ffi", "ffl", "ff", "fi", "fl"):
            ink = set()
            width = 0
            for char in pair:
                w, pixels = letters[char]
                ink.update((x + width, y) for x, y in pixels)
                width += w
            name = "_".join(pair)
            draw(name, (width, ink))
            liga.append(f"sub {' '.join(pair)} by {name};")
        liga.append(f"sub {names['ե']} {names['ւ']} by {names['և']};")
        kern = []
        pairs = set()
        for line in (SOURCE / "kern.txt").read_text(encoding="utf-8").splitlines():
            left, right, value = line.split()
            for a in left:
                for b in right:
                    assert (a, b) not in pairs, (a, b)
                    pairs.add((a, b))
                    kern.append(f"pos {names[a]} {names[b]} {int(value)};")
        kern += ["pos [f_l f_f_l] [T V W Y] -60;", "pos [f_f f_i f_f_i] [parenright bracketright] 30;"]
        features.append("feature kern { " + " ".join(kern) + " } kern;")
    features.append("feature liga { " + " ".join(liga) + " } liga;")

    fb = FontBuilder(8 * unit if mono else 1000, isTTF=truetype)
    fb.setupGlyphOrder(list(chars))
    fb.setupCharacterMap(cmap)
    if truetype:
        fb.setupGlyf(chars)
    else:
        fb.setupCFF(postscript, dict(FamilyName=family, FullName=family, Weight="Regular",
                                     isFixedPitch=mono, version=VERSION), chars, {})
    fb.setupHorizontalMetrics(metrics)
    gap = 0 if mono else 60
    ascent, descent = 8 * unit, 2 * unit
    fb.setupHorizontalHeader(ascent=ascent, descent=-descent, lineGap=gap)
    fb.setupNameTable(dict(familyName=family, styleName="Regular", fullName=family,
                           uniqueFontIdentifier=postscript + "-" + VERSION, psName=postscript,
                           version="Version " + VERSION, description="Modular lettering for LC70. "
                           "Based on the OpenCode wordmark grid (https://opencode.ai/font)."))
    fb.setupOS2(sTypoAscender=ascent, sTypoDescender=-descent, sTypoLineGap=gap,
                usWinAscent=ascent, usWinDescent=descent, sxHeight=5 * unit, sCapHeight=6 * unit,
                fsType=0, fsSelection=0x40)
    fb.font["OS/2"].panose.bFamilyType = 2
    fb.font["OS/2"].panose.bProportion = 9 if mono else 3
    fb.setupPost(isFixedPitch=int(mono))
    fb.addOpenTypeFeatures("\n".join(features))
    if layers:
        fb.font["COLR"] = buildCOLR(layers, version=0, glyphMap=fb.font.getReverseGlyphMap())
        fb.font["CPAL"] = buildCPAL([[(0.53, 0.53, 0.53, 1.0)]])
    fb.font.recalcTimestamp = False
    fb.font["head"].fontRevision = float(VERSION)
    fb.font["head"].created = fb.font["head"].modified = 3881520000
    file = OUT / (stem + (".ttf" if truetype else ".otf"))
    fb.save(file)
    if truetype:
        fb.font.flavor = "woff2"
        fb.save(file.with_suffix(".woff2"))
    return file


def layout_data(font_path):
    """Прочитать подстановки и парные интервалы из собранного EpopsType."""
    with TTFont(font_path) as font:
        chars = {name: chr(cp) for cp, name in font.getBestCmap().items()}
        gsub = font["GSUB"].table
        ligatures, variants = {}, {}
        for record in gsub.FeatureList.FeatureRecord:
            for index in record.Feature.LookupListIndex:
                for sub in gsub.LookupList.Lookup[index].SubTable:
                    if record.FeatureTag == "liga":
                        for first, rules in sub.ligatures.items():
                            for rule in rules:
                                text = "".join(chars[g] for g in [first, *rule.Component])
                                ligatures[rule.LigGlyph] = text
                    elif record.FeatureTag.startswith("ss"):
                        variants[record.FeatureTag] = [chars[name] for name in sub.mapping]

        pairs = {}

        def add(left, right, value):
            if not value:
                return
            # У армянского և есть собственный код и подстановка ե + ւ.
            text = chars.get(left, ligatures.get(left)) + chars[right]
            assert text not in pairs, text
            pairs[text] = value

        gpos = font["GPOS"].table
        for record in gpos.FeatureList.FeatureRecord:
            if record.FeatureTag != "kern":
                continue
            for index in record.Feature.LookupListIndex:
                for sub in gpos.LookupList.Lookup[index].SubTable:
                    if sub.Format == 1:
                        for left, group in zip(sub.Coverage.glyphs, sub.PairSet, strict=True):
                            for pair in group.PairValueRecord:
                                add(left, pair.SecondGlyph, pair.Value1.XAdvance)
                    else:
                        # Раскрыть оба класса, включая левые лигатуры после GSUB.
                        for left in sub.Coverage.glyphs:
                            row = sub.Class1Record[sub.ClassDef1.classDefs.get(left, 0)]
                            for right, col in sub.ClassDef2.classDefs.items():
                                add(left, right, row.Class2Record[col].Value1.XAdvance)
        visible = "".join(chr(cp) for cp in sorted(font.getBestCmap()) if cp > 32 and cp not in (127, 160))
        return dict(glyphs=visible, liga=sorted(ligatures.values(), key=lambda s: (ord(s[0]), len(s), s)),
                    variants=variants, kern=pairs, upm=font["head"].unitsPerEm)


def specimen(template, filename, assets):
    source = ROOT / "specimen"
    page = (source / template).read_text(encoding="utf-8")
    if template == "index.html":
        css = (source / "editor.css").read_text(encoding="utf-8")
        page = page.replace('<link rel="stylesheet" href="editor.css">', f"<style>{css}</style>")
    for script in ("layout.js", "editor.js"):
        tag = f'<script src="{script}"></script>'
        if tag in page:
            code = (source / script).read_text(encoding="utf-8")
            page = page.replace(tag, f"<script>{code}</script>")
    types = {".otf": "font/otf", ".woff2": "font/woff2", ".zip": "application/zip"}
    for asset in assets:
        path = asset.relative_to(ROOT).as_posix()
        mime = types[asset.suffix]
        url = f"data:{mime};base64," + b64encode(asset.read_bytes()).decode("ascii")
        page = page.replace("../" + path, url)
    (DIST / filename).write_text(page, encoding="utf-8")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)
    styles = [(mono, shade) for mono in (False, True) for shade in (False, True)]
    otfs = [build(mono, shade, truetype=False) for mono, shade in styles]
    ttfs = [build(mono, shade, truetype=True) for mono, shade in styles]
    webfonts = [path.with_suffix(".woff2") for path in ttfs]
    packages = []
    for extension, files in (("OTF", otfs), ("TTF", ttfs), ("WOFF2", webfonts)):
        package = DIST / f"EpopsType-{extension}.zip"
        packages.append(package)
        with ZipFile(package, "w") as archive:
            for path in files:
                archive.writestr(ZipInfo(path.name), path.read_bytes(), compress_type=ZIP_DEFLATED)
    # Build the reference fonts for the side-by-side comparison.
    run_path(str(BASELINE / "build.py"), run_name="__main__")
    data = dumps(layout_data(OUT / "EpopsType.otf"), ensure_ascii=False)
    (ROOT / "specimen/layout.js").write_text(f"const layout = {data};\n", encoding="utf-8")
    assets = otfs + webfonts + packages + [BASELINE / "Camoding.otf", BASELINE / "CamodingShade.otf"]
    specimen("index.html", "EpopsType.html", assets)
    specimen("glyphs.html", "EpopsType-Glyphs.html", otfs)
