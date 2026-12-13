# Archipelago games in Android-native emulators

Can the Archipelago client in DroidDeck's session talk to an Android emulator app on the same handheld, as it
does with ARMSX2? This page looks at GameCube (Dolphin), DS (WatermelonDS, and RetroArch for Android) and
3DS (Azahar).

The PS2 route is the model. ARMSX2 serves PCSX2's PINE protocol on `127.0.0.1:28011` over TCP. The Ratchet &
Clank 2 client runs in DroidDeck and reaches it through loopback. For the details, see
`docs/CONSOLES-TUNING.md` §2 on the `consoles-tuning` branch. Three findings from there apply to every route
below:

- TCP loopback between the DroidDeck session and another app works. UDP was not tested.
- RetroAchievements Hardcore mode switches the emulator's debug and IPC interfaces off. That is true of PCSX2's
  PINE, and it is also true of Dolphin's GDB stub.
- On a handheld with one screen, DroidDeck stops the session while another app is in front. Picture-in-picture
  counts as visible, so the client keeps running if DroidDeck floats.

**Status.** Research is from source read on 6 Dec 2026, covering Dolphin master and 2609b, Azahar master,
2127.1 and 2126.1, WatermelonDS master, and the clients listed below.

The PC-side code in `bridge/` was then run on Windows against the official desktop builds, with the
maintainer's own discs (6 Dec 2026):

- **Dolphin 2609b, Metroid Prime (GM8E01): the memory link works, but the stub as shipped is far too slow.**
  - The shim read the game ID, read 64 KiB in 1.8 ms, wrote a word and read it back, and answered 795 reads in
    0.28 ms (median) while the game ran.
  - With the stub connected, the unthrottled game ran at about 9 frames a second. With the stub off, it ran at
    about 346.
- **Dolphin 2609b built from source on Linux (headless, 7 Dec 2026), with and without the one-line patch:
  the patch removes the slowdown.** Details under "GameCube" below.
- **The Metroid Prime client, unchanged, through the shim, against the patched headless build (7 Dec 2026):
  an item sent from another slot arrived in the game.**
  - Archipelago 0.6.8 with `metroidprime.apworld` v0.5.0, `bridge/dme_shim` first on `PYTHONPATH`, in a test room
    on archipelago.gg. The disc was the room's patched Metroid Prime.
  - The client found the disc ("Disc Version: 0-02") and joined the room. A blind button presser on Dolphin's pipe
    controller got from the title screen into play in about 25 seconds, and the client logged "Connected to
    Metroid Prime".
  - A location in another slot that held the Thermal Visor was then checked from a script. The client wrote the
    item into the player's inventory, and reading it back from game memory showed it owned (0 -> 1). The
    starting items (Power Beam, Scan Visor) arrived the same way.
  - The game ran at 98% of full speed (58.9 frames a second) with the client attached.
- **Azahar 2127.1, A Link Between Worlds: works.**
  - `azahar_probe.py` negotiated version 2, found the game's process and read 40 KB in 0.4 ms.
  - ALBW's own client interface, unchanged (with a two-line stand-in for Archipelago's `CommonClient`),
    connected, selected the process and read memory.

**On the AYN Thor (7 Dec 2026), with stock Dolphin 2609b: a GameCube game received an item.**

- **Setup:**
  - Three of Dolphin's settings changed for the test and restored after: `GDBPort = 2345`, RetroAchievements off
    (Hardcore defaults to on and disables the stub), and the touch overlay plus speed counters on.
  - The disc was the room's patched Metroid Prime, put in Dolphin's own app folder.
  - In the DroidDeck session, a local Archipelago server ran the same seed. The unchanged Metroid Prime client
    ran with `bridge/dme_shim` first on `PYTHONPATH`. The Thor's launcher had `FEX_SMCHOTPAGEFAULTS=0` set.
- **Starting it:**
  - The client was started first. DroidDeck was then sent to picture-in-picture with Home, and kept running.
  - Dolphin was started by intent (`MainActivity --es AutoStartFile <path>`).
  - The client connected to the stub over loopback TCP and read the disc version. Taps on Dolphin's overlay got
    to play: START, A, A. The client logged "Connected to Metroid Prime" and gave the starting items.
- **The item:** a location in another slot that held a Missile Launcher was checked on the local server. The
  game's HUD showed "Missile capacity increased by 5 (CtTWW)", and the missile counter read 005/005.
- **Speed**, in the same spot at Tallon Overworld's landing site, from Dolphin's overlay:
  - With the stub connected: 93-95 % speed (56-57 frames a second, headroom "Max" 93-95 %).
  - With the stub off and the client still running: 100 % (Max 159-169 %).
  - On menus and the title screen, the stub cut Max from 328-434 % to 129-156 %.
  - So the stock stub is usable but just short of full speed in play.
- **The patched test APK, same day and same spot** (debug variant, beside the stock app, with the same settings;
  uninstalled after):
  - With the stub connected: 100 % speed, Max 163-187 % in steady play, the same as with the stub off
    (Max 167-185 %). On the title screen Max was about 310 % with the stub connected (stock: 129-156 %).
  - Short hitches remained: with the stub connected, 3 of 25 samples taken 3 s apart caught a dip (47-88 %), and
    2 of 25 in an earlier run (about 30 %). With the stub off, 0 of 25. Found and fixed in the shim since (next
    item).
  - A Missile Expansion sent from another slot arrived (005/005).
  - With the client already running, Dolphin was restarted twice; each time the shim reconnected by itself
    and the client carried on.
- **The hitches and the `E00` answers, found (Thor, patched test APK, 11 Dec 2026).** Dolphin wrote its frame
  times to a file (`LogRenderTimeToFile`), the shim timed every exchange with the stub
  (`DROIDIPELAGO_DOLPHIN_GDB_LOG`), and each case ran for two minutes at the landing site:

  | Case | VI/s | Frames over 100 ms | Stub exchanges |
  |---|---|---|---|
  | Client connected, shim as before | 58.7 | 16, in bursts about 33 s apart | 24/s, median 40 ms |
  | Client stopped (stub closed) | 59.9 | 0 | none |
  | No client, three CPU cores kept busy | 59.9 | 0 | none |
  | Shim with `TCP_QUICKACK` | 47.6 | 148 | median 0.3 ms |
  | The same, the client's writes dropped | 59.9 | 0 | median 0.3 ms |
  | The same, writes that change nothing skipped (the fix) | 59.9 | 0 (worst frame 17 ms) | median 0.3 ms |

  (An earlier version of this table gave 63 exchanges a second for the last three rows. The copied logs had been
  cut off at 256 KB; the stock runs below show about 800 exchanges per pass, a pass every 0.75 s.)

  - **Cause:** every `M` (write) packet makes the stub reset the emulated instruction cache
    (`ppc_state.iCache.Reset` in `ProcessCommands`), which throws away all of Dolphin's compiled code. A profile
    of the CPU thread (simpleperf, the debug APK) showed about half a second of recompiling after each one. The
    Metroid Prime client writes three values back about once per pass over its reads, whether or not they
    changed, so each pass cost a hitch. With the slow replies below a pass took about 33 s, hence the spacing.
  - **Slow replies:** the stub sends its `+` and its reply as two small TCP writes. Android held the reply until
    our delayed ACK of the `+`, about 40 ms per exchange. The shim now sets `TCP_QUICKACK`, which brings it to
    0.3 ms. That made the client's passes, and so the hitches, far more frequent, until the next fix.
  - **The fix, in the shim:** `write_bytes()` reads first and sends only the bytes that change. A write that
    changes nothing sends no `M`. In the last run no `M` went out in two minutes of play. An item sent from
    another slot then took four writes and arrived (missiles 005/005) with no hitch at 100 % speed.
  - **`E00` inside RAM:** the stub checks an address with the game's address translation of that moment. When
    its poll lands while the game runs an exception handler (translation off), even 0x80000000 is "not RAM".
    The shim now sends such a request again, up to 20 times, 1 ms apart. On the Thor 0-5 resends per two
    minutes were needed, and none failed.
  - Not CPU contention: the client under FEX used about a quarter of one core, and the CPU thread spent a third
    of its time in Dolphin's own frame-pacing sleep outside the bursts.
- **Stock Dolphin 2609b again, with the fixed shim (Thor, 11 Dec 2026).** Same spot and method. The stub was the
  release's own, with no patch:

  | Case | VI/s | Slowest frame |
  |---|---|---|
  | Shim before the fixes (7 Dec) | 58.1 | 436 ms; 10 frames over 100 ms |
  | Quick ACKs and no needless writes | 52.5, 52.8, 53.4 (three windows) | 38 ms |
  | The same, with the block cache | 58.6, 57.8 | 28 ms |
  | The same, turning and walking about | 59.7 | 31 ms |
  | Client frozen, still connected (what the stub alone costs) | 59.1 | 22 ms |
  | Stub off | 59.9 | 39 ms (one frame) |

  - **Why the fixed shim was slower at first:** with quick replies the Metroid Prime client's pass of 793 small
    reads took a quarter of a second instead of half a minute, and came again every 0.75 s. Half of them were
    the same one-byte check that the game is there. Every request costs the CPU thread extra `select()` waits.
  - **The block cache:** a small read fetches the 256-byte block around it, which then answers reads for 16 ms,
    about one game frame. Any write empties the cache. That left about 50 exchanges a second.
  - **Result:** 96-100 % speed with no hitches, close to what the stub alone allows. A Missile
    Expansion sent from another slot arrived (005/005).
  - **The limit that stays:** the stub's own waiting uses up the headroom (Dolphin's "Max" read 94-98 % with it
    and 133 % without, at that spot). A heavier scene or a slower handheld will drop below full speed on stock
    Dolphin where it would not with the stub off. Only the upstream change removes that.
  - Only this one area of one game was measured.
- **Late answers after a pause:** a request that timed out while Dolphin was paused left its answer to be taken
  for the next one's. The shim now counts and skips those (offline test; not tried on the handheld).
- **Seen in both runs, stock and patched (before the fixes above):**
  - Once per run, the stub answered `E00` to a read inside RAM. The shim reported it as lost, the client
    reconnected within seconds, and play went on. An item that arrived during that gap landed a few seconds late.
  - The client's link to the local server dropped and came back once or twice ("keepalive ping timeout").
- **Things learned:**
  - The picture-in-picture window covers the overlay's A button until it is dragged aside.
  - Overlay taps need a press of about 250 ms; a plain tap is too short.
  - The session's Python is x86-64 and runs under FEX: run it through `FEX` from a native shell.
  - Starting a new file writes a save to the memory card.

## Verdict

| System | What the clients speak | What the Android emulator has | Fork? | Effort | Risk |
|---|---|---|---|---|---|
| **3DS** (Azahar) | Citra/Azahar scripting RPC, UDP 45987 | **The same RPC server, built into the Android app**, with a switch in its settings | **No** | Small. The clients run unchanged; only launcher work and player instructions remain. | UDP between apps has not been tried. Each world delivers its patch differently. |
| **GameCube** (Dolphin) | `dolphin_memory_engine`, which reads another process's memory. That is impossible between Android apps. | A **GDB remote stub, compiled into the Android build**. It is switched on by `GDBPort` in `Dolphin.ini`. It answers memory reads and writes while the game runs (seen on PC). | **Not to start with.** With the shim's block cache, stock Dolphin holds 96-100 % speed on the Thor at the one spot measured, with no headroom left. On Windows and Linux the stock stub slows Dolphin badly. `build/patches/dolphin-gdbstub/` holds the fix: with it, Dolphin connected to the shim runs as fast as with the stub off (Linux build). `bridge/dme_shim` replaces the memory module, so the clients stay unchanged. | Done for Metroid Prime ("What ships for GameCube" below): a per-game settings file sets `GDBPort`, and the launcher has a Dolphin route. | The patched build is measured on x86-64 Linux and on the Thor, where it holds full speed. Stock Dolphin has no headroom with the stub on, so heavier scenes or slower handhelds may run below full speed until upstream merges the fix. |
| **DS** (WatermelonDS) | BizHawk's connector protocol, through BizHawk's melonDS | Nothing. No socket, no scripting. Its melonDS GDB stub is switched off at build time. | Yes, for WatermelonDS | Medium to large: an Android fork kept in step with upstream | High upkeep, for an emulator with a single maintainer |
| **DS** (RetroArch for Android) | as above | RetroArch's network commands, which `ra_bridge.py` already speaks, with the melonDS DS core | **No** | Small to medium. The bridge must wait for the port without RetroArch's log. | UDP between apps has not been tried. The bridge's probing must never reach a RetroArch that is still loading. |

**Recommended order:**

1. 3DS on Azahar.
2. GameCube on Dolphin through the GDB stub. Stock Dolphin will do on a handheld like the Thor; the upstream pull
   request [#15106](https://github.com/dolphin-emu/dolphin/pull/15106) gives back the headroom.
3. DS through RetroArch for Android.
4. A WatermelonDS fork, only if RetroArch's melonDS DS turns out too slow or wrong on the handheld.

**First proof of concept: 3DS** (done 11 Dec 2026: it works, see "What ships for 3DS"). On the Thor, switch on "Enable RPC Server" in Azahar's settings and start any
3DS game. In the DroidDeck session, run `python3 bridge/azahar_probe.py --read 0x00100000 16`. If it prints
the protocol version and a process list, UDP loopback between the apps works, and the ALBW and Dream Team
clients will connect.

For GameCube, the patch is proven on desktop Linux and on the Thor (test APK) and is upstream as
[dolphin-emu/dolphin#15106](https://github.com/dolphin-emu/dolphin/pull/15106). The short hitches while the client
was connected came from the client's writes and are fixed in the shim.

## The worlds and what their clients need

This list comes from the Archipelago repo, the community index (`Eijebong/Archipelago-index`) and GitHub, read
on 6 Dec 2026. Only The Wind Waker is an official world.

### GameCube: all clients use `dolphin_memory_engine`

| Game | World | Notes on the client |
|---|---|---|
| The Wind Waker | official `tww` | Checks the game ID at 0x80000000. Writes a give-item array. Polls every 0.1 s and retries every 5 s. |
| Metroid Prime | community, Electro1512/MetroidAPrime | Accepts only MEM1 addresses (0x80000000-0x81800000). Detects a closed game by probing memory. Polls every 0.5-1 s. |
| Paper Mario: TTYD | community index, jamesbrq/ArchipelagoTTYD | Ships its own build of the module, `dolphin_memory_engine_ttyd`. Edits Dolphin's per-game settings to turn on the MMU. Reads a table the patcher puts at 0x80003000. |
| Luigi's Mansion, Super Mario Sunshine, Mario Kart: Double Dash, Kirby Air Ride, Shadow the Hedgehog, Twilight Princess, Star Fox Adventures, Pokemon XD, Crazy Taxi | community | Use the module as it is: game ID check, MEM1 only, writes for items, polling every 0.1-1 s |
| Pikmin 2 | community, chpas/Pikmin2Archipelago | Unpacks its own build of the module (1.3.2) from the apworld |

What they need from the module:

- `hook`, `is_hooked`, `get_status` and `un_hook`;
- `read_bytes` and `write_bytes`, plus the big-endian typed reads and writes (`read_word` and the rest);
- `follow_pointers`.

All of it stays inside MEM1. None of the clients touches MEM2 or ARAM. None needs a read and a write to land in
the same frame, because they hand items over with "item slot empty" and "received count" handshakes.

### DS: all worlds are BizHawk Client worlds (`system = "NDS"`)

The worlds are Pokemon Platinum and HeartGold/SoulSilver (ljtpetersen), Pokemon Mystery Dungeon: Explorers of
Sky, Pokemon Black/White and Black 2/White 2, and Phantom Hourglass and Spirit Tracks (the shared
DSZeldaClient). Mario & Luigi: Bowser's Inside Story is at the research stage. Their memory needs:

- They use `Main RAM`, or `ARM9 System Bus` at absolute 0x02xxxxxx addresses.
- They read `ROM` to check the seed.
- They use `guarded_write`.
- None uses save RAM or the ARM7 domains.

`ra_bridge.py`'s NDS table already covers exactly these domains, and it passed its self-test on melonDS DS,
DeSmuME and melonDS (`bridge/README.md`).

### 3DS: the clients use the Citra/Azahar RPC, except Samus Returns

Read and, where it says so, run on 11 Dec 2026. Every one of these ends in a LayeredFS folder for
`load/mods/<title id>`, which Azahar lays over the player's own, unchanged game.

| Game | World | How the client reaches the game | How the patch becomes a mod |
|---|---|---|---|
| A Link Between Worlds | randomsalience/albw-archipelago 0.3.6 (GPL-2.0), `.apalbw` | RPC: tries version 2, then 1. Finds title 0x00040000000EC300 in the process list, then reads and writes in that process. | a patch class registered with Archipelago; its native patcher (x86-64 Linux included) writes a .zip with the mod: 407 files, 33 MB. Needs the decrypted USA game. **Runs: see "What ships for 3DS".** |
| Metroid: Samus Returns | lilDavid/AP-SamusReturns 0.4.0 (GPL-3.0), `.apmsr` | no RPC: the mod itself listens on **TCP 42069** inside the game | a registered patch class that writes the folder (USA or European game). **Stops Azahar 2127.1** (below). |
| Mario & Luigi: Dream Team | Nepply/APMLDTClient 3.1 (GPL-3.0) | RPC, the same code as ALBW | made by a separate desktop program, Pi'illomizer, from an extracted dump. The mod comes from a computer ("Mario & Luigi: Dream Team: a mod made on a computer", below). |
| Kirby: Planet Robobot | WindChill404 0.0.3 (no licence) | RPC, version 1 only | `.apkr` |
| Miitopia | Chesyon/miipelago (GPL-3.0, work in progress, no release) | RPC, version 1 only | not made yet |

**Samus Returns does not start.** With the mod, desktop Azahar 2127.1 (Windows) ends a second or two into the game,
every time, with "Read from unknown GPU address"; without the mod the game runs. It is not how Droidipelago
installs it: what the world's own patcher writes, copied in by hand, does the same. It made no difference to turn
off New 3DS mode or the CPU JIT, or to leave out `exheader.bin` or any one kind of file. It ran with `code.bin` alone,
and with everything but `romfs/maps`. Not reported upstream, and not tried with an older Azahar.

**Version trap:** Azahar 2127 raised the RPC version to 2. It answers a packet of any other version with an
**empty reply**, which was seen on 2127.1: a read comes back with no bytes, rather than timing out. Azahar
2126 and older, and Citra, accept version 1 or lower. ALBW and Dream Team try version 2 first and check that
the reply is not empty, so they work with either. Kirby: Planet Robobot and Miitopia send version 1 only, so they need Azahar 2126.x, or a
small translator.

## 3DS: Azahar for Android

**What it has.** Read in Azahar master, `1de79fa`, 6 Dec 2026:

- **It is built into the Android app.**
  - `ENABLE_SCRIPTING` (the RPC server) defaults to ON in `CMakeLists.txt`.
  - The Android Gradle build turns off only Qt, SDL and the GDB stub (`src/android/app/build.gradle.kts`).
  - The Android settings have "Enable RPC Server" (`BooleanSetting.ENABLE_RPC_SERVER`, section `Debugging`). It is
    off by default, and its description reads "Enables the RPC server on port 45987".
  - The app holds the INTERNET permission.
- **Where it listens.** The server binds UDP 45987 on every IPv4 address (`src/core/rpc/udp_server.cpp`).
  It starts when a game is loaded (`System::Load`) and stops when the game stops.
- **Packets.** Each packet is a 16-byte header (`version, id, type, size`, little-endian u32) followed by the
  data.
  - Version 2 (2127 and later) carries up to 32 KiB of data a packet. The 2126 and older protocol carries
    1 KiB, and old Citra 32 bytes.
  - Writes are allowed only into the process image, the heap, the linear heap and the New 3DS extra RAM.
  - 2127 and later have `ENABLE_SCRIPTING_SYNC` on: requests run on the emulation thread, in step with the
    core. Older versions read memory from another thread.
- **Licence.** Azahar 2127 and later is GPL-3.0-or-later per file; 2126 and older was GPL-2.0-or-later. That
  makes no difference to us: the player installs Azahar from its own release, and nothing of it ships in
  Droidipelago.

**Fork?** None needed.

**The Droidipelago side:**

- The 3DS clients are plain Python Archipelago clients. They can run in the session as the PS2 client does, and
  they need no bridge: `127.0.0.1:45987` reaches Azahar since UDP loopback between apps works
  (checked on the Thor with `bridge/azahar_probe.py`).
- `azahar_probe.py` speaks the protocol the way the clients do: it negotiates the version, lists processes,
  selects the game, and reads and writes. On a handheld it answers "can the session reach Azahar" without a
  world or a room.
- The patched game reaches Azahar as a LayeredFS mod in its user folder, which on Android is one the player picks,
  normally in shared storage: the launcher writes `load/mods/<title id>/` there ("What ships for 3DS" below).
- **Starting it.** The player starts Azahar and picks the game from its own list, as with ARMSX2. Droidipelago
  starts the client and tells the player to press Home so DroidDeck floats in picture-in-picture. On the Thor,
  the second screen can show DroidDeck or the companion instead. Azahar also needs the RPC switch turned on
  once. The RPC code has no Hardcore-mode check (checked in `rpc_server.cpp`).
- **What the player installs:** Azahar from its official release or the Play Store, version 2126 or later.
  For Kirby: Planet Robobot or Miitopia, version 2126.x, until those clients learn version 2.

## GameCube: Dolphin for Android

**What it has.** Read in Dolphin master, `6aa70b5`, 6 Dec 2026, which is the same code as 2609b:

- **GDB remote stub.**
  - `Source/Core/Core/PowerPC/GDBStub.cpp` is built into `core` on every platform, Android included.
  - `Core.cpp` starts it when `[General] GDBPort` in `Dolphin.ini` is above 0, unless RetroAchievements
    Hardcore mode is active. It listens on TCP on every address.
  - The Android app has no setting for it: no Kotlin or Java code mentions GDB.
  - The app does expose its user folder through a `DocumentsProvider`. In Android's file picker the folder
    shows up as "Dolphin", so `Config/Dolphin.ini` can be edited from outside the app with the user's
    consent.
- **Memory access while the game runs.** This is the crucial point, and it holds:
  - After a debugger connects, the stub schedules a CoreTiming event every 100,000 CPU cycles
    (`GDB_UPDATE_CYCLES`). That event runs `ProcessCommands(false)` on the CPU thread.
  - So `m` (read) and `M` (write) packets are answered while the game runs, between two of its instructions.
    That is more consistent than `dolphin_memory_engine`'s reads from another process.
  - It checks for packets about 4,900 times a second. A request waits at most about 0.2 ms of emulated time.
  - Reads are limited to RAM addresses (`HostIsRAMAddress`), and a write resets the instruction cache.
- **Its awkward parts**, all handled in `bridge/dme_shim`:
  - **Dolphin waits at boot until a debugger connects**, before the game's first instruction. `accept()`
    blocks, and the CPU starts held. The shim sends `c` on connecting. The client must therefore be running,
    or start within a short while, when the player boots the game.
  - **One connection per boot.** After `accept`, Dolphin closes the listening socket. If the shim's connection
    drops, the game has to be booted again. The shim keeps its connection for the life of the client process,
    and `un_hook()` keeps it too.
  - **A read longer than 4,998 bytes overruns the stub's reply buffer.** It sends `E01` and then carries on
    anyway. The shim reads 2,048 bytes at a time.
  - **Breakpoints and memory checks** set in Dolphin's debugger stop the CPU and send a stop packet. The shim
    answers with `c`. A player would never set them.
- **Memory watcher.** `MemoryWatcher` is a Unix datagram socket in Dolphin's user folder (`USE_MEMORYWATCHER`
  on Unix). It is read-only, and the socket sits in the app's private storage. No use to us.
- **Speed: measured. As shipped, the stub costs too much; the patch fixes it.** `ProcessCommands(false)` calls `select()` with a 20 µs timeout
  every time it runs, even when no data is waiting. It runs about 4,900 times a second, all on the emulated
  CPU's thread.
  - **Windows, Dolphin 2609b, Metroid Prime, unthrottled, same 85 s:** 29,458 vblanks with the stub off
    (about 346 a second, 5.8 times full speed). With the stub connected, 789 vblanks (about 9 a second, roughly
    15 % of full speed). The shim's own reads, ten a second, cost nothing next to that.
  - **Linux (WSL), the same `select()` call on its own:**

    | Timeout | Cost of one call | Cost per emulated second |
    |---|---|---|
    | 20 µs | 90 µs | 436 ms |
    | 0 | 0.2 µs | 1 ms |

    Android's kernel is Linux, so on the handheld the stub as shipped would eat nearly half of the CPU thread's
    time. Dolphin there is already near its limit.
  - **The fix is one line:** a zero timeout in `IsDataAvailable`.
    - `build/patches/dolphin-gdbstub/0001-GDBStub-poll-without-sleeping.patch` holds it.
    - Side effect: while a debugger holds the CPU (the moment at boot, or a breakpoint), the stub's wait loop
      spins instead of sleeping. That does not matter for our use.
    - **For upstream** (8 Dec 2026): `upstream-master.patch` in the same folder is a narrower form, made on
      Dolphin master. Checking for packets never waits; while the debugger holds the CPU, the command loop sleeps
      1 ms between checks, so nothing spins. After review it uses `poll()`, retried on `EINTR`.
      - On master in the Linux build: stock fell to 34-45 % of its stub-off speed with the shim connected. The
        patched build stayed within 15 % of its own.
      - Submitted by the maintainer on 11 Dec 2026 as
        [dolphin-emu/dolphin#15106](https://github.com/dolphin-emu/dolphin/pull/15106).
        `UPSTREAM-PR.md` there has the draft it started from. It also covers Dolphin's rules: they accept pull
        requests from humans only. A pull request an AI agent submits is closed, and AI help must be disclosed
        with 🤖 in the commit and the title. So the maintainer submits it, or nobody does.
  - **Measured in a real build (7 Dec 2026).** Dolphin 2609b was built from source as `dolphin-emu-nogui`
    in a separate Ubuntu 24.04 chroot in WSL, with the Null video backend, HLE audio off and the speed
    limit off. Metroid Prime ran from a local copy of the disc, about 120 s per run, with `dolphin_probe.py`
    polling ten times a second while connected.
    - Speed was counted by a one-line counter added to both builds, measurement only and not part of the
      patch: a timestamp every 600 vblanks.
    - Full speed is 59.94 vblanks a second.

    | Build | Stub | Vblanks a second | Share of full speed |
    |---|---|---|---|
    | stock | off | 329 | 548 % |
    | stock | connected | 96 and 93 (two runs; a third stalled at boot, 600 vblanks in 2 minutes) | about 155 % |
    | patched | off | 331 | 551 % |
    | patched | connected | 327 and 316 (two runs) | about 535 % |

    - **Stock:** the stub cost about 70 % of the speed. That matches the micro-benchmark: 0.18 s of
      emulation plus 0.44 s of `select()` per emulated second.
    - **Patched:** the stub costs 1-4 %.
    - **Reads:** answered in 0.18-0.20 ms (median) in both builds, and the write and read-back passed.
    - **On the handheld (Thor, stock Android Dolphin):** the stub cost less than on desktop, but enough: Metroid
      Prime's landing site ran at 93-95 % with it, 100 % (Max about 165 %) without it. Windows lost far more
      (about 15 % of full speed) because its `select()` does not honour a 20 µs wait.
    - **On the handheld, patched test APK:** 100 %, Max 163-187 %, the same as with the stub off. Its short
      hitches came from the client's writes and are fixed in the shim. See Status.

**Fork?** Not for the transport, but yes for speed, until upstream merges the patch:

- **Licence:** Dolphin is GPL-2.0-or-later. A forked APK must come with its source and stay free. That fits
  "free, must stay free".
- **Build:** Dolphin's Android build is Gradle with CMake, and its CI builds APKs. The fork would be one small
  patch on a release tag, built in a GitHub Action.
- **Installing it:** a fork must use another application id, say `…dolphinemu.droidipelago`, so it installs
  next to stock Dolphin, with its own settings and user folder.
- **Upkeep:** rebase one line per Dolphin release. An upstream pull request makes the fork unnecessary.

**The Droidipelago side, `bridge/dme_shim/dolphin_memory_engine`.** This is a stand-in for the module, written
in pure Python with no compiled parts. It has the same functions and `DolphinStatus` values, and the same
big-endian typed reads and writes. It talks to the stub at `DROIDIPELAGO_DOLPHIN_GDB` (default
`127.0.0.1:2345`).

- **Plain clients.** Put `bridge/dme_shim` first on `PYTHONPATH` and the clients import it instead of the real
  module. The apworlds stay unchanged. This also removes the native module from the session: it was a compiled
  wheel, and under FEX it cannot find the emulator anyway (`CONSOLES-TUNING.md`).
- **Clients that bring their own build** import another name (TTYD: `dolphin_memory_engine_ttyd`), or put their
  copy first on `sys.path`, drop the module from `sys.modules` and import it again (Pikmin 2, 1.3.2 unpacked to
  the temp folder). `bridge/dme_shim/sitecustomize.py` handles both: Python runs it at startup because the
  folder is on `PYTHONPATH`, and it puts a finder first on `sys.meta_path` that answers every top-level
  `dolphin_memory_engine*` import with one and the same shim module. A second copy would open a second
  connection, which Dolphin refuses. Tested offline (`test_native_probes.py`, both clients' import steps
  copied from their source); not yet run with either game.
- **TTYD** also edits Dolphin's per-game settings file, to turn the MMU on. Dolphin for Android keeps that file
  in its own storage, so the player would make the change by hand, or through the companion.
- **Tests:**
  - `bridge/dolphin_probe.py` hooks, prints the game ID, times a 64 KiB read, writes and reads back a scratch
    word (0x80001800, the cheat-handler area), then polls for N seconds and reports the read times.
  - `bridge/test_native_probes.py` runs the shim against a stand-in stub that copies the source's behaviour:
    the CPU held until `c`, one accept, `+` acks, `E00` outside RAM, upper-case hex. It passes.
  - The probe also ran against real Dolphin 2609b (see Status). That run caught one bug, fixed since: Dolphin
    sends upper-case hex, so a data reply can begin with `E`, and the shim had taken it for an error.
- **Starting it.** The order is reversed from PS2. The client, with the shim, must be up when the game boots,
  because Dolphin waits for it at boot:
  1. Droidipelago starts the client in the session.
  2. The player presses Home, so DroidDeck floats.
  3. The player starts the game from Dolphin's library.
  4. The shim connects when the client first calls `hook()`. The clients retry every few seconds, and Dolphin
     shows a black screen until then.
  5. If the client process restarts, the game has to be booted again. Droidipelago's message must say so.
- **Turning the stub on.** The player adds `GDBPort = 2345` under `[General]` in `Config/Dolphin.ini`, either
  in the "Dolphin" folder of a file manager that uses Android's file picker, or by importing a prepared user
  data zip (Settings > User Data > Import). They also switch off Hardcore mode.
  - The companion app could do the edit itself: open the file through `ACTION_OPEN_DOCUMENT` on Dolphin's
    provider, with the player picking it once, and write the line.
  - Dolphin's settings screens rewrite `Dolphin.ini` but keep keys they know, and `GDBPort` is one of them. Check
    this on the device.
- **Patched discs.** The Wind Waker's wwrando and Metroid Prime's randomprime run in the session. They write the
  patched ISO into the shared Droidipelago folder, which the player adds to Dolphin's game folders once.

## DS: WatermelonDS, or RetroArch for Android

**WatermelonDS.** SapphireRhodonite/WatermelonDS, GPL-3.0, master of 5 Dec 2026. It is a fork of
rafaelvcaetano/melonDS-android, and its core is `melonDS-android-lib`.

- **What it has:** nothing usable. There is no socket, scripting or memory interface for another app.
  `app/CMakeLists.txt` sets `ENABLE_GDBSTUB OFF`.
- **melonDS's own GDB stub, if switched on:**
  - It lives in `src/debug/GdbStub.cpp` and is polled from the ARM interpreter's instruction loop.
  - It must be on per CPU, with a port setting, and the Android frontend has neither the setting nor the UI.
  - It belongs to the interpreter. On Android the JIT carries the speed, so the stub would cost a lot.
- **A fork would be better off adding its own small server.** Once per frame, after `NDS::RunFrame`, it would
  handle a loopback socket that reads and writes main RAM (and the ROM header).
  - **Our side.** The simplest protocol to copy is RetroArch's own `READ_CORE_RAM` and `WRITE_CORE_RAM` text
    commands over UDP 55355. `ra_bridge.py` already maps the NDS domains onto that "ram" space, so it would
    need no change at all.
  - **Size.** About 200 lines of C++ in the frontend's emulator loop, plus a settings toggle in Kotlin.
- **Licence:** GPL-3.0. The source goes with the APK, and the fork stays free.
- **Build:** Gradle with CMake, with submodules: melonDS-android-lib, oboe, faad2, enet and zstd.
  Signing and a separate application id let the fork install next to the stock build.
- **Upkeep:** this is the weak point. WatermelonDS is a fork of a fork, maintained by one person, and it
  changes often. Rebasing a frontend patch on every release is ongoing work for us. An upstream pull request to
  melonDS-android is more likely to stick than one to WatermelonDS.

**RetroArch for Android needs no fork, and it is installed on the handhelds already:**

- It has the same network commands as the PC build, and the melonDS DS core for arm64.
- `ra_bridge.py` with its NDS table works unchanged, apart from how it waits for RetroArch:
  - It cannot watch `retroarch.log`, since the Android app's log is not reachable.
  - It must not probe RetroArch while a game is loading, because that has crashed RetroArch.
  - Safest is to wait for the player to say the game is running, through the panel or companion, or to poll
    with `VERSION` only after a fixed delay. Test which one RetroArch for Android 1.22 tolerates.
- The same route would also take the x86 translation cost off the PS1, N64 and Genesis games the bridge
  already serves.
- What has to be checked on the device:
  - UDP loopback between the apps;
  - that the core answers `READ_CORE_RAM`;
  - that RetroArch keeps running while DroidDeck floats.

## How the player would run any of these

| Step | 3DS | GameCube | DS (RetroArch) |
|---|---|---|---|
| Once, in the emulator | Switch on "Enable RPC Server" | Copy the game's settings file, which Droidipelago writes, into Dolphin's GameSettings folder ("What ships for GameCube" below). Add the disc's folder to the game list. | Switch on Network Commands. Leave the port at 55355. |
| Each play | Start the game in Azahar, then start the client in Droidipelago (either order) | Start Droidipelago (client) first, then the game in Dolphin | Start the game in RetroArch, then Droidipelago (bridge and client) |
| One screen | Home, so DroidDeck floats in picture-in-picture | same | same |
| Two screens (Thor) | DroidDeck or the companion on the second screen | same | same |

**DroidDeck must not be paused.** It pauses when another app comes to the front, and the client with it. Every
start screen and player guide section for a game in another app must say how to prevent that: press Home so
DroidDeck floats in picture-in-picture and leave that window open, or set its Background behavior to Never once
(Steam tab > Options > Session). The ARMSX2, Dolphin and RetroArch app screens say so, and the player guide has a section
for it ("Keep DroidDeck running behind another app"); the Azahar screen says so too.

What the companion could do:

- copy the game's settings file into Dolphin's folder through Android's file picker;
- show "waiting for the emulator" and "connected" from the panel's state, while DroidDeck floats;
- later, launch the emulator with an intent. Dolphin's `EmulationActivity` takes game paths as an extra,
  but whether another app may start it was not checked, nor Azahar's
  equivalent. It is not possible for ARMSX2, which only boots from its library.

## What is in `bridge/` for this

| File | What it is | Tested |
|---|---|---|
| `dme_shim/dolphin_memory_engine/__init__.py` | stand-in for the memory module, over Dolphin's GDB stub | stand-in stub; Metroid Prime in desktop Dolphin 2609b (Windows), and in stock 2609b on the Thor |
| `dolphin_probe.py` | hook, game ID, read/write round trip and read-time check | the same |
| `azahar_probe.py` | Azahar/Citra RPC probe: version negotiation, process list, read and write | stand-in; desktop Azahar 2127.1 with ALBW (Windows); Azahar 2127.1 on the Thor |
| `test_native_probes.py` | the offline tests with the stand-ins | passes (Python 3.14, Windows) |
| `../build/patches/dolphin-gdbstub/` | the small Dolphin fix for the stub's speed | built into Dolphin 2609b (headless, x86-64 Linux) and as a test APK on the Thor, and measured |

Tested: the Metroid Prime client through the shim receiving an item, on PC and on the Thor with stock Dolphin
(see Status); ALBW's client in a room, on PC and on the Thor (below). Not tested: anything DS on a handheld.

Of these, `05-runtime.sh` puts only `dme_shim/` in the download.

## What ships for GameCube

The launcher route for games whose client uses `dolphin_memory_engine`, on stock Dolphin:

- **Which games.** `build/files/gamecube.py` looks in the world's files for the game's name and for
  `dolphin_memory_engine`. `patch_any.py` hands those patch files to it; `launch.sh` then sets `EMU=dolphin`.
- **The folders** are as for PS2: the original disc in `Droidipelago/roms`, the disc changed for the room in
  `Droidipelago/patched_games/gamecube` or the folder `GC_FOLDER` names.
- **The disc** is made by the world's own code. Nothing in `gamecube.py` is about one game; Metroid Prime and Paper
  Mario: The Thousand-Year Door are the ones it was tried with. The worlds share two mechanisms:
  - A patch class registered with Archipelago whose `result_file_ending` is a disc. Read in the source of Paper
    Mario: The Thousand-Year Door, Super Mario Sunshine, Luigi's Mansion and Mario Party 7. (The middle two take the
    patch file instead of the target in `patch()`, and download their libraries on first use.)
  - A `patch_and_run_game` function in the client, which writes the disc beside the patch file and starts it:
    Metroid Prime and Battle for Bikini Bottom. `gamecube.py` calls it with `run_game` replaced.

  The original is found by the game ids the world's code names. An md5 in the world's settings (`md5s`) has to match, as
  Archipelago itself demands. The `hash` of a patch class only picks between several discs: The Thousand-Year Door's is
  not that of a clean US disc, and the world checks the disc's program itself. The disc has to be a plain `.iso`, so for
  a compressed one the message says how to convert it in Dolphin.
- **A disc made on a computer** works for every game. It goes in the same folder as the ones made here, under the
  patch file's name, as `.iso` or `.rvz`, and is used as it is. It is the only way for The Wind Waker (a separate
  program makes its discs) and for a world with neither mechanism, such as Pikmin 2.
- **Memory.** Metroid Prime's patcher maps the whole 1.4 GB disc and fills the write cache with the new one. On the
  Thor, Android then stopped DroidDeck for low memory a third of the way through. `_Memory` in `gamecube.py` gives the
  pages back from a thread while any patcher runs: 1426 MB at the peak became 600 MB on PC. A world that reads the
  whole disc into memory itself (Mario Party 7) is not helped by this.
- **`GDBPort`, for one game only.** With the stub on, Dolphin holds a game at a black screen until a client
  connects. In `Dolphin.ini` the setting would do that to every game. `launch-dolphin.sh` instead writes
  `Droidipelago/patched_games/gamecube/<game id>.ini`, which sets `GDBPort` and turns RetroAchievements Hardcore mode off, and the
  player copies it once into Dolphin's `GameSettings` folder. Android's Files app can open that folder; other apps
  cannot.
- **Dolphin settings a game needs.** If the world's setup guide has a block of settings for Dolphin's `[Core]` section,
  its on/off lines go into the same file (`core_settings()` in `gamecube.py`). The Thousand-Year Door needs dual core
  off; other games keep Dolphin's faster default. A player who copied the file before has to copy it again.
- **The client** is the world's own, started as before with `dme_shim/` on `PYTHONPATH`. The shim writes "up" or
  "down" to the file `DROIDIPELAGO_DOLPHIN_STATE` names, from which the companion page gets its messages.
- **Staying in the room** (`stay_in_room()` in `run_client.py`). Many of these clients leave the room whenever they do
  not find the game. Called while the room connection is being made, Archipelago's `disconnect()` waits for that
  connection to end, which it does not: The Thousand-Year Door's client looked for the game once and never again, and
  Dolphin would have stayed at its black screen. Read in the source, The Wind Waker, Battle for Bikini Bottom, Melee and
  Mario Party 7 do the same. While the game cannot be reached, `disconnect()` now does nothing, except for `/connect` and
  `/disconnect`. Tested on PC with the real clients: The Thousand-Year Door's found a fake Dolphin that appeared 30
  seconds late, and again after it had gone and come back, without leaving the room; The Wind Waker's keeps looking;
  Metroid Prime's, which never leaves the room, works as before.

Played from start to finish on the Thor (11 Dec 2026), with stock Dolphin 2609b, Metroid Prime and a local
room: the disc was made there, the settings file copied with the Files app and the folder added in Dolphin.

- The game waited at the black screen while DroidDeck was paused, and started by itself when it was resumed.
- A Missile Expansion sent from another slot arrived ("Missile capacity increased by 5 (CtTWW)") and could be fired.
- After the game was closed and started again, the client connected again without a restart of Droidipelago.
- Tapping the start screen ended the session.

That run did not measure speed, send a check out of the game, or last longer than a few minutes. Its disc was made by an
earlier, Metroid Prime-only version of `gamecube.py`. The general one was then run on the same Thor (runtime
`3fe4904112a273d1`, same day): the disc was made in under 20 seconds in `patched_games/gamecube`, a second start used
it again, and stock Dolphin ran it to the title screen (opened with Open File) with the client connected. No item was
sent in that run. DroidDeck was stopped for low memory once before that, seconds after 1.5 GB had been copied to the
handheld and before any disc was being made.

A ready-made disc was tested on PC only (Metroid Prime's, in `patch_any.py`). `tools/test-gamecube.py` covers both
mechanisms with made-up worlds and discs.

**Paper Mario: The Thousand-Year Door on the Thor (11 Dec 2026)**, community world 0.15.0, US disc, stock Dolphin
2609b, a local room, runtime `0acc82c6183578f1`:

- The disc was made on the handheld, the settings file was written with the game's `[Core]` lines, and the client
  connected. Starting a new file sent a check out of the game ("Goombella"). Two items sent from another slot arrived
  and were shown in the game. After a restart of the game from an older save, the missing item was given again.
- **Dual core.** With Dolphin's default (on), the game stopped with a graphics warning before the title screen in 4 of 4
  starts without our connection and 3 of 6 with it. With it off, 0 of 5. So the connection is not the cause.
- **Speed**, in Rogueport, from Android's count of frames shown:

  | Case | Frames a second |
  |---|---|
  | No connection (with or without the MMU setting) | 60 |
  | Connected, client frozen: standing, walking | 49, 52 |
  | Connected, client running: standing | 47-48 |
  | Connected, client running: walking | 25 |
  | The same in a room made with `multiplayer: false`: standing, walking | 46-48, 49 |

  - The stock stub costs the first step, as with Metroid Prime; only the upstream change can remove it (not measured
    with this game).
  - Walking halves what is left because this world shows other players in the game. Its client reads the footsteps
    from a ring in memory and writes one byte back about twice a second, and every write throws away Dolphin's compiled
    code. The byte does change, so the shim cannot skip it. The world's `multiplayer` option, on by default, turns
    that off; it has to be chosen before the room is made.
- The first start ended with Android closing Dolphin and DroidDeck for low memory. The next part has the likely cause.
- After those starts, Dolphin's RetroAchievements sign-in was empty and the player has to sign in again. The cause was not
  found; many starts in an hour may have to do with it.

**Memory when the game starts (12 Dec 2026)**, Metroid Prime on the Thor, stock Dolphin 2609b, a local room with its server
on a PC. Dolphin needs a lot of memory within seconds. About 4 GB counted as available, but often only 100 to 200 MB was
free; the rest was mostly copies of files, which Android could not give up that fast, so it closed apps instead.
`free_memory.py` now runs before the start screen appears: it takes memory in small steps until 1.3 GB is free and gives
it back. Each start below was a fresh start of Droidipelago, with Dolphin opened within seconds of the start screen:

| | DroidDeck's session kept | Starts in which Android closed any app |
|---|---|---|
| Without it (4 with runtime `fe304f771bfa4afc`, 6 with the new one and this step switched off) | 7 of 10 | 7 of 10 |
| With it (runtime `efa6ed1cb4d862b0`) | 7 of 7 | 0 of 7 |

- Twelve of the starts alternated between without and with, after reading the disc twice to fill the file cache. The
  lost sessions were scattered, so a single good start says little.
- Dolphin itself kept running each time; without the session, nothing is sent or received.
- **Sleep.** After 75 seconds asleep DroidDeck stayed "Suspended" until its play button was tapped. The connection to the
  game was still there and the room was joined again. No item was sent in this test. The start screens and the guide say what to do.
- **PS2 games are untested here**: there was no PS2 game on the handheld. `launch-armsx2.sh` does not free memory.

Not tried: The Thousand-Year Door's European and Japanese discs, and another handheld. With Metroid Prime, RetroAchievements was on in Dolphin, with Hardcore at its
default (on), so the settings file's Hardcore line was needed and worked.

## What ships for 3DS

The launcher route for A Link Between Worlds (ALBW), on stock Azahar. `build/files/azahar.py` does the work and its
`GAMES` table names the games; a patch file for another 3DS game gets a message that it cannot be played yet.

- **The player's game** stays one file, used by both Azahar and the patcher: in `Droidipelago/roms` or the folder
  `N3DS_FOLDER` names. These worlds give no checksum, so it is found by the title id in the card image's header, which
  also shows an encrypted, shortened or compressed copy before the patcher fails on it.
- **The mod** is made by the world's own patch class under `patch_any.py` (7 seconds and 442 MB at the peak on PC) and kept as a
  .zip in the launcher's data folder.
- **Installing it** happens at every start, since Azahar has room for one mod per game: `azahar.py install` finds the
  user folder (`config/config.ini` beside `nand`, `sdmc`, `sysdata` or `gpu_drivers`, up to two folders deep in shared storage, or
  `AZAHAR_FOLDER`), and replaces a mod of its own from another room, known by a `droidipelago.txt` in it. A mod the
  player put there is renamed to `<title id>.kept1`.
- **Azahar must be opened afresh after a new mod.** On Android it lists a folder once and remembers that for the life of
  the app (`DocumentsTree`), so the start screen asks for that only when the mod is new.
- **The RPC switch** is read from `config.ini` (`enable_rpc_server`), and the start screen asks for it only when it is off.
- **What the player is told while playing** comes from `azahar.py watch`: the client's log says connected, lost or "not
  patched", and the RPC process list tells a closed Azahar, another game, and the right game that the client has not
  reached (an old `.apworld` with a new Azahar, say) apart.
- **The .apworld unpacks 75 MB into the temporary folder** each time Archipelago loads, for any game, and leaves it when
  it is stopped. The launcher removes those folders at the next start.

Tested on PC (11 Dec 2026): the launcher and client in a Linux session, desktop Azahar 2127.1 on Windows with the RPC
packets relayed between them, and a local room. The randomized game started at 100 % speed and kept it with the client
connected; a check was sent ("Ravio's Gift") and rupees arrived. The client connected again after the game was closed and
started again, and after the client itself was killed. The messages for another game, for the game without the mod and
for an Azahar that does not answer for three minutes appeared as they should.
`tools/test-azahar.py` and the `n3ds-` cases of `tools/test-norom.sh` cover the rest with made-up games.

**On the AYN Thor (11 Dec 2026), with stock Azahar 2127.1 (the "vanilla" build): ALBW played through the route.** The
download itself was used, in a folder and data folder of its own, with a local room reached over USB, and two seeds
one after the other. Azahar's touch buttons were pressed over adb.

- `azahar_probe.py`, run from DroidDeck's Linux, reached Azahar over UDP loopback: version 2, the process list, and a
  read in 0.4 ms. No relay is needed.
- From the tile to the "Play in Azahar" screen took about 50 seconds, with the runtime unpacked and the mod made.
- The folder was found, the mod loaded after Azahar was opened afresh, and a new file started in Ravio's shop. "Ravio's
  Gift" was sent to the room; rupees sent by another slot arrived and showed on the counter, also those sent while
  Azahar was closed, once and not twice.
- 59.8 frames a second (displayed frames counted over 10 seconds, three times) with the client connected, and the same
  after 13 minutes with DroidDeck in its small window.
- The second room replaced the first one's mod. The first room's file was refused ("created for a different
  multiworld") and got nothing.
- Pressing the Droidipelago screen ended the session.

What it showed, and what was changed:

- **A lost room connection used to end the game for good.** ALBW's client reads the player's name from the game once;
  Archipelago forgets it whenever the connection to the room ends or cannot be made, and the client then waits for it
  for ever. `read_game_again()` in `run_client.py` makes the client look for the game anew each time the room asks who
  is playing. Tried by stopping the room in mid-game and starting it again: the client was back within a minute and the
  next item arrived. (Worth reporting upstream.)
- **A fresh user folder** holds only `config`, `gpu_drivers` and `log`, and a switch nobody has touched is written
  with no value (`enable_rpc_server = `). Both are understood now.
- **Android closed Azahar once**, four seconds into the first start after patching, together with some twenty
  background apps (exit reason LOW_MEMORY, on this 8 GB handheld with about 2.5 GB counted as available). Starting the
  game again worked, and it did not happen with the second seed. (See 12 Dec below.)
- **DroidDeck's small window covers Azahar's A button.** Dragged partly off the side of the screen it stays there and
  the session keeps running; the guide and the screen say so.
- Azahar for Android leaves the frame counters in its RPC answer empty, so the speed cannot be read from there.
- **The companion's 3DS pages** were tried on an Android 16 emulator on a PC: both folder settings are written to
  `settings.conf` (a path with a space too) and leave it when cleared, and a game's page asks for the player's `.3ds`
  or `.cci` file. It used to ask for a `.zip`, the ending of the mod the patch makes, and to offer RetroArch.

**Second round on the Thor (12 Dec 2026)**, the same game and a local room, a little over two hours:

- **Android closed DroidDeck's session as the game started**, with 30 to 40 other processes: 5 of 6 starts made within
  seconds of Droidipelago's own, also after a wait of 30 seconds, but not after 90. Azahar takes about 1 GB within two
  seconds. Almost 4 GB counted as available, but only some 100 MB was free; the rest was mostly copies of files, which
  Android could not give up that fast. Dropping our own files from that cache did not help. Taking 1.3 GB in small
  steps and giving it back before the player gets to Azahar fixed it: 9 of 9 starts kept the session and closed no app,
  the last of them a first start with a new mod (runtime `f08810ac124a9e7d`, where this was `make_room()` in
  `azahar.py`). The same method is now `free_memory.py`, shared with the Dolphin route and run before the start screen;
  that form was not run on the Thor for 3DS.
- **The same happens with Dolphin.** Metroid Prime's disc was made with the merged build, Dolphin started it and the
  client connected, and then the session was closed in the same way. After `make_room()` was run by hand, the second
  start kept it. `launch-dolphin.sh` now runs `free_memory.py` ("Memory when the game starts" above).
- **Sleep.** The handheld was put to sleep during play for 1 and for 10 minutes. Azahar carried on at once, but DroidDeck
  stays paused in its small window ("Suspended") until it is opened and its play button tapped; nothing arrives before
  that. Then the room was joined again by itself, the game again when Azahar was back in front, and the item sent in
  the meantime arrived once. While DroidDeck is in front Azahar does not answer, so the page says that the connection
  has stopped until the player goes back. The start screen and the guide say what to do.
- **40 minutes with the game running and the screen on**, Link standing still: 59.8 to 59.9 frames a second in all nine
  measurements, memory level, battery at 30 C or less, the client connected at each one. Three items were sent in the
  first ten minutes and arrived; none was sent after that.
- **The handheld's own buttons:** Settings > Gamepad > Auto-Map Controller sets all of them with one press. Stick, d-pad, A,
  B, Start and Select were used in the game, as events sent to the controller's device over adb. Azahar keeps the
  mapping outside `config.ini`.

**A room on archipelago.gg (12 Dec 2026, evening)**, same handheld, runtime `f08810ac124a9e7d`: a fresh two-player
test multiworld uploaded to the website. The game was patched, joined the room, and on a new file Ravio's Gift was sent
from the game while an item sent by the other slot arrived (the counter went from 20 to 120). 59.8 frames a second. Android
closed two idle apps for memory as the DroidDeck session started; Azahar and the session were not affected.

**Not tested:** long active play, the buttons pressed by hand, DroidDeck's Background behavior set to Never, and
any other handheld.

### Mario & Luigi: Dream Team: a mod made on a computer

Dream Team has no patch file. The world (Pi'illomizer's `mldt.apworld`, 0.1.4; `world_version` 0.1.3) writes a
`AP_<seed>_P<n>_<name>.bin` into the multiworld's .zip, and Pi'illomizer, a desktop program, makes the mod from that
and a dump of the game (RomFS plus ExeFS/code.bin). So the player makes it on a computer and copies it over:

- **A game file names the game**: `GAME=dreamteam` with `SLOT=`, `SERVER=` and optionally `ROOM=`. In `launch.sh` that
  sets `MODGAME` (and clears `PCGAME`: it is not a PC game). The value and the client's names are in `azahar.py`'s
  `GAMES` (`game_file`, `client`) and in `game_routes.py`'s `AZAHAR_GAMES`.
- **The mod is in `Droidipelago/mods/3ds`**, a folder named after the title id (`00040000000D5A00` USA,
  `00040000000D9000` Europe) or a .zip of it (with the folder in it, or RomFS and ExeFS at the top). `azahar.py find`
  takes the folder of exactly that name first, then the newest, which also takes `00040000000D5A00-ap0x0`, the name
  Pi'illomizer gives when the folder exists already. `mods/` is meant to hold other systems' mods later.
- **Installing it** is the same `azahar.py install` as for ALBW: it replaces an earlier room's mod and keeps the
  player's own as `.kept1`. Pi'illomizer writes `RomFS` and `ExeFS`; Azahar looks for `romfs/` and `exefs/`
  (`ncch_container.cpp`), which Windows does not mind and Azahar for Android, reading through document storage, may
  well, so the copy is renamed to lower case. The player's folder in `mods/3ds` is left as it is.
- **The mod is the size of the game**: Pi'illomizer copies the whole dump and changes only what it needs (858 MB, of
  which 9 files, `code.bin`, `FEvent.dat`, `FMapDat.dat` and the `FMes` files, differed in the test). The install copies it all,
  with a screen while it does (it prints `copying:` above 100 MB). Copying only the changed files would need the
  player's own game to compare with, or Pi'illomizer to write only those.
- **Nothing ties the mod to the room**: the client checks only the game's code header, not the seed. So the install
  notes in `droidipelago.txt` which slot and room (or server) the mod was put there for; when the very same folder
  comes back with another one, the start screen asks the player to check, once.
- **The client is found by its name** (`run_client.py --component "A|B"`), since it registers no patch file:
  "Mario & Luigi Dream Team Client. Nightly Version" (`mldtclient.apworld`, Nepply/APMLDTClient 3.1, a newer copy) if
  installed, else "Mario & Luigi Dream Team Client" (in `mldt.apworld`; the released 0.1.4 file has it, beside a
  BizHawk client for 3DS that is not used here). Both read the slot name from Archipelago's usual question, which
  `AP_SLOT` answers. `azahar.py find` stops with a message when no installed world registers the client.
- `GAME=meritous`'s branch, the PC games' `case`, is untouched; the branch for `MODGAME` sits beside it.

Tested on PC (12 Dec 2026): a two-player local room (Dream Team and APQuest) generated with the released
`mldt.apworld` 0.1.4 on the runtime's Archipelago 0.6.8; the game dumped from a USA cartridge copy (Rev 1, code.bin
version 1.1); Pi'illomizer 0.1.4 from source with its default settings and the room's .bin, 52 seconds; the folder in
portable desktop Azahar 2127.1 on Windows; the client started with `run_client.py --component` in a Linux session,
with Azahar's RPC packets relayed. Azahar ran the mod (the changed `code.bin` bytes read back from memory over RPC), the
client chose the USA process, matched the code header and joined the room as the slot. With a loaded save file
pretended by writing the game's state bytes over RPC (the intro was not played), a location bit set in memory reached
the room as a check, and an item sent by the other slot was written into the game's item slot. Playing to a real
check in the game was left for the handheld.

Tested on the AYN Thor (12 Dec 2026), on this branch's build with a local room through `adb reverse` and the same
mod made on the PC: the game file (`GAME=dreamteam`) found the folder in `mods/3ds` and installed it with lowercase
`romfs`/`exefs` (888 MB, about 15 s on internal storage). Azahar for Android loaded it (the changed bytes read back
over RPC), the client matched the USA header and joined the room, and with the same state writes as on PC (from the
Thor's own Python) a location bit reached the room as a check and an item sent by the other slot was written into the
item slot. DroidDeck's session stayed alive and no app was killed for memory. Playing the intro to a real check is
still not done.
`tools/test-azahar.py` and the `dt-` cases of `tools/test-norom.sh` cover finding, installing and the messages with a
made-up mod.

## Next steps

1. **3DS:** the route ships and was played on the Thor ("What ships for 3DS"). Left: long active play and a
   second handheld.
2. **Dolphin with the patch:**
   - Upstream pull request: [dolphin-emu/dolphin#15106](https://github.com/dolphin-emu/dolphin/pull/15106)
     (opened 11 Dec 2026). Two rounds of review: `poll()` in place of `select()`, then no wait in the check
     (the sleep moved to the command loop) and `EINTR` handling. Both are pushed (12 Dec 2026) and in
     `build/patches/dolphin-gdbstub/upstream-master.patch`. Until it is merged and released, stock Dolphin
     runs with no headroom (see Status).
   - A test APK is built (7 Dec 2026): Dolphin 2609b's debug variant with only the patch, arm64 only, in 14
     minutes on x86-64 Linux with NDK 30.0.15729638. The debug variant already has its own application id
     (`org.dolphinemu.dolphinemu.debug`) and installs beside the stock app; its native code is still built
     RelWithDebInfo. It is for testing only: a release fork still needs its own id and signing key.
3. **Handheld, Dolphin:** the route ships (see "What ships for GameCube"). Left: a long session,
   and the companion copying the settings file. Possible second upstream change: have `M` drop only the compiled
   code for the bytes written, not all of it.
4. The import aliasing for TTYD and Pikmin 2 is written and tested offline.
