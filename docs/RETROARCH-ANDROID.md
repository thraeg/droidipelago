# RetroArch for Android as the emulator for the RetroArch-based systems

Can the games Droidipelago runs in RetroArch *inside* DroidDeck (x86-64, under FEX translation) run in the
native **RetroArch for Android** app instead? The Archipelago client, the bridge and SNI would stay in the
DroidDeck session and reach the app over loopback, on RetroArch's network command port (UDP 55355), the way the
PS2 client reaches ARMSX2 over PINE (`docs/CONSOLES-TUNING.md`, §2).

**Status (7 Dec 2026).** Source read (RetroArch 1.22.2, SNI v0.0.103), the route implemented as an option
(`RETROARCH=android`), tested on PC, and tried on an AYN Thor. **RetroArch for Android 1.22.2, the newest
release, has no network command interface at all**, so the route cannot work with it. Upstream switched it
on for Android in March 2026 (commit `c9f7eb0`), and **with a nightly build the route works end to end on
the Thor**: the launcher, `ra_wait.py`, the bridge and the Castlevania 64 client reached a game running in the
app and joined a solo room hosted on the handheld, and one game of each system connected the same way (see
"On the handheld" below). It also has a limit the
DroidDeck route shares: nothing keeps running with the screen off. The RetroArch inside DroidDeck stays the
default and is unchanged.

## On the handheld (AYN Thor, 7 Dec 2026)

RetroArch for Android 1.22.2 (`com.retroarch.aarch64`, built 20 Nov 2025, from retroarch.com) was already
installed. It was started with the intent the companion sends, pointing `CONFIGFILE` at a throwaway copy of its
config in a test folder, with `network_cmd_enable = "true"`. The player's own config and core options were
checksummed before the test and were identical afterwards.

- **The intent works.** The app used the given config, wrote its log into the test folder, loaded the
  Mupen64Plus-Next GLES3 core and Castlevania 64 from shared storage (`/storage/emulated/0/...`), and ran it on
  OpenGL ES 3.2 (Adreno 740). It still read the player's core remaps and system folder from
  `RetroArch/` (read only).
- **The command port never opened.** A VERSION from the DroidDeck session to `127.0.0.1:55355` was refused,
  and the app's log has no `[NetCMD]` line.
- **Why:** `pkg/android/phoenix-common/jni/Android.mk` in 1.22.2 defines `HAVE_NETWORK_CMD` but not
  `HAVE_COMMAND`. `HAVE_COMMAND` guards both `input_driver_init_command` (which opens the port) and the
  `network_cmd_enable` setting itself (`configuration.c`). The app therefore ignores the key: the player's own
  `retroarch.cfg`, written by the app, has 3,365 settings and no `network_cmd_*` among them. Settings >
  Network > Network Commands is shown in the menu, but switching it on does nothing, and it is off again at
  the next start.
- **Fixed upstream:** commit `c9f7eb0` (25 Mar 2026) adds `-DHAVE_COMMAND` for Android. Its message says it was
  tested with `READ_CORE_MEMORY` from another app. No release has been made since 1.22.2 (Nov 2025), so only
  the nightly builds from the libretro buildbot have it.

### With the nightly build (same day)

With the owner's go-ahead, the buildbot's nightly `RetroArch_aarch64.apk` (downloaded 7 Dec 2026, version code
1796670479; it still calls itself 1.22.2) was installed over the retroarch.com build. Both are signed with the
same Libretro certificate, so it installs as an update (`adb install -r`, or opening the APK): the app's config,
cores and saves stay. The player's config was checksummed before and after (unchanged). All tests used a copy of
the config with achievements and config saving off, test ROMs, and a seed generated for the test.

- **The command port opens.** The log says `[NetCMD] bringing_up_command_interface_at_port 55355`, and VERSION
  answers from Android's shell, from a native program in DroidDeck's Linux, and from inside a running DroidDeck
  session. **In this build the port opens before the game has loaded** (the NetCMD line comes before
  "Loading content file"), unlike the source reading of 1.22.2 below; `ra_wait.py`'s VERSION-only wait is what
  keeps memory reads away from a loading game.
- **N64 memory (Mupen64Plus-Next GLES3):** `READ_CORE_MEMORY 80000000` is RDRAM, word-swapped as in the Linux
  core, so the bridge's N64 table holds; `READ_CORE_RAM 0` gives the same bytes. A `WRITE_CORE_MEMORY` was
  read back and put back. The app answered about one command per frame (a 2 MB read in 8 KB pieces took 7 s).
  The other systems are in the per-system list below.
- **Castlevania 64 through the launcher**, from a separate test folder with its own runtime folder
  (`XDG_DATA_HOME`), `RETROARCH=android`, and the room's MultiServer running in the same DroidDeck session:
  the launcher patched the ROM into `play/`, wrote `play/retroarch-start.txt` and waited. The game was started
  with the intent the companion's button sends (from adb, with the test config). `ra_wait.py` saw VERSION at
  once and the game up 6 s later; the bridge opened its port; the client logged "Connected to BizHawk" and
  "Running handler for Castlevania 64" and joined the room; `ap_status.py` sent its "connected" notice to the
  app. A location sent from the room's side (a second connection checking it by name) came back to the client,
  and the app showed the client's "Archipelago: found Roast chicken" notice. adb key events reach the game
  only as gamepad keys (`input gamepad -d 0 keyevent --longpress KEYCODE_BUTTON_START`; plain key events and
  the D-pad did nothing), which got through the first menus into the game. **Not confirmed: the item arriving in
  the game's own memory** (the received-items counter stayed 0 with the pause menu open, which the key events
  could no longer close once the companion had the focus; see below).
- **RetroArch quitting and starting again:** the bridge noticed in 3 s and `ra_wait.py` in 7 s; after a new
  start both were ready again 15 s later and the client was connected again, with nothing restarted in
  DroidDeck. **Zillion's and Gauntlet Legends' own clients did not recover**: zilliandomizer's UDP socket
  (`zri/rai.py`) stays closed after RetroArch quits ("send... no connection" for good). The launcher now stops
  those clients when `ra_wait.py` removes `ra.ready` and starts them again with the next game; on the Thor,
  Zillion went from "everything connected" through "RetroArch went away" back to "everything connected" and
  rejoined the room. Side effect: on a one-screen handheld, bringing another app to the front for more than
  20 s (RetroArch pauses) restarts these two clients too; they reconnect by themselves.
- **Two screens:** with the game on the main screen and the system's focus on the second screen's launcher,
  the game kept running (RetroArch was not paused). Starting RetroArch put the DroidDeck session into
  picture-in-picture on its own, and it stayed READY (running) behind the game.
- **Speed** (the same Castlevania 64 screen in both routes, both `Droidipelago.sh` with
  `FEX_SMCHOTPAGEFAULTS=0`): the game's 60 Hz counters ran at 60 per second in both, so both emulate at full
  speed there. A counter that runs at the game's own frame rate (it matches the app's fps display, about 45)
  ran at 48 per second in the app and 25 in DroidDeck: the app drew about twice the frames. One screen only;
  no in-game comparison.
- **One game per system**, each through the launcher with `RETROARCH=android`, a seed of its own and the room
  in the session (the app started with the test config, as above):

  | System (core) | Game | Result |
  |---|---|---|
  | N64 (Mupen64Plus-Next) | Castlevania 64 | Joined the room, see above |
  | N64, own client | Gauntlet Legends | Its client logged "Connected to Retroarch" and joined the room |
  | Master System (Genesis Plus GX) | Zillion | Its client logged everything connected and joined the room |
  | PS1 (PCSX-ReARMed) | MGS: Masala Garden Salad | The disc was used where it was (no patch), the client ran its MGS handler and joined |
  | SNES (bsnes-mercury performance) through SNI | Super Metroid | SNI found the app and the client joined. The app logs "Command c07fb0 80 failed" and "fff0a0 16 failed" for SNI's ROM-area reads (SNI then sees zeros there); the game's RAM reads worked. Worth a look before SNES games are called working |
  | Genesis (Genesis Plus GX) | A Genesis test ROM, no room | `ra_wait.py` ready, RAM reads answered, RAM changing (running) |
  | DS (melonDS DS) | Castlevania: Dawn of Sorrow, no room | `ra_wait.py` ready, RAM reads answered, but the RAM did not change between samples; the core logged missing BIOS files on that handheld. The launcher would not take the ROM for a room (`patch_any.py`: this game's world lists no checksums, and the as-is fallback only applies to a single file; the same on both routes) |

  No new problem came from the app route itself in these runs; the SNI read errors and the Dawn of Sorrow ROM
  check are the two to follow up. Gameplay (items arriving in each game) was not checked beyond Castlevania 64.
- **The companion on the second screen**, open while the games above ran in the app on the main screen: its
  panel showed the running game's room as connected, with live messages, and came back by itself after the
  session was resumed. Tapping its !status button on the second screen got the room's answer and did not take
  the focus from RetroArch (the game kept running). When the companion was opened (started), it did take the
  focus, and gamepad key events sent over adb then no longer reached the game, though the game kept running;
  whether a physical controller follows the focus the same way was not checked.
- **Not tested:** Hardcore (it needs the player's RetroAchievements account), loading a game from the app's
  menu while being probed. (The companion's own button was tried later the same day: see "Then, on the Thor"
  under the device test plan.)

### Screen off (for unattended tests)

First with the Thor's lid closed:

| What was running | Screen off | Screen back on |
|---|---|---|
| RetroArch only, no DroidDeck session | RetroArch stayed the resumed app: after 10 s without answers it answered again, and the game was still running 90 s later | - |
| RetroArch in front, the DroidDeck session in picture-in-picture | The DroidDeck session is SUSPENDED at once (its programs stop: client, bridge, room). RetroArch goes to the background and does not answer at all (5 min) | RetroArch is back in front and runs; **the DroidDeck session stays SUSPENDED** (its window visible) until it is resumed (`droiddeckctl resume`, or opening DroidDeck). Then the bridge and the client reconnect by themselves |

Then with the lid open and the screen turned off over adb (`input keyevent KEYCODE_SLEEP`; Android reports
the Thor's lid as absent, so this is the screen turning off, not the lid closing), with MGS (PS1) running in the
app, joined to a room, and the companion open on the second screen: the same as the second row. The session was
SUSPENDED within 5 s and RetroArch did not answer for the 2 minutes the screen was off (a native sampler outside
the session kept asking). On waking, RetroArch was in front and answered at once while the session stayed
SUSPENDED; after `droiddeckctl resume` the bridge dropped and reconnected the client within a second, the client
joined the room again, and the "connected" notice showed in the app.

So with this route, as with the DroidDeck route, nothing runs with the screen off unless DroidDeck's background
setting for the session is changed (not done here). A long unattended test needs the screen left on.

### Back to the release build

Going back from the nightly to 1.22.2 is a downgrade, which Android allows only after uninstalling, and
uninstalling deletes the app's `Android/data` folder (its `retroarch.cfg`). Back it up first. Cores, BIOS
files, saves and core options under `RetroArch/` stay.

**The nightly rewrites the player's config the first time it runs with it** (seen when the companion's button
started it with the Thor owner's `retroarch.cfg`): about 540 new settings are added, and the stored
passwords and tokens (RetroAchievements, streaming keys) move out of `retroarch.cfg` into new
`retroarch-keychain.cfg` and `retroarch-keychain.key` next to it. A copy of `retroarch.cfg` made before
installing the nightly is therefore the one to keep for going back. (For the test the owner's files were put
back exactly as they were, from that copy.) The same run also added the game to RetroArch's history
playlist and created shader caches, as any start does.

## What the source says

### Hardcore mode does not stop it

RetroArch does **not** refuse memory writes in RetroAchievements Hardcore mode. `command_write_memory` and
`command_write_ram` (`command.c`) carry out the write, and when Hardcore is active they first call
`rcheevos_pause_hardcore()`, which switches Hardcore off for the running game (logged as "Achievements hardcore
mode disabled by WRITE_CORE_MEMORY"). Reads are never checked. So, unlike PCSX2's PINE and Dolphin's GDB stub,
nothing has to be switched off by the player: the first write from the bridge or a client turns the game into
a softcore session. The player guide says so.

### When it is safe to send commands

- RetroArch handles network commands on its **main thread**, from `input_driver_poll()`, between frames. Loading
  content also runs on the main thread, so a command that arrives while a game loads waits in the socket and is
  handled once the load is over. It cannot interleave with the core's `retro_load_game`.
- At a start with content (the launcher's `-L core rom`, or an intent with `ROM`), `retroarch_main_init` loads
  the core and the game **before** `input_driver_init_command` opens the command port. "NetCMD" in the log, and
  a first VERSION reply, both mean the game has loaded. **Not so in the Android nightly tried on the Thor:**
  its NetCMD line came before the game began loading, so a first VERSION reply does not mean the game is up.
- `VERSION` replies with a constant string and touches no core or achievements state: safe in every state.
- `READ_CORE_MEMORY` with no game (RetroArch's menu, the dummy core) answers `-1 no memory map defined`.
  `READ_CORE_RAM` calls `rcheevos_patch_address`, which (re)builds the achievements memory map from the
  running core, and answers `-1` when there is none. Seen on PC: 22 s of both in the menu, no crash.
- The crash this project saw "when probed during load" (on Thor cold starts, through SNI) is not explained by
  the source; it may have been one of the other cold-start crashes (audio set-up). The new route keeps the
  conservative order anyway: VERSION only until it has answered steadily, then one small memory read.
- `GET_STATUS` crashes the Linux 1.22.2 build in the runtime (probably because `core_info->system_id` is NULL
  with no `.info` files there; not confirmed), and it stays banned. SNI sends it only when a client asks it for device fields
  (`FetchFields`); detection uses VERSION. Nothing here sends it.

### The app pauses the game whenever it loses focus

In `input/drivers/android_input.c`, `APP_CMD_LOST_FOCUS` sets `RUNLOOP_FLAG_PAUSED | RUNLOOP_FLAG_IDLE`
unconditionally (the "pause when not active" setting does not apply on Android), and `APP_CMD_GAINED_FOCUS`
clears them. While idle the main loop still calls `input_driver_poll()` every 10 ms, so **commands are still
answered while paused**; only the game stands still. Consequences:

- RetroArch must be the focused app while playing. On a one-screen handheld that works with DroidDeck in
  picture-in-picture (PiP windows do not take focus unless touched).
- On a two-screen handheld (Thor), touching the companion or DroidDeck on the second screen moves focus there
  and pauses the game, unless the device gives each display its own focus. On the Thor it does: with the
  focus on the second screen the game kept running (see "Two screens" above). Opening the companion takes
  the focus, though, and whether a physical controller then still reaches the game was not checked.
- With no window at all (RetroArch fully in the background), what the loop does is not clear from the source.

### Starting the game from outside

`com.retroarch.browser.retroactivity.RetroActivityFuture` is exported. It takes the extras `ROM`, `LIBRETRO`
(core path), `CONFIGFILE`, `IME`, `DATADIR`, `APK`, `SDCARD`, `EXTERNAL` (RetroArch's own menu sends all of
them, `MainMenuActivity.startRetroActivity`). There is no "append config" extra, so the player's own config is
used as it is.

- An intent while RetroArch already runs the **same** game just brings it to the front.
- An intent with a **different** game (or while RetroArch shows its menu, started without a game) makes it
  `finish(); System.exit(0)`, expecting the front end to start it again. A second intent then starts the game.
  Unsaved progress of the other game is lost. The companion says so next to its button.
- Packages: `com.retroarch.aarch64` (retroarch.com, 64-bit), `com.retroarch` (Play Store), `com.retroarch.ra32`.
  Cores are `<data dir>/cores/<name>_libretro_android.so`; the N64 core is `mupen64plus_next_gles3`.
- The DroidDeck session cannot send an Android intent itself (it is a Linux system; whether `am` can be reached
  from `Droidipelago.sh`'s native side is a device check). The companion app can: it is an Android app.

### Settings the launcher sets today, and where they go now

| Today (RetroArch in DroidDeck) | With the app |
|---|---|
| `network_cmd_enable` / port, written into the runtime's config (kept on 127.0.0.1 by `build/loopback.c`) | The app's command port listens on every network, as RetroArch's does, and nothing can be preloaded into an Android app: the guide tells players to play this way on a Wi-Fi they trust and to switch Network Commands off when not using it. The player switches on Settings > Network > Network Commands once (in a build newer than 1.22.2; in 1.22.2 the switch does nothing, see above). The launcher cannot write the app's config (Android keeps `Android/data/<package>` from other apps). |
| Gauntlet Legends: `mupen64plus-CountPerOp = "1"` per game | The player sets Count Per Op to 1 in Quick Menu > Core Options once (the launcher's screen and the guide say so). The app's `RetroDocumentsProvider` might later let the companion write the `.opt` file. |
| R3 menu, L3 pause, imported look-and-feel | The player's own app settings. |
| `apmenu.lua` | BizHawk only; not involved. |
| Saves in `Droidipelago/saves` (`savesync.sh`) | Not available: the app keeps its saves in its own folders. The launcher skips save sync on this route; the guide says so. |
| Status notifications (`ap_status.py`, `SHOW_MSG`) | Unchanged: they go to the app's port. |

## How the route works (implemented, optional)

`RETROARCH=android` in `settings.conf` or the game's `.conf` file. Only games the launcher would run in
RetroArch are affected. Without the line nothing changes.

1. **`launch.sh`** sets `RA_ANDROID=1` (logged on the `== rom=... emulator=retroarch (the RetroArch app)` line)
   and skips save sync. `launch-retroarch.sh` hands over to **`launch-retroarch-android.sh`** before any of its
   own set-up, so the runtime's RetroArch is never started (and cannot hold port 55355).
2. **The game where the app can open it.** A ROM already in the player's folder (a game file's `ROM=`) is used
   where it is. A patched ROM is copied to `Droidipelago/play/<game name>.<ext>` (only when changed). A
   multi-file disc outside the folder stops with a message. The path is turned into the app's view of it
   (`/root/Storage/...` -> `/storage/emulated/0/...`; an SD card keeps `/storage/XXXX-XXXX`; `RA_ANDROID_ROOT=`
   overrides).
3. **`Droidipelago/play/retroarch-start.txt`** (`GAME=`, `ROM=`, `CORE=`, `CORE_NAME=`) for the companion.
4. **`bridge/ra_wait.py`** waits for the app's port (VERSION every 2 s; once steady for 6 s, the system's
   "ready" memory read every 3 s until it returns data) and then **writes a "NetCMD" line into
   `logs/retroarch.log`** and creates `ra.ready` (and SNI's go file). When the port closes or stays silent for
   20 s, it empties the log to one "waiting" line and starts again. Everything that waits for RetroArch today
   therefore works unchanged: the bridge (`--wait-log`, including its restart detection by the log shrinking),
   `ap_status.py` (notifications 15 s after NetCMD), Gauntlet Legends' and Zillion's clients (`ra.ready`), SNI.
   Probes: the bridge's per-system read (`systems.py`), SNES `mem:0x7e0000:2` (WRAM as SNI reads it), Zillion
   `ram:0:2`.
5. **The player's screen** (`msgbox.py --stop`): press Home on a one-screen handheld, open RetroArch and load the
   game from `Droidipelago/play/` with the named core (or tap the companion's button), network commands on.
   It stays up as the session's window (DroidDeck needs one for picture-in-picture) until the player taps
   Stop playing and then Stop on a second question. Until December 2026 it was a Yes/No "Stop playing now?",
   and the controller's A (Enter) answered Yes: a player ended a game that way by accident. Now no key does
   anything there, a tap counts only on a button once the pointer has moved, and the second question's
   default (any key, Keep playing, or no answer in 30 s) is to go back (`aputil.StopScreen`). The Dolphin,
   Azahar and ARMSX2 screens (`app_screen` in `launch.sh`) are the same; before, any tap or key ended them.
   On the AYN Thor (14 Dec 2026, the screen alone in a DroidDeck session): the controller's A, B, X, Y, Start and
   Select reach it as nothing at all, the d-pad as arrow keys, which it ignores (on the question they go back);
   A with the pointer resting on Stop playing did nothing; a drag and a tap asked, Stop then ended the session.
   It is drawn again every two minutes from `ra_wait.py --state`
   (`Droidipelago/play/retroarch-state.txt`: `STATE=waiting|answering|running`, `SINCE=`, `VERSION=`). After
   `RA_APP_WARN_AFTER` seconds (default 180) in `waiting`, it leads with "Droidipelago has not reached
   RetroArch" (Network Commands off, or 1.22.2 or older); in `answering` (VERSION answers, no game does; the
   nightlies open the port before any game), with "the core ... is probably missing" and where to get it. The
   title says "connected" once `running`.
6. **Companion** (`RetroArchStart.java`): while a game runs and `retroarch-start.txt` exists, a "▶ RetroArch"
   button that the app adds to the Running tab's bar (beside ☰; on the Games tab until 14 Dec 2026, where the
   warnings below still are) sends the intent above (on the main display, `setLaunchDisplayId(0)`),
   with the core path from the installed package's data folder. The manifest gains a `<queries>` entry for the
   three RetroArch packages. Above the button it warns when RetroArch is not installed or too old (version
   name above 1.22.2, or libretro's build-time version code at or after 25 March 2026, `FIRST_WITH_COMMANDS`;
   1.22.2 is 1763607214, the nightly tested 1796670479), and repeats the launcher's state warnings (2 minutes
   answering with no game, 3 minutes with no answer), or says it is connected. The app cannot see whether a
   core is installed (cores live in RetroArch's private data folder), hence the state-based hint.
7. **Choosing it:** the companion's Settings has "Emulator for RetroArch games" (`RETROARCH=` in
   `settings.conf`), and each game's Edit screen an Emulator section (as in Settings / Droidipelago's /
   the app; `RETROARCH=android` or `droidipelago` in `<game>.conf`, which the launcher reads after
   `settings.conf`, for patch files and game files alike).

`ra_bridge.py` also gained the same wait as an option of its own, for running it by hand against the app:
`--wait-version` (VERSION only until steady for `--settle`, default 6 s, then the memory probe) and
`--wait-file FILE` (send nothing until the file exists: a "the game is running" confirmation). `--core`
accepts Android core names (`_libretro_android.so`, `mupen64plus_next_gles3`).

## Per-system expectations

| System / game | Route | Expected | What to check on the device |
|---|---|---|---|
| N64 through the bridge (Castlevania 64) | bridge + BizHawk Client | Works: same commands; the GLES3 Mupen64Plus-Next is expected to map RDRAM at 0x80000000, word-swapped, like the Linux core | `ra_probe.py` map; byte order of a known value; fps against 55-60 in DroidDeck |
| Gauntlet Legends | own client over the port | Works if CountPerOp is set by the player | audio crackle and 57.7 fps problem of `CONSOLES-TUNING.md` §3 may simply vanish natively |
| PS1 (Metal Gear Solid) | bridge | Works: PCSX-ReARMed is the same core, with its ARM dynarec | main RAM at 0; the disc from `Droidipelago/roms` |
| Genesis | bridge | Works if the Android Genesis Plus GX exposes the same `READ_CORE_RAM` space (68K RAM, byte-swapped words) | byte order |
| DS (melonDS DS) | bridge | Works if main RAM is in the ram space as on Linux | `READ_CORE_RAM 0 16`; speed |
| Zillion (Master System, Genesis Plus GX) | own client | Works | the client's own reads |
| SNES through SNI | SNI's RetroArch driver | Same as today's SNES-in-RetroArch games (SNI already speaks these commands). Kirby's Dream Land 3 and Yoshi's Island stay on snes9x-nwa: their setup guides rule RetroArch out in general, not only under FEX. | SNI finds the app (`127.0.0.1:55355`); SNI's 120 s go time-out in `Droidipelago.sh` may run out before a player has started the app, after which SNI starts anyway and polls with VERSION (harmless by the source above) |
| GBA, GB, NES and the rest | BizHawk | not affected | - |

## Tested on PC (WSL, desktop RetroArch 1.22.2 Linux)

- `ra_wait.py` against a stand-in RetroArch (closed, menu answering `-1`, game, closed, game): VERSION only
  until steady, then one read every 3 s; "NetCMD" line and ready file once a read returns data; log emptied
  and ready file removed when the port closed; ready again after the restart. No `GET_STATUS` sent.
- `ra_bridge.py --wait-version` against the same stand-in: waits, opens its port once memory reads work,
  notices the port closing, waits again, reopens.
- Desktop RetroArch 1.22.2: started with `--menu` (no game) and probed by two watchers (N64 `READ_CORE_MEMORY
  80000000`, Genesis `READ_CORE_RAM 0`) for 22 s: both answered `-1`, RetroArch stayed up. Then Mupen64Plus-Next
  with an N64 game: both watchers went ready 4 s after VERSION first answered; RetroArch quit: both noticed at
  once (port unreachable) and the ready file was removed.
- `tools/test-norom.sh` case `retroarch-app`: a PS1 game file with `RETROARCH=android` takes the app route, hands over the
  disc in `Droidipelago/roms` at its Android path with `pcsx_rearmed_libretro_android.so`, starts `ra_wait.py`,
  and never starts the runtime's RetroArch.
- The companion builds (`tools/build-companion.sh`, debug key).

Not tested on PC: loading a game from the menu while being probed (the usual order on Android; the source
says it cannot interleave). The app itself and the companion's intent were tried on the Thor (below).

## Device test plan

In this order, each answering a question for every system at once. Nothing is sent to a game someone is
playing; test seeds and test ROMs only.

1. Is RetroArch for Android installed (`pm list packages | grep retroarch`), which version, which cores? (Ask
   before installing anything.)
2. **UDP loopback between apps:** with a game running in the app and network commands on, from the DroidDeck
   session: `python3 bridge/ra_probe.py --ask VERSION`. Then `ra_wait.py --system N64 --once`.
3. **Memory per core:** `ra_probe.py` (map scan) and `--ask "READ_CORE_RAM 0 16"` per core against a running
   game; compare with `bridge/README.md`'s table; note core versions.
4. **Focus and background:** commands still answered with DroidDeck in PiP in front of / behind RetroArch;
   game paused or running; on the Thor, touching the second screen. With RetroArch fully in the background.
5. **Load from the menu while `ra_wait.py` probes** (the worrying case): no crash over several loads.
6. **Getting the game in:** the app opens `Droidipelago/play/...` (Play Store build: storage access?); the
   companion's button starts it (same and different game, menu open); whether `am` works from the session.
7. **Castlevania 64 proof of concept:** launcher with `RETROARCH=android` into a solo room, one item in, one
   location out; fps in the same scene in both routes.
8. Hardcore: with Hardcore on, the first write shows RetroArch's "Hardcore mode disabled" and the item arrives.

Done on the Thor with a nightly (above): 1, 2, 3 (one game per system, room joined for N64, PS1, SNES and
Zillion, link only for Genesis and DS), 4 (not RetroArch fully in the background with the screen on), 6
(the companion's button in the run below), 7 up to a location coming back to the client and the frame counts.
Still open: 5, the item arriving in the game in 7 (a real player with the controller), 8, SNI's failed ROM
reads, and Dawn of Sorrow's ROM check. The DS BIOS files have since been put in the Thor's
`RetroArch/system/melonDS DS/` (a player with RetroArch set up for DS has them already), so the DS check can
be run again.

Then, on the Thor (same day, with a scratch build of the companion under its own package name, a test folder
and a test seed; `RA_APP_WARN_AFTER=60` to save time):

- **Companion choices:** Settings > "Emulator for RetroArch games" wrote `RETROARCH=android` to
  `settings.conf` and removed it again; a game's Emulator choice wrote `RETROARCH=android` or
  `RETROARCH=droidipelago` to its `.conf`, and "As in Settings" removed the line.
- **Warnings:** with Network Commands off, the state stayed `waiting` and the launcher's screen (title
  "Droidipelago cannot reach the game in RetroArch") gave the Network Commands / version warning. With a core
  that does not exist, RetroArch answered from its menu, the state went to `answering`, and the warning named
  the missing core. A normal start went to `running`; the screen's title said "connected" and the companion's
  Games tab "Droidipelago is connected to the game in RetroArch".
- **DS with the BIOS files:** melonDS DS logged the firmware and both BIOS files loaded, the intro ran at 60
  fps, main RAM changed between samples, and `READ_CORE_MEMORY 2000000` and `READ_CORE_RAM 0` returned the
  same bytes (the bridge's DS map). The earlier static sample was the game's unchanging code at the start of RAM.
- **The companion's Start in RetroArch button** started the game (from `play/`, with the named core) on the
  main screen, with the player's own config. It did not connect: that config has
  `network_cmd_enable = "false"`, which is exactly the case the warnings are for.
- **The companion's Running tab** hides the other tabs while a game runs; its menu button shows them.
- The companion's version check was not seen failing (only the nightly is installed).

## Recommendation

- Keep the RetroArch in DroidDeck as the default: it needs no app, no settings in another app, and keeps
  `Droidipelago/saves`.
- **Merge the route as experimental, off by default**, with the guide saying it needs a RetroArch nightly
  from 25 March 2026 on (or the next release). With 1.22.2 it cannot work: the game starts, but nothing can
  reach it. On the Thor with a nightly the whole chain connected, reconnected after RetroArch restarts, and
  the app drew about twice the frames of the DroidDeck route on the screen measured.
- Before recommending it: an item arriving and a location going out with a real player in Castlevania 64,
  a look at SNI's failed ROM-area reads (Super Metroid joined, but SNI saw zeros there), Dawn of Sorrow's ROM
  check in `patch_any.py` (an existing problem on both routes). Each system
  has now connected through the app once (PS1, SNES, Master System and N64 into a room; Genesis and DS link
  only).
- The screen-off result is the same for both routes, so it does not decide between them. After the screen
  comes back on, the player must open DroidDeck once, or the client stays stopped; the guide says so.
- Then, if the next tests confirm the frame-rate gain, recommend it for **N64 and DS** (N64 is where DroidDeck's thunked GL costs most; melonDS DS has not been run
  in DroidDeck at all). PS1 and Genesis already reach full speed in DroidDeck; the app helps them only for
  saves kept with the player's other RetroArch games.
- Next, if the route proves itself: the companion writing the app's network-command setting and Gauntlet
  Legends' core option through RetroArch's DocumentsProvider, and the launcher starting the game itself if
  `am` turns out to be reachable from `Droidipelago.sh`.
