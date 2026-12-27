![DCS Mission Map — part of the Squadron Ready Room family](assets/brand/banniere-mission-map.png)

# DCS Mission Map

![Intro-image](docs/screenshots/landing.jpg)

> Your DCS World mission map, open in flight. **Load your flight packages, follow your route, on a PC, a tablet or a phone.**

![License](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue) ![Platform](https://img.shields.io/badge/platform-Web-green) ![Offline](https://img.shields.io/badge/offline-except%20map%20backgrounds-yellowgreen) ![Tablet & mobile](https://img.shields.io/badge/tablet%20%26%20mobile-ready-orange) ![Routes](https://img.shields.io/badge/routes-read--only-brown)

> Aircraft, airfield and map data come from **[pydcs](https://github.com/pydcs/dcs)** (LGPL-3.0-or-later), through DCS Mission Plan — many thanks to its authors.

🌐 **[Use it online »](https://mirabellebenou.github.io/dcs-mission-map/)** · 💾 **[Download the offline file »](https://github.com/MirabelleBenou/dcs-mission-map/releases)**

> ☕ **These tools are free and open source, and will stay that way.** If they help your squadron, you can [support the project on Ko-fi](https://ko-fi.com/mirabellebenou). A big thank you for your support!

> 🗺️ **Thanks to the [DCS Olympus](https://github.com/Pax1601/DCSOlympus) team!** The **DCS map** layer uses the DCS map tiles they kindly share with the community — come and say hi on their **[Discord](https://discord.gg/kNAQkhUHnQ)**.
>
> 🧭 **Thanks to Flappie!** The **navigation chart** on the Caucasus is his accurate DCS map — see it on **[his website](http://dcsmaps.com/caucasus/openlayers)** or get the **[GeoTIFF on DCS User Files](https://digitalcombatsimulator.com/en/files/3305623/)**.

The **mission map** for DCS World: open it next to the sim during the flight and follow your route. It is **read-only** and works on **local files**, entirely in the browser — **online for those who don't want to download**, or as **one offline HTML file** you can keep and use without internet. A tablet or a phone is enough: nothing is installed and nothing is uploaded.

Developed with the help of Claude AI (I'm not a dev!)

---

## ✈️ What it does

- **Flight packages.** Open one or more packages made by the Flight Configurator of DCS Mission Plan (`dcs-flight-package-v2`, and v1; a `.json`, or a `.zip` that holds `package.json`). Your own flight, marked with a star, is drawn in black; each other flight has its own colour, line pattern and letter. Each point shows its time since departure (**T+**), computed from the speeds in the package. A package carries no clock time, so there is none.
- **Layers.** Open CombatFlite layers (`.cf`) and show or hide them. The drawing tools, the ruler, the map backgrounds, the themes and the display options are those of the Route Planner.
- **Shared through the Squadron Ready Room.** Opened from a mission of the [Squadron Ready Room](https://github.com/MirabelleBenou/dcs-squadron-ready-room), Mission Map shares the packages and layers that the pilots present at the mission open, and what they draw: everyone sees everyone's plan, live. Outside the Ready Room, your files stay on your device.
- **Flight mode.** Night red theme, full-screen map, your current leg highlighted and the next point circled; a flight board, at the bottom of an upright screen and on the right of a wide one, gives the next point and the list of the others: for each, its MGRS, latitude and longitude, the heading and distance of the leg, DISS-15 from the first point (Mi-24P, Mi-8), altitude, T+ and magnetic variation. The screen stays on while the mode is open, where the browser allows it. Right-click the map, or long-press it, to get the MGRS, latitude and longitude of any point, ready to copy.
- French and English, with the language button of the bar.

## 📸 In flight

<img src="docs/screenshots/flight_night.jpg" alt="Flight mode at night: several flights on the DCS map, the current leg highlighted and the card of the selected point" width="49%"> <img src="docs/screenshots/flight_day.jpg" alt="The same view in day mode" width="49%">

Flight mode on a phone, at night and in day mode: several flight packages on the DCS map, your current leg highlighted, the next point circled, and the card of the point you touched (MGRS, DISS-15). The strip at the bottom shows the passed, next and following points.

## 📱 Built for the tablet (and your phone)

Mission Map is designed to be used **where you actually fly** — on a tablet next to your stick, or on your phone.

- **Touch** — the legend, the map and flight mode work with a finger as well as with a mouse
- **Phone layout** — on a narrow screen the map fills the screen and the legend is a drawer at its bottom, and the bar keeps its buttons on one row
- **Flight mode** — the bar goes away and the map takes the whole screen, and the browser goes full screen where it allows it, and the flight board follows the screen when you turn it
- **No install** — open a link or a single file in the mobile browser

## 🔒 Local-first & read-only

- **100% local** — the packages and layers you open are read in the browser; nothing is uploaded
- **Kept on the device** — what you open stays in the browser storage; reloading the page brings it back
- **Read-only** — the routes of the packages cannot be edited; your files are never changed

## 🚀 Quick Start

**Option A — online (nothing to download)**

1. Open **[the hosted version](https://mirabellebenou.github.io/dcs-mission-map/)** in your browser (works on phone/tablet too)
2. Open one or more flight packages, mark your flight with ★, and touch ✈ for flight mode

**Option B — offline file**

1. Download the latest `dcs_mission_map.html` from the [Releases](https://github.com/MirabelleBenou/dcs-mission-map/releases) page
2. Open it in a modern browser — on PC, tablet or phone
3. Open one or more flight packages, mark your flight with ★, and touch ✈ for flight mode

The map backgrounds need an internet connection; everything else works offline.

## 📓 Changelog

See [CHANGELOG.md](https://github.com/MirabelleBenou/dcs-mission-map/blob/main/CHANGELOG.md).

## 🏗️ Building from source

Mission Map is the Route Planner of [DCS Mission Plan](https://github.com/MirabelleBenou/dcs-mission-plan) (its "Mission Map" profile), plus what is specific to Mission Map in `mm/`. The Route Planner code is never copied here: it enters the page through the build of a clone of Mission Plan, at the commit pinned in `mission_plan_base.json`.

```
git clone https://github.com/MirabelleBenou/dcs-mission-plan mp
git -C mp checkout 5037b4e1203b8faacfaaf9ce659a788cbb33a445
python3 -B build_mission_map.py --mp mp            # writes dist/dcs_mission_map.html
python3 -B build_mission_map.py --mp mp --check    # builds in a temporary folder and compares with dist/
```

The build needs Python 3 (standard library only) and Node.js (the Route Planner build checks its syntax with it). It refuses a clone that is not at the pinned commit or that has changes of its own, and checks that the Route Planner still has every name Mission Map reads. Two builds give the same bytes.

The hosted version is `docs/index.html`, a copy of `dist/dcs_mission_map.html` byte for byte, served by GitHub Pages.

### Running the tests

Python 3.13, `pytest`, `pytest-xdist` and `playwright` with Chromium. Set `MM_MP` to the clone of Mission Plan at the pinned commit, and `MM_CHROMIUM` to the Chromium executable if it is not the default one (`/opt/pw-browsers/chromium`), then:

```
python -m pytest -n 4 --dist loadfile tests/
```

## 📦 Publishing a release (maintainers)

Releases are created by the workflow `.github/workflows/release.yml`, not by hand. On `main`, `DEV_BUILD` in `version_block.py` is set to 0, `SUITE_VERSION` takes the new number and the page is rebuilt, and the changes under `Unreleased` in the CHANGELOG get their heading `## MM-V<x.y.z> — YYYY-MM-DD`. Then a branch `release/MM-V<x.y.z>` is pushed: that `main` commit plus files under `.release/` only — `notes.md` (the release text), the files to download under `assets/` (`dcs_mission_map.html`; a file over 100 MB, the limit of a git push, goes in parts `.part001`, `.part002`…), and last `manifest.json` (tag, title, `main` commit, and the name, size and SHA-256 of each file). `notes.md` ends with a `## Version numbers` paragraph, the CHANGELOG's `### Version numbers` block word for word: the workflow checks it.

The workflow checks all of it, creates the release with its files, publishes it as the latest release (which creates the tag on the `main` commit) and deletes the branch. If anything fails, nothing stays published and the branch gets `.release/FAILED.md` with the reason. A branch `release/essai-<name>` runs the same checks without publishing anything and writes `.release/CHECK.md`. A scheduled workflow deletes finished branches after 7 days. A file that still carries a build number is refused.

## 📄 License

[GNU AGPL-3.0-or-later](https://github.com/MirabelleBenou/dcs-mission-map/blob/main/LICENSE) — free to use, modify and share, commercial use included (a paid service too), **provided the source code of your version is published under the same licence**, hosted services included (section 13). Every interface must keep the attribution “Based on Mission Map by MirabelleBenou — https://github.com/MirabelleBenou/dcs-mission-map” (an additional term under section 7(b), see `LICENSE`). Aircraft, airfield and map data come from [pydcs](https://github.com/pydcs/dcs) (LGPL-3.0-or-later) through Mission Plan.

Squadron Ready Room insignia: original artwork of the project; lettering from Oswald (SIL Open Font License 1.1), converted to outlines. The font licence is in `assets/brand/OFL-Oswald.txt`.

## 🙏 Acknowledgments

- Built for the DCS World virtual aviation community
- **[pydcs](https://github.com/pydcs/dcs)** (LGPL-3.0-or-later), through DCS Mission Plan: aircraft, airfield and map data
- The **[DCS Olympus](https://github.com/Pax1601/DCSOlympus)** team for the DCS map tiles, and **Flappie** for the navigation chart of the Caucasus
- A companion to **[DCS Mission Plan](https://github.com/MirabelleBenou/dcs-mission-plan)** (briefings, flight packages, route planning) and **[DCS Mission Tools](https://github.com/MirabelleBenou/dcs-mission-tools)** (`.miz` editors)

Part of the Squadron Ready Room family.
