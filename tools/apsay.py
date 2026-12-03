"""Connect to an Archipelago room as a text-only client for one slot, say things, and print what comes back.

usage: apsay.py <host:port> <slot name> <game> [--check <location id> ...] [--check-first <n>] [message ...]
Used for testing: "!getitem Missile" asks the server to give that slot an item (only if the room allows
cheats); --check marks one of the slot's own locations as checked, which sends whatever item is there; --check-first checks the first n locations the room lists
as missing for that slot.
"""
import asyncio
import json
import ssl
import sys
import uuid

import websockets


def text_of(msg):
    return "".join(str(p.get("text", "")) for p in msg.get("data", []))


async def main():
    addr, slot, game = sys.argv[1:4]
    rest = sys.argv[4:]
    checks, first = [], 0
    while rest and rest[0] in ("--check", "--check-first"):
        if rest[0] == "--check":
            checks.append(int(rest[1]))
        else:
            first = int(rest[1])
        rest = rest[2:]
    missing = []
    for scheme in ("wss", "ws"):
        try:
            ws = await websockets.connect(f"{scheme}://{addr}", ssl=ssl.create_default_context() if scheme == "wss" else None,
                                          max_size=None, ping_interval=None)
            break
        except Exception as exc:
            last = exc
    else:
        sys.exit(f"could not connect: {last}")
    await ws.recv()                                             # RoomInfo
    # The server ignores checks from a text-only client, so a client that sends checks says it is the game.
    tags = [] if checks or first else ["TextOnly"]
    await ws.send(json.dumps([{"cmd": "Connect", "game": game, "name": slot, "password": "", "uuid": str(uuid.uuid4()),
                               "version": {"major": 0, "minor": 6, "build": 8, "class": "Version"},
                               "tags": tags, "items_handling": 0, "slot_data": False}]))

    async def pump(seconds):
        try:
            while True:
                for m in json.loads(await asyncio.wait_for(ws.recv(), seconds)):
                    if m["cmd"] == "PrintJSON":
                        print("  server:", text_of(m))
                    elif m["cmd"] in ("ConnectionRefused",):
                        print("  refused:", m)
                    elif m["cmd"] == "Connected":
                        missing[:] = sorted(m["missing_locations"])
                        print(f"  connected as slot {m['slot']}; {len(m['checked_locations'])} checked, {len(m['missing_locations'])} missing")
        except asyncio.TimeoutError:
            pass

    await pump(3)
    checks += missing[:first]
    if checks:
        await ws.send(json.dumps([{"cmd": "LocationChecks", "locations": checks}]))
        await pump(3)
    for text in rest:
        print("say:", text)
        await ws.send(json.dumps([{"cmd": "Say", "text": text}]))
        await pump(4)
    await ws.close()

asyncio.run(main())
