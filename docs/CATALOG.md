# Core game catalog (Archipelago 0.6.8)

What each game on Archipelago's core list needs, and what Droidipelago can do with it today. "Core" means the
81 games whose worlds ship in the `worlds/` folder of Archipelago's `0.6.8` tag, the version the build pins
(`build/01-download.sh`). Facts come from each game's setup guide at that tag. Each world name in the table
links to its guide. Anything that is not in the guide is marked *(not in guide)*. This is a research document
(roadmap workstream 1): nothing here was run on a handheld for this sweep. The "Droidipelago" column says what
has been tested and cites [DEVELOPMENT.md](DEVELOPMENT.md) where something was.

Droidipelago is an unofficial fan project, not affiliated with or endorsed by Archipelago or DroidDeck.

## Summary

**How the 81 games run**

| Kind | Count | Games |
|---|---|---|
| Emulated console game | 30 | 10 BizHawk Client, 10 SNI, 4 BizHawk with the game's own Lua connector, 3 own client over RetroArch network commands, 3 own client reading another program's memory (Dolphin, ScummVM, any Genesis emulator) |
| PC game with a mod or client | 36 | Steam, GOG, Epic and others; see "PC games by kind" |
| Source port or recompilation | 8 | APDOOM (DOOM, DOOM II, Heretic), sm64ex, OpenGOAL (Jak and Daxter), Aquaria Randomizer, V6AP (VVVVVV), Daxanadu (Faxanadu) |
| Standalone randomizer game | 7 | APQuest, Bumper Stickers, Celeste 64, ChecksFinder, Meritous, Paint, Yacht Dice |

**What Droidipelago can do now**

| Status | Count | Games |
|---|---|---|
| Works (patched, joined a real room and received an item on a handheld) | 26 | GBA through BizHawk: Circle of the Moon, Pokemon Emerald, Mario & Luigi, Yu-Gi-Oh! 2006, MegaMan Battle Network 3 (own client). Game Boy / Color through BizHawk: Pokemon Red/Blue, Super Mario Land 2, Link's Awakening DX (own client). NES through BizHawk: Mega Man 2, Mega Man 3, The Legend of Zelda (own client), Final Fantasy (ROM made on its website). Atari 2600 through BizHawk: Adventure (own client). SNES through RetroArch and SNI: Super Metroid, A Link to the Past, SMZ3, Super Mario World, EarthBound, Lufia II, Final Fantasy Mystic Quest (ROM made on its website), Secret of Evermore (own client); through snes9x-nwa: Kirby's Dream Land 3, Yoshi's Island. N64 through the bridge: Castlevania 64. Own clients over RetroArch: Gauntlet Legends (N64), Zillion (Master System). Results: [COMPATIBILITY.md](COMPATIBILITY.md) |
| Should work in the handheld's own browser (no Droidipelago needed) | 4 | Yacht Dice, Paint, Bumper Stickers (itch.io web build), ChecksFinder (itch.io web build) |
| Needs work: emulated or Archipelago-client games | 3 | Ocarina of Time (BizHawk N64 with own connector); The Wind Waker (Dolphin); APQuest (game inside a Kivy client; in the launcher, tested on PC and on the AYN Thor) |
| Needs work: ports and standalone games | 10 | DOOM 1993, Heretic, VVVVVV, Aquaria, Meritous (built for Debian 11, joined a room on PC and on the AYN Thor); Faxanadu (built for Debian 11, starts on PC, black screen on the Thor); DOOM II (same build as DOOM, not run). Meritous, APDOOM (DOOM, DOOM II, Heretic), VVVVVV (V6AP) and Aquaria are in the download, tested through the launcher on PC and on the AYN Thor; Faxanadu is not in the launcher. Super Mario 64 (build from source); Jak and Daxter (OpenGOAL); Celeste 64 (Windows build, Proton; its source needs an unpublished Foster revision, so no Linux build) |
| Needs work: PC games (workstream 3) | 34 | All PC games except the two below |
| Out of reach | 4 | Civilization VI and Choo-Choo Charles (guides say Windows only), Landstalker and Shivers (Windows-only client that attaches to another program's memory) |

**Groupings for the next workstreams**

- **Core-game systems sweep (workstream 7).** Done on 2 Dec 2026: Game Boy, Game Boy Color, NES and Atari 2600
  now run on a handheld alongside GBA, SNES and N64 (see [COMPATIBILITY.md](COMPATIBILITY.md)).
  Zillion (Master System) and Gauntlet Legends run in RetroArch with their own clients. Secret of Evermore
  runs with its own client. Still without a route: Ocarina of Time (on hold; see its note below). The Wind Waker is
  GameCube, which Droidipelago does not support. No
  core game is on Genesis through BizHawk Client, DS or PS1. Landstalker is Genesis, but its client is
  Windows-only. There is no core game on Saturn or PSP, so the missing paths for those systems block nothing
  on the core list.
- **Bridge in real play (workstream 2).** Castlevania 64 is the core BizHawk Client game for the bridge.
  Gauntlet Legends and Zillion also use RetroArch, but through their own clients, not the bridge.
- **PC games (workstream 3).** See [PC games by kind](#pc-games-by-kind). Kinds: 4 have a native Linux route in
  their guide; 4 more have native Linux builds that the guide doesn't mention; 8 are Windows builds whose guides
  describe Proton or Wine (Celeste 64, a standalone game, is a ninth of this kind); 18 are Windows games whose
  guides say nothing about Linux; 2 are Windows-only by their guides' own words. Separately, the 8 ports either
  have a Linux build already (Aquaria, Jak and Daxter, sm64ex) or are open source and could be built for
  Linux x86-64 or natively for ARM.
- **Trackers (workstream 4).** 21 guides name a PopTracker pack. Of those, these games run in Droidipelago:
  Circle of the Moon, Mario & Luigi, Pokemon Emerald, Pokemon Red/Blue, Super Mario World, EarthBound and The
  Legend of Zelda. The Wind Waker has a pack but needs work first. 15 games carry their own tracker inside the game or its client. Three guides point to Universal Tracker. See
  [Trackers](#trackers).

## Newer Archipelago releases

The newest release is still **0.6.8** (published 4 Oct 2026; checked 30 Nov 2026), so the pinned version is the
current one and no release adds or removes a core game. On the `main` branch (31 commits past 0.6.8),
**Undertale has been removed from core** (["Remove Undertale from Core"](https://github.com/ArchipelagoMW/Archipelago/pull/6590),
merged 15 Nov 2026). Its author moved it to a separately released `.apworld` so it can update more often.
No other world folder was added or removed on `main`. Undertale will therefore drop off the core list at the
next release. After that it is a community world.

## Abbreviations

- **BH generic**: Archipelago's BizHawk Client plus `connector_bizhawk_generic.lua`. Droidipelago's default for
  non-SNES ROMs, and what the bridge stands in for.
- **SNI**: Archipelago's SNI client plus SNI. In Droidipelago, SNES games run in RetroArch with
  bsnes-mercury, and SNI is the native ARM build.
- **RA netcmd**: RetroArch's network command port (55355), read directly by the game's own client.
- **PT**: [PopTracker](https://github.com/black-sliver/PopTracker/releases) with the named pack.
- "Two programs": the guide expects a second window open beside the game (client, Lua console, text client).

## The catalog

| Game | World (guide) | Runs as | Client | Extra pieces | Trackers | Droidipelago now |
|---|---|---|---|---|---|---|
| Adventure | [`adventure`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/adventure/docs/setup_en.md) | Atari 2600, BizHawk only (2.7 recommended) | BizHawk with own connector: `connector_adventure.lua` + AdventureClient | NTSC ROM; `.apadvn`; BizHawk ≤2.8 Lua core switch | none named | **Works**: patched, joined and received an item on the AYN Thor ([results](COMPATIBILITY.md)); Atari2600Hawk core, Adventure Client; take the `.apadvn` from the host's zip and set `SERVER=` in a `.conf` |
| A Hat in Time | [`ahit`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/ahit/docs/setup_en.md) | PC: Steam only, `tcplink` beta branch | Steam Workshop mod + AHIT Client in the launcher | DLC optional; developer console | PT [ahit-poptracker](https://github.com/Mysteryem/ahit-poptracker/releases) | **Needs work (PC)**: Windows UE3 game, Proton *(not in guide)*; Steam must run |
| A Link to the Past | [`alttp`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/alttp/docs/multiworld_en.md) | SNES: snes9x-nwa, snes9x-rr, bsnes-plus, BizHawk (BSNES), RetroArch 1.10.1+ with bsnes-mercury, FXPak Pro | SNI | Japan v1.0 ROM; `.aplttp`; optional LttP Adjuster, MSU-1 | none named | **Works**: patched, joined and received an item on the AYN Thor ([results](COMPATIBILITY.md)); Japan 1.0 ROM |
| APQuest | [`apquest`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/apquest/docs/setup_en.md) | Standalone: the game is the APQuest Client (Python/Kivy) | its own launcher client | keyboard controls | PT [ap-quest-tracker](https://github.com/palex00/ap-quest-tracker/releases/latest) | **Needs work**: in the launcher (`GAME=apquest`) with a gamepad patch; on the AYN Thor it joined, a chest was checked and a sent item arrived; no button quits it |
| Aquaria | [`aquaria`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/aquaria/docs/setup_en.md) | Port: Aquaria Randomizer engine over the bought game's data; Windows, Linux AppImage, Linux tar | built into the randomizer | copy of the original game folder; Linux libraries listed | PT [aquaria-ap-tracker](https://github.com/palex00/aquaria-ap-tracker/releases/latest) | **Needs work (port)**: in the download: built for Debian 11 from source, started from a game file; joined a room and received an item on PC and on the AYN Thor, full screen; player supplies the game's folders ([PC-GAMES.md](PC-GAMES.md)) |
| Blasphemous | [`blasphemous`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/blasphemous/docs/setup_en.md) | PC: store not stated | [Multiworld mod](https://github.com/BrandenEK/Blasphemous.Randomizer.Multiworld) via BrandenEK's Mod Installer | optional Boots of Pleading / Double Jump mods (needed by some options) | in-game [Rando Map mod](https://github.com/BrandenEK/Blasphemous.Randomizer.MapTracker) | **Needs work (PC)**: guide silent on Linux |
| Bomb Rush Cyberfunk | [`bomb_rush_cyberfunk`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/bomb_rush_cyberfunk/docs/setup_en.md) | PC: Steam | BRC_Archipelago, BepInEx 5.4.22 (Thunderstore / r2modman or manual) | ModLocalizer.dll; optional QoL mods | in-game [MoreMap](https://thunderstore.io/c/bomb-rush-cyberfunk/p/TRPG/MoreMap/) | **Needs work (PC)**: Windows Unity, BepInEx under Proton *(not in guide)* |
| Bumper Stickers | [`bumpstik`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/bumpstik/docs/setup_en.md) | Standalone: BumpStikAP exe, or [in the browser on itch.io](https://kewliomzx.itch.io/bumpstik-ap) | built into the game | none | none named | **Should work (browser)**: play the web build in the handheld's browser |
| Choo-Choo Charles | [`cccharles`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/cccharles/docs/setup_en.md) | PC: Steam; "the Mod is not handled by Linux or Mac" | CCCharles_Random files in the game folder; console `/connect` | names without spaces | none named | **Out of reach**: Windows only per guide |
| Celeste 64 | [`celeste64`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/celeste64/docs/guide_en.md) | Standalone: free AP build of the game (Windows exe); Linux via Proton as non-Steam game | built in; edit `AP.json` | none | PT [Celeste-64-AP-Tracker](https://github.com/PoryGone/Celeste-64-AP-Tracker/releases/) | **Needs work (PC/Proton)**: free and small, a good first Proton test; a Linux build from its source fails (Foster revision not public, PC-GAMES.md) |
| Celeste (Open World) | [`celeste_open_world`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/celeste_open_world/docs/guide_en.md) | PC: Celeste 1.4 from any store; guide covers Windows/Linux | Archipelago Open World mod via Everest (Olympus) | keyboard for connect fields | none named | **Needs work (PC)**: native Linux per guide |
| ChecksFinder | [`checksfinder`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/checksfinder/docs/setup_en.md) | Standalone: own game, [web version on itch.io](https://suncat0.itch.io/checksfinder) | built into the game (the launcher's ChecksFinder Client is not used) | none | none named | **Should work (browser)** |
| Civilization VI | [`civ_6`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/civ_6/docs/setup_en.md) | PC: Steam or Epic, both expansions; "Firaxis does not support the necessary tooling for MacOS or Linux" | Civ6 client (Tuner) + Civ VI AP mod | `.apcivvi`; Tuner option on | none named | **Out of reach**: Windows only per guide |
| Castlevania 64 | [`cv64`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/cv64/docs/setup_en.md) | N64, BizHawk 2.7+ | BH generic | US 1.0 `.z64`; `.apcv64`; Controller Pak as memory card | none ("no map tracker exists"); in-game Countdown | **Works**: bridge + Mupen64Plus-Next on the AYN Thor, one item each way, 55-60 fps ([bridge README](../bridge/README.md)) |
| Castlevania: Circle of the Moon | [`cvcotm`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/cvcotm/docs/setup_en.md) | GBA, BizHawk 2.7+ | BH generic | US ROM (not the Wii U VC dump); `.apcvcotm` | PT [Circle-of-the-Moon-AP-Tracker](https://github.com/BowserCrusher/Circle-of-the-Moon-AP-Tracker/releases/latest) | **Works**: patched, joined and received an item on the AYN Thor ([results](COMPATIBILITY.md)) |
| Dark Souls III | [`dark_souls_3`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/dark_souls_3/docs/setup_en.md) | PC: Steam, 1.15.2 only | DS3 AP client: DS3Randomizer.exe + ModEngine2 launcher | .NET 6 in Wine; Steam online; DLC | [DS3_AP_Maptracker](https://github.com/TVV1GK/DS3_AP_Maptracker) | **Needs work (PC)**: Proton steps in guide; likely too heavy for a handheld under translation *(judgement)* |
| DLC Quest | [`dlcquest`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/dlcquest/docs/setup_en.md) | PC: Steam recommended | DLCQuestipelago (BepInEx, own installer) | text client for commands | none named | **Needs work (PC)**: Windows XNA; guide silent on Linux |
| DOOM 1993 | [`doom_1993`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/doom_1993/docs/setup_en.md) | Port: APDOOM (Crispy DOOM) + `DOOM.WAD` | built into the port | text client recommended | built-in level-select map; PT [doom-ap-tracker](https://github.com/Ozone31/doom-ap-tracker/releases) | **In the download** (built by `04f-apdoom.sh`, started from a game file with `GAME=doom` and the player's `DOOM.WAD`): joined a room, received an item and played with the pad on the AYN Thor (35 fps) ([PC-GAMES.md](PC-GAMES.md)) |
| DOOM II | [`doom_ii`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/doom_ii/docs/setup_en.md) | Port: APDOOM + `DOOM2.WAD` | built into the port | as DOOM 1993 | built-in level-select map | **In the download** (`GAME=doom2`), as DOOM 1993; not run (no `DOOM2.WAD` at hand) |
| EarthBound | [`earthbound`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/earthbound/docs/setup_en.md) | SNES: snes9x-rr, BizHawk (BSNES), snes9x-nwa, RetroArch 1.10.3+ (no core named) | SNI | `EarthBound (USA).sfc`; `.apeb` | PT [earthbound_poptracker](https://github.com/PinkSwitch/earthbound_poptracker/releases/tag/ebpoptracker1.0) | **Works**: patched, joined and received an item on the AYN Thor ([results](COMPATIBILITY.md)) |
| Factorio | [`factorio`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/factorio/docs/setup_en.md) | PC: factorio.com build (plus a second standalone copy as server) | FactorioClient in the launcher + per-seed mod | factorio.com login; Space Age off | none named | **Needs work (PC)**: native Linux build; two game processes plus the client |
| Faxanadu | [`faxanadu`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/faxanadu/docs/setup_en.md) | Port-like: Daxanadu runs the NES ROM itself | built in | `Faxanadu (U).nes`; no patch file; text client recommended | built-in tracker | **Needs work (port)**: built for Debian 11 from source; starts on PC; on the AYN Thor only a black screen (OpenGL through zink); needs the `c6c826df…` ROM dump ([PC-GAMES.md](PC-GAMES.md)) |
| Final Fantasy | [`ff1`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/ff1/docs/multiworld_en.md) | NES, BizHawk | BH generic | ROM and yaml made on [finalfantasyrandomizer.com](https://finalfantasyrandomizer.com/); no AP patch | none named | **Works**: ROM and yaml made on the website, played through a game file (`SLOT=`, `ROM=`) on the AYN Thor ([COMPATIBILITY.md](COMPATIBILITY.md)). The randomizer is C#/Blazor, too large to bundle |
| Final Fantasy Mystic Quest | [`ffmq`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/ffmq/docs/setup_en.md) | SNES: snes9x-rr, BizHawk, RetroArch 1.10.1+ bsnes-mercury, FXPak Pro | SNI | `.apmq` is turned into a ROM on [ap.ffmqrando.net](https://ap.ffmqrando.net/Archipelago), not by Archipelago; NA 1.0/1.1 ROM | none named | **Works**: ROM made on the website from the `.apmq`, played through a game file on the AYN Thor ([COMPATIBILITY.md](COMPATIBILITY.md)) |
| Gauntlet Legends | [`gl`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/gl/docs/setup_en.md) | N64, **RetroArch only**, Mupen64Plus-Next | Gauntlet Legends Client (launcher) over RA netcmd | US ROM; `.apgl`; network commands on | none named | **Works**: RetroArch (Mupen64Plus-Next) with its own client; the launcher sets CountPerOp 1 for it ([COMPATIBILITY.md](COMPATIBILITY.md)) |
| Heretic | [`heretic`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/heretic/docs/setup_en.md) | Port: APDOOM + `HERETIC.WAD` | built into the port | as DOOM | built-in level-select map | **In the download** (`GAME=heretic`): joined a room, received an item and played with the pad on the AYN Thor (34.5 fps) |
| Hollow Knight | [`hk`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/hk/docs/setup_en.md) | PC: Steam, GOG, Game Pass; Windows, Mac, Linux, Steam Deck | Archipelago mod via Lumafly (HK modding API, not BepInEx) | recommended add-on mods | in-game Archipelago Map Mod | **Works (PC)**: Droidipelago builds a modded copy of the player's own Steam install and starts it from a game file (`GAME=hollowknight`; [PC-GAMES.md](PC-GAMES.md)) |
| Hylics 2 | [`hylics2`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/hylics2/docs/setup_en.md) | PC: Steam or itch.io (Windows steps only) | ArchipelagoHylics2, BepInEx 5 32-bit | console `/connect` | none named | **Needs work (PC)**: Windows, guide silent on Linux |
| Inscryption | [`inscryption`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/inscryption/docs/setup_en.md) | PC: Steam | ArchipelagoMod, BepInEx (r2modman / Thunderstore) | back up save | none named | **Needs work (PC)**: guide silent on Linux |
| Jak and Daxter | [`jakanddaxter`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/jakanddaxter/docs/setup_en.md) | Port: OpenGOAL + ArchipelaGOAL mod; Windows and Linux | Jak and Daxter Client (launcher) drives the compiler and the game | PS2 disc data; compiler window open; local ports 8181/8112; xterm on Linux | in-game item/move trackers | **Needs work (port)**: Linux build exists; heavy, three processes, player's disc data |
| Kirby's Dream Land 3 | [`kdl3`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/kdl3/docs/setup_en.md) | SNES: snes9x-nwa, snes9x-rr, BizHawk (BSNES), bsnes-plus-nwa, FXPak Pro. **"RetroArch is currently incompatible"** | SNI | `.apkdl3`; USA or J ROM | none named | **Works**: runs in snes9x-nwa (built for the payload); joined a real room on the AYN Thor through SNI, 60 fps (DEVELOPMENT.md, "SNES") |
| Kingdom Hearts | [`kh1`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/kh1/docs/kh1_en.md) | PC: HD 1.5+2.5 ReMIX, Epic or Steam | KH1 Client + OpenKH Mods Manager (Panacea, Lua backend) | KH1FM randomizer `mod_generator.exe` per seed | none named | **Needs work (PC)**: all Windows tooling; heavy |
| Kingdom Hearts 2 | [`kh2`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/kh2/docs/setup_en.md) | PC: HD 1.5+2.5 ReMIX, pinned Epic/Steam builds | KH2 Client (reads game memory) + OpenKH mods | several OpenKH mods listed | PT [kh2-ap-tracker](https://github.com/palex00/kh2-ap-tracker/releases/latest/) | **Needs work (PC)**: Windows tooling, memory-reading client; heavy |
| Link's Awakening DX | [`ladx`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/ladx/docs/setup_en.md) | GBC: RetroArch 1.10.3+ with SameBoy, or BizHawk 2.8+ | Links Awakening DX client (launcher), RA netcmd or `connector_ladx_bizhawk.lua` | `.apladx`; USA/Europe 1.0 ROM | Magpie tracker from the client's "Open Tracker" button | **Works**: patched, joined and the client received an item on the AYN Thor ([results](COMPATIBILITY.md)); BizHawk (Gambatte) with the LADX client and its BizHawk connector |
| Landstalker | [`landstalker`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/landstalker/docs/landstalker_setup_en.md) | Genesis: RetroArch or BizHawk 2.9.1, Genesis Plus GX core | separate `randstalker_archipelago.exe`, "only available on Windows"; builds the ROM and hooks emulator memory | US ROM; no patch file | item and map tracker in the client | **Out of reach**: Windows-only client attaching to an emulator process |
| Lingo | [`lingo`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/lingo/docs/setup_en.md) | PC: Steam | randomizer via Steam Workshop or manual download | none | [Lingo AP Tracker](https://code.fourisland.com/lingo-ap-tracker/about/CHANGELOG.md) | **Needs work (PC)**: guide silent on Linux |
| Lufia II Ancient Cave | [`lufia2ac`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/lufia2ac/docs/setup_en.md) | SNES: snes9x-rr, BizHawk (BSNES), RetroArch 1.10.3+ bsnes-mercury, FXPak Pro | SNI | `.apl2ac`; USA ROM | none named | **Works**: patched, joined and received an item on the AYN Thor ([results](COMPATIBILITY.md)) |
| Super Mario Land 2 | [`marioland2`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/marioland2/docs/setup_en.md) | Game Boy, BizHawk 2.9.1 recommended | BH generic | v1.0 ROM; `.apsml2` | none named | **Works**: patched, joined and the client received an item on the AYN Thor ([results](COMPATIBILITY.md)) |
| Meritous | [`meritous`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/meritous/docs/setup_en.md) | Standalone: meritous-ap exe | built in; edit `meritous-ap.json` | keyboard | none named | **Needs work (port), joined a room on PC**: the upstream Linux build needs glibc 2.38; built from source for Debian 11; joined a room on PC and on the AYN Thor (23 fps of its 30), item received; gamepad patch tested on PC and on the Thor. **In the download** (built by `04e-meritous.sh`, started from a game file with `GAME=meritous`, no ROM, no music); that route joined a local room and received an item on PC and on the AYN Thor ([PC-GAMES.md](PC-GAMES.md)) |
| The Messenger | [`messenger`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/messenger/docs/setup_en.md) | PC: Steam mentioned | AP mod on Courier mod loader; launcher component installs and starts it | | PT [TheMessengerTrackPack](https://github.com/alwaysintreble/TheMessengerTrackPack) | **Needs work (PC)**: guide silent on Linux |
| Mario & Luigi: Superstar Saga | [`mlss`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/mlss/docs/setup_en.md) | GBA, BizHawk (2.9.1 recommended) | BH generic | US ROM; `.apmlss` | PT [MLSS-PopTracker](https://github.com/seto10987/MLSS-PopTracker/releases) | **Works**: patched, joined and received an item on the AYN Thor ([results](COMPATIBILITY.md)) |
| Mega Man 2 | [`mm2`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/mm2/docs/setup_en.md) | NES, BizHawk 2.7+ | BH generic | English ROM *or* `Proteus.exe` from Mega Man Legacy Collection (Steam); `.apmm2` | none named | **Works**: patched, joined and received an item on the AYN Thor ([results](COMPATIBILITY.md)) |
| Mega Man 3 | [`mm3`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/mm3/docs/setup_en.md) | NES, BizHawk 2.7+, NesHawk core (QuickNes glitches) | BH generic | as Mega Man 2; `.apmm3` | none named | **Works**: patched, joined and received an item on the AYN Thor ([results](COMPATIBILITY.md)); NesHawk |
| MegaMan Battle Network 3 | [`mmbn3`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/mmbn3/docs/setup_en.md) | GBA, BizHawk 2.7+ | BizHawk with own connector: `connector_mmbn3.lua` + MMBN3Client | US Blue ROM (extractable from Legacy Collection Vol. 1); `.apbn3` | none named | **Works**: patched, joined and the client received an item on the AYN Thor ([results](COMPATIBILITY.md)); MMBN3 Client and its connector |
| Muse Dash | [`musedash`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/musedash/docs/setup_en.md) | PC: Steam; "Windows 8 or Newer" | AP mod on MelonLoader 0.7.0 | .NET runtimes | none named | **Needs work (PC)**: Windows IL2CPP; timing-sensitive rhythm game |
| Noita | [`noita`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/noita/docs/setup_en.md) | PC: Steam or GOG | AP mod in Noita's mod menu ("unsafe mods" on) | | PT [Noita-poptracker](https://github.com/ScipioWright/Noita-poptracker/releases/latest) | **Needs work (PC)**: Windows-only game *(not in guide)* |
| Ocarina of Time | [`oot`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/oot/docs/setup_en.md) | N64, BizHawk 2.10+ | BizHawk with own connector: `connector_oot.lua` + OoTClient | US 1.0 ROM; `.apz5`; Expansion Slot on | none named | **Needs work (large)**: BizHawk's N64 core is waterboxed; the bridge speaks only the generic protocol. See notes |
| Old School RuneScape | [`osrs`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/osrs/docs/setup_en.md) | PC: live MMO through RuneLite | RuneLite plugins (Archipelago, Region Locker) | new Ironman account; Jagex launcher if migrated | in-client task list | **Needs work (PC)**: Java client *(not in guide)*; online account |
| Overcooked! 2 | [`overcooked2`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/overcooked2/docs/setup_en.md) | PC: Windows 10+, Steam or Epic | OC2-Modding (BepInEx) | installer is a `.bat` | none named | **Needs work (PC)**: Windows, guide silent on Linux |
| Paint | [`paint`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/paint/docs/guide_en.md) | Standalone: [web app](https://mariomantaw.github.io/jspaint/) | built into the page | keep the URL (progress is in it) | none named | **Should work (browser)** |
| Pokemon Emerald | [`pokemon_emerald`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/pokemon_emerald/docs/setup_en.md) | GBA, BizHawk 2.7+ | BH generic | English ROM; `.apemerald`; optional sprite adjuster | PT [Emerald-AP-Tracker](https://github.com/seto10987/Archipelago-Emerald-AP-Tracker/releases/latest) | **Works**: patched, joined and received an item on the AYN Thor ([results](COMPATIBILITY.md)) |
| Pokemon Red and Blue | [`pokemon_rb`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/pokemon_rb/docs/setup_en.md) | Game Boy, BizHawk 2.3.1+ (2.9.1 recommended) | BH generic | ROM matching `game_version`; `.apred`/`.apblue` | PT [rb_tracker](https://github.com/palex00/rb_tracker/releases/latest) | **Works**: patched, joined and received an item on the AYN Thor ([results](COMPATIBILITY.md)) |
| Raft | [`raft`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/raft/docs/setup_en.md) | PC: Steam, beta branch `1.09_precrossplayupdate` | Raftipelago + ModUtils on Raft Mod Loader | | none named | **Needs work (PC)**: RML is a Windows injector |
| Risk of Rain 2 | [`ror2`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/ror2/docs/setup_en.md) | PC: store not stated | Archipelago mod via r2modman / Thunderstore | | none named | **Needs work (PC)**: 3D, guide silent on Linux |
| Sonic Adventure 2 Battle | [`sa2b`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/sa2b/docs/setup_en.md) | PC: Steam (Battle DLC for some checks); guide has a Linux / Steam Deck section (Proton) | SA2B_Archipelago via SA Mod Manager | .NET 8 desktop runtime; APCpp.dll; 60 Hz | PT [SA2B_AP_Tracker](https://github.com/PoryGone/SA2B_AP_Tracker/releases/) | **Needs work (PC)**: Proton route documented |
| Satisfactory | [`satisfactory`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/satisfactory/docs/setup_en.md) | PC: Steam or Epic, supported branch | Archipelago Randomizer mod via Satisfactory Mod Manager | | none named | **Needs work (PC)**: UE5, very likely too heavy *(judgement)* |
| Saving Princess | [`saving_princess`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/saving_princess/docs/setup_en.md) | PC: itch.io GameMaker exe; client runs it through Wine on non-Windows (tested on Ubuntu) | Saving Princess Client installs, patches and launches; AP built into the patched game | Wine or 7z on Linux | in-game autotracker | **Needs work (PC)**: Wine route documented, small 2D game |
| Starcraft 2 | [`sc2`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/sc2/docs/setup_en.md) | PC: Battle.net; Linux via Wine/Lutris documented | Starcraft 2 Client launches missions | `/download_data` maps; hotkey profile | mission map in the client | **Needs work (PC)**: online account, Wine, heavy, mouse and keyboard |
| shapez | [`shapez`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/shapez/docs/setup_en.md) | PC: Steam | shapezipelago JS mod in the game's mods folder | hints and tutorials off | Universal Tracker (no link in guide) | **Needs work (PC)**: native Linux build *(not in guide)*; mouse-heavy |
| Shivers | [`shivers`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/shivers/docs/setup_en.md) | ScummVM 2.7+ with the GOG or disc game | Shivers Randomizer client attaches to ScummVM | | PT [Shivers-AP-Tracker](https://github.com/Shivers-Randomizer/Shivers-AP-Tracker/releases/latest) | **Out of reach**: Windows client attaching to another process *(platform not in guide)* |
| A Short Hike | [`shorthike`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/shorthike/docs/setup_en.md) | PC: Steam, Epic or itch.io | AShortHike.Randomizer via BrandenEK's Mod Installer | deferred to the mod's readme | PT [shorthike-archipelago-poptracker](https://github.com/chandler05/shorthike-archipelago-poptracker/releases) | **Needs work (PC)**: guide silent on Linux; light game |
| Super Metroid | [`sm`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/sm/docs/multiworld_en.md) | SNES: snes9x-nwa, snes9x-rr, bsnes-plus, BizHawk (BSNES), RetroArch 1.10.1+ bsnes-mercury, FXPak Pro | SNI | `Super Metroid (Japan, USA).sfc`; `.apsm` | none named | **Works**: joined a real room on the AYN Thor (DEVELOPMENT.md, "What was tested") |
| Super Mario 64 | [`sm64ex`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/sm64ex/docs/setup_en.md) | Port: sm64ex AP fork, built by the player (SM64AP-Launcher on Windows/Flatpak, or `make`) | built into the port; command-line arguments | US or JP ROM needed **at build time**; SDL2, GLEW | none named | **Needs work (port)**: the build bakes in the player's ROM, so it cannot ship; see notes |
| Super Mario World | [`smw`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/smw/docs/setup_en.md) | SNES: snes9x-rr, BizHawk (BSNES), RetroArch 1.10.3+ bsnes-mercury, FXPak Pro | SNI | `Super Mario World (USA).sfc`; `.apsmw` | PT [SMW_AP_Tracker](https://github.com/PoryGone/SMW_AP_Tracker/releases/) | **Works**: patched, joined and received an item on the AYN Thor ([results](COMPATIBILITY.md)) |
| SMZ3 | [`smz3`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/smz3/docs/multiworld_en.md) | SNES: as Super Metroid | SNI | **two** base ROMs (Super Metroid, Zelda 3 JP 1.0); `.apsmz3` | none named | **Works**: patched, joined and received an item on the AYN Thor ([results](COMPATIBILITY.md)); both base ROMs in `roms/` |
| Secret of Evermore | [`soe`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/soe/docs/multiworld_en.md) | SNES: as Super Metroid | browser client [ap-soeclient](http://evermizer.com/apclient) talking to SNI | `.apsoe` applied in the browser ([apbpatch](https://evermizer.com/apbpatch)); USA ROM | none named | **Works**: RetroArch (bsnes-mercury) + SNI with ap-soeclient's console build, which the download now includes ([COMPATIBILITY.md](COMPATIBILITY.md)) |
| Stardew Valley | [`stardew_valley`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/stardew_valley/docs/setup_en.md) | PC: 1.6, Steam recommended | StardewArchipelago 7.x.x on SMAPI | mod version pinned to 7.x.x | [Universal Tracker](https://github.com/FarisTheAncient/Archipelago/releases?q=Tracker) with Stardew support | **Works (PC)**: Droidipelago adds SMAPI and the mod to a copy of the player's own Steam install and starts it from a game file (`GAME=stardew`; [PC-GAMES.md](PC-GAMES.md)) |
| Subnautica | [`subnautica`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/subnautica/docs/setup_en.md) | PC: Steam or Epic; Linux via `WINEDLLOVERRIDES` | AP mod, BepInEx bundled | | in-game `tracker` command | **Needs work (PC)**: Proton route documented; 3D |
| Terraria | [`terraria`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/terraria/docs/setup_en.md) | PC: Terraria + tModLoader on Steam | AP mod from the Steam Workshop | recommended utility mods | none named | **Needs work (PC)**: native Linux tModLoader *(not in guide)*; needs Steam |
| Timespinner | [`timespinner`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/timespinner/docs/setup_en.md) | PC: Steam, Humble or GOG; Linux and Mac builds of the randomizer | TsRandomizer launcher hosts the game | | none named | **Needs work (PC)**: native Linux x86-64 per guide; a strong candidate |
| The Legend of Zelda | [`tloz`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/tloz/docs/multiworld_en.md) | NES, BizHawk 2.3.1+ only | BizHawk with own connector: `connector_tloz.lua` + Zelda 1 Client | US PRG0 ROM; `.aptloz` | PT [tloz_brooty](https://github.com/Br00ty/tloz_brooty/releases/latest) | **Works**: patched, joined and received an item on the AYN Thor ([results](COMPATIBILITY.md)); PRG0 ROM, Zelda 1 Client and its connector |
| TUNIC | [`tunic`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/tunic/docs/setup_en.md) | PC: Steam or Game Pass; Steam Deck supported via Proton | TUNIC Randomizer on BepInEx 6.0.0-pre.1 IL2CPP exactly | | PT [TunicTracker](https://github.com/SapphireSapphic/TunicTracker/releases/latest), [auto-tracker](https://github.com/radicoon/tunic-rando-tracker/releases/latest), [web entrance tracker](https://scipiowright.gitlab.io/tunic-tracker/), [Universal Tracker](https://github.com/FarisTheAncient/Archipelago/releases/latest) | **Needs work (PC)**: Proton route documented; 3D |
| The Wind Waker | [`tww`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/tww/docs/setup_en.md) | GameCube, Dolphin (latest; Flatpak on Linux) | The Wind Waker Client reads Dolphin's memory (`dolphin-memory-engine`) | NA ISO patched by the separate [TWW AP wwrando build](https://github.com/tanjo3/wwrando/releases?q=tag%3Aap_2); Dolphin settings | PT [ww-poptracker](https://github.com/Mysteryem/ww-poptracker/releases/latest) | **Needs work (large)**: Dolphin and the patcher in the download; GameCube speed under translation unknown |
| Undertale | [`undertale`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/undertale/docs/setup_en.md) | PC: Steam, Windows build only; Linux via Proton or Wine | Undertale Client `/auto_patch`es a copy of the game | `/savepath` on Linux | none named | **Needs work (PC)**: leaves core after 0.6.8 (see above) |
| VVVVVV | [`v6`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/v6/docs/setup_en.md) | Port: V6AP build over the Steam/GOG game data | built into the exe; launch arguments | `.apv6` for offline | none named | **Needs work (port)**: in the download: built for Debian 11 from source with its own SDL 2.30, started from a game file; joined a room and received an item on PC and on the AYN Thor; player supplies `data.zip` ([PC-GAMES.md](PC-GAMES.md)) |
| Wargroove | [`wargroove`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/wargroove/docs/wargroove_en.md) | PC: Steam + Double Trouble DLC, Windows and Linux (Proton) | Wargroove Client installs the mod files | `root_directory` in host.yaml | none named | **Needs work (PC)**: Proton route documented |
| The Witness | [`witness`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/witness/docs/setup_en.md) | PC: 64-bit Windows | separate Witness randomizer exe attaches to the running game | | PT [witness_archipelago_tracker](https://github.com/NewSoupVi/witness_archipelago_tracker/releases) | **Needs work (PC)**: Windows; the attaching client would need the same Wine prefix |
| Yacht Dice | [`yachtdice`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/yachtdice/docs/setup_en.md) | Standalone: [web game](https://yacht-dice-ap.netlify.app/) | built into the page | none | none named | **Should work (browser)** |
| Yoshi's Island | [`yoshisisland`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/yoshisisland/docs/setup_en.md) | SNES: snes9x-rr, BizHawk (BSNES), snes9x-nwa. **"RetroArch and FXPakPro are not currently supported"** | SNI | `.apyi`; English 1.0 ROM | none named | **Works**: as Kirby's Dream Land 3; Super FX levels at 60 fps on the AYN Thor |
| Yu-Gi-Oh! 2006 | [`yugioh06`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/yugioh06/docs/setup_en.md) | GBA, BizHawk 2.7+ | BH generic | US or EU ROM; `.apygo06` | none named | **Works**: joined a real room on the AYN Thor (DEVELOPMENT.md, "What was tested") |
| Zillion | [`zillion`](https://github.com/ArchipelagoMW/Archipelago/blob/0.6.8/worlds/zillion/docs/setup_en.md) | Master System, RetroArch 1.10.3+ with SMS Plus GX or Genesis Plus GX | Zillion Client (launcher) over RA netcmd | `Zillion (UE) [!].sms`; `.apzl`; Linux supported | in-client map (`/map`) | **Works**: RetroArch (Genesis Plus GX) with its own client ([COMPATIBILITY.md](COMPATIBILITY.md)) |

## PC games by kind

Input for workstream 3. "Guide" means the game's setup guide says so; "*(not in guide)*" is general knowledge
to check.

| Kind | Games |
|---|---|
| Native Linux route in the guide | Hollow Knight, Celeste (Open World), Timespinner, Factorio (Linux mods path given) |
| Native Linux build likely, guide silent *(not in guide)* | Stardew Valley (SMAPI), Terraria (tModLoader), shapez, Old School RuneScape (RuneLite, Java) |
| Windows build, guide describes Proton or Wine | Sonic Adventure 2 Battle, Subnautica, TUNIC, Dark Souls III, Undertale, Wargroove, Saving Princess, Starcraft 2 (and Celeste 64, counted as standalone above) |
| Windows game, guide silent on Linux | A Hat in Time, Blasphemous, Bomb Rush Cyberfunk, DLC Quest, Hylics 2, Inscryption, Kingdom Hearts, Kingdom Hearts 2, Lingo, The Messenger, Muse Dash, Noita, Overcooked! 2, Raft, Risk of Rain 2, Satisfactory, A Short Hike, The Witness |
| Windows only per guide | Civilization VI, Choo-Choo Charles |

Not in this catalog, which lists Archipelago 0.6.8's own worlds: community worlds that ship as recipes. OpenTTD (a free Linux
game with Archipelago built in), One Step From Eden and Caves of Qud (Windows versions from Steam, with mods) were tried briefly
on an AYN Thor ([COMPATIBILITY.md](COMPATIBILITY.md#steam-games-from-the-players-own-copy)).

4 + 4 + 8 + 18 + 2 = the 36 PC games.

Things that cut across the kinds:

- **Needs the Steam client running or a Steam-only feature:** A Hat in Time (Workshop + beta branch), Terraria
  (Workshop), Lingo (Workshop, or a manual download), Raft (beta branch), Dark Souls III (Steam online).
- **Needs an online account beyond a store:** Old School RuneScape (Jagex), Starcraft 2 (Battle.net),
  Factorio (factorio.com login for the server copy).
- **Mod loaders in use:** BepInEx (Bomb Rush Cyberfunk, DLC Quest, Hylics 2, Inscryption, Overcooked! 2,
  Risk of Rain 2, Subnautica, TUNIC), MelonLoader (Muse Dash), Thunderstore/r2modman (Bomb Rush Cyberfunk,
  Inscryption, Risk of Rain 2), Everest (Celeste), Lumafly / HK modding API (Hollow Knight), SMAPI (Stardew
  Valley), tModLoader (Terraria), SA Mod Manager (SA2B), Courier (The Messenger), Raft Mod Loader, OpenKH
  (Kingdom Hearts 1 and 2), ModEngine2 (Dark Souls III), Satisfactory Mod Manager, the game's own mod folder
  (Noita, shapez, Factorio, Civilization VI, Wargroove).
- **A client must run beside the game:** A Hat in Time, Civilization VI, Factorio, Kingdom Hearts 1 and 2,
  Starcraft 2, Undertale, Wargroove, Saving Princess (all through Archipelago's launcher); Dark Souls III,
  The Witness (separate exe). Droidipelago already ships Archipelago, so the launcher-based clients come
  with it.
- **Heavy 3D games, probably too slow under translation** *(judgement, not measured)*: Dark Souls III,
  Satisfactory, Kingdom Hearts 1 and 2, Risk of Rain 2, Subnautica, TUNIC, The Witness, A Hat in Time,
  Starcraft 2.
- **Light candidates for a first try:** Timespinner and Celeste (Open World) (native Linux), Stardew Valley,
  Celeste 64 (free, Proton), Saving Princess (Wine route built into its client), Hollow Knight.

## Trackers

Input for workstream 4. PopTracker itself is <https://github.com/black-sliver/PopTracker/releases>.

**PopTracker packs named in the guides (21):**

| Game | Pack | Droidipelago status of the game |
|---|---|---|
| Castlevania: Circle of the Moon | [Circle-of-the-Moon-AP-Tracker](https://github.com/BowserCrusher/Circle-of-the-Moon-AP-Tracker/releases/latest) | works |
| Mario & Luigi: Superstar Saga | [MLSS-PopTracker](https://github.com/seto10987/MLSS-PopTracker/releases) | works |
| Pokemon Emerald | [Archipelago-Emerald-AP-Tracker](https://github.com/seto10987/Archipelago-Emerald-AP-Tracker/releases/latest) | works |
| Pokemon Red and Blue | [rb_tracker](https://github.com/palex00/rb_tracker/releases/latest) | works |
| Super Mario World | [SMW_AP_Tracker](https://github.com/PoryGone/SMW_AP_Tracker/releases/) | works |
| EarthBound | [earthbound_poptracker](https://github.com/PinkSwitch/earthbound_poptracker/releases/tag/ebpoptracker1.0) | works |
| The Legend of Zelda | [tloz_brooty](https://github.com/Br00ty/tloz_brooty/releases/latest) | works |
| The Wind Waker | [ww-poptracker](https://github.com/Mysteryem/ww-poptracker/releases/latest) | needs work |
| DOOM 1993 | [doom-ap-tracker](https://github.com/Ozone31/doom-ap-tracker/releases) | needs work (port) |
| Aquaria | [aquaria-ap-tracker](https://github.com/palex00/aquaria-ap-tracker/releases/latest) | needs work (port) |
| Celeste 64 | [Celeste-64-AP-Tracker](https://github.com/PoryGone/Celeste-64-AP-Tracker/releases/) | needs work |
| APQuest | [ap-quest-tracker](https://github.com/palex00/ap-quest-tracker/releases/latest) | needs work |
| A Hat in Time | [ahit-poptracker](https://github.com/Mysteryem/ahit-poptracker/releases) | PC |
| Kingdom Hearts 2 | [kh2-ap-tracker](https://github.com/palex00/kh2-ap-tracker/releases/latest/) | PC |
| The Messenger | [TheMessengerTrackPack](https://github.com/alwaysintreble/TheMessengerTrackPack) | PC |
| Noita | [Noita-poptracker](https://github.com/ScipioWright/Noita-poptracker/releases/latest) | PC |
| Sonic Adventure 2 Battle | [SA2B_AP_Tracker](https://github.com/PoryGone/SA2B_AP_Tracker/releases/) | PC |
| A Short Hike | [shorthike-archipelago-poptracker](https://github.com/chandler05/shorthike-archipelago-poptracker/releases) | PC |
| TUNIC | [TunicTracker](https://github.com/SapphireSapphic/TunicTracker/releases/latest) | PC |
| The Witness | [witness_archipelago_tracker](https://github.com/NewSoupVi/witness_archipelago_tracker/releases) | PC |
| Shivers | [Shivers-AP-Tracker](https://github.com/Shivers-Randomizer/Shivers-AP-Tracker/releases/latest) | out of reach |

**Other external trackers:** [Lingo AP Tracker](https://code.fourisland.com/lingo-ap-tracker/about/CHANGELOG.md),
[DS3_AP_Maptracker](https://github.com/TVV1GK/DS3_AP_Maptracker), TUNIC's
[item auto-tracker](https://github.com/radicoon/tunic-rando-tracker/releases/latest) and
[web entrance tracker](https://scipiowright.gitlab.io/tunic-tracker/), and
[Universal Tracker](https://github.com/FarisTheAncient/Archipelago/releases?q=Tracker) (Stardew Valley,
TUNIC; shapez names it without a link).

**Trackers built into the game or its client (15):** Link's Awakening DX (Magpie, from the client),
Zillion (`/map`), DOOM 1993 / DOOM II / Heretic (level-select map), Faxanadu (Daxanadu), Jak and Daxter,
Hollow Knight (Archipelago Map Mod), Blasphemous (Rando Map mod), Bomb Rush Cyberfunk (MoreMap), Subnautica
(`tracker` command), Saving Princess, Landstalker (client), Starcraft 2 (client), Old School RuneScape
(plugin). Castlevania 64 and Circle of the Moon also have an in-game "Countdown" of unchecked locations per area.

Every room also has Archipelago's own web tracker on its room page, which a phone or the handheld's browser
can open whatever the game.

## Per-game notes

**Gauntlet Legends (N64).** The known odd one out among the N64 games. It does not use BizHawk at all: the guide
says "Retroarch is only emulator this client will accept", with the Mupen64Plus-Next core and network commands
turned on (Settings > User Interface > Show Advanced Settings, then Settings > Network > Network Commands,
port left at the default). The Gauntlet Legends Client from Archipelago's launcher talks to RetroArch directly
and asks for the slot name after connecting. Double-clicking the `.apgl` patch patches the ROM and starts the
client. Droidipelago now has that route (2 Dec 2026): an `.apgl` patch goes to RetroArch (Mupen64Plus-Next) **without**
the bridge, with the Gauntlet Legends Client, the slot name read from the patch, and CountPerOp set to 1 for this
ROM only. It played at 57.7 fps on the AYN Thor; details in [COMPATIBILITY.md](COMPATIBILITY.md).

**Zillion and Link's Awakening DX.** Like Gauntlet Legends, these clients read RetroArch's network command port
themselves. Zillion runs on Genesis Plus GX (already pinned) or SMS Plus GX; Link's Awakening DX needs SameBoy,
which would be a new pinned core. LADX can also run in BizHawk, where Game Boy Color is not waterboxed, using
its own `connector_ladx_bizhawk.lua`. Zillion now runs in RetroArch (Genesis Plus GX) with its own
client, like Gauntlet Legends; LADX runs in BizHawk with its own client.

**Adventure, The Legend of Zelda, MegaMan Battle Network 3.** Their BizHawk systems (Atari 2600, NES, GBA) are
not waterboxed, so the emulator side should be fine. Each uses an older per-game Lua connector
(`connector_adventure.lua`, `connector_tloz.lua`, `connector_mmbn3.lua`) and its own client
(`AdventureClient.py`, `Zelda1Client.py`, `MMBN3Client.py`), not BizHawk Client. The launcher would need to
pick the connector and client from the patch extension (`.apadvn`, `.aptloz`, `.apbn3`).

**Ocarina of Time.** It uses BizHawk with its own `connector_oot.lua` and OoTClient. BizHawk's N64 core is
waterboxed, so it cannot run on the handheld. The bridge speaks only the generic connector protocol, which
OoTClient does not use. Its game logic lives in that Lua script, not in
the client, so the bridge would have to run the script itself (in an embedded Lua interpreter, with its BizHawk
calls turned into RetroArch memory commands) or a Python port of it. On hold since 2 Dec 2026; the reasoning is
in DEVELOPMENT.md ("Core games on a handheld").

**Kirby's Dream Land 3 and Yoshi's Island (SNES).** Both guides rule out RetroArch, which is how Droidipelago
plays every other SNES game. They go to snes9x-nwa instead
([Skarsnik/snes9x-emunwa](https://github.com/Skarsnik/snes9x-emunwa), tag `1.63-sa1`), which Droidipelago
builds from source for the payload because only Windows builds are published; SNI reaches it over its emulator
network protocol. On the AYN Thor (2 Dec 2026) both joined a real room that way at 60 fps, Yoshi's Island's
Super FX levels included, with the controller, save states and sleep/resume working. Not yet checked: an item
sent or received. Details in DEVELOPMENT.md ("SNES"). The Yoshi's Island world checks for the US 1.0 ROM; Rev 1 is refused.

**Final Fantasy.** Not patched locally: the ROM is made on finalfantasyrandomizer.com. The player brings the
ready ROM and a game file (`SLOT=`, `SERVER=`, `ROM=`), which the launcher already supports.

**Final Fantasy Mystic Quest.** For now the player makes the ROM on ap.ffmqrando.net, as the guide says, and
brings the `.sfc` with a game file. Making it on the handheld was looked at (1 Dec 2026) and set aside as too
large and risky for now; the findings, for a later look: the `.apmq` file is not a patch. It is a zip of
YAML files (item placement, starting items, setup, rooms, external placement) that the FFMQ Randomizer reads
to run its whole randomizer with Archipelago's placements and write the ROM. The website
(ap.ffmqrando.net) is that randomizer compiled to WebAssembly. Its source is
[wildham0/FFMQRando](https://github.com/wildham0/FFMQRando) (MIT, C#, default branch `dev`):

- `FFMQRLib/` (`FFMQLib.csproj`, `net9.0`, YamlDotNet; data files are embedded resources) holds everything,
  including `Archipelago.cs` (`ApConfigs`, `ProcessYaml()`).
- The web page's steps (`FFMQWebAsm/Pages/Archipelago.razor`, `Shared/GenerateButton.razor`) are short: read
  the five YAML entries from the `.apmq` zip into `ApConfigs`, `ProcessYaml()`, `flags.ReadApYaml(...)`,
  `rom.Load(<base ROM>)`, `rom.Randomize(seed, flags, preferences, apconfigs)`, save `<apmq name>.sfc`.
- It checks the apworld version inside the `.apmq` (`Version`; the current site expects 1.7 and refuses
  1.5/1.6), so the FFMQR build has to match the Archipelago version Droidipelago bundles.

Feasible route: a small command-line wrapper around `FFMQLib` doing those steps, published by the build as a
self-contained .NET 9 program. A `linux-x64` build runs under translation next to the rest of the payload; a
`linux-arm64` NativeAOT build could run natively from `Droidipelago.sh`. Either way it lives inside the payload (no ELF
files outside it). The bundled Mono 6.8 cannot run .NET 9 code. `patch_any.py` would call it for `.apmq`, then
the game starts on the SNI route. Unknowns: size (a trimmed self-contained .NET program is tens of MB), whether
the library uses anything trimming or NativeAOT breaks (reflection over embedded resources, YamlDotNet), and
whether the output matches the website byte for byte for the same `.apmq` and ROM (compare one before
relying on it). `LICENSES.txt` gains FFMQR (MIT), YamlDotNet (MIT) and the .NET runtime (MIT).

**SMZ3.** archipelago.gg's games list describes the Python port of the SMZ3 randomizer (`worlds/smz3/TotalSMZ3`).
That port only runs when the multiworld is generated and the patch is built; the game itself is the patched SNES
ROM, played through SNI (`SMZ3SNIClient`) like Super Metroid. Its patch needs two base ROMs: Super Metroid and Zelda 3 (Japan 1.0). Both go in `roms/`. Check that
`patch_any.py` finds both by checksum.

**Secret of Evermore.** Upstream, the client is a web page (evermizer.com/apclient) that talks to SNI over a
websocket, and the patch is applied in the browser too. Droidipelago instead applies the `.apsoe` itself and runs
the same client's console build, compiled for Linux in the download (2 Dec 2026; DEVELOPMENT.md, "Core games on a
handheld").

**The Wind Waker.** It needs Dolphin, a separate patcher (the TWW AP build of wwrando, which must match the
Archipelago version), and a client that reads Dolphin's memory through `dolphin-memory-engine`. Linux is
supported upstream (Flatpak Dolphin), so the client side should work under translation. Dolphin's speed under
translation is the real question. An Android-native Dolphin would be outside the Linux session, where the
client cannot read it.

**Super Mario 64 (sm64ex).** The game is compiled from source with the player's ROM as input, so the result
contains Nintendo's assets and cannot ship in the download. It would have to be built on the player's
handheld. That means a compiler toolchain in the runtime, or a native ARM build step in `Droidipelago.sh`. Linux
builds are documented (Flatpak launcher or `make`).

**Mega Man 2 and 3.** Instead of a ROM, the patcher accepts `Proteus.exe` from Mega Man Legacy Collection
(Steam). Mega Man 3 needs BizHawk's NesHawk core; QuickNes glitches.

**MegaMan Battle Network 3.** The guide explains how to extract the Blue ROM from Mega Man Battle Network
Legacy Collection Vol. 1 (Steam).

**Undertale.** It leaves the core list after 0.6.8 (see [Newer Archipelago releases](#newer-archipelago-releases)).
Treat it as a community world once Droidipelago moves past 0.6.8.
