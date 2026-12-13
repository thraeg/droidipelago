"""PlayStation 2 discs for games played in ARMSX2, the Android PS2 emulator (launch-armsx2.sh).

The base is a disc image of several GB, far too big to read into memory like a ROM. A patch file that makes an .iso and
is a list of byte writes ("apply_tokens", token_data.bin), with the base disc's md5 in its manifest, is applied here:
the disc is found among the player's .iso files by that md5, copied, and the writes made in place, with no world code
(the same as APTokenMixin, or a world's own mmap version).

The disc is only of use when the game's client can reach ARMSX2: through PINE, which a world shows by carrying a
pcsx2_interface package (the PS2 worlds share that code). That is checked first, so a disc is not copied for nothing.
"emulator: armsx2" tells the launcher which route to take. patch_any.py calls disc(); app_emulator.py decides that a
patch file is one of these (makes_disc).
"""
import hashlib
import os
import shutil
import zipfile

RESULT = ".iso"                                  # what such a patch file makes (its manifest's result_file_ending)


def makes_disc(meta):
    """Whether this patch file's manifest says it makes a PS2 disc image."""
    return (meta.get("result_file_ending") or "").lower() == RESULT


def world_has_pine(world):
    import importlib.util
    package = ".".join(world.__module__.split(".")[:2])          # worlds.<name>
    try:
        return importlib.util.find_spec(package + ".pcsx2_interface.pine") is not None
    except (ImportError, ValueError):
        return False


def disc(patch, meta, world, rom_setting, sources, outdir, die):
    """Makes the disc for patch in outdir and ends with die(its path, 0), or dies saying why."""
    game = meta["game"]
    procedure = meta.get("procedure") or []
    want = str(meta.get("base_checksum") or "").lower()
    if not world_has_pine(world):
        die(f"!! {game} is played from a disc, and its Archipelago client does not talk to ARMSX2 (the Android PS2 "
            "emulator Droidipelago uses for disc games), so Droidipelago cannot play it yet.")
    if [step[0] for step in procedure] != ["apply_tokens"] or not want:
        die(f"!! This {game} patch file is not one Droidipelago knows how to apply to a disc.")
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
