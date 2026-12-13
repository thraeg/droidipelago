"""GameCube discs for games played in Dolphin, the Android GameCube emulator (launch-dolphin.sh).

A game is one of these when its Archipelago world talks to Dolphin, which shows in its code: it uses the
`dolphin_memory_engine` module (bridge/dme_shim stands in for it). This is looked up in the world's own files, so
the launcher can ask before anything of Archipelago is loaded:

    python gamecube.py <patch file>        (from the Archipelago folder; exit code 0: a Dolphin game)

patch_any.py calls disc() for such a patch file. The player's original disc is in Droidipelago/roms, and the disc
changed for the room goes to the output folder (Droidipelago/patched_games/gamecube, or GC_FOLDER), as for PS2 games. A disc there
with the patch file's name, made earlier or brought from a computer, is used as it is. Otherwise the world's own
code makes one, in one of the two ways these worlds share, with nothing here that is about one game:

- a patch class registered with Archipelago whose result is a disc (Paper Mario: The Thousand-Year Door, Super Mario
  Sunshine, Luigi's Mansion, Mario Party 7);
- a patch_and_run_game function in the world's client, which takes the patch file, reads the original disc's place
  from the settings, writes the new disc beside the patch file and starts it (Metroid Prime, Battle for Bikini Bottom).

A world that has neither (The Wind Waker, whose discs a separate program makes) needs a disc made on a computer.
"""
import asyncio
import ctypes
import hashlib
import importlib
import importlib.util
import inspect
import json
import logging
import os
import pkgutil
import re
import shutil
import sys
import threading
import traceback
import zipfile

MODULE = b"dolphin_memory_engine"
ENDINGS = (".iso", ".gcm", ".rvz", ".wia", ".gcz", ".ciso")         # what Dolphin opens
GC_MAGIC = b"\xc2\x33\x9f\x3d"                                       # at 0x1C of every GameCube disc


def _sources():
    """The .py files and guides (docs/*.md) of each world, as lists of (name, function that reads it): folders, then
    .apworld files."""
    for folder in ("worlds", "custom_worlds"):
        for entry in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            path = os.path.join(folder, entry)
            if entry.endswith(".apworld"):
                try:
                    z = zipfile.ZipFile(path)
                except (OSError, zipfile.BadZipFile):
                    continue
                yield [(n, lambda z=z, n=n: z.read(n)) for n in z.namelist()
                       if n.endswith((".py", "/archipelago.json")) or ("/docs/" in n and n.endswith(".md"))]
            elif os.path.isfile(os.path.join(path, "__init__.py")):
                docs = os.path.join(path, "docs")
                names = [n for n in sorted(os.listdir(path)) if n.endswith(".py")]
                names += ["docs/" + n for n in (sorted(os.listdir(docs)) if os.path.isdir(docs) else [])
                          if n.endswith(".md")]
                yield [(n, lambda p=os.path.join(path, n): open(p, "rb").read()) for n in names]


def _world_text(game, guides=False):
    """All the Python code (or the guides) of the installed world for this game that talks to Dolphin, or None."""
    quoted = [q + game.encode("utf-8") + q for q in (b'"', b"'")]
    for files in _sources():
        try:
            texts = [read() for n, read in files if not n.endswith(".md")]
        except Exception:                        # a damaged .apworld: patch_any.py reports it
            continue
        if any(MODULE in t for t in texts) and any(q in t for t in texts for q in quoted):
            return b"\n".join([read() for n, read in files if n.endswith(".md")] if guides else texts)
    return None


def core_settings(game):
    """The on/off settings the world's own setup guide gives for Dolphin's [Core] section, as lines for the game's
    settings file: the first such block in its guides. Some games need one: The Thousand-Year Door fails at the start
    with Dolphin's default dual core mode, which is the faster one and right for most games."""
    block = re.search(rb"^```[^\n]*\n(?:[^`]*\n)?\[Core\][ \r]*\n([^`\[]*)", _world_text(game, guides=True) or b"", re.M)
    return [f"{k.decode()} = {v.decode()}" for k, v in
            re.findall(rb"^(\w+)[ \t]*=[ \t]*(True|False)[ \t\r]*$", block[1], re.M)] if block else []


def uses_dolphin(game):
    """Whether the installed world for this game uses dolphin_memory_engine."""
    return _world_text(game) is not None


def header(path):
    """(game id, kind) of a GameCube disc image. Kind is "iso" for a plain, full disc; "nkit", "rvz", "wia", "ciso" or
    "gcz" for the shortened and compressed ones. (None, None) when the file is not one. A .gcz does not show its
    id without unpacking, so that is None."""
    try:
        with open(path, "rb") as f:
            head = f.read(0x210)
            at = 0
            kind = "iso"
            if head[:4] in (b"RVZ\x01", b"WIA\x01"):
                kind, at = head[:3].decode().lower(), 0x58
            elif head[:4] == b"CISO":
                kind = "ciso"
                f.seek(0x8000)
                head = f.read(0x210)
            elif head[:4] == b"\x01\xc0\x0b\xb1":
                return None, "gcz"
    except OSError:
        return None, None
    disc = head[at:at + 0x80]
    if disc[0x1C:0x20] != GC_MAGIC:
        return None, None
    if kind == "iso" and head[0x200:0x204] == b"NKIT":
        kind = "nkit"
    return disc[:6].decode("latin-1"), kind


def disc(patch, meta, world, rom_setting, folders, outdir, die):
    """Print the lines launch.sh reads and end (through die) with the disc's path, or with a "!!" message.
    rom_setting: the (group, field, type) of the world's setting for the original disc, or None."""
    game = meta["game"]
    stem = os.path.splitext(os.path.basename(patch))[0]
    ready = f"in the Droidipelago/patched_games/gamecube folder (or the folder GC_FOLDER names), with the name {stem}.iso"
    for f in sorted(os.listdir(outdir)) if os.path.isdir(outdir) else []:
        name, ending = os.path.splitext(f)
        if name.lower() == stem.lower() and ending.lower() in ENDINGS:
            gid, kind = header(os.path.join(outdir, f))
            if kind == "gcz":
                die(f"!! {f} is in the .gcz format, which Droidipelago cannot read. In Dolphin, hold your finger on the "
                    "game, tap Convert File, choose the format ISO or RVZ, and save it in the same folder. Then start "
                    "this again.")
            if not gid:
                die(f"!! {f} is not a complete GameCube disc. Delete it and start this again, or copy it from your "
                    "computer again if you made it there.")
            print(f"base rom: {f} is there already for this patch file")
            finish(os.path.join(outdir, f), gid, die, game, own=True)

    make = _maker(patch, world)
    if make is None or rom_setting is None:
        die(f"!! {game}'s game disc has to be made on a computer first. Follow the game's setup guide there up to the "
            f"finished disc, and put that {ready}. Then start this again.")
    # Archipelago's released app only warns when a world uses something outdated; run from source it stops the world.
    import Utils
    Utils.deprecate = lambda message, *_a, **_k: print(f"outdated call: {message}")
    group, field, rom_type = rom_setting
    base, note = _original(game, rom_type, patch, folders, ready, die)
    setattr(group, field, rom_type(base))
    need = os.path.getsize(base) + (64 << 20)
    free = shutil.disk_usage(outdir).free
    if free < need:
        die(f"!! There is not enough free space for your game disc. Droidipelago makes a copy of the disc with the room's "
            f"changes, which needs {need / (1 << 30):.1f} GB, and only {free / (1 << 30):.1f} GB is free where it goes (the "
            "Droidipelago/patched_games/gamecube folder, or the folder GC_FOLDER names in settings.conf). Free up some space there, or "
            "set GC_FOLDER to a folder on a card with more room, then start this again.")
    # The worlds write the disc beside the patch file. A copy of the patch file in a folder of its own keeps a disc
    # that is not finished (the app was closed, say) from being taken for a good one later.
    work = os.path.join(outdir, ".making")
    shutil.rmtree(work, ignore_errors=True)
    os.mkdir(work)
    local = os.path.join(work, os.path.basename(patch))
    shutil.copyfile(patch, local)
    print("making the disc", flush=True)
    try:
        with _Memory(os.path.realpath(base), work):
            made = make(local)
        if not (made and os.path.isfile(made)):
            discs = [os.path.join(work, f) for f in os.listdir(work) if f.lower().endswith(ENDINGS)]
            made = max(discs, key=os.path.getmtime, default=None)
        if made is None:
            raise RuntimeError("the game's own patcher wrote no disc")
        gid, _ = header(made)
        if not gid:
            raise RuntimeError("the game's own patcher did not write a GameCube disc")
        final = os.path.join(outdir, stem + os.path.splitext(made)[1].lower())
        os.replace(made, final)
    except BaseException as exc:                 # (a patcher's own errors need not be Exceptions)
        traceback.print_exc(file=sys.stdout)
        shutil.rmtree(work, ignore_errors=True)
        die(f"!! The disc for {game} could not be made from {os.path.basename(base)}: {str(exc).rstrip('.')[:300]}.{note} You can also make "
            f"it on a computer, as the game's setup guide says, and put it {ready}.")
    shutil.rmtree(work, ignore_errors=True)
    finish(final, gid, die, game)


def _original(game, rom_type, patch, folders, ready, die):
    """The player's original disc: one whose game id the world's code names. Returns (path, a note for the message when
    the world then refuses it).

    Two kinds of checksum can be there. Archipelago itself refuses a file that is not in the setting's md5s. The hash
    of a patch class is only for the world's own use, and can be out of date: Paper Mario: The Thousand-Year Door
    lists one that a clean US disc does not have, takes European and Japanese discs too, and checks the program on the
    disc instead. So that one only picks between discs, and the world has the last word."""
    from worlds.Files import AutoPatchRegister

    def texts(sums):
        return [f"{h:032x}" if isinstance(h, int) else h.hex() if isinstance(h, bytes) else str(h).lower()
                for h in sums if h]
    strict = texts(getattr(rom_type, "md5s", []))
    sums = strict or texts([getattr(AutoPatchRegister.get_handler(patch), "hash", None)])
    ids = {i.decode() for i in re.findall(rb"""["'](G[A-Z0-9]{2}[A-Z][A-Z0-9]{2})["']""", _world_text(game) or b"")}
    discs = []
    for folder in folders:
        for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            path = os.path.join(folder, f)
            if f.lower().endswith(ENDINGS) and os.path.isfile(path):
                gid, kind = header(path)
                if kind:
                    discs.append((path, gid, kind))
                    print(f"disc: {f}  {gid or '?'}  {kind}", flush=True)
    why, usable = "", []
    for path, gid, kind in discs:
        name = os.path.basename(path)
        if ids and gid and gid not in ids:
            continue
        if kind == "nkit":
            why += f" {name} is a shortened (NKit) copy, which cannot be used; it has to be the full disc."
        elif kind != "iso":
            why += (f" {name} is compressed. You can convert it on this handheld: in Dolphin, hold your finger on the game, "
                    "tap Convert File, choose the format ISO, and save it in Droidipelago/roms.")
        else:
            usable.append((path, gid))
    chosen, note = None, ""
    if sums and (strict or not ids or len(usable) > 1):              # (reading a whole disc takes a while)
        for path, gid in usable:
            h = hashlib.md5()
            with open(path, "rb") as fh:
                for block in iter(lambda: fh.read(8 << 20), b""):
                    h.update(block)
            print(f"md5 {h.hexdigest()}  {os.path.basename(path)}", flush=True)
            if h.hexdigest() in sums:
                chosen = path, gid
                break
            if strict or not ids:
                why += (f" {os.path.basename(path)} is not the exact version needed: another region or revision, or a "
                        "changed disc.")
    if chosen is None and usable and ids and not strict:
        chosen = usable[0]
        if len(usable) > 1:
            note = " There are several discs of this game in Droidipelago/roms: try with only the right one there."
    if chosen:
        print(f"base rom: {os.path.basename(chosen[0])} (disc {chosen[1]})", flush=True)
        return chosen[0], note
    wanted = getattr(rom_type, "description", None)
    wanted = f" ({wanted})" if wanted and wanted != "a file" else ""
    die(f"!! Disc not found for {game}. Needed in Droidipelago/roms: your own copy of the original GameCube disc{wanted}, as "
        f"a plain .iso file.{why}{f' (Its md5 checksum is {sums[0]}.)' if strict else ''} If you already made this room's "
        f"disc on a computer, put it {ready}.")


def _maker(patch, world):
    """A function that makes the disc from a patch file, beside it, with the world's own code. None if it has none."""
    from worlds.Files import APAutoPatchInterface, AutoPatchRegister
    handler = AutoPatchRegister.get_handler(patch)
    if handler is not None and str(getattr(handler, "result_file_ending", "")).lower() in ENDINGS:
        def registered(path):
            if issubclass(handler, APAutoPatchInterface):
                target = os.path.splitext(path)[0] + handler.result_file_ending
                handler(path).patch(target)
                return target
            return handler().patch(path)         # (Super Mario Sunshine, Luigi's Mansion: takes the patch file)
        return registered

    package = importlib.import_module(".".join(world.__module__.split(".")[:2]))
    for info in pkgutil.iter_modules(package.__path__, package.__name__ + "."):
        try:
            source = importlib.util.find_spec(info.name).loader.get_source(info.name) or ""
        except (AttributeError, ImportError, SyntaxError):
            continue
        if "def patch_and_run_game(" in source:
            return lambda path: _patch_and_run_game(importlib.import_module(info.name), path)
    return None


def _patch_and_run_game(client, patch):
    """Calls the client's function, without the part that starts the game. Returns the disc's path if the client gave
    it to its run_game."""
    ran, errors = [], []

    class Context:                               # stands in for the client's own, which needs a room
        def gui_error(self, title, text):
            errors.append(text)

        def __getattr__(self, name):
            return lambda *a, **k: None

    if hasattr(client, "run_game"):
        if inspect.iscoroutinefunction(client.run_game):
            async def run_game(path, *a, **k):
                ran.append(os.fspath(path))
        else:
            def run_game(path, *a, **k):
                ran.append(os.fspath(path))
        client.run_game = run_game
    function = client.patch_and_run_game
    given = [Context() if p in ("ctx", "context") else patch for p in inspect.signature(function).parameters][:2]
    logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(message)s")

    async def run():
        result = function(*given)
        if inspect.isawaitable(result):
            await result
        await asyncio.sleep(0.1)                 # (Metroid Prime's starts run_game as a task)
    asyncio.run(run())
    if errors:
        raise RuntimeError(str(errors[0]))
    return ran[0] if ran else None


def finish(path, gid, die, game, own=False):
    print(f"game id: {gid or ''}")
    for line in core_settings(game):             # launch-dolphin.sh puts them in the game's settings file
        print(f"dolphin core: {line}")
    print(f"own: {1 if own else 0}")             # a disc that was there already: launch.sh never deletes it
    print("emulator: dolphin")
    die(path, 0)


class _Memory:
    """Keeps a patcher's hold on memory small while it runs. Metroid Prime's maps the whole original disc (1.4 GB) and
    leaves every page it has read in place, and the new disc fills the kernel's write cache; on a handheld with 8 GB,
    Android then stopped DroidDeck for low memory with a third of the disc written (AYN Thor, 11 Dec 2026). A thread
    gives both back every half second: the pages are read from the file again when needed."""

    def __init__(self, source, work):
        self.source, self.work, self.done = source, work, threading.Event()
        try:
            self.madvise = ctypes.CDLL(None, use_errno=True).madvise
            self.madvise.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int)
        except (OSError, AttributeError, TypeError):      # (not Linux)
            self.madvise = None

    def __enter__(self):
        if self.madvise is not None:
            threading.Thread(target=self.loop, daemon=True).start()

    def __exit__(self, *_):
        self.done.set()

    def loop(self):
        while not self.done.wait(0.5):
            try:
                self.release()
            except (OSError, ValueError) as exc:           # (a file that was just renamed, say)
                print(f"could not release memory: {exc!r}")

    def release(self):
        with open("/proc/self/maps") as maps:
            for line in maps:
                part = line.split(None, 5)
                # Only a read-only mapping of the original disc: nothing in it can be lost.
                if (len(part) == 6 and "w" not in part[1]
                        and os.path.basename(part[5].rstrip("\n")) == os.path.basename(self.source)):
                    start, end = (int(x, 16) for x in part[0].split("-"))
                    self.madvise(start, end - start, 4)                      # MADV_DONTNEED
        made = [os.path.join(self.work, f) for f in os.listdir(self.work)]
        for path in (self.source, *(f for f in made if os.path.isfile(f) and os.path.getsize(f) > 16 << 20)):
            fd = os.open(path, os.O_RDONLY if path == self.source else os.O_RDWR)
            try:
                if path != self.source:
                    os.fdatasync(fd)
                os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
            finally:
                os.close(fd)


if __name__ == "__main__":
    try:
        wanted_game = json.loads(zipfile.ZipFile(sys.argv[1]).read("archipelago.json"))["game"]
    except Exception:
        sys.exit(1)
    sys.exit(0 if uses_dolphin(wanted_game) else 1)
