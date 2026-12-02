"""Small patches applied to the bundled Archipelago source.  usage: patch_ap.py <archipelago dir>

1. BizHawk client: refuse TCP self-connections.
   The client polls 127.0.0.1:43055-43059 until BizHawk's connector script is listening. Those ports are in
   Linux's ephemeral range, so while nothing is listening a connect attempt will sooner or later be given
   the same number as its own source port and "succeed" by connecting to itself. Everything the client sends
   is then echoed back, int("VERSION") raises, and the watcher task dies for good. Seen on slow starts.
(2-3 are explained where they are applied; 4 at the end.)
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
