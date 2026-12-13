# Refactoring plan for the launcher, helpers, bridge, build and tests

How to make Droidipelago's core scripts easier to change: reusable patterns in code, and what is particular to one
game in data that a player or an apworld's author can edit. First written in December 2026 on `refactor-core`;
re-checked against `main` at `1f9168f` (11 December 2026), after consoles-tuning, steam-windows, retroarch-android,
project-review, community-snapshots and fix-dos-romcheck had merged. The companion app is in scope only where it
repeats a fact the launcher knows.

A step must not change what a player sees unless it says so. "Device" means it needs a smoke test on a handheld:
x86 translation, DroidDeck's session handling and Android storage are not reproduced on a PC.

## The findings, re-checked

| # | Finding | Now | Evidence at `1f9168f` |
|---|---|---|---|
| 1 | Facts about single games live in `case` branches | **Valid, and larger; the proposal has changed** (below) | `launch.sh` 275-575 was one `case` per PC game, `launch-pcgame.sh` 6-200 another, then `steam_mods.py`, `proton_client.py`, `steam_wrap.sh` and the companion's `PC_GAMES` list |
| 2 | `launch.sh` is one long script | **Valid, worse** | 1,195 lines then, 1,348 now; 49 `stop_early` messages, 28 then |
| 3 | Settings are read three ways | **Mostly done** | `readconf.sh` reads every `.conf` as data. Left: `launch.sh`'s `gf` (sed, for game files) and `Droidipelago.sh`'s greps |
| 4 | Copies of the emulator start loop | **Valid** | RetroArch: 60 s, and an ended session (143) counts as a crash; snes9x: 60 s, 143 does not; PC games: 30 s, 143 does not; BizHawk: its own |
| 5 | Test cases named by letters | **Done**, apart from one file per case | Every case in `test-norom.sh` has a name |
| 6 | A routing table and its check | **Changed**: `game_routes.py` is a second copy of the facts, kept equal by a test. Its PC games are recipes now; the rest goes with step D | Not shipped, not read by the launcher. The build makes `runtime/parts.txt` (for the companion) from it and the recipes |
| 7 | Build steps 04b-04e repeat `lib-source.sh` | **Valid** | `inroot()` is defined in 04b, 04c, 04d, 04e and 05 as well as in `lib-source.sh` |
| 8 | Python helpers repeat pieces | **Mostly done** (`aputil.py`) | Left: X11 through ctypes, set up in `ap_tracker.py`, `hidewin.py`, `msgbox.py`, `launch.sh`, `launch-pcgame.sh` and two tools; Meritous's own `host:port` splitting |
| 9 | Long functions, a page inside Python | **Valid** | `ap_tracker.main` is 324 lines; `ap_panel.py` still holds its HTML from line 379 |
| 10 | Log prefixes | **Valid, small** | The convention is not written down in `DEVELOPMENT.md` |
| 11 | Dead code | **Half done** | The per-game folder path is gone. Still mentioned nowhere: `find-test-files.sh`, `license-inventory.sh`, `license-probe.sh`, `rebuild-licenses.sh`, `stage-cores.sh`, `test-menu.sh`, `test-mgs.sh`, `test-ra-import.sh`, `xactive.py`, `xfocus.py` (the maintainer decides) |
| 12 | Shell that would be clearer in Python | **Valid** for BizHawk's `config.ini` | Two heredocs and a Python one in `launch.sh` 1217-1281 |

### What changed in finding 1

The earlier proposal was one Python table in the repository, read by the launcher. That puts the facts in one place,
but only for whoever can build Droidipelago. The aim now is that someone with a game we have never seen can try it.
So the facts go in **recipes**: one text file per game, shipped ones in the runtime and a player's own in
`Droidipelago/recipes`. `docs/RECIPES-DESIGN.md` has the format and the reasons, `docs/RECIPES.md` the guide for
writing one.

## Patterns the supported games really use

| Pattern | Games | Game-specific (data) | Core (code) |
|---|---|---|---|
| PC game inside Droidipelago | Meritous, DOOM, DOOM II, Heretic, VVVVVV, Aquaria | program, the player's data file, arguments, first settings | finding the data in any case, writing files, the start loop |
| Free Linux game from its own project | none yet | address and checksum, program, arguments | download, check, unpack |
| Steam, Linux build, modded copy | Hollow Knight, Stardew Valley | app id, beta, mods and where they go, first settings | finding the install, the copy, Steam's set-up, memory ordering |
| Steam, Windows build, under Proton | Undertale | app id, patch and checksum, files to add or leave out | the copy, the hand-over to the native loop; a client of its own |
| Steam starts it, client beside it | Wargroove | app id, program | the launch option, `steam_wrap.sh`, the request; a client of its own |
| The game is an Archipelago client | APQuest | component name, environment | starting a component as the game |
| Cartridge ROM or patch in RetroArch or BizHawk | most console games | ending, core, client, connector, core options | `patch_any.py`, the bridge, the emulators |
| Cartridge patch needing snes9x-nwa | Kirby's Dream Land 3, Yoshi's Island, Lufia II, ... | that it needs it, or does better with it | `launch-snes9x.sh` |
| Disc, played in an Android app | PS2 in ARMSX2 (on `main`); GameCube and Wii in Dolphin, 3DS in Azahar (on branches) | which app, client component, module stand-in, where the patched file goes | one launcher per app |
| A world with its own patching | Adventure, SMZ3 (two ROMs), checksum-less ROMs | second ROM, strategy name | the strategies in `patch_any.py` |

The PC patterns differ in data nearly everywhere; only two clients (Undertale, Wargroove) are truly code. The console
patterns differ in code per emulator, and their data is two small tables. So the PC games gain most and go first.

## Order of work

| Step | State | Waits for | Device test |
|---|---|---|---|
| A. Recipe format, reader, checker, guide, templates, tests | see `RECIPES-DESIGN.md`, "State" | nothing | no |
| B. PC games run from recipes; their `case` branches go | same. Built on top of `split-game-downloads`, so that goes in first | a handheld | yes: one game per pattern |
| C. Companion reads its PC-game list from the recipes' index; a "Check this game" button | not started | B | yes |
| D. ROM, patch and disc routing from data; `game_routes.py` goes | not started | `native-emu-bridges`, `3ds-azahar` (both add rows and launchers) | yes: one game per emulator |
| E. `patch_any.py` as named strategies | not started | the same two | PC is enough (`test-failures.sh`) |
| F. `launch-lib.sh` with one start loop, then `launch-bizhawk.sh` (findings 2, 4, 12) | not started | D | yes, the same set as D |
| G. `gf` and `Droidipelago.sh`'s greps through `readconf.sh` (finding 3) | not started | D | short |
| H. 04b-04e onto `lib-source.sh` (finding 7) | not started | nothing | no: compare the staged trees |
| I. `panel.html`, `ap_tracker.main`, X11 helper, log convention (8, 9, 10) | not started | nothing | companion page and tracker |
| J. Unreferenced tools (finding 11) | the maintainer's decision | - | no |

D and F move the code that starts every console game. Land each as its own pull request with nothing else in it.
