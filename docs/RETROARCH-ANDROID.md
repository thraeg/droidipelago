# RetroArch for Android as the emulator for the RetroArch-based systems

Can the games Droidipelago runs in RetroArch *inside* DroidDeck (x86-64, under FEX translation) run in the
native **RetroArch for Android** app instead? The Archipelago client, the bridge and SNI would stay in the
DroidDeck session and reach the app over loopback, on RetroArch's network command port (UDP 55355), the way the
PS2 client reaches ARMSX2 over PINE (`docs/CONSOLES-TUNING.md` on the `consoles-tuning` branch, §2).

**Status (7 Dec 2026).** Source read (RetroArch 1.22.2, SNI v0.0.103), the route implemented as an option
(`RETROARCH=android`), and tested on PC against desktop RetroArch 1.22.2 and a stand-in RetroArch. **On a
handheld it is blocked: RetroArch for Android 1.22.2, the newest release, has no network command
interface at all** (see "On the handheld" below). Upstream switched it on for Android in March 2026
(commit `c9f7eb0`, "android: enable HAVE_COMMAND for network commands support"), so it is in the nightly
builds and will be in the next release. Until then the route only works with a nightly build of the app. The
RetroArch inside DroidDeck stays the default and is unchanged.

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

Not tried, because they need a build with the fix: every step of the device test plan from 2 onwards. The
nightly APK has the same package name as the retroarch.com build, so trying it means replacing the player's
RetroArch (their settings and saves stay; the app itself changes). That was not done without the owner's
say-so.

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
  a first VERSION reply, both mean the game has loaded.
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
  and pauses the game, unless the device gives each display its own focus. To check on the Thor.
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
| `network_cmd_enable` / port, written into the runtime's config | The player switches on Settings > Network > Network Commands once (in a build newer than 1.22.2; in 1.22.2 the switch does nothing, see above). The launcher cannot write the app's config (Android keeps `Android/data/<package>` from other apps). |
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
5. **The player's screen** (`msgbox.py --ask`): press Home on a one-screen handheld, open RetroArch and load the
   game from `Droidipelago/play/` with the named core (or tap the companion's button), network commands on.
   It stays up as the session's window (DroidDeck needs one for picture-in-picture) until the player answers
   Yes to "Stop playing now?".
6. **Companion** (`RetroArchStart.java`): on the Games tab, while a game runs and `retroarch-start.txt`
   exists, a "Start in RetroArch" button sends the intent above (on the main display, `setLaunchDisplayId(0)`),
   with the core path from the installed package's data folder. The manifest gains a `<queries>` entry for the
   three RetroArch packages.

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
- `tools/test-norom.sh` case I: a PS1 game file with `RETROARCH=android` takes the app route, hands over the
  disc in `Droidipelago/roms` at its Android path with `pcsx_rearmed_libretro_android.so`, starts `ra_wait.py`,
  and never starts the runtime's RetroArch.
- The companion builds (`tools/build-companion.sh`, debug key). Its button is not tried on a device yet.

Not tested: loading a game from the menu while being probed (the usual order on Android; the source says it
cannot interleave), the app itself, any intent.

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

## Recommendation

- Keep the RetroArch in DroidDeck as the default: it needs no app, no settings in another app, and keeps
  `Droidipelago/saves`.
- **Do not offer `RETROARCH=android` to players yet.** With the released app (1.22.2) it cannot work: the
  game starts, but nothing can reach it. The code can stay on this branch (or go in marked experimental, with
  the guide saying it needs a RetroArch build from 25 March 2026 or later), at no cost to the default route.
- Next step: run device test plan steps 2-8 with a nightly build, on a handheld whose owner agrees to the
  RetroArch app being replaced by the nightly; or wait for the next RetroArch release and run them then.
- If those tests pass, recommend it for **N64 and DS** if they show the expected speed gain (N64 is where DroidDeck's thunked GL costs most; melonDS DS has not been run
  in DroidDeck at all). PS1 and Genesis already reach full speed in DroidDeck; the app helps them only for
  saves kept with the player's other RetroArch games.
- Next, if the route proves itself: the companion writing the app's network-command setting and Gauntlet
  Legends' core option through RetroArch's DocumentsProvider, and the launcher starting the game itself if
  `am` turns out to be reachable from `Droidipelago.sh`.
