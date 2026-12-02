"""Test helper: make a game in a multiworld room receive an item, without anyone playing the sender.

Connects to the room as a slot nobody is playing (a game that needs no patch file, say), finds one of that
slot's unchecked locations holding an item for TARGET, and checks it, so the room sends the item to TARGET.
This changes the room for good (the location stays checked); use it only in a test room of your own.
With --dry it only reports how many such locations there are.

usage (from the Archipelago folder, with its Python, which has websockets):
  send-check.py archipelago.gg:12345 SenderSlot "Sender Game" TargetSlot [--dry]
"""
import asyncio, json, sys, uuid
import websockets
async def main(addr, slot, game, target, dry):
    async with websockets.connect("wss://" + addr, max_size=None) as ws:
        async def recv():
            return json.loads(await ws.recv())
        await recv()  # RoomInfo
        await ws.send(json.dumps([{"cmd": "Connect", "game": game, "name": slot, "password": "", "uuid": uuid.uuid4().hex,
                                   "version": {"major": 0, "minor": 6, "build": 8, "class": "Version"},
                                   "items_handling": 0, "tags": [], "slot_data": False}]))
        con = None
        while con is None:
            for m in await recv():
                if m["cmd"] in ("Connected", "ConnectionRefused"):
                    con = m
        if con["cmd"] != "Connected":
            print("refused", con); return
        tid = next(int(k) for k, v in con["slot_info"].items() if v["name"] == target)
        await ws.send(json.dumps([{"cmd": "LocationScouts", "locations": con["missing_locations"], "create_as_hint": 0}]))
        info = None
        while info is None:
            for m in await recv():
                if m["cmd"] == "LocationInfo":
                    info = m
        mine = [l for l in info["locations"] if l["player"] == tid]
        print(f"{slot}: {len(con['missing_locations'])} unchecked, {len(mine)} hold items for {target}")
        if not mine or dry:
            return
        loc = mine[0]
        await ws.send(json.dumps([{"cmd": "LocationChecks", "locations": [loc["location"]]}]))
        print("checked location", loc["location"], "-> item id", loc["item"], "for", target)
        await asyncio.sleep(2)
a = sys.argv[1:]
asyncio.run(main(a[0], a[1], a[2], a[3], "--dry" in a))
