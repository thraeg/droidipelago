#!/usr/bin/env python3
"""Writes build/python-lock.txt from build/python-constraints.txt: each pinned package with the sha256 of every
file PyPI has for that version, so 02-stage.sh can install with pip's --require-hashes and a changed or swapped
file on PyPI (or on the way) stops the build. pip picks the file for the build's Python and checks it against
these hashes.

usage: python3 tools/lock-python.py            (needs the network; commit the result with the constraints)
"""
import json
import os
import re
import sys
import urllib.request

H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = os.path.join(H, "build", "python-constraints.txt")
OUT = os.path.join(H, "build", "python-lock.txt")


def pins(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        line = line.split("#")[0].strip()
        m = re.fullmatch(r"([A-Za-z0-9_.\-]+)==([A-Za-z0-9_.+!\-]+)", line)
        if m:
            out[m.group(1)] = m.group(2)
        elif line:
            sys.exit(f"lock-python: not a name==version line in {path}: {line}")
    return out


def main():
    lines = ["# Written by tools/lock-python.py from python-constraints.txt: do not edit by hand. Every file PyPI has",
             "# for each pinned version, by sha256; 02-stage.sh installs these with --require-hashes.", ""]
    for name, ver in sorted(pins(SRC).items(), key=lambda p: p[0].lower()):
        url = f"https://pypi.org/pypi/{name}/{ver}/json"
        with urllib.request.urlopen(url, timeout=30) as r:
            files = json.load(r)["urls"]
        hashes = sorted({f["digests"]["sha256"] for f in files})
        if not hashes:
            sys.exit(f"lock-python: PyPI lists no files for {name} {ver}")
        lines.append(f"{name}=={ver} \\")
        lines += [f"    --hash=sha256:{h}" + (" \\" if i < len(hashes) - 1 else "") for i, h in enumerate(hashes)]
        print(f"lock-python: {name} {ver}: {len(hashes)} file(s)")
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
