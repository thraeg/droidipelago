# Game compatibility

Which Archipelago games have been played with Droidipelago on a handheld, and what each one needs.

**What "works" means here.** Each game below passed the same three checks on an AYN Thor (Android 13) with
Droidipelago and Archipelago 0.6.8, in multiworld rooms on archipelago.gg (2 Dec 2026, default game options):

1. Droidipelago made the game from the player's own ROM and the patch file from the room.
2. The game started and joined the room.
3. An item that another player's slot sent arrived.

"Seen in the game" means the item showed up on screen (a message, the menu, the HUD). "Client got it" means
Droidipelago's connection to the room received the item and passed it to the game, but nothing on screen showed
it during the test: some items show nothing, and some were only reachable after more play than the test did.
fps is the frame rate measured while the game ran.

Other games on the same systems usually work the same way, but have not been tried. Every Archipelago game,
tried or not, is listed with its status in [CATALOG.md](CATALOG.md).

## Core games: 26 of 27 work

These are the games that come with Archipelago itself (no `.apworld` file needed) and run on a system
Droidipelago supports.

| Game | System | Runs in | Item from another slot | fps | Notes |
|---|---|---|---|---|---|
| Castlevania: Circle of the Moon | GBA | BizHawk (mGBA) + BizHawk Client | seen in the game: MP Max Up | 59.7 |  |
| Pokemon Emerald | GBA | BizHawk (mGBA) + BizHawk Client | seen in the game: Rare Candy, in-game message | 59.6 |  |
| Mario & Luigi: Superstar Saga | GBA | BizHawk (mGBA) + BizHawk Client | seen in the game: Hoo Bean, in the items menu | 59.7 | received items show no popup |
| Yu-Gi-Oh! 2006 | GBA | BizHawk (mGBA) + BizHawk Client | client got it: 5000DP | 59.6 | a new game opens in the deck editor |
| MegaMan Battle Network 3 | GBA | BizHawk (mGBA) + MMBN3 Client | client got it: RegUP2 | 59.7 |  |
| Pokemon Red and Blue | Game Boy | BizHawk (Gambatte) + BizHawk Client | seen in the game: Silph Scope, in the bag | 59.7 |  |
| Super Mario Land 2 | Game Boy | BizHawk (Gambatte) + BizHawk Client | client got it: zone unlock | 59.8 | zone unlocks show nothing on screen |
| Link's Awakening DX | Game Boy Color | BizHawk (Gambatte) + Links Awakening DX client | client got it: Seashell | 59.7 |  |
| Mega Man 2 | NES | BizHawk (NesHawk) + BizHawk Client | seen in the game: Bubble Man on stage select | 57.8 |  |
| Final Fantasy | NES | BizHawk (NesHawk) + BizHawk Client | seen in the game: Slab, in the Item menu of a new game | 57.9 | make the ROM and your yaml on [finalfantasyrandomizer.com](https://finalfantasyrandomizer.com/), then play it with a game file (`SLOT=`, `ROM=`); the ROM carries your slot name |
| Mega Man 3 | NES | BizHawk (NesHawk) + BizHawk Client | seen in the game: Magnet Man Access Codes | 59.8 |  |
| The Legend of Zelda | NES | BizHawk (NesHawk) + Zelda 1 Client | seen in the game: Small Key, keys 0 to 1 | 57.8 | needs the PRG0 ROM |
| Adventure | Atari 2600 | BizHawk (Atari2600Hawk) + Adventure Client | seen in the game: Magnet, appeared in the castle | 59.9 | the room page offers no `.apadvn`: take yours from the room host's generated zip, and put `SERVER=` in the game's `.conf` (that file has no room address) |
| Super Metroid | SNES | RetroArch (bsnes-mercury) + SNI | seen in the game: Missile, in-game message | 59.9 |  |
| A Link to the Past | SNES | snes9x-nwa + SNI | seen in the game: Boss Heart Container, 3 to 4 hearts | 59.9 | needs the Japan 1.0 ROM; snes9x-nwa by default since workstream 14 (RetroArch 54.7 in the same scene) |
| SMZ3 | SNES | snes9x-nwa + SNI | seen in the game: 20 Rupees, in-game message (in RetroArch) | 57.8 | needs two ROMs in `roms/`: Super Metroid and A Link to the Past Japan 1.0; snes9x-nwa by default since workstream 14 (title screen 57.8 against 53.7 in RetroArch) |
| Super Mario World | SNES | RetroArch (bsnes-mercury) + SNI | seen in the game: Red Switch Palace | 59.9 |  |
| EarthBound | SNES | snes9x-nwa + SNI | seen in the game: Progressive Poo PSI (in RetroArch) | 57.8 | snes9x-nwa by default since workstream 14 (RetroArch 53.5 in the same scene) |
| Final Fantasy Mystic Quest | SNES | RetroArch (bsnes-mercury) + SNI | seen in the game: Cure book, in the Spell menu of a new game | 57.8 | make the ROM from your `.apmq` on [ap.ffmqrando.net](https://ap.ffmqrando.net/Archipelago), then play it with a game file; faster in snes9x-nwa (57.8 against 53.5 in the same demo): `SNES_EMULATOR=snes9x` in its `.conf` |
| Secret of Evermore | SNES | RetroArch (bsnes-mercury) + SNI + ap-soeclient | client got it: Call beads; no in-game message, ring menu not opened | 59.9 | needs the USA ROM |
| Lufia II Ancient Cave | SNES | snes9x-nwa + SNI | seen in the game: Agony helm, in the inventory (in RetroArch) | 60.0 | fps measured in a menu; snes9x-nwa by default since workstream 14 (RetroArch 49.2 in the same menu) |
| Kirby's Dream Land 3 | SNES | snes9x-nwa + SNI | client got it: Eject Ability | 60.0 | some items show nothing on screen |
| Yoshi's Island | SNES | snes9x-nwa + SNI | client got it: Ice Melon | 57.9 | needs the US 1.0 ROM (Rev 1 is refused) |
| Castlevania 64 | N64 | RetroArch (Mupen64Plus-Next) + bridge | seen in the game: Red jewel, jewels 0 to 5 | 60.0 |  |
| Gauntlet Legends | N64 | RetroArch (Mupen64Plus-Next) + Gauntlet Legends client | seen in the game: Key, 1 key on the HUD of a new game | 57.7 | sound crackles now and then; the unpatched game does too, and no setting that keeps up under x86 translation fixes it (workstream 14, `docs/CONSOLES-TUNING.md`) |
| Zillion | Master System | RetroArch (Genesis Plus GX) + Zillion Client | client got it: Bread | 60.0 |  |

"Runs in" is chosen by Droidipelago from the patch file; nothing needs setting. SNES games other than the two in
snes9x-nwa run in RetroArch, and SNI connects them to the room.

## PC games: 6 of 7 work

These are PC games whose Archipelago version is open source, so Droidipelago builds the game program itself
and ships it in the download. They are not emulated and have no patch file: the player makes a small text
file (a "game file") in `Droidipelago/patches` naming the game, their slot and the room, and adds their own
copy of the game's data where the table says. The game joins the room by itself. `README.txt` in the download
has each game's game file and buttons.

These were tested differently from the games above (3 and 4 Dec 2026): on PC, and on an AYN Thor with the room
hosted on the handheld itself rather than on archipelago.gg, with buttons pressed by a test tool rather than
by hand. "Item from the room" is an item sent with the room's own console, not from another player's slot.

| Game | Player adds, in `Droidipelago/roms` | Game file line | Item from the room (Thor) | fps (Thor) | Notes |
|---|---|---|---|---|---|
| Meritous | nothing (the game comes with Droidipelago) | `GAME=meritous` | seen in the game | 21 | plays without music (its music is not included) |
| DOOM (The Ultimate DOOM) | `DOOM.WAD` from your copy | `GAME=doom` | seen in the game: Shotgun | 35 | the four-episode DOOM.WAD |
| DOOM II | `DOOM2.WAD` from your copy | `GAME=doom2` | not tested | not tested | same program as DOOM; not run, no DOOM2.WAD at hand |
| Heretic | `HERETIC.WAD` from your copy | `GAME=heretic` | seen in the game: Ethereal Crossbow | 34.5 | |
| VVVVVV | `data.zip` from your copy (in `roms` or `roms/VVVVVV`) | `GAME=vvvvvv` | seen in the game: a trinket | 117.5 | |
| APQuest | nothing (it is part of Archipelago) | `GAME=apquest` | seen in the game: Shield, in the inventory | not measured | a small game inside Archipelago's own client; a chest opened with A was checked in the room; no button quits it (end it from DroidDeck) |
| Aquaria | the game's folders (`data`, `gfx`, `mus`, `sfx`, ...) in `roms/Aquaria` | `GAME=aquaria` | client got it: Fish Oil, in the game's log | 59.7 | copy folders only: a Linux program file in the Droidipelago folder makes DroidDeck copy the whole folder |

A game file looks like this (with `PASSWORD=` added if the room has one):

```
GAME=vvvvvv
SLOT=YourName
SERVER=archipelago.gg:12345
```

Not yet tested for any of them: the handheld's own buttons, a room on archipelago.gg, playing to a location
check, and coming back after the handheld sleeps. Faxanadu (Daxanadu) was built the same way but draws only a
black screen on the Thor, so it is not in the download. Celeste 64's Archipelago version does not build from
its published source, and Super Mario 64 (sm64ex) and Jak and Daxter (OpenGOAL) have not been tried. More on how these are built and tested is in
[PC-GAMES.md](PC-GAMES.md).

## Steam games: from the player's own copy

These run from the player's own Steam copy in DroidDeck, not from the download, and were not part of the
three-check sweep above:

- **Hollow Knight and Stardew Valley** (their Linux versions): Droidipelago adds the Archipelago mods to a copy
  of the game of its own, started from a game file (`GAME=hollowknight`, `GAME=stardew`). Tested on the AYN
  Thor ([PC-GAMES.md](PC-GAMES.md#hollow-knight-and-stardew-valley-from-steam-tested-on-the-ayn-thor)).
- **Undertale and Wargroove** (their Windows versions, under DroidDeck's Proton; experimental): tested on an
  Odin 2 Portal. Undertale started, joined the room and received an item; Wargroove was played by hand and four
  checks reached the room ([STEAM-WINDOWS.md](STEAM-WINDOWS.md)).
- **One Step From Eden and Caves of Qud** (their Windows versions, under DroidDeck's Proton; experimental), and
  **OpenTTD** (OpenTTD Archipelago, a free Linux download): recipes written by someone new to the project, using
  community mods that Droidipelago downloads from their projects. Each ran for a few minutes on an AYN Thor on
  12 Dec 2026, in a room on the handheld: it joined, an item arrived and a check was sent (in Caves of Qud
  after a debug command gave the character experience). Long play, sleep and archipelago.gg are untested.
  The shipped recipes (One Step From Eden and Caves of Qud with saves of their own, `separate_saves`; OpenTTD
  changing its `archipelago.cfg` instead of rewriting it) were tried again on the same Thor the same day, with a room
  hosted on a PC: each joined, received an item and sent a check, and Steam's own saves for the two Steam games were
  left alone. One Step From Eden needed `steam_appid.txt` in its copy, which Droidipelago now writes for
  `separate_saves`; one of its four starts crashed under FEX and the next was fine.

## Nintendo 3DS: in the Azahar app (experimental)

- **A Link Between Worlds** (community game, USA version): played on the AYN Thor in the stock Azahar app, with a
  local room, and in a room on archipelago.gg. It sent a check, items showed up in the game, and it ran at 59.8 fps.
  It ran for 40 minutes and rejoined after the handheld slept, once DroidDeck's play button was tapped.
  Not tried: long active play. Details are in
  [NATIVE-EMULATORS.md](NATIVE-EMULATORS.md#what-ships-for-3ds).

## Not working yet

| Game | System | Why |
|---|---|---|
| Ocarina of Time | N64 | on hold: its Archipelago connection is a script written for BizHawk's N64 emulator, which cannot run on these handhelds. The reasons and the ways it could be done are in [DEVELOPMENT.md](DEVELOPMENT.md#core-games-on-a-handheld). |
| The Wind Waker | GameCube | not tried yet: it can be started, in the Dolphin app, with its disc made on a computer (player guide, "GameCube"), but nobody has played it that way. |
| Metroid: Samus Returns | 3DS (community game) | its randomized game stops Azahar 2127.1 at the start ([NATIVE-EMULATORS.md](NATIVE-EMULATORS.md#3ds-the-clients-use-the-citraazahar-rpc-except-samus-returns)). |

## Community games

Games added with an `.apworld` file have not been swept like this. Those tried so far are noted in
[DEVELOPMENT.md](DEVELOPMENT.md#what-was-tested).

Ratchet & Clank 2 (PlayStation 2, APRac2) was played on the Odin 2 Portal on 7 Dec 2026, in the ARMSX2 app
with the client in Droidipelago: items both ways, 59.9 fps. It needs the US v1.01 disc as an `.iso`, PINE on
and RetroAchievements Hardcore mode off in ARMSX2 ([CONSOLES-TUNING.md](CONSOLES-TUNING.md), part 2). The
launcher's route (`launch-armsx2.sh`: disc patched on the device, client started from the patch file, PINE
connection while ARMSX2 is in front) was then run from a tile on the same handheld, also with `PS2_FOLDER` on the
SD card.
