# Smaller downloads: separating what only some games need

Status: built in December 2026, tested on PC and, the launcher's side, on the AYN Thor. How it works now is in DEVELOPMENT.md ("Layered
runtime and updates", "Optional parts"); this is the design it came from, with these decisions made since:

- **Three downloads, not two.** `Droidipelago-core.zip`, listed first: everything but the PC games. `Droidipelago-minimal.zip`:
  without the emulators too (the "small download" below). `Droidipelago.zip`: everything, as before.
- **The launcher downloads a missing part by itself** when a game needs it, with the progress and a Cancel button on screen.
- **The source archive stays one file.**
- A part's line in `layers.txt` says `emulator` or `game` where the text below says `optional`, and the small update
  carries changed emulators as well.

Measured on 11 December 2026 from the published `v0.6-test` release; the code was
read at `main` after PR #26. Sizes are in MB of 1,048,576 bytes, as GitHub and the companion show them.

## Summary

- `Droidipelago.zip` is 280.8 MB. The four PC games are only 23.5 MB of it (8%), so separating those alone would
  hardly be noticed.
- **80 MB is of no use to any player**: emulator cores that cannot load on these handhelds, and debug symbols. Leaving
  it out brings the full download to about **200 MB**, with no new mechanism.
- What is left is mostly needed by *some* games. BizHawk (60 MB) is used only for GBA, Game Boy, NES and Atari 2600.
- **Recommendation:** first leave out the dead weight, then offer a small download of about **87 MB** that fetches the
  emulator or PC game a game needs, the first time it needs it. The full zip stays, for offline use and for existing
  installs. The parts are read out of the full zip on the same release page, so there is no second release, no list
  of extra files, and the source stays where it is.

## What ships

"Shipped" is what each group takes in the download, packed as a layer of its own by `build/layers.py`. "Trimmed" is
the same without the dead cores and debug symbols (below).

| Part | Who needs it | Shipped | Unpacked | Trimmed | Unpacked |
|---|---|---|---|---|---|
| Python and its packages | core | 59.7 | 190.7 | 43.1 | 127.2 |
| Archipelago, all its worlds | core | 16.1 | 53.7 | 16.1 | 53.7 |
| Shared libraries (`runtime/lib`) | core | 7.1 | 16.3 | 7.1 | 16.3 |
| SNI | shared: SNES games | 10.6 | 32.8 | 10.6 | 32.8 |
| PopTracker and its Xvfb | shared: games with a tracker pack | 13.6 | 37.0 | 9.8 | 24.9 |
| Launcher, guide, licence texts | core | 0.6 | 1.9 | 0.6 | 1.9 |
| BizHawk and Mono | shared: GBA, GB/GBC, NES, Atari 2600 | 117.6 | 219.0 | 60.5 | 152.2 |
| RetroArch and five cores | shared: SNES, N64, PS1, DS, Genesis, Zillion | 17.1 | 57.9 | 17.1 | 57.9 |
| snes9x-nwa | shared: six SNES games | 12.9 | 38.4 | 12.9 | 38.4 |
| Secret of Evermore client | one game | 2.0 | 4.8 | 2.0 | 4.8 |
| `pcgames/lib` | shared: the four below | 5.2 | 12.7 | 5.2 | 12.7 |
| Meritous | one game | 1.8 | 2.8 | 1.8 | 2.8 |
| APDOOM | DOOM, DOOM II, Heretic | 3.3 | 7.4 | 3.3 | 7.4 |
| V6AP (VVVVVV) | one game | 6.8 | 22.3 | 4.0 | 13.2 |
| Aquaria randomizer | one game | 6.4 | 16.2 | 6.4 | 16.2 |
| **Total** | | **280.8** | **714** | **200.5** | **562** |

Not worth separating:
- **RetroArch cores:** 0.6 to 2.7 MB each.
- **Archipelago's worlds:** the largest is APQuest at 5.0 MB; nearly all the others are under 0.5 MB. Archipelago loads
  them as one set.
- **Game-specific Python packages:** zilliandomizer is 0.2 MB and pyevermizer less than 0.15 MB. Kivy is the big one
  (over 20 MB shipped, mostly debug symbols), but it draws APQuest and its fonts are used by the message screen.

### The 80 MB nobody can use

| What | Saves | Why it is safe to leave out | Checked |
|---|---|---|---|
| 25 `.wbx` core files in `bizhawk/dll` (MAME alone is 30 MB) and the PSP core | 57 MB | None can load on these handhelds: no "waterbox" core fits their address space, and the PSP core needs a newer C library (DEVELOPMENT.md, "Which systems can work on a handheld") | On PC |
| Debug symbols in Kivy, Pillow, yaml and the SDL builds for PopTracker and V6AP | 23 MB | Not used when running | On PC |

Checked in WSL with the release's own BizHawk and home-made test ROMs: GBA, GB, GBC, NES and Atari 2600 each ran 300
frames as shipped, without the cores, and stripped. After stripping, Kivy drew a window, PopTracker started and all the
SDL libraries loaded. **Not checked:** anything on a handheld, a real game, or the multiworld connector. Master System
could not be judged (the test ROM was refused as shipped too), but the launcher sends no supported game there.

One change of behaviour: a ROM that Atari2600Hawk refuses now gives an error box on a PC, where Stella used to take
over. On a handheld Stella cannot load, so that already fails.

### Updates are larger than they need to be

The v0.5.1 to v0.6 update was 76.4 MB. In its `python` layer, only **three small files** had changed: one Archipelago file,
and KivyMD's `_version.py` (which holds the build date) with its checksum. Two fixes would have made that update about
17 MB:
- Put `archipelago` in a layer of its own.
- Give KivyMD a fixed build date. Otherwise the Python layer changes on every release even when nothing in it has.

## What each player would download

| Player | Today | Trimmed full zip | Small download plus parts |
|---|---|---|---|
| Nothing but the core (Steam games, APQuest, PS2 through ARMSX2) | 280.8 | 200.5 | 87 |
| DOOM | 280.8 | 200.5 | 96 |
| SNES, N64 or PS1 in RetroArch | 280.8 | 200.5 | 104 |
| GBA, Game Boy or NES | 280.8 | 200.5 | 148 |
| GBA and all SNES games | 280.8 | 200.5 | 178 |
| Everything | 280.8 | 200.5 | 200.5 |

87 MB is the core rows plus SNI and PopTracker. SNI starts before the game is known, and PopTracker starts for any game
with a pack, so both stay in the small download for now.

## Where the parts live

| Option | Good | Bad |
|---|---|---|
| **A. Inside `Droidipelago.zip` (recommended)** | One new file on the release page. Nothing about "newest release" changes. Source and licences stay beside the parts. PR #26's signed file list already covers them | A release's full zip must stay up while people use that version |
| B. Each part as a file on every release | Simple downloads | Ten more files on every release page, which is what PR #21 removed |
| C. A separate parts release | Main page stays short | Easy to confuse with the newest release (below), needs its own sources file, and adds files to an already published release |
| D. A separate repository | No confusion with releases | A second repository and an access token for CI. The companion refuses addresses outside this repository |

Option A works because the layer archives are stored uncompressed in the zip, so one can be fetched with HTTP range
requests. The companion already does this (`RemoteZip`). A prototype in plain Python did the same against the published
v0.6-test: five small requests (15 KB) to read the index, then the 23.5 MB `pcgames` layer. It was stopped at 9 MB, carried
on from there, and matched its checksum.

How each "newest release" check would treat a parts release (option C), if it is ever wanted:

| Check | Result |
|---|---|
| `tools/make-updates.sh` | Fine: skips releases without `layers.txt`. (Before PR #26 a parts release would have silently meant no update zip.) |
| `check_update.py` | Breaks if the parts release is not marked pre-release: it would count as "stable", and every test build would stop being offered |
| Companion (`Updates.newest`) | Fine: wants `Droidipelago.zip` or the APK |
| All three | Read only the newest 10, 15 or 30 releases, so many parts releases would push real ones out |
| README links | Fine: they go to the list, not to "latest" |

## How it would work

**Layers.** `LAYERS` in `build/layers.py` gets finer (the rows of the table above), each marked core or optional. An
optional layer's line in `layers.txt` gets two more fields, `optional` and the full sha256. Today's readers of `layers.txt`
(`check_update.py`, the companion, `layers.py`) ignore lines that do not have four fields, so older versions stay
correct. Two shared pieces must move to the core first: `runtime/lib`, which is in the BizHawk layer but is also used by
RetroArch, snes9x and the PC games; and `libstdbuf.so`, which is in snes9x but is also used by the PC games and the
Evermore client.

**Which parts a game needs** goes in `game_routes.py` as one more column, for example `doom: pcgames apdoom`, with a small
generated file in the download for the companion to read. It must follow the launcher's final choice of emulator, which
settings can change (`SNES_EMULATOR`, `RETROARCH=android`).

**Three ways to get a part:**
1. *The companion, ahead of time.* "Add a game" shows "This game needs BizHawk (60 MB)" with a button. The existing download
   job does the rest, including carrying on after an interruption.
2. *The launcher, when the game starts.* If the part is missing, `launch.sh` runs a new `fetch_part.py`.
3. *By hand, offline.* Unzip the full `Droidipelago.zip` over the folder.

In all three, the archive ends up in `Droidipelago/runtime/`, as now, so each way sees what the others fetched.

| Situation | What happens |
|---|---|
| Checksum | The sha256 in the local `layers.txt` is checked before unpacking. A mismatch is deleted and reported |
| Wi-Fi off | Message below. Usually no loss: the game needs the internet for its room anyway |
| Interrupted, or the handheld sleeps | `<file>.part` stays and the next try carries on |
| Low storage | Checked first: the archive on the player's storage, about 2.8 times its size on internal storage |
| Update | The small update carries core layers only. A changed optional part is fetched when next needed, never run in the old version |
| Deleting a part | Companion, Settings: parts with sizes and "Remove". The launcher then deletes the unpacked copy at the next start |
| A build with no release (CI, local) | Nowhere to fetch from, so testers use the full zip. The message says so |

**On screen**, with a progress bar (`msgbox.py` has none yet):

> **Getting BizHawk, for Game Boy Advance, Game Boy and NES games**
> 23 of 60 MB. This is needed once. B cancels; next time it carries on from here.

> **This game needs a part that is not here yet**
> BizHawk (60 MB) could not be downloaded: the handheld is not online. Turn on Wi-Fi and start this again. Without Wi-Fi:
> download Droidipelago.zip on another device and unzip it over your Droidipelago folder.

**Existing installs** keep working: `Droidipelago.zip`, `layers.txt`, the update zips and the APK keep their names and
meaning. The new file is `Droidipelago-small.zip`. Because the layers are regrouped, the first update after the change
is large, once: 87 MB plus the parts in use, or about 183 MB with an old companion, which fetches the whole zip.

### Two traps

- **Regrouping layers breaks existing installs unless `Droidipelago.sh` changes first.** It unpacks new layers and *then*
  deletes the folders of layers that are gone. Tried with tiny made-up layers and today's script: the new SNI, PopTracker
  and shared libraries were deleted right after being unpacked, and later starts did not repair them. Old folders must
  be removed before anything new is unpacked.
- **SNI waits two minutes at most** for the game to load, and contacting RetroArch while it loads can crash it. A download
  at game start can take longer, so that wait has to start after the download.

## The source archive

No client downloads it: neither the launcher, the companion nor the update check names it. Only the release job and the
release notes do.

| Source of | Size (MB) |
|---|---|
| PopTracker with SDL (SDL also used by V6AP) | 36.4 |
| Aquaria randomizer | 23.4 |
| V6AP | 14.6 |
| Meritous | 14.1 |
| APDOOM | 8.6 |
| snes9x-nwa | 4.9 |
| **v0.6-test** | **102.1** |
| RetroArch, its GPL cores and pyevermizer, added by PR #26 from the next release | about 105 |

**Recommendation: leave it as one file.** Splitting it saves players nothing and lengthens the release page. If it is
ever split, two files are enough: one for the core and emulators, one for the PC games.

## Licences

| Option | Source and licence texts |
|---|---|
| A. Inside the full zip | Nothing new: each part is downloaded from the same release as its source. The small zip carries every licence text (0.5 MB), so a part never arrives without its own |
| B. Files on every release | Same as A |
| C or D. Elsewhere | Each part needs its own sources file and licence text there, kept for as long as the part |

This covers the GPL parts (PopTracker, Meritous, APDOOM, Aquaria), snes9x-nwa and V6AP; "free and must stay free" applies
to the small zip too. `mknotices.py` must say that BizHawk ships without those cores and that debug symbols were removed,
because `LICENSES.txt` now calls some of these files unchanged.

## Plan

**Stage 1: smaller for everyone.** No new mechanism.
1. Remove the dead cores and strip symbols in `05-runtime.sh`; update `mknotices.py`. Add a no-ROM case that runs BizHawk on
   home-made ROMs.
2. Fix KivyMD's build date.
3. Remove old folders first in `Droidipelago.sh`, with a no-ROM case that goes from today's layers to the new ones.
4. Split `python`/`archipelago` and `bizhawk`/`libs` in `layers.py` and `check-zip.py`.
5. Test on a handheld: fresh install, update from v0.6-test, one GBA, one NES and one SNES game, the tracker, a message screen.

Result: a 200 MB full zip, and updates of about 17 MB when only Droidipelago or Archipelago changed.

**Stage 2: the small download.**
1. Split the remaining layers and mark the optional ones; move `libstdbuf.so`.
2. Add the parts column to `game_routes.py`, checked against the launcher as now.
3. Write `fetch_part.py`, the progress screen and the launcher hook. Fix the SNI wait.
4. Companion: fetch only what is wanted, show parts in "Add a game", list and remove them in Settings.
5. Have CI make and check `Droidipelago-small.zip` and list it first in the release notes. Update the player guide.
6. Test on a handheld: every row of the situations table.

Stage 2 is mostly launcher and companion work, and changes `launch.sh`, `Droidipelago.sh`, `layers.py`, `Updates.java` and
`NewGame.java`. PR #26 changed the same files and has merged, so start from `main`. `fix-dos-romcheck` and
`native-emu-bridges` should overlap little, mainly in `tools/test-norom.sh`.

Possible later: the x86 SNI is not used on a handheld (about 6 MB); PopTracker could become optional (9.8 MB); xz
would shrink what is left by roughly a fifth, if the handheld's `tar` can read it (not checked).
