# Droidipelago

**Play [Archipelago](https://archipelago.gg) multiworld games on an Android handheld or other device.**

**Disclaimers**
> **Unofficial:** Droidipelago is an unofficial fan project. It is not affiliated with, or endorsed by, the
> Archipelago project, DroidDeck, or any of the other projects it uses. All credit to those original developers;
> don't blame them if something doesn't work.
>
> **AI Usage:** I am an experienced software engineer, albeit in a different domain, and I used AI assistance to
> get up to speed and produce working code much quicker than would be possible unaided. This is not vibe-coded; I
> used deliberate agentic development practices, breaking work into manageable and documented chunks, reviewing and
> modifying the output, redirecting poor choices, and following engineering best practices to produce a
> maintainable and understandable codebase.
>
> **Copyright:** No copyrighted games, ROMs, or BIOS files are included. Any copyrighted files you use must be your
> own legally acquired copies.
>
> **Community Content:** Material such as tracker packs associated with projects are automatically cataloged on a
> best-effort basis from community sources. These have not been vetted, and if you choose to use them it is at your
> own risk.

**New to Archipelago?**
> A *multiworld* is one shared game session: each player picks a game and its options (a settings file called a
> *YAML*), and Archipelago shuffles everyone's items together. The multiworld is played in a *room*, a page on
> [archipelago.gg](https://archipelago.gg) with an address such as `archipelago.gg:12345`. Your *slot* is your
> player name in that room. For most games, the room page has a **Download Patch File** link next to your name:
> that small file turns your own copy of the game into your randomized version. Whoever sets up the multiworld
> (often one person in your group) generates it and hosts the room. Archipelago's own [setup
> guides](https://archipelago.gg/games) explain each game's options. Droidipelago takes over from the point where a
> guide says to open the patch file on a PC.

Archipelago is PC-focused, expecting players to run the game or emulator alongside a client. Droidipelago is
designed to bring that experience to Android handhelds, automating as much of the fiddly setup bits as possible. It
primarily focuses on emulated retro console games, though a handful of PC games have also been tested.

Droidipelago contains a runtime bundle that runs inside [DroidDeck](https://github.com/Droid-Deck/DroidDeck). It
consists of bundled, preconfigured linux versions of existing clients and emulators alongside some small helper
scripts that read your patch file, find your ROM, builds the randomized game, starts the right emulator and client,
and connects them to your room. The **Droidipelago app** helps you download or update the runtime bundle and add
and configure your games. On a two-screen handheld, it also shows the room's messages, hints, and tracker on the
second screen while you play.


## What works

**Consoles emulated within DroidDeck**\
*Game Boy, Game Boy Color, Game Boy Advance, NES, SNES, Nintendo 64, PlayStation, Atari 2600, Master System,
Genesis / Mega Drive*\
Games on these systems generally work out of the box, as long as they don't have any unusual requirements. All core
games were confirmed to run, except for Ocarina of Time, whose client is incompatible. A sampling of community
games was also tested and confirmed to work.

**Consoles emulated in a standalone app on Android**\
*PlayStation 2, GameCube, Nintendo 3DS*\
Each tested with one sample game so far, and ArmSX2, Dolphin, or Azahar running in Android and communicating with
the Droidipelago runtime in DroidDeck. Configuration is more complex for these, so new games may or may not work
out of the box. Optionally, a recent nightly version of Android RetroArch can be used in place of the bundled one
for some older systems, improving performance and letting you keep the hotkeys, shaders, and so on that you've
already configured.

**PC games**\
DroidDeck can run many PC games inside the same container that is running the Droidipelago runtime bundle. The
challenge is getting them configured correctly with all files, mods, etc., as there is a wide variety of approaches
used to set them up on PC, with different operating systems, storefronts, mod managers, versions, and so on. Around
a dozen PC games so far have been confirmed to work, either built-in, with your own copies of the game files, or by
downloading them from your own Steam account. Beyond that, I've attempted to make an open system to allow users and
community developers to create their own 'recipe' yaml files that encode exactly what is needed to get a game
working in this environment.

See the PC games section of [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md) for details.

Tested on an AYN Thor and an Odin 2 Portal, both on Android 13. These are early test builds: expect rough edges,
and please report what you find.

## What you need

- An Android handheld capable of running DroidDeck, with about 1 GB of free storage. It should also work on phones
  and tablets, using an external controller or DroidDeck's onscreen controls. However, this has not been tested
  extensively.
- A place in an Archipelago multiworld: your game set up and the room hosted on
  [archipelago.gg](https://archipelago.gg) as usual. Each game's page under
  [archipelago.gg/games](https://archipelago.gg/games) has its options and setup guide.
- All required game files and/or ROMs, in the exact version its setup guide asks for.

## Setting up

1. **Install DroidDeck** on the handheld, open it, and let it finish its own setup.
2. **Sign in to Steam once.** In DroidDeck press Play, sign in to Steam, wait for its downloads to finish, then
   exit back to DroidDeck. This is how DroidDeck gets necessary components to run PC programs. You do not need
   Steam again, unless you play one of the Steam games.
3. **Android 14 or newer only:** in Android's Settings > System > Developer options, turn on "Disable child process
   restrictions".
4. **Install the Droidipelago app.** On the handheld, download `Droidipelago.apk` from the [releases
   page](../../releases) and open it. Chrome warns that the file "might be harmful", as it does for any app from
   outside the Play Store: press "Download anyway". Opening the downloaded file then shows Android's own warning
   about unknown apps: press "Continue", then "Install".
5. **Get Droidipelago.** Open the app and press **Download Droidipelago**. In Android's folder picker, open
   Internal storage (or your SD card), make a new folder named `Droidipelago` with the folder button at the top,
   open it, and press "Use this folder", then "Allow".
6. **Add the launcher to DroidDeck:** on the Desktop tab press "+", keep "Script" selected, press "Choose file",
   open the `Droidipelago` folder, pick `Droidipelago.sh` and press "Add". This creates the **Droidipelago tile**
   in DroidDeck. Every time you want to launch a game, you will run this within DroidDeck.
7. **Add your game:** in the app press ⊕ and choose the patch file you downloaded from your room page (or, for a
   game with no patch file, enter your slot name and the room address). The app then goes through the rest with
   you: the room, the game's `.apworld` file if it needs one, your ROM (checked against the patch file and copied
   into the folder), and the tracker.


## Playing

Open the Droidipelago tile on DroidDeck's Desktop tab (the ▶ button next to a game in the app's Games tab takes you
there). The first start unpacks the download and takes a minute or two on a black screen; after that a game starts
in under a minute, full screen and already connected to your room.

- **Click the right stick** for the menu (save and load states, quit, connection status) and **the left stick** to
  pause.
- **The room connection looks after itself.** If the handheld sleeps or the room was paused, it reconnects when you
  come back, and checks you made in the meantime are sent then.
- **If something is missing or damaged,** a full-screen message says what is wrong and what to add.

`README.txt` inside the download has more detail on this process and some advanced topics.

## The Droidipelago app

The app works on any handheld, with or without a game running:

- **Games** lists your games and which one plays next. The ✎ button shows everything a game needs and lets you
  change it, its room address and password included, and shows the items you have received and your hints from the
  room page (needs internet).
- **⊕** adds a game step by step, as in step 7 above.
- **Settings** changes the settings in `settings.conf`, so nothing needs editing by hand. It also downloads or
  removes emulators and PC games, and checks for new versions of Droidipelago and of the app.
- **Help** has the basics in short.

**On a two-screen handheld** (AYN Thor and the like), open the app on the bottom screen while you play on the top
one. By default, DroidDeck puts its own menu on the bottom screen -- you can close it by clicking the X, or disable
it in DroidDeck's menu. Its **Running** tab shows the Archipelago client: items, hints, chat and the connection,
with buttons for the common commands and a box for typing hints and chat. It waits for a game and connects by
itself. During a game, close DroidDeck's own bottom-screen menu with its X to see it. `README.txt` explains typing
and the controller.

If your game has a PopTracker pack (a map and item tracker), the Running tab also gets a **Tracker** button showing
PopTracker (included), already following your room and slot. The app downloads a known pack for you, or you can put
your own pack's `.zip` in `Droidipelago/trackers`.

## If something goes wrong

Read `Droidipelago/logs/<game>/launcher.log` first, and include it if you [open an issue](../../issues). Common
causes are covered at the end of `README.txt`.

## Updating

In the app, open Settings and press **Check for new versions**. It updates the app and your Droidipelago folder
(only the parts that changed are downloaded); your ROMs, patches, settings and saves stay.

## Licence and credits

Droidipelago's own scripts are under the [MIT licence](LICENSE). The download also passes on other projects' work,
each under its own licence: [Archipelago](https://github.com/ArchipelagoMW/Archipelago),
[BizHawk](https://github.com/TASEmulators/BizHawk), [RetroArch](https://github.com/libretro/RetroArch) and its
cores, [SNI](https://github.com/alttpo/sni), [PopTracker](https://github.com/black-sliver/PopTracker), snes9x-nwa,
the PC games' open-source ports, Python and Mono. `LICENSES.txt` in the download lists every part and where its
source is. Some of those parts may only be shared non-commercially, so the download is free and must stay free.

## Working on it

[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) has the build steps, what has been tested and what the launcher works
around. [AGENTS.md](AGENTS.md) is the short orientation for contributors and coding agents.
