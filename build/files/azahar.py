"""3DS games, played in Azahar, the Android 3DS emulator (launch-azahar.sh).

A 3DS randomizer does not change the game file. It makes a "mod", a folder named after the game's title id, which
Azahar lays over the player's own game from load/mods in its user folder. So there are two steps:

- mod(), called by patch_any.py: finds the player's game by the header every 3DS card image has (these worlds give no
  checksum), runs the world's own patcher and keeps the mod as a .zip in the launcher's data folder;
- "install", called by launch.sh at every start: puts that mod into Azahar's user folder, unless it is there already.
  Azahar has room for one mod per game, so this is also what switches between two rooms.

A game whose randomized game only a desktop program can make (Mario & Luigi: Dream Team, made by Pi'illomizer) has
no patch file: a game file names it (GAME=dreamteam), and the player copies the mod made on a computer into
Droidipelago/mods/3ds, as a folder named after the title id or a .zip of it. "find" picks it out, and "install" puts
it in Azahar's folder the same way.

    python azahar.py install <mod .zip or folder> <shared folder> [AZAHAR_FOLDER setting, already resolved] [room]
    python azahar.py find <game file's GAME= value> <mods/3ds folder>
    python azahar.py watch <game> <client log> <state file> <stop file>

"install" prints "folder: ...", "rpc: on|off|unknown", "copying: <MB>" before a large copy, "mod: new|same",
"other room: <room>" when the same mod was put there for another room before, or a line starting with "!! " for the
player. "find" prints "game: <name>", "mod: <path>" and "client: <its names in Archipelago's launcher>", or a "!! "
line.
"watch" keeps the state file up to date while the game is played (see watch()).
"""
import glob
import os
import re
import shutil
import socket
import struct
import sys
import time
import zipfile

import gamecube                               # next to this file: _sources(), the installed worlds' files

RPC_PORT = 45987                              # Azahar's and Citra's "RPC server", UDP
MARK = "droidipelago.txt"                     # in a mod folder: Droidipelago put it there, from this mod
# titles: the title ids the randomizer takes. up / down: what the client logs.
GAMES = {
    "A Link Between Worlds": {
        "titles": ("00040000000EC300",),
        "wanted": "The Legend of Zelda: A Link Between Worlds, the North American (USA) version",
        "up": "Emulator connected!", "down": ("Lost connection to game", "Connecting to game...")},
    # No patch file: the mod is made on a computer (game_file: the GAME= value; find()). Its client is in Pi'illomizer's
    # mldt.apworld, and in mldtclient.apworld, a newer copy of it labelled "Nightly Version" (used first when both are
    # there). The client and the randomizer know the USA and European versions (Japan and Korea have no memory map).
    "Mario and Luigi Dream Team": {
        "titles": ("00040000000D5A00", "00040000000D9000"),
        "wanted": "Mario & Luigi: Dream Team, the North American (USA) or European version",
        "title": "Mario & Luigi: Dream Team", "game_file": "dreamteam",
        "client": ("Mario & Luigi Dream Team Client. Nightly Version", "Mario & Luigi Dream Team Client"),
        "apworld": "mldt.apworld",
        "up": "Emulator connected!", "down": ("Lost connection to game", "Connecting to game...")},
}
# 3DS games that cannot be told by the RPC port in their code. Samus Returns' mod, made by its own patcher, stops
# Azahar 2127.1 at the start of the game (docs/NATIVE-EMULATORS.md).
OTHERS = ("Metroid: Samus Returns",)


def is_3ds(game):
    """Whether this game's client talks to Azahar: one known here, or a world whose code names the RPC port."""
    if game in GAMES or game in OTHERS:
        return True
    quoted = [q + game.encode("utf-8") + q for q in (b'"', b"'")]
    for files in gamecube._sources():
        named = port = False
        try:
            for _, read in files:
                text = read()
                named = named or any(q in text for q in quoted)
                port = port or b"%d" % RPC_PORT in text
        except Exception:                        # a damaged .apworld: patch_any.py reports it
            continue
        if named and port:
            return True
    return False


# ---- the player's game
def card(path):
    """(title id, what is wrong with it) of a 3DS card image; (None, None) when the file is not one."""
    try:
        with open(path, "rb") as f:
            head = f.read(0x200)
            if head[:4] == b"Z3DS":
                return None, "compressed"
            if head[0x100:0x104] != b"NCSD":
                return None, None
            f.seek(struct.unpack("<I", head[0x120:0x124])[0] * 0x200)
            game = f.read(0x200)
    except (OSError, struct.error):
        return None, None
    title = struct.unpack("<Q", head[0x108:0x110])[0]
    if game[0x100:0x104] != b"NCCH":
        return f"{title:016X}", "damaged"
    size = struct.unpack("<I", head[0x124:0x128])[0] * 0x200
    if os.path.getsize(path) < size:
        return f"{title:016X}", "incomplete"
    return f"{title:016X}", None if game[0x18F] & 4 else "encrypted"      # (the "no crypto" flag)


def find_game(game, sources, die):
    info = GAMES[game]
    need = f"your own copy of {info['wanted']}, as a decrypted .3ds or .cci file"
    where = "Put it in the Droidipelago/roms folder, or name the folder it is in with N3DS_FOLDER in settings.conf"
    others, packed = [], []
    for folder in sources:
        for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else [folder]:
            path = os.path.join(folder, f) if f != folder else f
            if not os.path.isfile(path):
                continue
            end = os.path.splitext(f)[1].lower()
            if end in (".3ds", ".cci", ".zcci"):
                title, wrong = card(path)
                print(f"3ds game: {os.path.basename(f)}  {title or '?'}  {wrong or 'ok'}")
                if title in info["titles"]:
                    if wrong is None:
                        return path, title
                    why = {"encrypted": "is encrypted. The randomizer needs a decrypted copy: dump your game again with the "
                                        "decrypted option of your dumping tool",
                           "incomplete": "is incomplete (the file is cut short). Copy it again",
                           "damaged": "is damaged. Copy it again, or dump your game again"}[wrong]
                    die(f"!! {os.path.basename(f)} is the right game, but it {why}. Then start this again.")
                (packed if wrong == "compressed" else others).append(os.path.basename(f))
            elif end in (".cia", ".cxi", ".zcxi", ".app"):
                packed.append(os.path.basename(f))
    looked = ""
    if len(others) > 3:                          # (the folder of all the player's 3DS games)
        looked = f" The {len(others)} other 3DS games there were checked: each is another game, or another region's version."
    elif others:
        looked = (f" {', '.join(others)} {'is' if len(others) == 1 else 'are'} another game, or another region's version, "
                  "which will not do.")
    if packed:
        looked += (f" {', '.join(packed[:3])} cannot be used: the randomizer reads only plain .3ds and .cci files, not .cia or "
                   "compressed ones (.zcci).")
    die(f"!! 3DS game not found for {game}. Needed: {need}. {where}.{looked} Then start this again.")


# ---- making the mod
def mod(patch, meta, rom_setting, sources, outdir, die):
    """Print the lines launch.sh reads and end (through die) with the mod's path, or with a "!!" message.
    rom_setting: the (group, field, type) of the world's setting for the player's game."""
    game = meta["game"]
    if game in GAMES and "game_file" in GAMES[game]:
        die(f"!! {game} has no patch file: its randomized game is made on a computer. See Nintendo 3DS in the player "
            "guide, README.txt.")
    if game not in GAMES:
        die(f"!! {game} is a 3DS game, which Droidipelago cannot play yet. The 3DS games it can play so far are "
            f"{' and '.join(GAMES)}.")
    rom, title = find_game(game, sources, die)
    print(f"base rom: {os.path.basename(rom)} (3DS, {title})", flush=True)
    work = os.path.join(outdir, ".mod")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    if shutil.disk_usage(outdir).free < 400 << 20:
        die("!! There is not enough free space to make the randomized game: about 400 MB is needed. Free up some space, "
            "then start this again.")
    try:                                         # (a window no one could close; the error is raised as well)
        import tkinter.messagebox
        tkinter.messagebox.showerror = lambda *a, **k: None
    except ImportError:
        pass
    final = os.path.join(outdir, os.path.splitext(os.path.basename(patch))[0] + ".zip")
    try:
        from worlds.Files import AutoPatchRegister
        group, field, rom_type = rom_setting
        setattr(group, field, rom_type(rom))
        made = os.path.join(work, "made")
        AutoPatchRegister.get_handler(patch)(patch).patch(made)
        if os.path.isfile(made):                 # A Link Between Worlds makes a .zip; other worlds the folder itself
            with zipfile.ZipFile(made) as z:
                z.extractall(os.path.join(work, "mod"))
            made = os.path.join(work, "mod")
        if not os.path.isdir(os.path.join(made, title)):
            raise ValueError(f"the patcher made no {title} folder: {os.listdir(made)}")
        with zipfile.ZipFile(final + ".part", "w", zipfile.ZIP_STORED) as z:
            for root, _, files in os.walk(os.path.join(made, title)):
                for f in files:
                    path = os.path.join(root, f)
                    z.write(path, os.path.relpath(path, made))
        os.replace(final + ".part", final)
    except BaseException as exc:                 # (the patchers' own errors are not all Exceptions)
        import traceback
        traceback.print_exc()
        why = " ".join(str(exc).split())[:300]
        if "version of the apworld" in why:
            why += " (Ask whoever generated the multiworld for the .apworld they used, and put it in Droidipelago/apworlds.)"
        die(f"!! The randomized game could not be made from {os.path.basename(rom)}: {why or type(exc).__name__}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
        cleanup()
    print("emulator: azahar")
    die(final, 0)


def cleanup():
    """Remove what A Link Between Worlds' .apworld unpacks for itself at each start (about 75 MB) and removes only
    when Python ends normally, which patch_any.py does not (launch.sh does the same for what a stopped client left)."""
    import tempfile
    for folder in glob.glob(os.path.join(glob.escape(tempfile.gettempdir()), "albwrandomizer*")):
        shutil.rmtree(folder, ignore_errors=True)


# ---- a mod made on a computer, in Droidipelago/mods/3ds
def find(name, mods):
    """The mod for the game a game file names (GAME=): a folder named after the title id, or a .zip of it, in mods.
    Pi'illomizer names the folder <title id>-ap0x0 when one of that name is there already: that is taken too."""
    game, info = next(((g, i) for g, i in GAMES.items() if i.get("game_file") == name), (None, None))
    if not game:
        return f"!! GAME={name} is not a 3DS game Droidipelago knows."
    print(f"game: {game}")
    title = info["title"]
    found = []
    for entry in sorted(os.listdir(mods)) if os.path.isdir(mods) else []:
        stem, end = os.path.splitext(entry)
        if end.lower() != ".zip":
            stem = entry
        for t in info["titles"]:
            if stem.upper() == t or stem.upper().startswith(t + "-"):
                path = os.path.join(mods, entry)
                found.append((stem.upper() == t, os.path.getmtime(path), path, t))
    for _, _, path, _ in found:
        print(f"candidate: {os.path.basename(path)}")
    if not found:
        return (f"!! The randomized game for {title} was not found. It is made on a computer with Pi'illomizer, from this "
                "room's .bin file. Copy the folder it makes, named " + " or ".join(info["titles"]) + ", into "
                "Droidipelago/mods/3ds (a .zip of the folder will do too). The player guide, README.txt, tells how "
                "(Nintendo 3DS). Then start this again.")
    found.sort(reverse=True)                     # (the folder with the exact name first, then the newest)
    path = found[0][2]
    if os.path.isdir(path) and not has_mod(path):
        return (f"!! {os.path.basename(path)} in Droidipelago/mods/3ds is not a whole mod: it should hold the folders "
                "RomFS and ExeFS that Pi'illomizer made. Copy the whole folder again, then start this again.")
    if not any(info["client"][-1].encode() in read() for files in gamecube._sources() for n, read in files
               if n.endswith("__init__.py")):
        return (f"!! {title}'s Archipelago client is not installed. Put {info['apworld']}, from Pi'illomizer's download, "
                "in the Droidipelago/apworlds folder, then start this again.")
    print(f"mod: {path}")
    print(f"client: {'|'.join(info['client'])}")
    return None


def has_mod(folder):
    """Whether a folder holds a mod's romfs or exefs folder (any case), or code.bin."""
    return any(e.lower() in ("romfs", "exefs", "code.bin") for e in os.listdir(folder))


def lower_parts(mod):
    """Azahar looks for romfs and exefs in lower case. Pi'illomizer writes RomFS and ExeFS, which Windows does not mind
    and Azahar for Android may well (it reads its folder through Android's document storage)."""
    for e in os.listdir(mod):
        if e.lower() in ("romfs", "exefs") and e != e.lower():
            os.rename(os.path.join(mod, e), os.path.join(mod, e + ".tmp"))
            os.rename(os.path.join(mod, e + ".tmp"), os.path.join(mod, e.lower()))


def source_stamp(made):
    """What tells one mod from another: for a folder its files' number, total size and newest change."""
    if not os.path.isdir(made):
        return f"{os.path.basename(made)} {os.path.getsize(made)} {os.stat(made).st_mtime_ns}"
    count = size = newest = 0
    for root, _, files in os.walk(made):
        for f in files:
            st = os.stat(os.path.join(root, f))
            count, size, newest = count + 1, size + st.st_size, max(newest, st.st_mtime_ns)
    return f"{os.path.basename(made)} {count} {size} {newest}"


# ---- Azahar's user folder: the one the player chose when Azahar was first opened, anywhere in shared storage
def user_folders(shared):
    """Azahar's user folders found in shared storage, the one used last first."""
    roots = [os.path.dirname(os.path.realpath(shared)), "/storage/emulated/0", "/sdcard", "/root/Storage",
             *glob.glob("/storage/*-*")]
    found = {}
    for root in roots:
        for depth in ("", "*", "*/*"):
            for config in glob.glob(os.path.join(glob.escape(root), depth, "config", "config.ini")):
                folder = os.path.dirname(os.path.dirname(config))
                if "/Android/" in folder + "/" or not is_user_folder(folder):
                    continue
                log = os.path.join(folder, "log", "azahar_log.txt")       # (an old Citra or Lime3DS folder has none)
                try:
                    st = os.stat(config)
                    found.setdefault((st.st_dev, st.st_ino),
                                     (os.path.exists(log), os.path.getmtime(log if os.path.exists(log) else config), folder))
                except OSError:
                    continue
    return [f for _, _, f in sorted(found.values(), reverse=True)]


def is_user_folder(folder):
    # (Azahar for Android makes config, gpu_drivers and log at once; nand and sdmc only when they are first needed)
    return (os.path.isfile(os.path.join(folder, "config", "config.ini"))
            and any(os.path.isdir(os.path.join(folder, d)) for d in ("gpu_drivers", "nand", "sysdata", "sdmc")))


def rpc_switch(folder):
    """"on" or "off" as Azahar's settings file has it; "unknown" when it cannot be read."""
    try:
        with open(os.path.join(folder, "config", "config.ini"), encoding="utf-8", errors="replace") as f:
            values = re.findall(r"^[ \t]*enable_rpc_server[ \t]*=[ \t]*(\S*)", f.read(), re.M)
    except OSError:
        return "unknown"
    # (a setting never touched is there with no value on Android)
    return "on" if values and values[-1].lower() in ("1", "true") else "off"          # (off is Azahar's default)


def install(made, shared, folder="", room=""):
    if folder:
        if not is_user_folder(folder):
            return ("!! The folder AZAHAR_FOLDER names is not Azahar's user folder. That is the folder you chose when you first "
                    "opened Azahar; it has folders named config and log in it. Correct the line in settings.conf, or "
                    "remove it to let Droidipelago look for the folder.")
    else:
        folders = user_folders(shared)
        for f in folders:
            print(f"azahar folder: {f}")
        if not folders:
            return ("!! Azahar's user folder was not found. This game is played in Azahar, the Android 3DS emulator. Install "
                    "Azahar and open it once: it asks you to choose a user folder. Make a new folder for it in the handheld's "
                    "internal storage, named azahar. If you have done that already, put its place in "
                    "Droidipelago/settings.conf, such as  AZAHAR_FOLDER=azahar . Then start this again.")
        folder = folders[0]
    print(f"folder: {folder}")
    print(f"rpc: {rpc_switch(folder)}")
    stamp = source_stamp(made)
    if os.path.isdir(made):                      # a mod made on a computer, as a folder (find())
        title = os.path.basename(made).upper()[:16]
        need = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(made) for f in fs) + (32 << 20)
        z = None
    else:
        z = zipfile.ZipFile(made)
        names = [n for n in z.namelist() if not n.endswith("/")]
        top = {n.split("/")[0] for n in names}
        # (A Link Between Worlds' patcher puts the title id folder in the .zip; a player's .zip of a mod folder may
        # have it under another name, or hold romfs and exefs at the top.)
        first = top.pop() if len(top) == 1 and all("/" in n for n in names) else ""
        first = "" if first.lower() in ("romfs", "exefs") else first
        title = (first or os.path.splitext(os.path.basename(made))[0]).upper()[:16]
        need = sum(i.file_size for i in z.infolist()) + (32 << 20)
    mods = folder
    for part in ("load", "mods"):
        mods = os.path.join(mods, part)
        if not os.path.isdir(mods):
            os.mkdir(mods)
    target = os.path.join(mods, title)
    note = os.path.join(target, MARK)
    try:
        with open(note, encoding="utf-8") as f:
            ours = f.read()
    except OSError:
        ours = None
    if ours is not None and f"\n{stamp}\n" in ours:
        was = re.findall(r"^room: (.*)$", ours, re.M)
        if room and was and was[-1] != room:
            print(f"other room: {was[-1]}")          # (said once: the room it is for now is noted)
            with open(note, "a", encoding="utf-8", newline="\n") as f:
                f.write(f"room: {room}\n")
        print("mod: same")
        return None
    if shutil.disk_usage(folder).free < need:
        return (f"!! There is not enough free space for the randomized game: it needs {need >> 20} MB in Azahar's folder. "
                "Free up some space, then start this again.")
    new = target + ".new"
    shutil.rmtree(new, ignore_errors=True)
    if need > 100 << 20:
        print(f"copying: {need >> 20}", flush=True)
    if z is None:
        shutil.copytree(made, os.path.join(new, title))
    else:
        with z:
            if first:
                z.extractall(new)
                if first != title:
                    os.rename(os.path.join(new, first), os.path.join(new, title))
            else:
                z.extractall(os.path.join(new, title))
    lower_parts(os.path.join(new, title))
    with open(os.path.join(new, title, MARK), "w", encoding="utf-8", newline="\n") as f:
        f.write("Made by Droidipelago (unofficial): the randomized game of one Archipelago room, which Azahar plays in place of\n"
                f"your own copy. Delete this folder ({title}) to play your own copy without Archipelago.\n{stamp}\n"
                + (f"room: {room}\n" if room else ""))
    if ours is not None:
        shutil.rmtree(target)
    elif os.path.isdir(target):                  # a mod of the player's own: kept, under a name Azahar does not read
        n = 1
        while os.path.exists(f"{target}.kept{n}"):
            n += 1
        os.rename(target, f"{target}.kept{n}")
        print(f"kept: {title}.kept{n}")
    os.rename(os.path.join(new, title), target)
    os.rmdir(new)
    print("mod: new")
    return None


# ---- memory, before the game starts
def _memory():
    """(free, available) memory in MB; (0, 0) when it cannot be read."""
    try:
        with open("/proc/meminfo") as f:
            kb = {line.split(":")[0]: int(line.split()[1]) for line in f}
        return kb["MemFree"] >> 10, kb["MemAvailable"] >> 10
    except (OSError, KeyError, ValueError, IndexError):
        return 0, 0


def make_room(want=1300, keep=1800, step=8):
    """Have about `want` MB of memory free, not just available, when Azahar starts the game.

    Azahar takes about a GB within two seconds. Just after Droidipelago's own start nearly all memory that is not in
    use holds copies of files, and Android cannot give those up that fast: it closes apps instead, DroidDeck's session
    among them (5 of 6 starts on the Thor, docs/NATIVE-EMULATORS.md). So this takes the memory in small steps, which
    leaves Android the time, and gives it back at once. `keep`: stop while this much is still available."""
    free, available = _memory()
    print(f"memory: {free} MB free, {available} MB available", flush=True)
    held = []
    try:
        while _memory()[0] + len(held) * step < want and _memory()[1] > keep and len(held) * step < 2 * want:
            held.append(b"\1" * (step << 20))                 # (memory counts only once it is written to)
            time.sleep(0.02)
    except MemoryError:
        pass
    took = len(held) * step
    held.clear()
    print(f"memory: {_memory()[0]} MB free now", flush=True)
    return took


# ---- while the game is played
def ask(sock, version, kind, a, b):
    """One request to Azahar's RPC server: the answer's data (may be empty), or None for no answer."""
    ask.id = (getattr(ask, "id", 0) + 1) & 0xFFFFFFFF
    try:
        sock.send(struct.pack("<IIIIII", version, ask.id, kind, 8, a, b))
        while True:
            reply = sock.recv(65536)
            if len(reply) >= 16 and struct.unpack("<III", reply[:12]) == (version, ask.id, kind):
                return reply[16:]
    except OSError:                              # nothing there, or no answer in time
        return None


def running(host="127.0.0.1", port=RPC_PORT):
    """The title ids of the games Azahar is running, as its RPC server tells; None when it does not answer."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(1)
        sock.connect((host, port))
        for version in (2, 1):                   # (2127 and later answer version 1 with nothing)
            data = ask(sock, version, 3, 0, 0x7FFFFFFF)                              # the list of processes
            if data and len(data) >= 4:
                count = min(struct.unpack("<I", data[:4])[0], (len(data) - 4) // 20)
                ids = (struct.unpack("<Q", data[8 + i * 20:16 + i * 20])[0] for i in range(count))
                return [f"{t:016X}" for t in ids if t >> 32 == 0x00040000]          # (not the system's own)
    return None


def watch(game, log, state, stop):
    """Write to the state file, every few seconds: "up" (the client reached the game), "unpatched" (it did, and the
    game runs without the mod), "other" (Azahar runs another game), "started" (the right game runs and the client has
    not reached it) or "silent" (Azahar's RPC server does not answer)."""
    info = GAMES[game]
    up, at, unpatched, last = False, 0, False, None
    while not os.path.exists(stop):
        try:
            with open(log, "rb") as f:
                if os.fstat(f.fileno()).st_size < at:                    # the client was started again
                    at, up = 0, False
                f.seek(at)
                text = f.read()
                end = text.rfind(b"\n") + 1
                at += end
                for line in text[:end].decode("utf-8", "replace").splitlines():
                    if info["up"] in line:
                        up, unpatched = True, False
                    elif any(text in line for text in info["down"]):
                        up = False
                    elif "was not patched with" in line:
                        unpatched = True
        except OSError:
            pass
        if up:
            now = "unpatched" if unpatched else "up"
        else:
            titles = running()
            now = ("silent" if titles is None else "started" if set(titles) & set(info["titles"])
                   else "other" if titles else "silent")
        if now != last:
            with open(state + ".new", "w") as f:
                f.write(now + "\n")
            os.replace(state + ".new", state)
            last = now
        time.sleep(5)


if __name__ == "__main__":
    what, args = sys.argv[1], sys.argv[2:]
    if what == "watch":
        make_room()
        watch(*args)
    elif what == "find":
        problem = find(*args)
        if problem:
            print(problem)
            sys.exit(1)
    elif what == "install":
        try:
            problem = install(*args)
        except (OSError, zipfile.BadZipFile) as error:
            print(repr(error))
            problem = ("!! The randomized game could not be put in Azahar's folder: "
                       f"{getattr(error, 'strerror', None) or error}. Close Azahar, then start this again.")
        if problem:
            print(problem)
            sys.exit(1)
