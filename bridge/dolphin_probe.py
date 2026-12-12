#!/usr/bin/env python3
"""Check Dolphin's GDB stub through the dolphin_memory_engine stand-in in dme_shim/, the way a client uses it.

Unofficial; not affiliated with or endorsed by Archipelago or Dolphin.

usage: dolphin_probe.py [--addr 127.0.0.1:2345] [--seconds 30] [--scratch 0x80001800]

Hooks, prints the game id (the first 6 bytes of MEM1), reads 64 KiB of MEM1 and times it, writes a word to a
scratch address, reads it back and restores it, then polls a 4-byte read for --seconds and reports how long
each took. --scratch must be an address the game does not use (the default is in the low-memory area below
the game's code that cheat code handlers use); --no-write skips the write.
"""
from __future__ import annotations

import argparse
import os
import statistics
import sys
import time

p = argparse.ArgumentParser()
p.add_argument("--addr", default=None)
p.add_argument("--seconds", type=float, default=30)
p.add_argument("--scratch", type=lambda s: int(s, 0), default=0x80001800)
p.add_argument("--no-write", action="store_true")
args = p.parse_args()
if args.addr:
    os.environ["DROIDIPELAGO_DOLPHIN_GDB"] = args.addr
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "dme_shim"))
import dolphin_memory_engine as dme  # noqa: E402

for _ in range(30):
    dme.hook()
    if dme.is_hooked():
        break
    time.sleep(1)
else:
    sys.exit(f"not hooked: {dme.get_status()!r}")
print("hooked:", dme.get_status().name, "module:", dme.__file__)

gid = dme.read_bytes(0x80000000, 6)
print("game id:", gid.decode("ascii", "replace"))

t = time.perf_counter()
blob = dme.read_bytes(0x80000000, 0x10000)
print(f"read 64 KiB in {1000 * (time.perf_counter() - t):.1f} ms, first bytes {blob[:8].hex()}")

if not args.no_write:
    old = dme.read_word(args.scratch)
    dme.write_word(args.scratch, 0xA5C3E10F)
    back = dme.read_word(args.scratch)
    dme.write_word(args.scratch, old)
    print(f"write/read back at {args.scratch:#x}: {back:#010x} ({'ok' if back == 0xA5C3E10F else 'MISMATCH'}),"
          f" restored {dme.read_word(args.scratch):#010x}")

lat = []
end = time.monotonic() + args.seconds
while time.monotonic() < end:
    t = time.perf_counter()
    dme.read_bytes(0x80000000, 4)
    lat.append(1000 * (time.perf_counter() - t))
    time.sleep(0.1)          # roughly what the GameCube clients do (they poll a few times a second)
lat.sort()
print(f"{len(lat)} reads: median {statistics.median(lat):.2f} ms, p95 {lat[int(0.95 * len(lat))]:.2f} ms,"
      f" max {lat[-1]:.2f} ms")
