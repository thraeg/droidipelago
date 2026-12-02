"""No-ROM test of build/files/rom_match.py: a ROM is recognised with or without the header a dump carries.

usage: python3 tools/test-rom-match.py      (build.sh runs it; exit code 1 on a failure)
"""
import hashlib
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build", "files"))
import rom_match  # noqa: E402

body = bytes(range(256)) * 512                       # stands in for a ROM's contents (128 KiB)
want = {hashlib.md5(body).hexdigest()}
ines = b"NES\x1a\x08\x10\x40" + bytes(9) + body      # an iNES dump: the header is not part of the checksum
copier = bytes(512) + body                           # a SNES dump with a copier header
fails = 0


def check(name, data, accepted, form):
    global fails
    got = rom_match.match(data, accepted)
    ok = (got is None) if form is None else (got is not None and got[0] == form and got[1] == body)
    print(("ok  " if ok else "FAIL"), name, "->", got and got[0])
    fails += not ok


check("plain ROM", body, want, "as is")
check("NES ROM with iNES header", ines, want, "without its iNES header")
check("SNES ROM with copier header", copier, want, "without its 512-byte copier header")
check("other ROM", body[::-1], want, None)
# A NES 2.0 dump of a game whose world checksums the file with a plain iNES 1.0 header:
old = b"NES\x1a\x08\x00\x12\x00" + bytes(8) + body
nes2 = b"NES\x1a\x08\x00\x12\x08\x00\x00\x70\x07\x00\x00\x00\x01" + body
got = rom_match.match(nes2, {hashlib.md5(old).hexdigest()})
if got is None or got[0] != "with a plain iNES header" or got[1] != old:
    print("FAIL NES 2.0 header rewritten as iNES 1.0", got and got[0]); fails += 1
else:
    print("ok   NES 2.0 header rewritten as iNES 1.0")
# A world whose checksum includes the header gets the file whole:
got = rom_match.match(ines, {hashlib.md5(ines).hexdigest()})
if got is None or got[0] != "as is" or got[1] != ines:
    print("FAIL headered file kept whole"); fails += 1
else:
    print("ok   headered file kept whole")
sys.exit(1 if fails else 0)
