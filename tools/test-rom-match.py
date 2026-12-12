"""No-ROM test of build/files/rom_match.py: a ROM is recognised with or without the header a dump carries, and
a ROM picked with no checksum (DS, GBA) is checked by its header.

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
# A ROM picked with no checksum (patch_any.py) is checked by its header instead.


def ds_rom(code, size=0x400):
    """A made-up DS ROM: title, game code, maker code and the header's CRC, the rest zero."""
    head = bytearray(size)
    head[0:10] = b"NOCHECKSUM"
    head[0x0C:0x10] = code.encode()
    head[0x10:0x12] = b"01"
    head[0x15E:0x160] = rom_match.crc16(bytes(head[:0x15E])).to_bytes(2, "little")
    return bytes(head)


def gba_rom(size=0x400):
    """A made-up GBA ROM with the fixed byte and complement check of a real header."""
    head = bytearray(size)
    head[0xA0:0xAC] = b"NOCHECKSUM  "
    head[0xB2] = 0x96
    head[0xBD] = (-(sum(head[0xA0:0xBD]) + 0x19)) & 0xFF
    return bytes(head)


def header(name, data, ending, usual, want_problem):
    global fails
    got = rom_match.header_problem(data, ending, usual)
    ok = (got is None) if want_problem is None else (got is not None and want_problem in got)
    print(("ok  " if ok else "FAIL"), name, "->", got)
    fails += not ok


usual = "NOCHECKSUM_NCSE01_00.nds"
header("DS ROM, right game code", ds_rom("NCSE"), ".nds", usual, None)
header("DS ROM, game code in any case", ds_rom("NCSE"), ".nds", usual.lower(), None)
header("DS ROM, another game", ds_rom("ABCE"), ".nds", usual, "another DS game (game code ABCE")
header("DS ROM, no code in the usual name", ds_rom("ABCE"), ".nds", "pokeplatinum.nds", None)
header("DS file with a bad header", bytes(0x400), ".nds", usual, "not a DS ROM")
header("DS file too short", b"x" * 10, ".nds", "", "not a DS ROM")
header("GBA ROM", gba_rom(), ".gba", "", None)
header("GBA file with a bad header", bytes(0x400), ".gba", "", "not a GBA ROM")
header("a kind of file whose header is not known", b"x" * 10, ".sfc", "", None)
sys.exit(1 if fails else 0)
