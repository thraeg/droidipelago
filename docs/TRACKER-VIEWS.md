# Tracker views

Follow-up to [TRACKERS.md](TRACKERS.md) ("Regions instead of zoom" under Left to do): let the companion page
switch PopTracker between parts of a pack's tracker (items only, one map, the whole thing) so each part fills
the screen, instead of zooming into a picture of all of it.

Researched and prototyped 2026-12-03. The pack format was **read** from PopTracker 0.36.0's source and docs (the
tarball pinned in `build/poptracker.lock`) and from the four packs used in the tracker tests (Super Metroid,
Circle of the Moon, Pokemon Emerald, The Minish Cap). The prototype was **tested on PC** with Emerald (below);
not yet on a handheld.

## Verdict

**Works, with no change to the packs and a two-line change to PopTracker.** `ap_tracker.py` drops a few files
into PopTracker's user-override folder for the pack: a Lua hook, one layout file per view, and a "which view"
file that the page server rewrites. The hook notices the change and calls `Tracker:AddLayouts`, which makes
PopTracker rebuild its window with the chosen part as the root. Item and location state is untouched (it lives
in the tracker, not the layout), and the room connection stays up. The PopTracker change (in
`build/04b-poptracker.sh`) lets the window shrink to a smaller view; without it a small view sits in the corner
of a window sized for the whole tracker.

## How packs are put together

**Manifest and variants** (`doc/PACKS.md`). `manifest.json` lists `variants`, each with a `display_name` and
`flags` (`ap` = Archipelago auto-tracking). A variant is a folder in the pack that shadows the root: every file
PopTracker reads is looked for at `<variant>/<path>` first, then `<path>` (`Pack::ReadFile`). That is how the
packs here ship "Map Tracker", "Items Only" and "Vertical" variants: same scripts, different `layouts/*.json`.
Lua sees the choice as `Tracker.ActiveVariantUID`. A variant is fixed for the life of a loaded pack; changing
it means a full pack reload.

**Everything loads through Lua.** `scripts/init.lua` calls `Tracker:AddItems/AddMaps/AddLocations/AddLayouts`.
Some packs list the files directly (Super Metroid, Circle of the Moon), some through another script (Emerald's
`scripts/layouts.lua`), some choose files by variant in Lua (Minish Cap has `tracker.json`, `trackerPOP.json`,
`AP_tracker.json` and `AP_trackerPOP.json`, all defining `tracker_default`).

**Layouts are named trees.** A layout file is `{ "<name>": <node>, ... }`. Node types (the ones
`TrackerView` builds): `container`, `dock` (children placed by their `dock`: top/bottom/left/right), `array`
(by `orientation`), `tabbed` (`tabs: [{title, content}]`), `group` (a header and one child), `item`,
`itemgrid` (`rows` of item codes), `map` (`maps: [ids]`, all maps if absent), `layout` (pastes the named
layout `key` here), `recentpins`, `text`, `canvas`. Anything else is ignored (Minish Cap uses a `scroll` node
that PopTracker 0.36.0 does not build).

**Which tree is the window.** `DefaultTrackerWindow::setTracker` picks the root by the window's shape:
`tracker_horizontal` when wider than tall, `tracker_vertical` when taller, else `tracker_default`, falling back
in the order default, horizontal, vertical. The window re-picks when its aspect ratio crosses 1, and whenever a
layout is added (`onLayoutChanged`). So any view we install has to be defined under all three names, or the
pack's shape-specific one wins.

**What the four packs look like** (outline of their roots):

| Pack | Root | Named parts worth a view |
|---|---|---|
| Super Metroid | `dock`: items column (`group "Items"` → `shared_item_grid`, `group "Transitions"` → `transitions_item_grid`) + `tabbed` of 6 maps (Full Map, Crateria, Brinstar, ...). `tracker_default` and `tracker_horizontal` | items, transitions, each map |
| Circle of the Moon | `dock`: `group "Items"` → `shared_item_grid` + `tabbed` (one map in the AP layout) | items, map |
| Emerald | `dock`: `layout → map_layout` + bottom/left strip of `group "Items"` → `item_grid`, `group "Events"` → `event_grid`, `tab_switch_grid`. Only `tracker_default`; the vertical variant swaps `layouts/tracker.json` | items, events, map_layout (itself tabs of overworld/encounters) |
| Minish Cap | `dock`: `group "Inventory"` → `shared_item_grid`, `recentpins` + `tabbed` (Overworld, Melari's Mines, Maps Dungeons → `maps`, Settings) | inventory, pins, each tab |

The common shape is **an items block docked to one side and a `tabbed` of `map`s filling the rest**, with the
items block almost always a named layout (`shared_item_grid`, `item_grid`) pasted in by a `layout` node. That
is what makes generic views possible: the useful parts are either named layouts or tabs, both addressable.

## Levers PopTracker gives us

| Lever | What it does | Use here |
|---|---|---|
| User overrides (`README.md`, `Pack::Override`) | Files in `$HOME/PopTracker/user-override/<package_uid>/` are read in front of the pack's own, including files the pack does not have. Read from disk on every access, no cache. | Where all our files go. `ap_tracker.py` already sets `HOME` to the game's `tracker/` folder, so the path is ours. The pack zip stays untouched. |
| `Tracker:AddLayouts(file)` at runtime | Replaces same-named layouts (logs "replacing existing layout") and fires `onLayoutChanged("")`, which makes `TrackerView::updateLayout` rebuild the whole view. Active tab names are remembered across the rebuild. | Switching views. Emerald already does this at runtime from its map-split settings items, so it works in shipping packs. |
| `io.open(path):read("*all")` | A read-only `io` limited to the pack (`luasandbox/luapackio.cpp`), reading through `Pack::ReadFile`, so override files count. | The page's "which view" file. |
| `ScriptHost:AddOnFrameHandler(name, fn)` | `fn(elapsed)` every frame (3 a second with our `fps_limit`). | Polls the view file. |
| `Tracker:UiHint("ActivateTab", title)` | Selects the tab with that title in every `tabbed`. Also `"Zoom <map>"` and `"Pan <map>"` (0.34.0+). | Map buttons that switch tabs without a rebuild; jumping a map to where the player is. |
| Window shape | Crossing aspect ratio 1 swaps `tracker_horizontal` / `tracker_vertical` live. | Free second view for packs that define both; also a trap (above). |
| Hotkeys | F5 / Ctrl+R reload. Without changed files this is a **state reset** (`loadState(..."reset")`), not a reload. | Avoid. Never send F5 to switch views. |

There is no command line, socket or hotkey that selects a layout, and the variant can only change by
reloading the pack (which reconnects to the room and is announced there).

## How it works (prototype)

```
ap_tracker.py                                   PopTracker ($HOME/PopTracker/user-override/<package_uid>/)
 ├─ before start: init.lua override, hook ──►    scripts/init.lua       the pack's own, wrapped, then our hook
 ├─ follows poptracker.log:                      droidipelago/hook.lua  reads view.txt 5 times a second
 │    'Loading layouts from "<file>"'            droidipelago/views/v<n>.json
 ├─ writes views/v<n>.json, one per part         droidipelago/view.txt  ◄── ap_panel.py: POST /api/tracker/view
 └─ publishes "views" in tracker.json                                        (resize the window, then write)
```

1. **Hooking in** (`install_views`). PopTracker reads `scripts/init.lua` through its normal lookup (variant copy
   first, user override in front of both), so the override goes where the pack's own file was found. It holds
   the pack's text wrapped so a top-level `return` stays legal, then our hook:

   ```lua
   (function(...)
   -- the pack's scripts/init.lua, unchanged
   end)(...)
   ScriptHost:LoadScript("droidipelago/hook.lua")
   ```

   The hook is a frame handler that reads `droidipelago/view.txt` with PopTracker's pack-only `io.open` (it
   reads override files too) and, when the text changes, runs its lines: `layouts <file>` calls
   `Tracker:AddLayouts`, `tab <title>` sends `UiHint("ActivateTab")`. All the logic stays in Python.

2. **Which files the pack loaded.** No proxy around `Tracker` was needed: PopTracker itself prints
   `Loading layouts from "<file>"...` for every `AddLayouts` call, at start and at runtime, and `ap_tracker.py`
   already follows its log. Replaying those files in Python (variant copy first) gives the named layouts
   PopTracker holds, whatever Lua logic chose them (Minish Cap builds its file names in Lua). "All" is
   `AddLayouts` again on the files that defined a root name, in their order. Only those, so runtime swaps such
   as Emerald's map split are left as the player set them.

3. **Views** (`view_parts`, `make_views`). From the root PopTracker picks for the window's shape, walk through
   plain containers and docks and stop at: a titled `group` (its header is the title: "Items", "Events"), a
   `tabbed` ("Map" when it holds maps), a `map`, an `itemgrid`, `recentpins` ("Pinned"), or a `layout`
   reference. A reference to a structural layout is walked into; if that gives one part, or only maps, the
   view keeps the reference itself so the pack's own runtime swaps still show. Titles are de-duplicated. Each
   view file defines only the root names the pack defines (so "All" can put every one back). Fewer than two
   parts: no views.

   **Subviews.** A part that holds exactly one set of tabs (PopTracker's `tabbed`, found through references
   and plain containers but not inside another set) also gets one view per tab, marked with `"parent"`: Super
   Metroid's Full Map / Crateria / Brinstar / ..., Emerald's Hoenn / Encounters / Cities / Routes / Other /
   Pokedex. `tabbed` is the one general way packs put named screens behind buttons, so no per-pack hints are
   needed. A tab that holds tabs of its own (SMZ3's Map > Dungeons, Emerald's Cities > Western Cities >
   Littleroot) gets views for those too, marked with the tab's view as `"parent"`, up to `SUB_DEPTH` (4)
   levels below a part. The views are made level by level, and a set of tabs that would take the list past
   `MAX_VIEWS` (200) is left out, so in a pack as deep as Emerald it is the deepest ones that go (they are
   still there as PopTracker's own tab row). A subview shows the tab's content without the tab row.

4. **Switching** (`set_view`, called by the page server). Resize PopTracker's X window first (Xlib
   `XResizeWindow`; there is no window manager), to the view's size (`view_size`): for a part that is one map,
   or a set of tabs whose first tab is one map, the map picture's own shape (read from the PNG or GIF header of
   the `img` in the pack's map files, which `ap_tracker.py` finds from the `AddMaps` calls in its scripts),
   as big as fits in the starting window, plus 22 px for a tab row; for other maps the starting size; for the
   rest 120x120. So a map fills its window instead of sitting between black bars (PopTracker keeps a map's
   shape inside whatever window it has). Wait 0.7 s (PopTracker draws three frames a second), then write
   `view.txt`. The new layout's minimum size then makes PopTracker grow the window to exactly what that part
   needs, and the page shows the window scaled to fit, so a small part fills the screen. `set_view` answers
   only when PopTracker's log says it loaded the view's file and, if the window changes size, that it resized
   (at most 0.8 s more), plus 0.35 s to draw; at most 4 s in all. Every PopTracker start resets `view.txt`
   (All), because the window starts at the All size.

   The views are worked out again whenever the pack loads layouts or the All window changes size, and only
   from the All window: a resize while a part is shown (or during a switch: `set_view` marks one with
   `logs/tracker.switching`) is that part's window, whose shape could make the other root (wide or tall) look
   current. Without that, SMZ3's list changed under the player after each switch ("Both" came and went).

5. **PopTracker change.** PopTracker only grows its window: `TrackerView::updateLayout` clears the widgets but
   keeps the old minimum size, and the window's "layout changed" handler resized the window before lowering
   SDL's minimum size, so SDL held the resize at the old minimum. `04b-poptracker.sh` now resets the view's
   minimum size on a rebuild (`_minSize = {0,0}` after `_layoutRefs.clear()`) and swaps those two calls. Both
   are small enough to offer upstream.

6. **Page** (`ap_panel.py`). The tracker bar's free left part (`#tnav`) lists the views (All first; it scrolls
   sideways when they do not fit) while the PopTracker picture is shown; a tap posts `/api/tracker/view` (same header and host rules as the other posts)
   and looks again quickly. The current view is read back from `view.txt`. A view with subviews has a "…"
   after it that opens their list; while a subview is shown, the "…" carries its name ("Crateria ▾"), and
   when that subview has subviews of its own, another "…" follows it, and so on down to the view shown. The
   right part's buttons are stretched to the bar's height, so they are as tall as the view buttons.
   From the tap until the server's answer and the next new picture (or the same picture again), the picture
   is hidden behind a spinner, so the window's in-between states (the new size with the old view in it) are
   never shown; at most 6 s. The picture is cut from Xvfb's screen at the window's size as X reports it
   (`window_size`), not the size in `tracker.json`, which follows PopTracker's log about a second late. When
   the buttons do not all fit, the bar scrolls to the current one.

   The companion app keeps the page open from one game to the next, and the next game often answers on the
   same address, so the app went on running the previous version's script. The server now gives the page a
   version id (a checksum of the page) in the page and in every `/api/log` answer; a page that sees another
   id reloads itself.

**Cost.** One tiny file read five times a second inside PopTracker, and a layout rebuild only on a tap.
PopTracker's CPU stayed at about 9% of a core in the PC test with views switching (the same as without).

## Tested on PC (2026-12-03)

`tools/test-tracker.sh` (local room, solo Emerald seed, `apsay.py` for checks) with the Emerald pack's vertical
variant, the patched PopTracker build, and the companion page in a browser at a 540x620 viewport:

- The hook loaded from the override; the pack started and auto-tracked as before ("Server connected").
- Views found: All, Map, Items, Events, Tab Switch Vertical (the last is Emerald's own tab-switch toggles;
  harmless, a per-pack hint could hide it).
- Each switch applied within one PopTracker frame after the page's request; the window sizes were Items
  220x366, Events 220x340, Map 800x920, All 995x920, the same on repeated switches.
- Before the PopTracker change: no shrink (Items in the corner of 995x920); after the first half of it,
  Items was held at the previous minimum (995x816). Both fixed as above.
- On the page: the Items view filled the screen at about three times its size inside All; a tap on an item
  there marked it (taps map correctly in a small window); back on All the item was still marked; the room
  connection showed "tracking" throughout.

## Tested on a handheld (2026-12-03)

AYN Thor (DroidDeck, x86 translation), Super Metroid through RetroArch and SNI on a real room, the
`Cyb3RGER_sm_ap_tracker` pack (variant `standard`), the companion page from a PC through an adb port forward:

- Views found: All, Items, Transitions, Map (the same as generated offline).
- A switch takes about 1.6 to 1.8 s from the tap until the new window size is on the page (0.7 s of it is
  the deliberate wait between the resize and the layout load). Sizes: Items 343x180, Transitions 710x358,
  Map and All 1280x728, the same on repeated switches.
- Every view drew correctly, and All came back unchanged. A tap on an item in the Items view marked it, and a
  right-click unmarked it.
- The first run found a launcher race, not caused by views: the launcher starts the tracker with the room's
  saved address, then finds the room on a new port and writes the note to `client.log`. The tracker, slow to
  start under translation, began reading `client.log` after that note, so PopTracker joined the old port and
  stopped on a modal "Invalid Slot" dialog, which also stops the view hook. `ap_tracker.py` now takes the newest
  "the room's address is now" note from `client.log` before it starts PopTracker. Tested on the Thor: the
  tracker logged the move and PopTracker joined the new port.

Later the same day, with subviews, map-shaped windows, the spinner and the greyed Fit, on the Thor:

- **SMZ3** (`Dessyreqt_smz3-ap-tracker`): All, SM Items, Z3 Items, Boss Tokens/Dungeon Info, Prize Packs, Map,
  and under Map: Both, Super Metroid, Link to the Past, Dungeons. Each switch showed only the finished view,
  2.0 to 2.9 s after the tap (about a second more than before the spinner, which waits for PopTracker to
  draw). The Super Metroid map got an 881x728 window instead of 1280x728 and filled the bottom screen.
- **Super Metroid** (Cyb3RGER pack): only generated offline with these changes (Full Map, Crateria, Brinstar,
  Norfair, Wrecked Ship and Maridia under Map; Full Map 869x728); not run on the Thor again.
- **Emerald** on PC (`tools/test-tracker.sh`): Hoenn, Encounters, Cities, Routes, Other and Pokedex under Map;
  the "..." list opens, closes on a second tap or a tap elsewhere, and shows "Cities ▾" while Cities is shown.
  With subviews nested: Map > Cities > Western Cities > Littleroot > Professor Birch's Lab, each "..." opening
  the next level's list and each switch 2.1 to 2.5 s; picking Eastern Cities from the second "..." dropped
  the levels below it, and Map took the bar back to "Map | …". Every button on the bar measured 28.9 px tall
  (the right-hand ones were 24 and 27.5 before). Offline, SMZ3 gives 34 views, Dungeons with its 13 dungeon
  maps among them; Emerald stops at 200. Not run on the Thor.
- Hover: a tap on a map spot shows its pop-up (Super Metroid's "Missile (Crateria gauntlet left)") and does
  not mark it. That pack's items have no pop-ups.
- The companion app showed the previous version's page until it was restarted (fixed above, by the page
  reloading itself; tested on the Thor: after a new start the page reloaded with no restart of the app).

Not tested: Circle of the Moon and Minish Cap at runtime (their views were only generated offline from the
pack files: CotM Items / Map), packs with a variant-specific `init.lua`, a PopTracker restart while in a view,
and the bottom screen in the companion app itself (the page was viewed from a PC).

## Left to do

- **A map view on a page much wider or taller than the map** still has bars on the page (the window has the
  map's shape; the page fits that window to its own shape). Zooming the page's picture to fill would cut the map off.
- **Per-pack hints** in `tracker_packs.json` (`"views"`: rename, hide, order) for packs where the generic list
  is poor (Emerald's tab-switch grid).
- **Offer the two PopTracker changes upstream.**

## Why not the alternatives

- **Choose a variant per view and reload the pack:** a reload reconnects to the room (announced to every
  player each time), takes seconds on a 26 MB pack under translation, and most packs have only one AP map
  variant anyway.
- **Crop regions of the full picture:** PopTracker has no way to report where a widget is, so regions would
  need per-pack pixel coordinates, and a cropped map stays as small as it was in the full layout. A rebuilt
  layout gives the map the whole window.
- **A second PopTracker per view:** double the memory and CPU of the most expensive part of the tracker.
- **Tabs we add and the page clicks:** works, but needs the tab bar's geometry and spends screen space on it.
- **Room data storage as the channel:** PopTracker's Lua can watch Archipelago data storage keys, but that
  sends every view change through the internet server and stops working while disconnected.
