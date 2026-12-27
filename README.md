English | [简体中文](README.zh-CN.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="src/branding/stx-menu.png">
  <img src="src/branding/stx-menu-light.png" alt="STINTRIX logo" width="220">
</picture>

# LMU Stintrix

A local telemetry HUD and lap analysis toolkit for **Le Mans Ultimate** and **Assetto Corsa EVO**.

Choose **LMU** or **AC EVO** under the Stintrix logo. Record and review on Windows, or import your sessions for offline analysis on Mac. Each simulator keeps its own sessions, settings and records. [Supported features and switching](docs/SIMULATORS.md)

See your inputs while driving. Compare braking, throttle application, and pace afterward. Keep a history of your progress.

[![Release](https://img.shields.io/github/v/release/MarkYang44/LMU-Stintrix?label=release)](https://github.com/MarkYang44/LMU-Stintrix/releases/latest)
![Windows x64](https://img.shields.io/badge/platform-Windows%20x64-0078D4)
![macOS arm64](https://img.shields.io/badge/platform-macOS%20Apple%20Silicon-555555)
[![MIT License](https://img.shields.io/badge/license-MIT-668B28)](LICENSE)

**[Download Windows x64 · v0.4.12](https://github.com/MarkYang44/LMU-Stintrix/releases/download/v0.4.12/LMU-Stintrix-v0.4.12-windows-x64.zip)** · [macOS Apple Silicon · DMG](https://github.com/MarkYang44/LMU-Stintrix/releases/download/v0.4.12/LMU-Stintrix-v0.4.12-macos-arm64.dmg) · [Mac guide](docs/MACOS.md) · [Other releases](https://github.com/MarkYang44/LMU-Stintrix/releases)

## Overview

**Windows** reads the selected game's shared memory without DLL injection or game-file changes. Watch your inputs on the HUD, record laps automatically and open a report after the session.

**macOS** on Apple Silicon imports Windows session folders, ZIP / 7z packages and LMU telemetry for offline analysis. The app leaves out live capture, HUD and game controls. Your library stays outside the app. [Mac installation and compatibility](docs/MACOS.md)

Both editions share the yellow-accented control center, English and Simplified Chinese menus, light and dark themes, lap comparison, reports and personal records. Available analysis depends on the simulator and recorded channels.

## Screenshots

Real LMU windows captured from v0.4.11 at 100 % interface scale, using generated sample sessions and the built-in DEMO, not actual driving results. The clean HUD uses language-neutral graphics. [Capture details](docs/screenshots/README.md).

<table>
  <tr>
    <td width="50%"><strong>Control center · Run &amp; HUD</strong><br><a href="docs/screenshots/en/control-center.webp"><img src="docs/screenshots/en/control-center.webp" alt="English Run &amp; HUD page with the last session, recording controls, HUD display options and add-on panels" width="520"></a></td>
    <td width="50%"><strong>Personal bests and conditions</strong><br><a href="docs/screenshots/en/personal-best.webp"><img src="docs/screenshots/en/personal-best.webp" alt="English personal-best detail with car, lap time, track conditions, and tires" width="520"></a></td>
  </tr>
  <tr>
    <td><strong>Live input HUD</strong><br><a href="docs/screenshots/en/input-hud.webp"><img src="docs/screenshots/en/input-hud.webp" alt="DEMO clean HUD showing throttle, brake, steering, and pedal bars" width="520"></a></td>
    <td><strong>Session review</strong><br><a href="docs/screenshots/en/session-library.webp"><img src="docs/screenshots/en/session-library.webp" alt="English session review list with generated sessions, PB deltas and the review toolbar" width="520"></a></td>
  </tr>
</table>

## Core features

### See your inputs on track

- Live throttle, brake, and steering traces: raw / game-filtered inputs in LMU, distinct physics / HUD inputs in EVO.
- Compact layouts, saved HUD positions, silent recording, and global shortcuts. LMU also provides optional tire, fuel, Virtual Energy, pit, stint, and weather panels.
- The HUD's right-click menu groups display, extra panels, reference lap, panel size and records, marks the current choices and shows the F6–F11 hotkeys. Every preference, from that menu, F10 or a side panel, opens its section of **Settings**, which also offers sampling presets and, while the HUD runs, measured rates.
- LMU reference laps: press F6 to see the live delta to the best recorded lap for the same car and track, or to a fixed lap; choose the source and lap kind under **Run & HUD → Reference lap**.
- EVO adds a compact gear / RPM strip with game-reported shift and limiter hints, plus ABS / TC / ESC activity lamps and timeline marks. Toggle each in Run & HUD or the HUD menu; display choices do not interrupt recording. New native fields are saved with every captured sample, independently of the selected input channel.
- LMU counts pending laps as invalid in reports and excludes them from fastest-lap selection. EVO keeps both game validity flags and favors an explicit valid signal when they disagree. Unresolved or older combined signals remain pending. Capture gaps and pit visits separately affect statistical eligibility.

### Keep sessions ready for review

- Automatic qualifying / timed-session and race recording; practice recording is optional, including EVO free roam.
- Lossless telemetry storage, CSV export, searchable sessions, and ZIP / 7z session packages.
- **Session review** and **Track personal bests** show the last saved list while the library refreshes. Search, filter or select a row right away. Actions that use session files become available when the refresh finishes.
- Background reports with per-step status and failed-task retry; EVO defers report generation and compression until capture stops.
- Correct online / offline labels in batches without changing the recordings. Select a session in **Session review** and choose **More → Session folder** to find its files on disk.
- To free up space, check individual sessions or use the header checkbox to select the filtered list. Open **More → Slim session** to preview the savings. Sessions still recording or already slimmed are skipped.
- Choose **Back up and slim** to save and verify a separate ZIP for each session. If verification fails, that session stays intact. Slimming keeps the lap sheet and race log PNGs, plus the fastest verified lap at full precision (JSON and CSV) when available. It permanently removes all other files in the session folder.

### Understand lap differences

- In LMU, check three or more sessions and open **Lap A / Lap B** to pick each session and valid lap yourself. You can also compare two laps from one session. Matching Spa and Spa Endurance records are eligible when the layout and length agree.
- LMU aligns inputs, speed and time differences by distance and shows recorded trajectories. Each lap keeps its letter and line pattern when you change the reference. Tap the chart or use the arrow keys to inspect a point, **+ / −** to zoom and **Home** to reset. [Comparison guide](docs/USAGE.md)
- EVO shows full input curves and game-reported lap-time differences, with zoom, pan and original sample readouts.
- Compare saved session bests directly, with 2–6 EVO sessions on the same layout. Selecting 3–6 EVO sessions makes this the main comparison action. Reopen A/B with your previous track, sessions, and valid-lap choices; both simulators keep this context separate and recheck current lap availability. EVO also has a separate action to reopen the last multi-lap page generated during the current app session.
- EVO's lap overview shows valid-lap counts, best, median and variation, with single-lap curves, A/B and 3–6-lap overlays. Select one usable lap to compare it with the session best, even when that best lap is filtered out. Selected usable laps show their observed mean, best, slowest and variation, without condition correction. Mixed selections offer **Keep selected usable laps** before comparison or export. Export up to six full-telemetry CSVs, or export the current filtered and sorted lap-time list. Open it from personal records/history; double-click or Enter activates selected laps. The optional rhythm chart locates its source lap, and consecutive-run actions preview and select the fastest 3- or 5-lap window without bridging gaps.

### Give practice a focus

- In LMU, training priorities and saved practice targets based on recorded laps.
- In EVO, **Lap overview → Practice tools** sets a lap-time target for the current window, or uses the selected valid lap's original time as that target, and counts usable laps meeting it in the filtered list and selection. Select filtered laps meeting or exceeding the target in one action, then compare or export them; no condition correction is applied. **Export selected lap times** exports any number of selected lap facts, retaining invalid and unknown states, without full telemetry.
- EVO's lap rhythm chart can show the current target as a dashed line, with the signed difference on hover. Missing and invalid laps remain gaps; clearing the target restores the ordinary chart. The rhythm chart and LMU history chart support arrow-key browsing, Home/End and Enter selection. EVO chart mode hides the bottom actions and restores them when returning to the table.
- Race review keeps eight filters: track, vehicle class, model, phase, race mode, time range, result and favorites. Search, sorting and saved views remain available. Both games offer a red **Delete selected** toolbar action, with confirmation of the selected complete sessions before deletion.
- Progress analysis that considers car, fuel, tires, weather, and available conditions.

### Follow your records

- Personal bests and record history for both simulators: LMU by layout and vehicle class, EVO by layout and specific model.
- EVO record details show available facts, without unknown placeholders or repeated model names. Car and track photos sit side by side on wide windows and stack on narrow ones; input curves follow below.
- Lap sheets, race logs, and locally exported achievement cards. LMU also supports confirmed class podiums and read-only game-result XML integration.
- Browse 20 LMU circuits and 36 cars, including Indianapolis, Watkins Glen, the Garage 56 Camaro (IC) and all four GTE cars.
- EVO car galleries filter by brand and category, with two-car comparison that keeps your selections and browsing position. Track cards show verified layouts and available official circuit maps. Artwork downloads are optional and stay local.

### Review video inputs · Experimental

- In LMU, estimated throttle and brake traces from a calibrated local video, with optional historical-lap comparison.
- Results stay separate from native records. Local FFmpeg is required; see [Video analysis](docs/VIDEO_ANALYSIS.md).

## Installation

**Mac** · Download the [Apple Silicon DMG](https://github.com/MarkYang44/LMU-Stintrix/releases/download/v0.4.12/LMU-Stintrix-v0.4.12-macos-arm64.dmg) or [app ZIP](https://github.com/MarkYang44/LMU-Stintrix/releases/download/v0.4.12/LMU-Stintrix-v0.4.12-macos-arm64.zip) and copy **LMU-Stintrix.app** to **Applications**. The app is ad-hoc signed and not notarized. See the [first-launch instructions](docs/MACOS.md).

**Windows**

1. [Download the Windows x64 ZIP](https://github.com/MarkYang44/LMU-Stintrix/releases/download/v0.4.12/LMU-Stintrix-v0.4.12-windows-x64.zip).
2. Extract the entire archive into a writable folder.
3. Run **`LMU-Stintrix.exe`**.

Keep `_internal` beside the EXE. Move the whole folder together and preserve `data/` and your settings when updating.

Neither download requires Python. Verify your file against [SHA256SUMS.txt](https://github.com/MarkYang44/LMU-Stintrix/releases/download/v0.4.12/SHA256SUMS.txt).

<details>
<summary>Run from source</summary>

Use **Code → Download ZIP**, or clone the repository. Extract it, run `Setup.cmd`, then `Start.cmd`.

Source setup uses **Python 3.13 x64 with Tcl/Tk**. The script can install it through winget and prepares a local environment with pinned dependencies. Initial setup needs internet access. Configuration and troubleshooting: [Usage](docs/USAGE.md).

</details>

## Quick start

**Mac** · Choose the matching game, then import a Windows session package or folder in **Session review**. Open a session to inspect laps or select two for comparison.

**Windows**

1. Open Stintrix and select **LMU** or **AC EVO** under the logo at the top left. For LMU, enable **Settings → Gameplay → Enable Plugins** in the game.
2. Click **Start recording**. Use **中文 / EN** at the bottom of the sidebar to switch the menu language.
3. Enter the track in windowed or borderless mode.
4. Drive a qualifying / timed session or race; recording starts automatically when supported driving data arrives. Practice recording is off by default; enable it under **Settings** if needed.
5. Afterward, open **Session review** to inspect the recording or compare laps.

Use **Stop & save** to hide the HUD and finish saving in the background. Switching games safely closes the current HUD and waits for pending work before opening the selected mode. Try **Demo mode** or `Demo.cmd` to explore the LMU interface without connecting to a game.

## Compatibility and data sources

- **Platforms** · Windows 10 / 11 x64 for live recording and analysis, or macOS 13 or later on Apple Silicon for offline analysis. The game must meet its own system requirements on Windows.
- **LMU live data:** native `LMU_Data` shared memory through the bundled [pyLMUSharedMemory SDK](THIRD_PARTY_NOTICES.md#pylmusharedmemory).
- **EVO live data:** read-only `Local\acevo_pmf_*` shared memory. Physics and HUD channels remain distinct; unavailable clocks, conditions, and results remain blank.
- **Saved data:** separate Stintrix libraries and archives for each game. Native `.duckdb` and game-result XML import are LMU features; archives from the other game require switching modes first.
- **Availability:** channels depend on the game / SDK and recording source. Position replay needs recorded coordinates; exclusive fullscreen may hide the desktop HUD.

EVO personal records and A/B comparison require observed valid complete laps with game-reported timing. Older recordings without that evidence remain readable but do not become verified lap records. **More → Manage recordings** opens the shared full library for layout searches, notes, archives and verified-lap selection. Report tasks can open directly on the selected sessions and keep the report browser's filters. EVO supports direct CSV export of session bests or the valid laps selected in A/B. Condition-based training, live reference laps, official results, and additional vehicle panels remain LMU features. [Detailed scope](docs/SIMULATORS.md).

Lap-sheet and race-log images can use the built-in compatible generator. Personal achievement cards use the selected game's branding and matching artwork; EVO shows recorded lap facts in place of unavailable LMU conditions. Reusing the original RaceCom engine requires your own local installation; it is not bundled. Optional EVO artwork is downloaded from official game or circuit-operator sources and is not redistributed in releases. [Credits and sources](THIRD_PARTY_NOTICES.md#evo-official-artwork-and-svg-rendering).

## Project status

Under active development. EVO shared-memory fixtures, storage round trips, and UI workflows have been checked; acceptance against an installed game during live driving remains pending. Video extraction is experimental and produces estimates. See [release notes](docs/RELEASE_NOTES.md) for changes and [Releases](https://github.com/MarkYang44/LMU-Stintrix/releases) for packaged versions.

## Privacy

Stintrix generates reports locally and never uploads telemetry automatically. Check exports for names and dates before sharing. New LMU comparison pages save only the laps on the chart. The reference lap is always included, and each saved lap keeps its full samples, driver, car and timestamp. Regenerate older pages from the original records to apply this selection. [Privacy and migration](docs/PRIVACY.md)

## Documentation

Detailed guides are currently primarily in Chinese.

| Document | What it covers |
| --- | --- |
| [Usage](docs/USAGE.md) | HUD operation, recording, review, and troubleshooting |
| [LMU and AC EVO](docs/SIMULATORS.md) | Switching games, supported features, separate data, and EVO setup |
| [Architecture](docs/ARCHITECTURE.md) | Module responsibilities and development boundaries |
| [Performance](docs/PERFORMANCE.md) | Measured results, workloads, and tradeoffs |
| [Storage](docs/STORAGE_OPTIMIZATION.md) | Lossless storage, CSV recovery, and archives |
| [Data processing](docs/DATA_PROCESSING.md) | Shared analysis, training reuse, measured timings, and precision guarantees |
| [Video analysis](docs/VIDEO_ANALYSIS.md) | Calibration, tools, comparisons, and accuracy limits |
| [Privacy](docs/PRIVACY.md) | Local data, sharing, and migration |

## Development

Use **Python 3.13 x64 on Windows**, including Tcl/Tk. From a configured checkout:

```powershell
.\Setup.cmd -BuildTools
.venv\Scripts\python.exe tools/run_tests.py
.venv\Scripts\python.exe tools/build.py --no-checksums
```

Maintenance and validation: [Architecture](docs/ARCHITECTURE.md) · [Release workflow](docs/RELEASE.md).

Daily validation selects a small smoke set and checks related to pending changes. Use `--plan` to inspect the scope, `--tests <case>` for a precise check, and `--full` only when the complete historical suite is needed. See [Testing policy](docs/TESTING.md). Build the portable ZIP when preparing a release.

## License and credits

[MIT](LICENSE). Third-party code and artwork: [Third-party notices](THIRD_PARTY_NOTICES.md).

An independent community project, not affiliated with or endorsed by Studio 397, Motorsport Games, KUNOS Simulazioni, or 505 Games. Le Mans Ultimate, Assetto Corsa EVO, and other referenced names belong to their respective owners.
