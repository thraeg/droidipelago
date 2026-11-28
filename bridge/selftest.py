#!/usr/bin/env python3
"""Exercise a running bridge the way BizHawkClient does, without Archipelago.

usage: selftest.py [--port 43055] [--rom GAME.gba]                      full GBA checks
       selftest.py --ram DOMAIN [--expect DOMAIN:ADDR:HEXBYTES ...]     other systems: unaligned write and
                   read back in DOMAIN (old bytes restored), guards, and known values to compare
Checks: VERSION, PING, SYSTEM, HASH, MEMORY_SIZE, a ROM read against the file, write + read back in EWRAM
(the old bytes are put back), the same bytes seen through Combined WRAM and System Bus, a passing and a
failing GUARD, an unknown domain, and DISPLAY_MESSAGE (look for the text on RetroArch's screen).
"""
import argparse, base64, json, socket

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=43055)
ap.add_argument("--rom")
ap.add_argument("--ram")
ap.add_argument("--expect", action="append", default=[])
a = ap.parse_args()
s = socket.create_connection(("127.0.0.1", a.port)); f = s.makefile("rwb")
b64 = lambda b: base64.b64encode(bytes(b)).decode()


def line(text):
    f.write(text.encode() + b"\n"); f.flush(); return f.readline().decode().strip()


def req(*reqs):
    return json.loads(line(json.dumps(list(reqs))))


def read(domain, addr, size):
    return base64.b64decode(req({"type": "READ", "domain": domain, "address": addr, "size": size})[0]["value"])


fails = 0
def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name, detail)


check("VERSION", line("VERSION") == "1")
if a.ram:
    r = req({"type": "SYSTEM"}, {"type": "MEMORY_SIZE", "domain": a.ram})
    size = r[1]["value"]; print("system", r[0]["value"], a.ram, hex(size))
    for e in a.expect:
        dom, ad, hx = e.rsplit(":", 2)
        got = read(dom, int(ad, 0), len(bytes.fromhex(hx)))
        check(f"{dom} {ad} == {hx}", got == bytes.fromhex(hx), got.hex())
    addr = size - 0x1003                  # odd address, odd length: exercises byte-swapped domains
    old = read(a.ram, addr, 1501)
    new = bytes((i * 7 + 3) & 0xFF for i in range(1501))
    r = req({"type": "WRITE", "domain": a.ram, "address": addr, "value": b64(new)},
            {"type": "READ", "domain": a.ram, "address": addr, "size": 1501},
            {"type": "READ", "domain": a.ram, "address": addr + 5, "size": 3})
    check("unaligned write, read back", r[0]["type"] == "WRITE_RESPONSE" and base64.b64decode(r[1]["value"]) == new, str(r[0]))
    check("unaligned short read", base64.b64decode(r[2]["value"]) == new[5:8])
    r = req({"type": "GUARD", "domain": a.ram, "address": addr, "expected_data": b64(b"\x01nope")},
            {"type": "WRITE", "domain": a.ram, "address": addr, "value": b64(old)})
    check("failing GUARD blocks the write", r[1]["type"] == "GUARD_RESPONSE" and read(a.ram, addr, 1501) == new)
    r = req({"type": "GUARD", "domain": a.ram, "address": addr + 1, "expected_data": b64(new[1:6])},
            {"type": "WRITE", "domain": a.ram, "address": addr, "value": b64(old)})
    check("passing GUARD, bytes restored", r[0]["value"] is True and read(a.ram, addr, 1501) == old)
    r = req({"type": "READ", "domain": a.ram, "address": size - 2, "size": 8})
    check("read past the end is refused", r[0]["type"] == "ERROR", r[0].get("err", ""))
    print("FAILED" if fails else "all passed")
    raise SystemExit(1 if fails else 0)
r = req({"type": "PING"}, {"type": "SYSTEM"}, {"type": "HASH"}, {"type": "MEMORY_SIZE", "domain": "EWRAM"},
        {"type": "PREFERRED_CORES"})
check("PING/SYSTEM/HASH/MEMORY_SIZE", [x["type"] for x in r] == ["PONG", "SYSTEM_RESPONSE", "HASH_RESPONSE",
      "MEMORY_SIZE_RESPONSE", "PREFERRED_CORES_RESPONSE"] and r[3]["value"] == 0x40000, f"{r[1]['value']} {r[2]['value']}")
if a.rom:
    data = open(a.rom, "rb").read()
    check("ROM header matches file", read("ROM", 0xA0, 16) == data[0xA0:0xB0], str(data[0xA0:0xAC]))
    check("ROM 10000-byte read across chunks", read("ROM", 0x1234, 10000) == data[0x1234:0x1234 + 10000])
    check("ROM size", req({"type": "MEMORY_SIZE", "domain": "ROM"})[0]["value"] == len(data))
addr = 0x3F000                       # near the top of EWRAM
old = read("EWRAM", addr, 1500)
new = bytes((i * 7 + 3) & 0xFF for i in range(1500))
r = req({"type": "WRITE", "domain": "EWRAM", "address": addr, "value": b64(new)},
        {"type": "READ", "domain": "EWRAM", "address": addr, "size": 1500},
        {"type": "READ", "domain": "Combined WRAM", "address": 0x8000 + addr, "size": 1500},
        {"type": "READ", "domain": "System Bus", "address": 0x02000000 + addr, "size": 1500})
check("write 1500 bytes, read back", base64.b64decode(r[1]["value"]) == new)
check("same through Combined WRAM", base64.b64decode(r[2]["value"]) == new)
check("same through System Bus", base64.b64decode(r[3]["value"]) == new)
r = req({"type": "READ", "domain": "Combined WRAM", "address": 0x7FF0, "size": 0x20})
check("Combined WRAM read across the IWRAM/EWRAM seam", len(base64.b64decode(r[0]["value"])) == 0x20)
r = req({"type": "GUARD", "domain": "EWRAM", "address": addr, "expected_data": b64(new[:8])},
        {"type": "WRITE", "domain": "EWRAM", "address": addr, "value": b64(old)})
check("passing GUARD lets the write through", r[0]["value"] is True and r[1]["type"] == "WRITE_RESPONSE" and read("EWRAM", addr, 1500) == old)
r = req({"type": "GUARD", "domain": "EWRAM", "address": addr, "expected_data": b64(b"\x01nope")},
        {"type": "WRITE", "domain": "EWRAM", "address": addr, "value": b64(new)},
        {"type": "READ", "domain": "EWRAM", "address": addr, "size": 4})
check("failing GUARD blocks what follows", all(x == {"type": "GUARD_RESPONSE", "value": False, "address": addr} for x in r)
      and read("EWRAM", addr, 1500) == old)
r = req({"type": "READ", "domain": "No Such Domain", "address": 0, "size": 1}, {"type": "PING"})
check("unknown domain gives ERROR, rest still answered", r[0]["type"] == "ERROR" and r[1]["type"] == "PONG", r[0].get("err", "")[:50])
r = req({"type": "LOCK"}, {"type": "UNLOCK"}, {"type": "SET_MESSAGE_INTERVAL", "value": 0.5},
        {"type": "DISPLAY_MESSAGE", "message": "Droidipelago bridge self-test"}, {"type": "BOGUS"})
check("LOCK/UNLOCK/messages/unknown", [x["type"] for x in r] == ["LOCKED", "UNLOCKED", "SET_MESSAGE_INTERVAL_RESPONSE",
      "DISPLAY_MESSAGE_RESPONSE", "ERROR"])
print("FAILED" if fails else "all passed")
raise SystemExit(1 if fails else 0)
