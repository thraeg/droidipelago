"""GameCube discs for games played in Dolphin, the Android GameCube emulator (launch-dolphin.sh).

A game is one of these when its Archipelago world talks to Dolphin, which shows in its code: it uses the
`dolphin_memory_engine` module (bridge/dme_shim stands in for it). This is looked up in the world's own files, so
the launcher can ask before anything of Archipelago is loaded:

    python gamecube.py <patch file>        (from the Archipelago folder; exit code 0: a Dolphin game)

patch_any.py calls disc() for such a patch file. It uses a disc the player already made on a computer, when its
name says it belongs to this patch file (for Metroid Prime its contents can say so too), and otherwise makes one,
for the games it knows how to:

- Metroid Prime (.apmp1): the world's own client has the code (patch_and_run_game in MetroidPrimeClient.py), with
  the patcher, randomprime, inside the .apworld. The client would take the original disc from host.yaml and open
  the result itself, so the same steps are done here one by one.

The Wind Waker's discs are made by a separate program (the Wind Waker AP randomizer build) that is not in the runtime.
"""
import base64
import ctypes
import importlib
import json
import os
import re
import shutil
import struct
import sys
import zipfile

MODULE = b"dolphin_memory_engine"
ENDINGS = (".iso", ".gcm", ".rvz", ".wia", ".gcz", ".ciso")         # what Dolphin opens
PRIME_CONFIG = b"randomprime.json"                                   # on every disc Metroid Prime's patcher made
GC_MAGIC = b"\xc2\x33\x9f\x3d"                                       # at 0x1C of every GameCube disc


def _sources():
    """The .py files of each world, as lists of (name, function that reads it): folders, then .apworld files."""
    for folder in ("worlds", "custom_worlds"):
        for entry in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            path = os.path.join(folder, entry)
            if entry.endswith(".apworld"):
                try:
                    z = zipfile.ZipFile(path)
                except (OSError, zipfile.BadZipFile):
                    continue
                yield [(n, lambda z=z, n=n: z.read(n)) for n in z.namelist()
                       if n.endswith(".py") or n.endswith("/archipelago.json")]
            elif os.path.isfile(os.path.join(path, "__init__.py")):
                yield [(n, lambda p=os.path.join(path, n): open(p, "rb").read())
                       for n in sorted(os.listdir(path)) if n.endswith(".py")]


def uses_dolphin(game):
    """Whether the installed world for this game uses dolphin_memory_engine."""
    quoted = [q + game.encode("utf-8") + q for q in (b'"', b"'")]
    for files in _sources():
        named = imports = False
        try:
            for _, read in files:
                text = read()
                named = named or any(q in text for q in quoted)
                imports = imports or MODULE in text
                if named and imports:
                    return True
        except Exception:                        # a damaged .apworld: patch_any.py reports it
            continue
    return False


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


def disc_file(path, name):
    """The contents of a file on a plain disc, looked up by its name alone; None when it is not there."""
    with open(path, "rb") as f:
        f.seek(0x424)
        offset, size = struct.unpack(">II", f.read(8))
        if not 12 <= size <= 16 << 20:
            return None
        f.seek(offset)
        table = f.read(size)
        count = struct.unpack(">I", table[8:12])[0]
        names = table[count * 12:]
        for at in range(12, min(count * 12, size - 11), 12):
            kind_name, start, length = struct.unpack(">III", table[at:at + 12])
            if kind_name >> 24 == 0 and names[kind_name:].split(b"\0", 1)[0] == name:
                f.seek(start)
                return f.read(min(length, 16 << 20))
    return None


def made_for(patch):
    """What the name of a disc made from this patch file contains: the patch file's own name (Archipelago's clients
    write the disc beside the patch file under its name) and, for The Wind Waker, AP_<seed>_P<player>."""
    names = [re.escape(os.path.splitext(os.path.basename(patch))[0])]
    try:
        plando = base64.b64decode(zipfile.ZipFile(patch).read("plando")).decode("utf-8")
        seed = re.search(r"^Seed: *'?([^'\n]+?)'? *$", plando, re.M)
        slot = re.search(r"^Slot: *(\d+) *$", plando, re.M)
        if seed and slot:
            names.append(f"AP_{seed.group(1)}_P{slot.group(1)}")
    except (KeyError, ValueError, zipfile.BadZipFile):
        pass
    return names


def disc(patch, meta, world, folders, outdir, die):
    """Print the lines launch.sh reads and end (through die) with the disc's path, or with a "!!" message."""
    game = meta["game"]
    names = made_for(patch)
    wanted = re.compile("(?:%s)(?![0-9])" % "|".join([names[0], *map(re.escape, names[1:])]), re.I)
    discs = []                                   # (path, game id, kind)
    for folder in dict.fromkeys([*folders, outdir]):
        for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else [folder]:
            path = os.path.join(folder, f) if f != folder else f
            if f.lower().endswith(ENDINGS) and os.path.isfile(path):
                gid, kind = header(path)
                if kind:
                    discs.append((path, gid, kind))
                    print(f"disc: {os.path.basename(path)}  {gid or '?'}  {kind}")

    prime = patch.lower().endswith(".apmp1")
    named = [d for d in discs if wanted.search(os.path.basename(d[0]))]
    for path, gid, kind in [*named, *(d for d in discs if d not in named)] if prime else named:
        if prime and kind == "iso" and (gid or "").startswith("GM8"):
            made = disc_file(path, PRIME_CONFIG)          # (an original disc renamed after the patch file has none)
            if made is None or not ((path, gid, kind) in named or same_prime_room(patch, made)):
                continue
        elif (path, gid, kind) not in named:
            continue
        if gid is None:
            die(f"!! {os.path.basename(path)} is in the .gcz format, which Droidipelago cannot read. In Dolphin, hold your "
                "finger on the game, tap Convert File, choose the format ISO or RVZ, and save it in Droidipelago/roms with "
                "the same name. Then start this again.")
        print(f"base rom: {os.path.basename(path)} was already made for this patch file")
        finish(path, gid, die, own=True)

    if prime:
        metroid_prime(patch, world, discs, outdir, die)
    name = names[-1]
    if patch.lower().endswith(".aptww"):
        die(f"!! The Wind Waker's game disc has to be made on a computer first. Open this patch file there with the Wind "
            "Waker randomizer for Archipelago (the game's setup guide on archipelago.gg has the link), and copy the "
            f".iso it makes into Droidipelago/roms. Keep the name it has: it contains {name}, which is how Droidipelago "
            "knows it belongs to this patch file. Then start this again.")
    die(f"!! {game} is played in Dolphin, and Droidipelago cannot make its game disc by itself yet. Make it on a computer "
        "as the game's setup guide says, copy it into Droidipelago/roms, and give it a name that contains "
        f"{os.path.splitext(os.path.basename(patch))[0]} (the name of the patch file). Then start this again.")


def finish(path, gid, die, own=False):
    print(f"game id: {gid or ''}")
    print(f"own: {1 if own else 0}")             # the player's own file: launch.sh never deletes it
    print("emulator: dolphin")
    die(path, 0)


class _Memory:
    """Keeps the patcher's hold on memory small. It maps the whole original disc (1.4 GB) and leaves every page it
    has read in place, and the new disc fills the kernel's write cache; on a handheld with 8 GB, Android then
    stopped DroidDeck for low memory with a third of the disc written (AYN Thor, 11 Dec 2026). release(), called
    from the patcher's progress callback, gives both back: the pages are read from the file again when needed."""

    def __init__(self, source, dest):
        self.source, self.dest = source, dest
        try:
            self.madvise = ctypes.CDLL(None, use_errno=True).madvise
            self.madvise.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int)
        except (OSError, AttributeError):        # (not Linux)
            self.madvise = None

    def release(self):
        if self.madvise is None:
            return
        try:
            with open("/proc/self/maps") as maps:
                for line in maps:
                    part = line.split(None, 5)
                    # Only a read-only mapping of that file: nothing in it can be lost.
                    if (len(part) == 6 and "w" not in part[1]
                            and os.path.basename(part[5].rstrip("\n")) == os.path.basename(self.source)):
                        start, end = (int(x, 16) for x in part[0].split("-"))
                        self.madvise(start, end - start, 4)                      # MADV_DONTNEED
            for path, flush in ((self.source, False), (self.dest, True)):
                if os.path.exists(path):
                    fd = os.open(path, os.O_RDWR if flush else os.O_RDONLY)
                    try:
                        if flush:
                            os.fdatasync(fd)
                        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
                    finally:
                        os.close(fd)
        except OSError as exc:
            print(f"could not release memory: {exc!r}")


def same_prime_room(patch, made):
    """Whether a Metroid Prime disc was made from this patch file, whatever the disc is called. The patcher leaves most
    of its settings on the disc, the hints for the twelve artifacts among them, and these name the place each one has
    in this room. False when the hints do not say (the player's options can turn them off): then only the disc's
    name can tell."""
    try:
        hints = json.loads(zipfile.ZipFile(patch).read("config.json"))["gameConfig"]["artifactHints"]
        return (sum("can be found in" in text for text in hints.values()) >= 3
                and json.loads(made.rstrip(b"\0")).get("artifact_hints") == hints)
    except (AttributeError, KeyError, TypeError, ValueError, zipfile.BadZipFile):
        return False


def metroid_prime(patch, world, discs, outdir, die):
    ours = [d for d in discs if (d[1] or "").startswith("GM8")]
    plain = [d for d in ours if d[2] == "iso"]
    base = changed = None
    stem = os.path.splitext(os.path.basename(patch))[0]
    for path, gid, _ in plain:
        if disc_file(path, PRIME_CONFIG) is not None:     # made by this patcher before, for another room
            changed = os.path.basename(path)
            print(f"skipped {changed}: already randomized")
        else:
            base = (path, gid)
            break
    if base is None:
        packed = next((d for d in ours if d[2] != "iso"), None) or next((d for d in discs if d[2] == "gcz"), None)
        why = ""
        if packed and packed[2] == "nkit":
            why = (f" {os.path.basename(packed[0])} is a shortened (NKit) copy, which cannot be used; it has to be the full "
                   "disc.")
        elif packed:
            why = (f" {os.path.basename(packed[0])} is compressed. You can convert it on this handheld: in Dolphin, hold your "
                   "finger on the game, tap Convert File, choose the format ISO, and save it in Droidipelago/roms. (If it is the "
                   f"disc already made for this room, give it the patch file's name instead: {stem}"
                   f"{os.path.splitext(packed[0])[1]})")
        elif changed:
            why = (f" {changed} is not the original disc: it was already changed for a room. If it was made from this patch "
                   f"file, give it the patch file's name: {stem}.iso")
        die("!! Disc not found for Metroid Prime. Needed in Droidipelago/roms: your own copy of the GameCube game disc, as a "
            f"plain .iso file (about 1.4 GB).{why}")
    path, gid = base
    need = os.path.getsize(path) + (64 << 20)
    free = shutil.disk_usage(outdir).free
    if free < need:
        die(f"!! There is not enough free space for your game disc. Droidipelago makes a copy of the disc with the room's "
            f"changes, which needs {need / (1 << 30):.1f} GB, and only {free / (1 << 30):.1f} GB is free where it goes (the "
            "Droidipelago/gamecube folder, or the folder GC_FOLDER names in settings.conf). Free up some space there, or set "
            "GC_FOLDER to a folder on a card with more room, then start this again.")
    final = os.path.join(outdir, stem + ".iso")
    if os.path.exists(final) and os.path.samefile(final, path):       # never write over the player's original
        die(f"!! {os.path.basename(path)} is the original Metroid Prime disc, under the name the room's disc gets. Give it "
            "another name, such as Metroid Prime.iso, then start this again.")
    part = final + ".part"
    try:
        client = importlib.import_module(".".join(world.__module__.split(".")[:2]) + ".MetroidPrimeClient")
        import py_randomprime                    # (the world put its folder on sys.path)
        steps = (client.get_version_from_iso, client.get_randomprime_config_from_apmp1, client.get_options_from_apmp1,
                 client.construct_hook_patch, client.make_version_specific_changes)
    except (ImportError, AttributeError) as exc:
        print(f"{exc!r}")
        die("!! This version of Metroid Prime's .apworld is not one Droidipelago knows how to make a disc with. Make the disc "
            "on a computer with the Metroid Prime Client, and copy it into Droidipelago/roms under the name of the patch "
            "file. Then start this again.")
    version_of, config_of, options_of, hook_patch, for_version = steps
    try:
        version = version_of(path)
        disc_version = py_randomprime.rust.get_iso_mp1_version(path)
    except BaseException as exc:                 # (the patcher's own errors are not Exceptions)
        print(f"{exc!r}")
        version = disc_version = None
    if not version or not disc_version:
        die(f"!! {os.path.basename(path)} is a Metroid Prime disc, but not a version this game's patcher knows, or the file is "
            "damaged. The original US disc works best.")
    print(f"base rom: {os.path.basename(path)} (disc {gid}, version {disc_version})", flush=True)
    memory = _Memory(os.path.realpath(path), part)

    class Progress(py_randomprime.ProgressNotifier):
        step, held = -1, 0

        def notify_writing_file(self, name, size):              # called before each of the disc's files
            super().notify_writing_file(name, size)
            if self.held > 16 << 20:
                memory.release()
                self.held = 0
            self.held += size

    def progress(done, what):
        if int(done * 10) != Progress.step:
            Progress.step = int(done * 10)
            print(f"making the disc: {Progress.step * 10}%", flush=True)
    try:
        config = config_of(patch)
        config["gameConfig"]["updateHintStateReplacement"] = hook_patch(
            version, bool((options_of(patch) or {}).get("progressive_beam_upgrades")))
        config = for_version(config, str(disc_version))
        py_randomprime.patch_iso(path, part, config, Progress(progress))
        os.replace(part, final)
    except BaseException as exc:
        if os.path.exists(part):
            os.remove(part)
        print(json.dumps({"error": repr(exc)}))
        die(f"!! The Metroid Prime disc could not be made from {os.path.basename(path)}: {str(exc)[:300]}")
    finish(final, gid, die)


if __name__ == "__main__":
    try:
        wanted_game = json.loads(zipfile.ZipFile(sys.argv[1]).read("archipelago.json"))["game"]
    except Exception:
        sys.exit(1)
    sys.exit(0 if uses_dolphin(wanted_game) else 1)
