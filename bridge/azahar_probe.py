#!/usr/bin/env python3
"""Talk to Azahar's (or Citra's) scripting RPC server the way the 3DS Archipelago clients do.

Unofficial; not affiliated with or endorsed by Archipelago, Azahar or Citra.

The 3DS clients (A Link Between Worlds, Mario & Luigi: Dream Team) send UDP packets to port 45987:
a 16-byte header (version, id, type, data length; little-endian u32s) and two u32 arguments. Azahar 2127 and
later speak version 2 and answer any other version with an empty reply; 2126 and earlier, and Citra, speak
version 1.
The clients try 2, then 1. Memory addresses are the game process's virtual addresses, once the process is
selected with SetGetProcess.

usage: azahar_probe.py [--host 127.0.0.1] [--title 0x00040000000EC300] [--read ADDR LEN] [--write ADDR HEX]

With no --title it lists the processes and picks the one whose title id is not a system one (0x00040000...).
It is meant for checking, on a handheld, that a program in the DroidDeck session reaches Azahar for Android
over loopback UDP (RPC server turned on in Azahar's settings, a game running).
"""
from __future__ import annotations

import argparse
import socket
import struct
import sys
import time

PORT = 45987
READ, WRITE, PROCESS_LIST, SET_GET_PROCESS = 1, 2, 3, 4
MAX_DATA = {1: 1024, 2: 32 * 1024}   # v1 (Azahar 2126, recent Citra): 1 KiB a packet; v2: 32 KiB


class Azahar:
    def __init__(self, host: str, timeout: float = 1.0):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.connect((host, PORT))
        self.sock.settimeout(timeout)
        self.version = 0
        self.id = 0

    def call(self, ptype: int, data: bytes, tries: int = 3) -> bytes:
        for _ in range(tries):
            self.id = (self.id + 1) & 0xFFFFFFFF
            self.sock.send(struct.pack("<IIII", self.version, self.id, ptype, len(data)) + data)
            try:
                while True:
                    reply = self.sock.recv(65536)
                    if len(reply) < 16:
                        continue
                    ver, rid, rtype, size = struct.unpack("<IIII", reply[:16])
                    if (ver, rid, rtype) == (self.version, self.id, ptype):
                        return reply[16:16 + size]
            except (socket.timeout, ConnectionRefusedError):
                continue
        raise TimeoutError(f"no answer to request type {ptype} (version {self.version})")

    def negotiate(self) -> int:
        for v in (2, 1):
            self.version = v
            try:
                # A server that does not speak this version answers with an empty body (Azahar 2127 for
                # version 1) or not at all; a real answer to "get process" carries the 4-byte process id.
                if len(self.call(SET_GET_PROCESS, struct.pack("<II", 0, 0), tries=2)) >= 4:
                    return v
            except TimeoutError:
                pass
        raise TimeoutError("Azahar did not answer (RPC server off, no game running, or not reachable)")

    def processes(self) -> list[tuple[int, int, str]]:
        out, start = [], 0
        while True:
            r = self.call(PROCESS_LIST, struct.pack("<II", start, 0x7FFFFFFF))
            count = struct.unpack("<I", r[:4])[0] if len(r) >= 4 else 0
            if count == 0:
                return out
            for i in range(count):
                pid, tid = struct.unpack("<IQ", r[4 + i * 20:16 + i * 20])
                name = r[16 + i * 20:24 + i * 20].split(b"\0")[0].decode("ascii", "replace")
                out.append((pid, tid, name))
            start += count

    def select(self, pid: int):
        self.call(SET_GET_PROCESS, struct.pack("<II", 1, pid))

    def read(self, addr: int, n: int) -> bytes:
        out = b""
        step = MAX_DATA[self.version]
        while n > 0:
            k = min(n, step)
            out += self.call(READ, struct.pack("<II", addr, k))
            addr, n = addr + k, n - k
        return out

    def write(self, addr: int, data: bytes):
        step = MAX_DATA[self.version] - 8
        for o in range(0, len(data), step):
            chunk = data[o:o + step]
            self.call(WRITE, struct.pack("<II", addr + o, len(chunk)) + chunk)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--title", type=lambda s: int(s, 0))
    p.add_argument("--read", nargs=2, metavar=("ADDR", "LEN"))
    p.add_argument("--write", nargs=2, metavar=("ADDR", "HEX"))
    a = p.parse_args()
    az = Azahar(a.host)
    t = time.perf_counter()
    print(f"protocol version {az.negotiate()} ({1000 * (time.perf_counter() - t):.1f} ms)")
    procs = az.processes()
    for pid, tid, name in procs:
        print(f"  pid {pid:3d}  title {tid:016x}  {name}")
    pick = [x for x in procs if (a.title is not None and x[1] == a.title)
            or (a.title is None and (x[1] >> 32) == 0x00040000)]
    if not pick:
        sys.exit("no game process found")
    pid, tid, name = pick[0]
    az.select(pid)
    print(f"selected pid {pid} ({tid:016x} {name})")
    if a.write:
        az.write(int(a.write[0], 0), bytes.fromhex(a.write[1]))
        print("written")
    if a.read:
        t = time.perf_counter()
        data = az.read(int(a.read[0], 0), int(a.read[1], 0))
        print(f"read {len(data)} bytes in {1000 * (time.perf_counter() - t):.1f} ms: {data[:64].hex()}")


if __name__ == "__main__":
    main()
