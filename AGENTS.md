# Working on Droidipelago

Orientation for anyone, human or coding agent, picking this project up. `docs/DEVELOPMENT.md` holds the
long-form notes (what was tested, what the launcher works around); this file is the short version plus the
rules. `README.md` is for players only: keep it about getting set up, and put developer detail in `docs/`.

## What this is

One download, `Droidipelago.zip`, that lets a player run Archipelago multiworld games on an Android handheld
inside DroidDeck's x86-64 Linux environment. The player adds their own ROM and the patch file from their room;
`Play.sh` does the rest. It is an unofficial fan project: every public-facing document (README, player guide,
release notes, `LICENSES.txt`) must say it is not affiliated with or endorsed by Archipelago or DroidDeck.
The README, player guide and release notes also carry the AI disclosure next to that disclaimer: most of the
code and documentation was written by an AI coding assistant, under the direction of a human who decided what
to build and tested it on real handhelds. Keep both statements when editing those documents.

## Layout

| Path | What it is |
|---|---|
| `build/01..05-*.sh` | The build, run in order in WSL/Linux x86-64. `05-runtime.sh` produces the download. `04b-poptracker.sh` builds PopTracker, its SDL and the Xvfb it draws into (`build/poptracker.lock` pins the sources). |
| `build/06..09-*.sh` | Older per-game packaging and the chroot test runners (`09-test-generic.sh` is the one in use). |
| `build/files/` | Everything that ships: `Play.sh` (entry point, runs natively on ARM), `launch.sh` and `launch-retroarch.sh` (run under x86 translation), helpers (`patch_any.py`, `wake_room.py`, `msgbox.py`, `ap_status.py`, `ap_panel.py`, `ap_tracker.py` with `tracker_packs.json`, `apmenu.lua`, `hidewin.py`, `ra_import.py`), `patch_ap.py` (patches applied to Archipelago at build time), `README-runtime.txt` (the player guide, shipped as `README.txt`). |
| `build/files/licenses/`, `build/files/mknotices.py`, `build/cores.lock` | Licence texts, the generator for `LICENSES.txt`, and the pinned RetroArch cores. |
| `bridge/` | `ra_bridge.py` + `systems.py`: speaks BizHawk's connector protocol to the Archipelago client and RetroArch's network commands to the emulator. Has its own README. |
| `companion/` | The Droidipelago Companion Android app: a WebView of the page `ap_panel.py` serves, for a handheld's second screen. Built by `tools/build-companion.sh`; shipped as a separate release asset, not in the zip. |
| `tools/` | Test and device helpers. `env.sh` is sourced by everything; `dd.sh` drives a handheld over adb. |
| `dist/` | Git-ignored. Built zip, unpacked copy, test screenshots. |

Build state lives outside the repo: `~/apbuild` (downloads, staging, payload) and two Debian 11 chroots under
`/opt/apchroot` (`bullseye` donates libraries, `clean` is the test environment).

## Build and test

```
bash build/01-download.sh && bash build/02-stage.sh        # as a normal user
sudo bash build/04-chroot.sh                               # once
sudo bash build/04b-poptracker.sh                          # once per PopTracker/SDL version (docs/TRACKERS.md)
sudo bash build/05-runtime.sh                              # the download: ~/apbuild/payload/Droidipelago.zip
sudo bash tools/export-dist.sh                             # copy it to dist/
sudo bash tools/test-failures.sh [letters]                 # 16 "something is missing or broken" cases
sudo bash tools/test-sleep.sh                              # start a real game, suspend it, check it rejoins
sudo bash build/09-test-generic.sh <patch> <rom> [frames] [apworld ...]
CHECKS=40 sudo bash tools/test-tracker.sh <pack zip>       # PopTracker on the page, local room, no emulator
```

The tests need a multiworld room, patch files and ROMs of your own; point to them in `tools/local.env`
(copy `tools/local.env.example`). On Windows, run these through `wsl.exe -u root bash <script>` with
`MSYS_NO_PATHCONV=1` set if the caller is Git Bash, and put anything with `$variables` in a script file rather
than an inline `bash -c` string.

A change to anything under `build/files/` or `bridge/` reaches players only after `05-runtime.sh` is rerun and
the release asset is replaced. Say which of "edited", "rebuilt", "tested on PC", "tested on a handheld" is
true; they are different claims.

## Rules

- **No personal details in the repo or the download.** No machine paths, user names, device addresses, room
  ids, real ports or players' names. Machine-specific values go in `tools/local.env` (git-ignored). Examples
  use obvious placeholders: `YourName`, `archipelago.gg:12345`, `xxxxxxxx`. Before pushing, search tracked
  files and the built payload for anything that slipped in.
- **Nothing copyrighted goes in.** No ROMs, BIOS files, patch files from real rooms, generated multiworlds or
  community `.apworld` files, in the repo or in the download.
- **Licences.** The download redistributes other projects' software. If you add, remove or update a bundled
  component, update `mknotices.py`, the licence texts and `cores.lock` in the same change, and keep the
  "free, must stay free" statement: some bundled parts are non-commercial. Droidipelago's own files are MIT
  (`LICENSE`).
- **RetroArch cores are pinned by checksum** (`build/cores.lock`); the upstream buildbot keeps no old builds,
  so the pinned zips are attached to each release (`tools/pack-cores.sh`). Do not swap a core without testing
  the games that use it.
- **The `Droidipelago` folder in the zip must contain no program (ELF) files** outside
  `runtime/payload.tar.gz`. With one in it, DroidDeck copies the whole folder, ROMs included, instead of
  running `Play.sh` in place.
- **Never send RetroArch the `GET_STATUS` network command**, and do not probe a RetroArch that is still
  loading a game: both crash it. Do not send anything to a game someone is playing without asking them first.
- **Line endings are stored as they are** (`.gitattributes`: `* -text`). Scripts are LF; the player guide is
  CRLF on purpose so it reads properly in Windows Notepad. Do not let an editor or git convert them.
- **Player-facing text is for non-technical readers.** On a handheld there is no terminal: a failure must end
  in a full-screen message (`stop_early` in `launch.sh`) that says what is wrong and what to do, and anything
  the player must know belongs in `README-runtime.txt`.
- **Commits:** author name `thraeg` (set in this repo's git config; keep the configured no-reply email), plain
  descriptive messages that say what was tested and on what, and no `Co-Authored-By` or tool-attribution
  trailers.

## Things that will bite you

- Under x86 translation on the handheld, `mkdir -p` silently does nothing on Android shared storage (plain
  `mkdir` works), Python prints noise lines on stderr (parse stdout only), and x86 Go programs crash, which is
  why SNI runs as a native ARM build started by `Play.sh`.
- Android's `grep` needs `-E` for alternation; `\|` matches nothing.
- DroidDeck stops every process of a session while the screen is off, so anything timing-related has to cope
  with the wall clock jumping.
- BizHawk's "waterbox" cores (SNES, Genesis, DS, Saturn, N64, PS1) cannot load on these handhelds; that is why
  RetroArch and the bridge exist. Do not try to route those systems through BizHawk.
- `05-runtime.sh` deletes and rebuilds `~/apbuild/payload` every time, and the payload id changes on every
  build, so a handheld unpacks the runtime again after any update.

## Releasing

1. Rebuild (`05-runtime.sh`), run the tests, `tools/export-dist.sh`, and `tools/pack-cores.sh` if cores changed.
2. Commit and push, move or create the release tag on that commit.
3. If `companion/` changed, raise `versionCode` in its manifest and build it with `tools/build-companion.sh`
   signed with the project's release key (never the debug key).
4. Upload `dist/Droidipelago.zip`, `dist/pinned-cores/pinned-retroarch-cores.tar.gz`,
   `dist/DroidipelagoCompanion.apk` and the four source tarballs named in `build/poptracker.lock` (from
   `~/apbuild/dl`; PopTracker is GPL and built with changes, so its source goes with it) to the release; the notes carry the unofficial-project disclaimer, the
   payload id (`runtime/payload.id` in the zip) and the commit.
