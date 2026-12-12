# Handoff: letting players reach their own save files

Written 3 Dec 2026, after moving an in-progress SNES game (ActRaiser, RetroArch) from one handheld to another
by hand. The move worked and the save loaded on the second handheld, but only with developer tools, root on
one device and DroidDeck's debugging switch on the other. No player could do this. This note records what got
in the way and proposes how to make saves reachable.

**Status:** proposal 1 is implemented (`build/files/savesync.sh`, called from `launch.sh`; the "Your saves"
section of the player guide; tests `tools/test-savesync.sh` and `tools/test-saves.sh`). Tested on PC (Super
Metroid in RetroArch and in snes9x-nwa, The Minish Cap in BizHawk) and on an AYN Thor, from a player folder on
the SD card (3 Dec 2026): Super Metroid in RetroArch and Pokemon Emerald in BizHawk. On the Thor, the first
start copied out the saves of every game played before (16 games); a save changed in `Droidipelago/saves`
and given an old date, as `adb push` leaves it, was brought in at the next start; and the save the emulator
wrote afterwards still held the change, so the emulator loaded it. Proposal 2 and moving a save between two
handhelds are still open.

Found while testing:
- BizHawk keeps a second battery file, `<name>.AutoSaveRAM.SaveRAM`, and when it is newer than
  `<name>.SaveRAM` at start, BizHawk stops with a yes/no question about which to load (seen on PC as a
  start-up stall: `MainForm.LoadSaveRam` waiting in `ShowMessageBox2`). After a bring-in, both files therefore
  get the same content and date.
- On a handheld BizHawk is never closed normally (DroidDeck ends the session), so its games there have only
  `<name>.AutoSaveRAM.SaveRAM`, no `<name>.SaveRAM`. With only that file BizHawk started without the question
  on the Thor, and a save brought in under that name was used. The player guide says to replace the file
  that is there.
- One Emerald start on the Thor stalled for 45 s and came up on the launcher's second attempt. The stall dump
  shows BizHawk waiting in a dialog in `Program.SubMain`, before any save is loaded: the known start-up hang
  the retry exists for, not the save question.
- On the SD card's file system, a listing sometimes showed a copied-out save with its old date after the
  content had changed. Copying in and out goes by checksums, so it was not affected; only the "no record:
  the newer file wins" case reads dates.
- BizHawk also writes its own `<file>.bak`, so replaced internal files are kept as `.replaced`.

## Where saves live today

`launch.sh` keeps each game's data outside the player's folder, keyed by the patch file's name:

```
$HOME/.local/share/archipelago-android/<patch name>/      # inside DroidDeck's Linux system
  retroarch/saves/<patch name>.srm     battery save (RetroArch games)
  retroarch/states/                    save states
  bizhawk/<system>/                    BizHawk battery saves and states (linked from the runtime)
  snes9x/                              snes9x-nwa settings, saves and states
  logs/                                logs (also copied to Droidipelago/logs/<patch name>/ for the player)
```

On Android that is `/data/data/com.droiddeck.launcher/files/linuxfs/root/.local/share/archipelago-android/`,
DroidDeck's private app storage. The comment in `launch.sh` gives the reason: "saves and logs live outside the
package so removing/updating the app keeps them".

## What got in the way

1. **The player cannot see their saves.** No Android file manager can open DroidDeck's private storage, and
   adb can't either without root. The player guide says only "Your save is kept between sessions", not
   where it is. There is no way to back up a save, move it to another handheld, or bring one in from a PC
   emulator.
2. **Reaching them needed root or DroidDeck's debugging tools.**
   - On a rooted handheld, `su` over adb could read and copy the file.
   - On an unrooted one, the only way in was `droiddeckctl native -- /usr/bin/cp ...` from DroidDeck's repo.
     That needs the player to turn on Setup > Developer > Debugging tools. It also needs the repo's
     `adb_device.py` and `proot_profile.py` beside the script; a full clone of DroidDeck fails on Windows
     with "Filename too long", so take single files with `git show HEAD:tools/<file>`.
   - A coding agent's safety checks may block both routes (root over adb and `droiddeckctl`) until the person
     allows them. Plan for a person to approve each step.
3. **Saves are lost with DroidDeck's data.** Clearing DroidDeck's storage or reinstalling it deletes every
   save. That is the opposite of what the "outside the package" choice was meant to protect.
4. **The emulator can overwrite a copied save.** RetroArch (`autosave_interval = "10"` in
   `launch-retroarch.sh`) and snes9x-nwa (`SaveSRAMEveryNSeconds`) both write the battery save every 10
   seconds and again when the game quits. A save copied in while the game is open is lost when it quits. The game has
   to be closed on both handhelds first. On the target, the game also has to run once first so the save
   folder exists (or the copy has to create it).
5. **Several Droidipelago folders make it unclear which game a tile starts.** The handheld had a test
   folder on the SD card, older copies in `Download/`, and a new one at the top of internal storage. The
   existing tile pointed at the SD card copy, whose newest patch was a different game, so "start ActRaiser"
   started Secret of Evermore. The tile's name doesn't say which folder it uses.
6. **"Newest patch file wins" went by file date** (fixed: by arrival, `patches/.arrived`; and a start screen
   now names the game and the folder, for point 5). Copying a patch with `adb push` (and probably with
   some file managers or PC transfers) keeps the original date. A copied patch can therefore be older than
   one already in the folder, and the old game starts. We had to `touch` the copied patch by hand.
7. **Saves follow the patch name, not the folder.** Two tiles that play the same patch share one save. That
   worked in our favour here, but it isn't written down anywhere and it would surprise a player who expects
   each folder to be separate.

## Proposal

### 1. A `saves` folder the player can see (recommended)

Keep the player's saves in their own Droidipelago folder, next to `roms` and `patches`:

```
Droidipelago/saves/<patch name>/      battery saves (.srm, .sav) and save states, per game
```

- Any file manager can reach it, it can be copied to a PC or another handheld, and clearing DroidDeck's data
  no longer touches it.
- **Sync rather than run from it.** Writing straight to shared storage under x86 translation has known
  problems (`mkdir -p` does nothing; emulators that keep the save file open on a FUSE mount have not been
  tested). Use the same pattern as the logs (`early_logs` / `sync_logs` in `launch.sh`):
  - **On start:** if `Droidipelago/saves/<patch name>/` has a file newer than the internal copy, or the
    internal copy is missing, copy it in before the emulator starts. That is how a player brings in a save.
  - **While playing and after quitting:** copy the internal saves out to the folder. Do it after the emulator
    exits, and also at intervals, because DroidDeck can stop the session at any time.
  - Keep the previous internal copy as `.bak` whenever an incoming save replaces it. Never delete the
    player's file.
- **Migration:** on first start with the new launcher, copy each game's existing internal saves out, so
  current players see their saves without doing anything.
- **Decide per-folder or per-device.** Today saves are per device and per patch name. With a `saves`
  folder, two Droidipelago folders on one device would each have a copy. Pick one model and say which in the
  guide. Suggested: the folder copy is the one the player manages, and the internal copy is a working cache.

**Done when:** on an unrooted handheld with Debugging tools off, a player can copy
`Droidipelago/saves/<patch name>/` to another handheld with a file manager. On that handheld they start the
game and continue where they left off, with no adb. The same works for a BizHawk game, a RetroArch game and
a snes9x-nwa game. A save from a PC emulator, renamed to `<patch name>.srm` and placed in that folder, loads.

### 2. Smaller fixes that go with it

- **Player guide (`README-runtime.txt`):** add a "Your saves" section covering where saves are, how to back
  one up or move it, to quit the game before copying, and that the in-game save (not a save state) is what
  the battery file holds.
- **Which game starts:** consider choosing the newest patch by the date it arrived in the folder, kept in a
  small record file, instead of the file's own date. Or show the chosen game in the first-start message.
  (Choosing between several patches is already listed under roadmap workstream 10.)
- **Which folder a tile uses:** put the folder's location in the start message or in `logs/launcher.log`
  near the top. The guide could suggest naming tiles after their folder when a player has more than one.
- **Companion app (later):** a save export and import button on the page `ap_panel.py` serves would let a
  player move saves without a file manager. That depends on proposal 1.

## Facts to verify before building

- Does each emulator accept its save being replaced between runs without a stale cache? (Expected yes:
  RetroArch reads the `.srm` at load, BizHawk on core load, snes9x-nwa at ROM load.)
- How do RetroArch's `block_sram_overwrite`, `savefile_directory` and `sort_savefiles_enable` interact with
  a save that arrives while the game is closed?
- Does an SD-card Droidipelago folder (another FUSE mount) behave the same as internal storage for the
  copy in and out?
- Are file dates reliable on the handhelds' shared storage after a USB or adb copy? This matters for
  "newer wins".

## How the manual move was done (for reference until the above exists)

1. Quit the game on both handhelds. On the target, start the game once first so its data folder exists.
2. Source, rooted: `adb shell su -c "cp <internal save> /sdcard/Download/x.srm"`, then `adb pull`.
3. Target, unrooted, Debugging tools on: `adb push x.srm /sdcard/Download/`, then
   `droiddeckctl native -- /usr/bin/cp /storage/emulated/0/Download/x.srm <internal save path>`.
   Keep the target's old file as `.bak` first. Compare checksums (`md5sum`) on both ends, then delete the
   temporary copy.
4. The patch, ROM and `.apworld` go in the target's Droidipelago folder as usual. Copied in last, the patch is
   the newest (by arrival, whatever its date); or choose it under Games in the companion.
