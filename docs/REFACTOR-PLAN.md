# Refactoring plan for the launcher, helpers, bridge, build and tests (December 2026)

How to make Droidipelago's core scripts easier to change without breaking the branches still in flight.
It covers `build/files/` (the launcher and its helpers), `bridge/`, the build scripts and the tests. The companion
app is out of scope. Read with `docs/REVIEW-2026-12.md` (branch `project-review`), which already proposes some
of this; where the two overlap, this plan points to the review and does not repeat it.

Nothing here changes what a player sees. Each step keeps behaviour as it is, so it is tested by the existing checks
(`build/build.sh`: no-ROM cases, check-zip, check-private, and the rest) plus, where stated, a smoke test on a
handheld.

## Done on branch `refactor-core`

| Commit | What | Conflicts with |
|---|---|---|
| Tests: descriptive case names | Every no-ROM and failure case has a name (`patch-garbage`, `startcheck-low-memory`), not a letter. Both scripts check their own `run` lines before running: a name used twice, or a chosen name no case has, stops them (exit 99). A single-letter name gets a note but still runs, so branches in flight work unchanged until renamed. | `tools/test-norom.sh`: retroarch-android, project-review and fix-dos-romcheck (each adds lines and a case `I`, which the check reports once a second one merges; consoles-tuning's `I`, merged, is now `disc-no-pine`). Docs: the letter references in AGENTS, DEVELOPMENT, PC-GAMES, ROADMAP, SECOND-SCREEN and CONSOLES-TUNING. |
| build.sh --chroot: one build at a time | A lock in `$APCHROOT/.build.lock`; a second chroot build waits. | None (project-review's `build.sh` hunk is elsewhere). |
| Game routing table (not used yet) | `build/files/game_routes.py`: ROM endings, patch endings, what a patch makes (`.iso` to ARMSX2) and PC games, as data, with the rows consoles-tuning and steam-windows added. `tools/test-game-routes.py` checks it against the scripts' `case` branches; `build.sh` runs it with `--strict`, so a game added to the launcher and not to the table fails the build. Not in the download. | None. It passes on every open branch merged with this one (checked with `git merge-tree`). |

## Branches and the files they touch

consoles-tuning (PR #20) and steam-windows (PR #19) have merged, and this branch is rebased on them. The rest
are still open:

| Branch | Files in scope here |
|---|---|
| retroarch-android | `launch.sh` (8 lines), `launch-retroarch.sh`, new `launch-retroarch-android.sh`, `bridge/ra_bridge.py`, new `bridge/ra_wait.py`, `05-runtime.sh`, `test-norom.sh` |
| project-review | `launch.sh` (~50), `Droidipelago.sh`, new `readconf.sh` (settings read as data), `msgbox.py`, `ap_panel.py`, `ap_tracker.py`, `check_update.py`, the three `launch-*.sh` (1 line each), `build.sh`, `05-runtime.sh`, `test-norom.sh`, new `test-readconf.sh` |
| community-snapshots | `ap_tracker.py`, `tracker_packs.json`, `steam_mods.py`, `05-runtime.sh`, `layers.py`, `check-zip.py` |
| native-emu-bridges | new files in `bridge/` only |
| droiddeck-links | nothing in scope yet |
| fix-dos-romcheck | `patch_any.py` `find_rom` (checksum fallback), `test-norom.sh` (cases `I` and `I2`) |

Everyone touches `launch.sh`, `05-runtime.sh` and `test-norom.sh`. Any step that moves code inside those three
files waits until the branches above have merged.

## Findings, ranked

Value is how much easier later work gets; risk is the chance of changing behaviour by mistake. "Device" means
the step needs a smoke test on a handheld (x86 translation, DroidDeck's session handling and Android storage
are not reproduced on PC).

### 1. Per-game and per-system knowledge lives in `case` branches in five files (value high, risk medium)

Which client, emulator, core, connector and save folder a game uses is decided by file ending or `GAME=` name in:

- `launch.sh`: unsupported endings (`:594`), `BRIDGE_CORE` by ROM ending (`:599-605`), Zillion and Gauntlet
  Legends by patch ending (`:608-611`), discs to ARMSX2 (`:612-616`), SNES to SNI (`:653`), snes9x-nwa needed
  (Kirby's Dream Land 3, Yoshi's Island) or preferred (Lufia II, A Link to the Past, EarthBound, SMZ3)
  (`:660-664`), BizHawk save folders (`:741-743`), clients and connectors for Secret of Evermore, Zelda 1, MMBN3,
  Adventure and Link's Awakening (`:826-834`), PC games and their data files (`:242-497`), memory per game
  (`:179-182`).
- `launch-retroarch.sh`: the SNES core (`:8-12`); Gauntlet Legends' `CountPerOp` core option (`:89-93`).
- `launch-pcgame.sh`: one 170-line `case` per PC game.
- `Droidipelago.sh:315`: SNES patch endings again, for the native SNI (only for the old per-game folders, and
  missing Lufia II's and EarthBound's). It runs natively on ARM, before the
  runtime's Python exists, so it cannot ask Python.
- `patch_any.py`: PS2 disc patches (`disc_patch`, `:124-213`), SMZ3's two ROMs (`OTHER_GAMES_ROMS`, `:217`),
  Adventure's own patching (`:333-350`). On a branch: checksum-less ROMs like Dawn of Sorrow's (fix-dos-romcheck).
- `steam_mods.py`: `if game == "hollowknight"` four times (`:296`, `:315`, `:592`, `:606`) beside `GAMES` and
  `STEAM_NAMES` tables it already has.

The same facts already disagree in small ways. `stardewvalley` and `sdv` are accepted, but only because both
cases list them. The retry thresholds differ (finding 4). A new game needs edits in up to four places.

**Proposal.** One table, `game_routes.py`, now on this branch and checked against the scripts. The launcher
reads it in three ways:

- **launch.sh** runs `python3 game_routes.py shell --rom … --patch … --pcgame …` once after choosing the game,
  then `eval`s the quoted assignments. That is one Python start, about a second under translation. Or the table
  is turned into a shell file at build time.
- **Droidipelago.sh** gets the SNES endings from a `game_routes.sh` written by `05-runtime.sh`. The ARM side then
  needs no Python.
- **patch_any.py** gets a small registry of patch strategies, tried in order: `adventure` (its own deltas),
  `disc` (PS2 token patches, consoles-tuning), `procedure` (Archipelago's own `Patch.create_rom_file`). ROM lookup
  gets one list of checksum sources: `md5s`, `md5`, the patch's `base_checksum`, then a match by file ending
  (fix-dos-romcheck). Per-world quirks become entries in a dict keyed by game, not `if game ==`.

Gauntlet Legends' core option becomes `core_options` in the table, applied by `launch-retroarch.sh` for any game
that has one.

**PC games** get a row each: program, data file or folder, aliases, memory, and whether it is a Steam game. The
`stop_early` messages for "not in this runtime" and "needs its data file" are written once, from the row. Today
that sentence about downloading Droidipelago again appears five times in `launch.sh`.

**Steam games** are a shared shape (Hollow Knight, Stardew Valley, and now Undertale and Wargroove). `steam_mods.py prepare` already
answers with `ERROR <code>`. One table from code to message replaces the per-game `case "$OUT"` blocks: one now,
two more since steam-windows.

### 2. `launch.sh` is 1,195 lines of top-level script (value high, risk high, device)

Game choice, settings, the start-up check report, the PC and Steam games, patching, client and emulator choice,
saves, room keep-alive, helpers, tracker and the whole BizHawk start are in one file, mostly outside functions.
`stop_early` is called 28 times. The RetroArch, snes9x and PC-game paths are already split out as sourced
`launch-*.sh` files; BizHawk is not.

**Proposal**, as sourced files in the launcher layer, each copied by `05-runtime.sh`:

| File | Takes from `launch.sh` |
|---|---|
| `launch-lib.sh` | `notify`, `stop_early`, `ask_player`, `early_logs`/`sync_logs` (one `shared_logdir` helper instead of three `mkdir` ladders), `nap`, `x_ready`, and the emulator start loop (finding 4) |
| `choose-game.sh` | which patch file or game file starts, and `GAME=` in `settings.conf` (`:18-52`) |
| `startcheck-report.sh` | FEX preset and the start-up check question (`:144-224`) |
| `launch-bizhawk.sh` | BizHawk config, save-folder links, Lua session, retry loop (`:1073-1195`), like the others |
| `launch-steam.sh` | the Steam games' set-up and `ERROR` handling (`:291-484`, now four games) |

`launch.sh` keeps the order of steps and becomes about 300 lines. Do this only after every branch in the table
above has merged: each one edits `launch.sh`.

### 3. Settings are read three ways (value high, risk medium; mostly done on project-review)

- `launch.sh` sources `ap.conf`, `settings.conf` and `<game>.conf` as shell (`:57-59`), and sources
  `settings.conf` a second time in a subshell just for `GAME=` (`:32`).
- Game files are read with `sed` per key (`gf`, `:26`). A non-empty value wins, except `SLOT`, which always does
  (`:61`).
- `Droidipelago.sh` greps single flags: `^START_CHECK=0` (`:195`), `^FEX_LOG=1` (`:423`), `^CLIENT=sni` in
  `ap.conf` (`:317`). These miss quoting and spaces, and never see `<game>.conf`.

project-review's `readconf.sh` (its review, proposal 2) reads the `.conf` files as data, with the companion's
quoting rules. After it lands:

- **Game files** go through the same reader.
- **Droidipelago.sh's greps** go through it too, with `read_conf settings.conf START_CHECK`, so a quoted `"0"`
  works.
- **The order** gets one comment in one place: `ap.conf`, then `settings.conf`, then `<game>.conf`, then the
  game file, each winning when non-empty.

No Python helper reads settings files (they get environment variables), so no Python twin is needed yet.

### 4. Three copies of the emulator start loop, each a little different (value medium, risk medium, device)

`launch-retroarch.sh:104-126`, `launch-snes9x.sh:58-81` and `launch-pcgame.sh:212-237` each:

- start the program;
- wait for a log line, then touch `AP_SNI_GO` / `ra.ready`;
- retry a crash in the first seconds;
- copy `*-crashed-N.log`.

They differ:

| | Crash window | A SIGTERM'd exit (143) counts as a crash? |
|---|---|---|
| RetroArch | 60 s | yes |
| snes9x | 60 s | no |
| PC games | 30 s | no |

BizHawk's loop in `launch.sh` is a fourth variant (stall detection, display checks).

**Proposal:** an `emu_run <name> <ready-pattern> <crash-window> -- <command…>` in `launch-lib.sh`. The
differences become arguments, and the 143 question is settled once; excluding it looks right, since cleanup
sends SIGTERM. The self-test helpers (two inline Python heredocs sending UDP commands) become one small
`selftest_cmd.py`. Device: one game per emulator.

### 5. Test cases named by letters (value medium, risk low): done

Before this branch, the no-ROM cases were named by letters and had used 25 of the 26. consoles-tuning (now merged),
retroarch-android, project-review and fix-dos-romcheck each add a case `I` (fix-dos-romcheck also `I2`;
project-review also `2` and a hand-run `1`). pc-games once had two `W` and two `X` cases, so one of each never ran
on its own.

Done on this branch: names, a registry read from the script itself, a check for duplicates and unknown names before
anything runs, and names in pictures and docs. consoles-tuning's case is now `disc-no-pine`. Each open branch's own
`I` still runs (it gets a note), but once two of them are on main together the no-ROM tests stop at the start with
"case names used more than once: I", which is the collision made visible instead of a case silently replaced.

**Next** (as those branches merge): give their cases names (`retroarch-app`, `server-local-nothing-to-host`,
`no-checksum-two-roms`, `checksum-only-in-patch`, `damaged-layer-archive`); make a single-letter name fatal; move
the start-up-check cases' setup into each case. Then split the cases into one file each
(`tools/norom-cases/<name>.sh`, sourced in name order). A branch that adds a case then adds a file and never
conflicts with another branch's case.

### 6. The routing table and its check (value medium, risk low): done, not adopted

The table has the rows consoles-tuning and steam-windows added:

- `snes_emulator: "prefer-snes9x"` for `.apl2ac`, `.aplttp`, `.apeb` and `.apsmz3` (launch.sh's `NEEDS_SNES9X=2`);
- `PATCH_RESULTS`: a patch that makes an `.iso` goes to ARMSX2 with the world's client component;
- Undertale (Proton, its own client) and Wargroove (Steam starts it, `steam_wrap.sh` its client).

`build.sh` runs the check with `--strict`. Every open branch, merged with this one in memory (`git merge-tree`),
still passes it. From now on a branch that teaches the launcher a new game must add the row, which is the point:
the table stays complete until the launcher is moved onto it (finding 1).

### 7. Build steps 04b–04e repeat what `lib-source.sh` does (value medium, risk medium, slow to test)

`04b`–`04e` each carry their own `inroot`, Debian 11 guard, curl and sha256 fetch, and library-copy loop with its
own `SKIP` list; `04f`–`04h` use `lib-source.sh`. Each step's stamp hashes the script itself (`cat "$PINS" "$0"`).
So any edit rebuilds that component (PopTracker and snes9x take a long time), and a changed `SKIP` list would
change what ships.

**Proposal:** move `04b`–`04e` onto `fetch_url`, `fetch_gh` and `inroot` first, keeping each step's own `SKIP`
list as an argument. Then compare the staged trees before and after (`diff -r` of `stage/<component>`) as the
test. No in-flight branch touches these files, so this can happen any time; it needs a long build.

**Related:** `04b` builds in a fixed `/tmp/ptbuild` inside the shared donor, so two builds break each other.
Give it a folder per `APBUILD`. The lock on this branch makes this less urgent.

### 8. Python helpers repeat the same pieces (value medium, risk low-medium): partly done

Done on project-review (review proposal 14): `build/files/aputil.py` holds the certificate context (`ap_status`,
`ap_panel`, `ap_tracker`, `wake_room`, `check_update`, `steam_mods`), the ANSI pattern, the room-down strings,
the `.stop`/parent-alive check, incremental log tailing (`LogTail`: `ap_status`, `ap_panel`'s status, the
tracker's watch on the client log) and `host:port` splitting (`steam_mods`, `wake_room`). Left: PopTracker's own
log in `ap_tracker.py` (its position is reset when PopTracker is paused or restarted, so it stays as it is),
`ap_panel.read_log` (it serves the page byte offsets, not lines), the ctypes X11 set-up below, the Host header
in `ap_panel.py` and the Meritous heredoc. JSON-with-comments was already one parser (`ap_tracker.jsonc`). Also:

- X11 via ctypes is set up seven times: `hidewin.py:18`, `msgbox.py:48`, `ap_tracker.py:813`, `launch.sh`'s
  `x_ready`, `launch-pcgame.sh`, and `tools/xactive.py` and `tools/xfocus.py`.
- `host:port` splitting is written four times: `steam_mods.split_server`, `wake_room.py:22`, `ap_panel.py:272`,
  and the Meritous heredoc in `launch-pcgame.sh`.
- ANSI stripping is written three times: `ap_status.py:49`, `ap_panel.py:55`, `ap-console.sh:17`.

These go in `aputil.py` (standard library only, for the native ARM Python). It conflicts with project-review and
community-snapshots (`ap_panel.py`, `ap_tracker.py`), so it waits for them.

### 9. Long functions and embedded files (value medium, risk low-medium)

- **`ap_tracker.py main()`** runs 348 lines (`:934-1281`) with nested functions. Split it into setup, pack
  choice, the Xvfb and PopTracker start, and the publish loop. It waits for project-review and community-snapshots.
- **`ap_panel.py`** carries about 400 lines of HTML and JavaScript in a Python string. Move them to `panel.html`
  next to it, read at start-up. That gives an editor syntax highlighting and smaller diffs. It needs a line in
  `05-runtime.sh` and a check in `check-zip.py`.
- **`Droidipelago.sh start_check()`** is 114 lines. It is fine for now: it is new, tested by the
  `startcheck-*` cases, and runs on ARM.

### 10. Logging and messages (value low-medium, risk low)

The shell convention is `== ` for information and `!! ` for a problem, through `tee` into `launcher.log`. The
tests rely on `!! ` (the message is everything from the first `!! ` line). Python helpers print a prefix of their
own:

- `msgbox:`, `hidewin:`, `s9x_config:`, `update:`, `room page:` and `== RetroArch settings:`;
- `steam_mods.py` writes to stderr, because its stdout is a protocol;
- `ra_bridge.py` writes timestamped `[bridge]` lines.

**Proposal:**

- Write the convention down in `docs/DEVELOPMENT.md`: `== ` and `!! ` in shell; in Python, `<helper>: ` on
  stdout, with stdout parsed by the launcher only where a line says so.
- Add `log()`/`problem()` to `launch-lib.sh` (finding 2) so new code stops hand-writing the prefixes.
- Keep player-facing text where it is. A message catalogue would separate the text from the condition that
  explains it.

### 11. Dead and legacy code (value low-medium, risk low; needs the maintainer's yes)

- **Never referenced** by any script, workflow or doc: `tools/find-test-files.sh`, `license-inventory.sh`,
  `license-probe.sh`, `ra-test.sh`, `stage-cores.sh`, `test-menu.sh`, `test-mgs.sh`, `test-ra-import.sh`,
  `xactive.py`, `xfocus.py`. Some may be hand tools used with `dd.sh`; ask before deleting.
- **The per-game folder path: done on project-review (review proposal 15).** `06`-`08`, the per-game
  `README.txt`, busybox and the launcher's `game/`/`ap.conf`/`name` branches are gone; `03-seed.sh`,
  `03b-patch.sh` and `03c-generate-room.sh` stay as test tools, and `SERVER=local` now takes its multiworld
  from `patches/`. As it was: (`build/06-package.sh`, `07`, `08`, `03-seed.sh`, `03b-patch.sh`): the `$PKG/game`
  and `ap.conf` branches in `launch.sh:9-16,27,48-50,57` and `Droidipelago.sh:313-319` (the SNES check reads `game/` and `ap.conf`). Review proposal 15 says
  retire it. Doing so simplifies finding 3's order and finding 2's `choose-game.sh`. `09-test-generic.sh` and
  `tools/test-failures.sh` use `07-test.sh`, so keep what they need.

### 12. Shell that would be clearer in Python (value low-medium, risk medium)

- The BizHawk `config.ini` is written as a heredoc and then edited by an inline Python heredoc
  (`launch.sh:1073-1117`). It becomes one `bizhawk_config.py`, as `s9x_config.py` already is for snes9x.
- `launch.sh`'s room keep-alive loop (`:908-965`) greps `client.log` by line number. It is fine in shell. It
  would move to Python only if it grows.
- The start-up check report and the game choice stay in shell: they run before the runtime's Python is known
  to work, or on ARM.

## Order of work

| Step | When | Conflicts | Device test |
|---|---|---|---|
| 1. Case names, build lock, routing table + check | done (this branch) | test-norom (3 branches, small) | no |
| 2. `04b`–`04e` onto `lib-source.sh`; per-`APBUILD` work folders | any time | none | no (compare staged trees) |
| 3. Ask about the unreferenced tools; delete the ones the maintainer does not use | any time | none | no |
| 4. Rename the letter cases, make letters fatal, one file per case | after project-review and fix-dos-romcheck | test-norom | no |
| 5. Settings reader everywhere (`readconf.sh` for game files and Droidipelago.sh's greps) | after project-review | launch.sh, Droidipelago.sh | yes, short: one game with a quoted password |
| 6. Table rows for consoles-tuning and steam-windows, `--strict` on | done (this branch) | none | no |
| 7. `aputil.py`; `ap_tracker.main` split; `panel.html` | after project-review, community-snapshots | ap_panel, ap_tracker | yes: companion page and tracker on one game |
| 8. `launch-lib.sh` with `emu_run`; then split `launch.sh` (finding 2) | after every launch.sh branch | launch.sh, launch-*.sh | yes: one game each in BizHawk, RetroArch (SNES and bridge), snes9x-nwa, a PC game, a Steam game |
| 9. Launcher reads the routing table; PC-game and Steam rows replace their `case` blocks | after step 8 | launch.sh, launch-pcgame.sh, Droidipelago.sh | yes, same set as step 8 |
| 10. `patch_any.py` strategies and checksum sources | after fix-dos-romcheck | patch_any.py | PC is enough for patching (test-failures.sh with real ROMs) |
| 11. Retire the per-game folder path | after step 5, with the maintainer's yes | launch.sh, Droidipelago.sh, build/03,06-08 | no |

Steps 8 and 9 are the risky ones: they move the code that starts every game. Land each as its own pull request,
with no other change in it, and smoke-test on both handhelds (AYN Thor, Odin 2 Portal). Ask the coordinating
session for them then.
