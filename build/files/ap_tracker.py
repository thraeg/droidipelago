"""PopTracker for the running game, drawn into a screen nobody sees and shown on the companion page.

usage: ap_tracker.py <logs dir> <launcher pid> --server HOST:PORT [--slot NAME] [--password PW]
                     [--patch FILE] [--packs DIR ...]        (started by launch.sh; TRACKER=0 in settings.conf: off)

Many setup guides recommend PopTracker with a game's "pack" (a map and item tracker that follows the room by
itself). PopTracker is a desktop program and DroidDeck gives a game's session no way to put a window on the
bottom screen (docs/SECOND-SCREEN.md), so it runs in a virtual X server (Xvfb) of its own, and the companion
page (ap_panel.py) shows that screen as a picture and passes taps back as mouse clicks. See docs/TRACKERS.md.

The player supplies the pack, as with community .apworld files: a .zip (or an unzipped folder) in
Droidipelago/trackers. The pack whose manifest names this game is used; if none names it and there is only
one pack, that one. The variant with Archipelago auto-tracking is chosen when the pack has one. PopTracker
joins the same room and slot as the game's client (as a tracker: it sends nothing), so there is no typing.

What the page needs is written to <logs dir>/tracker.json: the X display, the screen's file (Xvfb -fbdir
keeps it current) and its size, or a "problem" line for the player. Stops with the launcher (.stop file or
its pid gone), and takes PopTracker and Xvfb with it.

Imported by ap_panel.py, it also provides frame() and click() for the page.
"""
import json
import mmap
import os
import re
import signal
import subprocess
import sys
import threading
import time
import unicodedata
import zipfile
import zlib

APP = os.path.dirname(os.path.abspath(__file__))
PT = os.path.join(APP, "poptracker")
XVFB = os.path.join(PT, "xvfb")
# PopTracker's window to begin with (TRACKER_SIZE=<w>x<h> in settings.conf). Packs with a layout for tall
# windows get about the shape of an AYN Thor's bottom screen (1080x1240); packs laid out only for wide
# windows (the map beside the items) get a wide one, which the page shows smaller. A pack whose layout needs
# more makes the window bigger, up to the size of the screen Xvfb has (SCREEN).
TALL, WIDE = "800x920", "1280x760"
SCREEN = (1600, 1600)
MOVED = re.compile(r"^== the room's address is now (\S+)")      # launch.sh, after waking the room
RESIZED = re.compile(r"^Resizing\.\.\. \((\d+),(\d+)\)")


def log(msg):
    print(msg, flush=True)


# ---- choosing the pack --------------------------------------------------------------------------------------

def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def parse_manifest(raw: bytes):
    text = raw.decode("utf-8-sig", "replace")
    try:
        return json.loads(text)
    except ValueError:                       # packs are read by a lenient parser: allow // comments, trailing commas
        text = re.sub(r"(?m)^\s*//.*$", "", text)
        text = re.sub(r",(\s*[}\]])", r"\1", text)
        try:
            return json.loads(text)
        except ValueError:
            return None


def read_pack(path: str):
    """The manifest of a pack zip or folder (at its top or one folder down, as in GitHub's source zips)."""
    try:
        if os.path.isdir(path):
            for p in [os.path.join(path, "manifest.json")] + [os.path.join(path, d, "manifest.json") for d in os.listdir(path)]:
                if os.path.isfile(p):
                    with open(p, "rb") as f:
                        return parse_manifest(f.read())
        elif zipfile.is_zipfile(path):
            z = zipfile.ZipFile(path)
            names = [n for n in z.namelist() if n.endswith("manifest.json") and n.count("/") <= 1]
            if names:
                return parse_manifest(z.read(sorted(names, key=len)[0]))
    except (OSError, zipfile.BadZipFile):
        pass
    return None


def choose_pack(dirs, game: str):
    packs = []
    for d in dirs:
        try:
            entries = sorted(os.listdir(d))
        except OSError:
            continue
        for e in entries:
            p = os.path.join(d, e)
            if e.startswith(".") or not (os.path.isdir(p) or e.lower().endswith(".zip")):
                continue
            m = read_pack(p)
            if isinstance(m, dict) and m.get("package_uid"):
                packs.append((p, m))
    g = norm(game)
    named = [pm for pm in packs if g and norm(pm[1].get("game_name", "")) and
             (norm(pm[1].get("game_name", "")) in g or g in norm(pm[1].get("game_name", "")))]
    if named:
        return named[-1], len(packs)
    if len(packs) == 1 and not named:
        return packs[0], 1
    return None, len(packs)


def choose_variant(manifest: dict) -> str:
    """TRACKER_VARIANT from settings.conf if the pack has it; else a variant with Archipelago auto-tracking,
    preferring one made for a tall screen (the bottom screen is taller than wide); else the pack's first."""
    variants = manifest.get("variants") or {}
    if not isinstance(variants, dict) or not variants:
        return ""
    want = os.environ.get("TRACKER_VARIANT", "")
    if want in variants:
        return want
    ap = [k for k, v in variants.items() if isinstance(v, dict) and "ap" in (v.get("flags") or [])] or list(variants)
    tall = [k for k in ap if "vertical" in (k + " " + str((variants[k] or {}).get("display_name", ""))).lower()]
    return (tall or ap)[0]


def has_tall_layout(path: str, variant: str) -> bool:
    """Whether the pack lays itself out for a window taller than wide: a "vertical" variant, or a
    "tracker_vertical" layout (PopTracker uses that one when the window is taller than wide)."""
    if "vertical" in variant.lower():
        return True
    try:
        if os.path.isdir(path):
            files = [os.path.join(r, f) for r, _, fs in os.walk(path) for f in fs if f.endswith(".json")]
            return any(b'"tracker_vertical"' in open(f, "rb").read() for f in files if "layout" in f.lower())
        z = zipfile.ZipFile(path)
        return any(b'"tracker_vertical"' in z.read(n) for n in z.namelist()
                   if n.endswith(".json") and "layout" in n.lower())
    except (OSError, zipfile.BadZipFile):
        return False


def patch_meta(patch: str) -> dict:
    try:
        return json.loads(zipfile.ZipFile(patch).read("archipelago.json"))
    except Exception:
        return {}


# ---- the page's side: the screen as a picture, and taps --------------------------------------------------------

def info(logs: str) -> dict:
    try:
        with open(os.path.join(logs, "tracker.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def frame(fb: str, width: int, height: int, have: str = ""):
    """(checksum, BMP bytes) of the top-left width x height of the X screen that Xvfb keeps in the XWD file fb
    (PopTracker's window sits there), or (checksum, None) when the checksum is still `have`. BMP because the
    pixels can go out as they are (32-bit BGRX, top-down), with no encoding work for Python under x86
    translation; the checksum runs over the screen's rows in place, so an unchanged picture costs little."""
    with open(fb, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        head = [int.from_bytes(data[i:i + 4], "big") for i in range(0, 100, 4)]
        size, sw, sh, bpp, stride, ncolors = head[0], head[4], head[5], head[11], head[12], head[19]
        if bpp != 32:
            raise ValueError(f"screen is {bpp}-bit")
        width, height = max(1, min(width, sw)), max(1, min(height, sh))
        start, row = size + 12 * ncolors, width * 4
        with memoryview(data) as view:
            crc = str(zlib.adler32(view[start:start + stride * height]) ^ (width << 16 | height))
        if crc == have:
            return crc, None
        pixels = b"".join(data[start + y * stride:start + y * stride + row] for y in range(height))
    bmp = (b"BM" + (54 + len(pixels)).to_bytes(4, "little") + b"\0\0\0\0" + (54).to_bytes(4, "little") +
           (40).to_bytes(4, "little") + width.to_bytes(4, "little") + (-height).to_bytes(4, "little", signed=True) +
           (1).to_bytes(2, "little") + (32).to_bytes(2, "little") + bytes(4) + len(pixels).to_bytes(4, "little") +
           (2835).to_bytes(4, "little") * 2 + bytes(8))
    return crc, bmp + pixels


_x = {}
_xlock = threading.Lock()         # the page's server answers from several threads; Xlib is not thread-safe


def click(display: str, x: int, y: int, button: int = 1, move_only=False) -> str:
    """Move the pointer of PopTracker's screen to x,y and press a button there (1 left, 3 right, 4/5 wheel)."""
    with _xlock:
        return _click(display, x, y, button, move_only)


def _click(display, x, y, button, move_only) -> str:
    import ctypes
    import ctypes.util
    try:
        if not _x:
            x11 = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
            lib = os.path.join(XVFB, "lib", "libXtst.so.6")
            xt = ctypes.CDLL(lib if os.path.exists(lib) else (ctypes.util.find_library("Xtst") or "libXtst.so.6"))
            x11.XOpenDisplay.restype = ctypes.c_void_p
            x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
            x11.XFlush.argtypes = [ctypes.c_void_p]
            x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
            xt.XTestFakeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
            xt.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
            _x.update(x11=x11, xt=xt, dpy=None, name=None)
        if _x["dpy"] and _x["name"] != display:
            _x["x11"].XCloseDisplay(_x["dpy"]); _x["dpy"] = None
        if not _x["dpy"]:
            _x["dpy"] = _x["x11"].XOpenDisplay(display.encode())
            _x["name"] = display
            if not _x["dpy"]:
                return "the tracker's screen is not running"
        d, xt = _x["dpy"], _x["xt"]
        xt.XTestFakeMotionEvent(d, -1, int(x), int(y), 0)
        if not move_only:
            xt.XTestFakeButtonEvent(d, int(button), 1, 0)
            xt.XTestFakeButtonEvent(d, int(button), 0, 30 if button in (1, 3) else 0)
        _x["x11"].XFlush(d)
        return ""
    except OSError as e:
        _x.clear()
        return f"cannot reach the tracker's screen: {e}"


# ---- running Xvfb and PopTracker ------------------------------------------------------------------------------

def free_display() -> int:
    for n in range(90, 100):
        if not os.path.exists(f"/tmp/.X{n}-lock") and not os.path.exists(f"/tmp/.X11-unix/X{n}"):
            return n
    return 0


def main() -> int:
    args = sys.argv[1:]
    logs = args.pop(0)
    parent = int(args.pop(0)) if args and args[0].isdigit() else 0
    opt = {"--packs": []}
    while args:
        a = args.pop(0)
        if a == "--packs":
            while args and not args[0].startswith("--"):
                opt["--packs"].append(args.pop(0))
        elif args:
            opt[a] = args.pop(0)
    out = os.path.join(logs, "tracker.json")
    stop = os.path.join(logs, ".stop")

    def publish(**kw):
        tmp = out + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(kw, f)
        os.replace(tmp, out)

    def alive() -> bool:
        if os.path.exists(stop):
            return False
        if parent:
            try:
                os.kill(parent, 0)
            except ProcessLookupError:
                return False
            except OSError:
                pass
        return True

    meta = patch_meta(opt["--patch"]) if opt.get("--patch") else {}
    game = meta.get("game", "")
    slot = opt.get("--slot") or meta.get("player_name", "")
    server = opt.get("--server", "")
    dirs = opt["--packs"]
    found, count = choose_pack(dirs, game)
    if not found:
        why = (f"No PopTracker pack names {game or 'this game'}." if count else "No PopTracker pack was found.")
        publish(problem=why + " To see a tracker here, put the game's PopTracker pack (the .zip from the pack's "
                "download page) in the Droidipelago/trackers folder on internal storage, then start the game again.")
        log(f"tracker: no pack for {game!r} in {dirs} ({count} pack(s) seen)")
        return 0
    path, manifest = found
    variant = choose_variant(manifest)
    name = manifest.get("name") or os.path.basename(path)
    log(f"tracker: game={game!r} pack={os.path.basename(path)} uid={manifest.get('package_uid')} variant={variant!r}"
        f" tall={has_tall_layout(path, variant)}")
    if not os.access(os.path.join(PT, "poptracker"), os.X_OK):
        publish(problem="This Droidipelago runtime has no PopTracker in it.")
        return 1
    if not slot:
        publish(problem="The tracker does not know the slot name: add a line SLOT=YourName to the game file or settings.conf.")
        return 0

    # PopTracker's own files: settings, saved state and logs, kept with the game's data.
    home = os.path.join(os.path.dirname(logs), "tracker")
    conf_dir = os.path.join(home, "config", "PopTracker")
    os.makedirs(conf_dir, exist_ok=True)
    size = os.environ.get("TRACKER_SIZE") or (TALL if has_tall_layout(path, variant) else WIDE)
    try:
        w, h = (min(max(int(v), 200), 1600) for v in size.lower().split("x"))
    except ValueError:
        w, h = (int(v) for v in TALL.split("x"))
    conf_file = os.path.join(conf_dir, "PopTracker.json")
    try:
        with open(conf_file, encoding="utf-8") as f:
            conf = json.load(f)
    except (OSError, ValueError):
        conf = {}
    conf.update({
        "check_for_updates": False, "add_emo_packs": False, "do_not_track": True,  # no first-run questions
        "software_renderer": True, "vsync": False,           # no GPU in Xvfb
        "fps_limit": 3, "software_fps_limit": 3,             # it redraws every frame: keep that cheap
        "window": {"pos": [0, 0], "size": [w, h], "always_on_top": False},
        "show_always_on_top_button": False,
        # Only the room may feed the tracker. A pack for a SNES game also reads the game's memory through
        # SNI when it finds one, and SNI then probes RetroArch, which can crash it (seen on an AYN Thor with
        # Super Metroid). An address with a port replaces PopTracker's default ones; nothing listens here.
        "usb2snes": "ws://127.0.0.1:9",
    })
    with open(conf_file, "w", encoding="utf-8") as f:
        json.dump(conf, f, indent=1)

    env = dict(os.environ, HOME=home, XDG_CONFIG_DIR=os.path.join(home, "config"))
    xlib = os.path.join(XVFB, "lib")
    env["LD_LIBRARY_PATH"] = ":".join(p for p in (os.path.join(PT, "lib"), xlib, env.get("LD_LIBRARY_PATH", "")) if p)
    for k in ("WAYLAND_DISPLAY", "SDL_VIDEODRIVER"):
        env.pop(k, None)
    fbdir = os.path.join(home, "screen")
    os.makedirs(fbdir, exist_ok=True)

    xvfb = pt = None
    restarts = 0
    keep = False                 # leave a problem in tracker.json for the page when giving up
    ptlog = os.path.join(logs, "poptracker.log")
    open(ptlog, "w").close()
    open(os.path.join(logs, "xvfb.log"), "w").close()
    seen = os.path.join(logs, "tracker.seen")       # touched by the page each time it fetches the screen
    try:
        idle = int(os.environ.get("TRACKER_IDLE") or 0)
    except ValueError:
        idle = 0
    client_log = os.path.join(logs, "client.log")
    try:
        cpos = os.path.getsize(client_log)
    except OSError:
        cpos = 0
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))      # the launcher stops us: still tidy up below
    state = {}
    try:
        while alive():
            if xvfb is None or xvfb.poll() is not None:
                n = free_display()
                if not n:
                    publish(problem="No free X display for the tracker.")
                    return 1
                display = f":{n}"
                # No GLX: PopTracker draws in software, and with GLX Xvfb loads Mesa (under translation, through
                # Vulkan) for nothing. Xvfb starts the keymap compiler through a shell, which DroidDeck's
                # translation has been seen to fail now and then (AYN Thor): try a few times.
                for attempt in range(1, 5):
                    xvfb = subprocess.Popen([os.path.join(XVFB, "bin", "Xvfb"), display, "-screen", "0",
                                             f"{max(w, SCREEN[0])}x{max(h, SCREEN[1])}x24", "-fbdir", fbdir,
                                             "-nolisten", "tcp", "-extension", "GLX",
                                             "-xkbdir", os.path.join(XVFB, "share", "xkb"), "-noreset"],
                                            cwd=XVFB, env=env, stdin=subprocess.DEVNULL,
                                            stdout=open(os.path.join(logs, "xvfb.log"), "a"), stderr=subprocess.STDOUT)
                    for _ in range(60):
                        if os.path.exists(f"/tmp/.X11-unix/X{n}") or xvfb.poll() is not None:
                            break
                        time.sleep(0.5)
                    if xvfb.poll() is None or not alive():
                        break
                    log(f"tracker: Xvfb exited ({xvfb.returncode}), attempt {attempt}")
                    time.sleep(2)
                if xvfb.poll() is not None:
                    publish(problem="The tracker's screen (Xvfb) did not start. See xvfb.log in the game's logs.")
                    keep = True
                    return 1
                if pt and pt.poll() is None:
                    pt.terminate()
                pt = None
            if pt is None or pt.poll() is not None:
                if pt is not None:
                    restarts += 1
                    log(f"tracker: PopTracker exited ({pt.returncode}), restart {restarts}")
                    if restarts > 5:
                        publish(problem="PopTracker keeps stopping with this pack. See poptracker.log in the game's logs.")
                        keep = True
                        return 1
                    time.sleep(3)
                cmd = [os.path.join(PT, "poptracker"), "--ap-host", server, "--ap-slot", slot]
                if opt.get("--password"):
                    cmd += ["--ap-password", opt["--password"]]
                if variant:
                    cmd += ["--pack-variant", variant]
                cmd.append(path)
                pt = subprocess.Popen(cmd, cwd=PT, env=dict(env, DISPLAY=display), stdin=subprocess.DEVNULL,
                                      stdout=open(ptlog, "a"), stderr=subprocess.STDOUT)
                state = dict(display=display, fb=os.path.join(fbdir, "Xvfb_screen0"), width=w, height=h, pack=name,
                             game=game, pid=pt.pid)
                publish(**state)
                open(seen, "a").close()
                os.utime(seen, None)
                paused, pos = False, os.path.getsize(ptlog)
            # PopTracker's window grows to what the pack's layout needs; the page shows exactly the window.
            size = os.path.getsize(ptlog)
            if size > pos:
                with open(ptlog, "rb") as f:
                    f.seek(pos)
                    chunk = f.read(size - pos)
                pos += chunk.rfind(b"\n") + 1
                for line in chunk.decode("utf-8", "replace").splitlines():
                    m = RESIZED.match(line)
                    if m and (int(m.group(1)), int(m.group(2))) != (state["width"], state["height"]):
                        state.update(width=int(m.group(1)), height=int(m.group(2)))
                        publish(**state)
            # The room can come back on another port after archipelago.gg paused it: follow the launcher's note.
            try:
                csize = os.path.getsize(client_log)
            except OSError:
                csize = cpos
            if csize < cpos:
                cpos = 0
            if csize > cpos:
                with open(client_log, "rb") as f:
                    f.seek(cpos)
                    chunk = f.read(csize - cpos)
                cpos += chunk.rfind(b"\n") + 1
                for line in chunk.decode("utf-8", "replace").splitlines():
                    m = MOVED.match(line.strip())
                    if m and m.group(1) != server:
                        server = m.group(1)
                        log(f"tracker: the room moved to {server}; restarting PopTracker")
                        pt.send_signal(signal.SIGCONT)
                        pt.terminate()
                        try:
                            pt.wait(5)
                        except subprocess.TimeoutExpired:
                            pt.kill()
                        restarts -= 1               # not PopTracker's fault
            # TRACKER_IDLE=<seconds> in settings.conf: freeze PopTracker while nobody has looked at it for that
            # long (it rejoins the room when looked at again). Off by default.
            if idle > 0:
                try:
                    away = time.time() - os.path.getmtime(seen)
                except OSError:
                    away = 0
                if not paused and away > idle:
                    pt.send_signal(signal.SIGSTOP); paused = True
                elif paused and away < 5:
                    pt.send_signal(signal.SIGCONT); paused = False
            time.sleep(1)
    finally:
        for p in (pt, xvfb):
            if p and p.poll() is None:
                p.send_signal(signal.SIGCONT)
                p.send_signal(signal.SIGTERM)
        for p in (pt, xvfb):
            try:
                p and p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()
        try:
            keep or os.remove(out)
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
