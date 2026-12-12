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

`kind:` picks a pattern, and the code for the pattern does the work. Fields fill in what differs. There are six kinds:
`bundled`, `linux-download`, `steam-linux`, `steam-windows`, `steam-starts` and `archipelago`.

Two clients are code with a name (`client: undertale`, `client: wargroove`): they replace parts of Archipelago's client
in memory, which no set of fields could describe. Any other game uses the text client, or a client component of its world.

A new field is worth adding when a second game needs it. Until then a game that does not fit is a reason to extend a
pattern in code, not to add a way around it.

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
| A Windows program with Steam's copy protection, in a `steam-windows` recipe | a `.bind` section in the program |
| Anti-cheat | Easy Anti-Cheat or BattlEye files in the game's folder |
| A Linux program for ARM, or a Windows one in a Linux recipe | the program's header |
| A Linux program built for a newer C library than the device's | the version names in the program |
| Mods that exist only in the Steam Workshop; games that need an account at the publisher; heavy 3D games | not found by the checker: the guide lists them |

## State

| Part | State |
|---|---|
| Reader and checker (`recipe.py`), carrying a recipe out (`pcgame.py`), the launcher, all eleven games | Built, and tested on PC: `tools/test-recipes.py` and all no-ROM cases |
| Old launcher against new on made-up files, for every game: commands, environment, libraries, settings files, modded copies | The same, apart from how the APQuest client is called and who may run Hollow Knight's program file (now marked as a program) |
| A game that is not built in | A made-up one, in the no-ROM tests: from a player's recipe to joining a room. A real one, ChecksFinder 2.0.9, by hand on PC (Debian 11 chroot): downloaded by its recipe, checked with `CHECK=1`, started, joined a local room and got an item. Its room has to be typed in, because it keeps it in a binary file |
| On a handheld (AYN Thor, DroidDeck 0.8.0, Proton 11-14.6, 12 Dec 2026, a private room) | **Work:** Meritous, APQuest, Hollow Knight, Stardew Valley, Undertale and Wargroove started from their recipes and joined. Items arrived in Meritous, Hollow Knight, Stardew Valley and Undertale. APQuest sent a check, which reached Hollow Knight. Wargroove's client joined; its campaign was not played. **Asking and messages:** a player's recipe asks first and again after a change, `CHECK=1` says yes or no, and a misspelt field and an unknown game give full-screen messages. **Partly:** ChecksFinder, see its example. **Not tested:** DOOM, DOOM II, Heretic, VVVVVV and Aquaria from recipes |
| Undertale ended 3 seconds after its start on DroidDeck 0.8.0, before recipes too | Fixed: `setsid` forks there and returns at once, which looked like the end of the game. The game's own session now reports its end (`Droidipelago.sh`) |
| ROM, disc and patch routing | Still `case` branches, with `game_routes.py` checked against them. See REFACTOR-PLAN.md |
