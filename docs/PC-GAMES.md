# PC games: feasibility (roadmap workstream 3)

Can Droidipelago bring the PC games on Archipelago's core list to an Android handheld? This file answers that
for each kind of PC game. It also covers what DroidDeck already provides, the one game tested so far and how a
player would supply each kind of game. The game list and each game's facts come from [CATALOG.md](CATALOG.md)
(Archipelago 0.6.8).

Droidipelago is an unofficial fan project, not affiliated with or endorsed by Archipelago or DroidDeck.

> Since recipes ([RECIPES.md](RECIPES.md)), each game's details are in `build/files/recipes/<game>.yaml`, and `pcgame.py`
> does what `steam_mods.py prepare` and `launch-pcgame.sh` are said to do for single games below.

Each claim says how it is known: **read** (DroidDeck's source or docs, a game's setup guide or source),
**tested on PC** (Windows 11 with WSL, in a Debian 11 chroot like the ones `build/build.sh --chroot`
makes), or **judgement** (not measured). Handheld tests (all on the AYN Thor) say so.

Researched 1 Dec 2026. DroidDeck `main` was at `11af783`, with release notes up to 0.7.11 (the version on
the AYN Thor).

## Short answer

| Kind | Games (core, 0.6.8) | Verdict |
|---|---|---|
| **A. Open-source port or standalone game that Droidipelago can build** | Meritous; DOOM 1993, DOOM II, Heretic (APDOOM); VVVVVV (V6AP); Faxanadu (Daxanadu); Aquaria (randomizer engine); Super Mario 64 (sm64ex); Jak and Daxter (OpenGOAL); Celeste 64; APQuest | **Most promising for Droidipelago.** The program is open source, so the build can compile it for Debian 11 (or native ARM) and ship it in the payload. The player supplies only their own game data, or nothing at all. Started by `Droidipelago.sh` like the emulators (`launch-pcgame.sh`). **Meritous, APDOOM (DOOM, Heretic), V6AP and the Aquaria randomizer were built this way and joined a room on PC and on the AYN Thor; Daxanadu runs there but draws a black screen. APQuest, already in the payload, starts from the launcher (tested on PC). Celeste 64 does not build from its published source; sm64ex and OpenGOAL are assessed on paper (below).** |
| **B. Native Linux game with a mod** | Hollow Knight, Celeste (Open World), Timespinner, Stardew Valley, Terraria, shapez, Factorio, Old School RuneScape | **Built for Hollow Knight and Stardew Valley** ("Steam games" below), from the player's own Steam copy in DroidDeck. DroidDeck runs native Linux Steam games under FEX. Most of these mods connect straight to the Archipelago server. The player installs the game through DroidDeck's Steam (or GOG/Epic). Droidipelago could install the pinned mod, write its connection settings and run the text client beside it, through a Steam launch-options wrapper or a Decky plugin (the design below; what was built is under "Steam games"). |
| **C. Windows game with a mod, under Proton** | Proton route in the guide: Sonic Adventure 2 Battle, Subnautica, TUNIC, Dark Souls III, Undertale, Wargroove, Saving Princess, Starcraft 2 (also Celeste 64). Guide silent: A Hat in Time, Blasphemous, Bomb Rush Cyberfunk, DLC Quest, Hylics 2, Inscryption, Lingo, The Messenger, Muse Dash, Noita, Overcooked! 2, Raft, Risk of Rain 2, Satisfactory, A Short Hike, Kingdom Hearts 1 and 2 | **Possible through DroidDeck, game by game.** DroidDeck runs Windows games and any added `.exe` under an ARM64 Proton with FEX. Mod loaders installed by hand (BepInEx with its `winhttp` override, MelonLoader with .NET) fit its per-game settings. Windows-only mod managers and installers are the obstacle. Heavy 3D games are probably too slow (judgement). The same wrapper could serve these, or DroidDeck's "Start without Steam" (`droiddeck-proton-run --app`) from Droidipelago's tile (design below, not built). First picks, Undertale and Wargroove, tested under Wine on PC, with a Thor plan: [STEAM-WINDOWS.md](STEAM-WINDOWS.md). |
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

Droidipelago itself is a **script session** (Desktop tab > + > Script, `Droidipelago.sh`). DroidDeck's Steam and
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
| Celeste 64 | Windows (`Celeste64.exe`) | [PoryGoneDev/Celeste64](https://github.com/PoryGoneDev/Celeste64), C# (.NET 9); `Source` MIT, `Content` owned by Maddy Makes Games, FMOD binaries | nothing (free) | Does not build from published source: it needs a Foster revision that was never published (below). The guide's route (the Windows exe under Proton) remains |
| APQuest | inside Archipelago | Archipelago (MIT) | nothing | In the launcher (`GAME=apquest`) with a gamepad patch, tested on PC (below) |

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
| DOOM 1993 (APDOOM) | **yes** | **only with a config** (below) | 35 fps, full speed | once, holding the left stick forward in E1M1 left the level for APDOOM's level-select screen. Explained later: APDOOM puts a pick-up in each level that returns to the level select when walked over (`SPR_LVST`, `p_inter.c`) |
| Heretic (APDOOM) | **yes** | not tried | not measured | its first connection attempts came before the server was up; it retried and joined |
| VVVVVV (V6AP) | **yes** | **works** (A past the title) | 118 fps on the menu (the screen's 120 Hz) | prints "[No fonts&lang folders]" and draws "?" glyphs: ship `desktop_version/fonts` and `desktop_version/lang` from the source tree beside the binary |
| Aquaria (randomizer) | **yes** | **works** (moves the menu cursor) | 118 fps on the menu | draws in a small window in a corner, not full screen: set full screen and the resolution in `usersettings.xml` (done by the launcher: "V6AP (VVVVVV) and Aquaria in the launcher") |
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

Corrected by the launcher test below: `joyb_fire 22` can never fire, because Crispy reads only its virtual
buttons 0 to 19, and the A/B menu behaviour needed a patch. "APDOOM in the launcher" has the settings that
work.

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
  handheld testing, and someone who owns the game. Beyond a guide, Droidipelago could install the mod itself,
  downloaded on the device from a pinned release ("Kinds B and C beyond a guide" below).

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
  test cases `gamefile-unknown-game` and `meritous-no-server`).

Tested on PC, 3 Dec 2026: `build/build.sh --chroot` built the download, and every check and all 13 no-ROM
cases passed. In a copy of the clean Debian 11 system with a virtual display, `Droidipelago.sh` was started
from the unzipped download with `Meritous.txt` (`GAME=meritous`, `SLOT=Player1`, a local room). The title
showed "AP Enabled"; after Enter the game printed "Connected and ready to go as Player1", and the room logged
both the game ("playing Meritous") and the text client ("viewing Meritous, TextOnly"). `/send Player1 Map`
arrived in the game. The companion page answered. When the game was ended, the launcher and its helpers
stopped (within 8 seconds in one run; in another they were all gone 30 seconds later).

On the AYN Thor, 3 Dec 2026 (DroidDeck 0.7.11): the same download (payload `6c23da73306c7fea`) was unzipped
to a folder in Download with a test room's multiworld and `Meritous.txt` (`GAME=meritous`, a local room), and
started from its own Script tile through a test wrapper that hosted the room on the Thor with the runtime's
`MultiServer.py` first. The launcher wrote the settings, the title showed "AP Enabled", and after B the game
joined; the room logged the game and the text client. An item sent from the room arrived in the game. The
frame rate was 21 fps (`droiddeckctl pacing`). Through DroidDeck's virtual pad, the D-pad and A, B, Y and Start
worked. Select and B went back to the title, Select there quit the game, and the session ended within
6 seconds. The test folder, tile and room were removed afterwards. The text client's first attempt came
before the test room was up; it joined after a `/connect`, which a real room would not need.

Not tested: the Thor's physical buttons, sound, a room on archipelago.gg (the game adds `ws://`, not
`wss://`), a password, and screen-off and resume.

## APDOOM in the launcher: DOOM, DOOM II, Heretic (tested on PC and on the AYN Thor)

APDOOM is now part of the download, started the same way as Meritous:

- **Build:** `build/04f-apdoom.sh` compiles Daivuk/apdoom at `ca74f17` with its APCpp submodule (Daivuk's
  fork) and APCpp's own IXWebSocket and JsonCpp, all GitHub tarballs pinned in `build/apdoom.lock`, together
  with Kitware's CMake 3.31.6 (Debian 11's 3.18 is too old; it is used for the build only and does not ship).
  The map-generator tool is left out (`-DENABLE_AP_GEN_TOOL=OFF`). `build/lib-source.sh` holds the fetch,
  CMake and library-bundling helpers, so later games can share them. Staged: `crispy-doom`, `crispy-heretic`,
  `libAPCpp.so`, APDOOM's own `APDOOM.WAD` and `APHERETIC.WAD`, and 31 libraries once those already in
  `runtime/lib` are dropped (17 MB). Licences: Crispy is GPL-2.0-or-later and the APCpp fork is GPL-3.0
  (its LICENSE file, added after the pinned commit, is pinned by checksum too), so the whole is GPL-3.0. The
  release carries the source tarballs and the patch (`dist/apdoom-sources/`).
- **One patch** (`build/patches/apdoom/`): on a gamepad, A chooses (and answers yes) and B goes back (and
  answers no) in the menus, and A enters a level from APDOOM's level-select screen. Crispy uses the fire and
  use buttons for these, so with fire on the right trigger, A would have gone back.
- **Player:** their own IWAD in `Droidipelago/roms` (`DOOM.WAD`, which must be The Ultimate DOOM;
  `DOOM2.WAD`; `HERETIC.WAD`; any case, or named in `ROM=`), and a game file with `GAME=doom`, `doom2` or
  `heretic`, `SLOT=` and `SERVER=`. Without the IWAD the launcher stops with a message naming the file
  (no-ROM case `doom-no-wad`).
- **Launcher:** the game runs from `<data>/game` with the two APDOOM WADs linked in, so its saves
  (`AP_<seed>_<slot>`) stay per game file. The server address goes in without `ws://` or `wss://` (APCpp tries
  `wss://` first, then `ws://`). On the first start both of Crispy's settings files are written with the
  pad settings below; after that the game keeps them, so changes in its own menus stay.
- **The game waits for the room.** APDOOM gives up on a room that has not answered within about a minute and
  stops with "Failed to initialize Archipelago." So `launch-pcgame.sh` now starts a PC game only once the
  text client has joined (or after 90 seconds regardless), while launch.sh's loop wakes a paused room. That
  loop now also treats the client's "Connect call failed" as a room that is not up yet. Before, it only
  recognised "Connection refused by the server".

The pad settings, as written for both of Crispy's files (each ignores the other's lines):

```
use_joystick 1
use_gamepad 1
joystick_guid "00000000000000000000000000000000"
joystick_index 0
joystick_x_axis 2
joystick_y_axis 1
joystick_strafe_axis 0
joystick_look_axis -1
joystick_physical_button15 22
joyb_fire 15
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

Crispy's `joyb_` values are its "virtual" buttons 0 to 19, each standing for an SDL button (by default the
same number). The triggers are SDL buttons 21 and 22 to Crispy, past its 20 virtual ones, so `joyb_fire 22`
never fires. Fire goes on virtual button 15, SDL's "misc" button that a handheld does not have, pointed at the
right trigger. `use_joystick` and the `joyb_` lines belong in the first file and the rest in the second;
with only the second file written, Start did not open the menu.

Tested on PC, 3 Dec 2026: `build/build.sh --chroot` built the download, and every check and all 14 no-ROM
cases passed. The cases ran in a separate copy of the clean system, because another session was using the
shared one at the time.

On the AYN Thor, 3 Dec 2026 (DroidDeck 0.7.11): the download was copied to a folder in Download with the test
room and the tester's own `DOOM.WAD` (The Ultimate DOOM) and `HERETIC.WAD`, and started from its own Script
tile through the test wrapper that hosts the room on the Thor. Input went through DroidDeck's virtual pad,
stick and trigger (`droiddeckctl input pad`, `stick`, `trigger`).

- **DOOM:** the launcher waited 6 to 16 seconds for the test room, then the game joined first time. Start
  opened the menu; A chose Play; the level-select screen showed the seed's first level unlocked, and A entered
  it. In E1M1 the right stick turned, X and Y changed weapons, and the right trigger fired (ammo 50 to 48). A
  shotgun sent from the room arrived ("Received Shotgun from Archipelago") and showed in the status bar. 35 fps,
  the game's full speed. Quit Game from the in-game menu, then A for yes, ended the game (exit 0), and the
  session was gone 7 seconds later.
- **Heretic:** the same, from the menu into the first level. The room's Ethereal Crossbow arrived, the game
  switched to it, and the right trigger fired it. 34.5 fps.
- **Found:**
  - **The game must not start before the room answers** (fixed as above). Before the fix, the first DOOM
    start showed APDOOM's "Failed to initialize Archipelago" box.
  - **The pad needed both settings files** (above).
  - **One start of seven (DOOM and Heretic together) crashed:** a segmentation fault 3 seconds in, just after the title music started. The
    launcher's retry started it cleanly. The cause is not known; the music path under x86 translation is the
    first suspect.
- The test folder, its WADs, the test room and the tile were removed afterwards.

Not tested: a location check by playing, DOOM II (no `DOOM2.WAD` at hand), sound, the Thor's physical
buttons, screen-off and resume, a room on archipelago.gg, a password, and quitting Heretic from its menu.

## One library folder for the PC games

Meritous and APDOOM are built against the same Debian libraries, and 28 of them (SDL, SDL_mixer and its
codecs, OpenSSL, 9.2 MB) were in both `meritous/lib` and `apdoom/lib`. The payload's gzip does not notice a
file it has already packed, so the download carried them twice. `05-runtime.sh` now moves every library that
two or more PC games carry byte for byte into `pcgames/lib`, once (one that differs stays with each game), and
`launch-pcgame.sh` looks in the game's own `lib`, then `pcgames/lib`, then `runtime/lib`. A new PC game joins
the `PCGAMES` list in `05-runtime.sh`. What each game keeps of its own: Meritous `libSDL2_image`; APDOOM
`libAPCpp.so`, `libSDL2_net` and `libsamplerate`.

| | before | after |
|---|---|---|
| `Droidipelago.zip` | 284.1 MB | 280.3 MB |
| Meritous + APDOOM + shared libraries, unpacked | 29.1 MB | 19.3 MB (3.0 + 7.4 + 8.9) |

The download size each game adds, measured by compressing its folders on their own: Meritous about 5.7 MB
before, about 2 MB now; APDOOM about 7.3 MB before, about 3.7 MB now; the shared folder about 3.7 MB, paid once.

Tested on PC, 3 Dec 2026: `build/build.sh --chroot` built the download (payload `bc7ae1212b859ef3`), the checks
and all 14 no-ROM cases passed, and `ldd` in the clean Debian 11 system found every library of `meritous`,
`crispy-doom`, `crispy-heretic` and `libAPCpp.so` with the new search path (28 of them from `pcgames/lib`).
Through `Droidipelago.sh` from the unzipped download and a local room, Meritous started and ran (its text
client joined; the game joins only after its title screen, which was not pressed), and DOOM and Heretic each
started on the first attempt and joined the room as their slots. Not tested on a handheld: the change only
moves files and adds a folder to the library search path.

## V6AP (VVVVVV) and Aquaria in the launcher (tested on PC and on the AYN Thor)

Both now ship in the download the way APDOOM does: built from pinned source by `build/04g-v6ap.sh` and
`build/04h-aquaria.sh` (`v6ap.lock`, `aquaria.lock`), started from a game file in `patches/`, and joining the
room themselves while the text client stands beside them. The release carries their source tarballs.

**V6AP** (N00byKing's VVVVVV fork, branch `archipelago`) publishes Windows builds only. Its sound library,
FAudio, needs SDL 2.24 or newer and Debian 11 has 2.0.14, so the build makes its own SDL 2.30.9 with sound,
OpenGL and gamepads (PopTracker's leaves those out) and copies it after `stage_libs`, which would otherwise put
Debian's older SDL of the same name over it ("undefined symbol: SDL_RenderSetVSync"). The game gets
`-basedir`, `-assets <data.zip>`, `-langdir` and `-fontsdir` (the `fonts` and `lang` folders from the source
tree, which it needs to draw text), and `-v6ap_name`, `-v6ap_ip`, `-v6ap_passwd`. The player brings
`data.zip` from their copy of VVVVVV (`GAME=vvvvvv`; `ROM=` names another file). VVVVVV's source licence lets
a changed version be passed on only non-commercially, with its notice: `LICENSES.txt` says so, and the
"free, must stay free" statement now names V6AP. `data.zip`, the game's graphics and music, is never shipped.

**The Aquaria randomizer** is built with `-DRANDOMIZER_NO_LAUNCHER=ON` (no wxWidgets launcher; the room
details go on its command line: `--name`, `--server`, `--password`). The player copies the game's own
folders (`data`, `gfx`, `mus`, `sfx`, `scripts`, `vox` and so on) into `roms/Aquaria` (`GAME=aquaria`; `ROM=`
names another folder). `launch-pcgame.sh` builds a run folder in the slot's data folder that links each entry
of the player's folder, plus the randomizer's own `randomizer_files` and `cacert.pem`, and points
`AQUARIA_DATA_PATH` at it: without that variable the engine reads its data from the folder its program is in
(it stopped with "Variables data not found! Aborting"). Its settings and saves live in
`~/.Aquaria_Randomizer`; the settings file it reads is `preferences/usersettings.xml` there. The launcher
writes the screen's own size, full screen and `JoystickEnabled` into it the first time, and again while it
still holds the game's default 800x600, which on the Thor drew a 4:3 picture in a corner of the screen.
`libGLU` had to be added to the bundle: `stage_libs`'s list of libraries left to the system matched it as
`libGL`.

**Libraries.** Both join the shared `pcgames/lib` (28 libraries). V6AP keeps `libAPCpp.so` and its SDL 2.30.9;
Aquaria keeps `libGLU`, `libftgl` and `liblua5.1`. The download grew from 280.3 MB to 294.2 MB.

**Tested on PC**, 3 Dec 2026: the build, `check-zip.py`, `check-private.sh` and the 16 no-ROM cases (two new:
no `data.zip` for VVVVVV, no game folder for Aquaria; each ends in its full-screen message), last on payload
`e99a5c32bad46d5e`. Through `Droidipelago.sh` from the unzipped download and a local room (payload
`a4f8d5456789ce8c`, before the Aquaria settings fix), VVVVVV and Aquaria each started on the first attempt and
joined as their slots.

**Tested on the AYN Thor**, 3 Dec 2026, through the "Droidipelago sd" tile with the test room hosted on the
Thor (inputs from `droiddeckctl`, not the physical buttons). The download was payload `a4f8d5456789ce8c`;
the Aquaria settings fix was tried by copying the changed `launch-pcgame.sh` over the unpacked one, not
from a rebuilt download:

| | VVVVVV | Aquaria |
|---|---|---|
| Started and joined the room | yes | yes |
| Picture | full screen, fonts drawn | full screen at 1280x720 after the settings fix |
| Frame rate | 117.5 fps | 59.7 fps on the title, about 118 in the intro |
| Item sent from the room | arrived ("One out of Twenty", a trinket) | arrived (Fish Oil, in its log) |
| Pad | A flip, stick and D-pad move, B pause menu, Y map, X talk, R1 restart; Start does nothing | A swim and choose, stick aims and moves the menu pointer (slowly), Start world map, L3 menu; touch works in menus |
| Quitting | from its menu; the session ended (exit 0) | "Quit Game" returns to the title; Exit there ended the session (exit 0) |

Found on the Thor: **the Linux Aquaria folder from Steam contains program files** (`aquaria`,
`libsteam_api.so`). With an ELF file anywhere in the Droidipelago folder, DroidDeck copies the whole folder
instead of running it in place, so the player guide tells players to copy only the game's folders. The
launcher does not check for this: by the time it runs, DroidDeck has already copied.

Not tested: a location check by playing, sound, the physical buttons, screen-off and resume, a room on
archipelago.gg, a password, and the Windows or GOG copies of either game (the test used Linux copies).

## APQuest in the launcher (tested on PC and on the AYN Thor)

APQuest is a game inside Archipelago: its client window (Kivy) is the whole game, with its own connection to
the room, so it needs nothing built and nothing from the player. `GAME=apquest` in a game file starts it from
`launch-pcgame.sh` with the bundled Python: `worlds.apquest.client.launch.launch_ap_quest_client` with
`--connect`, `--name` and `--password`, while the text client joins the same slot beside it as for the other
PC games. `KCFG_GRAPHICS_FULLSCREEN=auto` makes Kivy open full screen at the screen's size, and `AP_HEADLESS`
(which hides the bundled client's dialogs) is removed for it, since its window is the game.

**Gamepad.** The game reads only the keyboard. Kivy 2.x bundles its own SDL 2.30.7, opens joysticks and
dispatches `on_joy_hat`, `on_joy_axis` and `on_joy_button_down`, so `patch_ap.py` patch 10 binds those in
`worlds/apquest/client/custom_views.py`: the hat and the left stick (one step past 0.6, re-armed below 0.3)
move, button 0 is the game's action. Like the keyboard, they act only while the game view has focus. Kivy uses
SDL's joystick API, not the game-controller one, so button numbers are the device's raw ones; on a Linux
xpad-style pad button 0 is A *(judgement for the Thor: not yet checked there)*.

**Tested on PC**, 3 Dec 2026, payload `4460673996514edd` (build, `check-zip.py`, `check-private.sh`, 16 no-ROM
cases all passed; the build log shows "patch_ap: added APQuest gamepad"):

- With an SDL virtual joystick attached inside the client's process (a test harness, not shipped): hat up,
  right, down and left and the stick right and up each reached the game as one move; button 0 reached it as
  the action; button 1 did nothing.
- Through `Droidipelago.sh` from the unzipped download, in the clean Debian 11 chroot with a one-slot local
  room and an 800x600 virtual display: the room answered after 4 s, APQuest started on the first attempt,
  the window ("APQuest for AP version 0.6.8 | Connected to: ...") covered the whole display at 0,0, and the
  room showed the slot joined twice (text client "viewing", game "playing"). Closing the game ended the
  session with exit 0.

**Tested on the AYN Thor**, 4 Dec 2026, through the "Droidipelago sd" tile with payload `4460673996514edd`
and a one-slot room hosted on the Thor (inputs from `droiddeckctl`'s virtual pad and touch, not the physical
buttons):

- The room answered after 8 to 16 s and APQuest started on the first attempt, both times. Its window was
  full screen (1280x720 output, focused). Kivy drew through zink on Turnip (OpenGL 4.6).
- The game starts with the buttons on it (`game_started` calls `force_focus`). The pad's D-pad moved the
  player one square per press. A opened a chest (it then shows its item) and a second A picked the item up:
  the room logged "Q1 sent Sword to Q1 (Top Middle Chest)". A Shield sent from the room's console appeared in
  the inventory.
- Touch: touching a square walks there (the game's own tap-to-move). Touching outside the map's screen (the
  tab row) takes focus away and dims the map; touching the map gives it back. The guide says so.
- B, Start, Select, X, Y, L1 and R1 do nothing, so nothing quits it by accident, and nothing quits it at all:
  the player ends it from DroidDeck. A quit button (Select, with a confirmation) would be a small addition to
  patch 10, once Select's raw button number on DroidDeck's pad is known.
- Two things seen, not explained: a few screenshots taken while nothing changed on screen came back black
  (the next ones were fine, and a human has not watched it), and the game's `LD_PRELOAD` of
  `snes9x/lib/libstdbuf.so` was refused on the Thor ("cannot open shared object file") though the file is in
  the payload, so its log is not line-buffered there.

Not tested: the physical buttons and stick, sound, playing to the goal, screen-off and resume.

## The other kind A games: Celeste 64, sm64ex, OpenGOAL

**Celeste 64 (tried on PC; does not build).** The AP fork (PoryGoneDev/Celeste64, tag v1.4.1, .NET 9)
replaced the `FosterFramework` NuGet package with a project reference to `../Foster/Foster/Framework`, a
local checkout, in its commit "Update Foster and build against .NET 9.0" (23 Jan 2025). No published Foster
commit fits it: the code uses `Foster.Framework.Module` (removed upstream on 26 Dec 2024) and `VirtualButton`
(replaced on 9 Jan 2025), and also `Input.FocusRequired` (added on 18 Jan 2025) and `DrawCommand.DepthMask`
(removed on 21 Jan 2025). Built with .NET SDK 9.0.321 for linux-x64 against Foster `e8f1ff0` (22 Jan),
`6567ebb` (18 Dec) and `c160054` (20 Jan), each failed with missing types. So the fork was built against a
modified Foster that is not public. A Linux build would mean porting the AP changes to a published Foster
(upstream Celeste 64 now uses Foster 0.4.2 on .NET 10), which is real porting work. Licences, before any of
that: the source is MIT, the `Content` folder belongs to Maddy Makes Games (fine for non-commercial fan use
that says it is not theirs), and the FMOD libraries it carries are under FMOD's own licence, which would have
to allow Droidipelago passing them on. The guide's own route, the Windows exe under DroidDeck's Proton, is
the alternative (kind C).

**sm64ex (on paper).** The AP fork's build extracts the game's models, levels, textures and sounds from the
player's ROM and compiles them into the program, so a build cannot be shipped. It would have to be built on
the handheld at first start: a C toolchain, make and Python in the payload, compiling under x86 translation
*(judgement: tens of minutes and a large payload increase)*. Its `EXTERNAL_DATA` option moves only textures
and sounds out of the program, not the levels and models. Not started.

**OpenGOAL, Jak and Daxter (on paper).** The Archipelago client drives two OpenGOAL programs, the compiler
(`goalc`) and the game (`gk`), after the player's PS2 disc has been extracted and the game compiled from it,
which takes minutes and a lot of memory on a PC *(judgement on the handheld: much longer)*. The game needs
OpenGL 4.3; what DroidDeck's x86 GL offers on the Thor is not known yet (check `glxinfo` there first). Not
started.

## Kinds B and C beyond a guide: how Droidipelago could run them (the design; kind B is now built, see below)

Researched 3 Dec 2026 from DroidDeck's source at `main` `8cf1e60` and the mods' own repositories. Nothing
here has been tried on a handheld. The open questions at the end need the Thor and an owned game.

### What DroidDeck already gives us (read)

The feasibility study above missed four things:

- **Steam launch options with `%command%` work, and DroidDeck can edit them.** A game's Edit screen in
  DroidDeck shows the same launch options as Steam's Properties (0.6.9 notes). DroidDeck's own docs tell VR
  players to add `droiddeck-steamvr-game %command%` (`docs/quest.md`). A wrapper in front of `%command%` is
  the supported way to run something of ours just before the game.
- **Decky Loader comes with DroidDeck.** It is installed from upstream (`DeckyManager.kt`), and 0.7.11 gave it
  a tab with Installed, **Store** and **From ZIP** pages. Plugins show in Steam's Quick Access menu, which
  the Thor shows on its bottom screen (`docs/development/bottom-screen.md`).
- **"Start without Steam":** `droiddeck-proton-run --app <appid>` starts an installed Steam game's Windows
  build under DroidDeck's Proton, in the game's own Steam prefix (`compatdata/<appid>`), without the Steam
  client. It reads the launch options and applies the `NAME=value` words before `%command%` as environment
  variables, and the words after it as arguments (`split_options` in the script). This is the per-game
  "Start without Steam" switch (0.5.0). It also takes any exe with `--prefix`.
- **Other apps can start a library game.** The `com.droiddeck.launcher.LAUNCH_GAME` intent (`--es app_id`)
  boots the session straight into the game, and DroidDeck returns to the calling app when the game exits
  (`docs/frontend-integration.md`).

### Three routes

**1. A launch-options wrapper inside DroidDeck's Steam (the default for kinds B and C).** Droidipelago's
runtime would gain one script, `ap-steam-wrap`, plus a recipe per game. The player sets the game's launch
options once to

```
/root/.local/share/archipelago-android/runtime/ap-steam-wrap hollowknight %command%
```

(on DroidDeck's Edit screen, or with one button from the Decky plugin below). Each time Steam starts the game,
the wrapper would:

1. Find the newest Droidipelago game file for that game (`GAME=hollowknight`, `SLOT=`, `SERVER=`,
   `PASSWORD=`) in `Droidipelago/patches`.
2. Install or update the pinned mod in the Steam install: download it from upstream, check its sha256, and
   unpack it. Do nothing if it is already there. It would also notice when a Steam update has put the vanilla
   files back.
3. Write the mod's connection settings from the game file, for the games that keep them in a file:
   - Hollow Knight: `MenuConnectionDetails` in the mod's global settings.
   - Celeste (Open World): `Saves/modsettings-Archipelago Open World.celeste`.
   - TUNIC: `Randomizer/Settings.json` in the Proton prefix.
   - Celeste 64: `AP.json`.
4. Put the mod's entry point in place of the game's in the command: `StardewModdingAPI`,
   `TsRandomizer.bin.x86_64`, or A Short Hike's `start_shorthike_modded.sh`. For BepInEx games it sets
   `WINEDLLOVERRIDES="winhttp=n,b"` instead.
5. Start the text client and the companion page (and PopTracker, if wanted) beside the game, as
   `launch-pcgame.sh` does for Meritous, and stop them when the game exits.

This keeps everything in one Steam session, so it avoids the unanswered question of whether a script session
can run beside a Steam game. It also works for the games that need Steam running: Celeste's Steam build,
Terraria with tModLoader, and Workshop mods.

**2. A Decky plugin on top of route 1 (optional, best for the player).** It would be a plugin ZIP attached to
each release, installed from DroidDeck's Decky tab (From ZIP). In Quick Access it would:

- list the player's Droidipelago game files;
- offer "Set up for Archipelago", which writes the launch option through Steam's client API (DroidDeck itself
  calls `SetShortcutLaunchOptions` that way, `added-games.md`);
- show whether the mod is installed and up to date;
- work as a small text client: the plugin's page can open the room's WebSocket itself, and on the Thor it sits
  on the bottom screen.

The Companion app could also start the game for the player with the `LAUNCH_GAME` intent.

**3. Standalone, from Droidipelago's own tile (for DRM-free games, and Windows games under "Start without
Steam").** `launch-pcgame.sh` would run the same recipes, the way it runs Meritous and APDOOM:

- **Kind B (Linux build):** a folder of symlinks to the Steam install (or to GOG or itch.io files the player
  copied into `Droidipelago/pcgames/<game>/`), with the modded files and the executable as real copies. The
  game is started under FEX like the other PC games. Steam's own install stays vanilla, so a Steam update
  cannot break the mod, and the mod version stays pinned.
- **Kind C (Windows build):** the mod is installed into the Steam install, then `droiddeck-proton-run --app
  <appid> --options 'WINEDLLOVERRIDES="winhttp=n,b" %command%'` starts the game in the Steam prefix, so the
  connection file written there is the one the game reads.

Neither runs without Steam's files unless the game allows it (PCGamingWiki):

- Stardew Valley, Hollow Knight, Timespinner and A Short Hike start without the Steam client; some only with
  `steam_appid.txt`, which may matter because Steam *is* installed in DroidDeck's Linux system.
- TUNIC's exe starts directly.
- Celeste's Steam build needs Steam running; its itch.io build is DRM-free with a Linux build.

### What Droidipelago would ship, and what not

It would ship recipes, the wrapper, the config writers and, optionally, the Decky plugin. It would ship no game
files and no mods. Mods are downloaded on the device from pinned upstream releases and checked against
sha256, the way `build/cores.lock` pins RetroArch cores. That is the AGENTS.md rule, and some mods carry no
licence at all: TsRandomizer and AShortHike.Randomizer have none, and StardewArchipelago and the Celeste mod are
unclear. Hollow Knight's mod index (`hk-modding/modlinks` `ModLinks.xml`) already lists each zip with its
sha256 and dependencies. SMAPI's installer takes `--install --no-prompt --game-path`. Everest has a Linux
`MiniInstaller`. A Short Hike's and Timespinner's Linux installs are "unzip into the game folder".

### Per game

| Game | Kind | Mod and install | Connection | Route |
|---|---|---|---|---|
| Hollow Knight | B | Modding API v77 + Archipelago 0.12 and 4 dependencies, all from ModLinks with sha256 (MIT) | **written by Droidipelago** (global settings); the player presses Start | 1 or 3 |
| Stardew Valley | B | SMAPI 4.5.2 (scripted installer) + StardewArchipelago 7.x | typed once per farm on the new-farm screen (no settings file) | 1 or 3 |
| A Short Hike | B (has a Linux build) | ModdingTools + ModdingAPI + Randomizer zips, unzipped | typed once per save | 1 or 3 |
| Timespinner | B | TsRandomizer Linux zip, unzipped; start `TsRandomizer` | typed once per save (fields accept Ctrl+V) | 1 or 3 |
| Celeste (Open World) | B | Everest + the mod zip | **written by Droidipelago** (Everest mod settings) | 1 (Steam needs the client); 3 with the itch.io build |
| TUNIC | C | BepInEx 6.0.0-pre.1 IL2CPP + the randomizer (MIT) | **written by Droidipelago** (`Settings.json` in the prefix) | 1 or 3 (Start without Steam) |
| Hylics 2 | C | BepInEx 5 (32-bit) + the mod (MIT) | typed in the game's console every session | low priority |
| Celeste 64 | free | the AP build is Windows-only; a Linux build needs a port first (its Foster revision is not public, above) | **written by Droidipelago** (`AP.json`) | 3 (Start without Steam), unless ported |

Suggested order (judgement): Hollow Knight first, because Droidipelago can fill in the connection; or Stardew
Valley, which DroidDeck already names as working with a SMAPI mod. Then A Short Hike, Celeste and Timespinner.
TUNIC is the first test of BepInEx IL2CPP under Proton and FEX, and the riskiest for speed: BepInEx builds its
interop assemblies on the first start.

### Open questions (need the Thor and an owned game)

Questions 3, 4 and 6 are answered in the next section for Hollow Knight and Stardew Valley: a script session
sees Steam's library, both games start outside Steam (with `steam_appid.txt`), the symlink copy works, and
Hollow Knight's settings are in `~/.config/unity3d/Team Cherry/Hollow Knight/`. SMAPI is installed from its
zip without its installer.

1. What `%command%` expands to under DroidDeck, for a native game (`droiddeck-fex ...`) and for Proton, and
   whether the wrapper can replace the executable inside it.
2. Whether helpers started by the wrapper (text client, companion page, PopTracker with its own X server)
   survive in the Steam session, stay out of the game's focus, and let Steam see the game end.
3. Whether a script session sees `/root/.local/share/Steam/steamapps` and the SD card's library
   (`/mnt/droiddeck-sd`).
4. Whether Stardew Valley, Hollow Knight, Timespinner and A Short Hike start outside Steam in DroidDeck's
   Linux system, where Steam is installed, and whether a symlink folder with a copied executable works for
   Unity, MonoKickstart and .NET.
5. On the Thor: whether Decky's PluginLoader runs as ARM or under FEX, whether a plugin can set launch options,
   and whether its backend can run Droidipelago's scripts.
6. Hollow Knight's exact global-settings path on Linux. Whether SMAPI's installer and Everest's MiniInstaller
   run under FEX without prompts. How long TUNIC's first BepInEx start takes.
7. Typing on the Thor for the games without a settings file: DroidDeck's on-screen PC keyboard and the
   bottom screen's keyboard panel, and whether Ctrl+V from a clipboard Droidipelago sets works in Timespinner.

## Hollow Knight and Stardew Valley from Steam (tested on the AYN Thor)

Tested 4 Dec 2026 on the AYN Thor (7.3 GB of memory, 120 Hz screen), DroidDeck 0.7.11, Archipelago 0.6.7 hosting
the room on a PC (reached from the Thor over USB/wireless `adb reverse`). Both games came from the player's own
Steam library, installed by DroidDeck's Steam on internal storage with compatibility tool **Linux x86 (FEX)**.

| | Hollow Knight | Stardew Valley |
|---|---|---|
| Steam build | 1.5.78.11833 beta branch ("Previous version"), Linux depot | 1.6.15, Linux depot |
| Mods | Modding API 77, Archipelago 0.12.0, ItemChanger, MenuChanger, Benchwarp, QoL, Vasi | SMAPI 4.5.2, StardewArchipelago 7.4.28 |
| Joined the room | yes (`Client(0.5.0)`) | yes (`Client(0.6.1)`) |
| Item received | yes: `!getitem Mothwing_Cloak`, logged by the mod as received | yes: Hollow Knight's check sent it a Burnt Trap, which went off in game (`Executing Trap Burnt_Trap`) |
| Check sent from play | yes: King's Pass lifeblood cocoon (`Lifeblood_Cocoon-King's_Pass`), played by hand | yes: Willy's bamboo pole cutscene (`Bamboo Pole Cutscene`), played by hand |
| Frame rate | 118 fps on screen at 120 Hz (DroidDeck `pacing`, 30 s in King's Pass) | 59.9 fps on the farm-house screen (the game's own 60 fps cap), about 52 fps out on the map |
| Controls | DroidDeck's virtual pad: menus, walking, attack all work | d-pad and A work in menus, dialogue and on the farm; the new-farm screen's text fields need typing (done here with DroidDeck's text input) |

Both games were then played by hand on the Thor until each sent a check: Hollow Knight's reached Stardew Valley
as a trap, so items crossed between the two games through the room as well as from the server's `!getitem`.

### The route that works: a modded copy, started outside Steam (route 3)

Routes 1 and 2 (a launch-options wrapper inside the Steam session) were dropped after the first try. Hollow
Knight under the Steam session got DroidDeck killed by Android's low-memory killer twice: once with the vanilla
game running and once while Steam was only downloading. Steam's client (and its web helper) takes too much of
the Thor's memory to share with a Unity game. Started from a script session instead, with Steam not running,
both games ran without trouble. That is the route Droidipelago now uses:

1. **The player, once, in DroidDeck's Steam** (Droidipelago never touches Steam's sign-in or store):
   install the game on internal storage, set Properties, Compatibility to **Linux x86 (FEX)**, and for Hollow
   Knight choose the beta **1.5.78.11833 - Previous version** (the current Steam build is Unity 6, which
   the Modding API does not support yet). Steam is not needed after that.
2. **Droidipelago, each start** (`build/files/steam_mods.py prepare <game> <work folder>`, from
   `launch.sh`): find the game in Steam's libraries (`libraryfolders.vdf`, `appmanifest_<appid>.acf`). Check
   the Hollow Knight branch: the manifest's beta key, and the Unity version in `globalgamemanagers`, which
   must be 2020.x. Download each pinned mod in `community/steam_mods.lock` from its project's own GitHub
   release and check its sha256 (cached in `<work>/downloads`). Build `<work>/<game>`, a folder of symbolic
   links to Steam's install, with real copies of only what the mods change:
   - Hollow Knight: the program and `hollow_knight_Data/Managed`, with the API unpacked over it and each mod
     in `Managed/Mods/<name>`;
   - Stardew Valley: SMAPI's Linux files (`internal/linux/install.dat` in its installer zip) beside the
     game, `Stardew Valley.deps.json` copied to `StardewModdingAPI.deps.json`, and the mod in `Mods`.

   A stamp file skips all of this when the Steam build and the lock are unchanged (about 4 s the first time
   on the Thor, nothing after). Steam's own install stays vanilla: starting the game from Steam is still the
   unmodded game, and a Steam update cannot break the mods.
3. **Droidipelago, each start** (`launch-pcgame.sh`): for Hollow Knight, write the room, slot and password
   into the mod's `ArchipelagoMod.GlobalSettings.json` (`MenuConnectionDetails`), so its Archipelago menu
   starts filled in. Then start the copy's program directly (this script already runs under DroidDeck's
   FEX), with the text client and the companion page beside it as for the other PC games; the tracker stays
   off unless `settings.conf` turns it on.
4. **The player:** Hollow Knight: a new save, **Archipelago** mode, **Start**. Stardew Valley: **New** farm,
   then type the room (`host:port`), slot and password in the three fields the mod adds; the save keeps
   them, so loading the farm later reconnects.

Each game file is the usual `SLOT=`, `SERVER=`, `PASSWORD=` with `GAME=hollowknight` or `GAME=stardew`.

### What it took (each found on the Thor)

- **Hollow Knight on one CPU core.** Even with TSO, most starts hung at "Constructing mod ArchipelagoMod"
  and crashed a few minutes later (segfault, exit 139). The crash is in the Modding API's
  `ReflectionHelper.CacheFields`, which fills its cache with `Parallel.ForEach`: a race under FEX. The first
  test's start was lucky. With the game pinned to one core (`taskset -c`), it loaded every time, in about
  40 s, and still ran at 118 fps. `launch-pcgame.sh` pins it to the highest core the session may use: asking
  for core 7 sometimes failed with "Invalid argument", when Android had the session on its small cores.
  Stardew Valley needs no pin.
- **DroidDeck's "Starting the program" panel goes when the game shows its first frame**
  (`SessionActivity`'s first-frame listener). A game that hangs before drawing leaves the panel up, which
  looks like a slow load; the session's logs show the hang.

- **FEX's full memory-ordering emulation.** Hollow Knight's mods crash in MonoMod while the Archipelago
  mod is constructed (segfault) without TSO, and hang at "Loading Global Settings" with only
  `FEX_TSOENABLED=1`. With `FEX_TSOENABLED=1 FEX_VECTORTSOENABLED=1 FEX_MEMCPYSETTSOENABLED=1
  FEX_HALFBARRIERTSOENABLED=1 FEX_X87REDUCEDPRECISION=0` they load. DroidDeck sets these itself only for
  games it starts from Steam, so `launch-pcgame.sh` sets them for both games.
- **`steam_appid.txt`.** Without it Hollow Knight asks Steam to restart it, which fails in a script session
  ("Steam requires user namespaces"). `steam_mods.py` writes it into the copy; SMAPI ships its own.
- **Started directly, not through `droiddeck-fex`.** By hand, `droiddeck-fex run --mode on` worked (its
  `steam waitforexitandrun` verb left DroidDeck's panel over the game). From a Droidipelago build it cannot
  work: `launch.sh` already runs under FEX, and `droiddeck-fex` called from there looks for FEX's program at a
  path that does not exist inside FEX (`FileNotFoundError`). Started directly, the game runs under the same FEX.
- **The screen must stay on while Steam downloads.** Steam sessions stop when the Thor sleeps, and a download
  pauses with them.
- **The game's environment** (all found in the run from a build): no `LD_PRELOAD` and none of the runtime's
  own library folders, but DroidDeck's own entries in `LD_LIBRARY_PATH` must stay. With the path emptied, the
  game aborted in Gamescope's Vulkan layer (a `vkroots` assertion). The runtime's `MONO_CFG_DIR`,
  `MONO_GAC_PREFIX`, `MONO_CRASH_NOFILE` and `MONO_WINFORMS_XIM_STYLE` must not reach the game's own Mono:
  with them Hollow Knight hung at "Constructing mod". `launch-pcgame.sh` unsets them with `env -u`.
- **Memory.** With the text client, the companion page and the tracker all running (each a Python process
  under FEX), Android's low-memory killer stopped DroidDeck as Hollow Knight entered play, once. Without the
  tracker it ran with about 2.6 GB still free. That is one run each way, not a proven cause. The tracker now
  starts only when the page's Tracker tab is first opened, for every game (TRACKERS.md). Measured on the
  Thor from a build, Hollow Knight at its title screen (proportional set size, MB):

  | Process | PSS |
  |---|---|
  | Hollow Knight | 930 to 960 |
  | Text client (`CommonClient.py --nogui`) | 218 |
  | Companion page (`ap_panel.py`) | 36 |
  | Status (`ap_status.py`) | 23 |
  | Tracker, once its tab is opened: `ap_tracker.py` / PopTracker / Xvfb | 52 / 84 / 32 (a small pack) |

  During 23 minutes of play from a build (4 Dec 2026; the tracker opened after 10 minutes, a borrowed pack so
  PopTracker really ran), sampled every 15 s from cheap counters only:

  | | Low | High |
  |---|---|---|
  | Hollow Knight resident | 1,180 MB | 1,234 MB |
  | GPU memory, whole device (`/sys/class/kgsl/kgsl/page_alloc`; 73 MB before the game) | 1,018 MB | 1,201 MB |
  | DroidDeck's Android app | 156 MB | 182 MB |
  | Text client / PopTracker | 184 / 89 MB | 231 / 122 MB |
  | Android's MemAvailable | 2,011 MB | 2,318 MB |

  The game's GPU memory is ordinary RAM on these chips but does not show in its process size: the game
  really takes about 2.4 GB, and everything Droidipelago adds about 0.45 GB with the tracker open. Android's
  low-memory killer acted on free pages, not on MemAvailable: at 10:30, with MemAvailable still at 2 GB, it
  killed 15 background apps (Play Store, keyboard, Chrome, launchers and others, 0.06 to 0.1 GB each),
  and DroidDeck, in the foreground, was untouched. So on the Thor the limit is Android, DroidDeck and the game
  themselves; the helpers are not what decides it. Measuring note: reading a process's `smaps_rollup` (or
  `dumpsys meminfo`) every 15 s stalled the game (49 fps and 42% late frames against 90 fps and 17%), as
  the FEX process has 56 GB of address space to walk; `/proc/meminfo`, `page_alloc` and `ps` cost nothing
  noticeable.

  The text client is most of the helpers' cost: it imports all 89 bundled worlds at start
  (`from worlds import network_data_package, AutoWorldRegister`). A Python process under FEX costs about
  20 MB before it does anything (`ap_status.py`).

### Saves and Steam Cloud

Outside Steam, both games keep saves where Steam's copy does, so they share them. Their options are shared
too. On the Thor, Hollow Knight came up in Korean in both copies: its language is in its Unity preferences
(`~/.config/unity3d/Team Cherry/Hollow Knight/prefs`, `M2H_lastLanguage`, base64 `KO`), chosen on its first
start, probably by its system-language guess in a session with no `LANG` (DroidDeck's Steam is set to
English). The game's own Settings, Game, Language changes it for both.

Save locations:

- Hollow Knight: `~/.config/unity3d/Team Cherry/Hollow Knight/user<N>.dat`. An Archipelago save sits beside
  the player's own saves, in any free slot. Steam Auto-Cloud uploads it the next time Steam starts the game:
  harmless, but it is there. The mod's settings file is in the same folder.
- Stardew Valley: `~/.config/StardewValley/Saves/<farm>_<id>`. The room's address is inside the save. SMAPI
  backs up saves into the copy's `save-backups` folder, and logs to `~/.config/StardewValley/ErrorLogs/SMAPI-latest.txt`.

### Licences: nothing bundled

| Mod | Licence | Source |
|---|---|---|
| Hollow Knight Modding API | MIT | hk-modding/api |
| Archipelago.HollowKnight | MIT | ArchipelagoMW-HollowKnight |
| ItemChanger, MenuChanger, Benchwarp | LGPL-2.1 | homothetyhk |
| QoL | GPL-3.0 | fifty-six |
| Vasi | MPL-2.0 | fifty-six |
| SMAPI | LGPL-3.0 | Pathoschild/SMAPI |
| StardewArchipelago | BSD-3-Clause, with a README note asking to be contacted before modifying | agilbert1412 |

All of these would allow redistribution with their notices, but Droidipelago ships none of them: the download
holds only `steam_mods.py` and the lock, and each player's device fetches the files from the projects' own
release pages. So no notices are needed in `NOTICES`, and the mods stay exactly upstream's files. Moving a pin
means changing its line in `community/steam_mods.lock` (version, sha256, URL): `tools/check-community-updates.py`
and docs/COMMUNITY-SNAPSHOTS.md.

### Setting Steam up for the player

Today the player picks "Linux x86 (FEX)" and, for Hollow Knight, the beta branch by hand. Tested on the Thor
(4 Dec 2026) whether Droidipelago could write those itself into Steam's files while Steam is closed (it is
closed whenever Droidipelago runs). All three tests were on Stardew Valley (0.7 GB; the same mechanism as
Hollow Knight's 7.6 GB), with the originals backed up and put back afterwards:

1. **Beta branch: works.** `"BetaKey" "<branch>"` in `UserConfig` of `steamapps/appmanifest_<appid>.acf`:
   at its next start Steam set the target build to the branch's (`previous_version`, 1.6.14) and queued the
   update. Removing the key moved it back to `public`. The download starts at once only when
   `"AutoUpdateBehavior" "2"` (high priority) is in the same manifest **before** Steam first sees the
   change: added afterwards, Steam kept the update scheduled 13 days out (normal update scheduling) until
   "Download now" was pressed; `QueueAppUpdate` and `SetQueueIndex` through Steam's API did not start it.
2. **Compatibility tool: works.** `CompatToolMapping` in `config/config.vdf`, entry `"<appid>"` with
   `"name" "droiddeck-fex"` (the internal name of "Linux x86 (FEX)"; DroidDeck's Proton is
   `DroidDeck-Proton-11-14.2` on this device). Deleted and rewritten from a script, it survived a Steam start
   and exit. DroidDeck rewrites this mapping itself at every Steam start (`steam-compatibility`,
   `~/.local/share/droiddeck-compat/state.json`), but only for apps it picked automatically; it has no pick
   of its own for either game, and its planner keeps a choice that is not its own. Left to DroidDeck, both
   games (they have Windows builds) would get its Proton, which is why the player has to choose FEX today.
3. **A fresh install with both preset: works, with no click.** With the game folder moved aside, a seed
   manifest (`appid`, `name`, `installdir`, `"StateFlags" "1026"`, `"AutoUpdateBehavior" "2"`, `UserConfig`
   with `language`, and `BetaKey` for Hollow Knight) plus the mapping: Steam downloaded the game at its next
   start, 457 MB in about a minute. It was the Linux build (x86-64 ELF program, no `.exe`, the same depot
   manifest id and file list as the hand-made install).

**Built** (`steam_mods.py steam-setup`, asked from `launch.sh`). When `prepare` fails with `not-installed` or
`wrong-branch`, the launcher asks on screen (`msgbox.py --ask`: Yes and No buttons; no answer in 180 s is
No; `STEAM_SETUP=0` in settings.conf turns the question off and leaves the manual steps). On Yes, with Steam
closed, it copies `config.vdf` and the install record into `~/.local/share/archipelago-android/steam/steam-backup`
(never overwriting an earlier copy), writes the `droiddeck-fex` mapping and either a seed record (not
installed) or `BetaKey` plus `AutoUpdateBehavior` 2 (installed, wrong branch), and says "open Steam and leave it
open until the game has downloaded". It works out both new files before writing either, so a layout it does not
recognise changes nothing (`steam-layout`), and it refuses while a Steam process is running (`steam-running`)
or before Steam was ever set up (`no-steam`). Running it twice changes nothing the second time.

Tested on PC against made-up Steam files (8 cases: no Steam, no mapping section yet, an existing Proton mapping
replaced with other games' entries kept, a second run, Hollow Knight installed on `public`, Steam running, a
broken `config.vdf`, Steam's language carried into the seed). Tested on the Thor from a rebuilt download
(4 Dec 2026), Stardew Valley moved aside and its mapping removed: the question came up, a touch on Yes (through
DroidDeck's touch input) wrote both files, Steam downloaded the Linux build (depot 413153, same manifest as the
hand-made install) in under a minute with no click, and the same game file then started Stardew Valley with
SMAPI. Hollow Knight's branch switch through this path was not run on the device (the same edit was tested by
hand on Stardew's `previous_version` branch, above).

Limits found: the question takes touch or a keyboard, not the gamepad (DroidDeck feeds the pad to games
through a preloaded library and fake evdev devices, which the x86 Python helper does not get; the existing
message screen has the same limit). DroidDeck's touchscreen works as a **touchpad**: dragging a finger moves a
pointer and a tap clicks wherever the pointer is, not where the finger is (confirmed by hand on the Thor). So
the question says "drag the pointer onto Yes or No, then tap", starts the pointer on its heading, and counts
a click only after the pointer has moved since the question came up: DroidDeck puts its pointer back where
it was a moment after it is moved, which after an earlier question can be over Yes. Tested by hand on the Thor:
Yes and No each answered as meant, and a tap before moving answered nothing. (`droiddeckctl input tap`
presses at a point directly, so it is not a stand-in for a finger.)
Risks: these files are not a documented interface; a seed record for a game the player does not own would just
fail in Steam.
Also found: Steam's own API (`SteamClient.Apps.SpecifyCompatTool`, `JoinAppContentBeta`,
`SteamClient.Downloads.*`) is reachable through DroidDeck's DevTools bridge (`droiddeckctl cdp`), and
DroidDeck itself starts installs with `steam://install/<appid>` through Steam's ARM client. Neither is
needed for the file route.

### Still open

- The physical buttons: played by hand on the Thor for the checks; button mapping not written down yet.
- Whether the game and the text client fit in memory together on 8 GB handhelds over a long session.
- From a Droidipelago build (runtime built from this branch, started from a game file on the Thor; then
  rebuilt with the fixes below and started again: title screen, joined the room, tracker on demand):
  Hollow Knight reached the title screen in about 60 s with its menu filled in, joined the room, ran at about
  79 fps in King's Pass and received an item (`!getitem Mantis_Claw`). Stardew Valley started with SMAPI
  and StardewArchipelago loaded, and its text client joined; the game's own join (a new farm) was tested
  only by hand. The fixes found in that run (direct start, environment, no tracker) were applied on the
  device, then written into the launcher, and the rebuilt launcher ran Hollow Knight the same way.
- Hollow Knight's current Steam build (Unity 6): when the Modding API supports it, drop the branch check.

## Next steps

1. **Aquaria's menu button:** the game's menu is on L3 and its pointer crawls under the stick. Map the
   menu to Select in the settings the launcher writes, once Select's button number on DroidDeck's pad is
   known.
2. **Hands-on with the physical buttons**, for Meritous, DOOM, Heretic, VVVVVV, Aquaria and APQuest (APQuest:
   a quit on Select, and why `libstdbuf` is not preloaded on the Thor): a location check by playing,
   sound, screen-off and resume, a room on archipelago.gg, DOOM II. Then offer the Meritous gamepad patch and
   the APDOOM menu patch upstream.
3. **The APDOOM start-up crash** (one start of seven): find out whether it is the music path.
4. **Daxanadu's black screen under zink.**
5. **Saves for the PC games in `Droidipelago/saves`:** `savesync.sh` (from main) copies the emulators' saves
   only; the PC games keep theirs in their own data folders (Meritous's `SaveAP.sav`, APDOOM's `AP_*` folders,
   VVVVVV's `-basedir`, `~/.Aquaria_Randomizer`, and for the Steam games the folders Steam's copy uses), which
   it does not know yet.
6. **Kinds B and C:** Hollow Knight and Stardew Valley run by route 3 (above), from a Droidipelago build, with
   Steam set up by Droidipelago itself. Next: Hollow Knight's branch switch through that setup on the device,
   then the next kind B game (A Short Hike or Timespinner) as one more recipe in `steam_mods.py`. Kind C
   (Proton): Undertale and Wargroove were picked from the nine candidates and tested under Wine on PC
   ([STEAM-WINDOWS.md](STEAM-WINDOWS.md)); Wargroove needs the Steam client running. The Thor test is planned there.
