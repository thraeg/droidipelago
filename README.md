# Droidipelago

**Play [Archipelago](https://archipelago.gg) multiworld games on an Android handheld.**

Droidipelago is an unofficial fan project. It is not affiliated with, or endorsed by, the Archipelago project or DroidDeck.

Most of its code and documentation was written by an AI coding assistant, under the direction of a human who
decided what to build and tested it on real handhelds.

Archipelago shuffles the items of several players' games across all of them. For emulated games that takes an
emulator and an Archipelago client running side by side, and those exist for PCs, not for Android.
[DroidDeck](https://github.com/Droid-Deck/DroidDeck) can run PC (Linux) programs on a handheld, so Droidipelago
packs the emulators and the client into one folder with a launcher that reads your patch file, finds your ROM,
builds the randomized game, starts the right emulator and client, and connects them to your room.

You bring your own ROM and the patch file from your room. No games, ROMs or BIOS files are included.

## What works

| | Systems |
|---|---|
| Played on a handheld | Game Boy, Game Boy Color, Game Boy Advance, NES, SNES, Nintendo 64, PlayStation, Atari 2600, Master System |
| Should work, not yet tried | Game Gear |
| Experimental | Genesis / Mega Drive, Nintendo DS; PlayStation 2 (Ratchet & Clank 2, played in the ARMSX2 app), GameCube (Metroid Prime and Paper Mario: The Thousand-Year Door, played in the Dolphin app) and Nintendo 3DS (A Link Between Worlds, played in the Azahar app): see the player guide |

Each of the 26 games listed in [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md) has been patched, started
and connected to a real room on an AYN Thor, and was sent an item there. Other games on the same systems
usually work the same way.

Some PC games work with Droidipelago too: Meritous, APQuest, DOOM, DOOM II, Heretic, VVVVVV and Aquaria. You add
your own copy of the game's data (none for Meritous and APQuest) and a small text file instead of a patch file; the PC games
section of [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md) says what goes where, and `README.txt` in the
download has the details. Hollow Knight and Stardew Valley can be played from your own copy in DroidDeck's
Steam: Droidipelago adds the Archipelago mods to a copy of the game of its own. One Step From Eden, Caves of Qud
and OpenTTD (a free download) are new and have been tried only briefly.

Tested on an AYN Thor and an Odin 2 Portal, both on Android 13. These are early test builds: expect rough edges,
and please report what you find.

## What you need

- An Android handheld that runs DroidDeck, with about 1 GB of free storage.
- A place in an Archipelago multiworld: your game set up and the room hosted on
  [archipelago.gg](https://archipelago.gg) as usual. Each game's page under
  [archipelago.gg/games](https://archipelago.gg/games) has its options and setup guide.
- Your own ROM of the game, in the exact version its setup guide asks for.

## Setting up (about 20 minutes, mostly waiting)

1. **Install DroidDeck** on the handheld, open it, and let it finish its own setup.
2. **Sign in to Steam once.** In DroidDeck press Play, sign in to Steam, wait for its downloads to finish, then
   exit back to DroidDeck. This is how DroidDeck gets the part that runs PC programs; you do not need Steam
   again.
3. **Android 14 or newer only:** in Android's Settings > System > Developer options, turn on "Disable child
   process restrictions".
4. **Download `Droidipelago-core.zip`** from the [releases page](../../releases) and unzip it on the handheld. (There
   are two others, which play the same games: `Droidipelago-minimal.zip` is smaller and has no emulators, and
   `Droidipelago.zip` also has the PC games. Whatever yours leaves out is downloaded once, by itself, the first time
   you start a game that needs it.) The
   top of internal storage (next to Download and DCIM) is the easiest place to find again, but anywhere works,
   Download or an SD card included, as long as the `Droidipelago` folder stays together. Android's own Files
   app does this:
   1. Open Files, go to Download and tap the zip. It opens like a folder, with one folder,
      `Droidipelago`, inside.
   2. Press and hold that `Droidipelago` folder, then open the ⋮ menu (top right) and choose **Extract to…**.
   3. It offers Downloads first; pressing **Extract** there is fine. For the top of internal storage, first
      open the ☰ menu (top left) and choose your handheld's name (for example "AYN Thor").

   Files shows nothing when it is done; it takes under a minute. If you unzip on a computer instead, copy the
   whole `Droidipelago` folder across.
5. **Add your files:**

   | Folder | What goes in it |
   |---|---|
   | `Droidipelago/patches/` | The patch file from your room page ("Download Patch File" next to your name). Keep its name. For a PC game, its game file instead (see `README.txt`). |
   | `Droidipelago/roms/` | Your own ROM for that game. Any file name (a few games ask for a set one, and say so on screen); a zip is fine. For a PC game, its data file or folder. |
   | `Droidipelago/apworlds/` | Only for community games: that game's `.apworld` file. |

6. **Add the launcher to DroidDeck:** on the Desktop tab press "+", keep "Script" selected, press "Choose file",
   open the `Droidipelago` folder, pick `Droidipelago.sh` and press "Add".

## Playing

Open the Droidipelago tile on DroidDeck's Desktop tab. The first start unpacks the download and takes a minute
or two on a black screen; after that a game starts in under a minute, full screen and already connected to your
room.

- **The newest patch file decides what starts**: the one put in the folder last, whatever date it carries. A
  short screen at the start says which game and which folder it is. To play another game or a new multiworld,
  drop its patch file into `patches` (and its ROM into `roms`). Nothing needs adding in DroidDeck again. To go back to an older one,
  choose it in the Droidipelago app (below) or name it with `GAME=` in `settings.conf`.
- **Click the right stick** for the menu (save and load states, quit, connection status) and **the left stick**
  to pause.
- **The room connection looks after itself.** If the handheld sleeps or the room was paused, it reconnects
  when you come back, and checks you made in the meantime are sent then.
- **If something is missing or damaged,** a full-screen message says what is wrong and what to add.

`README.txt` inside the download is the full guide: games that have no patch file, rooms with a password,
carrying over RetroArch settings, the second screen on two-screen handhelds, and where the logs are.

## Two-screen handhelds

On an AYN Thor or another handheld with a second screen, the **Droidipelago** app shows the
Archipelago client on the bottom screen while you play on the top one: items, hints, chat and the connection,
with buttons for the common commands and a box for typing hints and chat. Download `Droidipelago.apk`
from the [releases page](../../releases) on the handheld and install it, then open it on the bottom screen.
Chrome warns that the file "might be harmful", as it does for any app from outside the Play Store: press
"Download anyway". Opening the downloaded file then shows Android's own warning about unknown apps: press
"Continue", then "Install".
It waits for a game and connects by itself. During a game, close DroidDeck's own bottom-screen menu with its X
to see it. `README.txt` explains typing and the controller.

The first time you open it, the app asks for your Droidipelago folder (or downloads Droidipelago for you). It also
works with no game running, on any handheld: it chooses which game plays next, sets a game's room address and password, shows your room's tracker (items
received and hints), and changes the settings in `settings.conf`, so nothing needs editing by hand. Its ⊕ button
adds a game step by step: the patch file you downloaded (or your slot and room for a game with no patch file), the
room, the game's `.apworld` file if it needs one, its ROM (checked against the patch file and copied into `roms`),
its tracker and, if you like, a save from elsewhere. It can also download Droidipelago for you if you do not have the folder yet, and update it (and itself) when you ask it to check for
new versions.

If your game's setup guide recommends a PopTracker pack, put the pack's `.zip` in `Droidipelago/trackers`: the
app then gets a **Tracker** button showing PopTracker (included), already following your room and slot.

## If something goes wrong

Read `Droidipelago/logs/<game>/launcher.log` first, and include it if you
[open an issue](../../issues). Common causes are covered at the end of `README.txt`.

## Updating

Unzip the new download over your `Droidipelago` folder and let it replace the files already there (your ROMs,
patches, settings and saves stay); the tile uses them by itself. Each release has the three downloads above, any
of which works whichever one you had, and much smaller `Droidipelago-update-from-<version>.zip` files, one for each of the last few versions, each for players
who have exactly that version (yours is in
`Droidipelago/runtime/release.txt`, from the version after v0.3-test on). If the small one does not fit your
version, Droidipelago says so and changes nothing. After an update only the parts that changed are unpacked.
`UPDATE_CHECK=1` in `settings.conf` makes it say when a newer release is out (off by default; nothing about you is
sent). A tile added from `Play.sh` (versions
up to v0.2-test) needs adding again once: remove it from the Desktop tab, delete `Play.sh`, and add
`Droidipelago.sh` as in step 6. The same goes after moving the `Droidipelago` folder somewhere else.

## Licence and credits

Droidipelago's own scripts are under the [MIT licence](LICENSE). The download also passes on other projects'
work, each under its own licence: [Archipelago](https://github.com/ArchipelagoMW/Archipelago),
[BizHawk](https://github.com/TASEmulators/BizHawk), [RetroArch](https://github.com/libretro/RetroArch) and its
cores, [SNI](https://github.com/alttpo/sni), [PopTracker](https://github.com/black-sliver/PopTracker),
snes9x-nwa, the PC games' open-source ports, Python and Mono. `LICENSES.txt` in the download lists every part
and where its source is. Some of those parts may only be shared non-commercially, so the download is free and
must stay free.

## Working on it

[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) has the build steps, what has been tested and what the launcher
works around. [AGENTS.md](AGENTS.md) is the short orientation for contributors and coding agents.
