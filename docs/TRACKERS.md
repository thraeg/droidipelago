# Trackers

Roadmap workstream 4: show the tracker a game's setup guide recommends, live, on the bottom screen of a
two-screen handheld (or beside the game on one screen), with nothing to type.

Researched and built 2026-12-01. Each claim says whether it was **read** (source, docs, release pages),
**tested on PC** (WSL, Debian 11 test chroot) or **tested on a handheld**.

## Verdict

**PopTracker, run inside the game's session in a screen of its own (Xvfb), shown on the companion page.**
The page (`ap_panel.py`, the one the Droidipelago Companion app shows) gets a Tracker tab with PopTracker's
picture; a tap on it is a mouse click there. PopTracker joins the game's room and slot by itself from the
command line, so the player only drops the pack's zip into `Droidipelago/trackers`.

Why this route:

- PopTracker packs are what the guides name: 21 of them (see [CATALOG.md](CATALOG.md#trackers)), six for
  core games that already run or should run in Droidipelago.
- PopTracker has no web interface and nobody renders its packs on the web (read, below), so the choices were
  "PopTracker's own window somewhere" or "reimplement packs", and the second is a project of its own.
- A window on the bottom screen is not possible from the game's session (SECOND-SCREEN.md: DroidDeck offers
  no way, and Desktop mode's Firefox already ran the Thor out of memory). A picture on the companion page
  needs nothing on the Android side beyond the app that already exists.
- PopTracker 0.35.4 and later take `--ap-host`, `--ap-slot` and `--ap-password`, and connect as soon as the
  pack is loaded: the launcher knows all three.

## What the guides recommend, by kind

**PopTracker packs** ([PopTracker](https://github.com/black-sliver/PopTracker), GPL-3.0). For the core games
that run or should run in Droidipelago (read on each repository, 2026-12-01):

| Game | Pack | Licence | Auto-tracks from the room |
|---|---|---|---|
| Pokemon Emerald | [Archipelago-Emerald-AP-Tracker](https://github.com/seto10987/Archipelago-Emerald-AP-Tracker) 2.1.1 (source zip, no release asset) | MIT | yes (README; tested on PC) |
| Mario & Luigi: Superstar Saga | [MLSS-PopTracker](https://github.com/seto10987/MLSS-PopTracker) 2.0.3 (source zip) | MIT | yes (README) |
| Pokemon Red and Blue | [rby-ap-tracker](https://github.com/palex00/rby-ap-tracker) 3.3.1 (the guide's `rb_tracker` moved there) | MIT | yes (README) |
| Super Mario World | [SMW_AP_Tracker](https://github.com/PoryGone/SMW_AP_Tracker) 2.2.1, `super_mario_world_randomizer.zip` | MIT | yes (an `ap` variant in its manifest) |
| Castlevania: Circle of the Moon | [Circle-of-the-Moon-AP-Tracker](https://github.com/BowserCrusher/Circle-of-the-Moon-AP-Tracker) 2.4.3 | none stated | yes (README) |
| EarthBound | [earthbound_poptracker](https://github.com/PinkSwitch/earthbound_poptracker) 4.2.3 | none stated | yes (an `ap` variant) |
| The Legend of Zelda | [tloz_brooty](https://github.com/Br00ty/tloz_brooty) 1.5.5.1 | none stated (joke section) | yes (README) |

The rest of the 21 are for games that need work first (The Wind Waker, DOOM, Aquaria, Celeste 64, APQuest)
or are PC games. Only `ap_emerald` and `pokemonrb_ap` are in PopTracker's community pack list, so PopTracker's
own "install pack" knows only those two.

**Web trackers.**

- The room's own tracker on archipelago.gg (read in Archipelago 0.6.8 `WebHostLib/tracker.py`): a per-player
  page at `/tracker/<tracker id>/<team>/<slot>`. Game-specific pages exist only for A Link to the Past,
  Ocarina of Time, Timespinner, Super Metroid, ChecksFinder and Starcraft 2; every other game gets the generic
  list of items and checks. `/api/room_status/<room id>` gives the tracker id and the players, and
  `/api/tracker/<tracker id>` the checks and items of every slot as JSON (cached for 60 s, from the room's
  saved state). The site sends no `X-Frame-Options` or `frame-ancestors` header and its API answers any
  origin (checked with `curl -I`), so the companion page could frame or fetch it. It needs internet on the
  handheld and shows no map or logic. The companion page already links the room page.
- TUNIC's [web entrance tracker](https://scipiowright.gitlab.io/tunic-tracker/): a PC game.
- Link's Awakening DX's Magpie: opened by its client's "Open Tracker" button. Link's Awakening DX needs work
  before it runs at all (CATALOG.md).

**Trackers in the game or its client** (15 games, CATALOG.md): these come with the game, nothing to do here.

**Universal Tracker** ([FarisTheAncient/Archipelago](https://github.com/FarisTheAncient/Archipelago), MIT,
`tracker.apworld` v0.3.9 for Archipelago 0.6.9; read): works for any game from the game's own logic, but it
regenerates the multiworld from the player's yaml (only some worlds can do without), and its useful view is a
Kivy window. It has a text mode (`--nogui --list`, `/locations_in_logic`) whose output the companion page
could show as a list. It is a community apworld, so the player would supply it. A candidate for later, for
games without a pack.

## PopTracker on the handheld (read, then tested on PC)

- **Builds:** v0.36.0 (25 Oct 2026) ships an x86-64 AppImage and Ubuntu 22.04 builds for x86-64 and aarch64
  (glibc 2.35, SDL 2.0.18 or newer). Droidipelago's libraries come from Debian 11 (glibc 2.31, SDL 2.0.14), so
  `build/04b-poptracker.sh` builds PopTracker from its source release in the Debian 11 chroot against SDL
  2.30.9, SDL2_ttf 2.22.0 and SDL2_image 2.8.2 built there too (pinned in `build/poptracker.lock`). `build.sh` runs it
  in every mode (Docker, `--chroot`, `--here`) and it skips itself when the staged build already came from the
  same pins and script; the four source tarballs go to `dist/poptracker-sources/` and onto every release. Three small
  changes to the source, all in the script: a cast GCC 10 needs in two places, a longer nap between
  input checks (8 ms instead of 1 ms) so that an idle PopTracker under translation does not wake a thousand
  times a second, and no pack-update check on load (see "PopTracker's questions" below). It runs under x86 translation like the rest of the runtime; a native ARM build would need
  an arm64 library set the build does not have.
- **No GPU needed:** its renderer is SDL's own; with `software_renderer` on it draws in software (read in
  `src/uilib/ui.cpp`).
- **No web interface, no render-to-file:** PopTracker's HTTP code is a client only; its only listener is the
  emulator connector; the "broadcast view" is a second window; state export is a manual file dialog. A WASM
  build is "not supported at the moment" (Makefile) and issue #378 (web/mobile build) is open. No web renderer
  of PopTracker or EmoTracker packs was found.
- **Only the room feeds it.** A pack for a SNES game also reads the game's memory through SNI when it finds
  one (its "SNES" auto-tracker), and SNI then probes RetroArch. On the Thor with Super Metroid, SNI logged a
  client named PopTracker reading through RetroArch, and RetroArch crashed seven seconds after it started,
  twice, ending the game. `ap_tracker.py` therefore sets PopTracker's `usb2snes` address to
  `ws://127.0.0.1:9`, where nothing listens (an address with a port replaces PopTracker's defaults, read in
  `src/core/autotracker.h`). PopTracker retries that address once a second, which only adds lines to
  `poptracker.log`. Its emulator-connector server (port 43884, on all interfaces) starts only for N64 packs
  or packs flagged `luaconnector`; none of the packs above is.
- **No questions at start:** first-run Yes/No dialogs (update checks, EmoTracker packs) are skipped by
  writing `check_for_updates` and `add_emo_packs` into its `PopTracker.json` beforehand. It still asks
  GitHub's pack list whether the pack has an update (one HTTPS request at start; nothing is installed).
- **Window shape:** PopTracker picks the pack's `tracker_vertical` layout when its window is taller than wide.
  Packs without one (Circle of the Moon) put the map beside the items, and a tall window cuts the map off
  (tested on PC). So `ap_tracker.py` gives packs with a vertical variant or layout an 800x920 window (about
  the Thor bottom screen's shape) and the others 1280x760, and prefers a variant named "vertical".
  PopTracker widens the window when a layout needs more (Emerald's vertical variant: 995x920).

## How it works

```
launch.sh ──► ap_tracker.py ──► Xvfb :90-:99 (1600x1600, -fbdir: the screen as a file)
                  │                 ▲
                  │                 └── PopTracker --ap-host <server> --ap-slot <slot> [--ap-password] <pack>
                  │                          └── joins the room as a "Tracker" (sends nothing)
                  └── logs/tracker.json: display, screen file, window size, or a problem for the player
ap_panel.py ◄── companion page: GET /api/tracker/frame  (BMP of PopTracker's window, 204 if unchanged)
                                POST /api/tracker/input (x, y, button) ──► XTest click on that display
```

- `ap_tracker.py` (unless `TRACKER=0` or `AP_PANEL=0`) starts when the page's Tracker tab is first opened:
  `launch.sh` writes its command line to `logs/tracker.start` (owner-only, as it may hold the password), and
  `ap_panel.py` runs it and deletes the file when a `/api/log` poll carries `tracker=1`, which the page adds
  while the tab is open. Until then `/api/log` reports the tracker as `startable`, so the tab is there. A
  player who never opens the tab never pays for `ap_tracker.py`, Xvfb and PopTracker, all under x86
  translation; nothing is lost by starting late, since PopTracker reads the slot's state when it joins.
  `TRACKER_LAZY=0` starts it with the game, as before. On the Thor, the tracker's three processes took about
  170 MB (PSS: `ap_tracker.py` 52, PopTracker 84, Xvfb 32, with a small pack) beside a PC game.
  `wait_for_emulator` returns at once when the game was already up (the usual case for a lazy start), and
  knows a PC game is up from `launch-pcgame.sh`'s "started (attempt" line: before, it waited its full 110 s
  for PC games. Opening the tab during Hollow Knight showed the tracker 7 s later. It chooses the pack (next
  section). The slot and game come from the patch file (or `SLOT=`), the server and password from the launcher.
  A game file has no patch file, so `ap_tracker.py` asks the room which game the slot plays (`room_game`):
  it connects the way PopTracker does, with the `Tracker` tag, no items and no game, reads the slot's game
  from `Connected`'s `slot_info` (or from `RoomInfo` alone when the room has one game), and leaves. It tries
  `wss://` then `ws://`, and again every 10 s for a minute while a sleeping room wakes. Before this, a game
  file gave the tracker no game at all, and it reported no pack for `''` (Final Fantasy on the Thor). It writes PopTracker's settings so no first-run question appears, with
  software rendering and 3 frames a second, and with PopTracker's SNES connection pointed at a dead
  loopback port (below). It restarts PopTracker if it exits (five times at most), restarts
  it on the new address when the launcher notes "the room's address is now ...", and stops it and Xvfb
  with the launcher. Optional `TRACKER_IDLE=<seconds>` freezes PopTracker while nobody has fetched its
  picture for that long (it rejoins the room when looked at again; off by default because every rejoin
  is announced to the room).
- The page has one fixed top line: room status (cut short with "..." when long), "Room page", and a
  Messages / Tracker switch. Under it, a bar for the view shown: the message filters (All, Items, Hints)
  or the tracker's (PopTracker, Room tracker, Fit, Restart, its connection).
- The page's Tracker tab has two views: **PopTracker** (the picture) and **Room tracker**, the room's own
  per-slot page from the website the room is on, in a frame. For that the page asks the site's
  `/api/room_status/<room>` (allowed from any origin) for the tracker id and the slot's number, from the
  room page the launcher already opens and the slot `ap_tracker.py` reports; it loads once and the site's
  page refreshes itself. It needs internet and works only for rooms on a website, not for a local
  server. Without a pack the tab opens on it. The site's page puts the cursor in its search box when it
  loads; in the companion app that brought up the keyboard and could take the controller from the game
  (seen on the Thor), so the page takes focus back from the frame for five seconds after it loads.
- The screen reaches the page without any X client: Xvfb keeps its framebuffer in a file (`-fbdir`), and
  the page server sends the window's rows as an uncompressed BMP (no encoding work for Python under
  translation; about 3 MB over loopback, only when the picture changed). The page asks every 10 s, every
  0.2 s for three seconds after a tap or after the tab is opened.
- Taps go back through XTest (`libXtst`, bundled). A tap is a left click where it lands and leaves the
  pointer there, so PopTracker shows its hover pop-ups (a map spot's checks). A long press (450 ms) is a right
  click, and so is every tap while the bar's right-click button (a mouse icon) is on: packs switch items and checks off with a
  right click, and a toggle is easier to find than a long press and quicker for several items in a row. The
  companion app turns off the WebView's own long press, which otherwise cancelled the touch at about 500 ms,
  before the page's timer. Two fingers zoom the picture (up to 8 times, around the point between them) and move it; zoomed
  in, one finger moves it, otherwise a vertical drag turns the wheel. "Fit" shows the whole window again.
  The zoom is done by the page on the picture it already has, so it costs PopTracker and the game
  nothing. The same safety rules as the rest of the page apply: loopback
  only, Host checked, the `X-Droidipelago` header required, coordinates clamped to the window, only
  buttons 1, 3, 4 and 5.
- **PopTracker's menu bar is not shown and cannot be tapped.** Its top 32 pixels
  (`src/ui/defaulttrackerwindow.cpp`) hold Load Pack, Reload, state import and export, the broadcast view,
  pack settings and the auto-trackers' switches. On the Thor a player tapped Load Pack. It opens a chooser
  over the whole window that lists only packs installed in PopTracker's own folders (not ours, so the game's
  pack was not even in its "Recents"), with no way back on a touch screen. The page server now cuts those
  rows from the picture and adds them to every tap's height, so no tap lands there. The menu bar also
  held PopTracker's green/red "AP" light. Instead, `ap_tracker.py` reads "APClient: Server connected /
  disconnected" from PopTracker's log, and the page shows a green or red dot in its tracker
  bar. For that, PopTracker's output must reach the log line by line. Into a file, C's stdio buffers it
  (the connected line could stay unwritten), so PopTracker runs with coreutils' `libstdbuf.so` preloaded
  and `_STDBUF_O=L` (what `stdbuf -oL` does; the library is bundled from Debian 11). A pseudo-terminal
  would also do, but the test chroot has none, and the handheld's environment was not checked.
- **Restart:** a button in the tracker bar (`POST /api/tracker/restart`, same header rules) asks
  `ap_tracker.py` to start PopTracker afresh, for any state a tap cannot undo. PopTracker can ignore
  SIGTERM when stuck (seen on the Thor in that chooser), so it gets SIGKILL after five seconds.
- PopTracker's questions: it looks for pack updates on every load and, for a pack whose update address
  is not on GitHub (the Minish Cap pack's is its author's own site), first asks on the console whether it
  may, which blocked it here (PC). The build removes that check (it could only print "update available"
  here), and `ap_tracker.py` gives PopTracker an input of "n" answers so that no other question can block it.
- Xvfb, `xkbcomp` and the libraries they and PopTracker need come from Debian 11 (`poptracker/xvfb/`).
  Xvfb starts with GLX off (`-extension GLX`): with it, Xvfb loads Mesa, which under translation goes
  through Vulkan, for nothing (on the Thor that took Xvfb from 72 MB to 43 MB). If Xvfb fails to start,
  `ap_tracker.py` tries again (four times). Xvfb runs `/usr/bin/xkbcomp` by a path built into it; the build changes that string to `bin/xkbcomp`
  (Xvfb runs in its own folder), and a two-line wrapper gives xkbcomp the keyboard data's include path.
  The runtime grows by 38 MB unpacked.

## Choosing and getting the pack

- **Several packs in the folder:** the one for the game being started is used. A pack is for a game when
  its manifest's `game_name` matches the game's Archipelago name, ignoring words pack authors add
  ("Randomizer", "Tracker", "AP", "Map", "The": "Minish Cap Randomizer" matches "The Minish Cap",
  "VARIA Randomizer (Super Metroid)" matches "Super Metroid"), or when its `package_uid` is a known pack
  for the game. Several for one game: the newest file, as with patch files. `TRACKER_PACK=<file name>`
  picks one regardless. Only when the game is still unknown (a game file whose room could not be asked) is "the only pack in the folder" used;
  otherwise a pack for another game is never used (on the Thor, before this rule, Minish Cap got the
  Super Metroid pack).
- **Known packs, downloaded when missing:** `community/tracker_packs.json` (the community snapshot, docs/COMMUNITY-SNAPSHOTS.md) lists 242 packs for 232 games
  (55 core games), with the GitHub repository and release asset of each. It was collected on 2026-12-01
  from the official setup guides (Archipelago 0.6.8, see CATALOG.md), the Archipelago wiki's category
  "Implementations with PopTracker" (238 pages), PopTracker's own pack list, and the community
  spreadsheet of Archipelago games (899 rows, 230 tracker links; it added 60 packs the other sources lack
  and let 30 more game names be checked). Kept: entries whose game name was checked against the world's
  own `game =` string (or its manifest), with an Archipelago variant and a GitHub release. Left out: about
  50 community games whose exact name could not be checked, about 10 packs without Archipelago
  auto-tracking or not checked for it, a few without releases or not on GitHub, and the sheet's links that
  are not PopTracker packs (Discord posts, web trackers, a Java program); the guide's `palex00/rb_tracker` is
  archived and replaced by its successor `palex00/rby-ap-tracker`. When the started game has no pack in the
  folder, `ap_tracker.py` downloads the first known pack (the guide's first) into `Droidipelago/trackers` as
  `<owner>_<repo>-<tag>.zip` and uses it. It downloads the exact file `tracker_packs.json` pins for that
  pack (`tag`, `asset`, `sha256`, and `commit` for a source-only pack; `tools/check-community-updates.py --write` sets
  them from each repository's newest release, and holds back a pack whose `uid` is not the listed one), and refuses a file whose sha256
  differs: packs carry Lua that PopTracker runs. `TRACKER_DOWNLOAD=latest` asks GitHub for the newest release
  instead (its zip, or the source zip; at most 600 MB); either way the pack's `package_uid` must be the listed
  one. The page says it is downloading meanwhile. `TRACKER_DOWNLOAD=0` turns this off. The companion app's
  "Download it now" follows the same rules. Nothing is bundled: the
  player's handheld fetches the author's own release, as the player would by hand. Requests carry only a
  generic `User-Agent: Droidipelago`. The bundled Python has no certificates of its own, so it uses
  `certifi` from Archipelago's packages, as `wake_room.py` does.
- Packs are not updated once there: add a newer zip (the newest file wins) or delete the old one to
  have it downloaded again.

## Tested

On PC (WSL2, the clean Debian 11 chroot), 2026-12-01:

- `tools/test-tracker.sh` with the Emerald pack (2.1.1) and a solo Pokemon Emerald multiworld on a local
  server: PopTracker joined as `TrackerTest ... tracking Pokemon Emerald` with nothing typed; the
  vertical variant was chosen; after 40 and then 60 checks sent by `tools/apsay.py` standing in for the game,
  badges, items and map squares changed in the page's picture within a second or two.
- The page in a 540x620 browser window (about the Thor bottom screen in CSS pixels): the Tracker button,
  the picture scaled to fit, a tap on a map tab switching tabs, a tap on a map spot showing its pop-up.
  Long press and drag were not tried in a browser.
- The input API refused a request without the header, with a foreign `Host`, and with button 2; an
  unchanged picture answered 204.
- Through the whole launcher (`build/09-test-generic.sh` on a rebuilt zip): Castlevania: Circle of the Moon
  in BizHawk, a local server (`SERVER=` in settings.conf), the CotM pack (2.4.3) in `Droidipelago/trackers`.
  The game's client joined as "playing", PopTracker joined the same slot as "tracking" with the slot name
  read from the patch file, the page reported the tracker and served its picture (the castle map and the
  items, in the 1280x760 window this pack gets; payload `c93fc45c7d22e9d2`). When the game ended,
  PopTracker, Xvfb and the X lock files were gone and `tracker.json` was removed.
- The room moving: a "the room's address is now ..." note added to `client.log` made `ap_tracker.py` restart
  PopTracker on the new address, and it joined the room again.
- CPU: PopTracker idle at 10 frames a second used about 3% of one PC core (x86-64, native).
- Packs were downloaded for testing only; none is in the repository or the download.

On the AYN Thor (Android 13, DroidDeck 0.7.11), 2026-12-01, with Super Metroid (core; RetroArch with
bsnes-mercury and the ARM SNI) in the test room on archipelago.gg, and Cyb3RGER's
[sm_ap_tracker](https://github.com/Cyb3RGER/sm_ap_tracker) 0.1.1.1 (MIT, in PopTracker's own pack list; the
Super Metroid guide names no pack) in `Droidipelago/trackers`:

- The first start crashed RetroArch through PopTracker's SNES auto-tracker (above). Of the two starts
  after that fix, the first worked (PopTracker joined the room for the slot from the patch file,
  "APClient: Server connected", and SNI saw no PopTracker); in the second Xvfb failed on the keymap
  ("libddexec: cannot open /lib/ld-linux-aarch64.so.1" when it ran xkbcomp), and the page showed no
  Tracker button at all, because the problem note was deleted on exit (fixed: it stays). After GLX was
  turned off and retries added, the game was started 13 more times with the tracker on (hand-copied
  files, then the rebuilt payload `26799e627c4d282a`). In every start checked (three through the page's
  API, two by looking at the app) the tracker was up and had joined the room, with no Xvfb retry.
- In the Droidipelago Companion app on the bottom screen: the Tracker button, PopTracker's whole window
  (1280x760 for this pack, scaled to the 1240-pixel-wide screen; small but legible), "AP" green and
  "SNES" red in PopTracker's bar. A finger tap on PopTracker's Brinstar tab switched the map within 1.5 s,
  and the top screen kept focus (Android's focused window there stayed DroidDeck's game).
- Cost under translation, with the tab open: PopTracker about 8-9% of one core (7.9% at 3 frames a
  second, 8.6-9.3% at 10, so its redraw rate is not most of it), its memory 96 MB; Xvfb 0.5% and 43 MB;
  the page server 0.3-0.5% after the change below (8% before it); RetroArch 46-54%. About 3.2 GB of
  memory stayed available.
- The page server first checked the picture every 0.7 s by reading and checksumming 3.9 MB, about 46 ms
  each time under translation. It now checksums the rows in place and builds a picture only when it
  changed, and the page asks every 10 s (fast for three seconds after a tap or opening the tab).
- Frame rate of the game (`droiddeckctl pacing`, 20 s samples, each start measured at the same moments,
  100 and 120 s after starting, on the title and demo screens):

  | Setup | Samples | Range | Average |
  |---|---|---|---|
  | `TRACKER=0` | 6 | 50.0 - 60.0 | 56.1 |
  | tracker running, tab closed | 11 | 50.1 - 60.0 | 57.0 |
  | tracker running, tab open | 10 | 50.2 - 56.9 | 54.0 |

  The game alone already moves between 50 and 60 at the same moments of different starts (it drops whole
  frames in steps: 60, 56.7, 53.3, 50). With the tab open the samples sit about 3 fps lower on average,
  but inside that range; no clear cost was found, and none from having the tracker running unseen.

Second round on the Thor, 2026-12-01, with The Minish Cap (community game, GBA in BizHawk) in the same room
and runtime payload `6ece7217f1dc240d` plus the two fixes below as hand-copied files:

- Only the Super Metroid pack was in `Droidipelago/trackers`. The first start gave Minish Cap that pack
  (the old "only pack" rule; fixed). After the fix, the Thor downloaded deoxis9001's Minish Cap pack
  (stable 1.0.0.50, MIT, 26 MB) from its GitHub release into `Droidipelago/trackers` and used its
  "[AP] ... Vertical" variant in an 800x920 window, 12 s after the game was started; PopTracker joined the
  room for the slot ("Server connected") and asked nothing.
- That start ended with BizHawk crashing inside Mono under translation ("NoExec instruction in entry
  block", SIGSEGV, exit 134) 10 s after it came up, while the download and PopTracker's pack load ran next
  to it. The next start, with the pack already there, ran normally. The launcher does not restart
  BizHawk after it has come up. Whether the extra load at that moment played a part is not known; BizHawk
  startup failures under translation were seen before the tracker existed (DEVELOPMENT.md).
- In the companion app: the Minish Cap map and inventory live, with this player's items and checked spots.
  "Room tracker" showed the slot's page on archipelago.gg; the first time the site's search box brought up
  the keyboard (fixed in the page, then checked: no keyboard).
- Not checked on the device: pinch and drag (adb only sends single touches). Checked on PC with simulated
  two-finger events in a browser: zoom to 4.3 times around the fingers, moving the zoomed picture, Fit.

Third round on the Thor (same game and room; the player tried the page by hand):

- Pinch-to-zoom and moving the zoomed picture worked with real fingers (the player's report).
- A tap on PopTracker's Load Pack button opened its pack chooser with no way back; fixed by hiding and
  blocking PopTracker's menu bar (above). PopTracker was restarted without ending the game, by sending it
  SIGKILL inside the session (SIGTERM did nothing in that state). Then, on payload `1b46b9a148e0eeac`: no
  menu bar in the picture, "tracking" in the bar, the Restart button, and one top line in both views.
- The picture was cut off at the bottom when it had been sized while the tab was hidden; it now fits
  again whenever the view is shown (checked on the Thor).
- BizHawk crashed under translation (Mono SIGSEGV, exit 134) about 10 s after it came up, a second time,
  both times while PopTracker was loading the 26 MB Minish Cap pack next to it. `ap_tracker.py` now
  starts PopTracker only once the launcher or client reports the emulator up ("BizHawk up after",
  SNI's "Attached to ra://", 90 s at most) and 20 s more; the page says "The tracker starts once the
  game is running" meanwhile. Three starts in a row after that, the first right after the runtime was
  unpacked, all ran normally with the tracker connected. Not enough runs to call the cause found.

Not tested: a room with a password, a room with a password, `TRACKER_IDLE`, long press and
drag on the touch screen, packs other than Emerald, Circle of the Moon and Super Metroid.

## Left to do

- **Turning the SNES auto-tracker off cleanly** instead of pointing it at a dead port (a PopTracker option
  or a small build change), which would also stop the once-a-second retries.
- **The community games left out of `tracker_packs.json`** (about 50) for want of a checked game name: check each
  world's `game =` string and add them. Also a way to refresh the list without a new release.
- **Regions instead of zoom:** PopTracker layouts are trees of docks, tabs and groups, and a pack's
  `layouts/*.json` would let the page offer "items" / "map" buttons that zoom to one part. Packs name
  and nest them differently, so this needs per-pack hints; zoom works for all of them. Prototyped in
  [TRACKER-VIEWS.md](TRACKER-VIEWS.md): view buttons on the page, switched at runtime through PopTracker's user
  overrides and found from the layouts without per-pack hints (tested on PC with Emerald).
- **Universal Tracker** for games with no pack (a list of what is in logic), supplied by the player.
- A native ARM build of PopTracker would save the translation cost; it needs arm64 libraries in the build.
