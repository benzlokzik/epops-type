"""Render the site from the current templates and a downloaded font release."""
import re
from base64 import b64decode
from json import dumps

from build import BASELINE, DIST, OUT, ROOT, layout_data, specimen


def main():
    # Version 1.100 is only distributed inside the editor's comparison panel.
    editor = (OUT / "EpopsType.html").read_text(encoding="utf-8")
    archived = dict(re.findall(r"font-family:(Old(?:Shade)?);src:url\(data:font/otf;base64,([^)]+)\)", editor))
    references = []
    for suffix in ("", "Shade"):
        path = BASELINE / f"Camoding{suffix}.otf"
        path.write_bytes(b64decode(archived["Old" + suffix], validate=True))
        references.append(path)

    DIST.mkdir(exist_ok=True)
    data = dumps(layout_data(OUT / "EpopsType.otf"), ensure_ascii=False)
    (ROOT / "specimen/layout.js").write_text(f"const layout = {data};\n", encoding="utf-8")
    specimen("index.html", "EpopsType.html", [*OUT.glob("EpopsType*.woff2"), *references])
    specimen("glyphs.html", "EpopsType-Glyphs.html", OUT.glob("EpopsType*.otf"))


if __name__ == "__main__":
    main()
