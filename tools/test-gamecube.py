#!/usr/bin/env python3
"""The GameCube disc route (build/files/gamecube.py) on made-up worlds and discs. Run from anywhere:

    python3 tools/test-gamecube.py

A small copy of the parts of Archipelago it uses is written to a temporary folder, with one world for each way a world
makes its disc: a registered patch class (both forms seen), and a client's patch_and_run_game (both forms seen). The
discs are a header and a few bytes. Nothing of a game is needed.
"""
import contextlib
import hashlib
import importlib
import io
import json
import os
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "build", "files"))
sys.dont_write_bytecode = True

FILES = '''
class AutoPatchRegister(type):
    endings = {}
    def __new__(mcs, name, bases, dct):
        cls = super().__new__(mcs, name, bases, dct)
        if "game" in dct:
            mcs.endings[dct["patch_file_ending"]] = cls
        return cls
    @staticmethod
    def get_handler(path):
        import os
        return AutoPatchRegister.endings.get(os.path.splitext(path)[1])
class APAutoPatchInterface(metaclass=AutoPatchRegister):
    def __init__(self, path=None):
        self.path = path
'''
COPY = '''
import shutil, settings_here
def copy(target):
    shutil.copyfile(settings_here.group.rom_file, target)
    with open(target, "r+b") as f:
        f.seek(0x400); f.write(b"ROOM")
'''
WORLDS = {
    # Archipelago's own kind of patch class: patch(target)
    "proc": ('from worlds.Files import APAutoPatchInterface\nimport dolphin_memory_engine\nIDS = ["GAAE01", "GAAP01"]\n' + COPY +
             'class P(APAutoPatchInterface):\n    game = "Proc"\n    patch_file_ending = ".approc"\n'
             '    result_file_ending = ".iso"\n    hash = HASH\n    def patch(self, target): copy(target)\n', None),
    # A registered class of the world's own: patch(patch file), returns the disc's path
    "own": ('from worlds.Files import AutoPatchRegister\nimport dolphin_memory_engine, os\n' + COPY +
            'class P(metaclass=AutoPatchRegister):\n    game = "Own"\n    patch_file_ending = ".apown"\n'
            '    result_file_ending = ".iso"\n    hash = int(HASH, 16)\n    def patch(self, patch):\n'
            '        out = os.path.splitext(patch)[0] + ".iso"; copy(out); return out\n', None),
    # A client that patches and starts the game: no arguments but the patch file, run_game started as a task
    "client": ('GAME = "Client"\n', 'import dolphin_memory_engine, asyncio, os\nID = "GAAE01"\n' + COPY +
               'async def run_game(path): raise SystemExit("the game was started")\n'
               'async def patch_and_run_game(file):\n    out = os.path.splitext(file)[0] + ".iso"; copy(out)\n'
               '    asyncio.create_task(run_game(out))\n'),
    # The same with the client's context first, a .gcm, and errors that are only shown, not raised
    "ctx": ('GAME = "Ctx"\n', 'import dolphin_memory_engine, os\nID = "GAAE01"\n' + COPY +
            'def run_game(path): raise SystemExit("the game was started")\n'
            'async def patch_and_run_game(ctx, patch_file):\n    ctx.anything(1)\n    try:\n'
            '        if "bad" in patch_file: raise ValueError("no good")\n'
            '        out = os.path.splitext(patch_file)[0] + ".gcm"; copy(out); run_game(out)\n'
            '    except Exception as e: ctx.gui_error("Error", e)\n'),
    # No disc maker at all
    "none": ('import dolphin_memory_engine\nGAME = "None"\n', None),
}


def disc(gid, tail=b"", magic=b"\xc2\x33\x9f\x3d"):
    b = bytearray(0x1000)
    b[:6], b[0x1C:0x20] = gid, magic
    return bytes(b) + tail


class Done(Exception):
    pass


def die(text, code=1):
    raise Done(text, code)


failed = 0
with tempfile.TemporaryDirectory() as top:
    os.chdir(top)
    sys.path.insert(0, top)
    original = disc(b"GAAE01")
    digest = hashlib.md5(original).hexdigest()
    os.makedirs("worlds")
    for name, text in [("worlds/__init__.py", ""), ("worlds/Files.py", FILES), ("dolphin_memory_engine.py", ""),
                       ("Utils.py", "deprecate = None\n"),
                       ("settings_here.py", "class group: rom_file = None\n")]:
        with open(name, "w") as f:
            f.write(text)
    for name, (init, client) in WORLDS.items():
        os.mkdir(f"worlds/{name}")
        with open(f"worlds/{name}/__init__.py", "w") as f:
            f.write(init.replace("HASH", repr(digest)))
        if client:
            with open(f"worlds/{name}/TheClient.py", "w") as f:
                f.write(client)
    import gamecube
    import settings_here

    class Disc(str):
        description = "Test Disc"

    def case(label, name, expect, roms=None, out=None, stem="AP_1_P1_Player", code=0):
        """expect: the end of the path, or a part of the message."""
        global failed, printed
        box = tempfile.mkdtemp(dir=top)
        for folder, files in (("roms", roms or {}), ("gamecube", out or {})):
            os.mkdir(os.path.join(box, folder))
            for f, data in files.items():
                with open(os.path.join(box, folder, f), "wb") as fh:
                    fh.write(data)
        game = name.capitalize()
        patch = os.path.join(box, stem + ".ap" + name)
        with zipfile.ZipFile(patch, "w") as z:
            z.writestr("archipelago.json", json.dumps({"game": game}))
        module = importlib.import_module("worlds." + name)
        world = type("W", (), {"__module__": module.__name__})
        said = io.StringIO()
        try:
            with contextlib.redirect_stdout(said):
                gamecube.disc(patch, {"game": game}, world, (settings_here.group, "rom_file", Disc),
                              [os.path.join(box, "roms")], os.path.join(box, "gamecube"), die)
            text, got = "nothing happened", None
        except Done as d:
            text, got = d.args
        printed = said.getvalue()
        ok = got == code and (text.endswith(expect) if code == 0 else expect in text)
        left = os.path.exists(os.path.join(box, "gamecube", ".making"))
        if ok and code == 0:
            with open(text, "rb") as fh:
                fh.seek(0x400)
                room = fh.read(4) == b"ROOM"
            ready = out is not None
            ok = room != ready and f"own: {int(ready)}" in said.getvalue() and "game id: GAAE01" in said.getvalue()
        if ok and roms:
            for f, data in roms.items():
                with open(os.path.join(box, "roms", f), "rb") as fh:
                    ok = ok and fh.read() == data
        if not ok or left:
            failed += 1
            print(f"FAIL  {label}\n      {text!r} {got}{' (.making left)' if left else ''}\n{said.getvalue()}")
        else:
            print(f"ok    {label}")

    good = {"Any Name.iso": original}
    rvz = b"RVZ\x01" + bytes(0x54) + original
    case("a registered patch class", "proc", "gamecube" + os.sep + "AP_1_P1_Player.iso", good)
    case("a world's own registered class", "own", "AP_1_P1_Player.iso", good)
    case("a client's patch_and_run_game", "client", "AP_1_P1_Player.iso", good)
    case("the same with a context, making a .gcm", "ctx", "AP_1_P1_Player.gcm", good)
    case("an error the client only shows", "ctx", "no good", good, stem="bad", code=1)
    case("the right disc among others, by checksum", "proc", "AP_1_P1_Player.iso",
         {"a.iso": disc(b"GZZE01"), "b.iso": disc(b"GAAE01", b"x"), "c.iso": original, "d.txt": b"x"})
    case("the right disc among others, by game id", "client", "AP_1_P1_Player.iso", {"a.iso": disc(b"GZZE01"), **good})
    case("no disc", "client", "Needed in Droidipelago/roms", code=1)
    case("a compressed original", "client", "Convert File", {"a.rvz": rvz}, code=1)
    other = {"a.iso": disc(b"GAAE01", b"x")}
    case("a disc whose checksum differs from the patch class's: the world decides", "proc", "AP_1_P1_Player.iso", other)
    case("another revision, for a world that names no game id", "own", "not the exact version", other, code=1)
    Disc.md5s = ["0" * 32]
    case("another revision, with a checksum in the settings", "proc", "not the exact version", other, code=1)
    Disc.md5s = []
    case("a world that cannot make its disc", "none", "made on a computer first", good, code=1)
    case("a ready-made disc", "none", "AP_1_P1_Player.iso", out={"AP_1_P1_Player.iso": original})
    case("a ready-made .rvz, for a world that makes its own", "client", "AP_1_P1_Player.RVZ", good,
         {"AP_1_P1_Player.RVZ": rvz})
    case("a disc of another name is not taken", "none", "with the name AP_1_P1_Player.iso", None,
         {"AP_1_P1_Player2.iso": original}, code=1)
    case("a ready-made disc in roms is not taken", "none", "in the Droidipelago/patched_games/gamecube folder",
         {"AP_1_P1_Player.iso": original}, code=1)
    case("a ready-made disc cut short", "none", "not a complete GameCube disc", None, {"AP_1_P1_Player.iso": b""}, code=1)
    case("a ready-made .gcz", "none", ".gcz format", None, {"AP_1_P1_Player.gcz": b"\x01\xc0\x0b\xb1" + bytes(0x300)}, code=1)
    # Dolphin settings from a world's guide: the first [Core] block's on/off lines, and nothing else.
    os.mkdir("worlds/own/docs")
    with open("worlds/own/docs/setup_en.md", "w") as f:
        f.write("# Guide\nSet [Core] up, CPUThread = True\n```yaml\na: b\n```\n```ini\n[Video]\nX = True\n[Core]\n"
                "CPUThread = False\nMMU=True\nName = some text\n[Other]\nY = True\n```\n```ini\n[Core]\nZ = True\n```\n")
    os.makedirs("custom_worlds")
    with zipfile.ZipFile("custom_worlds/zipped.apworld", "w") as z:
        z.writestr("zipped/__init__.py", 'import dolphin_memory_engine\nGAME = "Zipped"\n')
        z.writestr("zipped/docs/setup_en.md", "```ini\r\n[Core]\r\nCPUThread = False\r\n```\r\n")
    got = [gamecube.core_settings(g) for g in ("Own", "Zipped", "Proc", "Nothing")]
    if got != [["CPUThread = False", "MMU = True"], ["CPUThread = False"], [], []]:
        failed += 1
        print(f"FAIL  Dolphin settings from the guide: {got}")
    case("settings from the guide are printed for launch.sh", "own", "AP_1_P1_Player.iso", good)
    if "dolphin core: CPUThread = False\ndolphin core: MMU = True\n" not in printed:
        failed += 1
        print(f"FAIL  Dolphin settings for launch.sh: {printed!r}")
    # Memory for the emulator (free_memory.py), with made-up amounts: what is missing is taken, unless too little is left.
    import free_memory
    real = free_memory.memory
    for amounts, want, took in (((200, 4000), 296, 96), ((200, 4000), 100, 0), ((200, 1500), 296, 0), ((0, 0), 296, 0)):
        free_memory.memory = lambda: amounts
        with contextlib.redirect_stdout(io.StringIO()):
            got = free_memory.make_room(want, 1800, 32)
        if got != took:
            failed += 1
            print(f"FAIL  free_memory {amounts} {want}: took {got}, not {took}")
    free_memory.memory = real
    if not (gamecube.uses_dolphin("Proc") and gamecube.uses_dolphin("Ctx")) or gamecube.uses_dolphin("Nothing"):
        failed += 1
        print("FAIL  uses_dolphin")
    os.chdir(HERE)
print("test-gamecube: " + (f"{failed} failed" if failed else "all passed"))
sys.exit(1 if failed else 0)
