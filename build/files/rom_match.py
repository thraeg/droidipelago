"""Forms of a ROM file to compare with the checksums a world accepts.

Some worlds checksum the ROM without the header that dumps usually carry: Mega Man 2 and 3 hash the NES ROM
without its 16-byte iNES header, and SNES dumps may carry a 512-byte copier header. A ROM that matches only
without its header is passed on in that form; the worlds that want the header put it back themselves.
The Legend of Zelda checksums the file with an old-style iNES header, so a NES 2.0 header is also tried
rewritten that way.
"""
import hashlib
import re

INES_MAGIC = b"NES\x1a"


def plain_ines_header(header):
    """The header as an old iNES 1.0 dump carries it: The Legend of Zelda's world checksums the whole file with
    that header, while current No-Intro dumps carry a NES 2.0 header (flags in bytes 7-15) over the same game."""
    flags7 = header[7]
    if flags7 & 0x0C == 0x08:                 # NES 2.0: keep only the mapper's upper bits
        flags7 &= 0xF0
    return header[:7] + bytes([flags7]) + bytes(8)


def variants(data):
    """Yield (form, bytes): the file as it is, then without a header it may carry."""
    yield "as is", data
    if data[:4] == INES_MAGIC and len(data) > 16:
        yield "without its iNES header", data[16:]
        plain = plain_ines_header(data[:16])
        if plain != data[:16]:
            yield "with a plain iNES header", plain + data[16:]
    if len(data) % 1024 == 512 and len(data) > 512:
        yield "without its 512-byte copier header", data[512:]


def match(data, accepted):
    """Return (form, bytes, md5) of the first form whose md5 is in accepted, else None."""
    for form, body in variants(data):
        digest = hashlib.md5(body).hexdigest()
        if digest in accepted:
            return form, body, digest
    return None


# ---- a ROM picked with no checksum to confirm it (patch_any.py): a cheap look at its header instead.
# The usual file name of a DS ROM, as worlds give it (Dawn of Sorrow's "CASTLEVANIA1_ACVEA4_00.nds"), is the
# title, the 4-letter game code with the 2-letter maker code, and the version, read from the ROM's header.
DS_NAME = re.compile(r"_([A-Z0-9]{4})[A-Z0-9]{2}_[0-9]{2}\.nds$", re.IGNORECASE)


def crc16(data):
    """CRC-16 as the DS header uses it (initial 0xFFFF, polynomial 0xA001, reflected)."""
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def header_problem(data, ending, usual=""):
    """Why this file cannot be the base ROM, judged by its header, or None if nothing is wrong (or the kind
    of file is not one whose header this knows). usual is the file name the world expects, if it gives one."""
    if ending == ".nds":
        if len(data) < 0x160 or crc16(data[:0x15E]) != int.from_bytes(data[0x15E:0x160], "little"):
            return "it is not a DS ROM, or it is damaged"
        want = DS_NAME.search(usual or "")
        got = data[0x0C:0x10].decode("ascii", "replace")
        if want and got.upper() != want.group(1).upper():
            return f"it is another DS game (game code {got}; this game's is {want.group(1).upper()})"
    elif ending == ".gba":
        if len(data) < 0xC0 or data[0xB2] != 0x96 or (-(sum(data[0xA0:0xBD]) + 0x19)) & 0xFF != data[0xBD]:
            return "it is not a GBA ROM, or it is damaged"
    return None
