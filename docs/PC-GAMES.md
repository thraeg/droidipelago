# PC games: feasibility (roadmap workstream 3)

Can Droidipelago bring the PC games on Archipelago's core list to an Android handheld? This file answers that
for each kind of PC game. It also covers what DroidDeck already provides, the one game tested so far and how a
player would supply each kind of game. The game list and each game's facts come from [CATALOG.md](CATALOG.md)
(Archipelago 0.6.8).

Droidipelago is an unofficial fan project, not affiliated with or endorsed by Archipelago or DroidDeck.

Each claim says how it is known: **read** (DroidDeck's source or docs, a game's setup guide or source),
**tested on PC** (Windows 11 with WSL, in a Debian 11 chroot like the ones `build/build.sh --chroot`
makes), or **judgement** (not measured). Handheld tests (all on the AYN Thor) say so.

Researched 1 Dec 2026. DroidDeck `main` was at `11af783`, with release notes up to 0.7.11 (the version on
the AYN Thor).

## Short answer

| Kind | Games (core, 0.6.8) | Verdict |
|---|---|---|
| **A. Open-source port or standalone game that Droidipelago can build** | Meritous; DOOM 1993, DOOM II, Heretic (APDOOM); VVVVVV (V6AP); Faxanadu (Daxanadu); Aquaria (randomizer engine); Super Mario 64 (sm64ex); Jak and Daxter (OpenGOAL); Celeste 64; APQuest | **Most promising for Droidipelago.** The program is open source, so the build can compile it for Debian 11 (or native ARM) and ship it in the payload. The player supplies only their own game data, or nothing at all. Started by `Play.sh` like the emulators. **Meritous, APDOOM (DOOM, Heretic), V6AP and the Aquaria randomizer were built this way and joined a room on PC and on the AYN Thor; Daxanadu runs there but draws a black screen.** |
| **B. Native Linux game with a mod** | Hollow Knight, Celeste (Open World), Timespinner, Stardew Valley, Terraria, shapez, Factorio, Old School RuneScape | **Feasible through DroidDeck itself, not through Droidipelago.** DroidDeck runs native Linux Steam games under FEX. Most of these mods connect straight to the Archipelago server. The player installs game and mod through DroidDeck's Steam (or GOG/Epic), and Droidipelago's part is the guide and, at most, the text client and tracker beside it. |
| **C. Windows game with a mod, under Proton** | Proton route in the guide: Sonic Adventure 2 Battle, Subnautica, TUNIC, Dark Souls III, Undertale, Wargroove, Saving Princess, Starcraft 2 (also Celeste 64). Guide silent: A Hat in Time, Blasphemous, Bomb Rush Cyberfunk, DLC Quest, Hylics 2, Inscryption, Lingo, The Messenger, Muse Dash, Noita, Overcooked! 2, Raft, Risk of Rain 2, Satisfactory, A Short Hike, Kingdom Hearts 1 and 2 | **Possible through DroidDeck, game by game.** DroidDeck runs Windows games and any added `.exe` under an ARM64 Proton with FEX. Mod loaders installed by hand (BepInEx with its `winhttp` override, MelonLoader with .NET) fit its per-game settings. Windows-only mod managers and installers are the obstacle. Heavy 3D games are probably too slow (judgement). Droidipelago cannot launch these; its part is the guide. |
| **D. A separate Windows tool that attaches to the game's process** | The Witness, Dark Souls III (randomizer exe), Kingdom Hearts 2 (memory-reading client), Landstalker, Shivers | **Out of reach for now.** The tool must run in the same Wine prefix as the game, or read another process's memory across the translation layer. Neither has been tried on DroidDeck. |
| **E. Windows only by its guide** | Civilization VI, Choo-Choo Charles | **Out of reach**, as the guides say. |
| **F. Browser game** | Yacht Dice, Paint, Bumper Stickers, ChecksFinder (web builds) | **Should work in the handheld's own browser**, with no Droidipelago at all (CATALOG.md). |

The store or launcher is not a separate kind: DroidDeck already brings Steam, GOG, Epic, Amazon, itch.io,
Battle.net and the EA app (read, below). What matters is whether the game has a Linux build, how its mod is
installed, and whether it is light enough.

## What DroidDeck offers (read)

From DroidDeck's README, `docs/development/` and release notes, at the commit above:

- **Windows games run under an ARM64 Proton.** Proton Experimental ARM64, FEX and the Steam Linux Runtimes
  download on the first Steam start (release 0.5.0). Per-game Proton, FEX preset, DXVK/VKD3D-Proton packages and
  environment variables are set in **Games > Game environment** (`game-environment.md`). Values set there
  override Steam launch options. This is where BepInEx's `WINEDLLOVERRIDES="winhttp=n,b"` would go.
- **Any Windows `.exe` can be added as a game** (`added-games.md`): the Library's **+** picks an exe from
  internal storage or a card. It becomes a non-Steam shortcut run by `droiddeck-proton-arm64`, with name,
  target, start-in folder and launch options editable. This is the route Celeste 64's guide describes ("add as
  a non-Steam game, run with Proton").
- **Native Linux Steam games run under FEX.** "Linux games run under FEX out of the box", including Unity
  games (0.5.0). Games that also have a Windows build stay on Proton by default; **Linux x86 (FEX)** in the
  game's compatibility settings picks the Linux build. Stardew Valley's Linux build is named as working in the
  0.6.0 notes. The x86-64 client's "DroidDeck direct" tool runs Linux games without Steam's container, on
  DroidDeck's Ubuntu root filesystem (26.04 on the Thor in December 2026) (`x86-64-steam-client.md`). DroidDeck's bottom-screen research
  (`bottom-screen.md`) lists an AYN Thor dual-screen mod that is a **SMAPI** mod running inside Stardew Valley
  on DroidDeck. That is evidence that a Linux mod loader works there.
- **Mod loaders and runtimes:** .NET Desktop and .NET Core install from DroidDeck's Windows components;
  0.5.0 fixed this because it "blocked MelonLoader mods". 32-bit games load at their preferred address so
  "game and mod loaders that patch them at start work again" (0.7.0). Unity games under FEX keep TSO on, since
  without it they deadlock (`game-environment.md`).
- **Stores:** GOG, Epic and Amazon installs in the launcher (`stores.md`); itch.io installs Windows builds,
  free games included, but "Linux builds are listed but cannot be installed yet" (`itch-install.md`).
  Battle.net runs Blizzard's own client in Proton; the EA app and Xbox store are also there.
- **A Flatpak store and a KDE desktop** (DroidDeck's Desktop mode) exist. Mod managers with a Linux build
  (Lumafly, Olympus, r2modman) could run there. Not checked.

Droidipelago itself is a **script session** (Desktop tab > + > Script, `Play.sh`). DroidDeck's Steam and
store games run in their own sessions. Whether a script session and a Steam game can run side by side, which
a Droidipelago text client beside a Steam game would need, is not known. Most kind B and C mods do not need
it, because they connect to the server themselves.

## Kind A in detail: what each port needs

| Game | Upstream builds | Source and licence (read) | Player supplies | Notes |
|---|---|---|---|---|
| **Meritous** | Windows and **Linux** (`meritous-ap` 1.4.2) | [FelicitusNeko/meritous-ap](https://github.com/FelicitusNeko/meritous-ap), GPL-3.0, C with apclientpp | **nothing** | Tested on PC and the AYN Thor, below. Its own gamepad code is commented out; Droidipelago's patch adds SDL GameController support (`build/patches/meritous-ap/`), tested on PC with a virtual controller, not yet on a handheld. The upstream Linux build needs glibc 2.38 and system SDL2 and OpenSSL 3, so it does not run on Debian 11. Built from source instead |
| DOOM 1993, DOOM II, Heretic | Windows; "LEGACY" Ubuntu 22.04 tarball for 1.2.0 | [Daivuk/apdoom](https://github.com/Daivuk/apdoom), GPL-2.0, C (Crispy DOOM) | `DOOM.WAD`, `DOOM2.WAD`, `HERETIC.WAD` from their copy | Same approach as Meritous. The Ubuntu 22.04 build needs glibc 2.35, so build for Debian 11 |
| VVVVVV | Windows (`V6AP-win.zip`) | [N00byKing/VVVVVV](https://github.com/N00byKing/VVVVVV) `archipelago` branch; VVVVVV's own source licence (non-commercial, read upstream before shipping) | `data.zip` from their Steam or GOG copy | Builds with CMake and SDL2 on Linux upstream *(judgement: the fork's Linux build is untested)* |
| Faxanadu | Windows | [Daivuk/Daxanadu](https://github.com/Daivuk/Daxanadu), MIT, C++ | `Faxanadu (U).nes` | Its own NES emulation inside; a Linux build has not been tried *(judgement: small C++ program)* |
| Aquaria | Windows, **Linux tar and AppImage** (1.5.2) | [tioui/Aquaria_Randomizer](https://github.com/tioui/Aquaria_Randomizer) | the bought game's data folder | DroidDeck runs x86 AppImages (README). The Linux tar build is the easiest next test |
| Super Mario 64 | built by the player | sm64ex AP fork | US or JP ROM **at build time** | The result contains Nintendo's assets, so it must be built on the handheld. That needs a toolchain in the payload (large job, CATALOG.md) |
| Jak and Daxter | Windows and Linux (OpenGOAL) | open-goal/jak-project (ISC) + ArchipelaGOAL | PS2 disc data | Three processes and a compiler window; heavy *(judgement)* |
| Celeste 64 | Windows (`Celeste64.exe`) | [PoryGoneDev/Celeste64](https://github.com/PoryGoneDev/Celeste64), C# (.NET); licence not detected on the fork | nothing (free) | Either the guide's route (add the exe in DroidDeck, Proton), or a `linux-x64` .NET build if its licence allows |
| APQuest | inside Archipelago | Archipelago (MIT) | nothing | Already in the payload; needs a "client-only game" mode in the launcher and controller input (CATALOG.md) |

## Meritous gamepad patch (tested on PC and on the AYN Thor)

`build/patches/meritous-ap/02-gamecontroller.patch` adds `src/gamecontroller.c`: it opens every SDL game
controller and installs an SDL event filter that rewrites controller events into the keyboard events Meritous
already handles. The game, map, help and ending screens therefore all work with a pad, with no change to
their own input code. Layout and build steps are in that folder's README: D-pad or left stick for the arrows,
A Space (attack), B Enter (activate), X C (artifact), Y Tab (map), Start P (pause), Back Esc, left
shoulder H (help).

Tested on PC, 2 Dec 2026, in the Debian 11 build system with its SDL 2.0.14 (the version the payload would
bundle):

- A test program fed an SDL virtual game controller through the same file. Every mapped button gave its key
  down and up; the stick gave arrow keys with hysteresis (pressed past 16000, released under 12000); unmapped
  buttons and the right stick gave nothing.
- The patched game still started, took keyboard input and joined a room.
- One finding on the way: the filter must let SDL's raw joystick events through, because SDL builds its
  controller events from them in an event watcher that only sees accepted events.

On the AYN Thor the same patch works through DroidDeck's virtual pad (next section). Not tried: the Thor's
physical buttons. The DroidDeck profile route stays documented in
[CONTROLLER-PROFILES.md](CONTROLLER-PROFILES.md) for other keyboard-only games.

## On the AYN Thor: Meritous, APDOOM, V6AP, Aquaria, Daxanadu (tested on a handheld)

2 Dec 2026, DroidDeck 0.7.11. The PC builds in the next section, plus the patched Meritous, were copied with their bundled
libraries into one test app beside Droidipelago (`/opt/droiddeck-apps/<name>`, `fex on`) and started one at a
time by DroidDeck's script runner. The six-game room from the PC test was hosted on the Thor itself by the
Droidipelago runtime's `MultiServer.py` on 127.0.0.1. Input went through DroidDeck's virtual pad and keyboard
(`droiddeckctl input pad`, `input stick`, `input key`), not the physical buttons; the shoulder triggers cannot
be pressed that way. Frame rates are from `droiddeckctl pacing`. The test app, with the tester's game data,
was removed afterwards.

| Game | Joined the room | Pad | Frame rate | Found |
|---|---|---|---|---|
| Meritous (gamepad patch) | **yes** ("Connected") | **works**: B through the warning, D-pad in the menu, A starts, Y map, Start pause, stick moves | 23 fps of 30 (earlier run) | nothing new |
| DOOM 1993 (APDOOM) | **yes** | **only with a config** (below) | 35 fps, full speed | once, holding the left stick forward in E1M1 left the level for APDOOM's level-select screen; not explained, needs a hands-on check |
| Heretic (APDOOM) | **yes** | not tried | not measured | its first connection attempts came before the server was up; it retried and joined |
| VVVVVV (V6AP) | **yes** | **works** (A past the title) | 118 fps on the menu (the screen's 120 Hz) | prints "[No fonts&lang folders]" and draws "?" glyphs: ship `desktop_version/fonts` and `desktop_version/lang` from the source tree beside the binary |
| Aquaria (randomizer) | **yes** | **works** (moves the menu cursor) | 118 fps on the menu | draws in a small window in a corner, not full screen: set full screen and the resolution in `usersettings.xml` |
| Faxanadu (Daxanadu) | not reached | — | 119 in its own overlay | **black screen**: only the game's "FPS" text is drawn. DroidDeck's only OpenGL is Mesa's zink (over Vulkan), and `LIBGL_ALWAYS_SOFTWARE=1` just fails ("ZINK: CPU device requested but none found"), so the game's own drawing is what fails under zink. Not investigated further |

**DOOM and Heretic need a pad config.** Crispy DOOM reads a pad only with `use_joystick 1`, `use_gamepad 1`
and a non-empty `joystick_guid` (it falls back to the first pad); with those set, button numbers are SDL
GameController buttons, and the triggers are virtual buttons 21 (left) and 22 (right) with Debian 11's SDL
2.0.14. No pad button opens the menu unless `joyb_menu_activate` is set. Passed with `-extraconfig`, this
worked on the Thor (Start opened the menu, the right stick turned, the left stick moved on the level-select
screen):

```
use_joystick 1
use_gamepad 1
joystick_guid "00000000000000000000000000000000"
joystick_index 0
joystick_x_axis 2
joystick_y_axis 1
joystick_strafe_axis 0
joystick_look_axis -1
joyb_fire 22
joyb_use 0
joyb_speed 9
joyb_strafe -1
joyb_menu_activate 6
joyb_toggle_automap 4
joyb_prevweapon 2
joyb_nextweapon 3
joyb_useartifact 1
joyb_invleft 13
joyb_invright 14
```

That is: right trigger fire, A use (and back in menus), left shoulder run, Start menu, Back map, X and Y
weapons, B and the D-pad's left and right for Heretic's artifacts. The trigger was not pressed in this test.
The launcher would write this file on first run.

**Faxanadu's ROM:** Daxanadu checks the ROM's checksum. Of the tester's two dumps of the US release, the one
with header byte 6 = `0x11` (md5 `c6c826df…`) passed; the other (byte 6 = `0x10`, md5 `0fd8112a…`) stopped
with "Wrong ROM checksum". The player guide would need to name the right dump.

Not tested on the Thor: playing to a location check, sound, screen-off and resume, the physical buttons, DOOM
II.

## Built for Debian 11 and joined to a room: APDOOM, V6AP, Daxanadu, Aquaria (tested on PC only)

2 Dec 2026. Each was built from its upstream source in a Debian 11 system (the one the payload's libraries come
from). Each was then started under a virtual display against a local room of six games, generated and hosted
by the payload's own Archipelago 0.6.8, whose worlds already include all of these (`doom_1993`, `heretic`,
`faxanadu`, `aquaria`, `v6`, and also `doom_ii`, `celeste64`, `jakanddaxter`, `sm64ex`, `apquest`). Data came
from the tester's own copies. Nothing was played, and nothing was tried on a handheld.

| Game | Source (commit) | Build changes for Debian 11 | Result |
|---|---|---|---|
| DOOM 1993, Heretic | `Daivuk/apdoom` `ca74f17` | CMake 3.31 (Kitware tarball); `-DENABLE_AP_GEN_TOOL=OFF` (that tool's SDL fails to configure) | `crispy-doom` and `crispy-heretic` **joined the room** with `-apserver host:port -applayer Name -game doom` (or `heretic`) and `APDOOM.WAD`/`APHERETIC.WAD` beside them. DOOM II uses the same binary, not tried |
| VVVVVV | `N00byKing/VVVVVV` `archipelago` `9688465` | CMake 3.31 (its APCpp wants 3.24); **SDL 2.30.9** built from source (FAudio needs 2.24, Debian 11 has 2.0.14). The payload already builds SDL 2.30.9 for PopTracker | **Joined the room** with `-v6ap_name Name -v6ap_ip host:port`, `data.zip` from the Steam copy beside it. Needs an audio device or `SDL_AUDIODRIVER=dummy`, else it crashes |
| Faxanadu | `Daivuk/Daxanadu` `e84c0b2` | Build only the `Daxanadu` target (the ROM tool has Windows include paths); link with `-ldl -lpthread` | Starts, loads `Faxanadu (U).nes`, patches it. Needs `FCEUX.pal` and `assets/` beside it. **Not joined:** the room is typed into its own in-game menu, which needs input this test did not send |
| Aquaria | `tioui/Aquaria_Randomizer` `4cb0632` | CMake 3.31 (wants 3.28); `-std=gnu++17 -include functional -include filesystem` for gcc 10; Debian packages for Lua 5.1, Ogg/Vorbis, FreeType, FTGL, OpenAL, wxWidgets 3.0 | **Joined the room** with `--name Name --server host:port`, run from a copy of the Linux Steam depot with `aquaria_randomizer`, `randomizer_files/`, `usersettings.xml` and `cacert.pem` added |

What the player would supply, checked against the tester's copies:

| Game | File | Checked |
|---|---|---|
| DOOM 1993 | `DOOM.WAD`, The Ultimate Doom 1.9 (md5 `c4fe9fd9…`) | joined |
| DOOM II | `DOOM2.WAD` 1.9 (md5 `25e1459c…`) | present, not run |
| Heretic | `HERETIC.WAD` 1.3 (md5 `66d686b1…`) | joined |
| VVVVVV | `data.zip` from any platform's copy (Steam Linux depot 70303 used) | joined |
| Aquaria | the game folder (`data`, `gfx`, `mus`, `sfx`, `scripts`, `vox`, …) from any platform's copy (Steam Linux depot 24423 used) | joined |
| Faxanadu | `Faxanadu (U).nes`, the original US release (Daxanadu's README: Rev A untested) | starts |
| Super Mario 64 | US `.z64` (sha1 `9bef1128…`), at build time | present, not built |
| Jak and Daxter | an unmodified retail PS2 ISO; ArchipelaGOAL supports every retail PAL, NTSC-U (black label or Greatest Hits) and NTSC-J build | present, not built |

Licences still to settle before any of these ship: V6AP is under VVVVVV's non-commercial source licence; the
Aquaria randomizer's engine code is GPL-2.0, and `CONTENT-LICENSE.txt` covers its own content. Daxanadu and
APDOOM are MIT and GPL-2.0. The CMake and SDL builds would join the pinned inputs in `01-download.sh`.

## Tested: Meritous, joined to a room (tested on PC and on the AYN Thor)

1 Dec 2026, Windows 11, WSL. Built in a copy of the `bullseye` donor chroot. Run in a copy of the `clean`
Debian 11 chroot with nothing preinstalled; copies were used so other sessions' chroots stayed untouched.

**Build** (in Debian 11, gcc 10.2):

1. `meritous-ap` at tag `v1.4.2` (`f5cc7ff`), with its git submodules (apclientpp, nlohmann json,
   websocketpp 0.8.2, wswrap, valijson; valijson's own test-suite submodule is not needed).
2. Debian packages: `build-essential libsdl2-dev libsdl2-image-dev libsdl2-mixer-dev libssl-dev zlib1g-dev
   libasio-dev`. Asio (1.18.1) is not a submodule; Debian's standalone headers work.
3. Two fixes for gcc 10, neither changing the game:
   - `src/levelblit.c` has three declarations directly after a `case` label, which C allows only from C23.
     Adding `;` after the label (`case 30:;`, `case 26:;`, `case 30:;` at lines 2342, 2579, 2586) fixes it.
   - The C++ part needs C++17: `make meritous_linux AP_DEFINES="-DASIO_STANDALONE -std=gnu++17"` with
     `AP_INCLUDES` leaving out the missing `src/submodules/asio/include`.
4. Libraries: everything `ldd` lists, minus what `05-runtime.sh` already leaves to the system (C library, C++
   runtime, GL, X11, audio servers, systemd/udev). That is 50 libraries, 19 MB, mostly SDL2_mixer's codecs. The
   game folder is 26 MB in all. SDL2 also needs `libwayland-client`, `-cursor` and `-egl`, which DroidDeck's
   system has but a bare Debian 11 does not; they were copied in for the test only.

**Run:** a solo multiworld (one Meritous player, default options) was generated with the payload's own Python
and Archipelago (`Generate.py`) and hosted with its `MultiServer.py` on 127.0.0.1. `meritous-ap.json` in
the game folder pointed at it (`"ap-enable": true`, server `ws://127.0.0.1`, the slot name). The game ran on
a virtual X display (Xvfb) with `LD_LIBRARY_PATH` set to its library folder. Keys were sent with `xdotool`.

**Results:**

- The title screen shows "AP Enabled". Starting a new game connected: the server logged "Player1 (Team #1)
  playing Meritous has joined. Client(0.6.0)" and the game printed "Connected and ready to go".
- After the server was restarted, the game **reconnected by itself**.
- An item sent from the server (`/send Player1 Map`) **arrived**. The game logged
  `#0: Unknown (593004) from out of nowhere`, and 593004 is Meritous's "Map". The game shows the name as
  "Unknown", a cosmetic gap in its name lookup.
- Not tested on PC: sending a location check by playing, and sound (the test used SDL's dummy audio
  driver).

**On the AYN Thor** (2 Dec 2026, DroidDeck 0.7.11, Android 13; tested on a handheld):

- The same build (game folder of 26 MB, without the three Wayland libraries) was copied into a test app beside
  Droidipelago, `/opt/droiddeck-apps/<name>` with `entry` and `fex on`, and run with DroidDeck's script
  runner, the way DroidDeck runs `Play.sh`. Its script started `MultiServer.py` from the Droidipelago runtime
  already unpacked on the device (a solo room on 127.0.0.1), then the game. The test app was removed afterwards.
- DroidDeck's guest system had every library the game left to the system, including Wayland's. SDL used X11
  (`SDL_VIDEODRIVER=x11` from the session). The game filled the top screen, scaled from 640x480 and
  pillarboxed.
- Keys sent with `droiddeckctl input key ENTER` went through the warning, title and intro. The game then
  **joined the room** ("Player1 ... playing Meritous has joined. Client(0.6.0)").
- The room server was restarted with a console; the game **rejoined by itself**. `/send Player1 Map` **arrived
  in-game**, with the game's own message "A ripple from out of nowhere reveals the labyrinth within the Atlas
  Dome [TAB]".
- Frame rate in the first room, from `droiddeckctl pacing` (20 s): **23.3 fps on screen** against the game's
  own 30 fps target (`frame_len = 33` ms). 78 % of frames were 33 ms apart, the rest 42 or 59 ms. Playable for
  this game, but not at full speed *(judgement)*.
- The virtual pad's A button did nothing. The game's `HandleGamepad()` call is commented out in v1.4.2, so
  the game reads only the keyboard. DroidDeck's controller profiles (0.7.0) can map buttons to keys (arrows,
  Space, Enter, Tab, C). That was read, not tried; see [CONTROLLER-PROFILES.md](CONTROLLER-PROFILES.md). A patch now
  adds gamepad support instead (below).
- Not tested on the Thor: a location check by playing, whether sound is heard (no audio error was logged),
  screen-off and resume, and a long session.

**Licence finding:** Debian packages Meritous but strips its music, which came mostly from modarchive.org
with unclear terms (Debian bug #465532). meritous-ap ships those tracks in `dat/m`. Droidipelago should ship
the GPL program and its other data **without the music**. The player can drop in the music folder from the
upstream release zip if they want it.

## How the player supplies the game

Nothing copyrighted ships, as for ROMs today.

- **Kind A (ports):** Droidipelago builds the open-source program from a pinned tag and ships it inside
  `runtime/payload.tar.gz`, never as a loose ELF file in the zip folder. Its licence goes in `LICENSES.txt`
  (GPL source offer: the pinned tag and patches). The player's own files go in a new folder beside `roms/`,
  for example `Droidipelago/pcgames/doom/DOOM.WAD`, copied from their own Steam or GOG install. Meritous needs
  none. These games have no patch file; the slot and server come from a game file (`SLOT=`, `SERVER=`), which
  the launcher already supports for Final Fantasy. Updates come with Droidipelago releases, like the
  emulators. A new upstream version is a rebuild and a pin change.
- **Kinds B and C (store games with mods):** the player buys and installs the game through DroidDeck (Steam,
  GOG, Epic) and installs the mod the way its guide says. Droidipelago ships nothing of the game or the mod.
  Keeping the mod up to date is the player's job, with the game's own mod manager where it runs (Lumafly,
  Olympus, SMAPI and tModLoader have Linux builds; r2modman, BrandenEK's Mod Installer and RML are Windows
  programs). Droidipelago's player guide can carry a short page per game that is known to work. That needs
  handheld testing, and someone who owns the game.

## Meritous in the launcher (tested on PC)

Meritous is now part of the download, started by `Droidipelago.sh` like the emulated games:

- **Build:** `build/04e-meritous.sh` compiles meritous-ap `v1.4.2` in the Debian 11 donor from GitHub
  tarballs pinned in `build/meritous.lock` (the game and its five submodules), applies
  `build/patches/meritous-ap/`, and stages the game, `dat/a`, `dat/d`, `dat/i` and only `dat/m/manifest.json`
  (the game exits without the music list, and plays silently without the music files). SDL, its codecs and
  OpenSSL go in `meritous/lib` inside the payload: 29 libraries once those already in `runtime/lib` are
  dropped, 12 MB in all. `LICENSES.txt` has its entry; the release carries the source tarballs and the patches
  (`dist/meritous-sources/`).
- **Player:** no ROM. A game file in `Droidipelago/patches` with `GAME=meritous`, `SLOT=` and `SERVER=`
  (and `PASSWORD=`, `ROOM=` if wanted) starts it; the player guide says so.
- **Launcher:** a `GAME=` line sends the game file to `launch-pcgame.sh`. It writes `meritous-ap.json` from the
  game file and runs the game from a folder of its own under the game file's data folder (with `dat` linked
  from the runtime), so its save and settings stay per game file. Archipelago's text client joins the same
  slot beside it (`TextOnly`), which feeds the companion page and the launcher's room-connection loop. A game
  file naming a game the runtime lacks, or one without `SERVER=`, ends in the usual full-screen message (no-ROM
  test cases N and O).

Tested on PC, 3 Dec 2026: `build/build.sh --chroot` built the download, and every check and all 13 no-ROM
cases passed. In a copy of the clean Debian 11 system with a virtual display, `Droidipelago.sh` was started
from the unzipped download with `Meritous.txt` (`GAME=meritous`, `SLOT=Player1`, a local room). The title
showed "AP Enabled"; after Enter the game printed "Connected and ready to go as Player1", and the room logged
both the game ("playing Meritous") and the text client ("viewing Meritous, TextOnly"). `/send Player1 Map`
arrived in the game. The companion page answered. When the game was ended, the launcher and its helpers
stopped (within 8 seconds in one run; in another they were all gone 30 seconds later).

Not tested: this download on a handheld, a room on archipelago.gg (the game adds `ws://`, not `wss://`), a
password, and quitting from the game's own menu.

## Next steps

1. **Meritous from the download on the Thor:** physical buttons, sound, a location check by playing,
   screen-off and resume, quitting from the game, a room on archipelago.gg. Then offer the gamepad patch
   upstream.
2. **On the handheld, the rest:** the DOOM level-select jump; Daxanadu's black screen under zink;
   VVVVVV's fonts and Aquaria's full screen.
3. **APDOOM** next, the same way as Meritous (`launch-pcgame.sh`): the player's WAD in a folder of its own,
   and the pad config above.
4. **One kind B game on a handheld**, owned by the tester: Stardew Valley (SMAPI) or Hollow Knight
   (Lumafly) through DroidDeck's Steam with **Linux x86 (FEX)**. That shows whether a Linux mod loader and the
   Archipelago mod reach a room, and gives the guide its first PC page.
5. **One kind C game:** Celeste 64 (free; add the exe in DroidDeck) is the cheapest Proton test.
