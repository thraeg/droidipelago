# More consoles and emulator tuning (workstream 14): plan

Draft, 4 Dec 2026. This is the preparation for ROADMAP workstream 14: what to test, how, and with what. Nothing
here has been run on a handheld yet, and nothing in the launcher has changed. Results go into
[COMPATIBILITY.md](COMPATIBILITY.md) and [DEVELOPMENT.md](DEVELOPMENT.md) once measured; this file can then shrink
to the decisions and the settings that were kept.

The four parts, as in the roadmap:

1. [Master System and Genesis (maybe DS)](#1-master-system-genesis-and-ds): community worlds on systems that
   have no core game yet.
2. [GameCube and PS2](#2-gamecube-and-ps2): a go / no-go measurement, nothing shipped.
3. [Gauntlet Legends](#3-gauntlet-legends-audio-crackle-and-577-fps): settings for the crackle and the 57.7 fps.
4. [SNES games under 60 fps](#4-snes-games-under-60-fps-retroarch-against-snes9x-nwa): RetroArch against
   snes9x-nwa.

The [test plan](#test-plan-for-the-handheld-session) at the end puts them in one order for a session on the AYN
Thor.

## How fps is measured, and what counts

Every frame rate in COMPATIBILITY.md is what `ctl pacing` (DroidDeck's `droiddeckctl`, through `tools/dd.sh`)
reported while the game ran. Two things to keep in mind before comparing numbers:

- **The ~57.8 cluster.** Mega Man 2, The Legend of Zelda and Final Fantasy (BizHawk, NES) measured 57.8-57.9,
  as did A Link to the Past, SMZ3, EarthBound and Mystic Quest (RetroArch, SNES) and Yoshi's Island
  (snes9x-nwa, which DEVELOPMENT.md also records at 59.5-59.9 on screen). Three emulators landing on the same
  figure suggests part of it is how DroidDeck paces or counts frames, not the emulator falling behind. So every
  comparison below is made **against a reference measured in the same session**: Super Metroid in RetroArch
  (59.9 in the sweep) and Kirby's Dream Land 3 in snes9x-nwa (60.0).
- **Two readings per run.** `ctl pacing` over 60 s of play, and the emulator's own count: RetroArch with
  `fps_show = "true"` (and `statistics_show = "true"` for core fps and audio buffer state) in the per-game
  test config, or the RetroArch log; snes9x-nwa with its frame-rate display (Video > Display frame rate, or
  `ShowFrameRate`/`DisplayFrameRate` in `snes9x.conf`, whichever this build uses). If the emulator says 60 and
  pacing says 58, the game is running at full speed and the gap is presentation.
- **Where.** In actual play, not in a menu (Lufia II's 53.5 was in a menu), at a fixed spot: the same save
  state for every run of a game. Note the screen and the scene. For audio, listen 60 s with headphones and
  write "clean", "occasional crackle" (count) or "constant".

**Worth keeping** a change or an emulator: at least +1 fps against the baseline in the same session, or
audible crackle gone, with no new graphics or game-logic fault, and the client still joining and receiving an
item. **Worth pursuing** a new system (part 2): a typical game holds 55 fps or more for a minute of 3D play at
native resolution with sound on; under 45 it is a no; between, write it down as "maybe, with work".

## 1. Master System, Genesis and DS

### What exists

The source is the community's "Archipelago Games Sheet" (tab "Playable Worlds"), checked 4 Dec 2026, with each
client's source read on GitHub for the memory domains it uses, its patch type and the ROM it wants.

**Master System: nothing to add.** Zillion (core, already working) is the only Master System world found. If one
appears that uses BizHawk Client, BizHawk's own Master System core (SMSHawk) is not a waterbox core and should
load in BizHawk directly, with no bridge; that has not been tried.

**Genesis** (all BizHawk Client):

| Game | Sheet | Release | Domains read | Patch → ROM | Base ROM | In the test library |
|---|---|---|---|---|---|---|
| **Shining in the Darkness** | unstable | 0.0.4 (Nov 2025), lagdotcom/Archipelago, setup guide | `68K RAM`, `MD CART` | `.apsitd` → `.gen` | USA/Europe, md5 `522b689a…` | **yes, md5 matches** |
| **Phantasy Star II** | unstable | phst2-0.1.3 (Aug 2026), same repo, no setup guide | `68K RAM`, `MD CART` | `.apphst2` → `.gen` | USA/Europe Rev A (REV02), md5 `0fa38b12…` | **yes, md5 matches** |
| ToeJam & Earl | unstable | v0.5.4 (Mar 2026), IgnisUmbrae/TJE-Archipelago, setup guide | `68K RAM`, `MD CART` | `.aptje` → **`.bin`** | REV00, md5 `0a6af20d…` | yes ("USA, Europe, Korea") |
| Sonic the Hedgehog | **stable** | sonic_1-v0.1.1 (Aug 2025), kaithar/Archipelago | mostly **`SRAM`**, plus `68K RAM` | `.aps1` | Rev 0 or Rev 1 | yes (`1bc674be…`) |
| Streets of Rage | unstable | v0.1.5 | `68K RAM`, `MD CART`, **`SRAM`** | | REV00 | not checked |
| Sonic 3 & Knuckles | unstable | v0.1.0 (Nov 2026) | `68K RAM` | `.aps3k` | S&K with S3 appended | the lock-on set is in the test library, not checked |
| Landstalker | core | | Windows-only client attaching to the emulator | | | out of reach (CATALOG.md) |

**DS** (all BizHawk Client, system `NDS`):

| Game | Sheet | Release | Domains read | Patch → ROM | Base ROM | In the test library | Controls |
|---|---|---|---|---|---|---|---|
| **Pokémon Platinum** | stable | v0.2.2 (Sep 2026), ljtpetersen/platinum_archipelago | `ARM9 System Bus` (pointers into main RAM, from `0x023DFFFC`), `ROM` | `.applatinum` → `.nds` | USA Rev 0 or Rev 1 | **yes, USA Rev 1** (128 MB) | buttons; the touch-screen watch is optional |
| **Castlevania: Dawn of Sorrow** | stable | 3.1.1 (29 Nov 2026), PinkSwitch/Archipelago | `Main RAM`, `ROM` | `.apcvdos` | USA, md5 `cc0f25b8…` | **yes, md5 matches** | buttons, except drawing Magic Seals to finish bosses: turn on the world's "no drawing seals" option |
| Castlevania: Portrait of Ruin | stable | 2.0.1 (29 Nov 2026), same repo | `Main RAM`, `ROM` | `.apcvpor` | USA, md5 `2edd5754…` | no: the test library has the Europe ROM | buttons |
| Sonic Rush | stable | 0.2.3 | `Main RAM` | `.aprush` | USA | not checked | the playfield spans both screens |
| Phantom Hourglass, Pokémon Ranger | stable | | `Main RAM` (+`ROM`) | | | | touch-only: poor fits |

Most DS worlds want Archipelago 0.6.7 or newer; the download's 0.6.8 is fine. The Genesis ones say 0.6.1+.

### Picks

- **Genesis: Shining in the Darkness and Phantasy Star II.** Both read only the two domains the bridge already
  maps for Genesis Plus GX, both patch to `.gen` (which the launcher routes), and the test library's ROMs match. Both are
  marked unstable on the sheet, as is every Genesis world but Sonic; Shining in the Darkness has a setup guide,
  Phantasy Star II does not.
- **DS: Pokémon Platinum and Castlevania: Dawn of Sorrow.** Both stable, playable on buttons, ROMs in the test library. Dawn
  of Sorrow reads `Main RAM`; Platinum reads `ARM9 System Bus`, of which the bridge maps the main-RAM part
  (`0x02000000`-`0x023FFFFF`), which is where its pointers lead. If Platinum ever reads outside it (ITCM, shared
  WRAM), the bridge logs the miss: that is the first thing to look for in `bridge.log` if its client stalls.
- Not picked: ToeJam & Earl (its `.bin` output is not routed, below; a third Genesis game once that is fixed), Sonic the
  Hedgehog and Streets of Rage (`SRAM`, below), Portrait of Ruin (Europe ROM only).

### What the launcher and bridge already do, and what a new game would need

- `launch.sh` sends a ROM ending in `.md`, `.gen` or `.smd` to RetroArch with `genesis_plus_gx` and the bridge,
  and `.nds` to `melondsds` and the bridge. `bridge/systems.py` has `GEN` (`68K RAM` byte-swapped from the
  core's 16-bit words, `MD CART` from the ROM file) and `NDS` (`Main RAM`, the main-RAM part of
  `ARM9 System Bus`, `ROM` from the file). All of this was checked on PC with memory self-tests only; no Genesis
  or DS game has joined a room, and neither core has run on a handheld.
- Community games need their `.apworld` in `Droidipelago/apworlds`, as for any community world.
- **`.bin` Genesis ROMs are not routed.** `.bin` is left out of the launcher's table on purpose (it is also a
  PS1 extension), and the bridge's `system_for_rom` would pick PSX for it. A world whose result is `.bin`
  (ToeJam & Earl) would need the launcher to choose by patch type (`*.aptje) BRIDGE_CORE=genesis_plus_gx`, the
  way `.apzl` is handled) and to pass `--system GEN` to `ra_bridge.py`. Not needed for the two picks.
- **`SRAM` is not reachable on Genesis Plus GX.** The core registers no memory map, and RetroArch's
  `READ_CORE_RAM` covers system RAM only, so there is nothing to map a BizHawk `SRAM` domain to. Sonic the
  Hedgehog (the only stable Genesis world) and Streets of Rage depend on it. Ways round, none built: a core
  that registers save RAM in its memory map (PicoDrive registers none either), a small patch to Genesis Plus
  GX's libretro memory map (a core we would then build and pin ourselves), or the bridge reading the `.srm`
  file, which is only written every 10 s and cannot take writes. Worth a line in COMPATIBILITY.md as "not
  possible yet".
- A game that needs `Z80 RAM`, `VRAM` or `M68K BUS` (Genesis), or `ARM7` memory or save data (DS), needs more
  table work in `systems.py` (bridge/README.md lists the likely gaps).

### DS: the two-screen problem

DroidDeck shows one X display on the handheld's main screen, and the Thor's second screen is not part of it
(SECOND-SCREEN.md: the second screen gets the companion app). So the DS's two screens have to share one, and
the touch screen has to be reachable without touch where possible. melonDS DS (pinned 1.4.0) has the options
for that, set per game in its core-options file the same way Gauntlet Legends' are (part 3):

- `melonds_number_of_screen_layouts` (1-8) and `melonds_screen_layout1` … `melonds_screen_layout8`, each one of
  `top-bottom`, `bottom-top`, `left-right`, `right-left`, `top`, `bottom`, `hybrid-top`, `hybrid-bottom`,
  `flipped-hybrid-top`, `flipped-hybrid-bottom`, `rotate-left`, `rotate-right`. The core's "Next Layout" input
  cycles through the configured ones.
- `melonds_hybrid_ratio` (up to 3) and `melonds_hybrid_small_screen` (`one` / `both`) for the hybrid layouts:
  one screen large and the other small beside it, which suits a 16:9 screen.
- `melonds_touch_mode` (`auto`, `joystick`, …), `melonds_show_cursor`, `melonds_cursor_timeout` and the
  `melonds_joystick_cursor_*` options: touch the bottom screen with a stick-driven cursor, since DroidDeck's
  touch goes to the X display, which may or may not map onto the DS screen in a hybrid layout (to check).

A reasonable default to try, not built: two layouts, `hybrid-top` (ratio 2 or 3, small screen `both`) and
`top-bottom`, with "Next Layout" on a free button (L3 and R3 are taken by pause and the menu), and the joystick
cursor on the right stick. Platinum and Dawn of Sorrow mostly need the top screen; the bottom screen shows
the map or menus.

## 2. GameCube and PS2

The question is only "is this fast enough under translation to be worth building". Nothing gets packaged,
pinned or licensed until the answer is yes; the build and pinning notes below are for that later step.

### Emulators

| | Option | Delivery for x86-64 Linux | Licence | How it would be pinned |
|---|---|---|---|---|
| GameCube | **standalone Dolphin** (first choice) | no official Linux binary. Flathub (bubblewrap sandbox, unlikely to work under FEX), the unofficial pkgforge-dev AppImage, or a build from a release tag (2609 / 2609b) | GPL-2.0-or-later | build from the source tag with the Debian 11 toolchain like snes9x-nwa (`build/04x-dolphin.sh`, `dolphin.lock`), source published with releases (GPL); or an AppImage by tag + sha256 for the measurement only |
| | libretro `dolphin` core | buildbot nightly `dolphin_libretro.so.zip` (6 MB), rebased on upstream in Oct 2025 | GPL-2.0-or-later | like the other cores: `cores.lock` sha256, zip kept in the pinned-cores tarball |
| PS2 | **standalone PCSX2 2.x** | official Qt6 AppImage on GitHub releases | GPL-3.0-or-later (parts LGPL) | AppImage by release tag + sha256, or source build; GPL source with releases |
| | libretro `pcsx2` (LRPS2) | buildbot nightly `pcsx2_libretro.so.zip` (3.5 MB) | GPL-3.0 | `cores.lock` |

Why the standalone builds come first: every Archipelago client for these systems reads the emulator from
outside.

- **GameCube clients use dolphin-memory-engine (DME).** On Linux it looks for a process named `dolphin-emu`
  (or a few variants) and Dolphin's shared memory `/dev/shm/dolphin-emu*`. The libretro core runs inside a
  process called `retroarch`; upstream DME has a `DME_DOLPHIN_PROCESS_NAME` override, but whether the Python
  binding has it and whether the core makes the same shared memory is unverified. Standalone Dolphin is the
  route the worlds support.
- **PCSX2 worlds use PINE** (PCSX2's IPC socket, slot 28011 for the worlds found). LRPS2 shows no sign of
  PINE, so standalone PCSX2.
- **PS2 needs the player's BIOS** (LRPS2: `system/pcsx2/bios/`; PCSX2: its bios folder). It can never be in
  the download; the player would add it like a ROM. GameCube needs no IPL.
- Both are JIT emulators: their x86 code is translated again by FEX, and both rely on fastmem
  (SIGSEGV-handled memory access), which is expensive under FEX. PCSX2 wants SSE4.1 and prefers AVX2; FEX has
  had AVX/AVX2 since FEX-2407, but which FEX DroidDeck carries, and whether it reports AVX, has to be read on
  the handheld (`grep -o -E 'avx2?|sse4_1' /proc/cpuinfo | sort -u` inside the session). Dolphin needs GL 3.3 or
  Vulkan; what DroidDeck offers is also to be read on the device (`glxinfo -B` if present, or Dolphin's and
  RetroArch's logs).
- No published fps for either under FEX or box64 was found. Native ARM Dolphin and NetherSX2 run most games at
  full speed on this chip, which gives the ceiling, not the expectation.

### Test games

| System | Game | World | Client route | Disc in the test library |
|---|---|---|---|---|
| GameCube | The Wind Waker | core (`tww`) | Dolphin + DME; the US ISO patched by the TWW AP build of wwrando | yes, `.rvz` (needs converting to ISO with `dolphin-tool convert` for the patcher; the measurement can use the RVZ) |
| GameCube | Metroid Prime | community (MetroidAPrime) | Dolphin + DME; randomprime-patched ISO | yes, `.rvz` |
| PS2 | Ratchet & Clank: Going Commando | community (APRac2) | PCSX2 with PINE on slot 28011; US v1.01 (SCUS-97268) only | yes, `.chd` (revision not checked) |
| PS2 | Sly Cooper and the Thievius Raccoonus | community fork (Sly 1) | PCSX2 PINE | yes, `.chd` |

Jak and Daxter is the PS2 core game, but it runs as a PC port (OpenGOAL), not in an emulator: it belongs to
the PC-games workstream (3), and is the cheaper way to "a PS2 game" if PCSX2 turns out too slow.

### The Android emulators instead

The Android builds of Dolphin and ARMSX2 are already known to run well on the Thor. Whether they can be used
depends only on whether an Archipelago client inside DroidDeck can reach them (checked in their source,
4 Dec 2026):

- **ARMSX2 (PS2): yes, very likely.** ARMSX2 (github.com/ARMSX2/ARMSX2, GPL-3.0) keeps PCSX2's PINE server, and
  on Android it listens on **loopback TCP**, port 28011 (`pcsx2/PINE.cpp`: Android joins Windows on the TCP
  transport because a Unix socket in an app's private folder admits no other app). It is off by default: a
  toggle in its settings (`EmuCore/EnablePINE`), or per launch with the intent extras
  `--ez armsx2.pine true --ei armsx2.pine_slot 28011`. Android apps share the loopback network, so a client in
  the DroidDeck session can connect to `127.0.0.1:28011`, the same way the native SNI reaches emulators today.
  The PS2 worlds' PINE client (APRac2's `pcsx2_interface/pine.py`) uses TCP only on Windows and a Unix socket
  on Linux; a one-line patch at load time (the way `patch_ap.py` patches core clients) would make it use TCP on
  Linux too. Left to check on the device: that DroidDeck's processes can open a loopback port held by another
  app, that DroidDeck keeps the client running while ARMSX2 is in front (on the Thor, DroidDeck or the
  companion can sit on the second screen), and how the player starts the game (ARMSX2 by hand, or an intent
  from `Droidipelago.sh` if DroidDeck can send one).
- **Dolphin for Android (GameCube): no supported route.** Every GameCube world's client reads Dolphin through
  dolphin-memory-engine, which opens the emulator's process memory. Another app's memory is closed to a
  non-root app on Android (different user id), so this cannot work without root. Dolphin does have a GDB
  remote stub over TCP (`Core/PowerPC/GDBStub.cpp`, memory read and write packets), but no client speaks it, it
  works by halting the emulated CPU, and it is a debugging feature whose Android settings exposure is unknown.
  So GameCube stays with the PC build of Dolphin in the session, or is not done.

So PS2 has two routes to measure (ARMSX2 with the client in DroidDeck, and PCSX2 in DroidDeck), and GameCube
one (Dolphin in DroidDeck).

### DS and 3DS on Android emulators (looked into 5 Dec 2026, source read, not yet tried)

(3DS has a route since 11 Dec 2026: [NATIVE-EMULATORS.md](NATIVE-EMULATORS.md), "What ships for 3DS".)

The same question as above, for the DS and the 3DS:

- **melonDS for Android and WatermelonDS (DS): no way in.** WatermelonDS (github.com/SapphireRhodonite/WatermelonDS,
  GPL-3.0) is a fork of the melonDS Android port (rafaelvcaetano/melonDS-android, GPL-3.0). Neither has a
  socket, scripting or memory-access interface for another app, and both build melonDS's GDB stub switched
  off (`set(ENABLE_GDBSTUB OFF)` in `app/CMakeLists.txt`). A route through them would mean building our own
  copy with the stub on, plus a GDB-to-BizHawk translator; not worth it given the next point.
- **RetroArch for Android (DS, and every system the bridge covers): a likely route.** The Android RetroArch app
  runs the same melonDS DS core natively on ARM, with no x86 translation, and has the same network commands
  (`READ_CORE_MEMORY` / `WRITE_CORE_MEMORY` over UDP 55355, Settings > Network > Network Commands) that
  `ra_bridge.py` already speaks. The bridge and the BizHawk Client would run in DroidDeck as now and reach it
  over loopback, the way SNI does. The same holds for Gauntlet Legends (its client speaks RetroArch's network
  commands itself) and for SNES through SNI's RetroArch driver, so this could also take the x86-translation
  cost out of those. Changes it would need: the bridge waits for RetroArch's port by watching its log, which
  an Android app's log does not give; it would poll the port instead. The patched ROM has to be written where
  the Android app can open it (the shared `Droidipelago` folder). Starting the game: by hand in RetroArch, or
  with an Android intent if one can be sent from the DroidDeck session (to check). To check on the device:
  the network commands answer on loopback from DroidDeck, melonDS DS's memory map is exposed the same way,
  and RetroArch keeps running while DroidDeck's client works in the background or on the second screen.
- **Azahar (3DS): yes, very likely.** Azahar for Android (github.com/azahar-emu/azahar, GPL-2.0) has an "Enable
  RPC Server" switch in its settings (off by default since 2121.2, after a security fix), which opens UDP port
  45987 on every IPv4 address for "remotely reading/writing guest memory" (`src/core/rpc/udp_server.cpp`). The
  3DS Archipelago worlds use exactly that: A Link Between Worlds (randomsalience/albw-archipelago, GPL-2.0;
  its `Interface.py` sends to `127.0.0.1:45987`), and Mario & Luigi: Dream Team's client (Nepply/APMLDTClient,
  GPL-3.0) says it works with Azahar. Kirby: Planet Robobot (WindChill404, no licence stated) uses its own
  in-game plugin on the same port instead, which needs Azahar's plugin loader. So a 3DS client in the DroidDeck
  session talking to Azahar on the same handheld over loopback is the same shape as the ARMSX2 route. Azahar
  under x86 translation inside DroidDeck is not worth trying: 3DS emulation is heavy even natively.

### What the handheld showed (5 Dec 2026, no game images on hand)

- **PCSX2 2.8.2 (official x86-64 AppImage) in the DroidDeck session: crashes.** It starts under FEX (Qt window,
  CPU check passes with AVX2, the player's BIOS is found and loaded). OpenGL cannot create the context it
  asks for (`eglCreateContext() failed: 0x3009`); with Vulkan the renderer opens, all subsystems start, and
  then it dies with a segfault in generated code at the same address every time, with fastmem on or off.
  Not usable on the FEX build DroidDeck ships; PS2 on these handhelds means ARMSX2.
- **Loopback between apps works:** a program in the DroidDeck session connected over TCP to a port held by a
  different Android user id on 127.0.0.1. That is what the ARMSX2 (PINE, TCP) route needs; the Azahar and
  RetroArch-for-Android routes use UDP, which could not be tried the same way (the shell's `nc` cannot listen
  on UDP) and is expected to behave the same.
- Installed on the test handheld: ARMSX2, Dolphin, Azahar, RetroArch (aarch64) and melonDualDS.
- **PINE for the PS2 clients:** a `sitecustomize.py` that, with `DROIDIPELAGO_PINE_TCP=1`, makes any
  `*.pcsx2_interface.pine` module take its TCP branch (in spawned client processes too), without editing the
  community apworld. Tested on PC Linux; not yet against ARMSX2, for want of a game image on the handheld.
- Not done that day: Dolphin in the session, ARMSX2 with the Ratchet & Clank 2 client, and anything needing
  the GameCube/PS2 discs. Those followed on 5-6 Dec (next section).

### What the handheld showed with discs (5-6 Dec 2026, AYN Thor, then Odin 2 Portal)

Discs available to the tester: Metroid Prime US Rev 2 (the world's "0-02", supported; patched from the seed on
PC), The Wind Waker only in its European release (the client needs the US one, `GZLE`), and Ratchet & Clank 2
only as the US Greatest Hits release (`VER = 2.00`; the world patches only US 1.01). A CD-type CHD of a DVD game
(2448-byte units) cannot be turned into an ISO with `chdman extractdvd`; ARMSX2 reads the CHD as it is.

- **Dolphin 2609b (official x86-64 AppImage) in the session: the core runs, the picture does not.** Its tools
  run under FEX (`dolphin-tool`, `--version`) and its empty Qt window opens. Booting a disc ends in a segfault
  three seconds in with every video backend (Vulkan, OpenGL, Software), through X and through Wayland, with
  fastmem on or off, with the JIT or the cached interpreter, and also with the AppImage's own Mesa and Vulkan
  loader moved aside so that DroidDeck's thunked drivers load (the Vulkan device is created, then the crash).
  With the Null video backend the game runs (a full CPU core busy, no crash), so the GameCube CPU emulation
  works under FEX and the crash is in Dolphin's video output.
- **The GameCube clients cannot find Dolphin under FEX.** The Metroid Prime client (with
  `dolphin-memory-engine` 1.3.0, a ready x86-64 wheel for Python 3.12) joins the room, but the memory engine
  looks for a process named `dolphin-emu`, and under FEX the process is named `FEX`. Dolphin's emulated RAM is
  mapped and visible in the process (`.../shm/dolphin-emu.<pid>`); only the lookup by name fails, and the name
  cannot be changed from outside the process.
- **Verdict for GameCube in the session: not usable yet**, for those two reasons. The Android Dolphin is no way
  round it: a client in the session cannot read another app's memory.
- **ARMSX2 for Android with the PS2 client in the session: the link works.** Started with
  `--ez armsx2.pine true --ei armsx2.pine_slot 28011`, ARMSX2 3.0.1 listens on 127.0.0.1:28011, and the
  Ratchet & Clank 2 client running in the DroidDeck session through the PINE shim above logged "Connected to
  PCSX2 Emulator" (it then refused the BIOS screen as the wrong game, as it should). DroidDeck kept the client
  running while ARMSX2 was in front (most likely because the Thor has a second screen: see below).
- **Still to do for PS2: the game itself with PINE on.** An intent cannot boot a disc: a `file://` URI is taken
  as a literal file name, a plain path or a `content://media` URI starts the BIOS only, and a shell cannot hand
  ARMSX2 a Storage Access Framework URI (the kind its library uses). Booting from ARMSX2's library works, but
  then PINE follows ARMSX2's own setting, which lives in the app's private storage: it rewrites
  `PCSX2-Android.ini` from it on every launch, and `armsx2-settings.json` does not feed it either. So the
  player turns PINE on once in ARMSX2's settings and starts the game from its library; that path is the next
  test, with the client on a current runtime (the Portal's older runtime was still loading worlds after 7
  minutes).
- **That test (6 Dec 2026, Odin 2 Portal; PINE turned on in ARMSX2's settings, R&C2 v2.00 started from the
  library, the client on the latest build's Python and Archipelago, unpacked into a test folder so the
  player's runtime stayed as it was).** Two things stop it, neither of them the transport:
  - **RetroAchievements Hardcore mode turns PINE off.** ARMSX2 logs "PINE: Listening on 127.0.0.1:28011" at
    start and the port is open for the first seconds of the boot; when the game itself starts, ARMSX2 applies
    the game's settings and, with Hardcore mode on, PCSX2's hardcore restrictions set `EnablePINE` to false
    (upstream `pcsx2/VMManager.cpp`, next to the cheats being turned off), and the port closes. A per-game
    `gamesettings/<serial>_<crc>.ini` with `EnablePINE = true` does not help, since the restriction is applied
    after it. The player turns Hardcore mode off in ARMSX2's achievements settings (or logs out of
    RetroAchievements) to play an Archipelago PS2 game; the player guide must say so.
  - **On a one-screen handheld DroidDeck suspends the client while ARMSX2 is in front.** With ARMSX2 in front,
    the session's processes sat in state T (stopped) and `ctl state` reported `"phase": "SUSPENDED"`, as it does
    with the screen off. The Thor, with its second screen, kept the client running (the result above), most
    likely for that reason. With DroidDeck in front again (`ctl resume`), the client loaded, joined the room and
    reported "Unable to connect to the PCSX2 instance", because of the Hardcore point above. On a one-screen
    device the client needs DroidDeck to keep running behind another app (its state has a `pip` field, so
    picture-in-picture may be the way) or Android split screen; that is untested.
- **With Hardcore mode off and DroidDeck in picture-in-picture, it works (6 Dec 2026, Odin 2 Portal).**
  - DroidDeck's freeze is its "Background behavior" setting per launch mode (Auto, Manual, Never; script
    sessions share the Steam mode's setting). Under Auto and Manual it suspends whenever its window is not
    visible. Android-side measures (a notification, permissions) do not change that, since the session already
    runs as a foreground service. Never keeps it running, but also keeps Steam sessions running in the
    background.
  - Picture-in-picture counts as visible. DroidDeck offers it only once the session has drawn a frame
    (`PipPolicy`), so a headless client needs a window. The test drew one with `xmessage`; a real Droidipelago
    start has its own. With picture-in-picture on (the default), Home sends the session into a small floating
    window, and `ctl state` stays `READY` with `"pip": true`.
  - With ARMSX2 in front and DroidDeck floating, the PINE port stayed open, and the R&C2 client logged
    "Connected to PCSX2 Emulator", "Connected to Ratchet & Clank 2" and "Waiting for planet to load...". The
    client accepted the v2.00 disc (SCUS-97268, CRC B3A71D10) as the game. ARMSX2 held 59.9 fps (its PerfLog)
    with the client connected.
  - **Not checked: an item or location going through.** That needs someone to play into a planet; the
    emulator's picture does not show in `screencap`. The world documents only v1.01, so v2.00 may misread
    memory once in play. Split screen was not tried, since picture-in-picture worked.
  - For the launcher: Droidipelago would start ARMSX2 (the player picks the game in its library) and tell the
    player to press Home so the session floats. Or it could put the session into picture-in-picture itself, if
    DroidDeck exposes a way to do that.
- **Played with the v1.01 disc: items arrive and checks go out (7 Dec 2026, Odin 2 Portal).**
  - The disc: US v1.01 (md5 matches the world's `SCUS_97268_HASH`), patched with the room's `.aprac2`. The
    patch is a list of byte writes (`token_data.bin`, applied as the world's `apply_tokens_mmap` does, 1181
    tokens). The patched ISO was put in ARMSX2's library folder, and the player started it from there.
  - The client followed play: "Loaded planet 24 (Ship_Shack)", then Todano and Endako. ARMSX2 held 59.9 fps
    (EE 60-66 %, GS 40-50 %) in play, with the client connected and DroidDeck in picture-in-picture.
  - Receiving works. Another slot of the room sent two of its locations (Swingshot and a Bolt Pack for R&C2).
    The client logged both, and the player saw both notices arrive in the game.
  - Sending works (checked the same day, later). Buying a weapon at the Oozla Megacorp vendor (5,000 bolts)
    logged "Location checked: Oozla: Megacorp Vendor - New Weapon 1". The room's tracker counted the check, and
    its item (the Chopper, for the same slot) came back to the game.
  - **The client also runs fully in the background**, with no picture-in-picture. Two DroidDeck settings were
    changed for this: "Background behavior" set to Never (`suspendPolicy.steam = never` in the `session`
    prefs; script sessions use the Steam mode's setting), and picture-in-picture on leaving the session turned
    off (`pipAutoEnter = false`). With ARMSX2 in front, the session stayed READY and was not suspended. The
    client stayed connected to ARMSX2 for about 90 minutes before play, through the purchase, and while the
    handheld moved between Wi-Fi networks. It lost the room during the network switches and reconnected by
    itself each time. Both settings were set back to their defaults afterwards. Background behavior also
    applies to DroidDeck's Steam mode, so the launcher would need to tell the player to change it, not change
    it for them.
  - Small things seen: the room's server moved to a new port when it went idle and woke up, and the client
    then dropped the connection. A client in a DroidDeck session cannot be restarted with a second `ctl run`
    while one is running; the session has to be stopped first. The apworld logs "Invalid or missing manifest
    file", which is harmless on 0.6.8.
  - **How these tests were run: not through the Droidipelago tile.** The client was started from the PC over
    adb with DroidDeck's developer tool, `droiddeckctl run -- /usr/local/bin/droiddeck-script-run <folder>`,
    which opens a script session running `<folder>/files/run.sh`. That script drew an `xmessage` window (for
    picture-in-picture) and started the R&C2 client with the Python and Archipelago of a built
    `Droidipelago.zip`, unpacked into a test folder, plus `rac2.apworld` and the PINE shim. So the results above
    show the client, ARMSX2 and DroidDeck working together. They say nothing about `Droidipelago.sh` or the
    launcher, which had no PS2 route then.

### What another app can ask of DroidDeck (7 Dec 2026, DroidDeck source at a6ffbe7, 0.7.11 installed)

Read from DroidDeck's manifest and source, and from `dumpsys package` on the Portal, to see what the Companion
could automate:

- **Start a library game: yes.** The `com.droiddeck.launcher.LAUNCH_GAME` action (extras `app_id` and
  `game_source`: `steam`, `CUSTOM_GAME` for non-Steam "added" games, or a store name; `GameLaunchIntent.kt`),
  `droiddeck://game/<id>` links, and `.pcgame` files opened with DroidDeck. These cover library games only.
  The Droidipelago tile is a Desktop-tab script (`UserApps`), which has no outside entry point.
- **Open a Windows program: yes.** Opening an `.exe` or `.bat` file with DroidDeck (`ACTION_VIEW`,
  `GameFiles.readIntent`, `GameRequest.PROGRAMS`) runs it under Proton. Not a `.sh`.
- **Open a settings page: yes, but not change it.** `droiddeck://settings/<section>` opens a settings section
  (`FrontEndActivity.readGameIntent`). No value is passed.
- **Change a setting, add a tile, start a script session with arguments: no.** All of these exist only through
  the agent bridge `droiddeckctl` uses (`AgentBridgeProvider`, `AgentCallReceiver`). Both are exported but
  require `android.permission.DUMP`, which only the shell (adb) and system apps hold. An ordinary app such as
  the Companion cannot get it.
- So the Companion could open DroidDeck's settings at the right section for "Background behavior", and keep
  choosing the game through `settings.conf`. Starting a game or changing DroidDeck settings from it would need
  a new interface in DroidDeck (it is open source: a feature request or a pull request upstream).

### The launcher's PS2 route (7 Dec 2026; tested on PC, then on the Odin 2 Portal)

What the tests above did by hand, `launch.sh` now does for any patch file that makes a disc for a world whose
client speaks PINE. Nothing in it names Ratchet & Clank 2 or its file ending: the patch file and the world say
what to do.

- **What the patch file and the world declare.** The patch file's `archipelago.json` gives the game, what the
  patch makes (`result_file_ending: ".iso"`), how (`procedure: apply_tokens`) and the base disc's md5
  (`base_checksum`). The world registers its client with Archipelago's launcher as a `Component` whose
  `file_identifier` claims the patch file (R&C2: `SuffixIdentifier(".aprac2")`), and carries a
  `pcsx2_interface` package (`pine.py`), the PINE code the PS2 worlds share. Nothing states "PS2" outright; an
  `.iso` result from a world with PINE is taken to mean a PS2 disc for ARMSX2.
- **The disc.** `ps2.py`, called by `patch_any.py` (since 13 Dec 2026; it was inside `patch_any.py` before): for a patch
  that makes an `.iso`, it first checks that the world has
  `pcsx2_interface.pine` (otherwise a message says the game's client cannot reach ARMSX2, before anything is
  copied), then finds the player's disc among the `.iso` files in `Droidipelago/roms` by the manifest's md5,
  copies it and makes the token writes in place, with no world code and no reading the disc into memory. It
  prints `emulator: armsx2`, which the launcher keeps with the patched disc. On PC it produced the same disc as
  the one played above (same md5) in 71 s. A `.chd`, or no matching disc, gets a message naming the disc the
  world's settings describe. The disc goes to `Droidipelago/patched_games/ps2` (up to v0.6-test
  `Droidipelago/ps2`), where ARMSX2 can open it; a disc made for an
  earlier patch file is deleted first (about 4 GB each). A screen says that the copy is being made.
- **The client.** `CLIENT=component` runs `run_client.py`, which loads the worlds and starts the client
  component that claims the patch file, as Archipelago's launcher does when a patch file is opened. Components
  usually hand their client to `launch_subprocess`, a new process with no standard input, which would cut it
  off from the launcher's command pipe; `patch_ap.py` patch 11 makes that run in the same process when
  `AP_CLIENT_INPROCESS=1`. The slot name comes from the patch file. `pine_tcp/sitecustomize.py` (the shim, now
  in the runtime) is on `PYTHONPATH` with `DROIDIPELAGO_PINE_TCP=1`. The `.iso` result no longer sends the game
  to the PlayStation bridge. On PC, `run_client.py` with the R&C2 patch file found "Ratchet & Clank 2 Client"
  and its connector started looking for the emulator.
- **The emulator.** `EMU=armsx2` sources `launch-armsx2.sh`, which shows a screen (`msgbox.py`, now with
  `--title`, `--foot` and `--seconds 0` for no time limit) telling the player to press Home, open ARMSX2 and
  start the named disc, with the once-only settings (PINE on, Hardcore off, optionally Background behavior
  Never). The screen is also the window DroidDeck needs for picture-in-picture; tapping it ends the session.
  (Since 13 Dec 2026 that screen and the session's end are `app_selftest` and `app_screen` in `launch.sh`, which
  `launch-dolphin.sh` and `launch-azahar.sh` use too.)
- **Player guide:** a PlayStation 2 section in `README-runtime.txt`; README and COMPATIBILITY.md list it as
  experimental.
- **Limits.** A PS2 world whose patch is not a list of token writes (its own patcher, xdelta and so on) is
  refused with a message; none is known yet. The PINE slot is assumed to be 28011, as in every PS2 world seen.
  A world that needs a special client of its own beyond the registered component is not covered.
- **Not done:** a run of the whole route on a handheld (tile, patching on the device under translation,
  copying 4 GB to shared storage, the screen, Home, ARMSX2). A `PS2_FOLDER` setting, to write the disc into a
  folder ARMSX2 already scans, could save the player a step. (Added since: see the next point.)
- **`PS2_FOLDER` (added 7 Dec 2026; the full build passed again with it).** The disc goes to the folder this setting names
  (`settings.conf` or the game's `.conf`; also in the Companion's Settings tab), so it can be one ARMSX2
  already lists; unset, `Droidipelago/patched_games/ps2`. Written the way a file manager shows it: a path from the top of
  internal storage (`ROMs/ps2`, with or without "Internal storage/"), or a full path (`/storage/XXXX-XXXX/...`
  for an SD card). `launch.sh`'s `ps2_folder` tries it as `/storage/emulated/0/...`, `/root/Storage/...` and
  `/sdcard/...`; a folder that is missing or not writable stops with a message and is not created. The old
  disc that is deleted on a new patch file is only the one Droidipelago recorded making. Whether an SD-card
  path is visible inside the DroidDeck session is still to check on a handheld.
- **Built (7 Dec 2026, WSL chroots):** `build/build.sh --chroot` passed with these changes: patch_ap.py's new
  patch 11 applied, `launch-armsx2.sh`, `run_client.py` and `pine_tcp/` in the launcher layer, check-zip ok,
  save copying 41/41, check-private ok, no-ROM failure cases 20/20. (A no-ROM case for the disc route was
  added next, case I below (now named `disc-no-pine`); the real route needs a community .apworld.)
- **Added before the handheld run (7 Dec 2026):** a free-space check before the copy (the disc's size plus
  64 MB, with a message naming `PS2_FOLDER`); a no-ROM case (I, now `disc-no-pine`) for a patch that makes an `.iso` for a world
  whose client has no PINE; a line on the Companion page when the client has not reached ARMSX2 for three
  minutes (what to check: game started, PINE on, Hardcore off), said again after a later disconnection; and a
  new disc when `PS2_FOLDER` changes (the disc is not in the folder it names now), the old one removed.
- **On the Odin 2 Portal (7 Dec 2026, DroidDeck 0.8.0, the build above).** A test tile with its own
  `XDG_DATA_HOME`, the base disc on the SD card, Background behavior left at its default:
  - The tile patched the disc on the device in about 3 minutes (1181 token writes, base md5 matched) into
    `Droidipelago/ps2`, showed the "Preparing" screen, then the ARMSX2 screen (text as intended), and the client
    joined the room. `run_client.py` found "Ratchet & Clank 2 Client" from the patch file.
  - Gareth pressed Home (DroidDeck went to picture-in-picture, not suspended), added the folder to ARMSX2's
    game folders and started the disc. The client logged "Connected to PCSX2 Emulator", "Connected to Ratchet &
    Clank 2", "Loaded planet 1 (Oozla)" and stayed connected. The three-minute line had appeared once while the
    disc was being started, as designed.
  - `PS2_FOLDER` set to a full SD-card path (`/storage/XXXX-XXXX/...`): the next start said the disc was not in
    that folder, removed the old one, made the disc there, and the client joined and reconnected to the
    running game. SD-card paths are visible inside the session.
  - A disc that ARMSX2 still has open is only unlinked: the SD card keeps it (as a hidden `.fuse_hidden` file)
    until ARMSX2 closes the game. Worth one line in the guide if players change `PS2_FOLDER` mid-game.
  - A session started while the device is locked stays in PREPARING until it is unlocked (seen with
    droiddeckctl; the tile itself needs an unlocked screen anyway).
- **After the handheld run (7 Dec 2026, from a fresh-eyes review):**
  - The old disc is deleted only once the new folder is known to be good: before, a mistyped `PS2_FOLDER`
    deleted the player's disc and only then stopped with the message.
  - The three-minute line no longer reads one world's log lines ("Connected to PCSX2" is Ratchet & Clank 2's
    own client). The PINE shim now records "up" or "down" in `logs/pine.state` around each connection attempt
    and request of the shared `pcsx2_interface/pine.py`, so it works for any PS2 world that uses it (tested on
    PC with the real `pine.py` and a stand-in server). Probing port 28011 instead was ruled out: ARMSX2's PINE
    server serves one client at a time, so probes would queue behind the client.
  - The "Preparing" screen has no time limit (it is closed when patching ends; checking the disc's md5 alone
    took about 6.5 minutes on the device), and when no installed world's client claims the patch file
    (`run_client.py` exit 3) the client is not restarted every two seconds.
  - Main merged in; the disc case is now no-ROM case I (main's B is VVVVVV), 26 cases. (Since renamed `disc-no-pine`.)
  - Still a limit: the base disc is looked for in `Droidipelago/roms` only, not in `PS2_FOLDER` (checking every
    disc in a player's PS2 library by md5 would take minutes each).

### Measurement: the PC builds in the Droidipelago environment, with their clients

The question is whether the PC versions are fast enough **inside the Droidipelago session alongside the
Archipelago client** (and the launcher's usual helpers: the panel page and tracker), so the measurement runs
there, under the same FEX translation, with the client connected:

1. Copy the emulator into the session where a later runtime layer would put it. It cannot sit loose in the
   shared `Droidipelago` folder only because of the packaging rule (a Linux program file there makes
   DroidDeck copy the whole folder, ROMs included: AGENTS.md); for the test, a folder under the game's data
   folder or the session's home does the same job.
2. Read the `/proc/cpuinfo` flags and the GL version in the session (above), and write them down.
3. Emulator alone first: The Wind Waker and Metroid Prime in Dolphin, Ratchet & Clank 2 and Sly Cooper in
   PCSX2, 1x native, default settings (JIT, GL; Vulkan if GL fails), the player's BIOS for PS2. From boot to
   the first controllable scene and 60 s beyond. Record the emulator's own fps / speed overlay, `ctl pacing`,
   and sound.
4. Then the same with the client joined to a room slot (the third test seed: The Wind Waker, Ratchet & Clank
   2, Metroid Prime; or a TWW-only seed) and Droidipelago's panel running, to see what the client's polling
   costs. The Wind Waker client needs `dolphin-memory-engine` (a compiled Python module) in the session's
   Python; the R&C2 client needs the TCP patch above only for ARMSX2.
5. ARMSX2: Ratchet & Clank 2 with PINE on, and the client in DroidDeck connected to `127.0.0.1:28011`: does it
   connect, does an item arrive, and does ARMSX2 keep its usual speed.

## 3. Gauntlet Legends: audio crackle and 57.7 fps

Gauntlet Legends runs in RetroArch's Mupen64Plus-Next (pinned `3.0-Vulkan 8623e49`) with its own client. The
launcher already writes a game-specific core-options file, `~/.config/retroarch/config/Mupen64Plus-Next/<ROM
name>.opt`, with `mupen64plus-CountPerOp = "1"`, which the game's client needs. That setting is the likely
cause of the slowdown: with one count per instruction the emulated CPU does about twice the work per frame of
the default (0, which the core treats as 2). It stays; the candidates below claw the time back elsewhere.

### Candidates

Core options (names and values from `libretro_core_options.h` at the pinned commit; the default is in
brackets). Each goes in the same per-game `.opt` file.

| Option | Try | Why |
|---|---|---|
| `mupen64plus-43screensize` | `320x240` [`640x480`] | native resolution; half the pixels for GLideN64 |
| `mupen64plus-EnableNativeResFactor` | keep `0` | a factor overrides the screen size |
| `mupen64plus-ThreadedRenderer` | `True` [`False`] | GLideN64 renders on its own thread, off the emulation thread |
| `mupen64plus-FrameDuping` | `True` | repeats a frame when the core is late instead of stalling |
| `mupen64plus-EnableFBEmulation` | `False` | frame-buffer emulation off: faster, may break some effects; watch the HUD and menus |
| `mupen64plus-EnableCopyColorToRDRAM` / `EnableCopyDepthToRDRAM` | `Off` / `Off` | read-backs from the GPU are slow on mobile drivers |
| `mupen64plus-rdp-plugin` | keep `gliden64`; `angrylion` only as a check (software, far slower) | `parallel` needs Vulkan (`video_driver = vulkan`), which DroidDeck may not have |
| `mupen64plus-rsp-plugin` | keep `hle`; `cxd4` only if sound is wrong in HLE | `cxd4` is LLE and costs CPU |
| `mupen64plus-cpucore` | keep `dynamic_recompiler` | the interpreters are far slower |
| `mupen64plus-virefresh` | `Auto` [`Auto`]; `1500` as an experiment | fewer cycles per VI: faster, but can change game speed; check the client still behaves |
| `mupen64plus-Framerate` | `Original` [`Original`]; `Fullspeed` as an experiment | |
| `mupen64plus-MultiSampling`, `-FXAA` | keep `0` | |

RetroArch settings (in a per-game config the launcher appends, see below; the defaults are what the
launcher's `retroarch.cfg` leaves to RetroArch):

| Setting | Try | Why |
|---|---|---|
| `audio_latency` | `96`, then `128` [64] | the first thing to try for crackle: a deeper buffer rides out late frames |
| `audio_driver` | read which one the log shows; try `pulse` and `alsathread` | some drivers underrun more under translation |
| `audio_rate_control_delta` | `0.01`-`0.02` [0.005] | lets dynamic rate control stretch audio further when frames come late |
| `audio_resampler_quality` | `1` (lowest) [3] | the sinc resampler costs CPU |
| `video_threaded` | `true` [false] | video on its own thread; hides stalls at a little latency |
| `video_max_swapchain_images` | `2` / `3` | presentation timing |
| `video_frame_delay`, `run_ahead_enabled` | keep `0` / `false` | both cost frames |
| `fps_show`, `statistics_show` | `true` while testing only | readings (above) |

Order of trying: resolution 320x240 + ThreadedRenderer (largest expected gain), then FrameDuping, then
frame-buffer options, then the audio settings one at a time. If none moves it, `angrylion` once to see whether
the GPU path or the CPU is the limit (if angrylion is barely slower, the CPU and CountPerOp are the limit).

### How the launcher would apply them

`launch-retroarch.sh` already has the right hook: the `CLIENT = gl` block that writes CountPerOp. It would grow
into a small per-game table:

- **Core options:** one line per option into the same per-game `.opt`, each replaced in place the way
  CountPerOp is now (delete the key, append the value). Only the keys the launcher owns are forced; anything
  else a player sets in RetroArch's menu for that game stays. A ROM-named `.opt` applies to that game only, so
  Castlevania 64 keeps the defaults.
- **RetroArch settings:** a file `$RDATA/tune-gl.cfg` written by the launcher and added to the command line
  (`--appendconfig "base|tune"` takes several files joined with `|`; today `RA_APPEND` holds the imported
  player settings). An appended config wins over `retroarch.cfg` for that run only, so other games keep
  theirs, and `config_save_on_exit` does not write it back. `ra_import.py` does not take audio or video timing
  settings from a player's own `retroarch.cfg`, so nothing collides.
- For the test session, the same two files can be written by hand on the handheld (or with `RA_TUNE=` pointing
  to a test `.cfg` if the launcher gets that small hook first), so no rebuild is needed between tries. The
  `.opt` file is read at core start: quit and start the game again after each change, or change the option in
  RetroArch's Quick Menu (Core Options), which writes the same file.

## 4. SNES games under 60 fps: RetroArch against snes9x-nwa

### Routing

Checked in `launch.sh` (origin/main, 4 Dec 2026): every SNES game whose ROM ends in `.sfc`/`.smc` gets
`CLIENT=sni`, and `SNES_EMULATOR=snes9x` (in `Droidipelago/settings.conf`, or in the game's own
`Droidipelago/<patch name>.conf`) then sets `EMU=snes9x`. The launcher log's first lines show it:
`client=sni emulator=snes9x`.

| Game | Patch | Goes through | Notes for the snes9x run |
|---|---|---|---|
| Lufia II Ancient Cave | `.apl2ac` | patch → `.sfc` → SNI | none |
| A Link to the Past | `.aplttp` | same | Japan 1.0 base ROM |
| SMZ3 | `.apsmz3` | same (two-ROM patch) | 6 MB combined ROM (ExHiROM); Snes9x supports it, check SNI reads its SRAM |
| EarthBound | `.apeb` | same | none |
| Final Fantasy Mystic Quest | game file, `ROM=` | the ROM made on the website, `.sfc` | none |
| Secret of Evermore (59.9 already) | `.apsoe` | SNI + ap-soeclient | not needed, but a quick check that ap-soeclient reaches snes9x-nwa through SNI is cheap |

Use the per-game `.conf` (`SNES_EMULATOR=snes9x` in `Droidipelago/<patch name>.conf`) rather than
`settings.conf`, so the reference games stay where they are. Saves are separate per emulator
(`retroarch/saves` against `snes9x/saves` in the game's data folder), so a game moved to snes9x-nwa starts
from a new save unless the save is copied across; for the test that is fine.

### Side-by-side plan

For each game: the same patch, the same scene, RetroArch then snes9x-nwa, one after the other in one sitting,
with the reference game (Super Metroid in RetroArch, KDL3 in snes9x-nwa) measured at the start.

| Game | Scene to measure |
|---|---|
| Lufia II | the first floor of the Ancient Cave, walking (not the menu where 53.5 was read), plus the menu once to compare with the sweep |
| A Link to the Past | Hyrule overworld outside Link's house, walking |
| SMZ3 | the starting game's first room (the seed decides which) and its overworld |
| EarthBound | Onett at night, walking, then one battle |
| Mystic Quest | Hill of Destiny / first battle |

Record per game and emulator: pacing fps, the emulator's own fps, sound (clean / crackle), the client joined,
an item received (only if the room is up; not needed for the fps comparison).

**Decision rule (decided):** a game moves to snes9x-nwa by default if snes9x-nwa is at least 1 fps faster in
play with nothing broken. It goes on a "prefers snes9x" list of patch types in `launch.sh`, separate from
`NEEDS_SNES9X`: the player can still send it back with `SNES_EMULATOR=retroarch` (and the "guide says it does
not work in RetroArch" warning stays only for KDL3 and Yoshi's Island). If the difference is inside the reference games' spread,
leave it in RetroArch and record "no difference". Lufia II is the one where a real gain is plausible; the four
at ~58 may turn out to be the presentation effect above.

## ROMs and files needed

Checked against the library on the project's PC (4 Dec 2026). The player's own copies; none of these go in the
repo or the download.

| Part | Game | Needed | Have |
|---|---|---|---|
| 1 | Shining in the Darkness | USA/Europe `.md`, md5 `522b689a…` | yes, matches |
| 1 | Phantasy Star II | USA/Europe Rev A, md5 `0fa38b12…` | yes, matches |
| 1 | Pokémon Platinum | USA Rev 0 or 1 `.nds` | yes, Rev 1 |
| 1 | Castlevania: Dawn of Sorrow | USA, md5 `cc0f25b8…` | yes, matches |
| 1 (not picked) | ToeJam & Earl | REV00, md5 `0a6af20d…` | yes, "USA, Europe, Korea" matches (in a second library folder) |
| 1 (not picked) | Castlevania: Portrait of Ruin | USA, md5 `2edd5754…` | **missing** (only Europe) |
| 2 | The Wind Waker, Metroid Prime | GameCube discs (RVZ is fine for speed; the TWW patcher needs an ISO) | yes, RVZ |
| 2 | Ratchet & Clank: Going Commando | US v1.01 (SCUS-97268) | a CHD; revision **not checked** |
| 2 | Sly Cooper and the Thievius Raccoonus | PS2 disc | yes, CHD |
| 2 | PS2 BIOS | the player's own dump | yes, in the BIOS folder |
| 3 | Gauntlet Legends | US `.z64` | yes (already used in the core sweep) |
| 4 | Lufia II, A Link to the Past (Japan 1.0), Super Metroid, EarthBound | as in COMPATIBILITY.md | yes (core sweep copies) |
| 4 | Mystic Quest | ROM made on ap.ffmqrando.net, with its game file | the one from the core sweep, if still on the Thor; otherwise the maintainer makes a new one |
| refs | Kirby's Dream Land 3 | USA | yes |

## Seeds and YAMLs

Generated multiworlds and patch files are never committed; they live in the build area (`$APBUILD`, outside
the repo), in `consoles-tuning/`:

| Folder | What |
|---|---|
| `archipelago/` | a private copy of the staged Archipelago 0.6.8, so `stage/` (which becomes the download) never gets community worlds or ROMs in it |
| `yamls/` | core-world YAMLs: A Link to the Past, EarthBound, Lufia II, Gauntlet Legends (the game's default-options template, slot names `Ct<Game>`), SMZ3 (the core sweep's) |
| `out/core/` | **generated**: one five-slot multiworld from those (`.aplttp`, `.apeb`, `.apl2ac`, `.apgl`, `.apsmz3`), Archipelago 0.6.8 |
| `apworlds/` | the four community worlds, from each project's release page: Shining in the Darkness 0.0.4, Phantasy Star II phst2-0.1.3, Pokémon Platinum v0.2.2, Dawn of Sorrow 3.1.1 |
| `yamls-community/` | one YAML each, default options except Dawn of Sorrow's `disable_boss_seals: true` and Shining in the Darkness's `goal: strength` |
| `out/community/` | **generated** by `gen-community.sh`: a four-slot multiworld (`.apsitd`, `.apphst2`, `.applatinum`, `.apcvdos`) |
| `apworlds-gcps2/`, `out/gcps2/` | Ratchet & Clank 2 (APRac2 v0.6.4) and Metroid Prime (MetroidAPrime v0.5.0); **generated** by `gen-gcps2.sh` with The Wind Waker: a three-slot multiworld (`.aptww`, `.aprac2`, `.apmp1`) |
| `pylib/` | `dolphin-memory-engine` 1.3.1, which Metroid Prime's world imports even to generate; on `PYTHONPATH` for generation only, so the staged Python (the download's) is unchanged |
| `rooms.md` | the two rooms' addresses (private) |

All three generated multiworlds are uploaded to archipelago.gg, one room each (4 Dec 2026). The core room's page
offers its patches with the room address in them. The community and GameCube/PS2 rooms' pages cannot offer patches for
community games, so its patches come from the generated zip and carry no address: give each game
`SERVER=archipelago.gg:<port>` in its `Droidipelago/<patch name>.conf`.

**Shining in the Darkness 0.0.4 fails to generate with default options** ("Cannot get ROM locations for
163d/04", every seed tried): with the default goal (Dark Sol) a boss event can receive an item the patcher has
no ROM address for. `goal: strength` (the Trial of Strength, a short goal) generates; `trials` does too. The
world's main branch has newer fixes that are not in a release. Worth a line in COMPATIBILITY.md either way.

The community worlds' generation needs their base ROMs next to Archipelago under the names their settings
give (`Shining in the Darkness (UE) [!].gen`, `Phantasy Star II (UE) (REV02) [!].gen`, `pokeplatinum.nds`,
`CASTLEVANIA1_ACVEA4_00.nds`); without them Generate.py waits on a file dialog. The core-sweep ROMs are needed
for the same reason (Lufia II, Super Mario World).

## Test plan for the handheld session

For the session that has the Thor. Cheapest and most certain first; GameCube and PS2 last because they need
programs installed outside the download. Each block ends in a row of the results table below.

**0. Set up (about 20 min).**

1. Droidipelago from `origin/main` (no launcher change is needed for anything up to block 3). Note the runtime
   id.
2. Copy into `Droidipelago/roms`: the ROMs listed under "ROMs and files needed". Into `Droidipelago/apworlds`:
   the four community `.apworld` files. Into `Droidipelago/patches`: the patches from the test multiworld(s).
   `touch` each patch on the device after `adb push` (push keeps the PC's mtime, and the newest patch is the
   one that plays), or name it with `GAME=` in `settings.conf`.
3. `settings.conf`: `SERVER=` only if the room is not the one in the patch; `NOTIFY_ITEMS=1` (default).
4. Turn on frame-rate display for the session (RetroArch: `fps_show = "true"` in `Droidipelago/retroarch/
   retroarch.cfg` if the player-config import is used, otherwise in RetroArch's menu, On-Screen Display >
   Notifications > Display Statistics). Remove it afterwards.
5. Record the references: Super Metroid (RetroArch) and Kirby's Dream Land 3 (snes9x-nwa), 60 s of play each,
   `ctl pacing` and on-screen fps.

**1. SNES side by side (about 70 min).** For each of Lufia II, A Link to the Past, SMZ3, EarthBound, Mystic
Quest: play the scene in the table in part 4 in RetroArch (no `.conf`), make a save state there, quit; write
`SNES_EMULATOR=snes9x` into `Droidipelago/<patch name>.conf`, start again in snes9x-nwa, play to the same spot
(states do not carry between emulators), measure. Check the launcher log says `emulator=snes9x`, SNI attached
(`emunwa://`), the client joined. Delete the `.conf` afterwards.

**2. Gauntlet Legends (about 45 min).** Baseline 60 s in the first level with sound (crackle count, pacing,
on-screen fps). Then, one change at a time, quitting between each, in the order in part 3: 320x240 +
ThreadedRenderer; + FrameDuping; frame-buffer options off; `audio_latency` 96 then 128; audio driver;
`audio_rate_control_delta`; `video_threaded`. Core options through Quick Menu > Core Options (written to the
per-game `.opt`); RetroArch settings through the menu with "Save Game Overrides" so only this game gets them.
After the best combination: send one item to check the client still works with it.

**3. Genesis and DS (about 75 min).** Shining in the Darkness, Phantasy Star II, Pokémon Platinum, Dawn of
Sorrow, in that order. Each: patch from the player's ROM, starts (launcher log `core=genesis_plus_gx bridge=1`
or `core=melondsds bridge=1`), the client joins, one item arrives from another slot (a script connected as an
unplayed slot reporting a check, as in the core sweep), fps. For DS: try the layouts in part 1 from Quick
Menu > Core Options and write down which reads best, whether touch reaches the bottom screen in each, and
melonDS DS's renderer setting. For any failure, keep `bridge.log` and `retroarch.log`.

**4. GameCube and PS2 (about 90 min).** The client half uses the third room (The Wind Waker, Ratchet & Clank 2,
Metroid Prime). Each client in the session also needs `dolphin-memory-engine` (GameCube) in its Python, which the
download does not have yet. As in part 2: CPU flags and GL version first; Dolphin and PCSX2 in the
session, 60 s per game alone, then with the client joined; then ARMSX2 with PINE on and the R&C2 client in
DroidDeck.

**Results table** (one row per game and setting; becomes the COMPATIBILITY.md rows):

| Game | Emulator / setting | pacing fps | emulator fps | sound | client joined | item | notes |
|---|---|---|---|---|---|---|---|

## Results (AYN Thor, 4 Dec 2026)

Droidipelago at the `consoles-tuning` branch's parent (runtime from the earlier test build; no launcher change
was needed for blocks 1-2). Pacing is `ctl pacing` over 30 s (SurfaceFlinger, display at 120 Hz), each pair
run one after the other in the same sitting, at the same point (same delay after start, or the same spot
reached with the same inputs); the screenshots of each pair were compared to make sure the scene matched.

### Block 1: SNES, RetroArch against snes9x-nwa

| Game | Scene | RetroArch | snes9x-nwa | Client joined (both) |
|---|---|---|---|---|
| Super Metroid (reference) | play | 59.9 | - | yes |
| Kirby's Dream Land 3 (reference) | title, attract | - | 57.8 | yes |
| Lufia II | file select | 49.2 | 60.0 | yes |
| A Link to the Past | overworld outside Link's house, standing / walking | 54.6 / 54.7 | 57.3 / 59.9 | yes |
| EarthBound | attract-mode demo (Onett street) | 53.5 | 57.8 | yes |
| SMZ3 | title screen | 53.7 | 57.8 | yes |
| Mystic Quest | attract-mode demo (town) | 53.5 | 57.8 | yes |

snes9x-nwa reads 57.8 for nearly everything, its own reference included: that is how its frames land on the
120 Hz display, not a slowdown (it reaches 59.9-60.0 in some scenes). RetroArch reads 59.9 for Super Metroid
but 49-55 for these five, so they are below its own full speed there, and snes9x-nwa brings them up to its
full speed. Every game is 3-11 fps faster in snes9x-nwa, well over the 1 fps bar, and nothing broke: SNI
attached, each client joined the room (SMZ3's 6 MB ROM included), and the launcher log showed
`emulator=snes9x`.

**Second sitting (5 Dec):** with the new build installed, Lufia II with no `.conf` started in snes9x-nwa and with
`SNES_EMULATOR=retroarch` in RetroArch, both joined (tested on the handheld). EarthBound's demo again: RetroArch
46.0, snes9x-nwa 49.8 (same +4 gap, both lower that night). Lufia II's file-select screen read the other way
round that night (50.3 snes9x-nwa, 53.5 RetroArch): a still menu is not a fair test; Lufia II needs a reading in
the Ancient Cave before its default is trusted.

**Done in `launch.sh`:** Lufia II (`.apl2ac`), A Link to the Past (`.aplttp`), EarthBound (`.apeb`) and SMZ3
(`.apsmz3`) now use snes9x-nwa by default (when the runtime has it); `SNES_EMULATOR=retroarch` sends one back.
SMZ3 was measured on its title screen only, not in play: a play reading is still worth taking. Mystic Quest
is not on the list: it starts from a game file and its ROM header holds a per-seed randomizer string, so the
launcher cannot tell it is Mystic Quest; the player guide tells its players to write `SNES_EMULATOR=snes9x`.
Saves do not carry over between the emulators, so a game already in progress in RetroArch starts from a new
save in snes9x-nwa unless it is copied across or sent back with `SNES_EMULATOR=retroarch`.

### Block 2: Gauntlet Legends (paused part-way, then finished on 5 Dec 2026)

Each run: the per-game `.opt` and the game's `retroarch.cfg` changed by hand on the handheld, the game started
through Droidipelago, read 60 s after the game window appeared (the intro cutscene), with RetroArch's
statistics overlay on. "Underrun" is the overlay's audio underrun share, the closest thing to a crackle count
that can be read without listening; "core fps" is the overlay's frame rate.

| Run | Settings (on top of `CountPerOp=1`) | pacing | core fps | dropped | underrun | notes |
|---|---|---|---|---|---|---|
| control | **base ROM, default core options, no client, no launcher** | 52.7 | 60.2 | 234 | 0.46 % | title screen (scene differs from the AP runs) |
| control | base ROM, only `CountPerOp=1` | 59.7 | 60.1 | 230 | 0.65 % | same title screen |
| 0 | none (as shipped) | 48.6 | 60.4 | 308 | 0.60 % | frame-time deviation 30 % |
| 1 | `43screensize=320x240`, `ThreadedRenderer=True` | 57.7 | 61.0 | 188 | 0.33 % | |
| 2 | 1 + `FrameDuping=True` | 48.9 | 61.0 | 162 | 0.22 % | |
| 3 | 2 + `EnableFBEmulation=False` | 55.6 | 60.6 | 213 | 0.24 % | **broken picture**: spills past the 4:3 frame, garbage line at the top (also seen on the handheld) |
| 4 | 2 + `audio_latency=128` | 53.4 | 60.7 | 181 | **0.17 %** | best so far |
| 5 | 4 + `video_threaded=true` | 51.1 | 60.0 | 148 | 0.21 % | no gain |
| 6 | 4 + `audio_resampler_quality=1`, `audio_rate_control_delta=0.02` | 53.6 | 60.1 | 127 | 0.31 % | no gain |
| 7 | `rsp-plugin=cxd4` only | 42.6 | 49.2 | 852 | 14.9 % | the Thor cannot keep up |
| 8 | 1 + `rsp-plugin=cxd4` | 47.9 | 49.6 | 292 | 6.5 % | still cannot keep up |
| 9 | 1 + `Framerate=Fullspeed` | 55.6 | 60.1 | 187 | 0.27 % | no clear gain, and the game runs fast |
| 10 | 1 + `audio_driver=alsathread` | 55.4 | 60.0 | 430 | 0.87 % | worse than pulse |
| 11 | 1 + `audio_driver=sdl2` | 53.2 | 58.2 | 885 | n/a | SDL2 reports no audio statistics; most dropped frames of any run |

What this shows so far:

- **The crackle is not caused by the Archipelago integration.** The unpatched ROM with default options and no
  client underruns too (0.46 %), which fits a player hearing the same crackle on a PC. `CountPerOp=1`, which the
  client needs, makes it somewhat worse (0.65 % on the same screen).
- The core keeps its 60 fps throughout; what goes wrong is uneven frame times (20-40 % deviation), which
  leave the audio buffer short now and then. The 57.7 "fps" in the core sweep and the 48-58 pacing readings
  here are that unevenness, not a slow game, and pacing varies a lot from run to run for this game.
- The tips from the Archipelago community were tried where they apply: the low-level RSP (`cxd4`) is too slow
  on the Thor; `Fullspeed` changes the game's speed and did not clearly help here; WASAPI/XAudio are Windows
  drivers (the Linux ones, `alsathread` and `sdl2`, were tried instead and are no better than `pulse`).
- **Best combination so far:** 320x240 + threaded renderer + FrameDuping + `audio_latency=128`: underruns from
  0.60 % to 0.17 %. Fewer, not none. Not yet in the launcher.

#### Second sitting (5 Dec 2026, overnight, new build installed)

The whole handheld read lower than the day before (every pacing figure 5-10 fps down, Super Metroid's and
EarthBound's too; CPU at 65-70 °C, on charge), so only figures from the same sitting are compared.

| Run | Settings | core fps | dropped | underrun | picture |
|---|---|---|---|---|---|
| shipped, demo | none | 58.1 | 573 | 0.95 % | yes |
| best, intro / demo | 320x240 + threaded renderer + FrameDuping + `audio_latency=128` | 57.7 / 60.2 | 682 / 721 | 0.71 % / 0.71 % | yes |
| ParaLLEl RDP + CXD4, Vulkan | the pairing the Archipelago community reports as fixing the crackle on PC | 43.7 | 1809 | 16.5 % | **yes**: Vulkan reaches the x86 RetroArch (Turnip, Adreno 740, through FEX's thunks) |
| ParaLLEl RDP + ParaLLEl-RSP, Vulkan (intro, demo) | | 60.1-60.5 | 107-112 | 0.00 % | **none** (black) |
| Angrylion + ParaLLEl-RSP, GL | | 60.1 | 250 | 0.00 % | **none** (black) |
| Angrylion or ParaLLEl with the default HLE RSP | | 60.1 | 102-573 | 0.00 % | none: these renderers need a low-level RSP |

So:

- **The "best combination" does not hold up.** A day later it was 0.71 % against 0.95 % for the shipped
  settings in the same scene, with more dropped frames. It is not worth putting in the launcher.
- **The crackle-free setups need a low-level RSP, and none that draws keeps up here.** CXD4 draws correctly but
  runs at 44 fps under translation. ParaLLEl-RSP, the fast one, runs at full speed but draws nothing under FEX
  with either renderer (its x86 recompiler is the likely cause). The zero-underrun readings all come from runs
  with no picture, so they prove nothing about sound.
- **Item:** with ParaLLEl + ParaLLEl-RSP the client stayed connected and the room sent an item to the slot
  (a check from the Lufia II slot); with no picture its arrival could not be seen. The core sweep already
  saw an item arrive with the shipped settings.
- **Verdict for Gauntlet Legends:** leave the shipped settings; the player guide can say the sound crackles
  now and then, as it does for many players on PC. The real fix is native ARM: RetroArch for Android runs
  Mupen64Plus-Next with ParaLLEl and an LLE RSP without translation, and the client can reach it over
  loopback (see "DS and 3DS on Android emulators"). Worth trying there first.


**Thor time in all: about 5 hours**, which fits two sittings: blocks 0-2 (about 2.5 h) and blocks 3-4.
Block 4 is the one that can be dropped if time runs short.

## For the next release notes

- **Put first: SNES saves.** Lufia II, A Link to the Past, EarthBound and SMZ3 now start in Snes9x (snes9x-nwa)
  instead of RetroArch, and the two keep separate saves. A player who played one of them in RetroArch with an
  earlier Droidipelago puts `SNES_EMULATOR=retroarch` in that game's `.conf` file to carry on from that save.
- PlayStation 2 (experimental): Ratchet & Clank 2 in the ARMSX2 app, with `PS2_FOLDER`; the one-time ARMSX2
  settings (PINE on, Hardcore off). Raise the Companion's versionCode for its new `PS2_FOLDER` setting.
- Gauntlet Legends: the occasional crackle is known and kept (the player guide says so).

## Decisions

Taken 4 Dec 2026:

1. **Test rooms on archipelago.gg.** Done for the core and community seeds.
2. **Community worlds may be generated in the build area.** Done for the four Genesis/DS worlds and the two
   GameCube/PS2 worlds.
3. **GameCube and PS2:** the Android emulators are known to run well; what matters is whether the PC builds
   are fast enough inside the Droidipelago session with their clients, or whether the Android builds can be
   connected to the clients instead. Part 2 is written that way; ARMSX2 has a route, Dolphin for Android
   does not.
4. **Genesis "experimental" in the player guide:** decided by the results. **Still open:** block 3 (Master
   System, Genesis, DS) has not been run, so this carries over to the next handheld session. Fully working (patch, join, item
   both ways, no bridge errors, normal speed) drops the label; any problem keeps it, with the problem named.
5. **A faster SNES game moves to snes9x-nwa by default**, and `SNES_EMULATOR=retroarch` still sends it back
   (part 4).
