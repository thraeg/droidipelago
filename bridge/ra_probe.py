#!/usr/bin/env python3
"""Find which addresses a running RetroArch core answers READ_CORE_MEMORY for.

RetroArch has no command that lists the core's memory map, so this samples the 32-bit address space
(every 64 KiB by default), merges neighbouring hits into ranges, then narrows each range's edges.
Ranges that are mirrors of one another show the same sample bytes. Never sends GET_STATUS.

usage: ra_probe.py [--ra-port 55355] [--step 0x10000] [--from 0] [--to 0x100000000]
       ra_probe.py --ask "READ_CORE_RAM 0 16" [--ask ...]     send raw commands and print the replies
"""
import argparse
import socket


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ra-port", type=int, default=55355)
    ap.add_argument("--step", type=lambda x: int(x, 0), default=0x10000)
    ap.add_argument("--from", dest="lo", type=lambda x: int(x, 0), default=0)
    ap.add_argument("--to", dest="hi", type=lambda x: int(x, 0), default=1 << 32)
    ap.add_argument("--ask", action="append", help="send this command and print the reply (repeatable)")
    a = ap.parse_args()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(1.5)
    dest = ("127.0.0.1", a.ra_port)

    def ask(addrs, n=8):
        out = {}
        for i in range(0, len(addrs), 48):
            part = addrs[i:i + 48]
            for x in part:
                s.sendto(f"READ_CORE_MEMORY {x:x} {n}".encode(), dest)
            for _ in part:
                tok = s.recvfrom(65535)[0].decode().split()
                out[int(tok[1], 16)] = None if tok[2] == "-1" else bytes.fromhex("".join(tok[2:]))
        return out

    s.sendto(b"VERSION", dest)
    print("RetroArch", s.recvfrom(100)[0].decode().strip())
    if a.ask:
        for c in a.ask:
            if c.split()[0] == "GET_STATUS":
                raise SystemExit("GET_STATUS crashes RetroArch 1.22.2; not sending it")
            s.sendto(c.encode(), dest)
            try:
                print(c, "->", s.recvfrom(65535)[0].decode().strip()[:200])
            except socket.timeout:
                print(c, "-> (no reply)")
        return
    hits = ask(list(range(a.lo, a.hi, a.step)))
    ranges, start, prev = [], None, None
    for addr in sorted(hits):
        if hits[addr] is not None:
            if start is None:
                start = addr
            prev = addr
        elif start is not None:
            ranges.append((start, prev)); start = None
    if start is not None:
        ranges.append((start, prev))

    def edge(good, bad):          # last readable address between a readable and an unreadable one
        while abs(bad - good) > 1:
            mid = (good + bad) // 2
            if ask([mid], 1)[mid] is not None:
                good = mid
            else:
                bad = mid
        return good

    print(f"{'start':>10} {'end':>10} {'size':>10}  first bytes")
    for lo, hi in ranges:
        lo2 = edge(lo, lo - a.step) if lo - a.step >= 0 and lo > a.lo else lo
        hi2 = edge(hi, hi + a.step) if hi + a.step < (1 << 32) else hi + a.step - 1
        print(f"{lo2:10x} {hi2:10x} {hi2 - lo2 + 1:10x}  {hits[lo].hex(' ')}")
    if not ranges:
        print("nothing readable (no memory map, or no game loaded)")


if __name__ == "__main__":
    main()
