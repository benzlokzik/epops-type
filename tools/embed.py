# /// script
# requires-python = ">=3.10"
# dependencies = ["zstandard==0.26.0"]
# ///
"""Создать копию Rev C с четырьмя шрифтами. Исходную плату не перезаписывать."""
from argparse import ArgumentParser
from base64 import b64decode
from os import environ
from pathlib import Path
import re
from shutil import copyfile
from subprocess import run
from tempfile import TemporaryDirectory
from xml.sax.saxutils import escape

from zstandard import ZstdDecompressor

FONTS = Path(__file__).resolve().parents[1] / "fonts"
FAMILIES = ("EpopsType", "EpopsType Shade", "EpopsType Mono", "EpopsType Mono Shade")
BOUNDARY = "\n\t(embedded_files\n"
LABEL = re.compile(r'(?ms)^\t\(gr_text "(camoding|REV C)"\n.*?^\t\)\n')
CACHE = re.compile(r'(?ms)^\t\t\(render_cache .*?^\t\t\)\n')
FILE = re.compile(r'(?ms)^\t\t\(file\n.*?^\t\t\)\n')


def labels(data):
    found = {m[1]: m[0] for m in LABEL.finditer(data) if '(layer "F.SilkS")' in m[0]}
    if set(found) != {"camoding", "REV C"} or any(data.count(label) != 1 for label in found.values()):
        raise ValueError("Проверить надписи под камерой")
    return found


def packed_fonts(board, folder, source):
    # KiCad должен выбирать OTF даже при совпадении имён семейств с TTF.
    otfs = folder / "otf"
    otfs.mkdir()
    for font in FONTS.glob("*.otf"):
        copyfile(font, otfs / font.name)
    config = folder / "fonts.conf"
    config.write_text(f"<fontconfig><dir>{escape(str(otfs))}</dir>"
                      f"<cachedir>{escape(str(folder / 'cache'))}</cachedir></fontconfig>")
    env = dict(environ, FONTCONFIG_FILE=str(config))
    files = []
    for family in FAMILIES:
        board.write_text(source.replace('(face "EpopsType")', f'(face "{family}")'))
        run(["kicad-cli", "pcb", "drc", "--refill-zones", "--save-board", "-o",
             "report.rpt", board.name], cwd=folder, env=env, check=True)
        data = board.read_text()
        block, = FILE.findall(data.split(BOUNDARY)[-1])
        name = family.replace(" ", "") + ".otf"
        encoded = re.search(r'\(data \|([^|]+)\|', block)[1]
        if (f'(name "{name}")' not in block or
                ZstdDecompressor().decompress(b64decode(encoded)) != (FONTS / name).read_bytes()):
            raise ValueError(f"В KiCad попала другая версия {name}")
        files.append(block)
        if family == FAMILIES[0]:
            rendered = labels(data)
            if not all(CACHE.search(block) for block in rendered.values()):
                raise ValueError("KiCad не сохранил контуры обеих надписей")
    return rendered, files


def package(path, output):
    original, embedded = path.read_text().split(BOUNDARY)
    known = {f.replace(" ", "") + ".otf" for f in FAMILIES}
    known |= {name.replace("EpopsType", "Camoding") for name in known}
    if not embedded.endswith("\t)\n)\n") or FILE.sub("", embedded) != "\t)\n)\n":
        raise ValueError("Неизвестный формат вложений")
    for item in FILE.findall(embedded):
        if re.search(r'\(name "([^"]+)"\)', item)[1] not in known:
            raise ValueError("На плате есть стороннее вложение")
    current = labels(original)
    source = original
    for name, block in current.items():
        updated = CACHE.sub("", block).replace('(face "Camoding")', '(face "EpopsType")')
        if name == "REV C" and '(face "' not in updated:
            updated = re.sub(r'\(font\s+\(size [^)]+\)\s+\(thickness [^)]+\)',
                             '(font\n\t\t\t\t(face "EpopsType")\n\t\t\t\t(size 1.1 1.1)', updated)
        if '(face "EpopsType")' not in updated:
            raise ValueError(f"Проверить шрифт надписи {name}")
        source = source.replace(block, updated)
    with TemporaryDirectory() as work:
        folder = Path(work)
        for file in (path.with_suffix(".kicad_pro"), path.parent / "fp-lib-table"):
            copyfile(file, folder / file.name)
        for name in ("LC70.pretty", "3d"):
            (folder / name).symlink_to(path.parent / name, target_is_directory=True)
        rendered, files = packed_fonts(folder / path.name, folder, source + "\n)\n")
    for name, block in current.items():
        original = original.replace(block, rendered[name])
    result = original + BOUNDARY + "".join(files) + "\t)\n)\n"
    with output.open("x", encoding="utf-8") as out:
        out.write(result)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("board", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    package(args.board.resolve(), args.output)
