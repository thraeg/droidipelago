#!/usr/bin/env python3
"""The 3DS route's helper (build/files/azahar.py) on made-up games, mods and folders. Run from anywhere:

    python3 tools/test-azahar.py

The "games" are a card image's headers and nothing else, the "world" a patch class that writes a few bytes, and
Azahar's RPC server is the stand-in from bridge/test_native_probes.py. Nothing of a game is needed.
"""
import contextlib
import functools
import io
import os
import struct
import sys
import tempfile
import threading
import time
import types
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "build", "files"), os.path.join(HERE, "..", "bridge")]
sys.dont_write_bytecode = True
import azahar  # noqa: E402
import test_native_probes  # noqa: E402

GAME, TITLE = "A Link Between Worlds", "00040000000EC300"
failed = 0


def check(label, ok, detail=""):
    global failed
    failed += not ok
    print(f"{'ok   ' if ok else 'FAIL '} {label}{'' if ok else f'   {detail}'}")


class Done(Exception):
    pass


def die(text, code=1):
    raise Done(text, code)


def quiet(call, *args):
    """(what it raised through die or returned, what it printed)"""
    said = io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
        try:
            result = call(*args)
        except Done as d:
            result = d.args
    return result, said.getvalue()


def write(path, data=b""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    return path


def read(path):
    with open(path, "rb") as f:
        return f.read()


def card(title=TITLE, decrypted=True, cut=0):
    b = bytearray(16 * 0x200)
    b[0x100:0x104], b[0x108:0x110] = b"NCSD", struct.pack("<Q", int(title, 16))
    b[0x120:0x128] = struct.pack("<II", 1, 16)
    b[0x300:0x304], b[0x38F] = b"NCCH", 4 if decrypted else 0
    return bytes(b[:len(b) - cut])


def games(top):
    roms = os.path.join(top, "games")
    for name, files, expect in [
            ("the right game among others", {"a.3ds": card("0004000000054000"), "b.cci": card(), "c.txt": b"x"}, "b.cci"),
            ("no game", {}, "3DS game not found"),
            ("another game", {"a.3ds": card("0004000000054000")}, "a.3ds is another game"),
            ("many other games are only counted", {f"{i}.3ds": card("0004000000054000") for i in range(5)},
             "The 5 other 3DS games there were checked"),
            ("an encrypted copy", {"a.3ds": card(decrypted=False)}, "is encrypted"),
            ("a copy cut short", {"a.3ds": card(cut=512)}, "is incomplete"),
            ("a compressed copy and a .cia", {"a.zcci": b"Z3DS" + bytes(600), "b.cia": b"x"}, "a.zcci, b.cia cannot be used"),
            ("a .3ds that is nothing of the kind", {"a.3ds": b"hello"}, "a.3ds is another game")]:
        folder = os.path.join(roms, name)
        os.makedirs(folder)
        for f, data in files.items():
            write(os.path.join(folder, f), data)
        (text, code), _ = quiet(azahar.find_game, GAME, [folder, os.path.join(top, "not there")], die)
        check(name, text.endswith(expect) and code == TITLE if expect in files else expect in text and code == 1, text)


def making(top):
    out = os.path.join(top, "out")
    rom = write(os.path.join(top, "rom", "any name.3ds"), card())
    patch = write(os.path.join(top, "AP_1_P1_Player.apalbw"))
    group = types.SimpleNamespace(rom_file=None)
    made = {"code.ips": b"c", "romfs/a/b.bin": b"r"}

    class Zip:                                   # A Link Between Worlds' patcher writes a .zip
        def __init__(self, path): pass

        def patch(self, target):
            assert group.rom_file == rom
            with zipfile.ZipFile(target, "w") as z:
                for f, data in made.items():
                    z.writestr(f"{TITLE}/{f}", data)

    class Folder(Zip):
        def patch(self, target):
            for f, data in made.items():
                write(os.path.join(target, TITLE, *f.split("/")), data)

    class Broken(Zip):
        def patch(self, target): raise SystemExit("wrong version of the apworld")

    files = types.ModuleType("worlds.Files")
    sys.modules.update({"worlds": types.ModuleType("worlds"), "worlds.Files": files})
    for handler, label in ((Zip, "a mod from a patcher that writes a .zip"), (Folder, "a mod from one that writes a folder")):
        files.AutoPatchRegister = types.SimpleNamespace(get_handler=lambda p, h=handler: h)
        os.makedirs(out, exist_ok=True)
        (text, code), said = quiet(azahar.mod, patch, {"game": GAME}, (group, "rom_file", str), [os.path.dirname(rom)], out, die)
        names = zipfile.ZipFile(text).namelist() if code == 0 else []
        check(label, code == 0 and sorted(names) == sorted(f"{TITLE}/{f}" for f in made) and "emulator: azahar" in said
              and os.listdir(out) == ["AP_1_P1_Player.zip"], f"{text} {names} {os.listdir(out)}")
    files.AutoPatchRegister = types.SimpleNamespace(get_handler=lambda p: Broken)
    (text, code), _ = quiet(azahar.mod, patch, {"game": GAME}, (group, "rom_file", str), [os.path.dirname(rom)], out, die)
    check("a patcher that stops", code == 1 and "Droidipelago/apworlds" in text, text)
    (text, code), _ = quiet(azahar.mod, patch, {"game": "Metroid: Samus Returns"}, None, [], out, die)
    check("a 3DS game without a route", code == 1 and "cannot play yet" in text and azahar.is_3ds("Metroid: Samus Returns"), text)
    return os.path.join(out, "AP_1_P1_Player.zip")


def installing(top, made):
    shared = os.path.join(top, "storage", "Droidipelago")
    os.makedirs(shared)
    user = os.path.join(top, "storage", "Emulation", "azahar")
    target = os.path.join(user, "load", "mods", TITLE)
    problem, _ = quiet(azahar.install, made, shared)
    check("no Azahar folder", "user folder was not found" in (problem or ""), problem)
    ini = write(os.path.join(user, "config", "config.ini"), b"[Debugging]\nenable_rpc_server = \n1 = not its value\n")
    os.mkdir(os.path.join(user, "gpu_drivers"))
    write(os.path.join(top, "storage", "other", "config", "config.ini"))       # (another app's)
    write(os.path.join(target, "mine.bin"), b"the player's own mod")
    problem, said = quiet(azahar.install, made, shared)
    check("installed beside the player's own mod, switch off",
          problem is None and "mod: new" in said and "rpc: off" in said and f"folder: {user}" in said.replace("/", os.sep)
          and read(os.path.join(target, "romfs", "a", "b.bin")) == b"r"
          and read(os.path.join(target + ".kept1", "mine.bin")) == b"the player's own mod", f"{problem} {said}")
    write(ini, b"[Debugging]\nenable_rpc_server = true\n")
    problem, said = quiet(azahar.install, made, shared, user)
    check("the same room again, switch on", problem is None and "mod: same" in said and "rpc: on" in said, f"{problem} {said}")
    other = os.path.join(os.path.dirname(made), "AP_2_P1_Player.zip")
    with zipfile.ZipFile(other, "w") as z:
        z.writestr(f"{TITLE}/code.ips", b"room 2")
    problem, said = quiet(azahar.install, other, shared)
    check("another room replaces it", problem is None and "mod: new" in said and read(os.path.join(target, "code.ips")) == b"room 2"
          and not os.path.exists(os.path.join(target, "romfs")) and not os.path.exists(target + ".kept2"), f"{problem} {said}")
    check("AZAHAR_FOLDER names another folder", "is not Azahar's user folder" in quiet(azahar.install, made, shared, shared)[0])


def made_on_a_computer(top):
    """GAME=dreamteam: a made-up Pi'illomizer folder (RomFS and ExeFS, as it writes them) in mods/3ds."""
    DT = "00040000000D5A00"
    mods = os.path.join(top, "dt", "Droidipelago", "mods", "3ds")
    worlds = os.path.join(top, "dt", "ap", "custom_worlds")
    os.makedirs(mods)
    os.makedirs(worlds)
    here = os.getcwd()
    os.chdir(os.path.dirname(worlds))           # (find() reads the installed worlds from Archipelago's folder)
    try:
        problem, said = quiet(azahar.find, "dreamteam", mods)
        check("no mod in mods/3ds", "was not found" in (problem or "") and DT in problem, problem)
        write(os.path.join(mods, "00040000000EC300", "romfs", "x"), b"another game's")
        write(os.path.join(mods, DT + "-ap0x0", "notes.txt"), b"not a mod")
        problem, _ = quiet(azahar.find, "dreamteam", mods)
        check("a folder without RomFS or ExeFS", "is not a whole mod" in (problem or ""), problem)
        mod = os.path.join(mods, DT)
        write(os.path.join(mod, "RomFS", "FMap", "FMapDat.dat"), b"room 1 map")
        write(os.path.join(mod, "ExeFS", "code.bin"), b"room 1 code")
        problem, _ = quiet(azahar.find, "dreamteam", mods)
        check("its client is not installed", "mldt.apworld" in (problem or ""), problem)
        with zipfile.ZipFile(os.path.join(worlds, "mldt.apworld"), "w") as z:
            z.writestr("mldt/__init__.py", 'Component("Mario & Luigi Dream Team Client", func=launch_client)')
        problem, said = quiet(azahar.find, "dreamteam", mods)
        check("the folder named after the title id, before the -ap0x0 one", problem is None
              and f"mod: {mod}" in said and "client: Mario & Luigi Dream Team Client. Nightly Version|" in said, f"{problem} {said}")
        check("another 3DS game's GAME= value", "not a 3DS game" in quiet(azahar.find, "albw", mods)[0])
    finally:
        os.chdir(here)
    shared = os.path.dirname(mods)
    user = os.path.join(top, "dt", "azahar")
    write(os.path.join(user, "config", "config.ini"), b"[Debugging]\nenable_rpc_server = true\n")
    os.mkdir(os.path.join(user, "gpu_drivers"))
    target = os.path.join(user, "load", "mods", DT)
    problem, said = quiet(azahar.install, mod, shared, user, "YourName localhost:38281")
    check("a folder goes in, RomFS and ExeFS in lower case", problem is None and "mod: new" in said
          and sorted(os.listdir(target)) == ["droidipelago.txt", "exefs", "romfs"]
          and read(os.path.join(target, "romfs", "FMap", "FMapDat.dat")) == b"room 1 map", f"{problem} {said}")
    problem, said = quiet(azahar.install, mod, shared, user, "YourName localhost:38281")
    check("the same folder, the same room", "mod: same" in said and "other room" not in said, said)
    problem, said = quiet(azahar.install, mod, shared, user, "YourName archipelago.gg:12345")
    check("the same folder for another room is said", "other room: YourName localhost:38281" in said and "mod: same" in said, said)
    problem, said = quiet(azahar.install, mod, shared, user, "YourName archipelago.gg:12345")
    check("... once", "other room" not in said, said)
    write(os.path.join(mod, "RomFS", "FMap", "FMapDat.dat"), b"room 2 map, longer")
    problem, said = quiet(azahar.install, mod, shared, user, "YourName archipelago.gg:12345")
    check("a changed folder replaces it", "mod: new" in said and not os.path.exists(target + ".kept1")
          and read(os.path.join(target, "romfs", "FMap", "FMapDat.dat")) == b"room 2 map, longer", said)
    packed = os.path.join(mods, DT + ".zip")
    with zipfile.ZipFile(packed, "w") as z:      # (a .zip of the folder's contents, RomFS at the top)
        z.writestr("RomFS/FMap/FMapDat.dat", b"room 3")
        z.writestr("ExeFS/code.bin", b"room 3 code")
    problem, said = quiet(azahar.install, packed, shared, user, "YourName room3")
    check("a .zip of the folder's contents", problem is None and "mod: new" in said
          and read(os.path.join(target, "exefs", "code.bin")) == b"room 3 code", f"{problem} {said}")
    with zipfile.ZipFile(packed, "w") as z:      # (a .zip of the folder itself, under Pi'illomizer's other name)
        z.writestr(DT + "-ap0x0/RomFS/a", b"room 4")
    problem, said = quiet(azahar.install, packed, shared, user, "YourName room4")
    check("a .zip of the folder itself", problem is None and read(os.path.join(target, "romfs", "a")) == b"room 4",
          f"{problem} {said} {os.listdir(os.path.dirname(target))}")
    (text, code), _ = quiet(azahar.mod, "x.bin", {"game": "Mario and Luigi Dream Team"}, None, [], top, die)
    check("Dream Team has no patch file", code == 1 and "made on a computer" in text, text)


def making_room():
    real, now = azahar._memory, [200, 4000]
    azahar._memory = lambda: tuple(now)
    check("memory is freed up to what Azahar needs", quiet(azahar.make_room, 296, 1800, 32)[0] == 96)
    check("none is taken when enough is free", quiet(azahar.make_room, 100, 1800, 32)[0] == 0)
    now[1] = 1500
    check("none is taken when little is available", quiet(azahar.make_room, 296, 1800, 32)[0] == 0)
    azahar._memory = real


def watching(top):
    check("Azahar not there", azahar.running(port=9) is None)
    fake = test_native_probes.FakeAzahar()
    fake.start()
    check("the running game's title id", azahar.running(port=fake.port) == [TITLE], azahar.running(port=fake.port))
    log, state, stop = (os.path.join(top, f) for f in ("client.log", "state", "stop"))
    write(log, b"Connecting to game...\n")
    ports = [9]
    real = azahar.running
    azahar.running = lambda: real(port=ports[0])
    azahar.time = types.SimpleNamespace(sleep=lambda s: time.sleep(0.1))
    threading.Thread(target=azahar.watch, args=(GAME, log, state, stop), daemon=True).start()

    def says(label, want):
        end, got = time.time() + 10, ""
        while time.time() < end and got != want:
            time.sleep(0.1)
            with contextlib.suppress(OSError):
                got = read(state).decode().strip()
        check(f"state {want}: {label}", got == want, got)

    def line(text):
        with open(log, "ab") as f:
            f.write(text.encode() + b"\n")

    says("no answer from Azahar", "silent")
    ports[0] = fake.port
    says("the game runs, the client has not reached it", "started")
    line("Emulator connected!")
    says("the client reached it", "up")
    line("Lost connection to game")
    ports[0] = 9
    says("the game was closed", "silent")
    azahar.running = lambda: ["0004000000054000"]
    says("another game", "other")
    line("Emulator connected!\nThe running game was not patched with an Archipelago patch.")
    says("the game without the mod", "unpatched")
    write(log, b"Emulator connected!\n")
    says("the client was started again", "up")
    write(stop)


def rejoining():
    """run_client.py's read_game_again(): the room connection ends, and the client reads the name from the game again."""
    import ast
    import asyncio
    import types
    path = os.path.join(HERE, "..", "build", "files", "run_client.py")
    tree = ast.parse(read(path))
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "read_game_again"]

    class Context:                               # (the parts of CommonContext and of the ALBW client that matter here)
        def __init__(self):
            self.auth, self.interface_connected, self.show_citra_connect_message, self.sent = None, False, False, []

        async def server_auth(self, password_requested=False):
            while not self.auth:
                await asyncio.sleep(0.01)
            self.sent.append(self.auth)

    async def game(ctx):                         # (reads the name once for each time it finds the game)
        while True:
            if not ctx.interface_connected:
                ctx.interface_connected, ctx.auth = True, "Player"
            await asyncio.sleep(0.01)

    async def play():
        ctx = Context()
        loop = asyncio.create_task(game(ctx))
        await asyncio.sleep(0.05)
        await asyncio.wait_for(ctx.server_auth(), 2)
        ctx.auth = None                          # (what Archipelago does when the connection ends)
        try:
            await asyncio.wait_for(ctx.server_auth(), 2)
        except asyncio.TimeoutError:
            pass
        loop.cancel()
        return ctx.sent
    check("without the change the client waits for good", asyncio.run(play()) == ["Player"])
    sys.modules["CommonClient"] = types.SimpleNamespace(CommonContext=Context)
    space = {}
    exec(compile(tree, path, "exec"), space)
    space["read_game_again"]()
    check("a client joins its room again", asyncio.run(play()) == ["Player"] * 2)


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as top:
    games(top)
    installing(top, making(top))
    made_on_a_computer(top)
    making_room()
    watching(top)
    rejoining()
    time.sleep(0.3)
print("test-azahar: " + (f"{failed} failed" if failed else "all passed"))
sys.exit(1 if failed else 0)
