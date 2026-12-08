#!/usr/bin/env python3
"""Droidipelago-files.txt: every file in Droidipelago.zip with its sha256 and size, and the release's tag.

The release job publishes it next to the zip; the maintainer signs it on their own computer
(tools/sign-release.sh), and the companion app, which carries the key's public half, puts in the player's folder
only files that are in a signed list with that checksum (companion/.../Signed.java reads this format).

usage: release-files.py <Droidipelago.zip> <tag> <output file>
       release-files.py --check <Droidipelago.zip> <list>      exit code 1 if the list does not match the zip
"""
import hashlib
import sys
import zipfile


def files(zip_path, tag):
    lines = [f"# Droidipelago {tag}: every file in Droidipelago.zip (sha256, size in bytes, path in the zip)",
             f"# tag {tag}"]
    with zipfile.ZipFile(zip_path) as z:
        for info in sorted(z.infolist(), key=lambda i: i.filename):
            if info.is_dir():
                continue
            if "\n" in info.filename or "\r" in info.filename:
                raise SystemExit(f"release-files: a file name with a line break: {info.filename!r}")
            h = hashlib.sha256()
            with z.open(info) as f:
                for block in iter(lambda: f.read(1 << 20), b""):
                    h.update(block)
            lines.append(f"{h.hexdigest()} {info.file_size} {info.filename}")
    return "\n".join(lines) + "\n"


def main(argv):
    if len(argv) == 3 and argv[0] == "--check":
        got = open(argv[2], encoding="utf-8").read()
        tag = next((l[6:].strip() for l in got.splitlines() if l.startswith("# tag ")), "")
        want = files(argv[1], tag)
        if not tag or got != want:
            print(f"release-files: {argv[2]} does not match {argv[1]}")
            return 1
        print(f"release-files: {argv[2]} matches {argv[1]} ({tag}, {len(want.splitlines()) - 2} files)")
        return 0
    if len(argv) != 3:
        print(__doc__)
        return 2
    text = files(argv[0], argv[1])
    with open(argv[2], "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"release-files: {argv[2]}: {len(text.splitlines()) - 2} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
