"""Checks the download's layout before it goes out.

usage: python3 check-zip.py [--update | --core | --minimal] <Droidipelago.zip> [reference.zip]

- Everything sits in one top folder, Droidipelago/, with Droidipelago.sh, README.txt, LICENSES.txt and the
  runtime: runtime/layers.txt and the layer archives it names (build/layers.py), each a gzip file.
- No program (ELF) file anywhere in that folder except inside the layer archives: with one in it, DroidDeck
  copies the whole folder, ROMs included, instead of running Droidipelago.sh in place. No .tar.gz in runtime/
  that layers.txt does not name.
- Text files (.sh, .txt, .conf, .py) have LF line endings only: a CR breaks a script in bash.
- --update: the small update download (layers.py update), which leaves out the layers the release it applies
  to already has; it must name that release in runtime/update-base.txt.
- --core, --minimal: the smaller downloads (layers.py core, minimal), which must lack exactly the PC games, or those
  and the emulators.
- With a reference zip (an earlier build): the same file list, the layer archives compared by layer name, and
  the same launcher files byte for byte. The archives' ids differ when a layer changed and are not compared.
Exit code 1 when a check fails.
"""
import re
import sys
import zipfile

args = sys.argv[1:]
UPDATE = "--update" in args
# kinds of layers (build/layers.py, OPTIONAL) that this download leaves out
LEFT_OUT = {"--core": {"game"}, "--minimal": {"game", "emulator"}}
SMALL = next((a for a in args if a in LEFT_OUT), None)
args = [a for a in args if not a.startswith("--")]
RT = "Droidipelago/runtime/"
MANIFEST = RT + "layers.txt"
REQUIRED = ["Droidipelago/Droidipelago.sh", "Droidipelago/README.txt", "Droidipelago/LICENSES.txt", MANIFEST, RT + "parts.txt"]
LAYERS = ["python", "archipelago", "libs", "sni", "poptracker", "bizhawk", "retroarch", "snes9x", "soeclient", "pcgames",
          "meritous", "apdoom", "v6ap", "aquaria", "community", "launcher"]
KINDS = {**dict.fromkeys(["bizhawk", "retroarch", "snes9x", "soeclient"], "emulator"),
         **dict.fromkeys(["pcgames", "meritous", "apdoom", "v6ap", "aquaria"], "game")}
# Compared byte for byte with the reference: files copied from the repository, not generated from upstream.
SAME = ["Droidipelago/Droidipelago.sh", "Droidipelago/README.txt"]

problems = []
z = zipfile.ZipFile(args[0])
names = z.namelist()

layers = {}
if MANIFEST in names:
    for line in z.read(MANIFEST).decode().splitlines():
        p = line.split()
        if line.startswith("#") or not p:
            continue
        kind = KINDS.get(p[0], "")
        if kind and (len(p) != 6 or p[4] != kind or not re.fullmatch(r"[0-9a-f]{64}", p[5]) or not p[5].startswith(p[1])):
            problems.append(f"layers.txt: an optional part needs its kind ({kind}) and sha256: {line}")
            continue
        if len(p) != (6 if kind else 4) or not re.fullmatch(r"[0-9a-f]{16}", p[1]) or p[2] != f"{p[0]}-{p[1]}.tar.gz":
            problems.append(f"layers.txt: line not understood: {line}")
            continue
        layers[p[0]] = (p[1], RT + p[2], int(p[3]))
for name in LAYERS:
    if name not in layers:
        problems.append(f"layers.txt: no {name} layer")
archives = {path for _, path, _ in layers.values()}

for n in names:
    if not n.startswith("Droidipelago/"):
        problems.append(f"outside the Droidipelago folder: {n}")
    if n.endswith("/"):
        continue
    if n in archives:
        with z.open(n) as f:
            if f.read(2) != b"\x1f\x8b":
                problems.append(f"layer archive is not a gzip file: {n}")
        continue
    if n.startswith(RT) and n.endswith(".tar.gz"):
        problems.append(f"archive in runtime/ that layers.txt does not name: {n}")
    with z.open(n) as f:
        if f.read(4) == b"\x7fELF":
            problems.append(f"program (ELF) file in the folder: {n}")
    if n.lower().endswith((".sh", ".txt", ".conf", ".py")) and b"\r" in z.read(n):
        problems.append(f"CR (Windows) line endings: {n}")
for n in REQUIRED:
    if n not in names:
        problems.append(f"missing: {n}")
for name, (lid, path, size) in sorted(layers.items()):
    if path in names:
        if z.getinfo(path).file_size != size:
            problems.append(f"{path}: {z.getinfo(path).file_size} bytes, layers.txt says {size}")
        if KINDS.get(name) in (LEFT_OUT[SMALL] if SMALL else {"game"} if UPDATE else ()):
            problems.append(f"{path} does not belong in this download")
    elif not UPDATE and not (SMALL and KINDS.get(name) in LEFT_OUT[SMALL]):
        problems.append(f"missing: {path} (named in layers.txt)")
if UPDATE:
    if RT + "update-base.txt" not in names:
        problems.append("missing: runtime/update-base.txt (an update must name the release it applies to)")
elif RT + "update-base.txt" in names:
    problems.append("runtime/update-base.txt is only for the update download")
have = [n for n in layers if layers[n][1] in names]
print(f"check-zip: {len(names)} files, layers in it: {' '.join(have) or 'none'}")

if len(args) > 1:
    ref = zipfile.ZipFile(args[1])
    norm = lambda n: re.sub(r"^(Droidipelago/runtime/[a-z0-9]+)-[0-9a-f]{16}\.tar\.gz$", r"\1.tar.gz", n)
    a, b = {norm(n) for n in names}, {norm(n) for n in ref.namelist()}
    for n in sorted(a - b):
        problems.append(f"not in the reference zip: {n}")
    for n in sorted(b - a):
        problems.append(f"only in the reference zip: {n}")
    for n in SAME:
        if n in names and n in ref.namelist() and z.read(n) != ref.read(n):
            problems.append(f"differs from the reference zip: {n}")
    print(f"check-zip: compared with {args[1]} ({len(b)} files)")

for p in problems:
    print("check-zip: " + p)
print("check-zip: " + ("FAILED" if problems else "ok"))
sys.exit(1 if problems else 0)
