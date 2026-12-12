"""Packs the built runtime tree into its layers, one archive per layer, and writes the manifest.

usage: layers.py pack <runtime tree> <output folder>
       layers.py update <full Droidipelago.zip> <earlier layers.txt> <earlier tag> <output zip>
       layers.py core|minimal <full Droidipelago.zip> <output zip>

The runtime is split so that a handheld unpacks again only the parts that changed (docs/DEVELOPMENT.md,
"Layered runtime"):

  python       Python and its packages, with the bundled randomizers
  archipelago  Archipelago (with patch_ap.py applied)
  libs         runtime/lib: the x86-64 libraries that several of the programs below use
  sni          SNI, for SNES games
  poptracker   PopTracker and the screen it draws into
  bizhawk      BizHawk and Mono
  retroarch    RetroArch with its cores and libraries
  snes9x       snes9x-nwa
  soeclient    Secret of Evermore's client
  pcgames      the libraries that two or more of the PC games use
  meritous, apdoom, v6ap, aquaria   the PC games built from source, one layer each
  community    the community snapshot (community/ in the repository): the PopTracker pack list and the Steam
               games' mod pins, with its own version (docs/COMMUNITY-SNAPSHOTS.md)
  launcher     Droidipelago's own scripts (launch.sh, the Python helpers, apmenu.lua, the bridge)

Some layers are optional (OPTIONAL below): the emulators and the PC games. A folder without one works, and the
launcher (fetch_part.py) or the companion app fetches it when a game needs it.

pack writes <name>-<id>.tar.gz for each layer and layers.txt ("<name> <id> <file> <bytes>" per line; an
optional layer's has two more fields, its kind, "emulator" or "game", and the archive's whole sha256. Programs from
before the optional layers skip lines that do not have four fields, so to them these layers do not exist). Each
archive is reproducible: entries sorted by name, one fixed file time, owner root, no time in the gzip header.
So the same files give the same bytes, and the id (the start of the archive's sha256) changes only when
something in that layer changed. A part of the tree that belongs to no layer stops the build.

update writes the small download for players who already have the release with the earlier layers.txt:
the same Droidipelago folder as the full zip, minus the layer archives that release already had. Its
runtime/update-base.txt names that release, for the message a player sees when the update was put on top
of a different one. The PC games are never in it (they are fetched when needed); changed emulators are.

core and minimal write the smaller downloads: the full zip without the PC games, and without the emulators as well.
"""
import gzip
import hashlib
import io
import os
import sys
import tarfile
import zipfile

# Which top-level parts of the runtime tree go in which layer. runtime/ is shared, so its subfolders are
# named. Everything at the top that no layer names is the launcher's.
LAYERS = [
    ("python", ["runtime/python"]),
    ("archipelago", ["archipelago"]),
    ("libs", ["runtime/lib"]),
    ("sni", ["sni"]),
    ("poptracker", ["poptracker"]),
    ("bizhawk", ["bizhawk", "runtime/mono"]),
    ("retroarch", ["retroarch"]),
    ("snes9x", ["snes9x"]),
    ("soeclient", ["soeclient"]),
    ("pcgames", ["pcgames"]),
    ("meritous", ["meritous"]),
    ("apdoom", ["apdoom"]),
    ("v6ap", ["v6ap"]),
    ("aquaria", ["aquaria"]),
    ("community", ["community"]),
    ("launcher", None),
]
# Layers a Droidipelago folder may lack until a game needs them, and what each is: "emulator" ones are in the core
# download, "game" ones (the PC games) only in the full one. Which game needs which: build/files/game_routes.py.
OPTIONAL = {"bizhawk": "emulator", "retroarch": "emulator", "snes9x": "emulator", "soeclient": "emulator",
            "pcgames": "game", "meritous": "game", "apdoom": "game", "v6ap": "game", "aquaria": "game"}
LEAVE_OUT = {"core": {"game"}, "minimal": {"game", "emulator"}}
MTIME = 1767225600          # 2026-01-01 00:00 UTC, the file time of every entry
ID_LEN = 16


def entries(tree, root):
    """Every path under tree/root (root included), sorted, as paths relative to tree."""
    out = [root]
    top = os.path.join(tree, root)
    if os.path.isdir(top) and not os.path.islink(top):
        for d, dirs, files in os.walk(top):
            dirs.sort()
            rel = os.path.relpath(d, tree)
            out += [os.path.join(rel, n) for n in sorted(dirs + files)]
    return sorted(set(out))


def pack_layer(tree, roots, dest):
    raw = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=6) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.GNU_FORMAT) as tar:
            for root in roots:
                for rel in entries(tree, root):
                    ti = tar.gettarinfo(os.path.join(tree, rel), arcname=rel)
                    ti.mtime = MTIME
                    ti.uid = ti.gid = 0
                    ti.uname = ti.gname = "root"
                    # Modes from the builder's umask would change the id: 755 for folders and programs, 644 for
                    # the rest (links keep theirs).
                    if not ti.issym():
                        ti.mode = 0o755 if ti.isdir() or ti.mode & 0o111 else 0o644
                    if ti.isreg():
                        with open(os.path.join(tree, rel), "rb") as f:
                            tar.addfile(ti, f)
                    else:
                        tar.addfile(ti)
    data = raw.getvalue()
    lid = hashlib.sha256(data).hexdigest()[:ID_LEN]
    return lid, data


def pack(tree, outdir):
    top = sorted(os.listdir(tree))
    named = {r for _, roots in LAYERS if roots for r in roots}
    rt = sorted("runtime/" + n for n in os.listdir(os.path.join(tree, "runtime")))
    stray = [r for r in rt if r not in named]
    if stray:
        sys.exit(f"layers: {', '.join(stray)} belongs to no layer; add it to LAYERS in build/layers.py")
    missing = [r for r in named if not os.path.lexists(os.path.join(tree, r))]
    if missing:
        sys.exit(f"layers: not in the runtime tree: {', '.join(sorted(missing))}")
    os.makedirs(outdir, exist_ok=True)
    lines = []
    for name, roots in LAYERS:
        if roots is None:
            roots = [t for t in top if t != "runtime" and t not in named]
        lid, data = pack_layer(tree, roots, outdir)
        fname = f"{name}-{lid}.tar.gz"
        with open(os.path.join(outdir, fname), "wb") as f:
            f.write(data)
        line = f"{name} {lid} {fname} {len(data)}"
        if name in OPTIONAL:
            line += f" {OPTIONAL[name]} {hashlib.sha256(data).hexdigest()}"
        lines.append(line)
        print(f"layers: {name:11} {lid}  {len(data) / 1e6:7.1f} MB  ({', '.join(roots)})")
    with open(os.path.join(outdir, "layers.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("# Droidipelago runtime layers: name, id, archive, size in bytes. Droidipelago.sh unpacks a layer\n"
                "# again only when its id changes. Lines that also give a kind (emulator, game) and a sha256 are\n"
                "# optional parts: one that is not in this folder is downloaded when a game needs it.\n")
        f.write("\n".join(lines) + "\n")


def read_manifest(text):
    """{name: (id, file, size, kind)} from the text of a layers.txt; kind is "" for a layer every folder has."""
    out = {}
    for line in text.splitlines():
        p = line.split()
        if len(p) in (4, 6) and not line.startswith("#"):
            out[p[0]] = (p[1], p[2], int(p[3]), p[4] if len(p) == 6 else "")
    return out


def copy_zip(z, out, leave):
    """Every entry but those named, byte for byte."""
    for info in z.infolist():
        if info.filename not in leave:
            out.writestr(info, z.read(info.filename), compress_type=info.compress_type)


def smaller(which, full_zip, out_zip):
    z = zipfile.ZipFile(full_zip)
    now = read_manifest(z.read("Droidipelago/runtime/layers.txt").decode())
    leave = {f"Droidipelago/runtime/{fname}" for _, fname, _, kind in now.values() if kind in LEAVE_OUT[which]}
    with zipfile.ZipFile(out_zip, "w") as out:
        copy_zip(z, out, leave)
    print(f"layers: {which}: {os.path.getsize(out_zip) / 1e6:.1f} MB, without "
          + " ".join(n for n, v in now.items() if v[3] in LEAVE_OUT[which]))


def update(full_zip, earlier_manifest, earlier_tag, out_zip):
    z = zipfile.ZipFile(full_zip)
    now = read_manifest(z.read("Droidipelago/runtime/layers.txt").decode())
    with open(earlier_manifest, encoding="utf-8") as f:
        before = read_manifest(f.read())
    changed = [name for name, (lid, _, _, kind) in now.items() if before.get(name, ("",))[0] != lid and kind != "game"]
    keep = {f"Droidipelago/runtime/{v[1]}" for name, v in now.items() if name not in changed}
    with zipfile.ZipFile(out_zip, "w") as out:
        copy_zip(z, out, keep)
        base = zipfile.ZipInfo("Droidipelago/runtime/update-base.txt", date_time=(2026, 1, 1, 0, 0, 0))
        base.external_attr = 0o644 << 16
        out.writestr(base, earlier_tag + "\n")
    size = os.path.getsize(out_zip)
    print(f"layers: update from {earlier_tag}: {size / 1e6:.1f} MB; changed layers: {' '.join(changed) or 'none'}")
    return changed


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "pack":
        pack(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 6 and sys.argv[1] == "update":
        update(*sys.argv[2:])
    elif len(sys.argv) == 4 and sys.argv[1] in LEAVE_OUT:
        smaller(*sys.argv[1:])
    else:
        sys.exit(__doc__)
