# Changelog

All notable changes to **DCS Mission Map**, newest first. Format loosely follows [Keep a Changelog](https://keepachangelog.com).

### Version numbers

Each release is a GitHub release tagged `MM-V<major>.<minor>.<patch>`:
- **major**: a redesign, or a file format that breaks;
- **minor**: a new screen or function, or a change visible everywhere;
- **patch**: fixes.

Between two releases, the hosted version shows its build number at the bottom of the legend, under *Manage* — `MM-V1.0.0+3` is the third update since 1.0.0. A released file shows none.

## Unreleased

- Opened from a mission of the Ready Room more than a week ahead, or that began more than 12 hours ago, a pilot present at it can now share packages, layers and drawings there, as within the week, and the map shows the mission's title, day and theatre; until now they could only look.

**The map takes the whole screen**
- The side panel is gone: the map fills the screen under the bar, on a computer, a tablet and a phone.
- The legend stands on the map: one tick box per flight and per layer shows or hides it, next to the sample of its line, the star of your flight and the list of its points. *Manage* shows the files, *Replace*, *Remove* and *Rename*.
- On a wide screen, the legend folds into its title and stays as you left it. On a phone, it is a drawer at the bottom of the map, closed when the page opens.
- The view opens on the flights without hiding them under the legend, and a bubble opened on the map moves clear of it.
- In the bar, the sharing label is as tall as the buttons next to it.

**The flights on the map**
- Your flight is drawn in black ink on a cream outline. Each other flight has its own colour, line pattern and letter, on the map, in the legend and on the flight board; red and blue are left to the coalitions. In a shared mission, a flight has the same letter for everyone.
- Your flight is always drawn above the others.
- The labels of the points no longer cover each other, nor the routes: each one takes the first free place around its point, inside the screen, and a thin line ties it to its point when it stands further away. Your flight comes first, then the departures; the name of a point of another flight waits for a closer zoom when there is no room. Names are cut at 16 characters.
- On a phone, the search opens under *Read*, *Draw* and *Ruler*, no longer behind them.

**The threats**
- The fire range of a threat is hatched, by day as at night. With Relief, only the ground where it sees you at the checked height is hatched, and the fire range keeps its outline. What only a radar sees, out of any fire range, is tinted without hatching. Detection stays a dashed circle, without hatching; a radar, which does not fire, is dashed too.
- The circles are thicker, on a light outline by day and a dark one at night, and each carries a label with the name of the threat and its range.
- At night, the threats, their panel and its slider are red-orange like the rest of the map.

**The Battleground layer**
- Opened from the Ready Room, the map shows the drawings made in DCS Battleground on the server, read-only, with their cards and photos. The layer loads by itself, then again every 5 minutes; the button of its line in the legend reloads it at once.
- Its line tells when it was last updated, and its tick box hides it. It is never saved on the device nor shared as a file of the mission.
- At night, the photos and the button of a card are red-orange like the rest of the map.

**On the Route Planner of DCS Mission Plan 2.5.0**
- *DCS map* is the default base map, and Cold War Germany has its own, sharper up to the airfields; *Paper* and *Dark paper* are offered on every theatre that has a paper map online.
- *Intensity*, under *Base map* in *Display*, softens the base map and its relief from 20 to 100%.
- When the base map cannot be reached, a small tag says so instead of a banner, and the grid always carries a simple coastline.
- The + and − buttons are gone: zoom with the wheel, a pinch, the + and − keys or a double click. The sources and credits sit behind a small *i* at the bottom right of the map.
- With Relief on, in Read mode, a tap on a point of a layer opens its sheet again.
- The bar is calmer: amber only marks what you act on. The Soviet theme uses a grey-beige paper and army green.

**Flight mode**
- One flight board takes the place of the strip and of the point card. It stands at the bottom of an upright screen and on the right of a wide one, follows the screen when you turn it, and never covers the map.
- The board gives the next point, its heading, distance and T+, then MGRS, DISS-15, latitude and longitude, the magnetic variation, and all the points of the flight: touch one to read it, on the board or on the map.
- *Fold* and *Open* are always at the same place. Folded, the board keeps the next point and its button. It stays folded or open when you turn the screen; on an upright phone, it starts folded.
- The ▶ button now says what it does: *POLIS passed*. At each point passed, the map moves to the current leg, on every screen; it zooms out only when the leg does not fit, and never zooms in by itself. The new target button frames the leg.
- Without a flight of your own, there is no board and the map takes the whole screen. Touch a point of a route to read it, and *This is my flight* makes that flight yours. *Change flight*, behind the settings of the board, lists them all.
- Day and night have their button at the top left, under the search.
- The bar goes away: the map takes the whole screen. An amber tag, *In flight*, shows that the mode is on; touch it to leave. *Open*, *Display*, the theatre, the theme and the language come back with the bar.
- In a shared mission, a label under the tag says *Shared*, or *Sharing interrupted*. By day, it no longer turns red while sharing works.
- The full screen button only shows when the browser has left the full screen, to ask for it again.
- The night is much darker, and red-orange only: the base map is almost black, and nothing stays white, cream or amber, on the map (airfields, grid, next point, layers) nor in the menus.
- At night, the current leg shows by its shape, a wide line cut by dark dashes. Layers and threats take a single orange; military symbols keep their shape, drawn in outline.
- On a phone, the base map tag no longer runs into *Screen kept on*.
- The other flights are no longer faded; at night, your flight is bright red and the others dark red.
- *Screen kept on* shows for a few seconds, then leaves the map clear; if the screen may go to sleep, the warning stays.

## MM-V1.2.1 — 2026-12-17

- Opened from the Ready Room, Mission Map on your local files now has a *My missions* button that takes you back to your missions of the week.
- In flight mode, the point card no longer runs off a short screen, such as a phone held sideways: it stays within the visible area, scrolls inside, and its ✕ is always in reach.

## MM-V1.2.0 — 2026-12-13

**On the Route Planner of DCS Mission Plan 2.4.0**
- The Germany Cold War map has the airfields, stands and towns of DCS 2.9.32, with 20 new airfields.
- The Afghanistan map shows its 26 airfields, and flight packages made on it now open, where they were refused.
- Right-click the map, or long-press it on a touch screen, to get the coordinates of that point: MGRS, degrees and decimal minutes, degrees, minutes and seconds, and the ground elevation where Relief is on, each with its *Copy* button. With a mouse, a strip at the bottom of the map shows the MGRS under the pointer.

**Flight mode**
- At night, the coordinates bubble and the MGRS strip are in the red of flight mode, and neither is hidden behind the card of a point.

**Shared through the Squadron Ready Room**
- *Remove*, next to *Rename*, takes your whole shared drawing away in one go, for everyone; it also goes from your other devices.

## MM-V1.1.0 — 2026-12-10

**Shared through the Squadron Ready Room**
- Opened from a mission of the Squadron Ready Room, Mission Map shares it: the flight packages and layers that the pilots present at the mission open are dropped into it, and everyone sees them, live, with who dropped each one.
- Replace or remove your own packages; those in charge of the mission can also remove anyone's.
- What you draw is shared too, as one layer per pilot, which you can rename.
- Opened from the Ready Room's tile, Mission Map lists your missions of the coming week, the next one first; or keep to your own files.
- A package made for another theatre than the mission's is listed, greyed, and not drawn.
- If the connection drops, the map keeps what it has and says that sharing is interrupted; it comes back by itself.
- Outside the Ready Room, nothing changes: your files stay on your device.

## MM-V1.0.0 — 2026-12-09

**The mission map, read-only**
- Open one or more flight packages from the Flight Configurator (`dcs-flight-package-v2`, and v1) and see every flight on the map, one colour per flight; routes cannot be edited.
- Packages from different theatres can stay open together: the map shows one theatre at a time, chosen as in the Route Planner; opening a package moves the map to its theatre, and the panel names the other theatres that have packages.
- Mark your own flight with ★, one per theatre: it is drawn solid and thicker, the others dashed; hide or show any flight.
- Each point shows its time since departure (T+), computed from the speeds in the package.
- What you open stays on this device: reloading the page brings it back.

**Layers**
- Open CombatFlite layers (`.cf`) and show or hide them; the drawing tools of the Route Planner stay available.

**Flight mode**
- ✈ Flight: night red theme, or a day mode in the colours of the chosen theme; the map takes the whole screen, and the browser goes full screen where it allows it; your current leg highlighted and the next point circled; the strip at the bottom shows the passed, next and following points; ◀ ▶ move the next point by hand. It opens even before you choose your flight (★): the strip then only says that no flight is chosen.
- In flight mode, the full-map button shows whether the page is in full screen; touch it to leave full screen and stay in flight mode.
- The point card: MGRS, latitude and longitude, heading and distance of the leg, DISS-15 from the first point (Mi-24P, Mi-8), altitude, T+ and magnetic variation; on a phone the map recentres on the point above the card; ⚙ chooses the lines it shows, kept on this device; a point on an airfield offers the airfield's charts, as the Route Planner shows them.
- The screen stays on while flight mode is open, where the browser allows it.

**Built on the Route Planner**
- Mission Map is built from the Route Planner of DCS Mission Plan `MP-V2.2.0` (its "Mission Map" profile): same map backgrounds, themes, display options, ruler and drawing tools.
- The full-map button of the Route Planner also puts the browser in full screen, where it allows it.

**The Squadron Ready Room family**
- The top bar carries the family's pictogram before the Mission Map title, and a *Squadron Ready Room family* line sits at the foot of the panel.
- Mission Map can also be used online, with nothing to download: the hosted version follows the latest update and shows its build number.

**Repository**
- Releases are published by a workflow: pushing a branch `release/MM-V<x.y.z>` with the release text, the file and a manifest creates the release and its tag; finished branches are deleted after 7 days. Nothing changes in the map itself.
