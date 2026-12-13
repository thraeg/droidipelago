# Roadmap

Where Droidipelago could go after the first test build (`v0.1-test`). Each workstream below is sized to be
picked up on its own, by a person or a coding agent, in a separate branch. It says what "done" looks like and
what it depends on. `docs/DEVELOPMENT.md` records what has actually been tested; this file is plans plus a
short status per workstream.

**Guiding priority: Archipelago's core game list first.** The games archipelago.gg supports out of the box are
what most groups play. Community (unofficial) worlds stay welcome, but many are unstable even on a PC, so they
are not a reason to take on a system or feature unless a core game needs it too.

## Order, dependencies and status

Status as of 8 Dec 2026, with `v0.6-test`. "In a release" means a player can get it from a published download.
This line and the table below are the one place that says what the newest release is and what is in it; other
docs point here rather than naming a current release, so a release updates only this section (and its notes in
`docs/release-notes/`).

| # | Workstream | Needs a handheld? | Depends on | Status |
|---|---|---|---|---|
| 1 | Core catalog sweep | no | - | **Done** ([CATALOG.md](CATALOG.md)) |
| 2 | Bridge in real play | yes | - | **In progress**: MGS drop fixed, Castlevania 64 played; in `v0.3-test` |
| 3 | PC games: feasibility | partly | 1 | **In progress**: verdicts written; Meritous, APDOOM, V6AP, the Aquaria randomizer and APQuest in the download; Steam games (kind B: Hollow Knight, Stardew Valley) built and in `v0.5.1-test`; Windows games from Steam (kind C: Undertale, Wargroove, experimental) in `v0.6-test` |
| 4 | Trackers (PopTracker and game-specific) | partly | 1 | **Done**, in `v0.2-test` |
| 5 | Second screen | yes | 4 helps | **Done**, in `v0.2-test` (companion app attached to the release) |
| 6 | Reproducible build and CI | no | - | **Done**: releases are built and published by the workflow |
| 7 | Core-game systems sweep | yes | 1 | **Done**, in `v0.3-test`: 26 of 27 core games ([COMPATIBILITY.md](COMPATIBILITY.md)) |
| 8 | Upstream version tracking | no | 6 helps | **In progress**, together with 9 |
| 9 | Smaller, layered updates | partly | 6 | **In progress**, together with 8 |
| 10 | In-game quality of life | yes | - | **In progress**: the companion app's no-game tabs (games, adding a game, settings, room tracker), tested on the Thor; in `v0.4-test` and later |
| 11 | More handhelds and first-run polish | yes | - | **In progress**: first-run polish in `v0.3-test`; no new handhelds yet |
| 12 | Licences and project health | no | - | **In progress**: issue templates; the rest in [REVIEW-2026-12.md](REVIEW-2026-12.md) |
| 13 | Standalone Snes9x (NWA) for SNES games RetroArch can't run | partly | - | **Done**, in `v0.2-test`; items received in both games in `v0.3-test` testing |
| 14 | More consoles and emulator tuning | yes | 7 | **In progress**: SNES (Snes9x by default for the faster game), Gauntlet Legends (settings kept) and PS2 (Ratchet & Clank 2 in ARMSX2, launcher route tested on the Odin 2 Portal) done; Master System, Genesis and DS still to run. See [CONSOLES-TUNING.md](CONSOLES-TUNING.md) |

## 1. Core catalog sweep

Go through every game on Archipelago's core list, using each game's setup guide, and record what it takes
to play it. Gauntlet Legends is a known example: it is an N64 game but needs its own helper and different
steps from the other N64 games.

For each game, record:

- **How it runs:** an emulated system (which one and which emulator the guide asks for), the PC/Steam
  version, a recompilation or source port, or a standalone randomizer.
- **Which client it uses:** BizHawk client, SNI client, its own client, or a mod or plug-in inside the game.
- **Extra pieces:** helper apps, emulator settings, BIOS files, specific ROM versions, a mod loader.
- **Recommended trackers:** PopTracker packs, web trackers, or the game's own tracker (this feeds 4).
- **What Droidipelago can do with it now:** works, should work, needs work (what work), or out of reach
  (why).

**Done when:** `docs/CATALOG.md` holds that table for the whole core list at the pinned Archipelago version.
The player guide's "what works" lists use it, and the other workstreams take their game lists from it.
Research only; no handheld needed.

The sweep for 0.6.8 is in [CATALOG.md](CATALOG.md).

## 2. Bridge in real play

The RetroArch bridge (`bridge/`) has joined rooms, but no item has been sent or received through it.

- Play a real multiworld through the bridge with items going both ways. Use a core game where there is one
  (Castlevania 64 on N64, or whichever 1 finds), plus Metal Gear Solid on PS1.
- Fix what turns up: domains missing from `systems.py`, guarded writes that are not atomic, `LOCK`/`UNLOCK`,
  disc hashing, multi-disc games (`.m3u` and disc swapping).
- Measure frame rate on the handheld for each core used.

**Done when:** a full play session through the bridge on a handheld works with no manual fixes, and the
remaining "Not solved" items in `bridge/README.md` are fixed or written up as known limits.

**Progress (2 Dec 2026):** the MGS drop "about a minute in" is explained and fixed (bridge timeouts and reply
matching, plus a patch to the Archipelago client so it reconnects; `bridge/README.md`). Castlevania 64 on the
AYN Thor joined a room, received an item and sent a check through the bridge; frame rate measured for PCSX-ReARMed and
Mupen64Plus-Next. Non-atomic guarded writes and `LOCK`/`UNLOCK` are written up as known limits. Still open: a
long session with items both ways, MGS items, disc hashing and multi-disc (`.m3u`) games.

## 3. PC games: feasibility

A large part of the core list runs on PC: Steam games with mods, games that originally came out on other
systems but whose worlds are built on the Steam version, and recompilation or source-port projects. That is
the biggest step up in coverage, and the least explored.

- Using 1's table, group the PC games by kind: native Linux build, Windows-only (would need Proton/Wine
  under translation), open-source port that could be built for ARM directly, or a game that needs a launcher
  or store DRM.
- Check what DroidDeck already offers here (it runs Steam, and may run Proton), and how a game's mod
  (BepInEx, a mod loader, a patched executable) would be installed and kept up to date.
- Try one game of the most promising kind on a handheld, end to end, joined to a room.

**Done when:** a written verdict per kind (`docs/PC-GAMES.md`), at least one PC game played in a room on a
handheld, and a plan for how the player supplies the game (they own it; nothing copyrighted ships).

Verdicts per kind, what DroidDeck offers (ARM64 Proton, native Linux games under FEX, GOG/Epic/itch stores) and
the plan for supplying games are in [PC-GAMES.md](PC-GAMES.md). Open-source ports and standalone games that
Droidipelago can build and ship are the most promising kind. Meritous was built for Debian 11 from source and
joined a room on PC and on the AYN Thor, with an item received (23 fps of its 30). A patch adds gamepad support
(works on the Thor). APDOOM (DOOM, Heretic), V6AP (VVVVVV) and the Aquaria randomizer also joined a room on
the Thor; Daxanadu (Faxanadu) draws only a black screen there. Meritous and APDOOM (DOOM, DOOM II, Heretic, with the
player's own WAD) now ship in the download, started from a game file; both were tested that way on PC and on the
Thor. V6AP (VVVVVV) and the Aquaria randomizer followed the same route and were tested the same way. Steam games with mods: Hollow Knight and Stardew Valley,
from the player's own Steam library in DroidDeck, joined a room on the Thor, received an item and sent a check from
play, each reaching the other (Hollow Knight 118 fps, pinned to one core; Stardew Valley 52 to 60 fps). Droidipelago downloads the pinned mods on the device (`steam_mods.lock`,
sha256-checked, nothing bundled), builds a modded copy beside Steam's untouched install and starts it under FEX
outside Steam, from a game file with `GAME=hollowknight` or `GAME=stardew`. Running inside the Steam session ran
the Thor out of memory. From a Droidipelago build, Hollow Knight joined and received an item and Stardew
Valley started with its mods; that run needed three launcher fixes (direct start, environment, no tracker),
which a rebuilt download then ran the same way. When the game is missing or Hollow Knight is on the wrong
version, Droidipelago offers to set Steam up itself (compatibility tool, branch, a queued install; Steam then
downloads the right build at its next start), tested on the Thor with Stardew Valley (PC-GAMES.md, "Setting
Steam up for the player"). DroidDeck's controller profiles (buttons
to keys) are global rather than per game; what they can and cannot do for ports and emulated games is in
[CONTROLLER-PROFILES.md](CONTROLLER-PROFILES.md).

## 4. Trackers

Many setup guides recommend a tracker: PopTracker with a game's pack, a web tracker, or a game-specific one.

- Bundle PopTracker (a native ARM build if possible, otherwise x86 under translation), with auto-tracking
  connected to the same room and slot as the game, no typing needed.
- Packs: the player supplies them like apworlds, or the launcher fetches the pack a guide names. Check
  their licences before bundling any.
- Game-specific and web trackers: which ones work offline or in a browser on the handheld.

**Done when:** a core game with a PopTracker pack shows a live tracker on the handheld with no setup beyond
dropping in the pack, and the player guide says how.

Comparison and route in [TRACKERS.md](TRACKERS.md): PopTracker (built for the runtime by
`build/04b-poptracker.sh`) runs in an Xvfb screen of its own inside the game's session, joins the game's room
and slot from the command line, and the companion page shows it in a Tracker tab where taps are clicks. The
player drops the pack's zip into `Droidipelago/trackers`; the player guide says how. Tested on PC with Pokemon
Emerald (auto-tracking 60 checks from a local room) and Circle of the Moon through the whole launcher, and on
the AYN Thor with Super Metroid in a real room: live on the bottom screen in the companion app, taps work, no
clear cost to the game's frame rate. Since then: the room's own web tracker as a second view, pinch-to-zoom,
several packs in one folder, and a list of 242 known packs that the handheld downloads when a game has none
(tested on the Thor with The Minish Cap).

## 5. Second screen

Make good use of the bottom screen on two-screen handhelds (and a usable fallback on one-screen ones).

- Find out what DroidDeck allows: its Desktop (KDE) mode on the bottom screen, placing a window from the
  game's session on the other display, an Android app on the other screen talking to the session.
- Candidates for that screen: PopTracker (from 4), Archipelago's text client (items, hints, chat; the `ap`
  terminal command already exists), the room's web tracker.
- On one-screen handhelds: a key to swap to the tracker or client and back.

**Done when:** a written comparison of the options, with one working on a dual-screen handheld and started by
the launcher.

The comparison and the first route (a page served by the launcher on 127.0.0.1, opened on the bottom screen in a
browser) are in [SECOND-SCREEN.md](SECOND-SCREEN.md), with the Droidipelago Companion app (`companion/`) that shows it on
the bottom screen. Tested on the AYN Thor. Done: the app, signed with the project's release key, is attached to
each release since `v0.2-test`, and the README and player guide say how to install it.

## 6. Reproducible build and CI

The build depends on one machine's WSL setup (`~/apbuild`, chroots under `/opt/apchroot`).

- Move it into a container image or one bootstrap script that builds from nothing.
- A GitHub Actions workflow that builds the zip on a tag, runs `tools/test-failures.sh` in the clean
  environment, checks the zip folder holds no ELF files outside the payload, searches tracked files and the
  payload for personal details, and attaches the release assets.

**Done when:** a fresh clone produces a matching `Droidipelago.zip` with one command, and a tag builds and
publishes a release with no manual steps.

Done: `build/build.sh` builds in Docker or in WSL chroots, and `.github/workflows/build.yml` builds every push
and pull request and publishes a release for a `v` tag (first used for `v0.2-test`). The companion app is still
built and attached by hand, because CI has no signing key.

## 7. Core-game systems sweep

Run on a handheld the systems that core games need and that have not been run yet: Game Boy / Color in
BizHawk, NES, the N64 games, and anything else 1 turns up. Systems with no core game (Genesis, DS) wait.

**Done when:** each core-game system is played on a handheld, frame rate is recorded, and the "What works"
tables in the README and player guide come from those results.

**Status (2 Dec 2026): done for every core game on a supported system.** 26 core games were patched, started,
joined a room and received an item on the AYN Thor at 53-60 fps: GBA, Game Boy, Game Boy Color, NES and Atari 2600
in BizHawk, SNES in RetroArch and snes9x-nwa, N64 through the bridge, and Zillion (Master System) and Gauntlet
Legends (N64) in RetroArch with their own clients ([COMPATIBILITY.md](COMPATIBILITY.md)). The README and player guide lists now follow those results.
The sweep added the per-patch client table for games with their own client (TLoZ, MMBN3, LADX, Adventure),
Atari2600Hawk, two-ROM patching for SMZ3, and bundles the Secret of Evermore and Zillion randomizers. Final Fantasy and
Mystic Quest ran from ROMs made on their websites, brought with a game file. Secret of Evermore runs with its own
client, ap-soeclient, built for Linux in the download. Left: Ocarina of Time, on hold (its logic is a Lua script
that runs inside BizHawk; DEVELOPMENT.md says why and what would unblock it). The Wind Waker is GameCube, which
Droidipelago did not support at the time, so it was outside this sweep.

## 8. Upstream version tracking

Archipelago is pinned at 0.6.8 and BizHawk at 2.11.1.

- A written procedure for moving to a new Archipelago release: what `patch_ap.py` touches, the debug-mode
  `deprecate()` trap, the client restart behaviour, and the tests to rerun.
- A clear on-screen message when an `.apworld` or patch file needs a newer Archipelago than the bundled one.
- Move to the current Archipelago release.

**Done when:** the procedure exists and has been followed once.

**Status (3 Dec 2026): done, with the move itself still to come.** The procedure is in DEVELOPMENT.md ("Moving to
new upstream versions"): Archipelago step by step (each `patch_ap.py` patch, the `deprecate()` trap, the
randomizers it installs on demand, what else reads Archipelago from outside, the client restart behaviour, the
SoE client, the tests and the core-game sweep with `COMPATIBILITY.md` as its table), then BizHawk, RetroArch,
cores and the other bundled programs. `tools/upstream-versions.py` compares every pin with upstream. A patch file
in a newer format, or an `.apworld` that needs a newer (or older) Archipelago, now stops with a message naming
both versions (no-ROM cases `patch-too-new` and `apworld-too-new`). Followed on 3 Dec: Archipelago 0.6.8 is still the newest release (and
BizHawk, RetroArch, SNI, PopTracker, snes9x-nwa and ap-soeclient are current too), so there was nothing to move
to and no core-game retest; the next Archipelago release is the first real run of steps 3-7.

## 9. Smaller, layered updates

Every build changes the payload id, so every update is a full 229 MB download and a full unpack on the
handheld.

- Split the runtime into versioned layers (Python and Archipelago, BizHawk and Mono, RetroArch and cores, the
  launcher scripts), each unpacked only when it changes.
- Optionally (off by default, no tracking), say on screen when a newer release exists.
- Check whether DroidDeck's GitHub install tab (AppImage from a repository's newest release) could replace
  the manual unzip.

**Done when:** a launcher-only fix reaches a handheld as a small download with no full unpack.

**Status (3 Dec 2026): done on PC and the AYN Thor; not yet through a real release.** The runtime is six
reproducible layers (`python`, `bizhawk`, `retroarch`, `helpers`, `pcgames`, `launcher`; `build/layers.py`), and
`Droidipelago.sh` unpacks only those whose id changed. The release job attaches `layers.txt` and a
`Droidipelago-update-from-<previous tag>.zip` holding only the changed layers. On the Thor a launcher-only change
came as a 0.6 MB update and unpacked one 82 KB layer in under a second, after an update from v0.3-test as
published (DEVELOPMENT.md, "Layered runtime and updates"). The update notice is in, off by default
(`UPDATE_CHECK=1`). DroidDeck's GitHub tab: not a replacement today (AppImages only, a full download and unpack
on every update); the verdict is in DEVELOPMENT.md. Left: the first layered release gets no small update (nothing
to compare with), so the small update first appears on the release after it. CI does rebuild unchanged layers to
the same bytes: `bizhawk`, `retroarch`, `helpers` and `pcgames` kept their ids from `v0.4-test` (or their first
release) through `v0.6-test`. The layers were split further in December 2026, and two smaller
downloads leave out the PC games or the emulators until a game needs them (docs/SPLIT-DOWNLOADS.md): built and tested
on PC and on the Thor; the companion app's update screen waits for a release with the parts.

## 10. In-game quality of life

- Hints and a recent-items log in the BizHawk menu (`apmenu.lua`); something similar for RetroArch games.
- Entering a room password without editing a file.
- Choosing between several patch files instead of always the newest.
- Saves the player can reach: done, not yet released. `launch.sh` keeps a copy
  of each game's battery saves and save states in `Droidipelago/saves/<patch name>/`, brings a newer one in
  before the emulator starts, and copies out every 10 seconds and at exit (`docs/HANDOFF-SAVES.md`,
  proposal 1; tested on PC and on a Thor). Still open there: the smaller fixes in proposal 2, and moving a
  save between two handhelds.
- Build some of these into the Droidipelago Companion app (`companion/`) for when no game is running: setting
  up or switching rooms (address, slot, password), choosing the patch file to play, and the room's hints and
  item history, so the player does not have to edit `settings.conf` or file names. Today the app only shows
  the page `ap_panel.py` serves while a game runs.

Status: the companion app is attached to every release since `v0.2-test` (version 0.4 in `v0.6-test`). Its
tabs are **Running** (the page `ap_panel.py` serves while a game runs), **Games**, **Settings**, **Help** and
**⊕** (adding a game step by step). With no game running, **Games** chooses the patch file or game file to play
next (`GAME=` in `settings.conf`, read by `launch.sh`; no-ROM cases `settings-game-picks-older` and
`settings-game-file-gone`), sets the address, password and room page per game (`<game>.conf`, or the game file
itself) and shows the room's own tracker (items received and hints, from archipelago.gg's public API), and
**Settings** edits the common `settings.conf` options with plain labels. The
folder is reached through Android's folder picker, with no storage permission. PopTracker's right click (which
switches items off) now works in the app, by long press or a "Right click" toggle. Tested on the AYN Thor from
DroidDeck's tile; details and the design choices are in SECOND-SCREEN.md ("Without a game"). PopTracker for a
game file (which has no patch file to name the game) now asks the room for the slot's game (TRACKERS.md),
tested against a local room on PC, not yet on a handheld. Left: hints and
items in the BizHawk menu and RetroArch games, `!hint` and chat with no game running (a text-client connection,
written up there), and a release of the app signed with the project's key.

## 11. More handhelds and first-run polish

- Android 14 or newer, and handhelds beyond the two tested (another Snapdragon 8 Gen 2/3 device, a
  Retroid).
- First start: progress text instead of a black screen during the unpack, a check that DroidDeck's x86
  translation and the Steam runtime are fully installed (with a message explaining the "FEX not installed"
  case), and the occasional BizHawk stall at start.

Done so far (in `v0.3-test`, after a fresh `v0.2-test` install on the AYN Thor): the script is
`Droidipelago.sh`, so DroidDeck names the tile itself; the folder can live anywhere, an SD card included;
clearer unzip and companion-install steps in the guides; and the log says when a paused room connects. Still
open: everything listed above.

## 12. Licences and project health

- Retire the older per-game packaging (`build/06-08`), which ships busybox without its licence text, or fix it.
- Follow up BizHawk's licence caveat.
- Issue templates that ask for `launcher.log` and the handheld model; a list of tested games that players
  can add to.

Status (11 Dec 2026): the per-game packaging is retired (`06`-`08`, its `README.txt`, the busybox it carried,
and the launcher's `game/` and `ap.conf` branches). Issue templates are in `.github/ISSUE_TEMPLATE/`
(handheld, Android version, `release.txt`, `launcher.log`), and `CONTRIBUTING.md` points newcomers to
AGENTS.md. Left: BizHawk's licence caveat, and a tested-games list players can add to (COMPATIBILITY.md is
the start of one).

## 13. Standalone Snes9x (NWA) for SNES games RetroArch can't run

Kirby's Dream Land 3 and Yoshi's Island are core games whose guides rule out RetroArch. Their supported
emulators include snes9x-nwa, which SNI talks to over its emulator network protocol. Its fork
(Skarsnik/snes9x-emunwa) only releases Windows builds, but the GTK frontend builds the network server on Linux.

- Build snes9x-nwa's GTK frontend for the payload (x86-64 against Debian 11, or native ARM started from
  `Droidipelago.sh` like SNI); check its licence terms (Snes9x is non-commercial) and add it to `LICENSES.txt`.
- Check that the native SNI finds it, full screen, controller mapping, save states, and frame rate on a
  handheld (Yoshi's Island uses the Super FX chip).
- Launcher: send `.apkdl3` and `.apyi` to it. Optionally offer it for other SNES games, if it runs better than
  RetroArch under translation.

Status (2 Dec 2026): built from tag `1.63-sa1` by `build/04c-snes9x.sh` and packed into the payload; the
launcher sends `.apkdl3` and `.apyi` to it (`SNES_EMULATOR=snes9x` for other SNES games). Both games joined a
solo room on PC (`tools/test-snes9x.sh`) and a real archipelago.gg room on the AYN Thor through the native SNI,
at 60 fps (Yoshi's Island's Super FX levels included), with the controller, save states, Quit and
sleep/resume working. In the core-game sweep (7) both games received an item from another slot. Trying other
SNES games with `SNES_EMULATOR=snes9x` moved to 14.

**Done when:** Yoshi's Island or Kirby's Dream Land 3 joins a room on a handheld through it.

## 14. More consoles and emulator tuning

Follow-ups from the core-game sweep (7), for systems and games beyond the core list's needs.

- **Master System and Genesis:** check that games on them work as expected (Zillion is the only one run so far).
  Pick test games from the community game list (the Archipelago community's spreadsheet of unofficial worlds),
  preferring stable worlds with a clear setup guide. Possibly DS as well, though DroidDeck has no way yet to show
  both of its screens.
- **GameCube and PS2:** played in their Android emulators, Dolphin and ARMSX2, with the Archipelago client in
  DroidDeck, rather than under translation. GameCube: Metroid Prime is played on the AYN Thor with stock Dolphin
  (docs/NATIVE-EMULATORS.md). The route is general: Paper Mario: The Thousand-Year Door
  works too, at about 80% speed until Dolphin's debug connection gets faster. Left is a long session.
- **3DS:** A Link Between Worlds has a route through the Azahar app (docs/NATIVE-EMULATORS.md, "What ships for 3DS"),
  played on the AYN Thor at full speed, also after sleep and in a room on archipelago.gg: left are long active play and a second handheld.
- **Gauntlet Legends:** find RetroArch or Mupen64Plus-Next settings that fix its audio crackle and choppy
  play (it measured 57.7 fps).
- **SNES games under 60 fps in RetroArch** (Lufia II at 53.5; A Link to the Past, SMZ3, EarthBound, Mystic
  Quest at about 58): compare them in snes9x-nwa (`SNES_EMULATOR=snes9x`), and send them there by default if it
  runs them better.

**Done when:** each point has a written result in `COMPATIBILITY.md` or `DEVELOPMENT.md` (with frame rates), and
any setting or emulator change that helps is in the launcher.

## Smaller items

- Final Fantasy Mystic Quest: make the ROM on the handheld from the `.apmq` with FFMQR's own library instead of
  the website. Set aside for now as too large and risky; findings are in `CATALOG.md`.

- See the bridge's `DISPLAY_MESSAGE` on screen on a handheld.
- Note Saturn and PSP feasibility in `DEVELOPMENT.md` if 1 finds a core game that needs them.
