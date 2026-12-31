# EpopsType

[![Latest release](https://img.shields.io/github/v/release/benzlokzik/epops-type?label=release&color=24624d)](https://github.com/benzlokzik/epops-type/releases/latest)
[![Release workflow](https://github.com/benzlokzik/epops-type/actions/workflows/release.yml/badge.svg?branch=main)](https://github.com/benzlokzik/epops-type/actions/workflows/release.yml)
[![Font formats](https://img.shields.io/badge/fonts-OTF%20%2F%20TTF%20%2F%20WOFF2-24624d)](https://github.com/benzlokzik/epops-type/releases/latest)
[![Character set](https://img.shields.io/badge/scripts-3-ffcf5c)](docs/EpopsType-Light.png)

EpopsType is a pixel font for Latin, Cyrillic and Armenian text.
The square letters of [OpenCode](https://opencode.ai/font) inspired its design.

**[Try the editor](https://benzlokzik.github.io/epops-type/)** · [Full character sheet](https://benzlokzik.github.io/epops-type/glyphs/)

[![Hello, world! Привет, мир! Բարև, աշխարհ ♡ — EpopsType and a gold pixel heart](docs/scripts.svg)](https://benzlokzik.github.io/epops-type/)

**[OTF](https://github.com/benzlokzik/epops-type/releases/latest/download/EpopsType-OTF.zip)** ·
**[TTF](https://github.com/benzlokzik/epops-type/releases/latest/download/EpopsType-TTF.zip)** ·
**[WOFF2](https://github.com/benzlokzik/epops-type/releases/latest/download/EpopsType-WOFF2.zip)** ·
[Character sheet on light](docs/EpopsType-Light.png) ·
[Character sheet on dark](docs/EpopsType-Dark.png)

## Select a font

![Latin, Cyrillic, Armenian and both hearts in Regular, Shade, Mono and Mono Shade](docs/styles.svg)

- **EpopsType** adjusts the width to each character.
- **Mono** gives each character one cell. At 16 px, each cell is 12 px wide.
- **Shade** adds a gray fill inside the letters. It is optional in both widths.

Each ZIP file contains all four styles. The release also includes each font as a separate file.
For desktop use, install either OTF or TTF. For web pages, use WOFF2 with `@font-face`.
For a sharp Mono grid, set the size to a multiple of 8 px.

## Check the characters

Download the two HTML files from the [latest release](https://github.com/benzlokzik/epops-type/releases/latest).
Open each file in a browser. Both previews work offline.
The download links in the editor require an internet connection and point to the latest GitHub release.

| File | Contents |
| --- | --- |
| [EpopsType.html](https://github.com/benzlokzik/epops-type/releases/latest/download/EpopsType.html) | A multiline editor, a glyph viewer and links to the font files |
| [EpopsType-Glyphs.html](https://github.com/benzlokzik/epops-type/releases/latest/download/EpopsType-Glyphs.html) | 373 visible characters, 6 ligatures, 206 kerning pairs and 2 alternate forms |

The font includes all 128 ASCII codes, the currency signs ֏ ₽ $ € and the hearts ♥ ♡.
The ASCII control codes have zero width. Use U+2400–U+241F and U+2421 to show their symbols.

| OpenType setting | Effect |
| --- | --- |
| `liga` | Joins `ff`, `fi`, `fl`, `ffi`, `ffl` and `եւ`. Mono keeps one cell for each input character. |
| `kern` | Adjusts the space between pairs in the proportional fonts. |
| `ss01`, `ss02` | Select alternate Armenian letter forms. Both settings are off by default. |

## Build from source

Install [uv](https://docs.astral.sh/uv/). In the project directory, run `uv run build.py`.

The build puts 12 font files in `fonts/`. It puts three ZIP files and two HTML files in `dist/`.
To update the README images and the two link previews, install `rsvg-convert` and run `uv run tools/preview.py`.

| Directory | Contents |
| --- | --- |
| [src](src/) | Character grids, alternate forms and kerning values |
| [specimen](specimen/) | HTML templates and board images |
| [archive](archive/) | Earlier source files. The text preview uses version 1.100 for comparison. |
| [tools](tools/) | Preview generator and KiCad utility |

Each row in [glyphs.txt](src/glyphs.txt) gives the character, its descent in cells and its grid.
Read the grid from top to bottom. A slash separates rows. A number sign fills a cell. A period leaves it empty.

## Publish a release

The [Release workflow](https://github.com/benzlokzik/epops-type/actions/workflows/release.yml) updates GitHub Pages on each push to `main`.
For site or preview changes, it uses the fonts from the latest release.
Changes to `src/`, `archive/` or the font generator in `build.py` also start a font release. To publish manually, select **Run workflow**.
Each release contains 12 fonts, three ZIP files, both HTML previews and `SHA256SUMS`.
The tag `build-N.M` identifies run `N` and attempt `M`.

<details>
<summary>LC70 Rev C board</summary>

The [KiCad utility](tools/embed.py) requires KiCad CLI, Fontconfig and the LC70 Rev C project.
Build the fonts first. Run `uv run tools/embed.py INPUT.kicad_pcb OUTPUT.kicad_pcb` with a new output file name.

The utility puts all four fonts in the board file. It uses EpopsType for `camoding` and `REV C` on the front.
It keeps the original text on the back. Check the silkscreen and run the design rule check before fabrication.

</details>
