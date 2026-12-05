# Companion app: making setup and updates easier

Design notes for five changes to the Droidipelago Companion app (`companion/`), each with a verdict, and what was
built on the `companion-ux` branch. The app's existing design is in [SECOND-SCREEN.md](SECOND-SCREEN.md) and
`companion/README.md`.

Guiding rules, unchanged: the app needs no storage permission (it reaches folders through Android's folder picker,
one persisted grant per folder), it sends nothing about the player anywhere, and anything that uses the internet
happens only when the player presses a button.

## The tool underneath: reading Droidipelago.zip in pieces

Ideas 1 and 2 both need to put a release's `Droidipelago` folder on the handheld. The release zip is about 260 MB,
but almost all of it is five or six layer archives (`runtime/<layer>-<id>.tar.gz`, `build/layers.py`); the rest is
about 140 small text files. A layer archive's name carries the start of its own sha256, so a file that is already in
the folder under that name and at that size is that layer.

GitHub's release downloads answer HTTP range requests (checked: `206 Partial Content`, `Accept-Ranges: bytes`;
the file store refuses the "last n bytes" form, `bytes=-n`, with 501, so the app asks for one byte first to learn
the size). `RemoteZip.java` therefore reads the zip's index from its end and then fetches only the files it wants,
one request each, checking each file's CRC from the index, and each layer archive's sha256 against its name.
`Release.plan` decides what to fetch:

- a layer archive (or any file of 1 MB or more) is fetched only if the folder lacks it at its full size;
- the small files are always written (they are what "unzip over it" would replace);
- the layer archives come first and `runtime/layers.txt`, `runtime/release.txt` and `Droidipelago.sh` last.
  `Droidipelago.sh` treats `layers.txt` as the list of what to unpack, so a folder whose update stopped half way
  still names only archives it has: it keeps working as the old version.
- such a file is written as `<name>.part` and renamed once whole and checked, so a half-written archive never
  carries a real layer's name. The layer archives are stored uncompressed in the zip, so a `.part` left by a
  download that stopped is carried on from its last byte: the app reads it back for the CRC and sha256, then
  fetches only the rest. A part that turns out damaged is deleted, and the next try starts that file again.
  Leftover `.part` files are removed when a download finishes (`Droidipelago.sh` removes only old `.tar.gz`
  archives).

This gives an update that costs only what changed, resuming (press the button again: finished archives are
skipped, a half-finished one carries on), and the same code for a first download. It does not need the
`Droidipelago-update-from-<version>.zip` asset at all, and works whatever version the folder has, including one
that is several releases behind. Obsolete layer archives are left for `Droidipelago.sh`, which already removes
archives that `layers.txt` no longer names.

The pure-Java parts (`RemoteZip`, `Release`, `RomMatch`, `Net`) have unit tests that run on a PC:
`bash tools/test-companion.sh` (add `--net` to also read the v0.4-test release's zip from GitHub in pieces and
check its launcher layer's checksum).

## 1. Update check: built

**Verdict: worth it, and safe to keep opt-in.** Settings has a "New versions" section with one button, "Check for
new versions". Nothing is checked until it is pressed. The check sends three plain HTTPS requests to GitHub with
a fixed User-Agent (`Droidipelago-Companion`) and no identifier: the release list
(`/repos/thraeg/droidipelago/releases`, not `/latest`, because every release is a pre-release), the newest
`layers.txt`, and the newest `DroidipelagoCompanion.apk` (about 75 KB). Download addresses are accepted only from
the project's own release pages.

- **The app.** The APK carries no version in its name, so the app downloads it into its own cache and reads its
  `versionCode` with `PackageManager.getPackageArchiveInfo`. If it is newer, "Update the app" hands it to
  Android's `PackageInstaller` (a session, so no file provider is needed). That needs the
  `REQUEST_INSTALL_PACKAGES` permission in the manifest; Android still makes the player allow "install unknown
  apps" for this app once (the button opens that setting) and confirm every update. A release signed with another
  key is refused by Android, and the app says so. A test build (`.debug`, debug key) is a different package from the
  released app, so it only reports the released version and never offers to install it.
- **The folder.** It compares the folder's `runtime/layers.txt` with the release's `layers.txt`, rather than
  `runtime/release.txt`: the layer ids say exactly what has to be fetched, and work for folders from before
  `release.txt` existed. It shows the size of the changed layers, and "Update the Droidipelago folder" fetches
  them as above. It refuses while a game is running (the launcher is reading that folder).
- Not built: a check when the app opens. `UPDATE_CHECK=1` could switch that on later (the launcher's own check,
  `check_update.py`, already uses it), but a button is enough for now and is clearly opt-in.

## 2. "I don't have one yet": built

**Verdict: worth it.** The first screen ("Choose your Droidipelago folder") now also offers "Download
Droidipelago". The player picks a place in Android's folder picker, and the app sets up the folder there with the
download above, then tells them the two steps left: add `Droidipelago.sh` as a Script tile in DroidDeck (README
step 6), and add a patch file.

The points that needed checking:

- **SAF write speed.** Not a problem: the zip has about 140 files, and the 250 MB is in five or six archives,
  written as plain streams.
- **Where.** Android 11 and later do not let an app be given the top of internal storage or the Download folder
  itself, so the text asks the player to make a folder named `Droidipelago` with the picker's own "new folder"
  button and choose it. If they pick another folder instead, the app makes `Droidipelago` inside it, and keeps a
  grant for the picked folder with the `Droidipelago` folder's id (`Folder` now has an optional document inside its
  tree). Picking an existing Droidipelago folder fetches only what it lacks.
- **Free space.** Checked before starting (from the storage provider, or `StatFs` on the volume); the text also
  says the first start needs about 600 MB more on internal storage, where `Droidipelago.sh` unpacks the runtime.
- **Resuming.** As above: press the button again. The download runs in a thread while the app stays open (the
  screen is kept on); it is not a foreground service, so if Android stops the app, the player carries on later.
  A foreground service would need a notification and, on Android 14, a declared service type; not worth it while
  resuming is this cheap.
- **Executable bit and line endings.** Not needed: shared storage has no executable bits at all, and players already
  unzip with the Files app; DroidDeck runs the script through `bash`. The bytes are written as they are in the zip,
  which `check-zip.py` already holds to LF.

## 3. Finding the ROM in the player's own ROM folder: built

**Verdict: worth it, and simpler than expected.** Every patch file made by an `APProcedurePatch` world (that is,
almost all current ones) names its base ROM's md5 in its `archipelago.json` (`"base_checksum"`). So the app needs
no table of checksums from Archipelago's worlds: it reads the patch file.

- `RomMatch` computes the same forms as `build/files/rom_match.py` in one pass: the file as it is, without an iNES
  header, with a NES 2.0 header rewritten as plain iNES, without a 512-byte copier header. Zip files are looked
  into. Files over 160 MB (the launcher's own limit) and files that are clearly not ROMs (saves, images, text,
  states) are skipped. Checksums are cached per file (id, size, time) in the app's own preferences.
- Play next shows "ROM for <the game that plays next>": ready (which file in `roms` matches), found in your ROM
  folder (with "Copy it into Droidipelago/roms"), or missing. The player chooses their ROM folder once (Settings,
  or on that screen); the grant is read-only and separate from the Droidipelago folder's. The app looks three
  folder levels deep.
- A copy keeps the file's name, or adds " (2)" if `roms` has another file of that name. Nothing is ever uploaded:
  the only network code in the app is the room tracker and the update check, which send no file, name or checksum.
- When a patch file does not say (an old-style patch, or a world with no base ROM), the app says the launcher will
  find the ROM when the game starts, as before.

## 4. "Add a patch file": built

**Verdict: worth it.** Play next has an "Add a patch file" button that opens Android's file picker at Download
(any type: patch files have no MIME type Android knows). The app checks the name (`Game.isPatch`, the launcher's
rule) and that the file is a zip with `archipelago.json`, copies it into `patches` (making the folder if needed;
a file of the same name, such as the same patch downloaded again, is replaced), and offers "Play it next"
(`GAME=` in `settings.conf`). The same screen then runs the ROM search of idea 3, including the player's ROM
folder.

Not built: being offered in the browser's "Open with" list for a downloaded patch file. Android has no type for
`.ap*` files, so the app would have to claim every `application/octet-stream` download; that would be noise for
every other file. The picker covers it.

## 5. A form for games that use a game file: extended

**Verdict: worth it for the PC games; the existing form already covered the ROM ones.** The app already had "Add a
game that has no patch file", which writes a game file with `SLOT=`, `SERVER=` and `ROM=` (Final Fantasy, Final
Fantasy Mystic Quest: the games whose ROM is made on the game's own site). The PC games (`docs/COMPATIBILITY.md`,
"PC games"; `launch.sh`) use `GAME=` instead, and players had to write that file by hand from `README.txt`.

The form now starts with "Which game": "A game played from its ROM" (shows the ROM list as before) or one of
Meritous, DOOM, DOOM II, Heretic, VVVVVV, Aquaria, APQuest, Hollow Knight (Steam) and Stardew Valley (Steam), the
names `launch.sh` accepts. Each choice says what the player adds in `roms` and whether it is already there
(`DOOM.WAD`, `data.zip`, the `Aquaria` folder, ...). The file it writes is `<slot> - <game>.txt` with `GAME=`,
`SLOT=`, `SERVER=` and optional `ROOM=` and `PASSWORD=`, and it is set to play next. When a new PC game joins
`launch.sh`, add it to `Screens.PC_GAMES` too.

## What was tested, and where

- Unit tests on a PC (`tools/test-companion.sh --net`): zip index and entries (stored, deflated, zip64 written by
  Python, a damaged entry refused), update planning and order, layer diffs, ROM checksum forms, and reading the
  real v0.4-test `Droidipelago.zip` from GitHub in pieces.
- The app on an Android 14 emulator (PC), driven by taps:
  - "Download Droidipelago" into a new `Droidipelago` folder made in the picker: 131 files, all identical (size and
    CRC) to the v0.4-test release zip, `release.txt` says v0.4-test, free space shown.
  - Update: the folder made to look like an older version (two layer ids changed in `layers.txt`, one archive
    deleted, one cut short, stale `.part` files). The check named the changed layers and their size; the update
    fetched only those, removed the `.part` files, and each new archive's sha256 matched its name. Stop part way,
    then "Carry on": it continued from the part already written, and the result matched its checksum.
  - Add a patch file from Download (a made-up patch whose `base_checksum` names a made-up ROM with a copier
    header, in a sub-folder of a chosen ROM folder): found by checksum, copied byte for byte; afterwards Play next
    says the ROM is ready. A text file next to it was skipped.
  - A game file for DOOM made with the form: `GAME=doom`, `SLOT=`, `SERVER=`, set to play next, shown as "DOOM (The
    Ultimate DOOM)" in Play next; the form said `DOOM.WAD` was in `roms`.
  - Choosing the Droidipelago folder again with "Choose another folder" still works.
  - "Check for new versions" on a test build: says the released app is 0.2 (v0.4-test) and offers nothing to install.
- Not tested anywhere yet: the app installing its own update (Android's installer and the "install unknown apps"
  setting). It needs a release-signed build and a release with a newer APK; a test build never offers it.
- On an AYN Thor (Android 13), with the test build and a separate test folder on the SD card:
  - "Download Droidipelago" into a folder made with the picker's "Create new folder": the picker names the SD card
    by its label ("Thor Media"), and the app's "SD card / DroidipelagoTest" and free space were right. The whole
    download took under a minute on Wi-Fi (the archives about 25 s, then the small files); all 131 files identical
    (md5) to the v0.4-test zip.
  - Update of a folder made to look older (as on the emulator), with Stop part way: the stopped `.part` (24 of
    41 MB) was carried on, every archive's sha256 matched its name, `layers.txt` stayed old until the end, and the
    `.part` files were removed.
  - Add a patch file from the SD card, choose a ROM folder: the made-up ROM was found three levels down by checksum
    and copied byte for byte; a text file next to it was skipped.
  - ROM search over a real collection (about 7,600 files, about 50 GB under the 160 MB limit, read-only grant):
    **too slow**. After two minutes it was still in the first system's folder (`gba`, 12 GB). It hashes every
    candidate file, so a first pass over a big collection would take something like half an hour. To do: look only
    at files with the patch's own system's ROM extensions (`.apsm` -> `.sfc`, `.smc`, zips; the launcher's tables
    know them) and sizes that system's ROMs can have, then hash; and say how many files are left to look at.
- Not yet on a handheld: DroidDeck running `Droidipelago.sh` from a folder the app made (adding the tile changes
  DroidDeck's own setup, and the first start unpacks into the DroidDeck home the player's own install uses; the
  downloaded files are identical to the zip, so this is the same as a player's unzip), the ROM search's second
  pass (the cache), real patch files from a room (checked: Archipelago writes `base_checksum` for every
  `APProcedurePatch`), the Portal, and the app installing its own update.
