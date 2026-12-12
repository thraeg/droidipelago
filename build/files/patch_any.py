"""Apply any Archipelago patch file to its base ROM, without touching host.yaml.

usage (run from the Archipelago source folder):
    python patch_any.py <patch file> <base rom | folder>[:<more files or folders>...] [output folder]
Prints the patched ROM path on the last line.

The patch file names its game. That game's world says which settings field holds the base ROM path and
which checksums are acceptable, so this works for core and community (custom_worlds) games alike.

When folders are given, the right base ROM is found by checksum, so file names do not matter. ROMs inside
.zip files are found too. This is what lets a player keep their own ROMs in one folder on the handheld.
The checksums come from the world's ROM setting or, when it lists none, from the patch file (base_checksum).
When neither names one, the base ROM is the only file with the right ending (".nds"), or the one under the file
name the setting expects.
"""
import hashlib
import json
import os
import shutil
import sys
import zipfile

import azahar                                 # next to this file
import gamecube
import rom_match

patch =os.path.abspath(sys.argv[1])
sources = list(dict.fromkeys(os.path.realpath(p) for p in sys.argv[2].split(os.pathsep) if p))   # the same folder may be named twice
outdir = os.path.abspath(sys.argv[3]) if len(sys.argv) > 3 else os.path.dirname(patch)
sys.argv = sys.argv[:1]                      # Archipelago modules parse argv on import
os.environ.setdefault("SKIP_REQUIREMENTS_UPDATE", "1")
sys.path.insert(0, os.getcwd())



def die(msg, code=1):
    # Leave without running exit hooks: Archipelago saves its settings at exit, and that reads every
    # game's ROM setting, which opens "locate your ROM" dialogs for each missing file and waits.
    print(msg, flush=True)
    os._exit(code)


try:
    meta = json.loads(zipfile.ZipFile(patch).read("archipelago.json"))
    game = meta["game"]
except Exception as exc:                     # not a zip, cut short, or not an Archipelago patch file
    print(f"could not read {patch}: {exc!r}")
    die(f"!! This patch file is damaged or incomplete ({os.path.getsize(patch)} bytes). Download it again from "
        "the room page (the Download Patch File link next to your name) and replace the one in Droidipelago/patches.")
print(f"patch: {os.path.basename(patch)}  game: {game}  player: {meta.get('player_name')}  server: {meta.get('server') or '-'}")


import settings                                              # noqa: E402
from worlds.AutoWorld import AutoWorldRegister               # noqa: E402
import Patch                                                 # noqa: E402
import Utils                                                 # noqa: E402
from worlds.Files import container_version                   # noqa: E402

AP = Utils.__version__
NEWER = (f"This Droidipelago has Archipelago {AP}. Look for a newer Droidipelago (the releases page in its "
         "README.txt) that has a newer Archipelago")


def newer_needed(what):
    die(f"!! {what} {NEWER}, or ask whoever generated the multiworld whether it can be made for Archipelago {AP}.")


# A patch file written by a newer Archipelago may use a format this one cannot read (Archipelago itself says
# "File (version: N) too new for this handler").
if isinstance(meta.get("compatible_version"), int) and meta["compatible_version"] > container_version:
    newer_needed(f"This patch file was made by a newer Archipelago than this Droidipelago can read (patch format "
                 f"{meta['compatible_version']}, this one reads up to {container_version}).")


def apworld_versions():
    """(file name, game, minimum, maximum) for each .apworld in custom_worlds, from its archipelago.json."""
    out = []
    folder = "custom_worlds"
    for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if not f.endswith(".apworld"):
            continue
        try:
            with zipfile.ZipFile(os.path.join(folder, f)) as z:
                name = next((n for n in z.namelist() if n.endswith("archipelago.json")), None)
                m = json.loads(z.read(name)) if name else {}
        except Exception:
            continue
        out.append((f, m.get("game"), m.get("minimum_ap_version"), m.get("maximum_ap_version")))
    return out


world = AutoWorldRegister.world_types.get(game)
if world is None:
    # An .apworld for this game that Archipelago did not load because it was made for another Archipelago.
    for f, g, lo, hi in apworld_versions():
        if g != game:
            continue
        if lo and Utils.tuplize_version(lo) > Utils.version_tuple:
            newer_needed(f"{f} (for '{game}') needs Archipelago {lo} or newer.")
        if hi and Utils.tuplize_version(hi) < Utils.version_tuple:
            die(f"!! {f} (for '{game}') was made for Archipelago {hi} or older, and this Droidipelago has "
                f"Archipelago {AP}, which it does not load in. Ask whoever generated the multiworld for a version "
                f"of the .apworld that works with Archipelago {AP}.")
    have = sorted(f for f in os.listdir("custom_worlds") if f.endswith(".apworld")) if os.path.isdir("custom_worlds") else []
    if have:
        die(f"!! '{game}' is a community game and none of the .apworld files in Droidipelago/apworlds "
            f"({', '.join(have)}) provides it. Ask whoever generated the multiworld for the exact .apworld file "
            "they used (a different version may not load) and put it in Droidipelago/apworlds.")
    die(f"!! '{game}' is a community game: put its .apworld file in the Droidipelago/apworlds folder, then start this "
        f"again. (If '{game}' is one of Archipelago's own games, it is newer than the Archipelago {AP} in this "
        "Droidipelago: look for a newer Droidipelago.)")

# ---- disc games: the base is a disc image of several GB, far too big to read into memory like a ROM. A patch
# file that makes an .iso and is a list of byte writes ("apply_tokens", token_data.bin), with the base disc's
# md5 in its manifest, is applied here: the disc is found among the player's .iso files by that md5, copied,
# and the writes made in place, with no world code (the same as APTokenMixin, or a world's own mmap version).
# The disc is only of use when the game's client can reach ARMSX2, the Android PS2 emulator: through PINE, which
# a world shows by carrying a pcsx2_interface package (the PS2 worlds share that code). That is checked first,
# so a disc is not copied for nothing. "emulator: armsx2" tells the launcher which route to take.
def world_has_pine():
    import importlib.util
    package = ".".join(world.__module__.split(".")[:2])          # worlds.<name>
    try:
        return importlib.util.find_spec(package + ".pcsx2_interface.pine") is not None
    except (ImportError, ValueError):
        return False


def disc_patch():
    procedure = meta.get("procedure") or []
    want = str(meta.get("base_checksum") or "").lower()
    if not world_has_pine():
        die(f"!! {game} is played from a disc, and its Archipelago client does not talk to ARMSX2 (the Android PS2 "
            "emulator Droidipelago uses for disc games), so Droidipelago cannot play it yet.")
    if [step[0] for step in procedure] != ["apply_tokens"] or not want:
        die(f"!! This {game} patch file is not one Droidipelago knows how to apply to a disc.")
    try:
        rom_setting = rom_settings(world.settings)
    except Exception:                        # a world with no settings of its own
        rom_setting = None
    wanted = getattr(rom_setting[2], "description", None) if rom_setting else None
    wanted = f"your own copy of the game disc ({wanted or game}), as a plain .iso file"
    looked = []
    found = None
    for src in sources:
        files = [src] if os.path.isfile(src) else sorted(os.path.join(src, f) for f in os.listdir(src)) if os.path.isdir(src) else []
        for f in files:
            if not f.lower().endswith(".iso") or not os.path.isfile(f):
                continue
            looked.append(os.path.basename(f))
            print(f"checking {os.path.basename(f)} ({os.path.getsize(f) >> 20} MB)", flush=True)
            h = hashlib.md5()
            with open(f, "rb") as fh:
                for block in iter(lambda: fh.read(8 << 20), b""):
                    h.update(block)
            if h.hexdigest() == want:
                found = f
                break
            print(f"skipped {os.path.basename(f)}: md5 {h.hexdigest()}")
        if found:
            break
    if not found:
        others = [f for src in sources if os.path.isdir(src) for f in os.listdir(src)
                  if f.lower().endswith((".chd", ".cso", ".bin", ".cue", ".gz", ".7z", ".zip"))]
        hint = (f" {len(looked)} .iso file(s) there were checked and none is the right one." if looked
                else " No .iso file is there.")
        if others and not looked:
            hint += (f" ({', '.join(others[:3])} cannot be used: the patch needs the disc as a plain .iso file, "
                     "not compressed.)")
        die(f"!! Disc not found for {game}. Needed in Droidipelago/roms: {wanted}.{hint} (Its md5 checksum is "
            f"{want}.)")
    print(f"base rom: {os.path.basename(found)} (disc)  md5 {want}", flush=True)
    # The copy is as big as the disc (about 4 GB for a DVD game): a full card would otherwise stop it part-way.
    need = os.path.getsize(found) + (64 << 20)
    free = shutil.disk_usage(outdir).free
    if free < need:
        die(f"!! There is not enough free space for your game disc. Droidipelago makes a copy of the disc with the "
            f"room's changes, which needs {need / (1 << 30):.1f} GB, and only {free / (1 << 30):.1f} GB is free where it "
            "goes (the Droidipelago/patched_games/ps2 folder, or the folder PS2_FOLDER names in settings.conf). Free up some space "
            "there, or set PS2_FOLDER to a folder on a card with more room, then start this again.")
    tokens = zipfile.ZipFile(patch).read(procedure[0][1][0])
    final = os.path.join(outdir, os.path.splitext(os.path.basename(patch))[0] + (meta.get("result_file_ending") or ".iso"))
    part = final + ".part"
    shutil.copyfile(found, part)
    with open(part, "r+b") as rom:
        count = int.from_bytes(tokens[0:4], "little")
        p = 4
        for _ in range(count):
            kind = tokens[p]
            offset = int.from_bytes(tokens[p + 1:p + 5], "little")
            size = int.from_bytes(tokens[p + 5:p + 9], "little")
            data = tokens[p + 9:p + 9 + size]
            p += 9 + size
            if kind in (3, 4, 5):                       # AND_8, OR_8, XOR_8
                rom.seek(offset)
                b = rom.read(1)[0]
                b = b & data[0] if kind == 3 else b | data[0] if kind == 4 else b ^ data[0]
                rom.seek(offset)
                rom.write(bytes([b]))
            elif kind in (1, 2):                        # COPY (from elsewhere in the disc), RLE
                length = int.from_bytes(data[:4], "little")
                value = int.from_bytes(data[4:], "little")
                if kind == 1:
                    rom.seek(value)
                    block = rom.read(length)
                else:
                    block = bytes([value & 0xFF]) * length
                rom.seek(offset)
                rom.write(block)
            elif kind == 0:                             # WRITE
                rom.seek(offset)
                rom.write(data)
            else:
                die(f"!! This {game} patch file has a kind of change Droidipelago does not know ({kind}).")
    os.replace(part, final)
    print(f"applied {count} changes")
    print("emulator: armsx2")
    die(final, 0)

# Games whose patch is built from other games' ROMs name no ROM setting of their own: SMZ3 combines Super
# Metroid and A Link to the Past, and reads both from those games' settings.
OTHER_GAMES_ROMS = {"SMZ3": ("sm_options", "lttp_options")}


def rom_settings(group):
    """(group, field, rom type) of the group's base ROM setting, or None if it has none.
    Looks at the class-level defaults, not the live values: reading a live ROM setting whose file is
    missing makes Archipelago open a "locate your ROM" dialog and wait."""
    defaults = {n: v for klass in reversed(type(group).__mro__) for n, v in vars(klass).items()
                if isinstance(v, settings.UserFilePath) and not v.is_exe}      # (is_exe: an emulator's program)
    if not defaults:
        return None
    field = "rom_file" if "rom_file" in defaults else next(iter(defaults))
    return group, field, type(defaults[field])


if gamecube.uses_dolphin(game):
    try:
        disc_setting = rom_settings(world.settings)
    except Exception:                        # a world with no settings of its own
        disc_setting = None
    gamecube.disc(patch, meta, world, disc_setting, sources, outdir, die)
if azahar.is_3ds(game):
    azahar.mod(patch, meta, rom_settings(world.settings), sources, outdir, die)
if (meta.get("result_file_ending") or "").lower() == ".iso":
    disc_patch()

if game in OTHER_GAMES_ROMS:
    targets = [rom_settings(getattr(settings.get_settings(), key)) for key in OTHER_GAMES_ROMS[game]]
else:
    targets = [rom_settings(world.settings)]
if None in targets:
    die(f"!! '{game}' has no base ROM setting; it probably needs no patched ROM")

work = os.path.join(outdir, ".patchwork")
os.makedirs(work, exist_ok=True)
MAX = 160 << 20


def md5_of(data):
    return hashlib.md5(data).hexdigest()


unreadable = []
guessed = []                                 # base ROMs picked with no checksum to confirm them
unpackable = []                              # zips packed with a method this Python cannot unpack (zstd, ...)


def candidates():
    """Yield (label, loader) for every plausible ROM file, including members of zip files."""
    for src in sources:
        if os.path.isfile(src):
            files = [src]
        elif os.path.isdir(src):
            files = sorted(os.path.join(src, f) for f in os.listdir(src))
        else:
            continue
        for f in files:
            if not os.path.isfile(f) or f == patch or f.endswith((".archipelago", ".apsave", ".conf", ".txt", ".sh", ".apworld")):
                continue
            if f.lower().endswith(".zip"):
                try:
                    z = zipfile.ZipFile(f)
                    for info in z.infolist():
                        if not info.is_dir() and 0 < info.file_size <= MAX:
                            yield f"{os.path.basename(f)}:{info.filename}", (lambda z=z, info=info: z.read(info)), info.filename
                except zipfile.BadZipFile:
                    unreadable.append(os.path.basename(f))
            elif 0 < os.path.getsize(f) <= MAX:
                yield os.path.basename(f), (lambda f=f: open(f, "rb").read()), os.path.basename(f)


def keep(found, label, name, rom_type, tag):
    """Write the chosen ROM where the patcher will read it, and return that path."""
    form, body, digest = found
    rom = os.path.join(work, "base" + tag + (os.path.splitext(name)[1] or ".rom"))
    # Some randomizers look the base ROM up by its usual file name next to the path they are given
    # (Zillion's wants "Zillion (UE) [!].sms"), so it is written under the name the setting expects.
    usual = os.path.basename(getattr(rom_type, "copy_to", None) or "")
    if usual:
        os.makedirs(os.path.join(work, "base" + tag), exist_ok=True)
        rom = os.path.join(work, "base" + tag, usual)
    with open(rom, "wb") as fh:
        fh.write(body)
    print(f"base rom: {label} ({form})  md5 {digest}")
    return rom


def checksums(rom_type):
    """The md5s the base ROM may have, lower case. Most worlds list them in the setting's md5s; some community
    worlds put one in md5 instead (Castlevania: Dawn of Sorrow), and some list none at all. Then the patch file
    itself may say: a procedure patch records its base ROM's md5 as base_checksum in archipelago.json."""
    out = [m for m in getattr(rom_type, "md5s", None) or []]
    one = getattr(rom_type, "md5", None)
    out += [one] if isinstance(one, (str, bytes)) else list(one or [])
    if not out and len(targets) == 1 and meta.get("base_checksum"):
        out.append(meta["base_checksum"])
    return list(dict.fromkeys(m.hex() if isinstance(m, bytes) else str(m).lower() for m in out))


def rom_ending(rom_type):
    """The file ending the base ROM has (".nds"), from the file name the setting expects or, failing that, the
    ending the patched ROM gets. Used only when no checksum is known at all."""
    for name in (getattr(rom_type, "copy_to", None) or "", meta.get("result_file_ending") if len(targets) == 1 else ""):
        ext = os.path.splitext(name or "")[1].lower()
        if ext:
            return ext
    return ""


def find_rom(rom_type, tag):
    accepted = checksums(rom_type)
    ending = "" if accepted else rom_ending(rom_type)
    usual = os.path.basename(getattr(rom_type, "copy_to", None) or "")
    wanted = getattr(rom_type, "description", None) or usual or f"{game} base ROM"
    rom = None
    seen = 0
    alike = []                                   # no checksum known: files with the base ROM's ending
    single = not accepted and len(sources) == 1 and os.path.isfile(sources[0])
    for label, load, name in candidates():
        seen += 1
        if not accepted and not single:
            if ending and name.lower().endswith(ending):
                alike.append((label, load, name))
            continue
        try:
            data = load()
        except NotImplementedError as exc:       # e.g. "That compression method is not supported" (zstd zips)
            print(f"skipped {label}: {exc}")
            unpackable.append(label.split(":", 1)[0])
            continue
        except Exception as exc:                 # unreadable or password-protected file: not the ROM
            print(f"skipped {label}: {exc}")
            continue
        found = rom_match.match(data, accepted) if accepted else ("as is", data, md5_of(data))
        if found:
            rom = keep(found, label, name, rom_type, tag)
            break
    if alike:
        # Neither the world nor the patch file names a checksum, so the ROM is the one file of the right kind
        # whose header looks right (rom_match.header_problem: a DS ROM's own CRC and the game code in the usual
        # file name). With several, the one under the file name the setting expects wins; otherwise it cannot
        # be told.
        fit, unfit = [], []
        for label, load, name in alike:
            try:
                data = load()
            except Exception as exc:
                print(f"skipped {label}: {exc}")
                if isinstance(exc, NotImplementedError):
                    unpackable.append(label.split(":", 1)[0])
                continue
            why = rom_match.header_problem(data, ending, usual)
            if why:
                print(f"not the base rom: {label}: {why}")
                unfit.append((label, why))
            else:
                fit.append((label, load, name))
            del data
        pick = fit if len(fit) == 1 else [c for c in fit if usual and os.path.basename(c[2]).lower() == usual.lower()]
        if len(fit) > 1 and len(pick) != 1:
            shutil.rmtree(work, ignore_errors=True)
            names = ", ".join(c[0] for c in fit)
            print(f"no checksum known for {game}; {len(fit)} {ending} files: {names}")
            die(f"!! There are {len(fit)} {ending} files in Droidipelago/roms ({names}), and {game} gives no "
                f"checksum to tell which one is its ROM ({wanted}). "
                + (f"Rename the {game} ROM to {usual}, or move the others out of Droidipelago/roms for now, "
                   if usual else "Move the others out of Droidipelago/roms for now, ")
                + f"leaving only the {game} ROM. Then start this again.")
        if not fit and unfit:
            shutil.rmtree(work, ignore_errors=True)
            die(f"!! ROM not found for {game}. Needed in Droidipelago/roms: {wanted}. {game} gives no checksum, so "
                f"its ROM is found by its kind ({ending} file) and its header, and none of the {ending} files there "
                "will do: " + "; ".join(f"{label}: {why}" for label, why in unfit) + ". It has to be the exact "
                "version named in the game's setup guide on archipelago.gg. Put it in Droidipelago/roms, then "
                "start this again.")
        if pick:
            label, load, name = pick[0]
            why = (f"it is the only {ending} file that looks like this game's ROM" if len(fit) == 1
                   else f"it has the name {usual}")
            guessed.append((label, why))
            data = load()
            rom = keep((f"{why}; no checksum known", data, md5_of(data)), label, name, rom_type, tag)
    if rom is None:
        shutil.rmtree(work, ignore_errors=True)
        where = ", ".join(sources)
        print(f"looked at {seen} file(s) in: {where}")
        looked = "The folder is empty." if not seen else f"{seen} file(s) there were checked and none is the right one."
        if unreadable:
            looked = (looked if seen else "") + f" {', '.join(unreadable)} could not be opened: the zip file is damaged."
            looked = looked.strip()
        if unpackable:
            looked += (f" {', '.join(dict.fromkeys(unpackable))} could not be unpacked: the zip uses a compression "
                       "method this cannot read. Unzip it on a computer and put the ROM file itself in Droidipelago/roms.")
        die(f"!! ROM not found for {game}. Needed in Droidipelago/roms: {wanted}. {looked} It has to be the exact "
            "version named in the game's setup guide on archipelago.gg: another region or revision, a modified or "
            f"a damaged file will not do. (" + (f"Its md5 checksum is {' or '.join(accepted)}.)" if accepted else
            f"The game gives no checksum for it; it is a {ending or 'ROM'} file.)"))
    return rom


bases = []
for i, (group, field, rom_type) in enumerate(targets):
    bases.append(find_rom(rom_type, str(i) if len(targets) > 1 else ""))
    setattr(group, field, rom_type(bases[-1]))

if game == "Adventure":
    # Adventure's patch file is not one Archipelago applies itself: its client builds the ROM (see
    # AdventureClient.patch_and_run_game). The same two steps: the world's base patch, then the per-seed
    # changes listed in the patch file. The launcher gives the client this ROM (patch_ap.py, patch 7).
    import bsdiff4                                           # noqa: E402
    import Utils                                             # noqa: E402
    from worlds.adventure.Rom import AdventureDeltaPatch     # noqa: E402
    with open(bases[0], "rb") as fh:
        base = fh.read()
    with open(Utils.local_path("data", "adventure_basepatch.bsdiff4"), "rb") as fh:
        basepatch = fh.read()
    with zipfile.ZipFile(patch) as z:
        deltas = AdventureDeltaPatch.read_rom_deltas(z)
    final = os.path.join(outdir, os.path.splitext(os.path.basename(patch))[0] + ".a26")
    with open(final, "wb") as fh:
        fh.write(AdventureDeltaPatch.apply_rom_deltas(bsdiff4.patch(base, basepatch), deltas))
    shutil.rmtree(work, ignore_errors=True)
    die(final, 0)

local = os.path.join(work, os.path.basename(patch))
shutil.copy(patch, local)
try:
    _, result = Patch.create_rom_file(local)
except Exception as exc:
    if "too new" in str(exc):
        newer_needed(f"This patch file was made by a newer Archipelago than this Droidipelago can read ({exc}).")
    if guessed:
        import traceback
        traceback.print_exc()
        label, why = guessed[0]
        die(f"!! The patch could not be applied to {label}. {game} gives no checksum to check its ROM by, and that "
            f"file was used because {why}: it is probably not the right game or version. Use the exact version "
            "named in the game's setup guide on archipelago.gg, then start this again.")
    raise
final = os.path.join(outdir, os.path.basename(result))
shutil.move(result, final)
shutil.rmtree(work, ignore_errors=True)
die(final, 0)
