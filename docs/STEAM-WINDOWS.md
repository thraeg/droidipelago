# Windows games from Steam under DroidDeck's Proton (kind C): proof of concept

Kind C in [PC-GAMES.md](PC-GAMES.md) is a Windows game with an Archipelago mod, run under DroidDeck's ARM64
Proton with FEX. Kind B (Hollow Knight and Stardew Valley, Linux builds under FEX) already works on the AYN
Thor ([PC-GAMES.md](PC-GAMES.md), "Hollow Knight and Stardew Valley from Steam"). This page picks the first kind C
games, records what was tried on a PC under Wine and then on the Thor, and what is left.

Researched and tested 4 Dec 2026: Archipelago 0.6.8 (the version Droidipelago pins), Wine 9.0 in WSL (Ubuntu
24.04) with no Steam client, the games' Windows builds from Steam. Tested on the AYN Thor on 5 Dec 2026, by
hand over adb, not yet from a Droidipelago build ("Tested on the Thor" below).

> Since recipes ([RECIPES.md](RECIPES.md)), each game's details are in `build/files/recipes/<game>.yaml`, and `pcgame.py`
> does what `steam_mods.py prepare` and `launch-pcgame.sh` are said to do for single games below.

## The nine candidates

These are the kind C games in the player's Steam library. Install sizes are Steam's figures or measured;
"weight" is a judgement for a Snapdragon 8 Gen 2 under FEX.

| Game | Mod loader | External tools the guide uses | Runtime | Size, weight | How the room is entered |
|---|---|---|---|---|---|
| **Undertale** | none: Archipelago's Undertale Client patches `data.win` (bsdiff in the world) | none; the client is in Archipelago | none | 157 MB; 2D GameMaker, 32-bit, Direct3D 9 | the client joins; the game asks for a save slot and talks to the client through files in `%LOCALAPPDATA%\UNDERTALE` |
| **Wargroove** (+ Double Trouble, free DLC) | none: Archipelago's Wargroove Client writes the mod and campaign into `%APPDATA%\Chucklefish\Wargroove` | none; the client is in Archipelago | none | 355 MB; 2D, Direct3D 11 | the client joins; the game talks to it through files in `<game>\AP` |
| Noita | Noita's own mod system; mod 1.5.0 (MIT) ships a 32-bit `lua-apclientpp.dll` | none | none | 1.6 GB; 2D but every pixel simulated: heavy on the CPU | Options, Mod Settings (stored in Noita's compressed `save00` files); "unsafe mods" must be allowed by hand |
| Blasphemous | BepInEx 5 in BrandenEK's ModdingTools (no licence file) + 7 mods (MIT); the Linux build cannot connect (its websocket library has no TLS), so Windows build under Proton | the Mod Installer (.NET, Windows) or a manual unzip | none | 4 GB; 2D Unity | a menu on a new save; kept in the save |
| Inscryption | BepInEx 5 (`BepInExPack_Inscryption` 5.4.2306) + ArchipelagoMod 1.0.3 (MIT), Thunderstore | r2modman / Thunderstore app, or a manual unzip | none | 3 GB; light 3D Unity | a menu on a new save; kept in `ArchipelagoSaveFiles/<save>/ArchipelagoData.json` (prefillable) |
| Bomb Rush Cyberfunk | BepInEx 5.4.22 + ModLocalizer 1.0.1 + BRC-Archipelago 1.0.6 (MIT) | r2modman, or a manual unzip | none | 6 to 10 GB; stylised 3D Unity | buttons beside the save files |
| Muse Dash | MelonLoader 0.7.x (Apache-2.0) + ArchipelagoMuseDash 1.5.39 (MIT) | MelonLoader.Installer.exe, or a manual unzip | .NET 6 desktop runtime in the prefix; IL2CPP: the first start downloads Cpp2IL and generates assemblies | 3 to 5 GB; 2D, but a rhythm game: timing-sensitive under translation | a button on the title screen |
| A Hat in Time | the Workshop mod 3026842601 (Steam Workshop only) + the AHIT Client (Python, in Archipelago) | Steam: the `tcplink` beta branch and the Workshop | none | about 15 GB; 3D Unreal Engine 3 | the client proxies the room on localhost; the game connects on a new save |
| Dark Souls III | ModEngine2 (3.x) or ModEngine3 (4.x) + the client DLL (MIT) | **DS3Randomizer.exe (.NET), mandatory since client 3.0** ("static randomizer", once per room); the guide says it must run under plain Wine, not Proton | .NET 6, VC++ | about 25 GB + DLC; heavy 3D | the client's console (3.x) or an overlay (4.x); Steam must be running and online |

Dark Souls III has no plain-mod route left. The 2.x client was a lone `dinput8.dll` with no randomizer exe, but
it needs a downpatched game and an old world. The current world accepts only static-randomizer clients
`>=3.0.0-beta.24 <3.1.0`. So it stays kind D (a separate Windows tool), and it is also the heaviest game of the nine.

## The picks: Undertale and Wargroove

| | Undertale | Wargroove | Why not the others (first) |
|---|---|---|---|
| Mod loader to install | none | none | BepInEx / MelonLoader games add a loader, DLL overrides, and for some a .NET runtime in the prefix |
| Files to download | none: the patch is in Archipelago 0.6.8, already in the runtime | none: the mod and campaign are in Archipelago 0.6.8 | Blasphemous: 8 zips; BRC: 3; Inscryption: 2 from Thunderstore; A Hat in Time: Workshop only |
| Client | Archipelago's own, run by Droidipelago on the Linux side (like the text client today) | the same | the BepInEx/MelonLoader mods connect from inside the game |
| Install | 157 MB | 355 MB | 1.6 to 25 GB |
| Graphics | 2D, Direct3D 9 | 2D, Direct3D 11 | Noita is CPU-heavy; BRC, A Hat in Time and DS3 are 3D |
| Runs without the Steam client (tested under Wine) | **yes** (prints "SteamInit failed" and carries on; the patched copy has no `steam_api.dll`, as `/auto_patch` makes it) | **no**: SteamAPI_Init fails, it opens `steam://run/607050` and quits (exit code 53), with or without `steam_appid.txt` | untested |
| Route ([PC-GAMES.md](PC-GAMES.md), "Three routes") | 3: Droidipelago's tile, "Start without Steam" (`droiddeck-proton-run`) | 1: started by Steam, Droidipelago's client beside it | |

The two picks test what kind C has in common: a Windows game under DroidDeck's Proton whose data Droidipelago
must reach inside the Wine prefix. They also test both routes. Undertale runs without Steam, and Wargroove needs
the Steam client running, which is the question Hollow Knight left open: is Steam's memory affordable beside a
light game?

Undertale leaves Archipelago's core after 0.6.8 ([CATALOG.md](CATALOG.md)): its author now releases it as a
separate `.apworld`. While Droidipelago pins 0.6.8 this changes nothing; once past it, its patch and client come
from that `.apworld` (check its licence then).

Next after these, for the BepInEx route (`WINEDLLOVERRIDES="winhttp=n,b"`): Inscryption (two packages, a
prefillable connection file, light 3D) or Blasphemous (2D, but 8 zips and no licence on ModdingTools). Whether
either runs without the Steam client is not known.

## Tested on PC (Wine 9.0, no Steam client)

Steam's Windows installs were copied into WSL. Wine ran with a fresh prefix, drawing into Xvfb through Mesa's
llvmpipe (Mesa's 32-bit GL is needed for Undertale). A local room was generated from one Undertale and one
Wargroove slot and hosted with Archipelago 0.6.8's `MultiServer.py`, and the clients ran from Archipelago 0.6.8's
source with its requirements, through `build/files/proton_client.py`.

**Undertale: works end to end except a check from play.**

- `steam_mods.py prepare undertale` built the patched copy: links to Steam's install, `data.win` patched,
  `steam_api.dll` left out, and `Custom Sprites/Which Character.txt`. Without that last file the patched game
  stops on entering the first room ("File is not opened for reading" in `obj_mainchara`).
- The client joined the room, with its save folder pointed into the prefix.
- The game asked "What save slot?" (a Windows input box, default 1) and played the intro. In the first room it
  showed "(You feel like doing NEUTRAL.)", read from the client's `neutral.route`.
- A `/send` of Monster Candy from the server showed in game as "(You got a Monster Candy)".
- The game writes its own files (`undertalefile1.ini`, `spots.mine`) in the same folder.
- No check was sent from play. The nearest checks are in the Ruins (the candy bowl, `Candy 1`), a few minutes in.

**Wargroove: the client works, the game needs Steam.**

- The client joined, wrote the mod (`mods/ArchipelagoMod/*.dat`) and the campaign (`save/campaign-c40a…cmp`)
  into the prefix's `AppData/Roaming/Chucklefish/Wargroove`, and its exchange files into `<game>/AP`
  (`AP_settings.json`, `commander.json`, `seed*`).
- A `/send` of a Spearman became `AP_52000.item` there.
- The game itself never got past SteamAPI_Init without a Steam client (above). On DroidDeck it has to be
  started by Steam, with the client beside it.
- Under `--nogui`, Archipelago 0.6.8's Wargroove client crashes on joining (`self.ui.update_tracker()` with no
  window); `proton_client.py` gives it a window that does nothing.
- It ignored SIGTERM and needed SIGKILL: the launcher's stop must check this.

## Tested on the Thor (5 Dec 2026, by hand over adb)

DroidDeck 0.7.11, Proton `DroidDeck-Proton-11-14.2`, the player's installed Droidipelago runtime (its Python and
Archipelago 0.6.8) with this branch's `steam_mods.py` and `proton_client.py` copied into a test folder. The room
ran on the PC, reached through `adb reverse`. Commands were sent with `tools/dd.sh` (`ctl run`, `ctl guest`,
`ctl native`, `ctl input`); x86 programs ran as `droiddeck-fex run --mode on -- <program>`.

**Undertale (route 3, no Steam client running): works end to end except a check from play.**

- `steam_mods.py prepare undertale` built the patched copy from Steam's install in 4 s.
- `ctl run -- droiddeck-proton-run --prefix 391540 <copy>/UNDERTALE.exe` started it in a DroidDeck session with no
  Steam. The game process was up 10 s later and the "What save slot?" box showed within 40 s. The title screen
  reads "UNDERTALE AP V1.00", so the patched `data.win` loaded.
- `proton_client.py undertale` (under `droiddeck-fex`) joined the room with its save folder in Steam's own
  prefix (`compatdata/391540`).
- In the first room the game read the route ("You feel like doing NEUTRAL"), gave the start items from the
  room (ITEM button, Ruins Key, …), and a `/send` of Monster Candy from the server showed as "(You got a Monster
  Candy)".
- Frame rate on screen: 23 to 26 fps against the game's 30, standing in the first room. The game used about 44%
  of one core, so it is not CPU-bound; frame pacing is still to be looked at, and the owner should judge it by
  feel.
- Memory (PSS, one sample after the item): the game 392 MB, Wine's services and `explorer.exe` about 240 MB, the
  `steam.exe` launcher stub 85 MB, the client 254 MB: about 1 GB in all, under half of Hollow Knight. The device
  still had 2.8 GB available.
- No check was sent from play (the candy bowl in the Ruins needs a player).

**Wargroove (route 1, started by Steam): the mod loads; a level and a check need a player.**

- The save folder was backed up first (`playerProgress` and the rest of `AppData/Roaming/Chucklefish/Wargroove`).
- `proton_client.py wargroove` joined the room from the Thor and wrote the same files as on PC: `<game>/AP/`, the
  mod in `mods/ArchipelagoMod/` and the campaign in `save/`.
- Started again from the running Steam client (`ctl launch 607050`; Steam asks which of three launch options, and
  "Play Wargroove" was picked with "Ask me each time"), the game reached its title screen in about 1 minute, and
  Custom Content, Create, Campaign listed "Archipelago", which opened in the campaign editor.
- Not done: playing the first level and sending a check, and receiving an item in a level.
- `ctl quit` with no game focused quit the Steam client itself, not just the game.
- The game rewrote `playerProgress` on start or quit (the backup differs). It was left as the game wrote it,
  because Steam Cloud syncs that folder.

**Answers to the two questions below:**

- Q1: no. Another test on the same handhelds found that a program under FEX cannot start a native ARM one, so
  `launch.sh` cannot call `droiddeck-proton-run` (a native Python script that starts ARM64 Proton). Undertale is
  handed to `Droidipelago.sh` instead, as SNI is.
- Q2: `--prefix <id>` uses `<Steam root>/steamapps/compatdata/<id>` and picks the Proton that Steam's
  `CompatToolMapping` gives that app id (DroidDeck's script `droiddeck-proton-run`, `fixed()` and
  `choose_tool()`). So `--prefix 391540` shares Steam's Undertale prefix, its Proton and its saves.

Left as it was found: the test files in Wargroove's game and save folders and Undertale's test save were removed
afterwards, and the player's runtime was not changed. The test folder (the patched copy, about 60 MB, the
scripts and the save backup) is kept on the device for the hands-on test.

## What Droidipelago adds (edited, tested on PC; the client and prepare step also by hand on the Thor)

- **`build/files/proton_client.py`** (shipped beside `steam_mods.py`): starts Archipelago's Undertale or Wargroove
  client with the paths it needs on Linux:
  - Undertale: the save folder `<prefix user>/AppData/Local/UNDERTALE`. Its client otherwise uses a literal
    `%localappdata%`, which Linux does not expand; `/savepath` is the manual fix in its guide. Also the room from
    `--connect` (its `main()` ignores the command line) and the slot from `AP_SLOT`.
  - Wargroove: `appdata` set to `<prefix user>/AppData/Roaming` (the client reads that variable, and on Linux it
    has no other name), the `root_directory` setting set to the game's folder, the slot from `AP_SLOT`, and the
    no-window fix.

  `<prefix user>` is `<library>/steamapps/compatdata/<appid>/pfx/drive_c/users/steamuser`: Proton's user is
  always `steamuser`.
- **`steam_mods.py prepare undertale <work> <Archipelago folder>`**: builds `<work>/undertale` and prints
  `UNDERTALE.exe` in it.
  - It checks that the install is the Windows build (`wrong-build` if Steam was set to "Linux x86 (FEX)" for it)
    and that `data.win` is the 1.08 one the patch is made for (sha256 `b718f822…`).
  - Like the Hollow Knight copy, it is rebuilt only when the Steam build, `data.win` or the patch changes.
  - `steam-setup` refuses Undertale: DroidDeck's Steam gives a game with a Windows build its Proton by default,
    so there is nothing to set.
- `GAME=undertale` in a game file (`launch.sh`, `launch-pcgame.sh`) and the native Proton starter in
  `Droidipelago.sh`: "The launch" below. Not built: anything for Wargroove, which Droidipelago cannot start.

Licences: nothing new is downloaded or bundled. Undertale's patch and Wargroove's mod and campaign files are
part of Archipelago 0.6.8's worlds (MIT), which the runtime already ships and lists. The game files stay the
player's own; the patched `data.win` is made on the device from the player's copy, as `/auto_patch` does.

### Where each file goes

| | Undertale (own patched copy, route 3) | Wargroove (Steam's install, route 1) |
|---|---|---|
| Game started | `~/.local/share/archipelago-android/steam/undertale/UNDERTALE.exe` | Steam's own `steamapps/common/Wargroove/win64_bin/wargroove64.exe` |
| Prefix | `compatdata/391540` (Steam's own, so the saves are where Steam's copy keeps them) or a Droidipelago one (see Q2 below) | `compatdata/607050` (Steam's) |
| Written by the client | `pfx/drive_c/users/steamuser/AppData/Local/UNDERTALE/*.item, *.route, …` | `…/AppData/Roaming/Chucklefish/Wargroove/mods/ArchipelagoMod/`, `…/save/campaign-c40a6e5b0cdf86ddac03b276691c483d.cmp`, and `<game>/AP/` |
| Player's own data at risk | none: the guide says the Archipelago copy does not overwrite vanilla saves | `save/playerProgress` holds all campaigns' progress; back it up before the first run, as the guide says |

### DroidDeck's per-game settings

Neither game needs a DLL override, a mod loader, .NET or a FEX preset of its own as far as the PC shows. Start
with DroidDeck's defaults (Proton `DroidDeck-Proton-11-14.2` on the Thor, DXVK) and change one thing at a time
only if a game fails:

- Undertale: 32-bit, Direct3D 9 (DXVK's d3d9 or WineD3D). DroidDeck 0.7.0 fixed 32-bit games' load address.
- Wargroove: 64-bit, Direct3D 11 (DXVK).

## The launch (both questions answered on the Thor)

**Q1. Can `launch.sh`, which runs under FEX, start `droiddeck-proton-run`?** No (above). So Undertale is handed
over the way SNI is:

```
Droidipelago.sh (ARM): if droiddeck-proton-run is there, a loop waits for $AP_PROTON_REQ/go
launch.sh (FEX):       steam_mods.py prepare undertale <work> $AP                -> the patched copy
                       client: proton_client.py undertale <prefix user> --connect $SERVER --nogui
                               (started once Proton has made the prefix: pfx/user.reg)
launch-pcgame.sh:      writes go (PREFIX=391540, EXE=<copy>/UNDERTALE.exe, LOG=<logs>/game.log)
Droidipelago.sh loop:  setsid droiddeck-proton-run --prefix 391540 <exe>; writes pid, then rc
launch-pcgame.sh:      waits for rc, as for any other game's exit code
```

- The game runs in a session of its own, so stopping it reaches Wine's processes too. The loop stops it when
  the launcher writes `stop` (its stand-in process was told to end) or when the launcher is gone.
- Every other game stops the loop at once (`drop_proton` in `launch.sh`, as for SNI and the native helpers).
- `GAME=undertale` on a PC, or from a `Droidipelago.sh` without the loop, ends with a message saying to start it
  from DroidDeck.
- The room is not waited for before the game starts: Undertale reaches the room only through its client.
- Tested on PC with a stand-in for `droiddeck-proton-run`: a normal exit and a failed start pass their exit
  code back; a stop from the launcher, and the launcher killed outright, both end the stand-in and its
  children.
- **Tested on the Odin 2 Portal from a build** (runtime 41f4bd238b72903f, 5 Dec 2026; DroidDeck's Proton
  11-14.4; Undertale freshly installed and never started, so Proton made its prefix during the run): a game file
  with `GAME=undertale` in `patches/`, started from a DroidDeck script tile. The launcher built the patched copy,
  the native loop started the game (the save-slot box was up within 100 s of the tap, including the first unpack
  of the runtime), the Undertale Client joined the room once the prefix was there, and a Monster Candy sent from
  the room showed in game. Quitting the game (holding Esc) ended it with exit code 0; the launcher finished,
  DroidDeck's session went back to idle, and no game, client or helper process was left.

**Q2. Which prefix does `droiddeck-proton-run --prefix <id>` use?** `compatdata/<id>` in Steam's root library,
with the Proton Steam maps to that app id: `--prefix 391540` shares Steam's prefix and saves. If Steam has never
started Undertale, the first run makes the prefix.

**Wargroove (route 1)** cannot be started by Droidipelago at all. Its `wargroove64.exe` has a `.bind` section:
Steam's DRM wrapper (SteamStub), Valve's stock protection, which runs before the game's own code and makes Steam
start the game when its client is not running (that is the `steam://run` and exit 53 seen under Wine). The game
also calls `SteamAPI_RestartAppIfNecessary`. Removing the wrapper (Steamless and the like) is circumventing DRM,
which Droidipelago does not do. Undertale has no wrapper, which is why it runs as a copy. A `.bind` section is a
quick test for the other Windows candidates.

### Route 1 through a Steam launch option (explored 5 Dec 2026; tested on the Thor 6 Dec 2026)

Steam runs a game's launch option with `%command%` replaced by the game's whole command. A program put before
`%command%` therefore runs in Steam's session with the game as its child, and can start Archipelago's client beside
the game. On the Thor a probe option recorded the command Steam gives it:

```
steam-launch-wrapper --oom-score-adjust 900 -- …/steamrtarm64/reaper SteamLaunch AppId=607050 --
  …/compatibilitytools.d/DroidDeck-Proton …/droiddeck-proton-wrap waitforexitandrun …/win64_bin/wargroove64.exe --dx11
```

Steam runs the option through `/bin/sh -c`, natively (`uname -m` is `aarch64`), with `STEAM_COMPAT_*`,
`SteamAppId`, `DD_LAUNCH_DIR` and DroidDeck's other variables set, and with Steam's overlay in `LD_PRELOAD`.

- **Where the option lives:** `userdata/<account>/config/localconfig.vdf`, `UserLocalConfigStore` → `Software`
  → `Valve` → `Steam` → `apps` → `607050` → `LaunchOptions` (DroidDeck's own `droiddeck-proton-run` reads it
  there for "Start without Steam"). DroidDeck does not rewrite it. Like `config.vdf` for `steam-setup`, it can be
  written only while Steam is closed (Steam writes the file back on exit, keeping the option), so only with the
  player's yes, a copy kept, and never over an option the player set themselves.
- **`build/files/steam_wrap.sh`** (shipped in the runtime by `05-runtime.sh`): the option is
  `/root/.local/share/archipelago-android/runtime/steam_wrap.sh wargroove %command%`. It finds the runtime from
  its own place (Steam sets `XDG_DATA_HOME` itself), so a test copy elsewhere works the same way.
  - With no request it runs the game and nothing else, so playing Wargroove from Steam stays the normal game.
  - With a request from Droidipelago (`archipelago-android/steam/wargroove.request`: room, slot, password, logs
    folder, prefix user, game folder, time made), it uses the request once and ignores it after ten minutes. It
    starts `proton_client.py wargroove` under `droiddeck-fex`, in a process group of its own, reading commands
    from `logs/client.in` like the launcher's client, with Steam's overlay taken out of `LD_PRELOAD` (Archipelago's
    client reads no commands when it sees the overlay there). It runs the game, then stops the client's group
    (SIGKILL after SIGTERM, which that client ignores) and passes the game's exit code back to Steam.
- **Tested on the Thor (6 Dec 2026, over adb, the wrapper from a test folder, Archipelago's Python from the
  installed runtime, a local room through `adb reverse`):**
  - Steam started Wargroove through the wrapper; the wrapper started the client under FEX; the client joined the
    room, set up the game's `AP` folder (28 files) and the mod, took an item sent from the room (`AP_52000.item`)
    and answered a command written to `client.in`.
  - When the game ended, the wrapper logged `game exited (0); client stopped`, the client was gone and the pipe
    removed.
  - `droiddeck-steam-launch bigpicture 607050`, run from a script session (`droiddeck-script-run`), ended that
    session and opened Steam on Wargroove within about 10 seconds; the script itself is stopped then, so
    everything after the hand-over must be the wrapper's. Steam then asked which launch to use (below), and after
    that the game, the wrapper and the client ran as above.
  - When the game DroidDeck was asked to start ends, DroidDeck closes Steam ("the app asked for a clean exit"),
    so the player is back in DroidDeck. A session killed that way never runs the wrapper's last lines, but the
    session's teardown stops the client anyway.
  - Memory, Steam's client and web helpers, Wargroove and the client together: about 2.7 GB of 7.2 GB available
    throughout (Wargroove 0.63 GB resident, Steam's client 0.28 GB and web helpers about 0.6 GB, the client
    67 MB).
- **Tested on the Odin 2 Portal (7 Dec 2026, the same way, with the device's owner playing):**
  - Started from Steam with the option set, the wrapper started the client, the client joined and received an
    item, and the owner played the first level of the Archipelago campaign ("Humble Beginnings"): all four of
    its checks (two chests, a unit, the victory) reached the room, two of them items for another game's slot.
    When the game ended the wrapper stopped the client. About 3.2 GB available with everything running.
  - The hand-over from a script session behaved as on the Thor, and the owner saw the cover on the screen itself:
    first over Steam's launch picker, then over the running game. Leaving the session and resuming it, or
    re-attaching with `droiddeckctl start steam --reuse`, brought the cover back; only Steam's exit removed it.
    The session's events (`frame.first`, `session.ready`) were the same as for a normal start.
  - **Fixed in DroidDeck 0.8.0** (same day, on the Portal): the same hand-over showed Steam's launch picker on the
    screen, then the game, with no cover; the wrapper started the client, it joined, and it was stopped when the
    game ended.
- **Problems found:**
  1. **Launch picker.** Wargroove has three launch entries (Play, OpenGL, No Intro), so Steam asks which to use,
     with "Don't ask again" or "Ask me each time" under each. On DroidDeck 0.8.0 the picker shows after the
     hand-over; on 0.7.11 it was hidden behind the cover (next point). The tile's message should tell the player
     to pick "Play Wargroove" (and "Don't ask again" if they like).
     Not tried: a `steam://` address that names the launch entry.
  2. **DroidDeck's "Starting Steam" cover stayed up** (DroidDeck 0.7.11, seen on the Thor and on the Portal's
     screen; fixed in 0.8.0). After `droiddeck-steam-launch` from a script session, DroidDeck's loading screen ("Starting Steam /
     Getting the Linux runtime ready") stays over Steam and over the running game, with the session `READY` and
     the game focused, until Steam exits. Steam started directly (`droiddeckctl start steam`) shows normally.
  3. **One low-memory kill.** On the first start (Steam started while the app was in picture-in-picture, with
     Chrome and other apps in the background), Android's low-memory killer stopped DroidDeck itself three seconds
     after Wargroove's window appeared, at critical pressure, with about 3 GB reported available a second earlier.
     The next three starts ran normally. Worth watching; a play session should start with few other apps open.
  4. A Steam session started while the app showed picture-in-picture got a 0 × 0 window ("Invalid browser
     dimensions") and never started the game; it had to be closed and started again.
- **The tile's side** (`GAME=wargroove` in a game file; `launch.sh`, `steam_mods.py`, shipped `steam_wrap.sh`):
  1. `steam_mods.py prepare wargroove` checks the install (`wrong-build` without `win64_bin/wargroove64.exe`)
     and Steam's prefix for it (`not-started`: the game was never started from Steam, so Proton has made no
     prefix), and prints the prefix's user folder and the game folder. It writes no mod files: the client
     copies them in its constructor, before it connects, and the game reads them only when the player starts
     the campaign.
  2. `steam_mods.py launch-option wargroove <work> "<runtime>/steam_wrap.sh wargroove %command%" check` says
     whether the option is set in every signed-in account's `localconfig.vdf`. If not, the launcher asks the
     player (`ask_player`), then sets it with Steam closed, each file backed up into `steam/steam-backup`
     (`steam-running` and `no-steam` as for `steam-setup`). An option of the player's own (one without
     `steam_wrap.sh` in it) is never replaced: `player-option` tells the player to clear it.
  3. After the room checks (`SERVER=local` is refused: a room on the device would stop with the launcher), it
     writes `steam/wargroove.request` (room, slot, password, the game's logs folder, prefix user, game folder,
     `COPYTO` = `Droidipelago/logs/<name>`, time made), shows a message that Steam opens next and to pick
     "Play Wargroove", and runs `droiddeck-steam-launch bigpicture 607050`. The wrapper copies the logs to
     `COPYTO` every ten seconds and when the game ends, since the launcher has gone by then.
  4. There is no DroidDeck version to check from a script, so the message also says to update DroidDeck if
     the "Starting Steam" screen stays over the game (the 0.7.11 cover bug).
- **Tested from a build on the Odin 2 Portal (7 Dec 2026, DroidDeck 0.8.0):** the build in a test tile with its
  own data folder, a local room through `adb reverse`. The launcher found the install and prefix, asked about
  the launch option (answered Yes), set it with Steam closed (backup kept), wrote the request, showed the
  "Steam opens next" message and handed over; Steam showed the launch picker, then the game. The wrapper started
  the client, which joined the room, set up the game's `AP` folder and took an item sent from the room; when the
  game ended the wrapper stopped the client, and the logs reached `Droidipelago/logs/<name>` (inside Steam's
  session `/root/Storage` is shared storage, as it is for the launcher). On 0.8.0 the launcher was still running
  when `droiddeck-steam-launch` returned (it logged the return), so its own exit ran as usual.
  - On a PC, a client that cannot reach the room tries to show Archipelago's error window and its server loop
    ends; the launcher's clients have a restart loop, this one does not yet.
- **Still open:** the launch picker above; a client restart if the room is unreachable at the start; Droidipelago's status helpers and companion page do not
  run in Steam's session in this design (the wrapper could start them the same way if wanted).

## Thor test plan

Steps 1 to 7, 10 and 11 were done on 5 Dec 2026 (above). Left: the owner's play in steps 8 and 12 (a check from
each game, an item inside a Wargroove level), and a run from a Droidipelago build once the launcher branches
exist. Memory with Steam running was sampled on 6 Dec 2026 (Route 1 above).

Before starting, make sure no other test is using the Thor.

**The device's owner (about 15 minutes of hands-on, mostly waiting for downloads):**

1. DroidDeck: turn on Debugging tools and wireless debugging.
2. In DroidDeck's Steam, install **Undertale** and **Wargroove** on internal storage, and leave Compatibility at
   its default (Proton). That is 0.5 GB in all. Keep the screen on while it downloads. Check that Wargroove's
   Double Trouble DLC is installed with it (it is free).
3. Start each game from Steam once, to the title screen, then quit. That makes both prefixes and Wargroove's
   AppData folder. Then close Steam.

**Tester, Undertale (about 45 minutes):**

4. Host a local room (one Undertale and one Wargroove slot) on the PC and reach it from the Thor with `adb reverse`,
   as the group B test did.
5. Copy `steam_mods.py` and `proton_client.py` into a test folder on the device and run `prepare undertale`
   through `nat`, timing it.
6. **Q1:** start `droiddeck-proton-run --prefix 391540 <copy>/UNDERTALE.exe`, first from `nat` (native) and
   then from inside `droiddeck-fex run --mode on`. Record which works, and whether DroidDeck shows the game (a
   script session is needed for a window; `droiddeck-script-run` as `dd.sh` `start_app` does).
7. Start `proton_client.py undertale` under `droiddeck-fex`, with `AP_SLOT` set, and check that the slot joins.
8. **Owner:** play: the save-slot box (default 1: A or Enter, or touch), the intro, the name, then into the
   Ruins to the candy bowl. The tester sends an item with `/send` and checks it shows in game. The owner takes the
   candy, and the room logs `Candy 1` as checked.
9. Measure (below), then quit the game and stop the client.

**Tester and owner, Wargroove (about 45 minutes):**

10. Back up `playerProgress` and `playerProgress.bak` from `compatdata/607050/…/Chucklefish/Wargroove/save` (via
    `nat`).
11. Start `proton_client.py wargroove <prefix user> <Steam's Wargroove folder>` under `droiddeck-fex` through
    `nat`. Check that it joins and writes the mod and campaign files.
12. **Owner:** open Steam and start Wargroove from it, then go to Story, Campaign, Custom, Archipelago, and play
    the first level to its end (a check). The tester sends a Spearman and checks it in game.
13. Measure (below) with the Steam client running: this is the number that decides route 1.
14. Clean up: stop the client and the room, put the backups back if the campaign files changed anything,
    remove the test folder, set the screen timeout back, and remove `adb reverse`.

Steps 4 to 9 need no Steam action from the tester. Every Steam action (installs, starting Wargroove) is the
account owner's: the tester never signs in to Steam or uses the account.

## Timing and memory plan (as for Hollow Knight)

- **Start:** from the start command to DroidDeck's first frame (`ctl state`, `firstFrame`), and to the title
  screen. For Undertale this also covers the patched copy's first build (`prepare undertale` log) and Proton's first
  start in a new prefix.
- **Frame rate:** DroidDeck's `pacing`, 30 s each: Undertale in the Ruins and in a battle; Wargroove on a map,
  and during the enemy turn.
- **Memory**, sampled every 15 s, from cheap counters only. Do not read `smaps_rollup` or `dumpsys meminfo`
  during play: that stalled Hollow Knight.
  - `/proc/meminfo` MemAvailable;
  - `/sys/class/kgsl/kgsl/page_alloc` (GPU memory, ordinary RAM on these chips);
  - `ps` resident size of the game's FEX process, `wineserver`, the client (`proton_client.py`) and, for
    Wargroove, Steam's processes (`steam`, `steamwebhelper`) and DroidDeck's Android app.
- **Low-memory kills:** `logcat` lines from `lowmemorykiller` during each run. A kill of DroidDeck itself fails the
  route.
- Compare with Hollow Knight: about 2.4 GB for the game, and 0.45 GB for Droidipelago's helpers with the
  tracker open.

## Estimate of Thor time

About 2 hours with the Thor to ourselves:

| Part | Time |
|---|---|
| The owner's setup (installs, first starts) | 15 minutes, mostly downloads |
| Undertale | 45 minutes, of which about 15 are the owner playing to the candy bowl |
| Wargroove | 45 minutes, of which about 20 are the owner playing the first level |
| Clean-up | 15 minutes |

Q1 is the largest unknown. If `droiddeck-proton-run` cannot be started from the script session at all, Undertale
falls back to route 1 like Wargroove (started from Steam, with the client beside it). That adds about half an hour.
