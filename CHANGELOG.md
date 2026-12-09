# Changelog

All notable changes to **DCS Mission Map**, newest first. Format loosely follows [Keep a Changelog](https://keepachangelog.com).

### Version numbers

Each release is a GitHub release tagged `MM-V<major>.<minor>.<patch>`:
- **major**: a redesign, or a file format that breaks;
- **minor**: a new screen or function, or a change visible everywhere;
- **patch**: fixes.

Between two releases, the hosted version shows its build number at the bottom of the panel — `MM-V1.0.0+3` is the third update since 1.0.0. A released file shows none.

## Unreleased

**The mission map, read-only**
- Open one or more flight packages from the Flight Configurator (`dcs-flight-package-v2`, and v1) and see every flight on the map, one colour per flight; routes cannot be edited.
- Mark your own flight with ★: it is drawn solid and thicker, the others dashed; hide or show any flight.
- Each point shows its time since departure (T+), computed from the speeds in the package.
- What you open stays on this device: reloading the page brings it back.

**Layers**
- Open CombatFlite layers (`.cf`) and show or hide them; the drawing tools of the Route Planner stay available.

**Flight mode**
- ✈ Flight: night red theme, full-screen map, your current leg highlighted and the next point circled; the strip at the bottom shows the passed, next and following points; ◀ ▶ move the next point by hand.
- The point card: MGRS, latitude and longitude, heading and distance of the leg, DISS-15 from the first point (Mi-24P, Mi-8), altitude, T+ and magnetic variation; on a phone the map recentres on the point above the card.
- The screen stays on while flight mode is open, where the browser allows it.

**Built on the Route Planner**
- Mission Map is built from the Route Planner of DCS Mission Plan `MP-V2.2.0` (its "Mission Map" profile): same map backgrounds, display options, ruler and drawing tools.
