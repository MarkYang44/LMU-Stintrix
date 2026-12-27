# Third-party notices

## pyLMUSharedMemory

Source: [TinyPedal/pyLMUSharedMemory](https://github.com/TinyPedal/pyLMUSharedMemory), commit `6cef58e22bf025268acee93e9e5ea4f569939c1b`.

Copyright (c) 2021 Tony Whitley; Copyright (c) 2025 Xiang. MIT license; full text included at `src/pyLMUSharedMemory/License.txt` and in portable distributions. This SDK exposes LMU's memory layout. Game trademarks remain the property of their owners. No game binaries are redistributed.

## Runtime and build dependencies

The macOS edition also uses Apple's system Vision, Foundation and ImageIO frameworks for optional local numeric OCR; it redistributes no Apple framework binaries. Its Swift helper is project code. The full official macOS `7zz` console is distributed under the upstream LGPL/BSD/unRAR terms in the bundled `licenses/7zip-License.txt`, with source available from [7-Zip](https://github.com/ip7z/7zip/tree/26.04). This differs from the reduced public-domain Windows `7zr.exe`. The build pins and verifies the official macOS distribution. macholib (MIT) is a macOS build dependency. Mac report rasterization and achievement cards use Pillow and system fonts; Windows RaceCom binaries and private artwork are not bundled.

| Component | License | Role |
| --- | --- | --- |
| [CPython](https://github.com/python/cpython) | PSF / historical Python licenses | Embedded interpreter in portable builds |
| [Tcl/Tk](https://github.com/tcltk/tcl) | Tcl/Tk permissive licenses | Native HUD |
| [Pillow](https://github.com/python-pillow/Pillow) | HPND / bundled codec notices | Native local WebP guide cards |
| [DuckDB](https://github.com/duckdb/duckdb) | MIT | Read-only native telemetry import |
| [PyInstaller](https://github.com/pyinstaller/pyinstaller) | GPL-2.0-or-later with bootloader exception | Packaging; exception permits independent licensing of bundled apps |
| altgraph | MIT | Build dependency |
| packaging | Apache-2.0 / BSD-2-Clause | Build dependency |
| pefile | MIT | Build dependency |
| pyinstaller-hooks-contrib | GPL-2.0-or-later / Apache-2.0 for hooks | Build dependency |
| pywin32-ctypes | BSD-3-Clause | Build dependency |
| setuptools | MIT | Build dependency |

Installed distributions' license and notice files are copied into `licenses/` in the portable ZIP. `build-manifest.json` records versions and file checksums. The exact dependency versions are in `requirements-lock.txt`.

## Assets

HUD styling, wheel drawing and report rendering are project code. Public `src/tracks/catalog.json` is empty. No RaceCom executable, extracted bytecode, private RaceCom vehicle artwork, circuit PDF, private setup, recorded trajectory or personal racing record is shipped. Demo telemetry is generated mathematically at runtime.

The STX app and menu artwork in src/branding/stx-app.png, stx-menu.png and stx-menu-light.png are variants of the two STINTRIX logo references supplied and authorized for this project by its owner. The built-in image generation tool adapted the full monochrome STX and STINTRIX mark to white on black and framed the color menu mark, then added transparent dark and light theme variants. These replace the former GTD character icon. Build-time resizing and ICO encoding produce six Windows icon sizes; the publication audit verifies only these reviewed source images by SHA-256. See docs/BRANDING.md for the edit specifications.

The charcoal, warm off-white and yellow-green palettes reference [MarkYang44/Endfield-Charge](https://github.com/MarkYang44/Endfield-Charge), particularly its `HUDView.swift` and `SettingsWindowController.swift` colours. The Stintrix widgets and short transitions are independently implemented. Endfield branding artwork and code are not copied. Stintrix is not affiliated with Arknights: Endfield or its rights holders; underlying trademarks remain with their respective owners.

## EVO official artwork and SVG rendering

EVO catalogue photos, circuit layout vectors and the full game mark are obtained from the [official Assetto Corsa EVO website](https://assettocorsa.gg/assetto-corsa-evo/) only when the user requests a download. The additional Brands Hatch Indy and Donington National maps come from their respective [Brands Hatch](https://www.brandshatch.co.uk/about/circuit-layouts) and [Donington Park](https://www.donington-park.co.uk/about/circuit-layouts) operator pages (MotorSport Vision). They remain in private local data and are not included in the source or portable package. The catalogue retains each source URL. Raster previews preserve the official geometry; neutral vector lines are tinted for the selected theme, circuit operator maps retain their original colours, and the report mark uses a dark wordmark for light paper. Rights remain with KUNOS Simulazioni, 505 Games, MotorSport Vision and their respective owners; no endorsement is implied.

The optional download conversion uses [resvg_py](https://github.com/baseplate-admin/resvg_py), MIT licensed, and the underlying [resvg](https://github.com/linebender/resvg), dual MIT / Apache-2.0 licensed. They are loaded for explicit SVG downloads rather than during telemetry capture. Their license texts are included in the portable package.

## GTD circuit guide and car catalog

The Run & HUD card displays the LMU mark from the [official Le Mans Ultimate website](https://lemansultimate.com/wp-content/themes/motorsport-games/build/img/lm-logo.svg). The original vector paths are drawn by `src/lmu_mark.py`; the mark remains the property of its rights holders and does not imply endorsement.

At the project owner's request, the editorial GTD guide snapshot `2026.09.22.1` is adapted into an independent Stintrix offline interface. The 18 circuits, 24 cars, 144 recommendations, source notes, dates, and unverified build-evidence markers retain their original meaning. GTD is credited to [MarkYang44/GTD](https://github.com/MarkYang44/GTD). GTD download services, backend dependencies and user preferences are not imported.

Stintrix adds four GTE cars, seven prototype entries and the LMU 1.5 Indianapolis, Watkins Glen, and Garage 56 Camaro references. The 56 WebP images combine unchanged GTD artwork with selected and reformatted LMU screenshots. The Garage 56 promotional screenshot is published by Traxion and credited to Le Mans Ultimate / Studio 397; its article and image URLs are retained in the provenance file. Original official image URLs and page links are retained in `src/guide/provenance.json`; each reviewed asset has an exact SHA256 allowlist entry in `tools/guide_assets.py`. Those artworks and trademarks remain with their respective rights holders; the Stintrix source license does not assert ownership of them. Private RaceCom artwork and personal racing records remain excluded.

## Reduced 7-Zip console / LZMA SDK

The portable runtime bundles only the unmodified official `7zr.exe` 26.04 (2026-10-05), approximately 0.6 MB. Its own version banner identifies it as public domain; it is the reduced console tool from the [public-domain LZMA SDK](https://www.7-zip.org/sdk.html), by Igor Pavlov. This is not a system installation of the full 7-Zip application. Source is available at [ip7z/7zip](https://github.com/ip7z/7zip); the official binary URL and fixed SHA256 are recorded in `src/sevenzip.py` and the bundled `7zr-Public-Domain.txt` notice. The source repository contains the downloader and adapter, with the binary fetched into an ignored project cache. ZIP handling remains in Python's standard library.
