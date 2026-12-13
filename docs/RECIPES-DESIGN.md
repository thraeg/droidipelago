# Game recipes: design

A recipe is a text file that tells Droidipelago how to start one PC game. `docs/RECIPES.md` is the guide for writing
one; this is why it looks the way it does. The reader and checker is `build/files/recipe.py`, what carries a recipe
out is `build/files/pcgame.py`.

## Decisions

Made by the maintainer on 11 December 2026:

1. **YAML, with every value read as plain text.**
2. **A player's recipes go in `Droidipelago/recipes`, and win over a shipped recipe for the same game.** Someone can fix a
   game without waiting for a release; an old recipe left there also hides a newer shipped one.
3. **A player's recipe may download a program and run it**, if the download has an https address and a checksum and the
   player said yes. Allowing only files the player copied in would rule out most mods.

## Format

| | For | Against |
|---|---|---|
| **YAML** | Apworld authors write YAML for Archipelago every day; comments; lists and nested blocks read well; PyYAML is already in the runtime | Indentation matters; values change type (`no`, `1.10`); anchors and tags |
| TOML | No indentation, reader in Python 3.12 | Lists of mods and steps become repeated `[[mods]]` headers; unfamiliar to players |
| JSON | Reader everywhere | No comments, and one missing comma gives an error nobody understands |
| `KEY=value`, as in `settings.conf` | Already used, bash can read it | No lists or blocks: a mod is four values that belong together |

YAML's weak points are closed by the reader: each value is kept as the text in the file (so `version: 1.10` stays
1.10 and `no` is a word), anchors, aliases and tags are refused, a name given twice is an error, and the file size
is limited. Each error has its line number and is written for someone who has not heard of YAML.

Only the runtime's Python reads recipes. Bash gets finished answers as NUL-separated pairs and never parses,
sources or `eval`s anything from a recipe. The native ARM Python and the companion do not need them.

**Versions.** The first line is `recipe: 1`. A field added later does not raise the number (an older Droidipelago says
it does not know the field); changing what a field means does. A higher number than the reader knows gives
"this recipe needs a newer Droidipelago".

## Places

| | |
|---|---|
| `runtime/recipes/` | The shipped ones, in the launcher layer. Source: `build/files/recipes/`. |
| `Droidipelago/recipes/` | The player's own. No update touches it. |
| `Droidipelago/recipes/README.txt`, `Droidipelago/recipes/examples/` | How to use a recipe on the handheld, and one commented example for each kind a player can write. Source: `build/files/recipe-examples/`. A folder inside `recipes` is not searched. |

`GAME=mygame` in a game file finds `recipes/mygame.yaml`. The order: a player's file name, a shipped file name, then the
`also:` names in the same order. The launcher's log says which file was used.

## What is data and what is code

`kind:` picks a pattern, and the code for the pattern does the work. Fields fill in what differs. There are seven kinds:
`bundled`, `linux-download`, `windows-download`, `steam-linux`, `steam-windows`, `steam-starts` and `archipelago`.

Two clients are code with a name (`client: undertale`, `client: wargroove`): they replace parts of Archipelago's client
in memory, which no set of fields could describe. Any other game uses the text client, or a client component of its world.

A new field is worth adding when a second game needs it. Until then a game that does not fit is a reason to extend a
pattern in code, not to add a way around it.

## Builds, versions and where the game comes from

Asked for by the maintainer on 12 December 2026, after someone new to the project had written six recipes:

- **The author states the build and the version, not the player.** The build is the kind. The version is `game_version`, with a way to
  see it in a file. A wrong one is named on screen, with how to get the right one. Where Steam can supply it (a build or a
  beta), Droidipelago offers to switch Steam, for Windows builds as well as Linux ones.
- **A version that cannot be read is said, not refused.** Only a version that is there and differs stops the start: a file without
  a version number says nothing about the game.
- **The world's version is said, not enforced.** Mods go with a version of the Archipelago world, but what counts is the world the room was
  made with, which nothing on the handheld shows before the game joins.
- **One recipe for Steam and for other shops** (`own_copy`), so mods and settings are not written twice. The copy in `roms` comes
  first, because someone put it there on purpose. It gets the Wine prefix with the game's Steam number, so that saves and Proton's
  fixes for the game are the same.
- **`windows-download`** came out of that: without Steam, a Windows game is a folder or an archive and a prefix. Its prefix number is
  made from the recipe's name, above 2^31, as Steam numbers games that are added to it by hand.
- **`needs_steam` is a property of Steam's copy**, not a kind. Steam has to start such a game itself, so `steam_wrap.sh`, the launch
  option Wargroove already used, swaps the program in Steam's command for the one in Droidipelago's copy. If it finds nothing to swap, it
  shows a message: starting the unmodded game without a word would be worse.

- **`separate_saves`** came with the first community recipes that ship: One Step From Eden's mod unlocks everything in the save
  it meets, and Caves of Qud's mod sits in the settings folder, where a link would make the game started from Steam modded too.
  A Wine prefix of the copy's own (numbered as for `windows-download`) solves both without any game-specific code. Its costs
  are said in the guide: an empty save, no Steam Cloud, about 1 GB. It cannot go with `needs_steam`, because Steam picks the
  prefix of a game it starts. For a Linux version it would need a home folder of its own, which is not built.

Room is left for, and not built: mod loaders that replace a Windows file (a `native_dlls` list for Proton; never free environment
variables), a patch that is a download of its own (`patches: with:` naming a mod), changing one value in an INI file
(`update_ini`), `needs_steam` for Linux builds, and taking links out of a game's settings folder when it ends.

## A recipe is not trusted

Someone may send a player a recipe. So:

- **No commands.** No field holds shell, Python or a regular expression. Programs are started with a list of arguments,
  never through a shell, so a slot name like `$(reboot)` is just a name. The recipe's own file name, which becomes part of
  Steam's launch option for a `steam-starts` game, is reduced to letters, digits, `-` and `_`.
- **Writing is fenced.** Steps under `files:` write only to the game's own folder, Droidipelago's copy of the game, its
  Windows user folder, Unity's settings folder, or a dot folder of the game's own in the home folder (not `.ssh`,
  `.config`, `.steam` and others). Paths with `..`, a drive letter or a leading `/` are refused. Before writing,
  a linked folder in the copy becomes a real one, so nothing is written through a link into Steam's install.
- **Downloads** need `https` and a sha256. A file that does not match is deleted, not used. Archives are unpacked without
  entries that would leave their folder.
- **Environment**: variables that choose which code runs (`LD_*`, `PATH`, `PYTHON*`, `HOME`, ...) are refused.
- **Asking first.** A player's own recipe shows a full-screen question before its first run that lists what it downloads,
  changes and starts. The answer is remembered for exactly that file, by checksum, in internal storage; any
  edit asks again. Shipped recipes do not ask.

What this does **not** do: once the player says yes, the game or mod is a program like any other, with the access
DroidDeck's Linux has. The question says so in those words. The checks stop a recipe from doing something other than
what it says; they cannot judge a program it names.

## Finding out whether a game will work

1. **On a PC**, `python recipe.py check my-game.yaml`: is it written correctly, what would it do; with
   `--game-folder`, does the installed game fit; with `--download`, do the mods match.
2. **On the handheld**, `CHECK=1` in the game file: everything up to the start (the game is found, mods downloaded,
   the copy built; settings files are not written), then a full-screen result instead of the game. The same text goes to
   `Droidipelago/logs/<game file>/recipe-check.txt`, without the room, slot, password or paths, so that it can be posted.
3. **Starting it.** Only this proves that a game runs.

What cannot work, and how it is told apart:

| | Found by |
|---|---|
| A Windows program with Steam's copy protection, in a recipe without `needs_steam` | a `.bind` section in the program |
| The Linux build where the Windows one is needed, or the reverse | the programs in the game's folder |
| Another version of the game | `game_version`, and the patches' `original_sha256` |
| Anti-cheat | Easy Anti-Cheat or BattlEye files in the game's folder |
| A Linux program for ARM, or a Windows one in a Linux recipe | the program's header |
| A Linux program built for a newer C library than the device's | the version names in the program |
| Mods that exist only in the Steam Workshop; games that need an account at the publisher; heavy 3D games | not found by the checker: the guide lists them |

## State

| Part | State |
|---|---|
| Reader and checker (`recipe.py`), carrying a recipe out (`pcgame.py`), the launcher, all fourteen shipped recipes | Built, and tested on PC: `tools/test-recipes.py` and all no-ROM cases |
| Old launcher against new on made-up files, for every game: commands, environment, libraries, settings files, modded copies | The same, apart from how the APQuest client is called and who may run Hollow Knight's program file (now marked as a program) |
| A game that is not built in | A made-up one, in the no-ROM tests: from a player's recipe to joining a room. A real one, ChecksFinder 2.0.9, by hand on PC (Debian 11 chroot): downloaded by its recipe, checked with `CHECK=1`, started, joined a local room and got an item. Its room has to be typed in, because it keeps it in a binary file |
| On a handheld (AYN Thor, DroidDeck 0.8.0, Proton 11-14.6, 12 Dec 2026, a private room) | **Work:** Meritous, APQuest, Hollow Knight, Stardew Valley, Undertale and Wargroove started from their recipes and joined. Items arrived in Meritous, Hollow Knight, Stardew Valley and Undertale. APQuest sent a check, which reached Hollow Knight. Wargroove's client joined; its campaign was not played. **Asking and messages:** a player's recipe asks first and again after a change, `CHECK=1` says yes or no, and a misspelt field and an unknown game give full-screen messages. **Partly:** ChecksFinder, see its example. **Not tested:** DOOM, DOOM II, Heretic, VVVVVV and Aquaria from recipes |
| Builds, versions, `own_copy`, `windows-download`, `needs_steam`, `unpack: no`, patches from an added `.apworld` (12 Dec 2026) | Built, and tested on PC with made-up games and stand-ins for Steam and Proton (`tools/test-recipes.py`, and the no-ROM case `recipe-windows-game`). On the AYN Thor (12 Dec 2026, FEX r24, build `d7b19312`, a room on a PC), each with a player's recipe: **`needs_steam`** with Gravity Circuit (Steam started the modded copy, the mod joined the room); **`own_copy`** with Undertale's files copied into `roms/Undertale` (the copy was built from them, patched, started and joined, and an item reached the game); **`windows-download`** with ChecksFinder's Windows build (downloaded, checked, own Windows user folder, joined). Undertale and Wargroove from their shipped recipes after the `steam_wrap.sh` rewrite: both joined, an item reached Undertale. Not tested on a handheld: build switching, `unpack: no`, patches from an added `.apworld` |
| `openttd.yaml`, `onestepfromeden.yaml`, `cavesofqud.yaml` shipped (12 Dec 2026), from those recipes | The game and mod downloads and checksums checked on PC. Changed from the tried versions: `separate_saves` for the two Steam games, OpenTTD's `archipelago.cfg` changed in place. Those changes are tested on PC with made-up games only |
| Recipes written by someone new to the project, AYN Thor, 12 Dec 2026 | OpenTTD, One Step From Eden and Caves of Qud started, joined, got an item and sent a check. Gravity Circuit stopped while starting, most likely because it needs Steam. Gato Roboto and shapez were refused; both reasons (a patch in an added `.apworld`, a mod that is one file) are gone since, but neither was tried again |
| Undertale ended 3 seconds after its start on DroidDeck 0.8.0, before recipes too | Fixed: `setsid` forks there and returns at once, which looked like the end of the game. The game's own session now reports its end (`Droidipelago.sh`) |
| ROM, disc and patch routing | Still `case` branches, with `game_routes.py` checked against them. See REFACTOR-PLAN.md |
