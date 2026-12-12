# Game recipes: adding a PC game

Droidipelago is an unofficial fan project. It is not affiliated with or endorsed by Archipelago or DroidDeck. Most of
its code and documentation was written by an AI coding assistant, under the direction of a human who decided what to
build and tested it on real handhelds.

Droidipelago starts each PC game from a recipe: a text file that says which game it is, what it needs and how to start it.
This guide is for someone who wants to try a game Droidipelago does not know, such as the author of an `.apworld`. You
need a PC, a handheld with Droidipelago, and no knowledge of Droidipelago's scripts. ROM games do not use recipes.

**If someone gave you a recipe and you only want to play**, read `Droidipelago/recipes/README.txt` instead.

Why recipes are the way they are: [RECIPES-DESIGN.md](RECIPES-DESIGN.md).

## 1. Can this game work?

| Your game | Use |
|---|---|
| A free Linux program (64-bit Intel/AMD, "x86-64") you can download, with Archipelago built in | `linux-download` |
| A Steam game with a Linux version, and mods that come as zip files | `steam-linux` |
| A Steam game with only a Windows version that starts when Steam is closed | `steam-windows` |
| A button in Archipelago's launcher that opens the game itself | `archipelago` |

These cannot work with a recipe today:

- Games with **anti-cheat**.
- Windows games with **Steam's copy protection**: they start only from Steam itself. Each needs a client
  written into Droidipelago, as Wargroove has (`steam-starts`).
- **Mod loaders that replace a Windows file**, such as BepInEx with its `winhttp.dll` in a Windows game. (Loaders
  that come with a program or script of their own to start, in a Linux game, can work.)
- Mods that exist only in the **Steam Workshop**, or that need an installer to be clicked through.
- A separate Windows tool that **reads the game's memory**.
- Linux programs for **ARM**. Programs built for a much newer Linux than DroidDeck's stop with a message about `GLIBC`.
- Games from stores other than Steam, unless the player can copy in one archive (`needs:`).
- Games that open a **second window** for the connection. A handheld shows one window at a time, and the player may have
  no way back to the game.
- Heavy 3D games may start and still be too slow. Nothing but trying tells you that.

## 2. Write the recipe

Copy the example for your kind from [`build/files/recipe-examples`](../build/files/recipe-examples) (they are also in
`Droidipelago/recipes/examples`), and name it after the game: `mygame.yaml` is started with `GAME=mygame`. Only
letters (a to z), digits, `-` and `_` count; capitals, spaces and other signs do not matter.

The examples explain each line. The [list of fields](#all-fields) is below. Three things trip people up:

- Lines that belong together start with the same number of **spaces**, never tabs.
- A value with `{`, `#` or `: ` in it needs **quotes**: `"{slot}"`.
- A value is the text you wrote. `version: 1.10` stays 1.10.

**Downloads need a checksum**, so that every player gets the file you tested. Link to a fixed version, never to "latest":

```
python recipe.py sha256 https://github.com/someone/mygame/releases/download/v1.0/mygame-linux.zip
```

Link only to files their makers offer for download. A recipe holds no game data, and neither do a commit or a message
about one: the player brings what they bought (`needs:`, or their Steam copy).

## 3. Check it on your PC

You need Python 3.8 or newer, `python -m pip install pyyaml`, and
[`build/files/recipe.py`](../build/files/recipe.py) (that one file is enough).

```
python recipe.py check mygame.yaml
```

This prints each mistake with its line number, or what the recipe would do. Two more looks, if you can:

- `--game-folder "C:\...\steamapps\common\My Game"` looks at an installed copy: is the program there, is it the right
  kind, does it have copy protection or anti-cheat.
- `--download` fetches the downloads and compares their checksums.

## 4. Trying it

1. Put `mygame.yaml` in `Droidipelago/recipes` on the handheld. For a Steam game, install it in DroidDeck's Steam first.
2. Put a text file in `Droidipelago/patches`, for example `My Game.txt`:

   ```
   GAME=mygame
   SLOT=YourName
   SERVER=archipelago.gg:12345
   CHECK=1
   ```
3. Start Droidipelago. It shows what the recipe does and asks whether to use it. It asks again whenever the file changes.
4. With `CHECK=1`, everything is made ready except the game's settings files, and the game is not started. The screen
   says **Ready to try**, or what is wrong. The same text is in `Droidipelago/logs/My Game/recipe-check.txt`, without your
   slot, room, password or folders, so you can post it.
5. Take the `CHECK=1` line out and start again. If the game stops, look in `Droidipelago/logs/My Game/`:

| File | What is in it |
|---|---|
| `launcher.log` | What Droidipelago did, in order |
| `pcgame.log` | What was done with the recipe: the copy, the mods, the files written |
| `game.log` | What the game itself printed |
| `client.log` | Archipelago's text client beside the game |

Unlike `recipe-check.txt`, these can have your slot and room in them. Read them before posting.

"Ready to try" says that the pieces fit. Only starting the game shows that it runs: check that it opens, that the pad works,
that it joins the room, and that an item arrives.

| What you see | Try |
|---|---|
| A C#/Unity game crashes or hangs while its mods load | `strict_memory: yes`, then also `one_core: yes` (both under `start:`) |
| `game.log` has `GLIBC_2.xx not found` | An older build of the game. The recipe cannot change this |
| `game.log` has `cannot open shared object file` | A library DroidDeck lacks. Some downloads have a build that brings its own |
| The game starts without the room filled in | Type it in once, find the file where the game saved it, and fill that in under `files:` |
| The same, but that file is not text | A recipe cannot write it. Tell players to type the room in once, as `checksfinder.yaml` does |
| "closed again right after it started" | The game may insist on being started by Steam. A recipe cannot change that |
| A zip's files end up one folder too high or too deep | `into:` and `keep_top_folder:` |

## 5. Share it

Give players the `.yaml` file, with a note on which handheld you tried it and what you saw. If it works well, open a pull
request that adds it to `build/files/recipes/`. Shipped recipes do not ask the player for permission, so each is
read, and tried on a handheld, first. Say which of the two you did.

## All fields

### Every recipe

| Field | |
|---|---|
| `recipe: 1` | The first line. The number is the version of this format |
| `name` | The game's name as players see it |
| `kind` | One of the kinds above |
| `also` | Other `GAME=` names, in a list: `also: [mg]`. Small letters and digits |
| `archipelago_game`, `about` | For people reading the file. Not used |
| `memory_mb` | Free memory the game needs, if more than 1000. Players are warned when there is less |

### Where the game comes from

**`download:`** (`linux-download`): `url` (https), `sha256`, and `version` for people. `.zip`, `.tar.gz`, `.tar.xz` or `.tar.bz2`.
If everything is in one folder in the archive, that folder is left out.

**`needs:`** (`linux-download`, instead of `download`): an archive the player puts in `Droidipelago/roms`. `file` is its
name, in any case; a `ROM=` line in the game file names another. `also_look_in` names a folder in `roms` to look in first.
`message` is what the player reads when it is missing; `{wanted}` in it is the file's name.

**`program`** (`linux-download`): the program in the archive, such as `bin/mygame.x86_64`.

**`steam:`** (Steam kinds):

| | |
|---|---|
| `app_id` | The number in the game's address in the Steam store |
| `program` | What to start, in the game's folder. It may come from a mod, as SMAPI does |
| `folder` | Its folder in `steamapps/common`. Needed for Droidipelago to offer to install it |
| `branch`, `branch_name` | The Steam beta the mods need, and how Steam's list shows it (`steam-linux`) |
| `or_unity`, `unity_data` | Instead of the beta, accept a game whose Unity version starts with this, read from this folder |
| `must_have` | Files that show it is the right version. Useful to tell a Windows install from a Linux one |
| `version` | The version, for the message when it is the wrong one |

### Droidipelago's copy of the game

All three kinds with a copy. The copy is built once, and again when the recipe or the game changes. Steam's own folder is
never changed.

| | |
|---|---|
| `mods` | A list, unpacked in order. Each has `name`, `url`, `sha256`, and can have `version`, `into` (a folder in the game), `keep_top_folder: yes` (keep the single folder a zip has) and `archive_inside` (the mod is a zip inside the download: the end of its path) |
| `copy_whole` | Files and folders that mods change in place. Everything else is linked to Steam's copy |
| `copy_files` | Copies inside the game's folder, each with `from` and `to` |
| `remove` | Files to leave out, such as `steam_api.dll` |
| `patches` | A `.bsdiff` patch in an Archipelago world: `file`, `with` (`world/data/patch.bsdiff`), `original_sha256` |
| `keep_files` | Files kept from the old copy when it is built again. `*` stands for any name |

### `files:` settings to write before each start

Each step is one of:

| Step | Besides |
|---|---|
| `update_json: <file>` | `set:` the values to change; everything else in the file stays. `set_if_missing:` values only for a new file |
| `write_json: <file>` | `set:` the whole contents |
| `write: <file>` | `text:`, or `start_from:` a file to copy. `replace:` a list of `find` and `with`; `*` in `find` is the part that differs |
| `link: <file>` | `to:` what it points at |
| `link_everything_in: <folder>` | `into: "{own}"`, and `except:` names to leave out |

`when: missing` on a writing step writes only when the file is not there. In JSON, a value without quotes that looks like a
number, `true` or `false` becomes one, and so does `"{port}"`. An empty password becomes `null`.

A file's place starts with one of these, and nothing can be written anywhere else:

| | |
|---|---|
| `{copy}` | Droidipelago's copy of the game |
| `{own}` | A folder for this game file only. Good for settings and saves |
| `{home}/.name/` | A folder of the game's own in the home folder |
| `{unity_settings}` | `~/.config/unity3d`, where Unity games keep settings on Linux |
| `{windows_user}` | `C:\users\steamuser` (`steam-windows`) |

### `start:`

| | |
|---|---|
| `arguments` | A list, one argument per line. No shell: `$`, `*`, `~` and quotes have no meaning |
| `password_arguments` | Added only when the room has a password |
| `environment` | Variables for the game. Those that choose which code runs (`LD_PRELOAD`, `PATH` and others) are refused |
| `component` | `archipelago` only: the name on the button in Archipelago's launcher |
| `folder` | Another name for the `{own}` folder, which is `game` otherwise |
| `wait_for_room` | `no` starts the game at once instead of when the room has answered |
| `one_core`, `strict_memory` | `yes` for games that crash or hang without them. They cost speed |

`steam-windows` has only `folder` and `wait_for_room`: Proton starts the program without arguments. `archipelago` has the first four.

### `client:`

Without this line, Archipelago's text client runs beside the game and shows the room's messages. If the game does not talk
to the room itself, name the client its world adds to Archipelago's launcher. The player puts the `.apworld` in
`Droidipelago/apworlds`.

```yaml
client:
  component: My Game Client
```

### Values

In `files:`, `start:` and settings: `{slot}`, `{address}` (`archipelago.gg:12345`), `{address_as_given}` (with `wss://` if the
player wrote it), `{host}`, `{host_as_given}`, `{port}`, `{password}`, `{screen_width}`, `{screen_height}`. For a real brace,
write `{{slot}}`.

## Games to learn from

[`checksfinder.yaml`](../build/files/recipe-examples/checksfinder.yaml) is a complete recipe for a real free game, in ten lines.
It works on a PC. On an AYN Thor it starts and joins the room, but its second window then covers the game.

The games Droidipelago ships are recipes too, in [`build/files/recipes`](../build/files/recipes): `hollowknight.yaml` and
`stardew.yaml` (`steam-linux`), `undertale.yaml` (`steam-windows`), `apquest.yaml` (`archipelago`). They use two things
yours cannot: `kind: bundled`, for programs inside Droidipelago, and `pinned:` mods, whose checksums are in
`community/steam_mods.lock`.
