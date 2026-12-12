#!/usr/bin/env python3
"""bridge/ra_bridge.py against a fake RetroArch: a UDP responder that speaks the network commands the bridge uses
(VERSION, READ_/WRITE_CORE_MEMORY, READ_/WRITE_CORE_RAM) over made-up memory, and can drop, reorder or add
replies. Needs no emulator, no ROM and no display.

Checks: replies paired with their commands when they come back out of order, a stray reply ignored, an unanswered
read sent again, an unanswered write never sent again, a read cut short at the end of a core memory area
finished with a second read, RAM writes (which get no reply) checked by reading back, a closed port and a silent
RetroArch reported as gone, and the bridge's own request handling: a failed GUARD stops the writes after it, a
bad domain fails only its own request, and BizHawk's Combined WRAM is split across IWRAM and EWRAM.

usage: python3 tools/test-bridge.py        exit code: number of failed checks
"""
import argparse
import asyncio
import base64
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bridge"))
import ra_bridge  # noqa: E402
from ra_bridge import Bridge, RetroArch, RetroArchError, RetroArchGone  # noqa: E402

ra_bridge.RESEND_AFTER = 0.2            # the real 1 s would only make the test slower
ra_bridge.log = lambda *a: None

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print(f"FAIL {name}" + (f": {detail}" if detail else ""))


class FakeRetroArch(asyncio.DatagramProtocol):
    """Memory is a dict of address -> byte (0 where unset), shared by the "mem" and "ram" spaces' own dicts."""

    def __init__(self):
        self.mem: dict[int, int] = {}
        self.ram: dict[int, int] = {}
        self.got: list[str] = []
        self.drop_once: set[str] = set()      # commands whose first reply is never sent
        self.reverse = False                  # send each batch's replies in reverse order
        self.stray_first = False              # send a reply to no command before the real ones
        self.silent = False                   # no replies at all
        self.ram_writes_ignored = False
        self.area_end: int | None = None      # a read that crosses this address stops there (end of an area)
        self.pending: list[tuple[bytes, tuple]] = []
        self.transport = None

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        cmd = data.decode("latin-1")
        self.got.append(cmd)
        reply = self.answer(cmd)
        if reply is None or self.silent:
            return
        if cmd in self.drop_once:
            self.drop_once.discard(cmd)
            return
        self.pending.append((reply.encode("latin-1"), addr))
        if len(self.pending) == 1:
            asyncio.get_running_loop().call_later(0.02, self.flush)

    def flush(self):
        out, self.pending = self.pending, []
        if self.stray_first and out:
            self.transport.sendto(b"READ_CORE_MEMORY 7fff0000 00", out[0][1])
        for data, addr in (reversed(out) if self.reverse else out):
            self.transport.sendto(data, addr)

    def answer(self, cmd: str):
        tok = cmd.split()
        if tok[0] == "VERSION":
            return "1.19.1\n"
        space = self.ram if tok[0].endswith("_RAM") else self.mem
        addr = int(tok[1], 16)
        if tok[0].startswith("READ"):
            n = int(tok[2])
            if self.area_end is not None and addr < self.area_end < addr + n:
                n = self.area_end - addr
            return f"{tok[0]} {tok[1]} " + " ".join(f"{space.get(addr + i, 0):02X}" for i in range(n))
        data = [int(b, 16) for b in tok[2:]]
        if tok[0] == "WRITE_CORE_RAM":
            if not self.ram_writes_ignored:
                for i, b in enumerate(data):
                    space[addr + i] = b
            return None                        # RetroArch sends nothing back for RAM writes
        for i, b in enumerate(data):
            space[addr + i] = b
        return f"{tok[0]} {tok[1]} {len(data)}"


async def main():
    loop = asyncio.get_running_loop()
    transport, fake = await loop.create_datagram_endpoint(FakeRetroArch, local_addr=("127.0.0.1", 0))
    port = transport.get_extra_info("sockname")[1]
    ra = RetroArch(port, 1.0)
    await ra.open()
    fake.mem.update({0x02000000 + i: i & 0xFF for i in range(0x200)})

    # Replies out of order and a stray one: each still goes with its own command.
    fake.reverse = fake.stray_first = True
    got = await ra.read_many([("mem", 0x02000000, 4), ("mem", 0x02000010, 2), ("mem", 0x02000100, 3)])
    check("out-of-order replies paired", got == [bytes([0, 1, 2, 3]), bytes([0x10, 0x11]), bytes([0, 1, 2])], repr(got))
    fake.reverse = fake.stray_first = False

    # A read whose reply never comes is sent again, and then answered.
    cmd = "READ_CORE_MEMORY 2000020 4"
    fake.drop_once.add(cmd); fake.got.clear()
    got = await ra.read_many([("mem", 0x02000020, 4)])
    check("unanswered read sent again", got == [bytes([0x20, 0x21, 0x22, 0x23])] and fake.got.count(cmd) == 2,
          f"{got!r}, sent {fake.got.count(cmd)} times")

    # A write whose reply never comes is never sent again (it could undo what the game did in between).
    cmd = "WRITE_CORE_MEMORY 2000030 AA"
    fake.drop_once.add(cmd); fake.got.clear()
    try:
        await ra.write_many([("mem", 0x02000030, b"\xaa")])
        check("unanswered write reported", False, "no error")
    except RetroArchGone:
        check("unanswered write reported", True)
    check("unanswered write sent once", fake.got.count(cmd) == 1, f"sent {fake.got.count(cmd)} times")
    check("the write itself landed once", fake.mem.get(0x02000030) == 0xAA)

    # A read that crosses the end of a core memory area comes back short; the rest is read on its own.
    fake.area_end = 0x02000100; fake.got.clear()
    got = await ra.read_many([("mem", 0x020000FE, 4)])
    check("short read finished", got == [bytes([0xFE, 0xFF, 0x00, 0x01])], repr(got))
    check("short read: second read from the area end", "READ_CORE_MEMORY 2000100 2" in fake.got, repr(fake.got))
    fake.area_end = None

    # RAM writes get no reply: the bridge reads them back in the same burst.
    await ra.write_many([("ram", 0x40, b"\x01\x02\x03")])
    check("RAM write checked", [fake.ram.get(0x40 + i) for i in range(3)] == [1, 2, 3])
    fake.ram_writes_ignored = True
    try:
        await ra.write_many([("ram", 0x50, b"\x09")])
        check("RAM write that did not take", False, "no error")
    except RetroArchError as e:
        check("RAM write that did not take", "did not take" in str(e), str(e))
    fake.ram_writes_ignored = False

    # A RetroArch that has stopped answering is reported as gone, after the timeout and no sooner.
    fake.silent = True
    t0 = loop.time()
    try:
        await ra.ask(["READ_CORE_MEMORY 2000000 4"], 0.6)
        check("silent RetroArch reported", False, "no error")
    except RetroArchGone:
        dt = loop.time() - t0
        check("silent RetroArch reported after its timeout", 0.5 <= dt < 2.0, f"{dt:.2f}s")
    fake.silent = False

    # The bridge's request handling, as BizHawkClient sends it.
    b64 = lambda d: base64.b64encode(d).decode()
    args = argparse.Namespace(ra_port=port, ra_timeout=1.0, system="GBA", core=None, rom=None)
    br = Bridge(args)
    br.ra = ra; br.mem.ra = ra
    res = await br.handle([
        {"type": "GUARD", "domain": "EWRAM", "address": 0x10, "expected_data": b64(bytes([0x10, 0x11]))},
        {"type": "READ", "domain": "EWRAM", "address": 0x12, "size": 2},
        {"type": "WRITE", "domain": "EWRAM", "address": 0x40, "value": b64(b"\x55")},
    ])
    check("passing guard, read, write", res[0]["value"] is True and base64.b64decode(res[1]["value"]) == b"\x12\x13"
          and res[2]["type"] == "WRITE_RESPONSE" and fake.mem.get(0x02000040) == 0x55, repr(res))
    res = await br.handle([
        {"type": "GUARD", "domain": "EWRAM", "address": 0x10, "expected_data": b64(b"\xff\xff")},
        {"type": "WRITE", "domain": "EWRAM", "address": 0x41, "value": b64(b"\x66")},
    ])
    check("failed guard stops the write after it", res[0]["value"] is False and res[1] == res[0]
          and fake.mem.get(0x02000041, 0x41) == 0x41, repr(res))
    res = await br.handle([
        {"type": "READ", "domain": "EWRAM", "address": 0x0, "size": 1},
        {"type": "READ", "domain": "Nonesuch", "address": 0x0, "size": 1},
        {"type": "READ", "domain": "EWRAM", "address": 0x1, "size": 1},
    ])
    check("a bad domain fails only its own read", res[0]["type"] == "READ_RESPONSE" and res[1]["type"] == "ERROR"
          and base64.b64decode(res[2]["value"]) == b"\x01", repr(res))
    fake.mem.update({0x03007FFE: 0xAB, 0x03007FFF: 0xCD})
    res = await br.handle([{"type": "READ", "domain": "Combined WRAM", "address": 0x7FFE, "size": 4}])
    check("Combined WRAM read across IWRAM and EWRAM", base64.b64decode(res[0]["value"]) == bytes([0xAB, 0xCD, 0, 1]),
          repr(res))
    res = await br.handle([{"type": "READ", "domain": "EWRAM", "address": 0x3FFFF, "size": 2}])
    check("a read past the domain's end is refused", res[0]["type"] == "ERROR", repr(res))
    check("unknown request", br.simple({"type": "NONESUCH"})["type"] == "ERROR")

    # A port nobody listens on: the bridge learns it at once (ICMP port unreachable), not after its timeout.
    transport.close()
    await asyncio.sleep(0.1)
    t0 = loop.time()
    try:
        await ra.ask(["VERSION"], 3.0)
        check("closed port reported", False, "no error")
    except RetroArchGone:
        check("closed port reported quickly", loop.time() - t0 < 2.5, f"{loop.time() - t0:.2f}s")


asyncio.run(main())
print(f"bridge: {passed} passed, {failed} failed")
sys.exit(failed)
