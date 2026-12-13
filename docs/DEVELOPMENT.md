# Developer notes

How Droidipelago is built, what has been tested, and what the launcher works around. Players do not need any of
this: see the [README](../README.md). [AGENTS.md](../AGENTS.md) is the short orientation and the rules.

Paths like `build/...` and `tools/...` are relative to the repository root.

Most of the code and these notes were written by an AI coding assistant under human direction. The test
record below says what was actually run and where; treat anything not listed there as untested.

## How the download is laid out

`Droidipelago.zip` (built by `build/05-runtime.sh`, copied to the git-ignored `dist/` by `tools/export-dist.sh`) is the same for every player and game; `Droidipelago-core.zip` and
`Droidipelago-minimal.zip` are the same folder without some layer archives (see Optional parts). It unzips
to one `Droidipelago` folder, which can go anywhere DroidDeck can see (the top of internal storage is suggested;
Download and an SD card work too). `launch.sh` takes the player's files from the folder `Droidipelago.sh` is in.

| Folder | What goes in it |
|---|---|
| `runtime/` | the runtime in layers: `layers.txt` and one archive per layer, unpacked on first start and after that only the layers whose id changed (see Layered runtime and updates); `release.txt` names the release |
| `Droidipelago.sh` | at the top of the folder; the only thing added in DroidDeck (Desktop tab > + > Script). The folder holds no program (ELF) files, so DroidDeck links to it and runs the script in place, natively, instead of copying the folder (DroidDeck's `UserApps.planScript`: any ELF file in the first four levels means a copy). The tile is named after the file, hence the name. The tile stores the folder and the file name, so a newer `Droidipelago.sh` in the same folder is used without adding the tile again |
| `retroarch/` | optional and manual only: if the player puts their own `retroarch.cfg` here, `ra_import.py` takes an allowlist of look-and-feel settings from it. Nothing is searched for elsewhere |
| `roms/` | the player's own ROMs (matched by checksum, from the world or else the patch file; by file ending and header when neither names one; zips fine) |
| `patches/` | the patch file from the room page; the newest one (by arrival, `patches/.arrived`) is the game that starts |
| `apworlds/` | `.apworld` files, community games only |

A launcher folder with no `game/` inside takes the newest patch in `Droidipelago/patches`, names the save/log
folder after it, reads the room address from it, and stops with an on-screen message when the patch, the ROM or
the world file is missing. `Droidipelago/settings.conf` (SERVER=, PASSWORD=) overrides the address.
`build/09-test-generic.sh <patch> <rom> [frames] [apworld ...]` tests this in the clean chroot. The player guide
is `build/files/README-runtime.txt` (shipped as `Droidipelago/README.txt`). The older per-game folders
(`06-package.sh`, a folder per game with its patch or ROM in `game/`) were retired in December 2026; the
launcher no longer looks for one. Tested on the Thor with The Minish Cap (community world `tmc.apworld`).

## Layered runtime and updates

The runtime is shipped in 16 layers, so that an update unpacks (and, with the small update download, carries)
only what changed. `build/layers.py` packs them from the runtime tree `05-runtime.sh` builds:

| Layer | What is in it | Size (gzip) |
|---|---|---|
| `python` | `runtime/python`: Python and its packages, with pyevermizer and zilliandomizer | 45 MB |
| `archipelago` | `archipelago`, with `patch_ap.py` applied | 17 MB |
| `libs` | `runtime/lib`: the x86-64 libraries several programs use, and `libstdbuf.so` | 7.5 MB |
| `sni` | `sni` | 11 MB |
| `poptracker` | `poptracker`, with its Xvfb | 10 MB |
| `bizhawk` | `bizhawk` and `runtime/mono` | 63 MB |
| `retroarch` | `retroarch` with its cores and libraries | 18 MB |
| `snes9x` | `snes9x` | 13.5 MB |
| `soeclient` | `soeclient` | 2 MB |
| `pcgames` | `pcgames/lib`: the libraries two or more of the PC games use (docs/PC-GAMES.md) | 5.5 MB |
| `meritous`, `apdoom`, `v6ap`, `aquaria` | one PC game each | 2, 3.5, 4 and 6.5 MB |
| `community` | `community/`: the community snapshot, the PopTracker pack list and the Steam mod pins, with its own version (docs/COMMUNITY-SNAPSHOTS.md) | 0.03 MB |
| `launcher` | everything else at the top of the tree: `launch.sh`, the Python helpers, `apmenu.lua`, `bridge/` | 0.1 MB |

Up to v0.6 there were seven (`python` held Archipelago too, `bizhawk` held `runtime/lib`, and `helpers` and `pcgames`
held several programs each); docs/SPLIT-DOWNLOADS.md says why they were split. Two things make the runtime smaller than
it was then: `05-runtime.sh` leaves out BizHawk's cores that cannot load on these handhelds (its `.wbx` files and the
PSP core), and strips debug symbols from Python's packages, PopTracker and V6AP.

Each layer is `runtime/<name>-<id>.tar.gz`, listed in `runtime/layers.txt` (`name id file bytes`; two more fields for an
optional part). The archives
are reproducible: entries sorted, one fixed file time (2026-01-01), owner root, modes 755 for folders and
programs and 644 for the rest (so the builder's umask does not matter), no time in the gzip header. The id is the
start of the archive's sha256, so it changes exactly when a file in the layer changes. The compressed bytes do not
depend on the zlib either: the same tree packed with zlib 1.2.11 (Debian 11, the build container), 1.3 (a WSL
Ubuntu) and 1.4 (the staged Python) gave the same ids, the ones `v0.6-test` published. The id stays the archive's
sha256 rather than the uncompressed tar's, because `Droidipelago.sh` and every released companion check the
archive against it. A new top-level
folder under `runtime/` that no layer names stops the build (`LAYERS` in `layers.py`); any other new top-level
file or folder goes into `launcher`. `dist/payload.id` is now the start of the sha256 of `layers.txt`: one id
for the whole runtime, used in the release notes. On a tag, CI writes the tag to `runtime/release.txt`, which is
how a player can tell which version they have.

On the handheld `Droidipelago.sh` reads `layers.txt` and compares each id with
`~/.local/share/archipelago-android/runtime/.layers/<name>`. A layer whose id differs is unpacked into
`runtime/.new`; the folders and files it held before (`.layers/<name>.roots`, with `runtime/` counted one level
deeper because several layers share it) are removed and the new ones moved in; the id is written last, so a cut-off
unpack is redone on the next start. A folder that another layer's list names as well is never removed: that is what
lets a release move a folder from one layer to another (`drop_roots`; up to v0.6 the script would have unpacked the
new layer and then deleted its folder along with the old layer's). The other way round is not safe: an older
download (v0.6 or before) unzipped over a newer one runs the older script, which deletes folders it has just
unpacked. Then it removes layers the manifest no longer names, and any `.tar.gz` in the
folder's `runtime/` that `layers.txt` does not name (archives an update replaced, and the `payload.tar.gz` of a
download from before the layers). A runtime unpacked from a single `payload.tar.gz` (`.payload.id`, every release
up to v0.3-test) is replaced as a whole the first time. Each step is logged in the player's
`Droidipelago/logs/runtime-updates.txt`. Per-game folders with a `payload.tar.gz` and no `layers.txt` still unpack
the old way.

If a layer that has to be unpacked is missing (a small update put on a version other than the one it is for),
nothing is changed and the player is told to get the full download. That message, like the other early ones in
`Droidipelago.sh`, is shown with the still-unpacked runtime's own `msgbox.py` (under `droiddeck-fex` on ARM),
so it reaches the screen on handhelds without zenity; the old dialog fallback stays for a first start.

**The small update.** `build/layers.py update <full zip> <earlier layers.txt> <earlier tag> <out zip>` writes the
same `Droidipelago` folder as the full zip minus the layer archives the earlier release already had, plus
`runtime/update-base.txt` naming that release. The release job (`tools/make-updates.sh`) does this against each of
the three newest earlier releases that have a `layers.txt` asset (older ones and those from before the layers are
skipped), checks each with `tools/check-zip.py --update`, and attaches it as
`Droidipelago-update-from-<earlier tag>.zip` when it is under three quarters of the full zip; once one is not, the
older ones are not tried. The release notes list each. `tools/test-make-updates.sh` checks this in CI against the
build and made-up earlier releases (a stand-in for `gh`). Each release also
gets its `layers.txt` as an asset, for the next one to compare with and for the update check below. The first
layered release has nothing to compare with and gets no small update.

What decides the update's size is whether CI rebuilds the unchanged layers to the same bytes. The upstream
downloads are pinned and identical; the programs built from source (PopTracker, snes9x-nwa, ap-soeclient) are kept
in an Actions cache keyed on their lock files and build scripts, so a compiler run does not change their layers
between releases. If that cache has expired, they are rebuilt and go into the update. The PC games
built from source (Meritous, APDOOM, V6AP, the Aquaria randomizer) have a cache of their own the same way. The `python`
layer comes from pinned wheels with `__pycache__` removed, and KivyMD, which writes its build date into a file, is
built with a fixed one (`SOURCE_DATE_EPOCH` in `02-stage.sh`; before that, this layer was new in every release); two builds from the same staging gave the same ids,
but two CI runs from nothing have not been compared yet (the first layered release will show it).

Tested 3 Dec 2026: two `--chroot` builds from the same staging gave identical ids for all five layers; a build that
changed only `launch.sh`, `ap_status.py` and the new `check_update.py` changed only `launcher`, and its update zip
was 0.6 MB (82 KB of it the layer; the rest `Droidipelago.sh`, the licence texts and placeholders). 13/13 no-ROM
cases passed on each build. On the AYN Thor (SD-card folder, DroidDeck 0.7.11), from v0.3-test as published
(single archive, unpacked in about 8 s): the layered download unzipped over it replaced that runtime and unpacked
all five layers in 5 s, removed the old `payload.tar.gz`, and Castlevania: Circle of the Moon (BizHawk) started
and joined its room. The launcher-only update on top unpacked only `launcher` (under a second), removed the
replaced archive, and the same game started and joined; so did Super Metroid (RetroArch with the native SNI from
`helpers`; RetroArch's first start crashed during audio setup before loading anything, the known cold-start case
the launcher restarts it for). A manifest naming a missing layer showed the "only works on top of ..." message
full screen through the old runtime's message screen.

### Optional parts

A folder may lack an emulator or a PC game until a game needs it. `OPTIONAL` in `build/layers.py` marks those layers:
`emulator` (`bizhawk`, `retroarch`, `snes9x`, `soeclient`) or `game` (`pcgames`, `meritous`, `apdoom`, `v6ap`,
`aquaria`). In `layers.txt` their lines have two more fields, the kind and the archive's whole sha256. Programs from before
this (released companions, `check_update.py`) skip lines that do not have four fields, so they neither miss these
layers nor offer them.

| Download | Without | `layers.py` |
|---|---|---|
| `Droidipelago-core.zip` (listed first) | the PC games | `core` |
| `Droidipelago-minimal.zip` | the PC games and the emulators | `minimal` |
| `Droidipelago.zip` | nothing | |
| `Droidipelago-update-from-<tag>.zip` | unchanged layers, and always the PC games | `update` |

All of them carry the same `layers.txt`. The parts are not files of their own on the release page: the layer archives
are stored uncompressed in `Droidipelago.zip`, so one is read out of it with HTTP range requests. **A release's
`Droidipelago.zip` must stay up for as long as people use that version.**

- **Which game needs what** is in `game_routes.py` (`PARTS`, `EMULATOR_PARTS`, `parts`). `launch.sh` works it out itself
  (`PARTS=`) after it has settled on an emulator; `tools/test-game-routes.py` compares the two. The companion reads
  `runtime/parts.txt`, which `game_routes.py parts-file` writes at build time.
- **At game start** `launch.sh` runs `fetch_part.py` for a part that is not unpacked, after the ROM, patch file and room
  have been checked. It downloads to `<archive>.part` (kept when it stops, and carried on from), checks the sha256,
  renames it, and unpacks it as `unpack_layer` would. The release is the one in `release.txt`; a build without
  one (CI, local) has nowhere to fetch from and says so. Exit codes: 0 there, 3 cancelled, 1 with the player's message.
  The native SNI's two-minute wait does not run meanwhile (`$AP_SNI_GO.hold`).
- **At every start** `Droidipelago.sh` unpacks the optional archives the folder has, and deletes the unpacked copy of one whose
  archive is gone. So removing a part is deleting its archive, and an old version's part never runs after an
  update. A damaged optional archive is deleted and fetched again when needed; a damaged required one still stops.
- **The companion** (`Parts.java`, `Updates.java`) offers the three downloads for a new folder, shows a missing part in "Add a
  game", and lists, downloads and removes parts under Settings. An update brings the parts the folder has. Coming from
  v0.6 or earlier, where everyone had everything, it brings the emulators and the PC games there is a game file for.

The `part-` cases and `minimal-download` in `tools/test-norom.sh` cover the launcher's side against a server on
127.0.0.1.

A test copy like this is started by a small script that sets `XDG_DATA_HOME` and runs `Droidipelago.sh`. Keep that script in a
folder of its own, never in or beside the data folder: DroidDeck looks at the programs near what it is asked to run, finds the
unpacked x86 runtime there, runs the script itself under FEX, and the session stops at "Getting the desktop ready".

Tested on the AYN Thor on 11 and 12 December 2026 (DroidDeck 0.8.0, build `3e6874f`), in a copy of a v0.6-test install with
a data folder of its own (`XDG_DATA_HOME`), a room on the PC, and a server on the PC in place of the release page:

- `Droidipelago-core.zip` unzipped over v0.6-test: all layers regrouped in about 7 s, the old archives gone, and every save,
  setting and ROM as before. Castlevania: Circle of the Moon and Mega Man 3 (BizHawk), Super Metroid (RetroArch) and
  Kirby's Dream Land 3 (snes9x-nwa) started and joined.
- Meritous fetched at its start, with the connection cut half way; removed by deleting its archives, and fetched again; cancelled
  by touch, after which DroidDeck went back quietly; the handheld asleep during the download, which then finished.
- From GitHub itself, Wi-Fi on: the v0.6-test zip's index was read, and the message said the part is not in that release. Wi-Fi off:
  the "not online" message after about 30 s.
- A first start of `Droidipelago-minimal.zip`: RetroArch fetched over a slow link in 156 s, and SNI still attached afterwards (its
  two-minute wait held); BizHawk fetched at full speed. Both games joined.

- RetroArch fetched from GitHub itself, by the launcher and by the companion app: its archive is the same one as in v0.6-test, so
  that release serves as the source (with `runtime/release.txt` saying `v0.6-test`).
- The companion app (debug build, updated in place): the list under Settings, for this folder and for one from v0.4-test; Remove,
  Download, a download with Wi-Fi off and then carried on, a part the release lacks, a build with no release name, and
  "Download now" in a game's steps.

The controller does not press Cancel (like the other questions, it takes touch or Escape). Not tested on a handheld: low storage, a
first start of the core or full download, the tracker, the companion's Stop button during a part's download, and its update
screen with the three sizes, which needs a release that has them.

**Optional update notice: implemented, off by default.** With `UPDATE_CHECK=1` in `settings.conf`, `launch.sh`
runs `check_update.py` in the background: it reads GitHub's public release list for the newest release that has a
`layers.txt`, compares its ids with the unpacked layers, and if any differs writes "Droidipelago <tag> is
available ..." into the client's messages (seen on the companion page) and, for games in RetroArch, shows it once
as a notification (`ap_status.py`). Nothing identifies the player: two plain HTTPS requests with a fixed user
agent. It never downloads or installs anything. Not covered: games in BizHawk show it only on the companion page
(the in-game menu shows the connection status line). Tested on PC against a simulated newer release, and on the
Thor, where it reported correctly that no release has layers yet.

**DroidDeck's GitHub install tab: not a replacement for the zip today.** Read in DroidDeck's source
(`UserApps.kt`, `AppImageManager.kt`, main at 2 Dec 2026): the tab takes only `.AppImage` assets, from the newest
of a repository's last 15 releases (a full release before a pre-release, an aarch64 build before an x86 one),
downloads it into the app's cache, extracts its squashfs into DroidDeck's own storage
(`/opt/appimages/user/<id>/app`) and runs its `AppRun`; "update" downloads and extracts the whole AppImage again.
For Droidipelago that would mean: an AppImage of about 270 MB downloaded in full and unpacked in full on every
update (the opposite of the layers); the program living in DroidDeck's storage, so the player's ROMs, patch files
and settings would need a separate folder on shared storage; and an aarch64 AppImage runtime, because SNI must
start natively before the launcher goes under translation. It would save the player one unzip and give a tile
without "Add > Script". Worth revisiting if DroidDeck learns to install a zip or a script folder from a release,
or as a tiny aarch64 "installer" AppImage whose `AppRun` downloads the changed layers itself (that would also
need the layer download and checksum checks this project does not have yet).

## Signed releases

The checksums inside a release (the layer ids, the zip's CRCs, `SHA256SUMS`) show that a download is whole, not
who made it: whoever can change a release's files can change its checksums with them. The companion app's update
is protected by Android (a new version must be signed with the installed app's key); the folder, whose scripts
DroidDeck runs, needs a signature of its own:

- The release job publishes `Droidipelago-files.txt` (`tools/release-files.py`): `# tag <tag>`, then one
  `sha256 size path` line for every file in `Droidipelago.zip`.
- The maintainer signs it, and `SHA256SUMS`, on their own computer with the project's release key
  (`tools/sign-release.sh <tag> <key.pem>`: ECDSA P-256 with SHA-256 through openssl; it checks the list and the
  sums against the zip first and uploads `Droidipelago-files.txt.sig` and `SHA256SUMS.sig`). The key is never
  on GitHub, in a secret or in a workflow, so a release changed there, even by a workflow someone pushed, is not
  signed by it. Make it once with `tools/sign-release.sh --new-key <file outside the repo>` and keep a backup.
- The companion carries the key's public half (`RELEASE_KEY` in `Updates.java`, base64 of the DER key that
  `--new-key` prints). With it set, the folder download (`Signed.java`) refuses a release with no signed list, a
  signature from another key, a list for another tag, a zip with a file not in the list or of another size, and a
  file whose sha256 differs (each file is written as `.part` and takes its real name only once it matches).
  `RELEASE_KEY` is empty until the maintainer makes the key; until then the app checks each file against its own
  zip, as before.
- Anyone can check a manual download: `openssl dgst -sha256 -verify release-key.pem -signature SHA256SUMS.sig
  SHA256SUMS`, then `sha256sum -c SHA256SUMS` (with the public key published once the key exists).
- `tools/test-companion.sh` checks the whole chain on a PC: `release-files.py` writes and `--check`s a list,
  openssl signs it, `Signed.java` accepts that signature and refuses a changed list or another key.

`Droidipelago.sh` itself cannot check a signature (it runs on Android's own shell, with no openssl): a zip unzipped
by hand is as trustworthy as where it came from.

## Licences of what the download passes on

The download redistributes other projects' builds, so it carries their licences and says where the source is:

- `Droidipelago/LICENSES.txt` is generated by `build/files/mknotices.py` during `05-runtime.sh`. It names every
  part, its version or commit, its licence and its source address, and states that the download must stay free
  (Genesis Plus GX, snes9x-nwa and several cores inside BizHawk are non-commercial).
- `Droidipelago/licenses/` holds the licence texts: upstream ones kept in `build/files/licenses/` (BizHawk and
  the five RetroArch cores, fetched 27 Nov 2026), ones copied from the staged upstream archives (Archipelago,
  RetroArch, SNI, Python), the Debian `copyright` file of every package a library was copied from
  (`licenses/debian/`), and a list of the Python packages with their licences.
- `build/cores.lock` pins the RetroArch cores by checksum, because the libretro buildbot only offers "latest
  nightly". `01-download.sh` and `05-runtime.sh` stop if a core zip differs. The buildbot does not keep old
  builds, so the pinned zips are attached to each release (`tools/pack-cores.sh`).

BizHawk's own licence file says its mix of core licences is unresolved; we pass on its official release
unchanged. Droidipelago's own work (the launcher, the bridge, the build and test scripts) is under the MIT licence, see
`LICENSE`; that licence does not extend to the software the download passes on. This is a good-faith reading,
not legal advice.

## Failure messages

`launch.sh` stops with `stop_early`, which shows the text full screen through `build/files/msgbox.py` (Pillow
plus plain Xlib, so nothing has to be installed on the device; the Thor's Linux has no zenity). Its time limit
counts only time on screen: each loop step adds at most half a second, because DroidDeck stops the session while
the screen is off and every clock, `time.monotonic` included, keeps running meanwhile. An emulator or PC game
that ends on a signal other than SIGINT or SIGTERM (`emu_ended`) leaves a message that `cleanup` shows after
the saves are copied out, so a crash mid-game does not end in a black screen. Before 28 Nov
2026 the only path was zenity, so on the Thor a failure showed nothing but DroidDeck's "The session ended".
Until December 2026 `tools/test-failures.sh` ran sixteen cases in the clean chroot (nothing added; missing,
wrong-version, damaged ROM; damaged ROM zip; cut-short, garbage and empty patch file; missing and damaged
.apworld; host-named patch with no room address; game file with missing ROM, no ROM line, no SERVER line,
unsupported system) and saved each screen to `dist/messages/`. All sixteen stopped with exit 2 and a specific
message. The five that need no ROM or room (nothing added and the four game-file cases) have since moved to
`tools/test-norom.sh`, with five new ones built from made-up patch files, and run on every build (see
Building); `test-failures.sh` keeps the eleven that need your own ROMs and patch files. On the Thor the message was
seen on screen for the missing-ROM game-file case; closing it by tap was not confirmed there, and the
screenshot tool only captured DroidDeck's overlay. A patch file in a newer format than the bundled Archipelago reads,
and an `.apworld` whose `minimum_ap_version` is newer (or `maximum_ap_version` older) than the bundled
Archipelago, stop with a message naming both versions (`patch_any.py`; no-ROM cases `patch-too-new` and `apworld-too-new`). Not covered: an
.apworld that is a valid zip but fails to load for another reason, a core game added in a newer Archipelago (the
"community game" message then says it may be that), and a patch made by a newer Archipelago in the same format.
The messages from `Droidipelago.sh` before the runtime is unpacked go through an earlier unpacked runtime's
message screen when there is one (seen on the Thor for a missing layer); on a first start they only show if the
device has zenity or xmessage. They are also written to `Droidipelago/logs/start-problem.txt`.

## Start-up check

`Droidipelago.sh` runs `start_check` on every start, natively on ARM, before it unpacks anything or starts SNI
and the native helpers; on an x86 PC before it runs `launch.sh`. It was added after a day spent finding why NES
games ran at half speed (the cause was DroidDeck's FEX update of 5 Dec 2026, `fex-2612-r19`): the facts that
would have shown that at once now go into every `launcher.log`.

1. **Leftovers of an earlier start** are stopped (TERM, CONT for what DroidDeck suspended, KILL after 3 s; a
   zombie counts as stopped, since nothing in DroidDeck's Linux may reap it soon) and listed in the log. A process
   counts as Droidipelago's only if its environment holds `AP_DROIDIPELAGO_START` (which `Droidipelago.sh`
   exports, so everything a start runs inherits it), or its program (the first argument after FEX's own) or the
   script an interpreter (bash, python3, mono) runs lies in the unpacked runtime, or it is bash running a
   `Droidipelago.sh` (an older version's SNI and helper loops), or it is SNI whose program is in the runtime.
   Never by name alone. The script itself, the programs that started it and anything it started are skipped.
   FEXServer, gamescope, Steam, Wine, pressure-vessel, DroidDeck's own programs and the like are never stopped,
   even when an earlier start left them.
2. **Other large programs** are listed with their resident size, never stopped: Steam (with its web helper and
   pressure-vessel), Wine or Proton, another `droiddeck-session`, a .NET or Mono program over 150 MB, anything
   else over 300 MB. Resident sizes count shared memory in every process, so a group's sum runs high.
3. **Memory and storage:** MemAvailable, MemTotal, swap, and free space where the runtime and the internal saves
   are and where the `Droidipelago` folder is (`df -P`).
4. **DroidDeck's setup:** the FEX build tag (`/usr/local/share/fex-emu/.droiddeck-tag`, with its install time,
   and `DD_FEX_TAG` when DroidDeck wants another), the date of DroidDeck's Linux scripts (the app's version is
   not visible inside the session), the device and chip (`DD_DEVICE_NAME`, `DD_SOC_NAME`) and the screen
   (`DD_WIDTH`, `DD_HEIGHT`, `DD_REFRESH`). The FEX preset reaches only programs run through `droiddeck-fex`
   (it applies `~/.config/droiddeck/game-environment.json`), so `launch.sh` logs the `FEX_*` settings it sees
   and names the preset they match. Android's Game Mode (standard, performance, battery) is not visible inside
   the session.

The findings go to `/tmp/ap-startcheck-<pid>` (`AP_STARTCHECK`): `== ` lines `launch.sh` copies into
`launcher.log`, `@KEY=value` lines it reads. It then asks the player (`msgbox.py --ask`, 180 s, no answer is no)
whether to start anyway when:

- free memory is under what the game needs at the start: 1000 MB (Droidipelago's own programs take about 0.3 GB,
  0.45 GB with the tracker open, `docs/PC-GAMES.md`; an emulator or small PC game about 0.5 GB, an estimate), or
  2800 MB for Hollow Knight and Stardew Valley (Hollow Knight takes about 2.4 GB with its graphics memory;
  Stardew is assumed alike). `MIN_FREE_MEMORY_MB` in `settings.conf` replaces the figure. The question names the
  large programs found and what to close;
- internal storage has under 200 MB free, or the `Droidipelago` folder's storage under 50 MB.

No ends the start with exit code 0 and the logs copied (with exit code 2, as the other early stops use, DroidDeck
shows "stopped unexpectedly. Share the logs with a bug report", which is wrong for the player's own choice).
Before unpacking, `Droidipelago.sh` also stops with a message when the layers to unpack need more space than is
free: 2.8 times their archives' size plus 50 MB (the whole runtime was 279 MB of archives and 744 MB unpacked on 6
Dec 2026). `START_CHECK=0` in `settings.conf` turns all of it off. With an older `Droidipelago.sh` (no
`AP_STARTCHECK`) `launch.sh` logs that the check did not run.

No-ROM cases `startcheck-*` test it: `startcheck-leftovers` starts five sleeping programs whose parent has gone (one by the runtime's path,
one marked, one suspended with SIGSTOP, one only named `retroarch`, one marked but named `steam`) and checks that
exactly the first three stop; `startcheck-low-memory` and `startcheck-steam-memory` set `AP_TEST_MEMAVAIL_MB`,
`startcheck-low-storage` `AP_TEST_FREE_MB`, and check the question.


On the Thor (AYN Thor, DroidDeck 0.7.11, FEX `fex-2612-r19`, 6 Dec 2026), from a separate test folder:

- The check takes 53 to 72 ms natively with nothing to stop, and 227 ms when it stopped four programs.
- DroidDeck itself ends every process in its Linux when a session starts, also with `START_CHECK=0`, and
  ending a suspended session (DroidDeck refuses a new start while one is suspended) ends all of that session's
  programs. So on this DroidDeck an earlier start leaves nothing for the check to find; it stays for leftovers
  inside one session and for other versions. Its stopping was tested by running `start_check` alone against
  programs started outside a session: one by the runtime's path, one marked, one suspended, and a suspended
  x86 Python under FEX were stopped; one only named `retroarch` and FEXServer were left alone.
- Programs started through `droiddeckctl native` have SIGTERM blocked (inherited), so they ignore TERM and were
  stopped only by the KILL after 3 s. A session's own programs do not block it.
- The facts line has no device or chip: this DroidDeck sets no `DD_DEVICE_NAME` or `DD_SOC_NAME`. The FEX
  preset of a folder with no game settings in DroidDeck reads as "FEX defaults".
- The memory question (forced with `MIN_FREE_MEMORY_MB=9000`) was answered by touch: the screen works as a
  touchpad, so a finger drags the pointer onto Yes or No and a tap answers.

## Building

One command builds the download from a fresh clone, checks it and runs the tests that need no ROM:

```
bash build/build.sh                       # in Docker (build/Dockerfile); needs nothing else
sudo bash build/build.sh --chroot         # WSL Ubuntu / Linux x86-64 without Docker: Debian 11 chroots
```

Both make whatever is missing (images or chroots, the build folder) and leave the download in `dist/`. The
GitHub Actions workflow (`.github/workflows/build.yml`) runs `build/build.sh --docker` on every push and pull
request, and on a `v*` tag publishes a release (see AGENTS.md, Releasing).

What `build.sh` does:

1. `01-download.sh`: every upstream file, each checked against a sha256 written in the script (BizHawk,
   Archipelago source, python-build-standalone, SNI for x86 and ARM, RetroArch, Debian's ARM busybox with a
   snapshot.debian.org fallback). The RetroArch cores are checked against `cores.lock`; missing ones come from
   the `pinned-retroarch-cores.tar.gz` of the release that `cores.lock` names, because the libretro buildbot
   only keeps its latest build.
2. `02-stage.sh`: unpacks them and installs Archipelago's Python packages at the exact versions in
   `python-constraints.txt`.
3. `05-runtime.sh`: the runtime tree, packed into its layers by `build/layers.py`, and `Droidipelago.zip`. Mono and the bundled libraries come from a Debian 11
   system with `donor-setup.sh` applied: the `build` image (where the build runs, `DONOR=` empty) or the
   `$APCHROOT/bullseye` chroot (`04-chroot.sh`).
4. Checks: `tools/test-game-routes.py --strict` (`build/files/game_routes.py`, the routing table the launcher
   does not read yet, agrees with the launcher's `case` branches; a file ending added to one and not the other fails
   the build), `tools/test-recipes.py` (PC games' recipes, docs/RECIPES.md), `tools/check-zip.py` (one `Droidipelago` folder with the expected files, `layers.txt` and every
   layer archive it names, and no ELF file outside those archives; with `--ref <zip>` the file list, archives
   compared by layer name, and `Droidipelago.sh`/`README.txt` against an earlier build), `tools/check-private.sh` (see below), and `tools/test-norom.sh`.
5. `tools/test-norom.sh` runs the unpacked download in a clean Debian 11 system (`clean-setup.sh`: the `clean`
   image, or the `$APCHROOT/clean` chroot) through the cases that need no ROM or room of anyone's (34 today): nothing added,
   a made-up core-game patch with no ROM, a community patch with no apworld, garbage and empty patch files, a
   damaged apworld, a disc patch whose client has no PINE, a patch file in a newer format and an apworld that
   needs a newer Archipelago (`patch-too-new`, `apworld-too-new`), the game-file cases (PC and Steam games
   included), `GAME=` in `settings.conf` choosing an older patch file and naming one that is gone
   (`settings-game-picks-older`, `settings-game-file-gone`), a `settings.conf` with lines bash would run
   (`settings-lines-not-run`: read as data by `readconf.sh`, nothing runs, the log notes the lines it could not
   use), `SERVER=local` with nothing to host (`server-local-nothing-to-host`), the start-up check, the folder
   moved elsewhere, a damaged layer archive (`layer-damaged`: `Droidipelago.sh`'s own message, exit code 3), an
   update that changes one layer (`update-one-layer`: only that layer unpacked, the archive it replaces removed),
   an update zip over the wrong version (`update-wrong-base`: "part of the update is missing", naming the version
   it was for, nothing replaced), and the happy path (`apquest-happy-path`: a solo APQuest multiworld generated
   and hosted in the test, the game file `GAME=apquest`; passes when the text client and APQuest's own client
   have joined, the companion page answers and the game ends with no message once it is closed). A case that
   starts `Droidipelago.sh` itself is registered by its `if want_own <name>; then` line.
   Each case has a descriptive name, used to choose it, in the results and for its picture
   (`dist/messages-norom/<name>.png`); a name used twice stops the script before anything runs. Each must stop
   with exit code 2 (0 where the player is asked and says no), the expected text, a screen picture and logs
   copied to the player's folder. In Docker the message must also
   reach a virtual X display, which runs in its own `xvfb` container so its libraries stay out of the clean one;
   on the WSL path the same display is an Xvfb run in the `bullseye` chroot, so no message pops up on the
   Windows desktop through WSLg.

`tools/check-private.sh` looks for personal details in the tracked files (`--tracked`) and in the built payload.
Generic patterns live in the script (home folders with a user name, IPv4 address with port, archipelago.gg
ports other than the placeholders); in the payload they apply only to Droidipelago's own files, because
upstream files are full of their authors' example paths. Every built file, binaries included, is also searched
for the build folders' paths (`/apbuild/`, `/apchroot/`). Private strings (your user name, room ids, device
address, players' names) are never committed: one per line in `tools/private-patterns.txt` (git-ignored) or
the `PRIVATE_PATTERNS` repository secret for CI, searched in every file and reported by file and pattern
number only. A short string can turn up in upstream text (a first name in BizHawk's game database, say); a
line `!bizhawk/gamedb/` in the same file skips such paths. The `v0.1-test` payload passes all three checks.

What is not pinned, so a rebuild can still differ from an earlier one: the Debian 11 packages (Mono and the
libraries) come from the live bullseye archive; bullseye's support ended in 2026, so they no longer change, but
the build will need `archive.debian.org` once Debian moves bullseye there. The layer archives themselves are
reproducible (fixed file times and order), so the same files give the same layer ids; the programs built from
source may differ from one compiler run to the next (see Layered runtime and updates). The `build` image is pinned
by digest.

Mono is Debian 11's own 6.8.0.105. Until December 2026 the scripts said 6.12 from the Mono project's repository,
but apt rejected that repository's key and the setup fell back to Debian's package without saying so: every
build so far, `v0.1-test` included, shipped 6.8, and that is what was tested on handhelds.

### The steps one by one (WSL Ubuntu, x86-64)

Machine-specific values (the build folder if it is not `~/apbuild`, the handheld's adb address, and the patch
files and room used by the `tools/test-*.sh` scripts) live in `tools/local.env`, which git ignores. Copy
`tools/local.env.example` to start one. The build itself needs none of it when run with `sudo` by the user who
ran `01-download.sh`. `APBUILD`, `APCHROOT` (default `/opt/apchroot`) and `DIST` can also be set in the
environment.

```
bash build/01-download.sh                 # the pinned upstream files, checksums checked
bash build/02-stage.sh                    # unpack + pip install Archipelago requirements (constrained)
sudo bash build/04-chroot.sh              # Debian 11 chroot with Mono (library donor)
sudo bash build/04c-snes9x.sh             # snes9x-nwa, compiled from a pinned commit in that chroot
sudo bash build/05-runtime.sh             # the download: runtime layers + Droidipelago.zip
sudo bash tools/export-dist.sh            # copy it to dist/

# Test seeds and patching, for the manual tests:
bash build/03-seed.sh Test.yaml "Castlevania - Circle of the Moon (USA).gba"    # a solo seed from one yaml
bash build/03b-patch.sh ~/apbuild/seed/out/*.apcvcotm ~/apbuild/seed/base.gba   # a patched ROM, on the PC
bash build/03c-generate-room.sh <folder of yamls>                                # a multiworld to upload
```

Output: `~/apbuild/payload/Droidipelago.zip` (copy it to `dist/` with `tools/export-dist.sh`).

`03b-patch.sh` works for any game's patch file, core or community, and checks the base ROM's checksum first.
`03c-generate-room.sh <folder of yamls>` generates a multiworld for upload when the website cannot (community
games). Community games: put the `.apworld` in `~/apbuild/stage/archipelago/custom_worlds/` for generation and
patching. `SERVER=local` in a game's settings hosts the room on the handheld itself, from a `.archipelago`
multiworld put in `Droidipelago/patches` (for testing; a real room is on archipelago.gg or another computer).

## Moving to new upstream versions

`python3 tools/upstream-versions.py` compares every pin with the newest upstream release (it changes nothing).
On 3 Dec 2026 it found Archipelago 0.6.8, BizHawk 2.11.1, RetroArch 1.22.2, SNI v0.0.103, PopTracker 0.36.0,
ap-soeclient v0.6.0 and snes9x-nwa all current; only python-build-standalone had a newer build (20261201, the
same CPython 3.12.16), which is not worth a runtime change on its own. So "move to the current Archipelago
release" needed no move: 0.6.8 is still the newest (released 4 Oct 2026; nothing newer, not even a release
candidate). The procedure below was followed as far as it applies (steps 1, 2 and the checks of 7): the next
release is the first that needs the rest.

Archipelago (and the clients bundled with it):

1. In `build/01-download.sh` set `AP_VER` and the sha256 of the new source archive. Read the release notes for
   client, `BizHawkClient`/`_bizhawk`, `SNIClient`, `CommonClient`, `Utils`, `worlds/Files.py` and patch-format
   changes, and for the core-game list (`docs/COMPATIBILITY.md` lists the games tested).
2. Check the randomizers Archipelago installs on demand: `worlds/soe/requirements.txt` (pyevermizer: the wheel name
   and sha256 in `01-download.sh`) and `worlds/zillion/requirements.txt` (`ZILLIANDOMIZER_COMMIT`). A new core
   game with a `requirements.txt` of its own needs the same treatment, or its world does not load.
3. Python packages: stage once without `-c python-constraints.txt` (edit `02-stage.sh` locally), check that the
   client starts, then replace the lines in `python-constraints.txt` with `pip freeze` (minus pip and the kivymd
   line). Keep `setuptools<81` while any world imports `pkg_resources`.
4. `build/files/patch_ap.py` must still apply: every patch stops the build with "no longer matches; review the
   patch" when its target text changed. For each one, read whether upstream fixed the problem itself (then drop
   the patch) or moved the code (then re-anchor it). What they touch: (1) `worlds/_bizhawk/__init__.py`
   self-connection guard; (2) `CommonClient.py` slot name from `AP_SLOT`; (3) `Utils.py` no file choosers when
   `AP_HEADLESS`; (4) `worlds/_bizhawk/context.py` game-watcher reconnect; (5) the TLoZ, MMBN3, Adventure and OoT
   connectors and clients on 127.0.0.1; (6) `MMBN3Client.py` base-ROM check; (7) `AdventureClient.py` ready-made
   ROM; (8) `worlds/gl/GauntletLegendsClient.py` VERSION instead of GET_STATUS (keep this one, or its equivalent,
   whatever else changes: GET_STATUS crashes RetroArch); (9) `worlds/zillion/client.py` connects once the game is
   found.
5. The `deprecate()` trap: `Utils.deprecate()` raises instead of warning unless Python runs optimized. The
   official release is built with `optimize=1`; Droidipelago sets `PYTHONOPTIMIZE=1` in both `Droidipelago.sh` and
   `launch.sh`. Keep both: a new Archipelago that deprecates more of its API would otherwise break community
   worlds that still call it, and not on a developer PC that runs from source with `-O` forgotten. Test with an
   older community `.apworld` (ActRaiser's calls `Utils.get_options()`).
6. What else reads Archipelago from outside, and must be checked by hand:
   - `patch_any.py`: `AutoWorldRegister.world_types`, `settings.UserFilePath` defaults, `Patch.create_rom_file`,
     `worlds.Files.container_version` and the apworld manifest keys (`minimum_ap_version`,
     `maximum_ap_version`), `worlds.adventure.Rom.AdventureDeltaPatch`, `Utils.tuplize_version`.
   - Client entry points in `launch.sh`: `BizHawkClient.py`, `SNIClient.py`, `ZillionClient.py`,
     `Zelda1Client.py`, `MMBN3Client.py`, `AdventureClient.py`, `worlds.ladx.LinksAwakeningClient.launch`
     (`--no-magpie` stays off while it crashes the client), `worlds.gl.GauntletLegendsClient.launch` with
     `Utils.init_logging`.
   - Log lines the launcher and helpers match (a reworded message silently breaks them): `Connected`,
     `has joined`, `Connection refused by the server`, `no active multiworld server connection`,
     `Lost connection to the multiworld server`, `Failed to connect to the multiworld server`,
     `Connecting to Archipelago server at`, the `sent ... to ... (...)` / `found their ...` item lines, and
     `Lost connection to BizHawk` (`launch.sh`, `ap_status.py`, `ap_panel.py`).
   - The client restart behaviour: `launch.sh` runs every client under a restart loop and kills it explicitly
     at exit (a client left over grabs the next game's connector), reads input from a named pipe (a client that
     hits end-of-file busy-loops), and re-sends `/connect` after sleep or a refused connection. Check that a new
     client still exits when killed, still takes `/connect` on its input, and still reconnects by itself after a
     dropped connection; and that the Zillion client still disconnects and reconnects as its slot (patch 9).
   - `bridge/ra_bridge.py` answers `VERSION` with `SCRIPT_VERSION = 1`, the BizHawk connector protocol version
     `BizHawkClient` insists on; if `data/lua/connector_bizhawk_generic.lua` changes its version or requests, the
     bridge must follow.
   - `ap-soeclient` (Secret of Evermore) speaks the Archipelago network protocol itself: check that it still
     connects to a room generated by the new version, or move `soeclient.lock` to a newer release.
7. Build (`build.sh`), then the tests: the no-ROM cases (automatic), `tools/test-failures.sh`,
   `09-test-generic.sh` with one core game, `tools/test-snes9x.sh`, and on a handheld the core-game sweep: generate
   rooms with the new version and run every game in `COMPATIBILITY.md` through its three checks (patched,
   started and joined, an item received), updating the table. If that is too much for one pass, run one game per
   system and client route (BizHawk: a GBA, GB, NES and Atari 2600 game, TLoZ/MMBN3/LADX/Adventure for the
   per-patch clients; RetroArch with SNI; snes9x-nwa; the N64 bridge; Zillion and Gauntlet Legends clients;
   SoE's ap-soeclient) and list the rest as not retested.
8. Write in the release notes which Archipelago it bundles: a patch file or `.apworld` from a newer Archipelago
   is refused with a message that names both versions (no-ROM cases `patch-too-new` and `apworld-too-new`).

BizHawk: `BIZHAWK_VER` and sha256; `LastWrittenFrom` is taken from the new version by itself; check that
`apmenu.lua` and the connector scripts still load, the Mono version still runs it (Debian 11's 6.8), and that the
config keys `launch.sh` writes (`PreferredCores`, `HotkeyBindings`, `SkipSuperuserPrivsCheck`) still exist.
Then every BizHawk system in `COMPATIBILITY.md`. RetroArch: `RA_VER` and sha256; the network commands the bridge
and `ap_status.py` use (`READ_CORE_MEMORY`/`READ_CORE_RAM`, `WRITE_CORE_MEMORY`/`WRITE_CORE_RAM`, `VERSION`, `SHOW_MSG`), and whether GET_STATUS still
crashes it. Cores: `build/cores.lock` says how (`UPDATE_CORES=1`); test the games that use the core, attach the new
pinned zips to the release and change its `# pinned zips:` line. SNI, PopTracker, snes9x-nwa, ap-soeclient:
their lock or pin and the games that use them (`tools/test-snes9x.sh` for snes9x-nwa, a tracker pack with
`tools/test-tracker.sh` for PopTracker). Any change of a bundled part also means `mknotices.py` and the licence
texts (AGENTS.md, Licences).

A version move changes the `python` layer (and others for other parts), so its release's small update carries
that layer: about 81 MB for Archipelago, 132 MB for BizHawk.

## Driving a device over adb

`tools/dd.sh` wraps adb and DroidDeck's `droiddeckctl` (from a clone of the DroidDeck repo): start/stop the
app, read logs, list windows, take screenshots, measure frame rate. Reading files or running commands inside
the session needs DroidDeck's Setup > Developer > Debugging tools toggle, which is off by default.

## What was tested

On PC, in a Debian 11 x86-64 chroot with nothing preinstalled, run as root the way DroidDeck starts a script:
first-run unpack, launch, client join, server-sent item, second game reusing the runtime, no processes left
behind after exit.

On the AYN Thor: the same, plus 59 fps on screen, controller and sound (confirmed by hand), game full screen,
logs mirrored to internal storage. GBA (Yu-Gi-Oh! 2006, The Minish Cap as a community world), SNES (Super
Metroid) and PlayStation (Metal Gear Solid, through the bridge) joined a real archipelago.gg room.

On an Odin 2 Portal: a from-scratch install and Add > Script, then ActRaiser (SNES, community world) patched,
joined a room, sent its backlog of checks and new ones, and kept SNI and the room connection across the
handheld sleeping.

## Core games on a handheld

On 2 Dec 2026 every game on Archipelago 0.6.8's core list that runs on a system Droidipelago supports was given
the same three checks on the AYN Thor, in five multiworld rooms on archipelago.gg (2 to 9 games each, default
options; Final Fantasy with the options made on its website): the launcher patches the ROM from the room's patch
file, the game starts and its client joins the room, and an item arrives that another slot sends (a script
connected as a slot nobody was playing and reported one of that slot's checks holding an item for the game).
fps is what `ctl pacing` reported while the game ran. The results, game by game, are in
[COMPATIBILITY.md](COMPATIBILITY.md); this section keeps what had to change for them and what is left.

Fixes made for this sweep, all in `launch.sh`, `patch_any.py` and `patch_ap.py`:

- **Games with their own client.** The launcher picks the client by the patch file's type: `.aptloz` runs the
  Zelda 1 Client, `.apbn3` the MMBN3 Client, `.apadvn` the Adventure Client and `.apladx` the Links Awakening DX
  client, each with its own connector script in BizHawk instead of BizHawk Client's. The LADX client's
  `--no-magpie` switch is not used: in 0.6.8 it crashes the client's game loop at start.
- **IPv4 for own connectors.** Their Lua scripts bind `localhost`, which on DroidDeck is `::1`, and their clients
  connect to `localhost`; the first refused attempt raised an error the clients' retry loops do not catch, so the
  client never reached the emulator (TLoZ also ran at 5-7 fps while its script waited). `patch_ap.py` (5) makes
  both sides use `127.0.0.1`.
- **MMBN3** looked for its base ROM in `host.yaml` at start and restarted forever without it: `patch_ap.py` (6).
- **SMZ3** needs two base ROMs; `patch_any.py` now finds both in `roms/`.
- **Zillion and Gauntlet Legends** have their own clients that use RetroArch's network commands directly, so
  the launcher runs them in RetroArch (Genesis Plus GX for Master System, Mupen64Plus-Next for N64) with their
  own client and no bridge, and starts the client only once RetroArch has loaded the game. Zillion's
  randomizer finds the base ROM by its usual file name (`Zillion (UE) [!].sms`), so `patch_any.py` writes it
  under that name. Zillion's client, given the room address, started connecting at once and then, on finding
  the game, waited for that first connection to end, which never happened while it was still being set up:
  it now connects only once it has found the game (`patch_ap.py` (9)). Gauntlet Legends' client asks RetroArch
  for `GET_STATUS`, which crashes RetroArch 1.22.2; it asks for `VERSION` instead (`patch_ap.py` (8)). It also
  asks for its slot name, which the launcher reads from the patch file, and wants Mupen64Plus-Next's
  CountPerOp at 1, which the launcher sets as a game-specific core option for that ROM only.
- **Secret of Evermore** has no client in Archipelago. Its own, ap-soeclient (MIT), is published as a web page
  and Windows builds; its source also builds as a console program for Linux, which `04d-soeclient.sh` builds
  from a pinned commit (OpenSSL, zlib and the C++ runtime linked in, so it needs only the C library). It talks
  to SNI like SNIClient and takes the room address as a `/connect` line on its input, so the launcher runs it
  in SNIClient's place for `.apsoe` patches and writes that line (and the room password, when it asks). It
  reads the seed and slot from the patched ROM. Its output is made line-buffered with coreutils' `stdbuf`
  library (shipped with snes9x-nwa); otherwise its log only filled in large blocks. Its id file and the
  certificate list it reads (the bundled Python's) are in the game's data folder. While testing, a copy of
  the client left in the shared folder's `logs` made DroidDeck run the whole script under translation, so
  SNI's x86 build was used and crashed; that is the "no programs in the Droidipelago folder" rule again.
- **Adventure**: Archipelago has no patch handler for `.apadvn` (its client builds the ROM), so `patch_any.py`
  builds it the same way. BizHawk's default Atari 2600 core, Stella, is waterboxed and crashes, so the launcher
  makes Atari2600Hawk the preferred core. The Adventure Client reads that ready ROM instead of asking for the
  base ROM in a file chooser, and no longer looks up a `death_link` setting that dropped the connection
  (`patch_ap.py` (7)). The room page does not offer `.apadvn` files ("Game download not supported"); take the
  player's file from the room host's generated zip. That file has no server address, so put `SERVER=` in the
  game's `.conf`.

That is 26 of the 27 core games on systems Droidipelago supports. (The Wind Waker is a core game too, on
GameCube: it goes through the Dolphin app, docs/NATIVE-EMULATORS.md, and has not been played that way yet.) The one left:

**Ocarina of Time (N64), on hold.** Castlevania 64 works through the bridge because its Archipelago logic is
Python, in BizHawk Client's `worlds/cv64` client; BizHawk's side is a thin Lua connector that only reads and
writes memory on request, and the bridge stands in for it with RetroArch's memory commands. Ocarina of Time is
built the other way round. Its logic is `connector_oot.lua` (about 1,900 lines, run inside BizHawk every
frame): it scans the game's chest, collectible and event flags scene by scene to find checked locations,
writes received items into the game's incoming-item slot and keeps their count, and handles death link,
player names and the end of the game. `OoTClient.py` (about 350 lines) mostly relays JSON summaries to and from
that script over a protocol of its own, never raw memory requests, so the bridge has nothing to answer, and
the script cannot run where it was written for: BizHawk's N64 core is waterboxed. Its `.apz5` patch is also
applied by OoT's client code rather than Archipelago's patch handler, so `patch_any.py` would need a case of its
own, as for Adventure. (The Expansion Pak the game needs is on by default in Mupen64Plus-Next.)

Two ways in were weighed and left for later:

1. Run `connector_oot.lua` unchanged in the bridge, in an embedded Lua interpreter (lupa, say; not checked
   for the payload), with stand-ins for the BizHawk calls it uses: memory reads and writes become RetroArch
   network commands, frame advance a timer. Upstream's logic stays as it is. The risk is speed: the script
   makes many small reads per pass, each a round trip to RetroArch, so it may need batching or a slower pace.
   A first test would be on a PC: the script through the stand-ins against RetroArch, checking that location
   checks and item delivery work.
2. Port the script to Python in the bridge: no Lua runtime, but about 1,900 lines to keep in step with
   every upstream change. Not recommended.

## Which systems can work on a handheld

BizHawk runs many of its cores inside "waterbox", a sandbox that maps memory at a fixed address near 3.8 TB.
Android kernels on these handhelds give a process only 512 GB of address space (39-bit), so every waterbox
core aborts at load (`wbx_create_host`, error 12). Confirmed on the AYN Thor with the SNES core.

| System | In BizHawk on Android | Status |
|---|---|---|
| GBA (mGBA), Game Boy / Color (Gambatte), NES (NesHawk) | works | run on the Thor, 57-60 fps ([COMPATIBILITY.md](COMPATIBILITY.md)) |
| Atari 2600 | works with Atari2600Hawk; the default core, Stella, is waterboxed | the launcher selects Atari2600Hawk; Adventure run on the Thor, 59.9 fps |
| Master System | Zillion runs in RetroArch (Genesis Plus GX) with its own client, 60 fps on the Thor | BizHawk's Master System core not run |
| Game Gear, Lynx, WonderSwan | should work (cores are not waterboxed) | not run yet |
| SNES (BSNES, Snes9x, Faust) | cannot work | **handled by RetroArch instead; run on the Thor** |
| PS1 (Nymashock) | cannot work | **handled by RetroArch (PCSX-ReARMed) plus the bridge; Metal Gear Solid joined a room on the Thor** |
| N64 (Ares) | cannot work | **handled by RetroArch (Mupen64Plus-Next) plus the bridge; Castlevania 64 joined a room on the Thor, one item each way, 55-60 fps** |
| Genesis, Nintendo DS | cannot work | wired to RetroArch plus the bridge (Genesis Plus GX, melonDS DS); memory access checked on PC only, no multiworld run, nothing run on the Thor |
| Saturn | cannot work | no path yet |
| PSP | cannot work here (core needs a newer C library than Debian 11) | no path yet |

BizHawk's Linux build has no non-waterbox PS1 or N64 core (the files in `dll/` are `shock.wbx` and
`ares64_*.wbx` only), so those are blocked too.

### SNES

RetroArch (x86-64 AppImage contents, under translation) with the bsnes-mercury core, which is the core
Archipelago's SNES games require. SNI's x86 builds crash under DroidDeck's translation (it is a Go program), so
the ARM build is used and started natively by `Droidipelago.sh`; everything else still runs under translation.
59 fps on the Thor.

Kirby's Dream Land 3 (`.apkdl3`) and Yoshi's Island (`.apyi`) are ruled out for RetroArch by their setup
guides, so they run in **snes9x-nwa** instead: Snes9x with an "emulator network access" (NWA) server, from
[Skarsnik/snes9x-emunwa](https://github.com/Skarsnik/snes9x-emunwa), tag `1.63-sa1`. Only Windows builds are
published, so `build/04c-snes9x.sh` compiles its GTK frontend from that pinned commit in the Debian 11 donor
chroot (x86-64, run under translation like RetroArch; a native ARM build would need its own ARM library tree
and could not be tested on PC). `05-runtime.sh` packs it into `snes9x/` in the payload with GTK 3 and the other
libraries it needs (about 35 MB unpacked). Its NWA server listens on port 48879 (0xBEEF), the first port SNI
tries; SNI also tries the next nine, which Snes9x moves to while a game that has just closed still holds the
port. `launch-snes9x.sh` starts it; `s9x_config.py` writes its settings. Any other SNES game can be moved to it
with `SNES_EMULATOR=snes9x` in `settings.conf` or the game's `.conf` (off by default; `SNES_EMULATOR=retroarch`
forces RetroArch, with a warning in the log for the two games above).

What the launcher does for it:

- GTK aborts at start when it cannot load its built-in "image missing" PNG. That needs the PNG pixbuf loader
  (with a loader list whose path the launcher rewrites at start) and the shared MIME database
  (`snes9x/share/mime/mime.cache`), which a bare Debian has neither of. GTK's settings schemas go along too.
- GTK and SDL link the Wayland client libraries even when running on X11, so those are bundled; of X11 only
  libX11 and libxcb are left to the system.
- Snes9x's output is buffered, so its log would only fill in when it exits. coreutils' stdbuf helper
  (`runtime/lib/libstdbuf.so`) is preloaded to make it line-buffered; SNI's start is gated on the
  "NetworkAccess started on port N" line (nothing connects to the emulator while it loads), and the log shows
  the controller Snes9x opened ("Joystick 1, ...").
- Snes9x does its whole shutdown inside its SIGTERM handler, which is not signal-safe and hung in about one
  run in four on PC. Quitting from its menu uses the normal path; anything that stops it by signal follows
  up with SIGKILL after ten seconds.
- Controller: Snes9x's GTK version reads raw SDL joystick numbers, which differ between controllers.
  `s9x_config.py` looks the controller up in SDL's own database (through the SDL library Snes9x uses) and
  writes the buttons in SNES positions, the D-pad and the left stick (Snes9x's "Joypad 5" is a second set of
  bindings for player 1), L3 to pause and R3 to toggle full screen. The settings file's keys are Snes9x's
  own binding names (`Up`, `A`, `GTK_pause`: `b_links` in `gtk_control.cpp`), not its dialog's widget names
  (`b_up`), which it silently ignores. A controller SDL does not know gets the usual Linux Xbox-controller
  layout. Buttons are only written while the settings file has none, so remaps made in Snes9x's menus stay;
  `S9X_REMAP=1` in the game's `.conf` writes them again.
- Snes9x's settings file came back damaged on the Thor after play (2 Dec): sections split into dozens of
  fragments, and in Kirby's file the "Joypad 5" block gone, its stick lines inside "Joypad 0" (the D-pad lost
  Up and Right to the stick, Y/X/Start/Select read as Unset), a stray "et" in its place; in Yoshi's, the
  stick's Up and Right Unset. Snes9x's writer orders entries by line number with a comparison that is not a
  strict order for ties, a likely cause; not confirmed. `s9x_config.py` now writes the file back with one
  block per section (the last value of a key wins, as when Snes9x reads it) and writes the buttons again
  whenever the D-pad and stick are not all four directions each on different axes.
- Menu bar: Esc behaviour is "leave full screen" (`DefaultESCKeyBehavior = 1`), so leaving full screen (R3)
  always shows the menu bar (File: Save State, Load State, Quit). In Snes9x's "Esc toggles the menu bar" mode,
  going full screen with a game running hides the bar and leaving full screen does not bring it back.
- Battery saves are written every 10 seconds (`SaveSRAMEveryNSeconds`), as DroidDeck can end the session at
  any time. Sound goes through PulseAudio; `SNES9X_AUDIO=alsa` or `=sdl` in the game's `.conf` changes that.

Tested on PC (1 Dec 2026, `tools/test-snes9x.sh`): in the clean chroot, a solo seed with one Kirby's Dream
Land 3 and one Yoshi's Island slot, served on the PC. Both patched from the player's ROM, started in
snes9x-nwa, reported `state:running` with the patched game over NWA, and both clients joined the room through
SNI.

Tested on the AYN Thor (1-2 Dec 2026), a real archipelago.gg room with one Kirby's Dream Land 3 and one Yoshi's
Island slot: both patched from the player's ROM (Yoshi's Island US 1.0), started full screen in snes9x-nwa, the
native SNI attached to `emunwa://127.0.0.1:48879` within seconds and the clients joined the room. 59.5-59.9
fps on screen in both, including Yoshi's Island levels (Super FX), with Snes9x's main thread at about a fifth
of one core. Controller (D-pad, buttons, Start), L3 pause, R3 menu bar, save and load state from the File menu
(touch or keys), Quit (Snes9x exits normally and the session ends), and its settings kept on quit. Sleep for
about two minutes with KDL3 running: Snes9x survived, the launcher woke the room and the client rejoined, and
the controller still worked. Not checked: an item sent or received in either game.

### The other blocked systems

Their Archipelago games use the BizHawk client, so RetroArch alone is not enough: something has to speak
BizHawk's connector protocol and translate it to RetroArch's memory commands. That translator is
`bridge/ra_bridge.py` (see `bridge/README.md` for the protocol mapping, the per-system memory tables in
`systems.py`, and what is not solved). `launch.sh` picks a core from the ROM's extension (`BRIDGE_CORE`),
keeps `CLIENT=bizhawk`, sets `EMU=retroarch`, and `launch-retroarch.sh` starts the bridge next to RetroArch.

Run on the Thor (27 Nov 2026): Metal Gear Solid (community world `mgsalad`, an unpatched disc image) in
PCSX-ReARMed reached its title screen, the R3 menu opened, the client found the "BizHawk" bridge, ran the
game's handler and joined the room. RetroArch used about a quarter of one CPU core. It then lost the client
about a minute in; that is explained and fixed (`bridge/README.md`, "When RetroArch is slow or a reply goes
missing"), and 20 minutes of MGS on the Thor ran with no drop afterwards (2 Dec 2026), 59.9 fps on screen.

Run on the Thor (2 Dec 2026): Castlevania 64 (core world, US 1.0 ROM; the launcher patched it from the room's
`.apcv64`) in Mupen64Plus-Next: joined the room, a new game started with the handheld's controls, and an item
another slot sent (Roast beef) reached the game's inventory through the bridge, and an item picked up in the
game (Roast chicken, Forest of Silence) went out to the room as a check. 55-60 fps on screen.

Games without a patch file get a "game file" instead: a `.txt` in `Droidipelago/patches` with `SLOT=`,
`SERVER=`, `ROM=` and optionally `ROOM=`. The newest of all patch files and game files is what starts.
"Newest" is by arrival, not file time (`arrival_order` in `launch.sh`, `Arrival.java` in the companion, tested by
`tools/test-arrival.sh` and the companion's unit tests): `patches/.arrived` lists the names a start has seen, oldest
first, and a file not in it is newer than all of them (among themselves, by file time; with no record that is the
old order). The companion appends a file it adds. A copy that keeps its original date (`adb push`) therefore
still starts. At each start a "Starting <game> as <slot>" screen names the file, its folder and why it was
picked, for six seconds in the background (`show_start`; `START_SCREEN=0` turns it off), and the log has the
same line.

## Not tested

- A long session with items moving both ways between several players. Checks have been sent from an SNES game;
  through the bridge, one item each way (Castlevania 64 on the Thor); nothing yet in MGS, Genesis or DS.
- Genesis and DS on a handheld at all, and Master System and Game Gear (cores that should load in BizHawk).
- The core games listed as not working in [COMPATIBILITY.md](COMPATIBILITY.md).
- Handhelds other than the two above, and Android 14 or newer.
- Waking a room that archipelago.gg had really paused, end to end.
- The very first launch on the Thor hung for 14 minutes before BizHawk's input setup. The launcher now restarts
  BizHawk if the connector has not loaded within 45 seconds (`START_TIMEOUT=`); the restart has been seen to
  recover a stall once.

## Things the launcher works around

- BizHawk shows a blocking warning when run as root (DroidDeck's Linux side is root): `SkipSuperuserPrivsCheck`.
- A hand-written BizHawk config needs `LastWrittenFrom`, or BizHawk shows a blocking "mismatched version" dialog.
- DroidDeck's game mode shows BizHawk's Lua Console instead of the game: `hidewin.py` withdraws that window.
- Mono finds its helper libraries relative to its own prefix, so they sit in `runtime/mono/lib`.
- The Archipelago client busy-loops if its input hits end-of-file, so it reads from a named pipe.
- The client can TCP-connect to itself while waiting for BizHawk (ports 43055-43059 are in the ephemeral
  range) and then stops working: `patch_ap.py` makes it reject that.
- A game's own watcher that lets "Connection closed" escape (MGS `mgsalad` does) ends the BizHawk client's
  watcher for good, so after any drop the client never talks to the emulator again: `patch_ap.py` (patch 4)
  catches it and the client reconnects.
- The client runs under a restart loop and must be killed explicitly at exit, or it lingers and grabs the
  next game's connector.
- The solo server writes its save next to the multiworld file, so it runs from a copy in the data folder.
- Under x86 translation, `mkdir -p` silently does nothing on Android shared storage; plain `mkdir` works.
- DroidDeck kills the session outright on exit, so logs are mirrored to shared storage every 10 seconds.
- An idle Thor sleeps after a minute and drops wireless adb; keep a session running or send wake events
  during long transfers.
- RetroArch 1.22.2 crashes if sent the `GET_STATUS` network command (on PC too). Nothing in the pipeline sends
  it; do not use it when probing.
- RetroArch (its network command port, UDP 55355) and snes9x-nwa (its network-access server, TCP 48879 and up,
  IPv6 with IPv4) listen on every network and have no setting for the address, and DroidDeck's session shares
  Android's network, so on a handheld anyone on the same Wi-Fi could send the game memory writes or `QUIT` (seen
  on PC: RetroArch answered `VERSION` on the machine's network address). `build/loopback.c`, built by
  `05-runtime.sh` into the launcher layer (`preload/droidipelago-loopback.so`), is preloaded into those two only
  (`LOOPBACK` in `launch.sh`, ports in `DROIDIPELAGO_LOOPBACK_PORTS`): a bind to the any-address on one of their
  ports becomes a bind to 127.0.0.1 (`::ffff:127.0.0.1` for IPv6, so SNI's IPv4 connections still arrive). The
  launcher logs where each port ended up (`port_where`, from `/proc/net`, which Android may not let it read).
  No-ROM case `emulator-ports-loopback` checks both (snes9x-nwa's bind made the way its source makes it: Snes9x
  does not reach its server in the test system). Everything else Droidipelago opens binds 127.0.0.1 itself:
  SNI, MultiServer, the companion page and the bridge. The RetroArch app (`RETROARCH=android`) cannot be
  covered; the player guide says so. Room passwords stay on the client's and PopTracker's command lines: in a
  DroidDeck session every process runs as the same user, which can read the others' environment and files as
  well, so moving them would hide nothing.
- RetroArch can crash if SNI probes it while it is still loading the game (seen on cold starts on the Thor), so
  SNI is held back until RetroArch's command port is up, and RetroArch is restarted if it dies in its first minute.
- Archipelago opens a "locate this file" chooser whenever a path setting's default is missing (SNI, any game's
  ROM), including at exit when it saves settings. The bundled client has choosers disabled (`AP_HEADLESS`), and
  `patch_any.py` exits without running exit hooks.
- archipelago.gg pauses a room after two hours without activity; the client gives up after a refused
  connection. Opening the room's web page wakes the room, so the launcher does that itself (`wake_room.py`):
  a patch file downloaded from a room page is named `P<n>_<player>_<room id>.<ext>`, which with the server's
  host name gives `https://<host>/room/<room id>` (`ROOM=` in `settings.conf` overrides it). The page is
  requested once at start and again whenever a connection is refused, then `/connect` is re-sent; if the page
  shows a different port, that one is used.
- DroidDeck's "Background behavior" (Auto / Manual / Never, per session mode; a Desktop-tab script such as the
  Droidipelago tile runs in DroidDeck's `run` mode, which reads the Steam mode's value, `suspendPolicy.steam`, so
  the Desktop tab's own setting does not apply: [DROIDDECK-LINKS.md](DROIDDECK-LINKS.md)) stops every process of the
  session with SIGSTOP while its surface is hidden: screen off, or the player switched away. It is not an idle
  timer. The room server pings every 20 s and drops the silent client after about 40 s. The Archipelago client
  itself sends no pings (`ping_interval=None`), so if the close never reached the handheld it would sit on a
  dead connection. The launcher's watcher loop notices that far more wall-clock time passed than it waited,
  gives the client one round to reconnect by itself, and otherwise re-sends `/connect`.
- A script DroidDeck starts under translation cannot start ARM programs. `Droidipelago.sh` therefore runs natively (the
  folder holds an ARM and an x86 busybox, which makes DroidDeck's "auto" mode choose native), starts the ARM SNI,
  then runs `launch.sh` under `droiddeck-fex run --mode on` with `DD_BINFMT` unset.
- `droiddeck-fex` turns FEX's own logging on (`FEX_SILENTLOG=0`, to stderr) unless it is already set, so every
  translated program wrote "D Hiding directory entry for /proc FD" and "E Failed to remap /proc/pid/cmdline"
  lines into its log: 34308 of the 34313 lines of one Minish Cap `launcher.log` on the Thor. `Droidipelago.sh` sets
  `FEX_SILENTLOG=1`, which removes them and nothing else; `FEX_LOG=1` in `settings.conf` keeps them, for
  looking into a crash under translation.
- `Droidipelago.sh` sets `FEX_SMCHOTPAGEFAULTS=0` (kept if already set). DroidDeck's FEX build of 5 Dec 2026
  (fex-2612-r19, from its patch `0021-anticheat-ptrace-seccomp-and-proc-emulation`) added the FEX option
  `SMCHotPageFaults`, default 32: once a code page has taken that many self-modifying-code write faults, FEX
  stops write-protecting it and checks every instruction it translates from it instead. Mono's JIT rewrites its
  code pages constantly, so BizHawk's managed cores slowed down, by a different amount each start. Mega Man 2
  (NesHawk) on an Odin 2 Portal, BizHawk's own frame counter, median over 60 s:

  | FEX | fps |
  |---|---|
  | FEX-2611.1 with DroidDeck's 26 Nov recipe | 60.0, 60.0 |
  | FEX-2612, DroidDeck's installed build | 50.1, 20.1 |
  | FEX-2612 built from DroidDeck's 5 Dec recipe | 23.5, 43.1 |
  | the same without patches 0020-0029 | 60.0 |
  | DroidDeck's installed build, `FEX_SMCHOTPAGEFAULTS=0` | 60.0, 60.0 |
  | DroidDeck's installed build, through this launcher (sets it to 0) | 60.1, 60.1 |

  0 turns the demotion off, which is how FEX behaved before that patch and what every emulator here was tested
  with. RetroArch's native cores and mGBA in BizHawk ran at full speed either way.
- BizHawk's default Atari 2600 core, Stella, is a waterbox core: the launcher sets Atari2600Hawk as the
  preferred A26 core in BizHawk's config on every start.
- Connector scripts that bind `localhost` get `::1` on DroidDeck; `patch_ap.py` (5) makes the games with their own
  connector and client use `127.0.0.1` on both sides.
- BizHawk sometimes stalls at startup under translation, before its input setup, using no CPU. Seen twice on the
  Thor (the very first launch, and once on 27 Nov). The launcher restarts it if the connector script has not
  loaded within 45 seconds (`START_TIMEOUT=`), up to five tries (`START_ATTEMPTS=`); the restart has been seen
  to recover it. The last try gets five minutes (`START_LAST_TIMEOUT=`) and then stops with a message, rather
  than leaving a black screen.

## Controls and menus on the handheld

| | SNES games (RetroArch) | Other games (BizHawk) | KDL3, Yoshi's Island (snes9x-nwa) |
|---|---|---|---|
| Open the menu | click the right stick (R3) | click the right stick (R3) | click the right stick (R3): leaves full screen and shows the menu bar |
| Use the menu | controller | controller: D-pad or left stick, A chooses, B goes back | touch screen (File: Save State, Load State, Quit); R3 again returns to full screen |
| Pause and unpause | from the menu | click the left stick (L3) | click the left stick (L3) |

For BizHawk games the menu is the launcher's own (`apmenu.lua`), drawn over the paused game by a Lua script
that BizHawk loads next to the Archipelago connector (both listed in a `.luases` session file). It offers
Resume, Save state, Load state, Reset game and Quit game, and shows whether the room connection is up plus
the latest item event. Reset, Load and Quit ask for a second press. Tested on the Thor: opens and closes
repeatedly, saves a state, confirmation and cancel work.

While the menu is open (or the game is paused with L3) the Archipelago client loses its link to BizHawk,
because the connector only runs while frames advance. It reconnects by itself when the game resumes.

BizHawk's own menu bar is not on a controller button any more. On the handheld its menus open only once per
launch (after the first dropdown closes, none opens again until a restart; cause not found, and not input
focus, the active-window hint, paused state or full-screen mode) and they need a pointer. To reach it anyway,
for example for Config > Controllers, set `BIZ_MENU_KEYS="X1 RightTrigger"` in the game's `.conf` file; the bar
is visible because the launcher starts BizHawk with `ENABLE_GAMESCOPE_WSI=0`. BizHawk cannot bind two
controller buttons pressed together, which is why its shortcuts are single buttons.

## Second screen (dual-screen handhelds)

The full comparison of routes, the QudLink example and the handheld test plan are in
[SECOND-SCREEN.md](SECOND-SCREEN.md). In short:

DroidDeck's bottom screen has these modes: DroidDeck menu, keyboard + trackpad, Terminal, Deck controls, custom
controls, dashboard, Guides, Mirror, Steam Quick Access, game art (Steam only), and Desktop (KDE Plasma in a
second guest beside the game, with its own compositor and Firefox). There is no way for another project to add
a panel, and no documented way for our launcher to open a window on the bottom screen.

- **Works now:** in Terminal mode, type `ap`. It opens a console for the running game's Archipelago client:
  it shows items, hints and chat, and sends what you type (`!hint <item>`, `!status`, chat). The command is
  installed at each game start as `/usr/local/bin/ap`. Tested on the AYN Thor's bottom screen during a game.
- **Tested on the AYN Thor, not yet in a release:** `ap_panel.py`, started by `launch.sh`, serves a page with
  the same messages, the room status, a link to the room's trackers and a box for hints and chat on
  `http://127.0.0.1:38290/`, with a full-screen button. DroidDeck's Linux runtime shares Android's loopback,
  so an Android app on the handheld can open it. The intended way is the Droidipelago Companion app
  (`companion/`, built by `tools/build-companion.sh`, shipped as a separate release asset), which leaves the
  controller with the game except while the player types. Firefox in DroidDeck's bottom-screen Desktop
  mode also works, but beside a game it ran the Thor out of memory and Android killed DroidDeck, so
  Droidipelago does not set it up; Chrome works too but takes the controller after each touch.
  DroidDeck's own panel covers any Android app on the bottom screen until it is closed with X. Details and
  figures in SECOND-SCREEN.md. `AP_PANEL=0` in `settings.conf` turns the page off.
- **Not possible without changing the emulators:** moving the emulator's own menu to the bottom screen. In both
  BizHawk and RetroArch the menu is drawn inside the game window.
- DroidDeck keeps the session open (a black screen) until every process started from the game folder has gone.
  Background loops therefore wait in one-second steps and are killed with their children; a loop left in a
  ten-second sleep delayed the return to DroidDeck by that long.
- BizHawk aborts at the very end of its shutdown on the handheld (exit code 134), after it has written the
  save file and its settings. Nothing is lost; the code is only visible in the launcher log.
