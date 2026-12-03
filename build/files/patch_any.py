"""Apply any Archipelago patch file to its base ROM, without touching host.yaml.

usage (run from the Archipelago source folder):
    python patch_any.py <patch file> <base rom | folder>[:<more files or folders>...] [output folder]
Prints the patched ROM path on the last line.

The patch file names its game. That game's world says which settings field holds the base ROM path and
which checksums are acceptable, so this works for core and community (custom_worlds) games alike.

When folders are given, the right base ROM is found by checksum, so file names do not matter. ROMs inside
.zip files are found too. This is what lets a player keep their own ROMs in one folder on the handheld.
"""
import hashlib
import json
import os
import shutil
import sys
import zipfile

import rom_match                              # next to this file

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
# Games whose patch is built from other games' ROMs name no ROM setting of their own: SMZ3 combines Super
# Metroid and A Link to the Past, and reads both from those games' settings.
OTHER_GAMES_ROMS = {"SMZ3": ("sm_options", "lttp_options")}


def rom_settings(group):
    """(group, field, rom type) of the group's base ROM setting, or None if it has none.
    Looks at the class-level defaults, not the live values: reading a live ROM setting whose file is
    missing makes Archipelago open a "locate your ROM" dialog and wait."""
    defaults = {n: v for klass in reversed(type(group).__mro__) for n, v in vars(klass).items()
                if isinstance(v, settings.UserFilePath)}
    if not defaults:
        return None
    field = "rom_file" if "rom_file" in defaults else next(iter(defaults))
    return group, field, type(defaults[field])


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


def find_rom(rom_type, tag):
    accepted = [str(m).lower() for m in getattr(rom_type, "md5s", [])]
    wanted = getattr(rom_type, "description", None) or getattr(rom_type, "copy_to", None) or f"{game} base ROM"
    rom = None
    seen = 0
    for label, load, name in candidates():
        seen += 1
        try:
            data = load()
        except NotImplementedError as exc:       # e.g. "That compression method is not supported" (zstd zips)
            print(f"skipped {label}: {exc}")
            unpackable.append(label.split(":", 1)[0])
            continue
        except Exception as exc:                 # unreadable or password-protected file: not the ROM
            print(f"skipped {label}: {exc}")
            continue
        found = rom_match.match(data, accepted) if accepted else None
        if found is None and not accepted and len(sources) == 1 and os.path.isfile(sources[0]):
            found = ("as is", data, md5_of(data))
        if found:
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
            break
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
            f"a damaged file will not do. (Its md5 checksum is {' or '.join(accepted) or 'not known'}.)")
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
    raise
final = os.path.join(outdir, os.path.basename(result))
shutil.move(result, final)
shutil.rmtree(work, ignore_errors=True)
die(final, 0)
