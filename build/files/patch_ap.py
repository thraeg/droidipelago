"""Small patches applied to the bundled Archipelago source.  usage: patch_ap.py <archipelago dir>

1. BizHawk client: refuse TCP self-connections.
   The client polls 127.0.0.1:43055-43059 until BizHawk's connector script is listening. Those ports are in
   Linux's ephemeral range, so while nothing is listening a connect attempt will sooner or later be given
   the same number as its own source port and "succeed" by connecting to itself. Everything the client sends
   is then echoed back, int("VERSION") raises, and the watcher task dies for good. Seen on slow starts.
(2-12 are explained where they are applied.)
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])

p = root / "worlds" / "_bizhawk" / "__init__.py"
s = p.read_text(encoding="utf-8")
old = '''            ctx.streams = await asyncio.open_connection("127.0.0.1", port)
            ctx.connection_status = ConnectionStatus.TENTATIVE
'''
new = '''            ctx.streams = await asyncio.open_connection("127.0.0.1", port)
            _sock = ctx.streams[1].get_extra_info("socket")
            if _sock is not None and _sock.getsockname() == _sock.getpeername():
                # connected to ourselves, not to BizHawk (see patch_ap.py); treat as "nothing listening"
                ctx.streams[1].close()
                ctx.streams = None
                continue
            ctx.connection_status = ConnectionStatus.TENTATIVE
'''
# 2. Slot name from the environment (AP_SLOT), for games whose ROM is not patched and so cannot name
#    their own slot. Without it the headless client would wait for the name to be typed.
c = root / "CommonClient.py"
cs = c.read_text(encoding="utf-8")
old2 = """            self.auth = self.username
            if not self.auth:
                logger.info('Enter slot name:')"""
new2 = """            self.auth = self.username
            if not self.auth:
                import os as _os
                self.auth = _os.environ.get("AP_SLOT") or None
            if not self.auth:
                logger.info('Enter slot name:')"""
if "AP_SLOT" in cs:
    print("patch_ap: AP_SLOT already present")
elif old2 in cs:
    c.write_text(cs.replace(old2, new2), encoding="utf-8")
    print("patch_ap: added AP_SLOT")
else:
    sys.exit("patch_ap: CommonClient.get_username no longer matches; review the patch")

# 3. No file or folder choosers when headless (AP_HEADLESS=1). Settings such as "where is SNI" or "where is
#    this game's ROM" open a chooser when their default is missing. On a handheld that window covers the game
#    and nobody can answer it.
u = root / "Utils.py"
us = u.read_text(encoding="utf-8")
guard = ('    if os.environ.get("AP_HEADLESS"):\n'
         '        logging.warning(f"Headless: not asking for {title}.")\n'
         '        return None\n')
if "AP_HEADLESS" in us:
    print("patch_ap: headless guard already present")
else:
    done = 0
    for marker in ('    logging.info(f"Opening file input dialog for {title}.")\n',
                   'def open_directory(title: str, suggest: str = "") -> typing.Optional[str]:\n'):
        if marker in us:
            us = us.replace(marker, marker + guard, 1)
            done += 1
    if done != 2:
        sys.exit("patch_ap: Utils.open_filename/open_directory no longer match; review the patch")
    u.write_text(us, encoding="utf-8")
    print("patch_ap: added headless guard")

if "connected to ourselves" in s:
    print("patch_ap: self-connect guard already present")
elif old in s:
    p.write_text(s.replace(old, new), encoding="utf-8")
    print("patch_ap: added self-connect guard")
else:
    sys.exit("patch_ap: BizHawk connect() no longer matches; review the patch")

# 4. BizHawk client: a lost connection inside a game's own watcher must not end the client's watcher.
#    _game_watcher catches RequestFailedError around its own requests but calls the game's game_watcher
#    outside that try. A game that does not catch the error itself (MGS "mgsalad" does not) then lets
#    "Connection closed" escape, the watcher task ends, and the client never talks to the emulator again
#    ("Awaiting connection to BizHawk" for good). Seen on the AYN Thor whenever RetroArch stalled for longer
#    than the bridge waits. With this, the client says "Lost connection" and reconnects, as it does when the
#    connection drops anywhere else.
k = root / "worlds" / "_bizhawk" / "context.py"
ks = k.read_text(encoding="utf-8")
old4 = """        # Call the handler's game watcher
        await ctx.client_handler.game_watcher(ctx)
"""
new4 = """        # Call the handler's game watcher
        try:
            await ctx.client_handler.game_watcher(ctx)
        except RequestFailedError as exc:  # Droidipelago patch_ap.py (4): reconnect instead of ending
            logger.info(f"Lost connection to BizHawk: {exc.args[0]}")
        except NotConnectedError:
            pass
"""
if "patch_ap.py (4)" in ks:
    print("patch_ap: game watcher guard already present")
elif old4 in ks:
    k.write_text(ks.replace(old4, new4), encoding="utf-8")
    print("patch_ap: added game watcher guard")
else:
    sys.exit("patch_ap: BizHawk _game_watcher no longer matches; review the patch")

# 5. Games with a connector script of their own (The Legend of Zelda, MegaMan Battle Network 3, Adventure,
#    Ocarina of Time) listen with LuaSocket's socket.bind('localhost', port), which takes the first address
#    the name resolves to: ::1 on DroidDeck. Their Python clients connect to "localhost" and, while the
#    emulator is still starting, get two different errors for its two addresses; asyncio raises those as
#    one plain OSError, which the clients' retry loops do not catch, so the loop that talks to the
#    emulator ends on its first try. The client then waits for the emulator forever, and the connector,
#    which waits up to two seconds per frame for the client, slows the game to a few frames a second. Seen
#    with The Legend of Zelda on the AYN Thor. Using 127.0.0.1 on both sides avoids both problems.
for name in ("connector_tloz.lua", "connector_mmbn3.lua", "connector_adventure.lua", "connector_oot.lua"):
    f = root / "data" / "lua" / name
    fs = f.read_text(encoding="utf-8")
    if "socket.bind('127.0.0.1'" in fs:
        print(f"patch_ap: {name} already binds 127.0.0.1")
    elif fs.count("socket.bind('localhost'") == 1:
        f.write_text(fs.replace("socket.bind('localhost'", "socket.bind('127.0.0.1'"), encoding="utf-8")
        print(f"patch_ap: {name} binds 127.0.0.1")
    else:
        sys.exit(f"patch_ap: {name} no longer binds 'localhost' once; review the patch")
for name in ("Zelda1Client.py", "MMBN3Client.py", "AdventureClient.py", "OoTClient.py"):
    f = root / name
    fs = f.read_text(encoding="utf-8")
    n = fs.count('asyncio.open_connection("localhost",')
    if 'asyncio.open_connection("127.0.0.1",' in fs and not n:
        print(f"patch_ap: {name} already connects to 127.0.0.1")
    elif n == 1:
        f.write_text(fs.replace('asyncio.open_connection("localhost",', 'asyncio.open_connection("127.0.0.1",'), encoding="utf-8")
        print(f"patch_ap: {name} connects to 127.0.0.1")
    else:
        sys.exit(f"patch_ap: {name} no longer connects to \"localhost\" once; review the patch")

# 6. MegaMan Battle Network 3's client checks the base ROM named in host.yaml on every start, even when it is
#    not given a patch file to apply, and stops with FileNotFoundError when that file is missing. Here the
#    ROM is patched before the client starts (patch_any.py) and the client is never given a patch file, so
#    the check is only made when it is.
f = root / "MMBN3Client.py"
fs = f.read_text(encoding="utf-8")
old6 = "        checksum_matches = confirm_checksum()\n"
new6 = "        checksum_matches = confirm_checksum() if args.patch_file else True  # Droidipelago patch_ap.py (6)\n"
if "patch_ap.py (6)" in fs:
    print("patch_ap: MMBN3 checksum guard already present")
elif fs.count(old6) == 1:
    f.write_text(fs.replace(old6, new6), encoding="utf-8")
    print("patch_ap: added MMBN3 checksum guard")
else:
    sys.exit("patch_ap: MMBN3Client confirm_checksum call no longer matches; review the patch")

# 7. Adventure's client builds the game's ROM itself from the patch file (patch_and_run_game), reading the
#    base ROM from host.yaml, and then starts an emulator on it. It also takes what it needs to play (which
#    items are where, the connector's port) from the patch file and the ROM it built, so it still has to be
#    given the patch file. Here patch_any.py has already built the same ROM and BizHawk is started by the
#    launcher: with AP_PATCHED_ROM naming that ROM, the client reads it instead of building one, and neither
#    writes a ROM next to the patch file nor starts an emulator. And on connecting it read every Adventure
#    setting (as_dict) to look up one, death_link, that the settings do not have; that read also checks the
#    base ROM setting, which fails when host.yaml names no ROM, and the connection was dropped each time.
#    It now asks for that one setting only.
f = root / "AdventureClient.py"
fs = f.read_text(encoding="utf-8")
edits7 = [
    ("""    comp_path = base_name + '.a26'
    try:
        base_rom = AdventureDeltaPatch.get_source_data()
    except Exception as msg:
        logger.info(msg, extra={'compact_gui': True})
        ctx.gui_error('Error', msg)

    with open(Utils.local_path("data", "adventure_basepatch.bsdiff4"), "rb") as file:
        basepatch = bytes(file.read())

    base_patched_rom_data = bsdiff4.patch(base_rom, basepatch)
""", """    comp_path = base_name + '.a26'
    ready = os.environ.get("AP_PATCHED_ROM")  # Droidipelago patch_ap.py (7)
    if not ready:
        try:
            base_rom = AdventureDeltaPatch.get_source_data()
        except Exception as msg:
            logger.info(msg, extra={'compact_gui': True})
            ctx.gui_error('Error', msg)

        with open(Utils.local_path("data", "adventure_basepatch.bsdiff4"), "rb") as file:
            basepatch = bytes(file.read())

        base_patched_rom_data = bsdiff4.patch(base_rom, basepatch)
"""),
    ("""    patched_rom_data = AdventureDeltaPatch.apply_rom_deltas(base_patched_rom_data, ctx.rom_deltas)
""", """    if ready:
        with open(ready, "rb") as file:
            patched_rom_data = bytearray(file.read())
    else:
        patched_rom_data = AdventureDeltaPatch.apply_rom_deltas(base_patched_rom_data, ctx.rom_deltas)
"""),
    ("""    with open(comp_path, "wb") as patched_rom_file:
        patched_rom_file.write(patched_rom_data)

    async_start(run_game(comp_path))
""", """    if ready:
        return
    with open(comp_path, "wb") as patched_rom_file:
        patched_rom_file.write(patched_rom_data)

    async_start(run_game(comp_path))
"""),
    ("""            if get_settings().adventure_options.as_dict().get("death_link", False):
""", """            if getattr(get_settings().adventure_options, "death_link", False):
"""),
]
if "patch_ap.py (7)" in fs:
    print("patch_ap: Adventure ready-ROM switch already present")
elif all(fs.count(a) == 1 for a, _ in edits7):
    for a, b in edits7:
        fs = fs.replace(a, b)
    f.write_text(fs, encoding="utf-8")
    print("patch_ap: added Adventure ready-ROM switch")
else:
    sys.exit("patch_ap: AdventureClient patch_and_run_game no longer matches; review the patch")

# 8. The Gauntlet Legends client asks RetroArch for its state with the GET_STATUS network command, which
#    crashes RetroArch 1.22.2 (on PC too). It only wants to know whether a game is loaded, and the launcher
#    starts it after RetroArch has loaded the game, so it asks for VERSION instead, which RetroArch answers
#    safely; the reply has no "CONTENTLESS" in it, so the client takes the game as loaded.
f = root / "worlds" / "gl" / "GauntletLegendsClient.py"
fs = f.read_text(encoding="utf-8")
old8 = '        message = "GET_STATUS"\n'
new8 = '        message = "VERSION"  # Droidipelago patch_ap.py (8): GET_STATUS crashes RetroArch\n'
if "patch_ap.py (8)" in fs:
    print("patch_ap: Gauntlet Legends status check already changed")
elif fs.count(old8) == 1 and fs.count("GET_STATUS") == 1:
    f.write_text(fs.replace(old8, new8), encoding="utf-8")
    print("patch_ap: Gauntlet Legends client asks RetroArch for VERSION, not GET_STATUS")
else:
    sys.exit("patch_ap: GauntletLegendsClient GET_STATUS use no longer matches; review the patch")

# 9. The Zillion client, given a room address (--connect), starts connecting at once. When it then finds the
#    game in RetroArch it disconnects and connects again as that game's slot, and the disconnect waits for
#    the first connection to end. If that first connection is still being set up (archipelago.gg is tried
#    over ws:// before wss://), the client has nothing to close yet, the connection then comes up and stays
#    up, and the wait never ends: the client sits at "waiting for connection to game..." for good. Seen on
#    the AYN Thor and on PC. Here it does not connect at start: it connects, with the same address, once it
#    has read the slot name from the game, as it does anyway.
f = root / "worlds" / "zillion" / "client.py"
fs = f.read_text(encoding="utf-8")
old9 = '''    ctx = ZillionContext(args.connect, args.password)
    if ctx.server_task is None:
        ctx.server_task = asyncio.create_task(server_loop(ctx), name="ServerLoop")
'''
new9 = '''    ctx = ZillionContext(args.connect, args.password)
    # Droidipelago patch_ap.py (9): no connection before the game is found (zillion_sync_task connects).
'''
if "patch_ap.py (9)" in fs:
    print("patch_ap: Zillion client start already changed")
elif fs.count(old9) == 1:
    f.write_text(fs.replace(old9, new9), encoding="utf-8")
    print("patch_ap: Zillion client connects once it has found the game")
else:
    sys.exit("patch_ap: Zillion client main() no longer matches; review the patch")

# 10. APQuest: gamepad input. APQuest's whole game is a window of its client, which reads only the keyboard
#     (WASD or the arrow keys, Space). On a handheld that is started from a game file (GAME=apquest), so its
#     pad is added: the D-pad (a hat) and the left stick move one square per push, A (button 0) is Space.
#     The client's own rule stands: input goes to the game only while its view has the focus.
f = root / "worlds" / "apquest" / "client" / "custom_views.py"
fs = f.read_text(encoding="utf-8")
old10a = '''        Window.bind(on_key_down=self._on_keyboard_down)
'''
new10a = '''        Window.bind(on_key_down=self._on_keyboard_down)
        # Droidipelago patch_ap.py (10): gamepad
        self._dp_axes = {}
        Window.bind(on_joy_hat=self._dp_joy_hat, on_joy_axis=self._dp_joy_axis,
                    on_joy_button_down=self._dp_joy_button)
'''
old10b = '''    def _on_keyboard_down(self, _: Any, keycode_int: int, _2: Any, keycode: str, _4: Any) -> bool:
'''
new10b = '''    def _dp_joy_hat(self, _: Any, _stick: int, _hat: int, value: Any) -> bool:
        x, y = value
        if self.focused and (x or y):
            self.input_function(Input.RIGHT if x > 0 else Input.LEFT if x < 0 else Input.UP if y > 0 else Input.DOWN)
        return False

    def _dp_joy_axis(self, _: Any, _stick: int, axis: int, value: int) -> bool:
        # Axis 0 is the left stick across, 1 down; one push past halfway is one step, until it comes back.
        if axis > 1:
            return False
        v = value / 32767.0
        if abs(v) < 0.3:
            self._dp_axes[axis] = 0
        elif abs(v) > 0.6 and not self._dp_axes.get(axis) and self.focused:
            self._dp_axes[axis] = 1
            self.input_function((Input.RIGHT if v > 0 else Input.LEFT) if axis == 0 else
                                (Input.DOWN if v > 0 else Input.UP))
        return False

    def _dp_joy_button(self, _: Any, _stick: int, button: int) -> bool:
        if self.focused and button == 0:
            self.input_function(Input.ACTION)
        return False

    def _on_keyboard_down(self, _: Any, keycode_int: int, _2: Any, keycode: str, _4: Any) -> bool:
'''
if "patch_ap.py (10)" in fs:
    print("patch_ap: APQuest gamepad already present")
elif fs.count(old10a) == 1 and fs.count(old10b) == 1:
    f.write_text(fs.replace(old10a, new10a).replace(old10b, new10b), encoding="utf-8")
    print("patch_ap: added APQuest gamepad")
else:
    sys.exit("patch_ap: APQuest custom_views.py no longer matches; review the patch")

# 11. A game's client started through its launcher component, in the launcher's own process. Community worlds
#     register their client as a Component whose func usually hands it to launch_subprocess, a new process
#     with no standard input, which would cut the client off from the launcher's command pipe (client.in).
#     With AP_CLIENT_INPROCESS=1 (set by run_client.py) it runs in the calling process instead.
lc = root / "worlds" / "LauncherComponents.py"
ls_ = lc.read_text(encoding="utf-8")
old11 = '''def launch_subprocess(func: Callable, name: str | None = None, args: tuple[str, ...] = ()) -> None:
    import multiprocessing
'''
new11 = '''def launch_subprocess(func: Callable, name: str | None = None, args: tuple[str, ...] = ()) -> None:
    import os as _os
    if _os.environ.get("AP_CLIENT_INPROCESS"):          # patch_ap.py (11)
        func(*args)
        return
    import multiprocessing
'''
if "patch_ap.py (11)" in ls_:
    print("patch_ap: in-process client launch already present")
elif ls_.count(old11) == 1:
    lc.write_text(ls_.replace(old11, new11), encoding="utf-8")
    print("patch_ap: added in-process client launch")
else:
    sys.exit("patch_ap: LauncherComponents.launch_subprocess no longer matches; review the patch")

# 12. The main client's own colours in the text client's output. Its terminal colours are only the eight basic ones, so a
#     progression item looks like your own name (both magenta) and a useful item like an entrance (both blue). After
#     each basic colour the text client also writes the main client's exact one (JSONtoTextParser.color_codes, the hex
#     colours its window uses) as a 24-bit colour code. The app's page (ap_panel.py) shows those; a terminal that
#     does not know such codes ignores them and keeps the basic colour.
nu = root / "NetUtils.py"
ns = nu.read_text(encoding="utf-8")
old12 = '''    def _handle_color(self, node: JSONMessagePart):
        codes = node["color"].split(";")
        buffer = "".join(color_code(code) for code in codes if code in color_codes)
        return buffer + self._handle_text(node) + color_code("reset")
'''
new12 = '''    def _handle_color(self, node: JSONMessagePart):
        codes = node["color"].split(";")
        buffer = "".join(color_code(code) for code in codes if code in color_codes)
        # patch_ap.py (12): the main client's exact colour after the basic one
        buffer += "".join("\\033[38;2;%d;%d;%dm" % tuple(int(self.color_codes[code][i:i + 2], 16) for i in (0, 2, 4))
                          for code in codes if code in self.color_codes)
        return buffer + self._handle_text(node) + color_code("reset")
'''
if "patch_ap.py (12)" in ns:
    print("patch_ap: exact text colours already present")
elif ns.count(old12) == 1:
    nu.write_text(ns.replace(old12, new12), encoding="utf-8")
    print("patch_ap: added exact text colours")
else:
    sys.exit("patch_ap: NetUtils.JSONtoTextParser._handle_color no longer matches; review the patch")
