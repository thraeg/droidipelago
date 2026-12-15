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
`layers.txt`, and the newest `Droidipelago.apk` (about 75 KB). Download addresses are accepted only from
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
step 6), and add a game with ⊕ (idea 4).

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

## 3. Finding the ROM in the player's own ROM folder: built, then tabled

**Verdict: the checksum part is worth it; searching a whole ROM collection is not, for now.** Every patch file made
by an `APProcedurePatch` world (almost all current ones) names its base ROM's md5 in its `archipelago.json`
(`"base_checksum"`), so the app needs no table of checksums: it reads the patch file.

- `RomMatch` computes the same forms as `build/files/rom_match.py` in one pass: the file as it is, without an iNES
  header, with a NES 2.0 header rewritten as plain iNES, without a 512-byte copier header. Zip files are looked
  into. Checksums of the files in `roms` are cached per file (id, size, time) in the app's own preferences.
- A first version also searched a ROM folder of the player's own (a second, read-only folder grant). On the Thor
  it was far too slow on a real collection (see the test results below), and players keep their ROMs in every
  kind of layout, zipped or not. The search and the second folder grant were taken out again. What stayed: the
  ROM step of the new-game screens (idea 4) checks the one file the player picks, and finds a ROM already in
  `roms` (one folder level down) or straight in the Droidipelago folder, as the launcher does.
- Nothing is ever uploaded: the only network code in the app is the room tracker, the update check and, when the
  player presses "Download it now", a tracker pack from GitHub; none of them sends a file, name or checksum.

## 4. Adding a game: built, as a set of steps

**Verdict: worth it, and it grew into the whole "new game" flow.** A ⊕ tab at the end of the tab bar (and "⊕ Add a
game" on Play next) opens "Add a game": a short note that the player needs what their room's host gave them or what
the room page shows, then two ways in:

- **Choose the patch file**: Android's file picker at Download (any type: patch files have no MIME type Android
  knows). The app checks the name (`Game.isPatch`, the launcher's rule) and that the file is a zip with
  `archipelago.json`, and copies it into `patches` (a file of the same name, such as the same patch downloaded
  again, is replaced).
- **Fill in the game's details**: the game-file form of idea 5, for the games with no patch file.

Either way the player lands on the game's steps screen (`NewGame.java`), which Play next also opens for any game
later ("Check or change <game>"). Every step is optional and reads and writes only the plain files the launcher
reads:

- **Can it run here?** From the patch file's game name (`Catalog.java`, from `docs/CATALOG.md` and
  `docs/COMPATIBILITY.md`): played on a handheld; a core game that cannot run (Ocarina of Time, The Wind Waker,
  and the two whose clients are Windows-only), with the reason; a core game not yet working with Droidipelago; or a
  community game, not tried, with the systems where those often work. Not shown for game files.
- **The room**: the room form (`Screens.roomForm`): slot (game files) or the patch's slot, address (the patch
  file's shown as the default), password, room page; saved to `<game>.conf` or the game file.
- **The .apworld** (patch files only): a matching file already in `apworlds` is shown (the game an `.apworld` is
  for comes from its `archipelago.json`, else the `game = "..."` line of its `__init__.py`; cached per file). A
  core game needs none. Otherwise the player picks one; a file for another game is refused, naming both games.
  It is copied into `apworlds` (copied, not moved: a file the picker hands over cannot always be deleted).
- **The ROM**: found in `roms` by checksum, or the patch's checksum is shown and a picked file (or zip) is checked
  against it before it is copied into `roms`. A patch that names no checksum: the file is copied as it is and the
  launcher checks it at start. A ROM game file (Final Fantasy...): copied, and `ROM=` in the game file set to it. A
  PC game: its file (`DOOM2.WAD`, `data.zip`...) is copied under the name the launcher looks for; Aquaria's folder
  cannot be picked, so the step says to copy it with a file manager.
- **The tracker**: a switch for this game (`TRACKER=0` in `<game>.conf`; the global setting is shown if it is
  off). A pack chosen for this game (`TRACKER_PACK=`) or a matching pack already in `trackers` (by its manifest's
  `package_uid` or game name, as `ap_tracker.py` matches) is shown. Otherwise a pack known for the game (the
  launcher's `tracker_packs.json`, bundled into the APK as an asset by `tools/build-companion.sh`) is named with its
  GitHub project: it downloads by itself the first time the tracker opens, or now with "Download it now" (the
  latest release's zip, as `ap_tracker.py` picks it, checked for a manifest). "Use a pack file of my own" copies a
  pack zip into `trackers` and sets `TRACKER_PACK=` for this game.
- **A save from elsewhere**: once the game has a save in `saves/<game>/`, "Replace it with my save file" keeps the
  old one as `<name>.bak` and writes the picked file under the same name (BizHawk's `.SaveRAM` first, then its
  `.AutoSaveRAM.SaveRAM`, else the only file, else `.srm`); `savesync.sh` brings it into the emulator at the next
  start. Before the first save, the step says to start the game once and save.
- **Ready to play?**: a checklist of the above (done, missing, or just so you know), "Play it next" (`GAME=`), and
  how to add Droidipelago's tile in DroidDeck.

Picked files are read through the picker and copied into the Droidipelago folder; the app keeps the picker's
callback in a static field so a re-created activity still gets the result. Left out on purpose, to keep it
focused: other per-game settings, and version hints for the `.apworld`.

Not built: being offered in the browser's "Open with" list for a downloaded patch file. Android has no type for
`.ap*` files, so the app would have to claim every `application/octet-stream` download; that would be noise for
every other file. The picker covers it.

## 5. A form for games that use a game file: extended

**Verdict: worth it for the PC games; the existing form already covered the ROM ones.** The app already had "Add a
game that has no patch file", which writes a game file with `SLOT=`, `SERVER=` and `ROM=` (Final Fantasy, Final
Fantasy Mystic Quest: the games whose ROM is made on the game's own site). The PC games (`docs/COMPATIBILITY.md`,
"PC games"; `launch.sh`) use `GAME=` instead, and players had to write that file by hand from `README.txt`.

The form now starts with "Which game": "A game played from its ROM" (shows the ROM list as before) or one of
Meritous, DOOM, DOOM II, Heretic, VVVVVV, Aquaria, APQuest, Hollow Knight, Stardew Valley, Undertale, Wargroove,
OpenTTD, One Step From Eden and Caves of Qud, the games Droidipelago ships recipes for. Each choice says what the player adds in `roms` and whether it is already there
(`DOOM.WAD`, `data.zip`, the `Aquaria` folder, ...). The file it writes is `<slot> - <game>.txt` with `GAME=`,
`SLOT=`, `SERVER=` and optional `ROOM=` and `PASSWORD=`, and it is set to play next. When a recipe joins
`build/files/recipes/`, add its row to `Screens.PC_GAMES` too, until the app reads the list from the recipes
(REFACTOR-PLAN.md, step C); `tools/test-recipes.py` fails when a shipped recipe has no row.

## 6. Layout changes after trying it on the Thor

- No folder, no tabs: the app opens on one centred screen ("Choose or Create Your Droidipelago Folder") with two
  buttons, choose an existing folder or download the latest release. The tabs appear once there is a folder.
- Tabs renamed: Game is now Running, Play next is now Games. The add tab's icon is drawn (`AddIcon.java`: a thin
  circle with a smaller, bolder plus); the same icon replaces the ⊕ character in text and buttons.
- Games: one row per game, its title, file name and date on separate lines, with an edit button (the game's
  steps) and a delete button (asks first; removes the patch file or game file and the game's own `.conf`, keeps
  ROMs and saves, and clears `GAME=` if it named that file). The separate "Check or change" button and the notes
  under the list are gone.
- Game steps: "Play this next" and "Done"; the DroidDeck-tile paragraph is gone (it belongs in a help tab, not yet
  made). After a file is picked or a pack downloaded, the screen comes back on the step it was done in, with what
  happened shown in that step, instead of at the top.
- Checked on the Android 14 emulator: the first screen, choosing a folder, the Games rows, choosing a game,
  editing, a wrong ROM picked (the screen stayed on the ROM step with the reason), and deleting a game.

## 7. Room tab gone, Help tab added, shorter add screens

- The Room tab only ever showed the game that plays next, and its form was the same `roomForm` as each game's
  edit screen. The two things only it had, the room's own tracker ("Show items and hints") and "Open the room page
  in the browser", are now at the end of the room part of the edit screen. They read the address and room page
  from the fields when pressed, so a room page just typed in works before saving.
- Tabs: Running, Games, Settings, Help, ⊕. Help is short: adding a game, starting it, the DroidDeck tile (the
  steps that used to repeat on several screens), the two stick buttons, where the logs are, and a pointer to
  `README.txt`, then an About section: unofficial project, AI-written code, own legally acquired material only, community downloads at your own risk, and thanks to the community developers.
- The ⊕ start screen is one paragraph and two buttons: "Choose a patch file" and "Use a slot name and room
  address".
- The form for games without a patch file asks for the room first, then "How the game is played": **From a ROM**
  (any ROM in `roms`, played as it is; the pattern Final Fantasy and Final Fantasy Mystic Quest use, and any other
  game whose client talks to the emulator the same way) or **As a PC game** (a drop-down of `Screens.PC_GAMES`,
  with one line under it saying what that game needs in `roms` and whether it is there). Two patterns instead of
  one radio button per game with its own paragraph, so a new PC game is one more line in the drop-down.

## 8. Opening DroidDeck from the Companion

- Help has a section "Keep DroidDeck running behind other apps" (Settings, under Android-native emulators, points to it): what DroidDeck's Background behavior does,
  where to set it (Steam tab, Options, Session; a Droidipelago session reads the Steam tab's value), a fallback
  through the in-game menu, and a button "Open DroidDeck's Steam tab". The app cannot change the setting itself.
- Help has "Open DroidDeck's Desktop tab" under "Starting a game", where the tile is.
- Both go through `AppLinks.java`, a general helper for opening other apps (meant to be reused for emulator apps).
  What DroidDeck accepts from other apps, and the test on the Thor: [DROIDDECK-LINKS.md](DROIDDECK-LINKS.md).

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
  - (Before the ROM search was taken out) a made-up ROM with a copier header, in a sub-folder of a chosen ROM
    folder, was found by the checksum a made-up patch names and copied byte for byte.
  - The new-game steps (after the search was taken out), with made-up files only: a file that is not a patch
    refused; a patch copied into `patches`; a wrong ROM refused with both checksums, the right one checked and
    copied; an `.apworld` for another game refused, the right one copied and then recognised; a pack zip of the
    player's own copied and set as `TRACKER_PACK=`; the tracker switched off (`TRACKER=0`); a known pack (Pokemon
    Crystal's) downloaded from GitHub (14 MB) and recognised; a save brought in with the old one kept as `.bak`;
    a DOOM II game file made with the form, its WAD copied under the expected name; "Play it next"; and Play next's
    "Check or change" following the game chosen there.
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
  - (Before the search was taken out) add a patch file from the SD card, choose a ROM folder: the made-up ROM was
    found three levels down by checksum and copied byte for byte; a text file next to it was skipped.
  - ROM search over a real collection (about 7,600 files, about 50 GB under the 160 MB limit, read-only grant):
    **too slow**. After two minutes it was still in the first system's folder (`gba`, 12 GB). It hashes every
    candidate file, so a first pass over a big collection would take something like half an hour. The search was
    tabled (idea 3).
- Not yet on a handheld: DroidDeck running `Droidipelago.sh` from a folder the app made (adding the tile changes
  DroidDeck's own setup, and the first start unpacks into the DroidDeck home the player's own install uses; the
  downloaded files are identical to the zip, so this is the same as a player's unzip), the new-game steps, real patch files from a room (checked: Archipelago writes `base_checksum` for every
  `APProcedurePatch`), the Portal, and the app installing its own update.
