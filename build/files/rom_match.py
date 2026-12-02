"""Forms of a ROM file to compare with the checksums a world accepts.

Some worlds checksum the ROM without the header that dumps usually carry: Mega Man 2 and 3 hash the NES ROM
without its 16-byte iNES header, and SNES dumps may carry a 512-byte copier header. A ROM that matches only
without its header is passed on in that form; the worlds that want the header put it back themselves.
The Legend of Zelda checksums the file with an old-style iNES header, so a NES 2.0 header is also tried
rewritten that way.
"""
import hashlib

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
