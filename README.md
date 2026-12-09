# DCS Mission Map

The **mission map** for DCS World: open it next to the sim during the flight and follow your route. It is **read-only** and works on **local files**, entirely in the browser — a tablet or a phone is enough, nothing is installed and nothing is uploaded.

- **Flight packages.** Open one or more packages made by the Flight Configurator of DCS Mission Plan (`dcs-flight-package-v2`, and v1; a `.json`, or a `.zip` that holds `package.json`). Every flight is drawn in its own colour; mark your own flight with a star and it is drawn solid and thicker. Each point shows its time since departure (**T+**), computed from the speeds in the package. A package carries no clock time, so there is none.
- **Layers.** Open CombatFlite layers (`.cf`) and show or hide them. The drawing tools, the ruler, the map backgrounds, the themes and the display options are those of the Route Planner.
- **Flight mode.** Night red theme, full-screen map, your current leg highlighted and the next point circled; a strip at the bottom shows the passed, next and following points. The card of a point gives its MGRS, latitude and longitude, the heading and distance of the leg, DISS-15 from the first point (Mi-24P, Mi-8), altitude, T+ and magnetic variation. The screen stays on while the mode is open, where the browser allows it.
- What you open **stays on the device** (the browser storage); reloading the page brings it back.
- French and English, with the language button of the bar.

## Open it

Open the file `dist/dcs_mission_map.html` in a browser (it is one self-contained file, offline except for the map backgrounds). A release will be published as a GitHub release tagged `MM-V<major>.<minor>.<patch>`.

## Build it

Mission Map is the Route Planner of [DCS Mission Plan](https://github.com/MirabelleBenou/dcs-mission-plan) (its "Mission Map" profile), plus what is specific to Mission Map in `mm/`. The Route Planner code is never copied here: it enters the page through the build of a clone of Mission Plan, at the commit pinned in `mission_plan_base.json`.

```
git clone https://github.com/MirabelleBenou/dcs-mission-plan mp
git -C mp checkout cf92832cc82f6599f78a19be45ca50eaa9267c80
python3 -B build_mission_map.py --mp mp            # writes dist/dcs_mission_map.html
python3 -B build_mission_map.py --mp mp --check    # builds in a temporary folder and compares with dist/
```

The build needs Python 3 (standard library only) and Node.js (the Route Planner build checks its syntax with it). It refuses a clone that is not at the pinned commit or that has changes of its own, and checks that the Route Planner still has every name Mission Map reads. Two builds give the same bytes.

## Running the tests

Python 3.13, `pytest`, `pytest-xdist` and `playwright` with Chromium. Set `MM_MP` to the clone of Mission Plan at the pinned commit, and `MM_CHROMIUM` to the Chromium executable if it is not the default one (`/opt/pw-browsers/chromium`), then:

```
python -m pytest -n 4 --dist loadfile tests/
```

## Publishing a release (maintainers)

Releases are created by the workflow `.github/workflows/release.yml`, not by hand. On `main`, `DEV_BUILD` in `version_block.py` is set to 0 and the page rebuilt, and the changes under `Unreleased` in the CHANGELOG get their heading `## MM-V<x.y.z> — YYYY-MM-DD`. Then a branch `release/MM-V<x.y.z>` is pushed: that `main` commit plus files under `.release/` only — `notes.md` (the release text), the files to download under `assets/` (`dcs_mission_map.html`; a file over 100 MB, the limit of a git push, goes in parts `.part001`, `.part002`…), and last `manifest.json` (tag, title, `main` commit, and the name, size and SHA-256 of each file). `notes.md` ends with a `## Version numbers` paragraph, the CHANGELOG's `### Version numbers` block word for word: the workflow checks it.

The workflow checks all of it, creates the release with its files, publishes it as the latest release (which creates the tag on the `main` commit) and deletes the branch. If anything fails, nothing stays published and the branch gets `.release/FAILED.md` with the reason. A branch `release/essai-<name>` runs the same checks without publishing anything and writes `.release/CHECK.md`. A scheduled workflow deletes finished branches after 7 days. A file that still carries a build number is refused.

## License

AGPL-3.0, Mission Map (see `LICENSE`). Aircraft, airfield and map data come from [pydcs](https://github.com/pydcs/dcs) (LGPL-3.0-or-later) through Mission Plan.

Part of the Squadron Ready Room family.
