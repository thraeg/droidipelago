"""Checks the download's layout before it goes out.

usage: python3 check-zip.py <Droidipelago.zip> [reference.zip]

- Everything sits in one top folder, Droidipelago/, with Droidipelago.sh, README.txt, LICENSES.txt and the runtime.
- No program (ELF) file anywhere in that folder except inside runtime/payload.tar.gz: with one in it, DroidDeck
  copies the whole folder, ROMs included, instead of running Droidipelago.sh in place.
- Text files (.sh, .txt, .conf, .py) have LF line endings only: a CR breaks a script in bash.
- With a reference zip (an earlier build): the same file list, and the same launcher files byte for byte.
  The payload itself and its id differ on every build and are not compared.
Exit code 1 when a check fails.
"""
import sys
import zipfile

ALLOWED_PROGRAM = "Droidipelago/runtime/payload.tar.gz"
REQUIRED = ["Droidipelago/Droidipelago.sh", "Droidipelago/README.txt", "Droidipelago/LICENSES.txt",
            "Droidipelago/runtime/payload.id", ALLOWED_PROGRAM]
# Compared byte for byte with the reference: files copied from the repository, not generated from upstream.
SAME = ["Droidipelago/Droidipelago.sh", "Droidipelago/README.txt"]

problems = []
z = zipfile.ZipFile(sys.argv[1])
names = z.namelist()
for n in names:
    if not n.startswith("Droidipelago/"):
        problems.append(f"outside the Droidipelago folder: {n}")
    if n == ALLOWED_PROGRAM or n.endswith("/"):
        continue
    with z.open(n) as f:
        if f.read(4) == b"\x7fELF":
            problems.append(f"program (ELF) file in the folder: {n}")
    if n.lower().endswith((".sh", ".txt", ".conf", ".py")) and b"\r" in z.read(n):
        problems.append(f"CR (Windows) line endings: {n}")
for n in REQUIRED:
    if n not in names:
        problems.append(f"missing: {n}")
payload_id = z.read("Droidipelago/runtime/payload.id").decode().strip() if "Droidipelago/runtime/payload.id" in names else "?"
print(f"check-zip: {len(names)} files, payload id {payload_id}")

if len(sys.argv) > 2:
    ref = zipfile.ZipFile(sys.argv[2])
    a, b = set(names), set(ref.namelist())
    for n in sorted(a - b):
        problems.append(f"not in the reference zip: {n}")
    for n in sorted(b - a):
        problems.append(f"only in the reference zip: {n}")
    for n in SAME:
        if n in a and n in b and z.read(n) != ref.read(n):
            problems.append(f"differs from the reference zip: {n}")
    print(f"check-zip: compared with {sys.argv[2]} ({len(b)} files)")

for p in problems:
    print("check-zip: " + p)
print("check-zip: " + ("FAILED" if problems else "ok"))
sys.exit(1 if problems else 0)
