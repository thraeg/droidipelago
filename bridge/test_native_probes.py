#!/usr/bin/env python3
"""Offline tests for dme_shim (Dolphin GDB stub) and azahar_probe.py (Azahar RPC), against stand-in servers.

The stand-ins copy the behaviour read in the emulators' source (Dolphin 2609b `Core/PowerPC/GDBStub.cpp`,
Azahar 2127.1 `src/core/rpc/`), including the awkward parts: Dolphin holds the CPU until the debugger sends
`c`, accepts one connection per boot and acks every packet with `+`; Azahar 2127 answers packets of any version
but 2 with an empty reply. They are not the emulators: a run against the real ones is still needed.

usage: python3 -I test_native_probes.py      (exits non-zero on failure)
"""
from __future__ import annotations

import os
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "dme_shim"))
sys.path.insert(0, HERE)


def cs(b: bytes) -> bytes:
    return b"%02x" % (sum(b) & 0xFF)


class FakeDolphin(threading.Thread):
    """MEM1 at 0x80000000 (24 MiB), game id GM8E01. One client, then the listener closes, like Dolphin."""

    def __init__(self):
        super().__init__(daemon=True)
        self.mem = bytearray(0x1800000)
        self.mem[0:6] = b"GM8E01"
        self.running = False
        self.translation_off = 0                 # next N RAM requests get E00, as during an exception handler
        self.paused = threading.Event()          # set while the emulation is paused: requests wait
        self.reads = 0                           # `m` packets answered
        self.writes = []                         # (address, length) of every M that changed memory
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(1)
        self.port = self.srv.getsockname()[1]

    def reply(self, c, body: bytes):
        c.sendall(b"+$" + body + b"#" + cs(body))

    def run(self):
        c, _ = self.srv.accept()
        self.srv.close()                         # Dolphin closes its listening socket after accept
        buf = b""
        while True:
            data = c.recv(65536)
            if not data:
                return
            buf += data
            while True:
                buf = buf.lstrip(b"+")
                s, e = buf.find(b"$"), buf.find(b"#")
                if s < 0 or e < 0 or len(buf) < e + 3:
                    break
                body, buf = buf[s + 1:e], buf[e + 3:]
                if body == b"c":
                    c.sendall(b"+")
                    self.running = True          # no reply to continue
                    continue
                if not self.running:
                    raise AssertionError("memory request before continue: real Dolphin would answer, "
                                         "but the shim must let the game run first")
                while self.paused.is_set():
                    time.sleep(0.01)
                if body[:1] == b"m":
                    self.reads += 1
                    a, n = (int(x, 16) for x in body[1:].split(b","))
                    if not 0x80000000 <= a < 0x81800000 or self.translation_off:
                        self.translation_off = max(0, self.translation_off - 1)
                        self.reply(c, b"E00")
                    else:
                        o = a - 0x80000000
                        self.reply(c, self.mem[o:o + n].hex().upper().encode())   # Dolphin: upper case
                elif body[:1] == b"M":
                    head, hexdata = body[1:].split(b":")
                    a, n = (int(x, 16) for x in head.split(b","))
                    if not 0x80000000 <= a < 0x81800000 or self.translation_off:
                        self.translation_off = max(0, self.translation_off - 1)
                        self.reply(c, b"E00")
                    else:
                        o = a - 0x80000000
                        self.mem[o:o + n] = bytes.fromhex(hexdata.decode())
                        self.writes.append((a, n))
                        self.reply(c, b"OK")
                else:
                    self.reply(c, b"")


class FakeAzahar(threading.Thread):
    """Version-2-only RPC server with one game process (pid 37, ALBW US title id)."""

    def __init__(self):
        super().__init__(daemon=True)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        self.mem = {0x00100000 + i: (i * 7) & 0xFF for i in range(0x10000)}
        self.selected = 0xFFFFFFFF

    def run(self):
        while True:
            pkt, peer = self.sock.recvfrom(65536)
            ver, pid, ptype, size = struct.unpack("<IIII", pkt[:16])
            if size != len(pkt) - 16:
                continue
            if ver != 2:                         # Azahar 2127: wrong version, empty reply (seen on 2127.1)
                self.sock.sendto(struct.pack("<IIII", ver, pid, ptype, 0), peer)
                continue
            a1, a2 = struct.unpack("<II", pkt[16:24])
            if ptype == 1:
                out = bytes(self.mem.get(a1 + i, 0) for i in range(a2))
            elif ptype == 2:
                for i, b in enumerate(pkt[24:24 + a2]):
                    self.mem[a1 + i] = b
                out = b""
            elif ptype == 3:
                procs = [(1, 0x0004013000001002, b"sm"), (37, 0x00040000000EC300, b"albw")][a1:a1 + a2]
                out = struct.pack("<I", len(procs)) + b"".join(
                    struct.pack("<IQ", p, t) + n.ljust(8, b"\0") for p, t, n in procs)
            elif ptype == 4:
                if a1 == 0:
                    out = struct.pack("<I", self.selected)
                else:
                    self.selected, out = a2, b""
            else:
                continue
            self.sock.sendto(struct.pack("<IIII", 2, pid, ptype, len(out)) + out, peer)


def test_dolphin():
    fake = FakeDolphin()
    fake.start()
    os.environ["DROIDIPELAGO_DOLPHIN_GDB"] = f"127.0.0.1:{fake.port}"
    log = os.path.join(tempfile.mkdtemp(), "gdb.log")
    os.environ["DROIDIPELAGO_DOLPHIN_GDB_LOG"] = log
    import dolphin_memory_engine as dme
    assert not dme.is_hooked()
    dme.hook()
    assert dme.is_hooked(), dme.get_status()
    assert dme.read_bytes(0x80000000, 6) == b"GM8E01"
    big = dme.read_bytes(0x80000000, 0x5000)     # several chunks, pipelined
    assert big[:6] == b"GM8E01" and len(big) == 0x5000
    assert dme.read_bytes(0x80000000, 0) == b""  # no packets: the log line must not fail
    assert len(open(log).read().splitlines()) == 3, open(log).read()
    dme.write_word(0x80001810, 0xEC00F828)
    assert dme.read_word(0x80001810) == 0xEC00F828             # a reply starting with "E" is data
    dme.write_word(0x80001800, 0x12345678)
    assert dme.read_word(0x80001800) == 0x12345678
    assert dme.read_bytes(0x80001800, 4) == bytes.fromhex("12345678")   # big-endian, as on the console
    dme.write_float(0x80001804, 1.5)
    assert dme.read_float(0x80001804) == 1.5
    dme.write_word(0x80001808, 0x80001800)
    assert dme.follow_pointers(0x80001808, [4]) == 0x80001804
    dme.write_bytes(0x80002000, bytes(range(256)) * 20)                 # 5120 bytes, three packets
    assert dme.read_bytes(0x80002000, 5120) == bytes(range(256)) * 20
    try:
        dme.read_bytes(0x10000000, 4)
        raise AssertionError("read outside RAM should fail")
    except RuntimeError:
        pass
    assert dme.is_hooked()                       # an E00 answer does not drop the connection
    fake.translation_off = 3                     # the stub polled during an exception handler: E00, then data
    assert dme.read_bytes(0x80000000, 0x1800)[:6] == b"GM8E01"
    fake.translation_off = 2
    dme.write_word(0x80001800, 0x0BADF00D)
    assert dme.read_word(0x80001800) == 0x0BADF00D
    fake.translation_off = 1000                  # never comes back: fails after RETRIES, connection kept
    try:
        dme.read_word(0x80000000)
        raise AssertionError("endless E00 should fail")
    except RuntimeError:
        pass
    fake.translation_off = 0
    assert dme.is_hooked()
    # Writes that change nothing send no M (each M makes Dolphin throw away its compiled code); others send
    # only the bytes that differ.
    fake.writes.clear()
    dme.write_word(0x80001800, 0x0BADF00D)
    dme.write_bytes(0x80002000, bytes(range(256)) * 20)
    assert fake.writes == [], fake.writes
    dme.write_bytes(0x80004000, b"\0\0\x07\0\x09\0")
    assert fake.writes == [(0x80004002, 3)], fake.writes
    assert dme.read_bytes(0x80004000, 6) == b"\0\0\x07\0\x09\0"
    # Small reads come from a block read at most CACHE_MS ago; a write empties the cache.
    dme.CACHE_MS = 60000
    dme._stub.blocks.clear()
    fake.reads = 0
    assert [dme.read_byte(0x80000000) for _ in range(50)] == [ord("G")] * 50
    assert dme.read_bytes(0x80000001, 5) == b"M8E01" and fake.reads == 1, fake.reads
    assert dme.read_bytes(0x800040FE, 4) == bytes(4) and fake.reads == 3, fake.reads    # two blocks
    assert dme.read_bytes(0x817FFFFC, 4) == bytes(4)                    # the last block of MEM1
    fake.mem[0x4000] = 5                         # the game changed it since: the comparison must not use the cache
    dme.write_byte(0x80004000, 0)
    assert fake.mem[0x4000] == 0
    dme.write_byte(0x80004001, 9)
    assert dme.read_bytes(0x80004000, 2) == b"\0\x09"
    dme.CACHE_MS = 16
    fake.mem[0x4001] = 10
    time.sleep(0.05)
    assert dme.read_byte(0x80004001) == 10
    # Paused longer than the timeout: the reads fail, and their late answers are not taken for later ones.
    dme.TIMEOUT = 0.2
    dme._stub.sock.settimeout(0.2)
    fake.paused.set()
    for address in (0x80000000, 0x80004000):
        try:
            dme.read_bytes(address, 2)
            raise AssertionError("a read should time out while paused")
        except RuntimeError:
            pass
    fake.paused.clear()
    time.sleep(0.05)
    assert dme.read_bytes(0x80004000, 2) == b"\0\x0a" and dme.read_bytes(0x80000000, 6) == b"GM8E01"
    dme.un_hook()
    dme.hook()                                   # same connection kept: Dolphin takes no second one
    assert dme.is_hooked() and dme.read_byte(0x80000000) == ord("G")
    print("dolphin shim: ok")


ALIAS_CHILD = r"""
import os, sys, tempfile
import dolphin_memory_engine_ttyd as ttyd           # Paper Mario TTYD's name for its own build
ttyd.hook()
assert ttyd.is_hooked() and ttyd.read_bytes(0x80000000, 6) == b"GM8E01"
own = tempfile.mkdtemp()                            # Pikmin 2: its own copy first on sys.path, then re-import
os.mkdir(os.path.join(own, "dolphin_memory_engine"))
with open(os.path.join(own, "dolphin_memory_engine", "__init__.py"), "w") as f:
    f.write("raise ImportError('the client's own build was imported')")
sys.path.insert(0, own)
for name in list(sys.modules):
    if name == "dolphin_memory_engine" or name.startswith("dolphin_memory_engine."):
        del sys.modules[name]
import dolphin_memory_engine
assert dolphin_memory_engine is ttyd, "a second copy of the shim would open a second connection"
assert dolphin_memory_engine.is_hooked() and dolphin_memory_engine.read_byte(0x80000000) == ord("G")
print("ok")
"""


def test_alias():
    """sitecustomize.py sends dolphin_memory_engine_ttyd and a re-imported dolphin_memory_engine to one shim."""
    fake = FakeDolphin()                         # takes one connection only, like Dolphin
    fake.start()
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env.update(PYTHONPATH=os.path.join(HERE, "dme_shim"), DROIDIPELAGO_DOLPHIN_GDB=f"127.0.0.1:{fake.port}")
    env.pop("DROIDIPELAGO_DOLPHIN_GDB_LOG", None)
    run = subprocess.run([sys.executable, "-s", "-c", ALIAS_CHILD], env=env, cwd=tempfile.mkdtemp(),
                         capture_output=True, text=True, timeout=60)
    assert run.returncode == 0 and run.stdout.strip() == "ok", run.stdout + run.stderr
    print("dolphin import aliases: ok")


def test_azahar():
    import azahar_probe
    azahar_probe.PORT = None
    fake = FakeAzahar()
    fake.start()
    az = azahar_probe.Azahar.__new__(azahar_probe.Azahar)
    az.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    az.sock.connect(("127.0.0.1", fake.port))
    az.sock.settimeout(0.3)
    az.version, az.id = 0, 0
    assert az.negotiate() == 2
    procs = az.processes()
    assert [p[0] for p in procs] == [1, 37] and procs[1][2] == "albw", procs
    az.select(37)
    assert az.read(0x00100000, 4) == bytes([0, 7, 14, 21])
    az.write(0x00100010, b"\xde\xad\xbe\xef")
    assert az.read(0x00100010, 4) == b"\xde\xad\xbe\xef"
    assert len(az.read(0x00100000, 40000)) == 40000                  # two packets at 32 KiB
    print("azahar probe: ok")


if __name__ == "__main__":
    test_dolphin()
    test_alias()
    test_azahar()
