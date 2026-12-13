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
| A Linux program (64-bit Intel/AMD, "x86-64") that is not on Steam: a download, or an archive the player copies in | `linux-download` |
| The same for a Windows program | `windows-download` (new, not yet tried on a handheld) |
| A Steam game, with mods made for its Windows version | `steam-windows` |
| A Steam game, with mods made for its Linux version | `steam-linux` |
| A button in Archipelago's launcher that opens the game itself | `archipelago` |

**Linux or Windows version?** A recipe is for one of them. Take the one the Archipelago setup guide or the mod's page describes.
DroidDeck's Steam installs the Windows version, also when a game has a Linux one, so when either would do, use `steam-windows`.
With `steam-linux`, Droidipelago offers to switch Steam to the Linux version (*Linux x86 (FEX)* under Properties, Compatibility).

**Does a Windows game need Steam to be running?** Find out on a PC: close Steam, then start the program from its folder. If it
opens Steam, closes again or names `steam_api64.dll` in an error, add [`needs_steam: yes`](#a-game-that-needs-steam).

These cannot work with a recipe today:

- Games with **anti-cheat**.
- **Mod loaders that replace a Windows file**, such as BepInEx with its `winhttp.dll` in a Windows game. (Loaders
  that come with a program or script of their own to start, in a Linux game, can work.)
- Mods that exist only in the **Steam Workshop**, or that need an installer to be clicked through.
- A separate Windows tool that **reads the game's memory**.
- Linux games that only run while Steam is running.
- Linux programs for **ARM**. Programs built for a newer Linux than DroidDeck's stop with a message about `GLIBC`. DroidDeck 0.8.0
  has GLIBC 2.41; `objdump -T mygame | grep -o 'GLIBC_2[.0-9]*' | sort -Vu | tail -1` on Linux prints what a program needs.
- Copies with another shop's copy protection.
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

It takes a file on your PC as well: `python recipe.py sha256 "C:\...\My Game\data.win"`.

Link only to files their makers offer for download. A recipe holds no game data, and neither do a commit or a message
about one: the player brings what they bought (`needs:`, or their Steam copy).

## 3. Check it on your PC

You need Python 3.8 or newer, `python -m pip install pyyaml`, and
[`build/files/recipe.py`](../build/files/recipe.py) (that one file is enough).

```
python recipe.py check mygame.yaml
```

This prints each mistake with its line number, or what the recipe would do. Two more looks, if you can:

- `--game-folder "C:\...\steamapps\common\My Game"` looks at an installed copy: is the program there, is it the Windows or
  Linux version and the game version the recipe asks for, does it have copy protection or anti-cheat. In Steam on a PC, right-click the
  game, Manage, *Browse local files* opens this folder. Without the game, a site such as SteamDB lists its files.
- `--download` fetches the downloads, compares their checksums and looks inside: is the program in it, and **where do the
  mod's files go**. Compare that with the mod's own instructions.

## 4. Trying it

1. Put `mygame.yaml` in `Droidipelago/recipes` on the handheld. For a Steam game, install it in DroidDeck's Steam first, **start
   it once from Steam** to its first screen, and close it and Steam. That fetches the player's saves before a mod meets them. A Windows
   game's first start takes about 1 GB for the Windows files Proton makes for each game.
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
   slot, room, password or folders, so you can post it. It also lists where each mod's files went.
5. Take the `CHECK=1` line out and start again. If the game stops, look in `Droidipelago/logs/My Game/`:

| File | What is in it |
|---|---|
| `launcher.log` | What Droidipelago did, in order |
| `pcgame.log` | What was done with the recipe: the copy, the mods, the files written |
| `game.log` | What the game itself printed |
| `client.log` | Archipelago's text client beside the game. That it is in the room does not mean that the game is |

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
| "closed again right after it started", or "stopped while starting (exit code ...)" with `steam_api64.dll`, `luasteam.dll` or `SteamAPI` in `game.log` | The game may need Steam: [`needs_steam: yes`](#a-game-that-needs-steam). Removing the `.dll` only helps the few games that can do without it |
| "needs the Linux version" or "needs the Windows version" | Steam has the other one. Droidipelago offers to switch it when the recipe has `folder:` under `steam:` |
| A zip's files end up one folder too high or too deep | `into:` and `keep_top_folder:` |

### Testing beside a Droidipelago you already use

A second `Droidipelago` folder alone is not enough: both use the same unpacked programs, and a newer test version replaces the
ones of the first. Start the test version from a script in an empty folder of its own, which gives it other data folders:

```bash
#!/bin/bash
export XDG_DATA_HOME=/root/ap-test
mkdir -p "$XDG_DATA_HOME"
cd /root/Storage/DroidipelagoTest && exec bash ./Droidipelago.sh
```

Change the last line to where your second folder is, and add this script in DroidDeck instead of the folder's own `Droidipelago.sh`. Two
things are still shared: the command `/usr/local/bin/ap`, which belongs to whichever was started last, and
`/root/.cache/Archipelago`. So are Steam, its games and the saves of Windows games.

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

**`download:`** (`linux-download`, `windows-download`): `url` (https), `sha256`, and `version` for people. `.zip`, `.tar.gz`, `.tar.xz` or `.tar.bz2`.
If everything is in one folder in the archive, that folder is left out.

**`needs:`** (the same two, instead of `download`): an archive the player puts in `Droidipelago/roms`. `file` is its
name, in any case; a `ROM=` line in the game file names another. A `windows-download` can have `folder` instead, and then `must_have`, a
list of files that must be in it. (A Linux game has to be an archive: DroidDeck does not start Droidipelago correctly with a loose Linux
program in its folder.) `also_look_in` names a folder in `roms` to look in first.
`message` is what the player reads when it is missing; `{wanted}` in it is the file's name.

**`program`** (the same two): the program in the archive or folder, such as `bin/mygame.x86_64` or `MyGame.exe`.

**`steam:`** (Steam kinds):

| | |
|---|---|
| `app_id` | The number in the game's address in the Steam store |
| `program` | What to start, in the game's folder. It may come from a mod, as SMAPI does |
| `folder` | Its folder in `steamapps/common`. With it, Droidipelago offers to set Steam up: to install the game, or to switch it to the right build or beta |
| `branch`, `branch_name` | The Steam beta the mods need, and how Steam's list shows it. `branch: public` is the normal version. See [below](#which-version-of-the-game) |
| `needs_steam: yes` | The game only runs while Steam is running (`steam-windows`). See [below](#a-game-that-needs-steam) |
| `separate_saves: yes` | Droidipelago's copy gets a Windows user folder of its own (`steam-windows`), so the player's saves and settings in Steam are neither used nor changed. For mods that change a save, or that live in the settings folder. Its saves start empty, are not in Steam Cloud, and take about 1 GB more for Proton's files. Since Proton then gives the game no Steam number, Droidipelago writes `steam_appid.txt` beside the program in its copy, as Steam's library expects |
| `must_have` | Files that must be there, if `game_version` cannot tell |
| `or_unity`, `unity_data` | Instead of the beta, accept a game whose Unity version starts with this, read from this folder |
| `version` | The version's name only, without a check. Better: `game_version` |

### Which version of the game

Some mods work with one version of the game only. The setup guide says which; the recipe has to say it too, so that players do not
have to work it out. When another version is there, Droidipelago says which one is needed and how to get it, or
offers to switch Steam to it.

```yaml
steam:
  app_id: 123456
  folder: My Game
  program: MyGame.exe
  branch: "1.5"                     # only when the makers keep the old version as a beta in Steam
  branch_name: 1.5 - Previous version

game_version:
  version: "1.5"
  file: MyGame.exe
```

**`game_version:`** works in every kind with a copy of the game:

| | |
|---|---|
| `version` | What players are told. `"1.5"` also fits 1.5.0 and 1.5.78, but not 1.50 |
| `file` | A file in the game's folder that shows the version. Alone, the version number in its properties is compared (Windows: right-click, Properties, Details). That works for `.exe` and `.dll` files. A Unity game's `.exe` has Unity's number, not the game's |
| `contains` | Instead of that number: a piece of text that is in the file only in this version, such as `v1.5.78` in `version.txt` |
| `sha256` | Or the file's checksum, or a list of them |
| `how_to_get` | A sentence for players with the wrong version, when Steam has no beta for it |

Without `file`, the version is only said, not checked. Steam has no simple way to get a version its makers do not offer.

**`world:`** says which version of the Archipelago world the mods go with, such as StardewArchipelago 7.x with world 7.x. Pin the matching
mod under `mods:`.

```yaml
world:
  file: mygame          # mygame.apworld, or the world's folder in Archipelago
  version: 7.x
```

When the world on the handheld has another version, the log and the `CHECK=1` result say so. The game still starts, because the version
that counts is the one the room was made with, and Droidipelago cannot see that. If the recipe has a `client:` from that world, a
missing `.apworld` ends the start with a message.

### The same game from Steam or another shop

One recipe serves both, so mods and settings are written once:

```yaml
kind: steam-windows
steam:
  app_id: 123456
  folder: My Game
  program: MyGame.exe
own_copy:
  name: My Game
```

A player without it on Steam puts their copy in `Droidipelago/roms`: the folder `My Game` with the installed game in it (not the
installer), or `My Game.zip` (also `.tar.gz`, `.tar.xz`, `.tar.bz2`). For a `steam-linux` recipe it must be an archive. When that copy is
there, it is used and Steam is left alone. Otherwise Steam's is used, and if that is missing too, the message explains both ways.

| `own_copy:` | |
|---|---|
| `name` | The folder's or archive's name, in any case. `ROM=` in the game file names another |
| `program` | The program, when that copy has it in another place |
| `must_have` | Files that must be in it |
| `message` | A sentence about where to get it, for the message |

`game_version` is checked in both. Use `own_copy` only when the mod does not need Steam for anything itself, such as playing
together through Steam. A copy from another shop uses the same Windows folder as Steam's copy would, saves included.

### A game that needs Steam

```yaml
kind: steam-windows
steam:
  app_id: 123456
  program: MyGame.exe
  needs_steam: yes
```

Steam then starts the game, but Droidipelago's copy with the mods, and the Archipelago client runs beside it. Steam needs a launch option
for that. Droidipelago asks the player before it adds it, and keeps any launch option the player has set. Started from Steam
itself, the game stays the normal one. Everything else in the recipe works as usual; `tell_player` is an extra line shown just
before Steam opens. Rooms on the handheld itself (`SERVER=local`) do not work this way.

Such a game uses Steam's own Windows user folder (`separate_saves` cannot be used with it), and Steam Cloud syncs that folder
as it would for the normal game. A mod that changes the saves therefore changes the player's own saves, also in the cloud.

A copy from another shop (`own_copy`) is started directly, without Steam.

**State:** tested on a PC with stand-ins for Steam and the game. Wargroove starts by the same route on a handheld, but unmodded. Not yet tried
with a real modded game, nor with one that has Steam's copy protection. `steam-starts`, Wargroove's kind, is only for games whose
client is built into Droidipelago.

### Droidipelago's copy of the game

All kinds but `archipelago`. The copy is built once, and again when the recipe or the game changes. Steam's own folder is
never changed.

| | |
|---|---|
| `mods` | A list of `.zip` files, unpacked in order. Each has `name`, `url`, `sha256`, and can have `version`, `into` (a folder in the game), `keep_top_folder: yes` (keep the single folder a zip has) and `archive_inside` (the mod is a zip inside the download: the end of its path). With `unpack: no` the file is put in place as it is, for mods that are one `.js`, `.dll` or `.zip` file |
| `copy_whole` | Files and folders that mods change in place. Everything else is linked to Steam's copy |
| `copy_files` | Copies inside the game's folder, each with `from` and `to` |
| `remove` | Files to leave out, such as `steam_api.dll` (a few games then start without Steam; most stop) |
| `patches` | A `.bsdiff` patch in an Archipelago world, also in an `.apworld` the player adds: `file`, `with` (`world/data/patch.bsdiff`), and `original_sha256`, the checksum of the file before patching (`recipe.py sha256 <file>`) |
| `keep_files` | Files kept from the old copy when it is built again. `*` stands for any name |

### `files:` settings to write before each start

Each step is one of:

| Step | Besides |
|---|---|
| `update_json: <file>` | `set:` the values to change; everything else in the file stays. `set_if_missing:` values only for a new file |
| `write_json: <file>` | `set:` the whole contents |
| `write: <file>` | `text:`, or `start_from:` a file to copy. `replace:` a list of `find` and `with`; `*` in `find` is the part that differs, and at its end, the rest of the line |
| `link: <file>` | `to:` what it points at |
| `link_everything_in: <folder>` | `into: "{own}"`, and `except:` names to leave out |

**A mod that belongs in the game's settings folder**, not in the game's folder: unpack it in the copy with `into:`, then link to it.

```yaml
mods:
  - name: Archipelago
    ...
    into: ap-mod
files:
  - link: "{windows_user}/AppData/LocalLow/Maker/My Game/Mods/Archipelago"
    to: "{copy}/ap-mod"
```

The link stays there, so the game started from Steam finds the mod too. With `separate_saves: yes` under `steam:` (Windows
version), `{windows_user}` is a folder of the copy's own and Steam's game stays unmodded: `cavesofqud.yaml` does this.

`when: missing` on a writing step writes only when the file is not there. In JSON, a value without quotes that looks like a
number, `true` or `false` becomes one, and so does `"{port}"`. An empty password becomes `null`.

A file's place starts with one of these, and nothing can be written anywhere else:

| | |
|---|---|
| `{copy}` | Droidipelago's copy of the game |
| `{own}` | A folder for this game file only. Good for settings and saves |
| `{home}/.name/` | A folder of the game's own in the home folder |
| `{unity_settings}` | `~/.config/unity3d`, where Unity games keep settings on Linux |
| `{windows_user}` | `C:\users\steamuser` (`steam-windows`, `windows-download`). For a Steam game this is **the folder Steam's own copy uses, with the player's real saves**. Write only the mod's own files there |

### `start:`

| | |
|---|---|
| `arguments` | A list, one argument per line. No shell: `$`, `*`, `~` and quotes have no meaning |
| `password_arguments` | Added only when the room has a password |
| `environment` | Variables for a Linux game. [Some are refused](#refused-variables) |
| `component` | `archipelago` only: the name on the button in Archipelago's launcher |
| `folder` | Another name for the `{own}` folder, which is `game` otherwise |
| `wait_for_room` | `no` starts the game at once instead of when the room has answered |
| `one_core`, `strict_memory` | `yes` for games that crash or hang without them. They cost speed |

`steam-windows` and `windows-download` have `arguments`, `password_arguments`, `folder` and `wait_for_room`. `archipelago` has the first
four.

#### Refused variables

Those that start with `LD_`, `PYTHON`, `BASH`, `XDG_`, `AP_`, `DROID`, `DD_`, `FEX_`, `STEAM`, `MONO_`, `GCONV`, `LC_`, `DBUS`, `SSL_` or
`PROTON_`, and `PATH`, `HOME`, `ENV`, `IFS`, `SHELL`, `SHELLOPTS`, `PS4`, `USER`, `LANG`, `DISPLAY`, `TMPDIR`, `WINE`, `WINEPREFIX`,
`WINESERVER` and `WINELOADER`. They choose which code runs, or belong to Droidipelago, Steam or DroidDeck. To keep a game's files
apart without `XDG_DATA_HOME`, look for an argument or a setting of the game's own that names the folder.

### `client:`

Without this line, Archipelago's text client runs beside the game and shows the room's messages. If the game does not talk
to the room itself, name the client its world adds to Archipelago's launcher. The player puts the `.apworld` in
`Droidipelago/apworlds`.

```yaml
client:
  component: My Game Client
```

It is started with `--connect <address>`, `--nogui` and, if the room has one, `--password <password>`, as Archipelago's own clients are. The
player's name is filled in when the client asks for it the usual way. A client that ignores these options has to be connected by hand,
in DroidDeck's terminal: start `ap` there, then type `/connect archipelago.gg:12345`.

### Values

In `files:`, `start:` and settings: `{slot}`, `{address}` (`archipelago.gg:12345`), `{address_as_given}` (with `wss://` if the
player wrote it), `{host}`, `{host_as_given}`, `{port}`, `{password}`, `{screen_width}`, `{screen_height}`. For a real brace,
write `{{slot}}`.

## Games to learn from

[`checksfinder.yaml`](../build/files/recipe-examples/checksfinder.yaml) is a complete recipe for a real free game, in ten lines.
It works on a PC. On an AYN Thor it starts and joins the room, but its second window then covers the game.

The games Droidipelago ships are recipes too, in [`build/files/recipes`](../build/files/recipes): `hollowknight.yaml` and
`stardew.yaml` (`steam-linux`), `undertale.yaml`, `onestepfromeden.yaml` and `cavesofqud.yaml` (`steam-windows`), `openttd.yaml`
(`linux-download`; it changes three values in a settings file and keeps the rest), `apquest.yaml` (`archipelago`). They use two things
yours cannot: `kind: bundled`, for programs inside Droidipelago, and `pinned:` mods, whose checksums are in
`community/steam_mods.lock`.
