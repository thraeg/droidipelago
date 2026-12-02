"""Forms of a ROM file to compare with the checksums a world accepts.

Some worlds checksum the ROM without the header that dumps usually carry: Mega Man 2 and 3 hash the NES ROM
without its 16-byte iNES header, and SNES dumps may carry a 512-byte copier header. A ROM that matches only
without its header is passed on in that form; the worlds that want the header put it back themselves.
"""
import hashlib

INES_MAGIC = b"NES\x1a"


def variants(data):
    """Yield (form, bytes): the file as it is, then without a header it may carry."""
    yield "as is", data
    if data[:4] == INES_MAGIC and len(data) > 16:
        yield "without its iNES header", data[16:]
    if len(data) % 1024 == 512 and len(data) > 512:
        yield "without its 512-byte copier header", data[512:]


def match(data, accepted):
    """Return (form, bytes, md5) of the first form whose md5 is in accepted, else None."""
    for form, body in variants(data):
        digest = hashlib.md5(body).hexdigest()
        if digest in accepted:
            return form, body, digest
    return None
