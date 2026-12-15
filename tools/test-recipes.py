"""Checks the game recipes (build/files/recipe.py and pcgame.py) without a handheld, a game or the internet.

usage: <the runtime's python3> tools/test-recipes.py        (Linux; needs PyYAML, which the runtime's Python has)

- the reader: what is refused, and that each message names the right line;
- every shipped recipe and every example is written correctly;
- a made-up game of each kind that a player could add, in a made-up Steam library, made ready and looked at: its copy, its
  settings, its command, the questions and the messages;
- Steam's own folder is never written to.
Every file here is made by this script. Exit code: the number of failed checks.
"""
import glob
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = os.path.join(HERE, "..", "build", "files")
sys.dont_write_bytecode = True
sys.path.insert(0, FILES)
W = tempfile.mkdtemp(prefix="test-recipes-")
os.environ["HOME"] = os.path.join(W, "home")
import pcgame  # noqa: E402
import recipe  # noqa: E402
import game_routes  # noqa: E402

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print(f"FAIL {name}" + (f": {detail}" if detail else ""))


def wrong(text, trusted=False):
    """[(line, message)] for a recipe's text."""
    try:
        return recipe.check(recipe.read(text), trusted)
    except recipe.Problems as e:
        return e.items


# ---------------------------------------------------------------- the reader and checker
GOOD = """recipe: 1
name: Test
kind: linux-download
download:
  url: https://example.com/a.zip
  sha256: "%s"
program: run
""" % ("0" * 64)
check("a correct recipe has no problems", wrong(GOOD) == [], wrong(GOOD))

for name, text, line, words in [
    ("unknown field, with a suggestion", GOOD + "file:\n", 8, "Did you mean \"files\"?"),
    ("a field of another kind", GOOD + "steam:\n  app_id: 1\n", 8, "cannot have \"steam\""),
    ("a name twice", GOOD + "name: Again\n", 8, "twice"),
    ("a tab", GOOD + "start:\n\targuments: [a]\n", 9, "tab"),
    ("a colon in a value", GOOD + "about: one: two\n", 8, "in quotes"),
    ("a quote left open", GOOD + "about: \"one\n", None, "never closed"),
    ("a placeholder without quotes", GOOD + "start:\n  arguments:\n    - {slot}\n", 10, "in quotes"),
    ("an anchor", GOOD + "about: &a b\n", 8, "quotes"),
    ("an alias", GOOD + "about: *a\n", 8, "quotes"),
    ("a tag", GOOD + "about: !!python/object/apply:os.system [id]\n", 8, "quotes"),
    ("an unknown placeholder", GOOD + "start:\n  arguments: ['{slt}']\n", 9, "Did you mean \"slot\"?"),
    ("a newer format", GOOD.replace("recipe: 1", "recipe: 2"), 1, "newer Droidipelago"),
    ("no format line", GOOD.replace("recipe: 1\n", ""), None, "recipe: 1"),
    ("http", GOOD.replace("https", "http"), 5, "https://"),
    ("a password in an address", GOOD.replace("https://", "https://a:b@"), 5, "no name or password"),
    ("no checksum", GOOD.replace("  sha256: \"%s\"\n" % ("0" * 64), ""), 4, "sha256"),
    ("a short checksum", GOOD.replace("0" * 64, "0" * 63), 6, "64 letters and digits"),
    ("a program outside", GOOD.replace("program: run", "program: ../run"), 7, ".."),
    ("a program from the root", GOOD.replace("program: run", "program: /bin/sh"), 7, "inside the game's folder"),
    ("a Windows path", GOOD.replace("program: run", "program: a\\b"), 7, "between folders"),
    ("writing outside", GOOD + "files:\n  - write: /etc/passwd\n    text: x\n", 9, "must start with a folder"),
    ("writing above", GOOD + "files:\n  - write: '{own}/../x'\n    text: x\n", 9, ".."),
    ("writing in ~/.ssh", GOOD + "files:\n  - write: '{home}/.ssh/authorized_keys'\n    text: x\n", 9, "game's own"),
    ("writing in ~/.config", GOOD + "files:\n  - write: '{home}/.config/autostart/x'\n    text: x\n", 9, "game's own"),
    ("writing a plain file in home", GOOD + "files:\n  - write: '{home}/x/y'\n    text: x\n", 9, "game's own"),
    ("writing in the program's folder", GOOD + "files:\n  - write: '{needed}/x'\n    text: x\n", 9, "write to"),
    ("LD_PRELOAD", GOOD + "start:\n  environment:\n    LD_PRELOAD: x\n", 10, "may not set"),
    ("ld_library_path", GOOD + "start:\n  environment:\n    ld_library_path: x\n", 10, "may not set"),
    ("PATH", GOOD + "start:\n  environment:\n    PATH: x\n", 10, "may not set"),
    ("bundled from a player", GOOD.replace("linux-download", "bundled"), 3, "only for the games that come inside"),
    ("pinned from a player", GOOD + "mods:\n  - pinned: X\n", 9, "only for recipes that come with"),
    ("two things in one step", GOOD + "files:\n  - write: '{own}/a'\n    link: '{own}/b'\n", 9, "exactly one"),
    ("a command", GOOD + "start:\n  command: rm -rf /\n", 9, "not something"),
    ("not a recipe", "hello\n", 1, "not a recipe"),
    ("nothing", "", 1, "not a recipe"),
    ("a huge file", GOOD + "#" * 70000, 0, "larger than"),
]:
    got = wrong(text)
    hit = [(n, t) for n, t in got if words in t]
    check(f"refused: {name}", bool(hit) and (line is None or hit[0][0] == line), f"wanted line {line} with {words!r}, got {got}")
check("versions stay as written", recipe.read("a: 1.10\nb: no\n") == {"a": "1.10", "b": "no"})
check("{{name}} gives {name}", recipe.fill("{{slot}} {slot}", {"slot": "A"}) == "{slot} A")

pc_games = {names[0]: (names[1:], parts) for names, parts in game_routes.pc_games()}
for path in sorted(glob.glob(os.path.join(FILES, "recipes", "*.yaml"))):
    try:
        r = recipe.Recipe(path, trusted=True)
        check(f"game_routes.pc_games() agrees with the reader on {r.id}", pc_games.get(r.id) == tuple(
            [str(x) for x in recipe.list_of(r.tree, k)] for k in ("also", "parts")), pc_games.get(r.id))
        check(f"quick() agrees with the reader on {r.id}", recipe.quick(path) == (r.name, [str(x) for x in recipe.list_of(r.tree, "also")]))
    except recipe.Problems as e:
        check(f"shipped recipe {os.path.basename(path)}", False, e.items)
# The companion's game file form lists the PC games by hand (Screens.PC_GAMES) until it reads the recipes.
with open(os.path.join(HERE, "..", "companion", "src", "org", "droidipelago", "companion", "Screens.java"), encoding="utf-8") as f:
    screens = f.read()
listed = set(re.findall(r'^\s*\{"([a-z0-9]+)", "', screens.split("PC_GAMES = {", 1)[1].split("};", 1)[0], re.M))
shipped = {os.path.basename(p)[:-5] for p in glob.glob(os.path.join(FILES, "recipes", "*.yaml"))}
check("the companion's PC_GAMES lists every shipped recipe", shipped <= listed, sorted(shipped - listed))
rows = re.findall(r'^\s*\{"[a-z0-9]+", .*\},?$', screens.split("PC_GAMES = {", 1)[1].split("};", 1)[0], re.M)
groups = set(re.findall(r'^\s*\{"([a-z-]+)", "', screens.split("GROUPS = {", 1)[1].split("};", 1)[0], re.M))
ungrouped = [r.strip() for r in rows if re.search(r'"([a-z-]+)"\},?$', r).group(1) not in groups]
check("every PC_GAMES row has a group the add form lists (GROUPS)", rows and not ungrouped, ungrouped)
import game_routes                                 # (3DS games from a game file are listed there too, not recipes)
mods = {v["game_file"] for v in game_routes.AZAHAR_GAMES.values() if "game_file" in v}
check("the companion's PC_GAMES lists only shipped recipes and 3DS mods", listed <= shipped | mods, sorted(listed - shipped - mods))
examples = sorted(glob.glob(os.path.join(FILES, "recipe-examples", "*.yaml")))
check("there are examples", len(examples) >= 4)
for path in examples:
    try:
        recipe.Recipe(path)
        check("example", True)
    except recipe.Problems as e:
        check(f"example {os.path.basename(path)}", False, e.items)

# ---------------------------------------------------------------- a made-up handheld
APP, SHARED, BASE = (os.path.join(W, n) for n in ("runtime", "Droidipelago", "archipelago-android"))
STEAM = os.path.join(W, "home/.local/share/Steam")
BIN = os.path.join(W, "bin")


def put(path, data="", mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode())
    if mode:
        os.chmod(path, mode)
    return path


def a_zip(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, d in files.items():
            z.writestr(n, d)
    return b.getvalue()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def elf(machine=62, extra=b""):
    return b"\x7fELF\x02\x01\x01" + b"\0" * 9 + b"\x02\x00" + machine.to_bytes(2, "little") + b"\0" * 64 + extra


def a_steam_game(appid, folder, files, branch="", buildid="1"):
    for n, d in files.items():
        put(os.path.join(STEAM, "steamapps/common", folder, n), d)
    put(os.path.join(STEAM, f"steamapps/appmanifest_{appid}.acf"),
        f'"AppState"\n{{\n\t"appid"\t\t"{appid}"\n\t"installdir"\t\t"{folder}"\n\t"buildid"\t\t"{buildid}"\n\t"UserConfig"\n\t{{\n'
        f'\t\t"BetaKey"\t\t"{branch}"\n\t}}\n}}\n')
    return os.path.join(STEAM, "steamapps/common", folder)


def tree(folder):
    """{path: content} of everything below folder, links as "-> target"."""
    out = {}
    for d, dirs, names in os.walk(folder):
        for n in [*names, *[x for x in dirs if os.path.islink(os.path.join(d, x))]]:
            p = os.path.join(d, n)
            out[os.path.relpath(p, folder)] = "-> " + os.readlink(p) if os.path.islink(p) else open(p, "rb").read()
    return out


DOWNLOADS = {}


def fake_fetch(entry, cache):
    os.makedirs(cache, exist_ok=True)
    if entry["url"] not in DOWNLOADS:
        raise pcgame.sm.Fail("download", f"{entry['name']} (no network)")
    data = DOWNLOADS[entry["url"]]
    if sha(data) != entry["sha256"]:
        raise pcgame.sm.Fail("checksum", entry["name"])
    return put(os.path.join(cache, sha(data)[:12]), data)


pcgame.sm.fetch = fake_fetch
shutil.copytree(os.path.join(FILES, "recipes"), os.path.join(APP, "recipes"))
put(os.path.join(APP, "steam_wrap.sh"), "#!/bin/bash\n", 0o755)
for t in ("droiddeck-fex", "droiddeck-steam-launch"):
    put(os.path.join(BIN, t), "#!/bin/sh\n", 0o755)
os.makedirs(os.path.join(W, "proton"))
os.environ.update(PATH=BIN + ":" + os.environ["PATH"], AP_PROTON_PID="1", AP_PROTON_REQ=os.path.join(W, "proton"), DD_LAUNCH_DIR=W,
                  PCG_APP=APP, PCG_SHARED=SHARED, PCG_BASE=BASE, PCG_NAME="My_Room")
os.environ.pop("DISPLAY", None)
pcgame.SCREEN.append((1920, 1080))
for d in ("roms", "recipes"):
    os.makedirs(os.path.join(SHARED, d))


def run(act, game, *opts, server="archipelago.gg:12345", slot="Some Player", password="", rom="", name="My_Room"):
    """{key: value} of pcgame.py's answer, ARG and ENV as lists."""
    os.environ.update(PCG_DATA=os.path.join(BASE, name), PCG_NAME=name, PCG_FILE=name + ".txt", PCG_SERVER=server, PCG_SLOT=slot,
                      PCG_PASSWORD=password, PCG_ROM=rom)
    f = os.path.join(W, "answer")
    real, sys.stdout = sys.stdout, io.StringIO()
    real_err, sys.stderr = sys.stderr, io.StringIO()
    try:
        pcgame.main([act, f, game, *opts])
    finally:
        log, sys.stdout, err, sys.stderr = sys.stdout.getvalue(), real, sys.stderr.getvalue(), real_err
    words = open(f, "rb").read().decode().split("\0")[:-1]
    out = {"ARG": [], "ENV": [], "log": log + err}
    for k, v in zip(words[::2], words[1::2]):
        out[k].append(v) if k in ("ARG", "ENV") else out.__setitem__(k, v)
    return out


def own(name, text):
    return put(os.path.join(SHARED, "recipes", name), text)


# ---- which recipe
a = run("find", "Hollow Knight")
check("find: GAME= with capitals and a space", a.get("ID") == "hollowknight" and a.get("MEMORY") == "2800", a)
check("find: an alias", run("find", "SDV").get("ID") == "stardew" and run("find", "v6").get("ID") == "vvvvvv")
a = run("find", "nonsense")
check("find: unknown game lists the known ones", "is not a game Droidipelago can start this way" in a.get("STOP", "") and
      "Wargroove (GAME=wargroove)" in a["STOP"] and "recipes" in a["STOP"], a)
a = run("find", "doom")
check("find: missing data file", "needs its game data file, DOOM.WAD" in a.get("STOP", "") and a.get("PARTS") == "pcgames apdoom", a)
put(os.path.join(SHARED, "roms/doom.wad"), "x")
check("find: data file in any case", run("find", "doom").get("DATA", "").endswith("roms/doom.wad"))
check("find: ROM= names another", "freedoom.wad" in run("find", "doom", rom="freedoom.wad").get("STOP", ""))

# ---- a made-up native Linux game of the player's
MARK = os.path.join(W, "ran")
game_zip = a_zip({"mygame-1.0/run": elf(), "mygame-1.0/data/a.txt": "a", "mygame-1.0/../evil": "x", "mygame-1.0/data/../../../evil2": "x"})
DOWNLOADS["https://example.com/mygame.zip"] = game_zip
RECIPE = f"""recipe: 1
name: My Game
also: [mg]
kind: linux-download
download:
  url: https://example.com/mygame.zip
  version: 1.10
  sha256: {sha(game_zip)}
program: run
files:
  - write_json: "{{own}}/net.json"
    set:
      port: "{{port}}"
      name: "{{slot}}"
      password: "{{password}}"
      fast: true
      text: "true"
      list: [1, "2", 2.5]
  - write: "{{home}}/.MyGame/pad.cfg"
    when: missing
    text: |
      slot={{slot}}
start:
  arguments: [--name, "{{slot}}", --server, "{{address}}"]
  password_arguments: [--password, "{{password}}"]
  environment:
    MY_DIR: "{{own}}"
"""
own("My Game.yaml", RECIPE)
check("find: a recipe whose file name has a space and capitals", run("find", "mygame").get("ID") == "mygame")
own("a;$(id)`x` b|c.yaml", RECIPE)
check("a recipe's file name cannot carry a command into Steam's launch option", run("find", "a;$(id)`x` b|c").get("ID") == "aidxbc")
os.remove(os.path.join(SHARED, "recipes", "a;$(id)`x` b|c.yaml"))
own("...yaml", RECIPE)
own("!.yaml", RECIPE)
check("a recipe without a letter in its name is not one", "" not in recipe.recipe_files(os.path.join(SHARED, "recipes")))
evil = "$(touch " + MARK + ")`id`;'\""
a = run("prepare", "mygame")
check("a player's recipe asks first", a.get("ASK_ID") == "recipe" and "example.com" in a["ASK"] and "anything a program" in a["ASK"], a)
check("nothing is downloaded before the answer", not os.path.exists(os.path.join(BASE, "games")))
a = run("prepare", "mygame", "--answer", "recipe=no")
check("no means no", "was not allowed" in a.get("STOP", ""), a)
a = run("prepare", "mygame", "--answer", "recipe=yes", slot=evil, password="p w")
check("the command is a list with the slot as it is", a["ARG"] == ["--name", evil, "--server", "archipelago.gg:12345", "--password", "p w"], a)
check("the environment", a["ENV"] == [f"MY_DIR={BASE}/My_Room/game"], a["ENV"])
check("the program is in the copy, executable", a.get("PROGRAM") == f"{BASE}/games/mygame/run" and os.access(a["PROGRAM"], os.X_OK), a)
check("entries that leave the archive's folder are skipped", not glob.glob(W + "/**/evil*", recursive=True))
j = json.load(open(f"{BASE}/My_Room/game/net.json"))
check("JSON keeps types", j == {"port": 12345, "name": evil, "password": "p w", "fast": True, "text": "true", "list": [1, "2", 2.5]}, j)
check("nothing in a value was run", not os.path.exists(MARK))
a = run("prepare", "mygame", server="wss://archipelago.gg:1")
check("asked once for the same file", "ASK" not in a and "up to date" in a["log"] and a["ARG"][3] == "archipelago.gg:1", a)
check("no password: null in JSON, no argument", json.load(open(f"{BASE}/My_Room/game/net.json"))["password"] is None and len(a["ARG"]) == 4)
check("when: missing keeps the file", evil in open(os.path.join(os.environ["HOME"], ".MyGame/pad.cfg")).read())
own("My Game.yaml", RECIPE + "# changed\n")
check("a changed recipe asks again", run("prepare", "mygame").get("ASK_ID") == "recipe")
own("My Game.yaml", RECIPE.replace(sha(game_zip), "1" * 64))
a = run("prepare", "mygame", "--answer", "recipe=yes")
check("a wrong checksum stops the start", "not the one its recipe expects" in a.get("STOP", ""), a)
own("My Game.yaml", RECIPE.replace("mygame.zip", "gone.zip").replace(sha(game_zip), "2" * 64))
a = run("prepare", "mygame", "--answer", "recipe=yes")
check("no network is said so", "could not be downloaded" in a.get("STOP", ""), a)
own("My Game.yaml", RECIPE.replace("program: run", "progam: run"))
a = run("find", "mygame")
check("a typo is explained on screen", "line 9" in a.get("STOP", "") and "Did you mean \"program\"" in a["STOP"], a)

# the same, copied in as a tar archive, checked with CHECK=1
t = io.BytesIO()
with tarfile.open(fileobj=t, mode="w:gz") as tf:
    for n, d in {"top/run": elf(extra=b"\0GLIBC_2.99\0"), "top/b": b"b"}.items():
        ti = tarfile.TarInfo(n)
        ti.size = len(d)
        tf.addfile(ti, io.BytesIO(d))
put(os.path.join(SHARED, "roms/TARGAME.tar.gz"), t.getvalue())
TAR = """recipe: 1
name: Tar Game
kind: linux-download
needs:
  file: targame.tar.gz
  message: Tar Game needs {wanted}.
program: run
"""
own("targame.yaml", TAR)
a = run("prepare", "targame", "--answer", "recipe=yes", "--check", slot="Some Player")
check("check: a program for a newer system", a.get("STOP_OK") == "1" and "C library" in a["STOP"] and a["STOP_TITLE"] == "Not ready yet", a)
rep = open(os.path.join(SHARED, "logs/My_Room/recipe-check.txt")).read()
check("check: the report has the reason and nothing personal", "2.99" in rep and "Some Player" not in rep and "archipelago.gg" not in rep
      and W not in rep and "My_Room" not in rep, rep)
for machine, head, words in ((183, None, "another kind of processor"), (0, b"MZ", "Windows program")):
    data = head + b"\0" * 100 if head else elf(machine)
    put(os.path.join(SHARED, "roms/targame.zip"), a_zip({"run": data}))
    own("targame.yaml", TAR.replace("tar.gz", "zip") + f"# {machine}\n")
    a = run("prepare", "targame", "--answer", "recipe=yes")
    check(f"cannot run: {words}", words in a.get("STOP", ""), a)
put(os.path.join(SHARED, "roms/targame.zip"), a_zip({"run": elf()}))
a = run("prepare", "targame", "--check")
check("check: ready", a.get("STOP_TITLE") == "Ready to try" and "PROGRAM" not in a, a)
put(os.path.join(SHARED, "roms/targame.zip"), b"not a zip")
check("a damaged archive", "damaged" in run("prepare", "targame").get("STOP", ""))

# ---------------------------------------------------------------- Steam, the Linux build: a made-up Hollow Knight and Stardew Valley
a = run("prepare", "hollowknight")
check("not installed: offers to set Steam up", a.get("ASK_ID") == "steam-setup" and "1.5.78.11833" in a["ASK"], a)
check("... and says how by hand after a no", "install Hollow Knight from your library" in
      run("prepare", "hollowknight", "--answer", "steam-setup=no").get("STOP", ""))
check("... and that Steam was never opened", "sign in once" in run("prepare", "hollowknight", "--answer", "steam-setup=yes").get("STOP", ""))
HKF = {"hollow_knight.x86_64": elf(), "hollow_knight_Data/globalgamemanagers": b"\0\0" + b"6000.0.1f1\0",
       "hollow_knight_Data/Managed/Assembly-CSharp.dll": "original", "hollow_knight_Data/level0": "level"}
hk = a_steam_game(367520, "Hollow Knight", HKF)
a = run("prepare", "hollowknight", "--answer", "steam-setup=no")
check("wrong version", "choose \"1.5.78.11833 - Previous version\"" in a.get("STOP", ""), a)
a_steam_game(367520, "Hollow Knight", HKF, branch="1.5.78.11833")


def lock(rows):
    put(os.path.join(W, "lock"), "".join(" ".join(r) + "\n" for r in rows))
    pcgame.sm.LOCK = os.path.join(W, "lock")


def mod(game, name, files):
    data = a_zip(files)
    DOWNLOADS[f"https://example.com/{name}"] = data
    return (game, "mod", name, "1.0", sha(data), f"https://example.com/{name}")


rows = [mod("hollowknight", "ModdingAPI", {"Assembly-CSharp.dll": "modded", "API.dll": "api"})]
rows += [mod("hollowknight", n, {f"{n}.dll": n}) for n in "Archipelago ItemChanger MenuChanger Benchwarp QoL Vasi".split()]
lock(rows)
before = tree(hk)
put(os.path.expanduser("~/.config/unity3d/Team Cherry/Hollow Knight/ArchipelagoMod.GlobalSettings.json"),
    '﻿{"EnableGifting": false, "Other": 1, "MenuConnectionDetails": {"ServerUrl": "old", "AlwaysShowItems": true}}')
a = run("prepare", "hollowknight", server="wss://archipelago.gg:12345")
c = os.path.join(BASE, "steam/hollowknight")
check("Hollow Knight: command and settings", a.get("PROGRAM") == c + "/hollow_knight.x86_64" and a["ONE_CORE"] == a["STRICT"] == "1"
      and a["FOLDER"] == c and a["WAIT"] == "1" and a["ARG"] == [], a)
got = tree(c)
check("Hollow Knight: the copy", got.get("hollow_knight_Data/Managed/Assembly-CSharp.dll") == b"modded"
      and got["hollow_knight_Data/Managed/Mods/QoL/QoL.dll"] == b"QoL" and got["hollow_knight_Data/level0"].startswith("-> ")
      and got["hollow_knight.x86_64"] == elf() and got["steam_appid.txt"] == b"367520\n", got)
check("Hollow Knight: Steam's folder is untouched", tree(hk) == before)
j = json.load(open(os.path.expanduser("~/.config/unity3d/Team Cherry/Hollow Knight/ArchipelagoMod.GlobalSettings.json")))
check("Hollow Knight: its menu filled in, the rest kept", j == {"EnableGifting": False, "Other": 1, "MenuConnectionDetails": {
    "ServerUrl": "archipelago.gg", "ServerPort": 12345, "SlotName": "Some Player", "ServerPassword": None, "AlwaysShowItems": True}}, j)

sv = a_steam_game(413150, "Stardew Valley", {"Stardew Valley.deps.json": "deps", "Content/x": "x", "Mods/Mine/manifest.json": "mine"})
inner = a_zip({"StardewModdingAPI": "smapi", "Mods/ConsoleCommands/m.dll": "cc", "StardewModdingAPI.deps.json": "old"})
lock([mod("stardew", "SMAPI", {"SMAPI 4/internal/linux/install.dat": inner, "SMAPI 4/internal/windows/install.dat": "no"}),
      mod("stardew", "StardewArchipelago", {"StardewArchipelago/a.dll": "1"})])
before = tree(sv)
a = run("prepare", "stardew")
c = os.path.join(BASE, "steam/stardew")
got = tree(c)
check("Stardew Valley: the copy", got.get("StardewModdingAPI") == b"smapi" and got["StardewModdingAPI.deps.json"] == b"deps"
      and got["Mods/StardewArchipelago/a.dll"] == b"1" and got["Mods/ConsoleCommands/m.dll"] == b"cc" and "Mods/Mine" in got, got)
check("Stardew Valley: a Mods folder in Steam's copy is not written to", tree(sv) == before)
check("Stardew Valley: environment", a["ENV"] == ["SMAPI_NO_TERMINAL=true"] and a["ONE_CORE"] == "0", a)
put(c + "/Mods/StardewArchipelago/config.json", "mine")
lock([mod("stardew", "SMAPI", {"SMAPI 5/internal/linux/install.dat": inner}), mod("stardew", "StardewArchipelago", {"StardewArchipelago/a.dll": "2"})])
run("prepare", "stardew")
got = tree(c)
check("Stardew Valley: newer mods, the player's mod settings kept", got["Mods/StardewArchipelago/a.dll"] == b"2"
      and got["Mods/StardewArchipelago/config.json"] == b"mine")

# ---------------------------------------------------------------- Windows games: a made-up Undertale and Wargroove
import bsdiff4  # noqa: E402  (in the runtime's Python)
data_win = b"original data " * 50
ut = a_steam_game(391540, "Undertale", {"UNDERTALE.exe": "MZ", "data.win": data_win, "steam_api.dll": "s", "mus/a.ogg": "a"})
put(os.path.join(APP, "archipelago/worlds/undertale/data/patch.bsdiff"), bsdiff4.diff(data_win, b"patched"))
a = run("prepare", "undertale")
check("Undertale: another version is refused", "need version 1.08 of the game" in a.get("STOP", ""), a)
p = os.path.join(APP, "recipes/undertale.yaml")
text = open(p).read()
put(p, text.replace("b718f8223a5bb31979ffeed10be6140c857b882fc0d0462b89d6287ae38c81c7", sha(data_win)))
before = tree(ut)
a = run("prepare", "undertale")
got = tree(os.path.join(BASE, "steam/undertale"))
check("Undertale: the copy", got.get("data.win") == b"patched" and "steam_api.dll" not in got and
      got["Custom Sprites/Which Character.txt"].endswith(b"other than this one.\nfrisk"), (a, got))
check("Undertale: start", a.get("WAIT") == "0" and a["USER"].endswith("compatdata/391540/pfx/drive_c/users/steamuser"), a)
check("Undertale: Steam's folder is untouched", tree(ut) == before)
check("Undertale: its client", run("find", "undertale").get("CLIENT") == "undertale")

a_steam_game(607050, "Wargroove", {"win64_bin/wargroove64.exe": "MZ"})
check("Wargroove: never started", "has not been started on this device yet" in run("prepare", "wargroove").get("STOP", ""))
os.makedirs(os.path.join(STEAM, "steamapps/compatdata/607050/pfx/drive_c/users/steamuser"))
VDF = '"UserLocalConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n\t\t\t\t"apps"\n\t\t\t\t{\n\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n'
check("Wargroove: Steam never signed in", "sign in once" in run("prepare", "wargroove").get("STOP", ""))
cfg = put(os.path.join(STEAM, "userdata/123/config/localconfig.vdf"), VDF)
pcgame.sm.steam_running = lambda: None
a = run("prepare", "wargroove")
check("Wargroove: asks before changing Steam", a.get("ASK_ID") == "launch-option" and open(cfg).read() == VDF, a)
a = run("prepare", "wargroove", "--answer", "launch-option=yes")
check("Wargroove: the launch option, as earlier versions wrote it", f"{APP}/steam_wrap.sh wargroove %command%" in open(cfg).read()
      and a.get("GAMEDIR", "").endswith("common/Wargroove") and "Play Wargroove" in a["TELL"], a)
check("Wargroove: asked once", "ASK" not in run("prepare", "wargroove"))

# a program with Steam's copy protection in a steam-windows recipe
pe = b"MZ" + b"\0" * 58 + (64).to_bytes(4, "little") + b"PE\0\0" + b"\0\0" + (1).to_bytes(2, "little") + b"\0" * 12 + b"\0\0" + b"\0\0" + b".bind\0\0\0" + b"\0" * 32
a_steam_game(99, "Locked", {"Locked.exe": pe, "EasyAntiCheat/x": "x"})
own("locked.yaml", "recipe: 1\nname: Locked\nkind: steam-windows\nsteam:\n  app_id: 99\n  program: Locked.exe\n")
a = run("prepare", "locked", "--answer", "recipe=yes")
check("cannot run: Steam's copy protection and anti-cheat", "copy protection" in a.get("STOP", "") and "Easy Anti-Cheat" in a["STOP"], a)

# ---------------------------------------------------------------- builds, versions, Steam, and a copy from another shop
def pe_file(version=()):
    """A stand-in for a Windows program, with a version number in its properties."""
    out = b"MZ" + b"\0" * 58 + (64).to_bytes(4, "little") + b"PE\0\0" + b"\0" * 64
    if version:
        a, b, c_, d = (*version, 0, 0, 0)[:4]
        out += b"\xbd\x04\xef\xfe\0\0\1\0" + b"".join(n.to_bytes(2, "little") for n in (b, a, d, c_, b, a, d, c_)) + b"\0" * 32
    return out


for found, wanted, ok in (("1.6.15.24356", "1.6", True), ("1.60.1", "1.6", False), ("1.6", "1.6.x", True), ("1.6.0.0", "1.6", True),
                          ("7.4.25", "7.x", True), ("8.0.1", "7", False), ("v1.2.2", "1.2.2", True), ("1.2", "1.2.0", True),
                          ("1.2", "1.2.1", False)):
    check(f"version {found} for {wanted}", recipe.version_fits(found, wanted) == ok)
V = os.path.join(W, "versions")
put(V + "/a.exe", pe_file((1, 2, 2)))
put(V + "/far.dll", pe_file()[:70] + b"\0" * ((1 << 20) - 75) + pe_file((2, 0))[132:])       # (across the reader's blocks)
put(V + "/none.exe", pe_file())
put(V + "/text", b"\0" * ((1 << 20) - 3) + b"v1.2.2 beta")
put(V + "/wide", "v1.2.2".encode("utf-16-le"))
check("a program's version number", recipe.version_numbers(V + "/a.exe") == ["1.2.2.0"], recipe.version_numbers(V + "/a.exe"))
check("a version number across two blocks", recipe.version_numbers(V + "/far.dll") == ["2.0.0.0"], recipe.version_numbers(V + "/far.dll"))
for want, fit in (({"file": "a.exe", "version": "1.2"}, "yes"), ({"file": "a.exe", "version": "1.3"}, "no"), ({"version": "1.3"}, "unknown"),
                  ({"file": "none.exe", "version": "1.3"}, "unknown"), ({"file": "gone", "version": "1.3"}, "no"),
                  ({"file": "text", "contains": "v1.2.2", "version": "b"}, "yes"), ({"file": "wide", "contains": "v1.2.2", "version": "b"}, "yes"),
                  ({"file": "text", "contains": "v1.2.3", "version": "b"}, "no"),
                  ({"file": "wide", "sha256": recipe.List([recipe.Text("0" * 64), recipe.Text(sha("v1.2.2".encode("utf-16-le")).upper())])}, "yes")):
    check(f"version_here {sorted(want.items(), key=str)}"[:90], recipe.version_here(want, V)[0] == fit, recipe.version_here(want, V))
check("build_of: Windows", recipe.build_of(V) == "windows")
put(V + "/sub/game.x86_64", elf())
check("build_of: a Linux game with a .exe of its own (C#)", recipe.build_of(V) == "linux")

WIN = """recipe: 1
name: Win Game
kind: steam-windows
steam:
  app_id: 4242
  folder: Win Game
  program: Win.exe
"""
for name, text, words in [
    ("needs_steam for Linux", WIN.replace("windows", "linux") + "  needs_steam: yes\n", "only works for a game's Windows version"),
    ("tell_player without needs_steam", WIN + "tell_player: x\n", "needs  needs_steam: yes"),
    ("a version in words without a way to see it", WIN + "game_version:\n  version: Gold\n  file: Win.exe\n", "add \"contains:\" or \"sha256:\""),
    ("contains without a file", WIN + "game_version:\n  version: Gold\n  contains: x\n", "needs a \"file:\""),
    ("a newest download", GOOD.replace("example.com/a.zip", "example.com/x/releases/latest/download/a.zip"), "which changes"),
    ("a loose Linux folder", GOOD.split("download:")[0] + "needs:\n  folder: X\n  message: x\nprogram: run\n", "loose Linux program"),
    ("steam-starts for a player's game", WIN.replace("steam-windows", "steam-starts"), "needs_steam: yes"),
    ("a mod that is one file", WIN + f"mods:\n  - name: M\n    url: https://example.com/m.js\n    sha256: '{'1' * 64}'\n", "unpack: no"),
    ("a 7z mod", WIN + f"mods:\n  - name: M\n    url: https://example.com/m.7z\n    sha256: '{'1' * 64}'\n", "only .zip mods"),
    ("unpack: no without a file name", WIN + f"mods:\n  - name: M\n    url: https://example.com/a/\n    sha256: '{'1' * 64}'\n    unpack: no\n",
     "file's name"),
    ("unpack: no and a folder to keep", WIN + f"mods:\n  - name: M\n    url: https://example.com/a.js\n    sha256: '{'1' * 64}'\n    unpack: no\n"
     "    keep_top_folder: yes\n", "means nothing"),
    ("environment for a Windows game", WIN + "start:\n  environment:\n    WINEDLLOVERRIDES: x\n", "not something"),
    ("own_copy in another kind", GOOD + "own_copy:\n  name: X\n", "cannot have \"own_copy\""),
]:
    got = wrong(text)
    check(f"refused: {name}", any(words in t for _, t in got), got)
got = wrong(GOOD + "start:\n  arguments:\n    - {slot}\n  one_cor: yes\nprogam: x\n")
check("one {slot} without quotes does not hide the other mistakes", len(got) == 3 and "in quotes" in got[0][1], got)
check("a player is not offered bundled", "bundled" not in wrong(GOOD.replace("linux-download", "windows"))[0][1])

# ---- Steam has another build or version than the recipe needs
CFG = os.path.join(STEAM, "config/config.vdf")
T = '"InstallConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n\t\t\t\t"CompatToolMapping"\n\t\t\t\t{\n%s' \
    '\t\t\t\t}\n\t\t\t}\n\t\t}\n\t}\n}\n'
put(CFG, T % '\t\t\t\t\t"4242"\n\t\t\t\t\t{\n\t\t\t\t\t\t"name"\t\t"droiddeck-fex"\n\t\t\t\t\t}\n\t\t\t\t\t"5"\n\t\t\t\t\t{\n\t\t\t\t\t\t"name"\t\t"p"\n\t\t\t\t\t}\n')
ACF = os.path.join(STEAM, "steamapps/appmanifest_4242.acf")
own("wingame.yaml", WIN + '  branch: "1.2"\n  branch_name: 1.2 - Old\ngame_version:\n  version: "1.2"\n  file: Win.exe\n')
YES = ("--answer", "recipe=yes")
a = run("prepare", "wingame", *YES)
check("Windows, not installed: offers it on the right beta", a.get("ASK_ID") == "steam-setup" and "the Windows version, on the 1.2 version" in a["ASK"], a)
a = run("prepare", "wingame", "--answer", "steam-setup=yes")
check("... and Steam is set up", a.get("STOP_OK") == "1" and "start Win Game once from Steam" in a["STOP"] and '"BetaKey"\t\t"1.2"' in open(ACF).read()
      and "droiddeck-fex" not in open(CFG).read() and '"5"' in open(CFG).read(), a)
os.makedirs(os.path.join(STEAM, "steamapps/common/Win Game"))
check("Steam is still downloading", "not finished downloading" in run("prepare", "wingame").get("STOP", ""))
a_steam_game(4242, "Win Game", {"Win.exe": pe_file((1, 3))})
a = run("prepare", "wingame", "--answer", "steam-setup=no")
check("Windows: the wrong beta, by hand", "choose \"1.2 - Old\"" in a.get("STOP", ""), a)
check("Windows: the wrong beta, offered", "switch Win Game to that version" in run("prepare", "wingame").get("ASK", ""))
a_steam_game(4242, "Win Game", {"Win.exe": pe_file((1, 3))}, branch="1.2")
a = run("prepare", "wingame")
check("the right beta with another version in it", "need version 1.2 of the game" in a.get("STOP", "") and "it is 1.3.0.0" in a["STOP"], a)
win = a_steam_game(4242, "Win Game", {"Win.exe": pe_file((1, 2, 7))}, branch="1.2")
a = run("prepare", "wingame")
check("the right version starts", a.get("PROGRAM", "").endswith("steam/wingame/Win.exe") and "has 1.2.7.0" in a["log"], a)
own("wingame.yaml", WIN + 'game_version:\n  version: "1.3"\n  file: Win.exe\n  how_to_get: Ask Steam for 1.3.\n')
a = run("prepare", "wingame", *YES)
check("on a beta the recipe does not name: back to the normal version", "normal version" in a.get("ASK", ""), a)
a = run("prepare", "wingame", "--answer", "steam-setup=yes")
check("... which takes the beta out", a.get("STOP_OK") == "1" and "BetaKey" not in open(ACF).read(), a)
a_steam_game(4242, "Win Game", {"Win.exe": pe_file((1, 2, 7))})
check("how_to_get is shown", "Ask Steam for 1.3." in run("prepare", "wingame").get("STOP", ""))
own("wingame.yaml", WIN.replace("steam-windows", "steam-linux").replace("Win.exe", "modloader") + "game_version:\n  version: 1.2\n"
    f"mods:\n  - name: M\n    url: https://example.com/M\n    sha256: '{mod('', 'M', {'modloader': elf()})[4]}'\n")
a = run("prepare", "wingame", *YES)
check("the Windows build where the Linux one is needed, though a mod brings the program", "needs the Linux version" in a.get("ASK", ""), a)
a = run("prepare", "wingame", "--answer", "steam-setup=no")
check("... by hand", "choose \"Linux x86 (FEX)\"" in a.get("STOP", "") and "version of Win Game (1.2)" in a["STOP"], a)
run("prepare", "wingame", "--answer", "steam-setup=yes")
check("... set up", "droiddeck-fex" in open(CFG).read())

# ---- the same game from another shop
OWN = WIN + """own_copy:
  name: Win Game
  program: bin/Win.exe
  message: GOG has it.
game_version:
  version: "1.2"
  file: data.txt
  contains: v1.2
files:
  - write: "{copy}/room.ini"
    when: always
    text: "{address}"
start:
  arguments: [-slot, "{slot}"]
"""
own("wingame.yaml", OWN)
shutil.rmtree(win)
a = run("prepare", "wingame", *YES)
check("not in Steam: both ways are offered", "Without Steam" in a.get("ASK", "") and "GOG has it." in a["ASK"] and "version 1.2" in a["ASK"], a)
mine = os.path.join(SHARED, "roms/win game")
put(mine + "/Win Game/bin/Win.exe", pe_file())
put(mine + "/Win Game/data.txt", "v1.2")
before = tree(mine)
a = run("prepare", "wingame", slot="A\nB")
c = os.path.join(BASE, "games/wingame")
check("a folder in roms is used, without Steam", a.get("PROGRAM") == c + "/bin/Win.exe" and open(c + "/room.ini").read() == "archipelago.gg:12345"
      and a["ARG"] == ["-slot", "A B"] and a["USER"].endswith("compatdata/4242/pfx/drive_c/users/steamuser"), a)
check("the player's folder is not changed", tree(mine) == before)
check("the copy is kept", "up to date" in run("prepare", "wingame")["log"])
put(mine + "/Win Game/data.txt", "v1.3")
a = run("prepare", "wingame")
check("another version in roms", "need version 1.2" in a.get("STOP", "") and "Replace win game in Droidipelago/roms" in a["STOP"]
      and "Steam copy instead" in a["STOP"], a)
shutil.rmtree(mine)
put(os.path.join(SHARED, "roms/WIN GAME.ZIP"), a_zip({"Win Game/bin/Win.exe": pe_file(), "Win Game/data.txt": "v1.2"}))
a = run("prepare", "wingame")
check("a zip in roms is used", a.get("PROGRAM") == c + "/bin/Win.exe" and "WIN GAME.ZIP" in a["log"], a)
put(os.path.join(SHARED, "roms/WIN GAME.ZIP"), a_zip({"run": elf()}))
a = run("prepare", "wingame")
check("the Linux version in a zip where Windows is needed", "needs the Windows version" in a.get("STOP", "") and "It is the Linux version" in a["STOP"], a)
os.remove(os.path.join(SHARED, "roms/WIN GAME.ZIP"))
check("ROM= names a copy that is not there", "ROM= line names other" in run("find", "wingame", rom="other").get("STOP", ""))
own("wingame.yaml", OWN.replace("steam-windows", "steam-linux"))
put(mine + "/bin/Win.exe", elf())
check("a loose Linux folder: zip it", "one zip file instead" in run("find", "wingame").get("STOP", ""))
shutil.rmtree(mine)

# ---- a Windows game that Steam does not know
DOWNLOADS["https://example.com/free.zip"] = free = a_zip({"Free.exe": pe_file(), "AP.json": "{}"})
FREE = f"recipe: 1\nname: Free\nkind: windows-download\ndownload:\n  url: https://example.com/free.zip\n  sha256: {sha(free)}\nprogram: Free.exe\n"
own("free.yaml", FREE + "files:\n  - update_json: '{copy}/AP.json'\n    set: {server: '{address}'}\n"
    "  - write: '{windows_user}/AppData/x.txt'\n    text: x\n")
a, f = run("prepare", "free", *YES), run("find", "free")
check("windows-download: copy, settings and a prefix of its own", a.get("PROGRAM", "").endswith("games/free/Free.exe") and
      2 ** 31 <= int(f["APPID"]) < 2 ** 32 and f"compatdata/{f['APPID']}/pfx" in a["USER"] and os.path.isfile(a["USER"] + "/AppData/x.txt"), (a, f))
os.environ["AP_PROTON_PID"] = ""
check("windows-download: outside DroidDeck", "is a game for Windows" in run("find", "free").get("STOP", ""))
os.environ["AP_PROTON_PID"] = "1"

# ---- a game that needs Steam: Steam starts Droidipelago's copy (steam_wrap.sh, below)
NEEDS = WIN + "  needs_steam: yes\nown_copy:\n  name: Win Game\ntell_player: Press Archipelago.\n" + \
    f"mods:\n  - name: M\n    url: https://example.com/a/mod%40b.js\n    sha256: '{sha(b'js')}'\n    unpack: no\n    into: mods\n" + \
    "files:\n  - write: '{copy}/room.ini'\n    text: '{slot}'\nstart:\n  arguments: ['-slot', '{slot}']\n"
DOWNLOADS["https://example.com/a/mod%40b.js"] = b"js"
own("wingame.yaml", NEEDS)
win = a_steam_game(4242, "Win Game", {"Win.exe": pe_file(), "other/Launcher.exe": pe_file()})
check("needs_steam: never started", "has not been started on this device yet" in run("prepare", "wingame", *YES).get("STOP", ""))
os.makedirs(os.path.join(STEAM, "steamapps/compatdata/4242/pfx/drive_c/users/steamuser"))
a = run("prepare", "wingame")
check("needs_steam: asks for the launch option", a.get("ASK_ID") == "launch-option", a)
a = run("prepare", "wingame", "--answer", "launch-option=yes")
c = os.path.join(BASE, "steam/wingame")
check("needs_steam: ready", run("find", "wingame")["STARTS"] == "steam" and a.get("PROGRAM") == c + "/Win.exe" and a["GAMEDIR"] == win
      and a["TELL"] == "Press Archipelago." and a["ARG"] == ["-slot", "Some Player"], a)
os.environ["AP_PROTON_PID"] = ""                       # (the launcher stops the Proton starter for a game Steam starts)
check("needs_steam: prepared without the Proton starter", run("prepare", "wingame").get("PROGRAM") == c + "/Win.exe")
os.environ["AP_PROTON_PID"] = "1"
check("a mod that stays one file", open(c + "/mods/mod@b.js").read() == "js" and "-> mods/mod@b.js" in a["log"], a)
put(os.path.join(SHARED, "roms/Win Game/Win.exe"), pe_file())
check("needs_steam does not hold for a copy from another shop", run("find", "wingame")["STARTS"] == "")
shutil.rmtree(os.path.join(SHARED, "roms/Win Game"))
a_steam_game(99, "Locked", {"Locked.exe": pe})
shutil.rmtree(os.path.join(STEAM, "steamapps/common/Locked/EasyAntiCheat"))
a = run("prepare", "locked")
check("Steam's copy protection: what the recipe needs", "needs_steam: yes" in a.get("STOP", ""), a)

# steam_wrap.sh with stand-ins for FEX, the runtime's Python, Proton and the game
RTW = os.path.join(W, "wrap/runtime")
shutil.copy(os.path.join(FILES, "steam_wrap.sh"), put(os.path.join(RTW, "steam_wrap.sh"), ""))
os.chmod(os.path.join(RTW, "steam_wrap.sh"), 0o755)
fex = put(os.path.join(W, "wrap/fex"), '#!/bin/bash\nwhile [ "$1" != -- ]; do shift; done; shift\nprintf "%s|" "$AP_SLOT" "${@:2}" >> "' + W
          + '/wrap/client"\nexec sleep 60\n', 0o755)
put(os.path.join(RTW, "runtime/python/bin/python3"), "#!/bin/sh\n", 0o755)
os.makedirs(os.path.join(RTW, "archipelago"))
os.makedirs(os.path.join(W, "wrap/logs"))
proton = put(os.path.join(W, "wrap/proton"), '#!/bin/bash\n{ pwd; printf "%s\\n" "$@"; } > "' + W + '/wrap/game"\nsleep 1\nexit 7\n', 0o755)


def wrapped(client="text", component="", program=c + "/Win.exe", command=(win + "/other/Launcher.exe", "-steam")):
    for n in ("client", "game"):
        if os.path.exists(os.path.join(W, "wrap", n)):
            os.remove(os.path.join(W, "wrap", n))
    put(os.path.join(W, "wrap/steam/wingame.request"), "".join(f"{k}={v}\n" for k, v in (
        ("CLIENT", client), ("SERVER", "a.gg:1"), ("SLOT", "Some Player"), ("PASSWORD", ""), ("LOGS", W + "/wrap/logs"), ("PFXUSER", W),
        ("GAMEDIR", win), ("COPYTO", ""), ("MADE", int(time.time())), ("COMPONENT", component), ("PROGRAM", program), ("ARG", "-slot"),
        ("ARG", "$(x) y"))))
    rc = subprocess.run([os.path.join(RTW, "steam_wrap.sh"), "wingame", proton, "waitforexitandrun", *command], timeout=60,
                        env={**os.environ, "AP_TEST_FEXRUN": fex}).returncode
    return rc, *(open(os.path.join(W, "wrap", n)).read() if os.path.exists(os.path.join(W, "wrap", n)) else "" for n in ("game", "client"))


rc_, game, client = wrapped()
check("steam_wrap: Steam starts the copy, in its folder, with the recipe's arguments", rc_ == 7 and game.split("\n")[:-1] ==
      [c, "waitforexitandrun", c + "/Win.exe", "-steam", "-slot", "$(x) y"], (rc_, game))
check("steam_wrap: the text client beside it", client.startswith("Some Player|CommonClient.py|--connect|a.gg:1|--nogui|"), client)
check("steam_wrap: a component of the world", "run_client.py|--component|My Client|--connect" in wrapped("component", "My Client")[2])
rc_, game, client = wrapped(client="wargroove", program="")
check("steam_wrap: a steam-starts game as before", win + "/other/Launcher.exe" in game and c not in game and f"proton_client.py|wargroove|{W}|{win}|--connect" in client, (game, client))
put(os.path.join(W, "wrap/fex"), open(fex).read().replace("sleep 60", "true"), 0o755)
rc_, game, client = wrapped(command=("/nowhere/Game.exe",))
check("steam_wrap: no program to replace gives a message, not the unmodded game", rc_ == 1 and not game and "msgbox.py" in client, (rc_, game, client))
subprocess.run([os.path.join(RTW, "steam_wrap.sh"), "wingame", proton, "run", win + "/Win.exe"], timeout=60, env={**os.environ, "AP_TEST_FEXRUN": fex})
check("steam_wrap: started from Steam itself, the game is the normal one", win + "/Win.exe" in open(W + "/wrap/game").read())

# ---- separate_saves: the copy gets a Wine prefix of its own, so Steam's saves and settings folder stay out of it
own("wingame.yaml", WIN + "  separate_saves: yes\nfiles:\n  - link: '{windows_user}/AppData/m'\n    to: '{copy}/Win.exe'\n")
a_steam_game(4242, "Win Game", {"Win.exe": pe_file()})
f, a = run("find", "wingame"), run("prepare", "wingame", *YES)
check("separate_saves: steam_appid.txt in the copy, not in Steam's folder", open(os.path.join(BASE, "steam/wingame/steam_appid.txt")).read()
      == "4242" and not os.path.exists(os.path.join(STEAM, "steamapps/common/Win Game/steam_appid.txt")))
check("separate_saves: a prefix of its own, and the link goes there", 2 ** 31 <= int(f["APPID"]) < 2 ** 32
      and f"compatdata/{f['APPID']}/pfx" in a.get("USER", "") and os.path.islink(a["USER"] + "/AppData/m")
      and not os.path.lexists(os.path.join(STEAM, "steamapps/compatdata/4242/pfx/drive_c/users/steamuser/AppData/m")), (f, a))
for text, words in ((WIN + "  separate_saves: yes\n  needs_steam: yes\n", "Steam decides"),
                    (WIN.replace("steam-windows", "steam-linux") + "  separate_saves: yes\n", "only works for a game's Windows")):
    check(f"refused: separate_saves ({words})", any(words in t for _, t in wrong(text)), wrong(text))

# ---- OpenTTD's recipe: the room changes in archipelago.cfg, and what the game added to the file stays
DOWNLOADS["https://example.com/ottd.zip"] = ottd = a_zip({"openttd-x/openttd": elf()})
text = open(os.path.join(FILES, "recipes/openttd.yaml"), encoding="utf-8").read()
text = re.sub(r"(?m)^also:.*\n", "", re.sub(r"url: \S+", "url: https://example.com/ottd.zip", re.sub(r"sha256: \w+", f"sha256: {sha(ottd)}", text)))
own("ottd2.yaml", text)
a = run("prepare", "ottd2", *YES, slot="First")
cfg = os.path.join(os.path.dirname(a["ARG"][1]), "archipelago.cfg")
check("OpenTTD: the settings, and -c", a["ARG"][0] == "-c" and open(cfg).read() == "[archipelago]\nserver = archipelago.gg:12345\nslot = First\npassword = \n"
      and "fullscreen = true" in open(a["ARG"][1]).read(), (a, open(cfg).read()))
put(cfg, open(cfg).read().replace("password = \n", "password = old\nuuid = 0123abcd\n"))
run("prepare", "ottd2", slot="Second", password="pw", server="other.example:38281")
check("OpenTTD: a new room changes the three values, and the game's own id stays", open(cfg).read() ==
      "[archipelago]\nserver = other.example:38281\nslot = Second\npassword = pw\nuuid = 0123abcd\n", open(cfg).read())

# ---- the shipped One Step From Eden and Caves of Qud, with made-up copies of the games and mods
lock([mod("cavesofqud", "Archipelago", {"CavesOfQudArchipelagoRandomizer/manifest.json": "{}"})])
a_steam_game(333640, "Caves of Qud", {"CoQ.exe": pe_file(), "CoQ_Data/x": "x"})
a = run("prepare", "cavesofqud")
m = os.path.join(a.get("USER", "?"), "AppData/LocalLow/Freehold Games/CavesOfQud/Mods/CavesOfQudArchipelagoRandomizer")
check("Caves of Qud: the mod is linked in the copy's own settings folder only", os.path.isfile(m + "/manifest.json")
      and "/compatdata/333640/" not in a["USER"], a)
lock([mod("onestepfromeden", "Archipelago", {"OSFE_Data/Managed/AP.dll": "ap", "OSFE_Data/StreamingAssets/Mods/osfe_archi/a.dll": "a"})])
osfe = a_steam_game(960690, "One Step From Eden", {"OSFE.exe": pe_file(), "OSFE_Data/Managed/Assembly-CSharp.dll": "game",
                                                  "OSFE_Data/StreamingAssets/Mods/readme.txt": "r"})
a = run("prepare", "onestepfromeden")
c = os.path.join(BASE, "steam/onestepfromeden")
check("One Step From Eden: the mod in real copies of the folders the game changes, and saves of its own", a.get("PROGRAM") == c + "/OSFE.exe"
      and open(c + "/OSFE_Data/Managed/AP.dll").read() == "ap" and not os.path.islink(c + "/OSFE_Data/Managed/Assembly-CSharp.dll")
      and os.path.isfile(c + "/OSFE_Data/StreamingAssets/Mods/osfe_archi/a.dll") and "/compatdata/960690/" not in a["USER"]
      and not os.path.exists(osfe + "/OSFE_Data/Managed/AP.dll"), a)

# ---- a patch and a client from an .apworld the player added
gm = a_steam_game(77, "Gm", {"Gm.exe": pe_file(), "data.win": data_win})
GM = f"recipe: 1\nname: Gm\nkind: steam-windows\nsteam:\n  app_id: 77\n  program: Gm.exe\npatches:\n  - file: data.win\n" \
     f"    with: gm/data/patch.bsdiff\n    original_sha256: {sha(data_win)}\nworld:\n  file: gm\n  version: 2.x\nclient:\n  component: Gm Client\n"
own("gm.yaml", GM)
a = run("prepare", "gm", *YES)
check("a patch whose .apworld is missing", "needs the file gm.apworld" in a.get("STOP", "") and "newer" not in a["STOP"], a)
put(os.path.join(SHARED, "apworlds/GM.apworld"), a_zip({"gm/data/x": "x", "gm/archipelago.json": '{"world_version": "2.1.0"}'}))
check("an .apworld without the patch", "has no data/patch.bsdiff in it" in run("prepare", "gm").get("STOP", ""))
put(os.path.join(SHARED, "apworlds/GM.apworld"), a_zip({"gm/data/patch.bsdiff": bsdiff4.diff(data_win, b"patched"),
                                                       "gm/archipelago.json": '{"world_version": "2.1.0"}'}))
a = run("prepare", "gm")
check("a patch from an added .apworld", a.get("PROGRAM") and open(BASE + "/steam/gm/data.win", "rb").read() == b"patched"
      and "the one here is 2.1.0" in a["log"] and "may not work" not in a["log"], a)
own("gm.yaml", GM.replace("2.x", "3"))
a = run("prepare", "gm", *YES, "--check", name="gm")
check("another version of the world is said, not refused", a.get("STOP_TITLE") == "Ready to try" and "May not work: this recipe is made for version 3" in a["STOP"], a)
check("a game file named like the game does not hide file names in the report", "<name>" not in
      open(os.path.join(SHARED, "logs/gm/recipe-check.txt")).read())

# ---- recipe.py on the command line
def line(*args, net=None):
    """(exit code, what it printed). net: {address: bytes} in place of the internet."""
    real, recipe.fetch = recipe.fetch, lambda url, out=None: ((out.write(net[url]) if out else 0), (sha(net[url]), len(net[url])))[1]
    out, sys.stdout = sys.stdout, io.StringIO()
    try:
        return recipe.main(list(args)), sys.stdout.getvalue()
    finally:
        recipe.fetch, sys.stdout = real, out


R = os.path.join(W, "r.yaml")
put(R, WIN + f"mods:\n  - name: M\n    url: https://example.com/m.zip\n    sha256: '{sha(b'js')}'\n")
os.makedirs(os.path.join(W, "empty"))
code, text = line("check", R, "--game-folder", os.path.join(W, "empty"))
check("checker: an empty folder is not fine", "Win.exe is not in the game's folder" in text and "Nothing speaks against" not in text, text)
code, text = line("check", R, "--download", net={"https://example.com/m.zip": b"js"})
check("checker: a mod that is no zip", code == 1 and "CANNOT WORK: this mod is not a .zip" in text, text)
code, text = line("check", R, "--game-folder", V)
check("checker: the Linux version where Windows is needed", code == 1 and "this is the game's Linux version" in text, text)
two = a_zip({"top/a.dll": "x", "top/b/c": "y"})
for keep, words in (("no", "goes into Mods: a.dll, b/"), ("yes", "goes into Mods: top/")):
    put(R, WIN + f"mods:\n  - name: M\n    url: https://example.com/m.zip\n    sha256: {sha(two)}\n    into: Mods\n    keep_top_folder: {keep}\n")
    text = line("check", R, "--download", net={"https://example.com/m.zip": two})[1]
    check(f"checker: says where a mod goes (keep_top_folder: {keep})", words in text, text)
for data, program, words in ((a_zip({"x/run": pe_file()}), "run", "is a Windows program. Use  kind: windows-download"),
                             (a_zip({"x/run.sh": "x"}), "run", "run is not in it. It has: run.sh"), (b"#!", "run", "not a .zip or tar"),
                             (a_zip({"x/run": elf()}), "run", "fine: run is in it")):
    put(R, GOOD.replace("0" * 64, sha(data)))
    text = line("check", R, "--download", net={"https://example.com/a.zip": data})[1]
    check(f"checker: looks inside a download: {words}", words in text, text)
put(R, GOOD)
code, text = line("check", R)
check("checker: a placeholder checksum", code == 1 and "placeholder" in text, text)
code, text = line("sha256", R)
check("checker: the checksum of a file", code == 0 and text == f"sha256: {sha(GOOD.encode())}\n", text)
check("checker: http and a missing file are explained", "https://" in line("sha256", "http://x/y")[1] and "could not be read" in line("sha256", "/no")[1])

# ---------------------------------------------------------------- the games in the runtime
for prog in ("meritous/meritous", "apdoom/crispy-doom", "apdoom/crispy-heretic", "v6ap/VVVVVV", "aquaria/aquaria_randomizer"):
    put(os.path.join(APP, prog), elf(), 0o755)
a = run("prepare", "meritous", server="wss://archipelago.gg:12345", name="Mer")
j = json.load(open(f"{BASE}/Mer/meritous/meritous-ap.json"))
check("Meritous: its settings", j == {"ap-enable": True, "server": "wss://archipelago.gg", "port": 12345, "password": None,
                                      "slotname": "Some Player"}, j)
a = run("prepare", "doom", password="pw", name="Doom")
g = f"{BASE}/Doom/game"
check("DOOM: command", a["ARG"] == ["-iwad", f"{SHARED}/roms/doom.wad", "-config", g + "/default.cfg", "-extraconfig", g + "/extra.cfg", "-game",
      "doom", "-apserver", "archipelago.gg:12345", "-applayer", "Some Player", "-password", "pw"], a)
check("DOOM: pad settings in both files", open(g + "/default.cfg").read() == open(g + "/extra.cfg").read() and
      open(g + "/extra.cfg").read().startswith("use_joystick 1\n") and open(g + "/extra.cfg").read().endswith("joyb_invright 14\n"))
put(os.path.join(SHARED, "roms/vvvvvv/DATA.ZIP"), "x")
check("VVVVVV: data.zip in its own folder, any case", run("prepare", "v6", name="V")["ARG"][3].endswith("roms/vvvvvv/DATA.ZIP"))
for n in ("Data/x", "GFX/y", "cacert.pem"):
    put(os.path.join(SHARED, "roms/aquaria", n), "x")
XML = '<ScreenMode resx="800" resy="600" bits="32" full="0" />\n<Bloom on="1" />\n<JoystickEnabled on="0" />\n'
put(os.path.join(APP, "aquaria/usersettings.xml"), XML)
a = run("prepare", "aquaria", name="Aq")
us = os.path.expanduser("~/.Aquaria_Randomizer/preferences/usersettings.xml")
want = XML.replace("800", "1920").replace("600", "1080").replace('full="0"', 'full="1"').replace('Enabled on="0"', 'Enabled on="1"')
check("Aquaria: the screen's own size", open(us).read() == want, open(us).read())
g = f"{BASE}/Aq/game"
check("Aquaria: its folder", os.readlink(g + "/Data").endswith("roms/aquaria/Data") and os.readlink(g + "/cacert.pem") == APP + "/aquaria/cacert.pem")
put(us, XML.replace("600", "700") + "mine")
run("prepare", "aquaria", name="Aq")
check("Aquaria: a size the player chose stays", "700" in open(us).read())
put(us, XML + "mine")
run("prepare", "aquaria", name="Aq")
check("Aquaria: its default size is replaced, other settings stay", open(us).read() == want + "mine", open(us).read())
a = run("prepare", "apquest", server="wss://a:1")
check("APQuest: command", a["PROGRAM"] == "APQuest Client" and a["ARG"] == ["--connect", "wss://a:1", "--name", "Some Player"], a)

shutil.rmtree(W, ignore_errors=True)
print(f"test-recipes: {passed} passed, {failed} failed")
sys.exit(failed)
