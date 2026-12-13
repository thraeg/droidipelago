# Working on Droidipelago

Orientation for anyone, human or coding agent, picking this project up. `docs/DEVELOPMENT.md` holds the
long-form notes (what was tested, what the launcher works around); this file is the short version plus the
rules. `README.md` is for players only: keep it about getting set up, and put developer detail in `docs/`.

## What this is

One download, `Droidipelago.zip` (and two smaller ones without the PC games or the emulators, which are fetched when a
game needs them), that lets a player run Archipelago multiworld games on an Android handheld
inside DroidDeck's x86-64 Linux environment. The player adds their own ROM and the patch file from their room;
`Droidipelago.sh` does the rest. It is an unofficial fan project: every public-facing document (README, player guide,
release notes, `LICENSES.txt`) must say it is not affiliated with or endorsed by Archipelago or DroidDeck.
The README, player guide and release notes also carry the AI disclosure next to that disclaimer: most of the
code and documentation was written by an AI coding assistant, under the direction of a human who decided what
to build and tested it on real handhelds. Keep both statements when editing those documents.

## Layout

| Path | What it is |
|---|---|
| `build/build.sh` | The one command: builds the download, checks it and runs the no-ROM tests, in Docker (`build/Dockerfile`) or in WSL chroots. CI (`.github/workflows/build.yml`) runs the same command, then `tools/test-make-updates.sh` (the release's update downloads) on its zip, and `tools/test-companion.sh` beside it. |
| `build/01..05-*.sh` | The build steps `build.sh` runs. `01-download.sh` holds the pinned versions and checksums, `04b-poptracker.sh` builds PopTracker and its SDL and copies in Debian's Xvfb for it to draw into (sources pinned in `build/poptracker.lock`; skipped when already built from them), `04c`, `04d`, `04e`, `04f`, `04g` and `04h` build snes9x-nwa, Secret of Evermore's client, Meritous, APDOOM, V6AP (VVVVVV) and the Aquaria randomizer the same way (`snes9x.lock`, `soeclient.lock`, `meritous.lock`, `apdoom.lock`, `v6ap.lock`, `aquaria.lock`; Meritous's and APDOOM's patches in `build/patches/meritous-ap/` and `build/patches/apdoom/`; `lib-source.sh` holds the shared fetch, CMake and library-bundling helpers), `05-runtime.sh` produces the download (libraries that two PC games carry go into `pcgames/lib` once; a new PC game joins its `PCGAMES` list and looks there; it also compiles `build/loopback.c`, the preload that keeps RetroArch's and snes9x-nwa's control ports on 127.0.0.1). `donor-setup.sh` and `clean-setup.sh` set up the two Debian 11 systems. |
| `build/09-test-generic.sh` | The end-to-end chroot test runner, with a patch file and ROM of your own. (The older per-game folders, `06`-`08`, are retired.) |
| `build/files/` | Everything that ships: `Droidipelago.sh` (entry point, runs natively on ARM), `launch.sh` with `launch-retroarch.sh` (and `launch-retroarch-android.sh`, for games played in the RetroArch app with `RETROARCH=android`), `launch-snes9x.sh`, `launch-pcgame.sh` and `launch-armsx2.sh` (PS2 games, played in the ARMSX2 app; `ps2.py` makes the disc, `pine_tcp/sitecustomize.py` lets their client reach it) and `launch-dolphin.sh` (GameCube games, played in the Dolphin app; `gamecube.py` makes the disc or finds one made on a computer, `bridge/dme_shim/` lets their client reach it) and `launch-azahar.sh` (3DS games, played in the Azahar app; `azahar.py` makes the room's mod, puts it in Azahar's user folder and watches the connection) (run under x86 translation; `app_emulator.py` decides which of the three apps plays a patch file, `launch.sh`'s `app_selftest` and `app_screen` are the screen they share, and `free_memory.py` has memory ready before the Dolphin or Azahar app starts a game), helpers (`patch_any.py`, `run_client.py` (starts the client a world registers for a patch file), `wake_room.py`, `msgbox.py`, `ap_status.py`, `ap_panel.py`, `ap_tracker.py`, `recipe.py` and `pcgame.py` (read, check and carry out PC games' recipes: `recipes/`, one text file per game; docs/RECIPES.md), `steam_mods.py` (Steam's own files, downloads), `apmenu.lua`, `hidewin.py`, `ra_import.py`, `fetch_part.py` (downloads an emulator or PC game this handheld lacks), `savesync.sh`: keeps `Droidipelago/saves` in step with the emulators' saves; `aputil.py` holds what the Python helpers share: the certificate context, log tailing, the stop check; standard library only and Python 3.8+, since `ap_status.py` and `ap_panel.py` may run on the handheld's own Python), `patch_ap.py` (patches applied to Archipelago at build time), `README-runtime.txt` (the player guide, shipped as `README.txt`). |
| `build/files/licenses/`, `build/files/mknotices.py`, `build/cores.lock` | Licence texts, the generator for `LICENSES.txt`, and the pinned RetroArch cores. |
| `community/` | The community snapshot, versioned apart from the rest (`snapshot.json`): `tracker_packs.json` (PopTracker packs a handheld may download) and `steam_mods.lock` (the Steam games' mods), every file pinned by tag and sha256. Ships as its own runtime layer. `tools/check-community-updates.py` proposes bumps; docs/COMMUNITY-SNAPSHOTS.md is the procedure. |
| `bridge/` | `ra_bridge.py` + `systems.py`, and `ra_wait.py` (waits for the RetroArch app, then marks the game ready): `ra_bridge.py` speaks BizHawk's connector protocol to the Archipelago client and RetroArch's network commands to the emulator. `dme_shim/` stands in for the `dolphin_memory_engine` module and talks to Dolphin for Android (docs/NATIVE-EMULATORS.md). Has its own README. |
| `companion/` | The Companion, the Android app players see as "Droidipelago": a WebView of the page `ap_panel.py` serves, for a handheld's second screen, plus native tabs that work with no game running (Running, Games with each game's room, Settings, Help, and ⊕ for adding a game step by step; they edit `settings.conf` and `<game>.conf` in the player's folder). Built by `tools/build-companion.sh`; shipped as a separate release asset, not in the zip. |
| `tools/` | Test, check and device helpers. `env.sh` is sourced by everything; `dd.sh` drives a handheld over adb; `check-zip.py`, `check-private.sh`, `test-game-routes.py` and `test-norom.sh` are among the checks `build.sh` and CI run. |
| `dist/` | Git-ignored. Built zip, unpacked copy, test screenshots. |

Build state lives outside the repo and is made on first use: with Docker, the volume `droidipelago-apbuild`
and three images; on the WSL path, `~/apbuild` (downloads, staging, payload; `APBUILD=` elsewhere) and two
Debian 11 chroots under `/opt/apchroot` (`APCHROOT=`; `bullseye` donates libraries, `clean` is the test
environment).

## Build and test

```
bash build/build.sh                                        # with Docker: build, check, no-ROM tests -> dist/
sudo bash build/build.sh --chroot                          # the same in WSL / Linux chroots, no Docker
bash build/build.sh --ref <earlier Droidipelago.zip>       # also compare the file list with an earlier build
```

`build.sh` runs `01-download.sh`, `02-stage.sh`, `04b-poptracker.sh`, `04c-snes9x.sh`, `04d-soeclient.sh`, `04e-meritous.sh`, `04f-apdoom.sh`, `04g-v6ap.sh`, `04h-aquaria.sh` and `05-runtime.sh` (and `04-chroot.sh` on the WSL path), then
`tools/test-game-routes.py --strict` (the routing table agrees with the launcher), `tools/check-zip.py` (layout, no ELF files outside the layer archives), `tools/test-rom-match.py` (ROM checksums and headers), `tools/test-savesync.sh` (save copying, made-up files), `tools/test-readconf.sh` (reading `settings.conf` as data), `tools/test-arrival.sh` (which game is the newest: by arrival, `patches/.arrived`), `tools/test-bridge.py` (the bridge against a fake RetroArch), `bridge/test_native_probes.py` (the Dolphin module stand-in against a fake GDB stub), `tools/test-gamecube.py` (making and finding GameCube discs, on made-up worlds and discs), `tools/test-azahar.py` (the 3DS helper, on made-up games), `tools/test-helpers.py` (`steam_mods`, `ap_tracker`, `ap_panel`, `ap_status` and `ps2` on made-up inputs), `tools/test-recipes.py` (game recipes: the reader, the shipped ones, made-up Steam installs and a made-up game), `tools/check-private.sh` (tracked files and
payload) and `tools/test-norom.sh` (63 named cases in a clean Debian 11 system with a virtual display: failures that need no ROM, the start-up check, the RetroArch app route, the emulators' control ports kept on this device, a damaged layer archive, a `settings.conf` bash would run, layer updates, optional parts fetched from a server in the test, BizHawk on home-made ROMs, and APQuest joining a room hosted in the test). Output: `dist/Droidipelago.zip`, `dist/Droidipelago-core.zip`, `dist/Droidipelago-minimal.zip`, `dist/payload.id`, `dist/layers.txt`, `dist/unzipped/`,
`dist/pinned-cores/pinned-retroarch-cores.tar.gz`, `dist/poptracker-sources/` (the GPL source of the PopTracker
build), `dist/snes9x-sources/` (the snes9x-nwa source it was built from), `dist/meritous-sources/` (Meritous's source and Droidipelago's patches), `dist/apdoom-sources/` (APDOOM's source), `dist/v6ap-sources/` and `dist/aquaria-sources/` (V6AP's and the Aquaria randomizer's), `dist/messages-norom/`. The steps still run one by one
(`sudo bash build/05-runtime.sh` after a launcher change, then `tools/export-dist.sh`).

Every input is pinned: versions and sha256 in `01-download.sh`, cores in `cores.lock` (missing ones come from
the release it names), Python packages in `python-constraints.txt` and, with the sha256 of each file, in
`python-lock.txt` (written by `tools/lock-python.py`; installed with `--require-hashes`, and
`build/check_requirements.py` stops the build if Archipelago's `requirements.txt` asks for something the lock does
not give), the companion's build-tools, platform and JDK in `tools/build-companion.sh`, the GitHub Actions by
commit, the Debian image by digest in
`Dockerfile`. The PopTracker packs players download are pinned too: release file and sha256 per pack in
`community/tracker_packs.json`, bumped with `python3 tools/check-community-updates.py --write` (it checks each
pack's uid; docs/COMMUNITY-SNAPSHOTS.md). Put strings that must never be published (your user name, room ids, device address) one per line
in `tools/private-patterns.txt` (git-ignored); CI reads them from the `PRIVATE_PATTERNS` secret.

Tests that need a room, ROMs or a handheld stay manual:

```
sudo bash tools/test-failures.sh [case names]              # 11 failure cases with your own ROMs and patches
sudo bash tools/test-sleep.sh                              # start a real game, suspend it, check it rejoins
sudo bash tools/test-snes9x.sh                             # KDL3 + Yoshi's Island through snes9x-nwa, solo seed
sudo bash tools/test-saves.sh <patch> <rom> [frames] [apworld ...]   # Droidipelago/saves: copy out, then bring a changed save in
sudo bash build/09-test-generic.sh <patch> <rom> [frames] [apworld ...]
CHECKS=40 sudo bash tools/test-tracker.sh <pack zip | none>   # PopTracker on the page, local room, no emulator
```

They need a multiworld room, patch files and ROMs of your own; point to them in `tools/local.env`
(copy `tools/local.env.example`), and they use the WSL chroots. On Windows, run these through `wsl.exe -u root bash <script>` with
`MSYS_NO_PATHCONV=1` set if the caller is Git Bash, and put anything with `$variables` in a script file rather
than an inline `bash -c` string.

A change to anything under `build/files/` or `bridge/` reaches players only after `05-runtime.sh` is rerun and
the release asset is replaced. Say which of "edited", "rebuilt", "tested on PC", "tested on a handheld" is
true; they are different claims.

## Rules

- **No personal details in the repo or the download.** No machine paths, user names, device addresses, room
  ids, real ports or players' names. Machine-specific values go in `tools/local.env` (git-ignored). Examples
  use obvious placeholders: `YourName`, `archipelago.gg:12345`, `xxxxxxxx`. Before pushing, search tracked
  files and the built payload for anything that slipped in (`tools/check-private.sh`, which `build.sh` runs;
  keep your own strings in `tools/private-patterns.txt`).
- **Nothing copyrighted goes in.** No ROMs, BIOS files, patch files from real rooms, generated multiworlds or
  community `.apworld` files, in the repo or in the download.
- **Licences.** The download redistributes other projects' software. If you add, remove or update a bundled
  component, update `mknotices.py`, the licence texts and `cores.lock` in the same change, and keep the
  "free, must stay free" statement: some bundled parts are non-commercial. Droidipelago's own files are MIT
  (`LICENSE`).
- **RetroArch cores are pinned by checksum** (`build/cores.lock`); the upstream buildbot keeps no old builds,
  so the pinned zips are attached to each release (`tools/pack-cores.sh`). A GPL core, RetroArch or pyevermizer
  that changes needs its source lines in `build/sources.lock` changed in the same commit. Do not swap a core without testing
  the games that use it.
- **The `Droidipelago` folder in the zip must contain no program (ELF) files** outside
  the layer archives in `runtime/` (`runtime/<layer>-<id>.tar.gz`). With one in it, DroidDeck copies the whole folder, ROMs included, instead of
  running `Droidipelago.sh` in place.
- **Never send RetroArch the `GET_STATUS` network command**, and do not probe a RetroArch that is still
  loading a game: both crash it. Do not send anything to a game someone is playing without asking them first.
- **Every text file uses LF line endings**, the player guide included (`.gitattributes`: `* text=auto eol=lf`;
  Notepad has read LF since Windows 10). A CR in a shell script breaks it in bash. Git normalizes commits, and
  `tools/check-zip.py` fails a download with a CR in any of its text files.
- **Player-facing text is for non-technical readers.** On a handheld there is no terminal: a failure must end
  in a full-screen message (`stop_early` in `launch.sh`) that says what is wrong and what to do, and anything
  the player must know belongs in `README-runtime.txt`.
- **A PC game is a recipe, not code.** Put it in `build/files/recipes/` (docs/RECIPES.md). When it does not fit, extend a
  kind in `pcgame.py` so that the next game can use it too; do not add a branch that names a game to the launcher. A player's
  recipe is not trusted: never run, source or `eval` anything from one, and keep its downloads pinned and its writing fenced
  (docs/RECIPES-DESIGN.md).
- **A new file ending or core needs a row in `build/files/game_routes.py`.** The launcher does not read
  the table yet, but `build.sh` checks it against the launcher's `case` branches
  (`tools/test-game-routes.py --strict`) and fails when they disagree; its output names the missing or
  different row.
- **Commits:** author name `thraeg` (set in this repo's git config; keep the configured no-reply email), plain
  descriptive messages that say what was tested and on what, and no `Co-Authored-By` or tool-attribution
  trailers.

## Things that will bite you

- Under x86 translation on the handheld, `mkdir -p` silently does nothing on Android shared storage (plain
  `mkdir` works), Python prints noise lines on stderr (parse stdout only), and x86 Go programs crash, which is
  why SNI runs as a native ARM build started by `Droidipelago.sh`.
- Android's `grep` needs `-E` for alternation; `\|` matches nothing.
- DroidDeck 0.8.0 starts every program a native script runs (`Droidipelago.sh`'s loops) in an Android process of its
  own (`com.droiddeck.launcher:gNN`), set up and torn down each time. A loop there that lasts the whole game waits with
  `nap` (bash's own `read -t`), not `sleep`.
- DroidDeck stops every process of a session while the screen is off, so anything timing-related has to cope
  with the wall clock jumping.
- BizHawk's "waterbox" cores (SNES, Genesis, DS, Saturn, N64, PS1) cannot load on these handhelds; that is why
  RetroArch and the bridge exist. Do not try to route those systems through BizHawk.
- The chroots' `/dev` is a recursive bind of WSL's own `/dev`. `umount -R` on it (to delete a chroot, say)
  also unmounts WSL's `/dev/pts` and friends, after which no `wsl.exe` command runs until `wsl --shutdown`.
  Run `mount --make-rslave <chroot>/dev` first, or leave the mounts alone. Never `rm -rf` a chroot with its
  mounts still in place.
- `05-runtime.sh` deletes and rebuilds `~/apbuild/payload` every time. The runtime ships as 16 layers
  (`build/layers.py`; DEVELOPMENT.md, "Layered runtime and updates"): a layer's id changes only when one of its
  files does, and a handheld unpacks only the layers whose id changed. A new top-level folder under `runtime/`
  must be given a layer in `layers.py`, or the build stops. Emulators and PC games are optional layers (`OPTIONAL` there;
  DEVELOPMENT.md, "Optional parts"): a new one needs a name in `PARTS` in `game_routes.py` and a place in `launch.sh`'s
  `PARTS=`, and nothing else may use its files without asking for it there.
- The smaller downloads and the launcher read parts out of a release's `Droidipelago.zip`. Never remove or replace that
  file on a release people still use.

## Releasing

1. Build and test locally (`build/build.sh`, plus the manual tests above that the change calls for). Optionally
   write `docs/release-notes/<tag>.md`: what changed, what was tested and on what.
2. Commit and push, then push a new tag starting with `v` on that commit (`-` in it, as in `v0.2-test`, marks a
   pre-release).
3. The workflow builds from the tag, runs the checks and tests, and publishes the release with `Droidipelago-core.zip`,
   `Droidipelago-minimal.zip`, `Droidipelago.zip`,
   `layers.txt`, `SHA256SUMS` (every asset's checksum), small `Droidipelago-update-from-<earlier tag>.zip` files (only the layers that changed since each of the three
   newest earlier releases with a `layers.txt`; `tools/make-updates.sh`), `pinned-retroarch-cores.tar.gz` and one
   `Droidipelago-sources-<tag>.tar` holding the PopTracker, SDL, snes9x-nwa, Meritous, APDOOM, V6AP and Aquaria
   source tarballs, each name once, the Aquaria randomizer's without its unused `docs/` pictures, and in `upstream/` the
   source of RetroArch, the GPL cores and pyevermizer that `tools/fetch-sources.sh` fetches and checks against
   `build/sources.lock`, stopping the release if one is missing or changed (PopTracker and Meritous are GPL and
   built with changes, APDOOM and the Aquaria randomizer are GPL, V6AP is a changed VVVVVV whose source licence allows only
   non-commercial passing on, and snes9x-nwa has LGPL and GPL parts compiled in, so their source goes with them). Its notes (`tools/release-notes.sh`) carry the unofficial-project
   disclaimer, the AI disclosure, the runtime id and its layers, and the commit. It never changes an existing release: a tag
   that already has one fails, so do not move tags; make a new one.
4. If the cores changed, change the `# pinned zips:` line in `cores.lock` to the new release afterwards.
5. If `companion/` changed: raise `versionCode` in its manifest, build it with `tools/build-companion.sh` signed
   with the project's release key (never the debug key; CI has no key), and attach it to the release the
   workflow published: `gh release upload <tag> dist/Droidipelago.apk`.
6. Sign the release on your own computer: `bash tools/sign-release.sh <tag> <release key .pem>`. It checks
   `Droidipelago-files.txt` (every file in the zip with its sha256, published by the workflow) and `SHA256SUMS`
   against the zip, signs both and uploads the `.sig` files. Once `RELEASE_KEY` is set in the companion's
   `Updates.java`, the app refuses a release that is not signed, so sign each release soon after it is published.
   The key is made once with `bash tools/sign-release.sh --new-key <file outside the repo>`; it never goes in the
   repository, a secret or a workflow (DEVELOPMENT.md, "Signed releases").

Releases made before the workflow (`v0.1-test`) were uploaded by hand and stay as they are.
