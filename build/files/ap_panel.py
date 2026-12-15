"""A web page for the running game's Archipelago client, for a second screen or a browser beside the game.

usage: ap_panel.py <logs dir> [launcher pid]   (started by launch.sh; AP_PANEL=0 in settings.conf: off)

Serves http://127.0.0.1:38290/ for as long as the game runs. If that port is taken (another app, or a
previous game's server still stopping) it waits a few seconds for it, then takes the next free port up to
38299. The address goes in <logs dir>/panel.url (removed again on exit), and /api/hello answers with a
Droidipelago marker, so the companion app finds the page on whichever port it got. The page shows what the client prints (items sent and received, hints, chat, the launcher's "==" notes), the room
status line that ap_status.py keeps, and a link to the room's page, where the room's trackers are. A text box
sends a line to the client the way the `ap` console does: "!hint <item>", "!status", chat, or client
commands such as "/missing". When the launcher runs PopTracker for the game (ap_tracker.py), a Tracker tab
shows its screen, and taps on it are passed to PopTracker as mouse clicks.

How it reaches the second screen: DroidDeck runs the session without a network namespace of its own, so a
server on 127.0.0.1 here is reachable from Android apps on the same device (a browser, or a small WebView
app on the bottom screen) and from Firefox in DroidDeck's bottom-screen KDE desktop. See docs/SECOND-SCREEN.md.

Safety: it listens on 127.0.0.1 only. Requests must name 127.0.0.1 or localhost as their Host (so a web page
cannot reach it through DNS rebinding), and sending needs a POST with the X-Droidipelago header, which web
pages from elsewhere cannot add without a CORS preflight this server never approves. Lines that would move
the client to another room or stop it (/connect, /disconnect, /exit) are refused, and the two that cannot be
undone (!release, !collect) are sent only when the request says the player confirmed them (the page asks
first: a second Send of the same line). Nothing is ever sent to the emulator.

Uses only the standard library. Stops when <logs dir>/.stop appears, or when the launcher (its pid as the
second argument) is gone, so a launcher that was killed does not leave it holding the port.
"""
import json
import os
import re
import subprocess
import sys
import threading
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aputil  # noqa: E402
try:
    import ap_tracker               # PopTracker's screen, when the launcher started it (docs/TRACKERS.md)
except ImportError:
    ap_tracker = None

LOGS = sys.argv[1]
PARENT = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 0
LOG = os.path.join(LOGS, "client.log")
FIFO = os.path.join(LOGS, "client.in")
STATUS = os.path.join(LOGS, "status.txt")
STOP = os.path.join(LOGS, ".stop")
URL_FILE = os.path.join(LOGS, "panel.url")
FIRST_PORT = int(os.environ.get("AP_PANEL_PORT", "38290"))
HEADER = "X-Droidipelago"
MAX_LINE = 400
FIRST_READ = 64 * 1024          # how much of an existing log the page gets when it first opens

ANSI = aputil.ANSI
ROOM_PAGE = re.compile(r"^== room page: .*?(https?://\S+)")
# Noise in the client's log: Python's (same list as ap-console.sh), the x86 translator's own notes, and
# warnings about community .apworld manifests that the player can do nothing about. (Seen on an AYN Thor.)
NOISE = re.compile(r"^(Traceback|  File |    |During handling|The above exception)|ModuleNotFoundError|UserWarning|"
                   r"warnings\.warn|Could not load world|_speedups|logging initialized|^ *\^*$|"
                   r"^[EDIW] (Failed to remap|Hiding directory entry)|^  import pkg_resources|"
                   r"^ERROR:root:(Invalid or missing manifest|compatible_version)")
REFUSED = re.compile(r"^/(connect|disconnect|exit)\b", re.I)
UNDOABLE = re.compile(r"^!(release|collect)\b", re.I)     # sent only with "confirm": true from the page

room_page = ""


def clean(raw: str):
    """The lines worth showing, with the client's colour codes kept (the page draws them, as the main client's
    window does); which lines to keep is decided on the text without them."""
    global room_page
    out = []
    for line in raw.splitlines():
        line = line.rstrip()
        plain = ANSI.sub("", line)
        if not plain or NOISE.search(plain):
            continue
        m = ROOM_PAGE.match(plain)
        if m:
            room_page = m.group(1)
        out.append(line)
    return out


def read_log(start: int):
    """Lines of client.log from byte offset start (whole lines only) and the offset to ask from next time."""
    try:
        size = os.path.getsize(LOG)
    except OSError:
        return [], 0
    tail = start < 0                       # first visit: only the last part of a long log
    if tail or start > size:               # (start > size: the log was started again)
        start = max(0, size - FIRST_READ) if tail else 0
    with open(LOG, "rb") as f:
        f.seek(start)
        data = f.read(size - start)
    if tail and start > 0:                 # began mid-file: drop the partial first line
        cut = data.find(b"\n") + 1
        data, start = data[cut:], start + cut
    end = data.rfind(b"\n")
    if end < 0:
        return [], start
    return clean(data[: end + 1].decode("utf-8", "replace")), start + end + 1


# What the client's log says about its two connections; the last matching line wins.
ROOM_UP = ("has joined",)
ROOM_DOWN = aputil.ROOM_DOWN
GAME_UP = ("Connected to BizHawk",)
GAME_DOWN = ("Waiting to connect to BizHawk", "Awaiting connection to BizHawk", "Connection closed",
             "Lost connection to BizHawk")
# The state is carried forward: each call reads only what the log gained since the last one, so a line such as
# "Connected to BizHawk" counts however much the room has said since.
_tail = aputil.LogTail(LOG)
_room = _game = None


def status() -> tuple:
    """(status line, whether it is a problem). The room part is ap_status.py's line (status.txt) when that
    helper runs, else read from the client's log; "waiting for the game" is added while the client is not
    connected to the emulator, because the room only answers ! commands once the client is logged in, and
    it logs in only with the game connected."""
    global _room, _game
    new = _tail.lines()
    if _tail.restarted:              # the client was started again: nothing is known about it yet
        _room = _game = None
    room, game = _room, _game
    for line in new:
        line = ANSI.sub("", line).strip()
        if line == "Connected" or any(s in line for s in ROOM_UP):
            room = True
        elif any(s in line for s in ROOM_DOWN):
            room = False
        if any(s in line for s in GAME_UP):
            game = True
        elif any(s in line for s in GAME_DOWN):
            game = False
    _room, _game = room, game
    try:
        with open(STATUS, encoding="utf-8", errors="replace") as f:
            text = f.read().strip()
    except OSError:
        text = ""
    if not text:
        text = {True: "connected to the room", False: "NOT connected to the room, retrying",
                None: "connecting to the room"}[room]
    bad = "NOT connected" in text
    text = short(text)
    if game is False and not bad:
        text, bad = "Waiting for the game", True
    return text, bad


PORT = re.compile(r"\(([^()\s]*?)(:\d+)\)")
CHECKS = re.compile(r", (\d+) checks? sent after reconnecting")
OFFLINE = re.compile(r"NOT connected to the room for (\d+ min)")


def short(line: str) -> str:
    """The page's one-line status from ap_status.py's longer line (which RetroArch also shows as a
    notification, so it stays as it is): "connected to the room (archipelago.gg:12345)" -> "Connected (:12345)".
    The full lines are in the log the page shows."""
    m = PORT.search(line)
    port = f" ({m.group(2)})" if m else ""
    if line.startswith("connected"):
        c = CHECKS.search(line)
        return "Connected" + port + (f", {c.group(1)} sent" if c else "")
    if line.startswith("connecting"):
        return "Connecting" + port + "..."
    if line.startswith("waiting for the Archipelago client"):
        return "Starting..."
    if line.startswith("NOT connected"):
        o = OFFLINE.search(line)
        return f"Offline {o.group(1)}, retrying" if o else "Offline, retrying"
    return line[:1].upper() + line[1:]


# The tracker starts when the Tracker tab is first opened (launch.sh writes its command to tracker.start).
TRACKER_START = os.path.join(LOGS, "tracker.start")
# When this page runs on the device's own ARM Python it cannot run the tracker's x86 command: launch.sh
# writes tracker.ask instead, and starts the tracker itself once this page leaves tracker.go.
TRACKER_ASK = os.path.join(LOGS, "tracker.ask")
TRACKER_GO = os.path.join(LOGS, "tracker.go")
tracker_proc = None
tracker_asked = 0.0
tracker_lock = threading.Lock()


def start_tracker() -> None:
    """Runs the tracker's command from tracker.start, once; the file goes as soon as it is read."""
    global tracker_proc, tracker_asked
    with tracker_lock:
        if tracker_proc is not None or tracker_asked:
            return
        if os.path.exists(TRACKER_ASK):
            try:
                os.remove(TRACKER_ASK)
                open(TRACKER_GO, "w").close()
            except OSError:
                return
            tracker_asked = time.time()
            print("tracker: the Tracker tab was opened; asked the launcher to start it", flush=True)
            return
        try:
            with open(TRACKER_START, encoding="utf-8") as f:
                cmd = f.read()
            os.remove(TRACKER_START)
        except OSError:
            return
        print("tracker: the Tracker tab was opened; starting it", flush=True)
        tracker_proc = subprocess.Popen(["/bin/bash", "-c", cmd], stdin=subprocess.DEVNULL)


def tracker_state() -> dict:
    """What the page's Tracker tab shows: nothing (no tracker), "startable" (the tab's first opening starts
    it), PopTracker's screen size once it runs, or a note for the player (no pack, downloading one); with the
    slot, for the room's own tracker."""
    if not ap_tracker:
        return {}
    if tracker_proc is None and not tracker_asked:
        startable = os.path.exists(TRACKER_START) or os.path.exists(TRACKER_ASK)
        return {"startable": True} if startable else ap_tracker_state()
    t = ap_tracker.info(LOGS)
    # Started, nothing to show yet: keep the tab and its note. (Started by the launcher: allow it two minutes.)
    starting = tracker_proc.poll() is None if tracker_proc else time.time() - tracker_asked < 120
    if not t and starting:
        return {"startable": True}
    return ap_tracker_state(t)


def ap_tracker_state(t=None) -> dict:
    t = ap_tracker.info(LOGS) if t is None else t
    out = {k: t[k] for k in ("slot", "game", "problem", "busy") if t.get(k)}
    if t.get("display") and not t.get("problem"):
        out.update(width=t.get("width"), height=int(t.get("height", 0)) - int(t.get("top", 0)),
                   pack=t.get("pack", ""), ap=bool(t.get("ap")),
                   views=[{k: v[k] for k in ("id", "title", "parent") if v.get(k)} for v in t.get("views") or []])
        if out["views"]:
            out["view"] = ap_tracker.current_view(LOGS)
    return out


def send(text: str, confirmed: bool = False) -> str:
    text = text.replace("\r", " ").replace("\n", " ").strip()[:MAX_LINE]
    if not text:
        return "nothing to send"
    if REFUSED.match(text):
        return "that command is not available here"
    if UNDOABLE.match(text) and not confirmed:
        return "that command cannot be undone: confirm it in the page first"
    try:
        # Non-blocking: if nothing reads the pipe (the game has ended), fail instead of hanging.
        fd = os.open(FIFO, os.O_WRONLY | os.O_NONBLOCK)
    except OSError:
        return "the Archipelago client is not running"
    try:
        os.write(fd, (text + "\n").encode("utf-8"))
    finally:
        os.close(fd)
    return ""


class Handler(BaseHTTPRequestHandler):
    server_version = "ap_panel"

    def log_message(self, fmt, *args):      # keep panel.log for problems only
        pass

    def allowed_host(self) -> bool:
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        return host in ("127.0.0.1", "localhost", "::1")

    def reply(self, code: int, body: bytes, kind: str):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def json(self, obj, code=200):
        self.reply(code, json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):
        if not self.allowed_host():
            return self.reply(403, b"forbidden", "text/plain")
        path, _, query = self.path.partition("?")
        if path == "/":
            return self.reply(200, PAGE.replace("__PAGE_ID__", PAGE_ID).encode("utf-8"), "text/html; charset=utf-8")
        if path == "/api/hello":
            # "folder": the Droidipelago folder the game was started from, as the launcher saw it (launch.sh writes
            # folder.txt): the companion app warns when it edits another one.
            hello = {"droidipelago": "companion-page", "version": 1}
            try:
                with open(os.path.join(LOGS, "folder.txt"), encoding="utf-8") as f:
                    folder = f.readline().strip()
                if folder:
                    hello["folder"] = folder
            except OSError:
                pass
            return self.json(hello)
        if path == "/api/log":
            params = dict(p.split("=", 1) for p in query.split("&") if "=" in p)
            try:
                start = int(params.get("from", "-1"))
            except ValueError:
                start = -1
            # Starting the tracker is a side effect, so it needs the header too (a web page cannot add it to a
            # request here without CORS approval, which this server never gives; a plain link or image can't).
            if params.get("tracker") == "1" and self.headers.get(HEADER) == "1":
                start_tracker()
            lines, nxt = read_log(start)
            st, bad = status()
            return self.json({"lines": lines, "next": nxt, "status": st, "bad": bad, "room": room_page, "page": PAGE_ID,
                              "tracker": tracker_state()})
        if path == "/api/tracker/frame":
            t = ap_tracker.info(LOGS) if ap_tracker else {}
            if not t.get("fb"):
                return self.reply(404, b"no tracker", "text/plain")
            try:
                os.utime(os.path.join(LOGS, "tracker.seen"), None)   # someone is looking (TRACKER_IDLE)
            except OSError:
                pass
            try:
                have = query[5:] if query.startswith("have=") else ""
                # The window's size from X: tracker.json has it only a second later, after a change of view.
                size = (ap_tracker.window_size(t["display"]) if t.get("display") else None) or                     (int(t.get("width", 0)), int(t.get("height", 0)))
                crc, bmp = ap_tracker.frame(t["fb"], size[0], size[1], have, int(t.get("top", 0)))
            except (OSError, ValueError, IndexError):
                return self.reply(503, b"tracker screen not ready", "text/plain")
            if bmp is None:
                self.send_response(204)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/bmp")
            self.send_header("Content-Length", str(len(bmp)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame", str(crc))
            self.end_headers()
            self.wfile.write(bmp)
            return
        self.reply(404, b"not found", "text/plain")

    def do_POST(self):
        if not self.allowed_host() or self.headers.get(HEADER) != "1":
            return self.reply(403, b"forbidden", "text/plain")
        if self.path not in ("/api/send", "/api/tracker/input", "/api/tracker/restart", "/api/tracker/view"):
            return self.reply(404, b"not found", "text/plain")
        try:
            n = min(int(self.headers.get("Content-Length", "0")), 4096)
            body = json.loads(self.rfile.read(n).decode("utf-8"))
            text = body.get("text", "")
        except (ValueError, AttributeError):
            return self.json({"error": "bad request"}, 400)
        if self.path == "/api/tracker/restart":
            if not (ap_tracker and ap_tracker.info(LOGS).get("display")):
                return self.json({"error": "the tracker is not running"})
            open(os.path.join(LOGS, "tracker.restart"), "w").close()
            return self.json({"ok": True})
        if self.path == "/api/tracker/view":       # show one part of the tracker (docs/TRACKER-VIEWS.md)
            if not (ap_tracker and ap_tracker.info(LOGS).get("display")):
                return self.json({"error": "the tracker is not running"})
            problem = ap_tracker.set_view(LOGS, str(body.get("id", "")))
            return self.json({"error": problem} if problem else {"ok": True})
        if self.path == "/api/tracker/input":
            t = ap_tracker.info(LOGS) if ap_tracker else {}
            if not t.get("display"):
                return self.json({"error": "the tracker is not running"})
            try:
                w, h = ap_tracker.window_size(t["display"]) or (int(t["width"]), int(t["height"]))
                x = max(0, min(int(body["x"]), w - 1))
                top = int(t.get("top", 0))           # PopTracker's own menu bar is not shown and cannot be tapped
                y = max(0, min(int(body["y"]), h - top - 1)) + top
                button = int(body.get("button", 1))
            except (KeyError, ValueError, TypeError):
                return self.json({"error": "bad request"}, 400)
            if button not in (1, 3, 4, 5):
                return self.json({"error": "bad request"}, 400)
            problem = ap_tracker.click(t["display"], x, y, button, bool(body.get("move")))
            return self.json({"error": problem} if problem else {"ok": True})
        problem = send(str(text), body.get("confirm") is True)
        self.json({"error": problem} if problem else {"ok": True})


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Archipelago</title>
<style>
:root { color-scheme: dark; --bg:#101418; --panel:#1a2026; --text:#e6e9ec; --dim:#8b949e; --accent:#58a6ff;
        --item:#7ee787; --hint:#d2a8ff; --note:#8b949e; --bad:#ff7b72; }
* { box-sizing: border-box; }
html, body { height: 100%; margin: 0; background: var(--bg); color: var(--text);
             font: 16px/1.35 system-ui, sans-serif; }
body { display: flex; flex-direction: column; }
/* One line that stays the same whatever is shown below it; each view has its own bar under it. */
header { display: flex; gap: 8px; align-items: center; padding: 6px 10px; background: var(--panel);
         flex-wrap: nowrap; white-space: nowrap; }
#status { flex: 1; min-width: 0; font-weight: 600; overflow: hidden; text-overflow: ellipsis; }
#status.bad { color: var(--bad); }
header a { color: var(--accent); flex: none; }
.seg { display: flex; flex: none; } .seg[hidden] { display: none; }
.seg button { background: #2d333b; color: var(--text); border: 1px solid #444c56; padding: 6px 10px; font: inherit; }
.seg button:first-child { border-radius: 6px 0 0 6px; } .seg button:last-child { border-radius: 0 6px 6px 0; border-left: 0; }
.seg button.on { background: var(--accent); color: #000; }
.bar { display: flex; gap: 4px; padding: 4px 10px; align-items: center; flex-wrap: nowrap; white-space: nowrap;
       overflow: hidden; }
.bar button { background: #2d333b; color: var(--text); border: 1px solid #444c56; border-radius: 6px;
              padding: 4px 10px; font: inherit; font-size: 14px; }
.bar button.on { background: var(--accent); color: #000; }
.bar span { color: var(--dim); font-size: 13px; overflow: hidden; text-overflow: ellipsis; }
/* Tracker bar: the left part (#tnav) is free for buttons that move around in PopTracker; on the right, the
   tracker's state, its tools, and which tracker (Pop or Room), lined up under the Tracker button (lineUp). */
#tnav { flex: 1; min-width: 0; display: flex; gap: 4px; overflow-x: auto; scrollbar-width: none; }
#tnav button { flex: none; }
/* A thin line between PopTracker's own buttons on the left and the page's fixed ones on the right (none while there
   are no PopTracker buttons). */
#tdiv { flex: none; align-self: stretch; width: 1px; margin: 3px 6px; background: #6e7681; }
#tnav:empty + #tdiv { visibility: hidden; }
/* The "..." of a view that has views of its own (one per tab of the pack's own tab set), and their list. */
#tnav button.sub { padding: 4px 8px; }
#vmenu { position: fixed; max-height: 60vh; overflow-y: auto; background: var(--panel); border: 1px solid #444c56;
         border-radius: 6px; padding: 4px 0; box-shadow: 0 4px 16px #000a; z-index: 6; }
#vmenu[hidden] { display: none; }
#vmenu button { display: block; width: 100%; text-align: left; background: none; border: 0; color: var(--text);
                padding: 8px 14px; font: inherit; }
#vmenu button.on { color: var(--accent); }
#vmenu button:active { background: #2d333b; }
.bar button:disabled { color: var(--dim); border-color: #30363d; background: #22272e; }
/* While PopTracker changes to another view: a spinner in place of the in-between pictures. */
#tload { position: absolute; left: 50%; top: 50%; width: 36px; height: 36px; margin: -18px 0 0 -18px;
         border: 4px solid #444c56; border-top-color: var(--accent); border-radius: 50%;
         animation: spin 0.8s linear infinite; pointer-events: none; }
#tload[hidden] { display: none; }
#tbox.loading #ti { visibility: hidden; }
@keyframes spin { to { transform: rotate(360deg); } }
#tconn { display: inline-block; flex: none; width: 12px; height: 12px; border-radius: 50%; margin: 0 4px; background: var(--dim); }
#tconn.up { background: var(--item); } #tconn.down { background: var(--bad); } #tconn[hidden] { display: none; }
.bar button.icon { padding: 2px 8px; line-height: 0; }
.bar button.icon svg { width: 18px; height: 18px; }
#tsel { display: flex; flex: none; }
/* The right part's buttons as tall as the left part's (the icons and smaller text would make them shorter). */
#tbar > button, #tsel { align-self: stretch; }
#tsel button { flex: 1 1 0; min-width: 0; padding: 4px 0; border-radius: 0; overflow: hidden; font-size: 13px; }
#tsel button:first-child { border-radius: 6px 0 0 6px; } #tsel button:last-child { border-radius: 0 6px 6px 0; }
#tsel button + button { border-left: 0; }
/* No PopTracker pack (Pop) or no room page (Room): the button stays in its place, but black with a dashed
   outline, and cannot be chosen. The outline is drawn with gradients rather than a dashed border, whose
   dashes and gaps are too short to see at this size: 5 px dashes, 3 px gaps, 2 px thick. */
#tsel button:disabled { color: var(--dim); cursor: default; border-color: transparent; border-right: 0;
  background-color: #000;
  background-image: repeating-linear-gradient(90deg, #8b949e 0 5px, transparent 5px 8px),
                    repeating-linear-gradient(90deg, #8b949e 0 5px, transparent 5px 8px),
                    repeating-linear-gradient(180deg, #8b949e 0 5px, transparent 5px 8px),
                    repeating-linear-gradient(180deg, #8b949e 0 5px, transparent 5px 8px);
  background-size: 100% 2px, 100% 2px, 2px 100%, 2px 100%;
  background-position: 0 0, 0 100%, 0 0, 100% 0; background-repeat: no-repeat;
  background-origin: border-box; }
#tsel button[hidden] + button, #tsel button:has(+ button[hidden]) { border-radius: 6px; border-left: 1px solid #444c56; }
nav { display: flex; gap: 4px; }
form button, .quick button, #fs { background: #2d333b; color: var(--text); border: 1px solid #444c56;
         border-radius: 6px; padding: 6px 10px; font: inherit; }
#log { flex: 1; overflow-y: auto; padding: 6px 10px; font-family: ui-monospace, monospace; font-size: 14px;
       white-space: pre-wrap; word-break: break-word; }
#log div { padding: 1px 0; }
.item { color: var(--item); } .hint { color: var(--hint); } .note { color: var(--note); }
/* A line the client coloured itself (player, item and location names, as in the main client's window): the rest of it
   in the usual text colour. */
#log div.ansi { color: var(--text); }
.quick { display: flex; gap: 4px; padding: 4px 10px 0; flex-wrap: wrap; position: relative; }
.quick #more.on { background: var(--accent); color: #000; }
/* The other commands: a list that opens upwards from the More button, over the messages. */
#cmds { position: absolute; left: 10px; right: 10px; bottom: 100%; max-height: 60vh; overflow-y: auto;
        background: var(--panel); border: 1px solid #444c56; border-radius: 6px; padding: 4px 0;
        box-shadow: 0 -4px 16px #000a; z-index: 5; }
#cmds h4 { margin: 6px 12px 2px; font-size: 13px; color: var(--dim); font-weight: 600; }
#cmds button { display: block; width: 100%; text-align: left; background: none; border: 0; color: var(--text);
               padding: 7px 12px; font: inherit; }
#cmds button:active { background: #2d333b; }
#cmds b { font-family: ui-monospace, monospace; font-weight: 600; }
#cmds span { color: var(--dim); font-size: 14px; }
form { display: flex; gap: 6px; padding: 6px 10px 8px; }
input { flex: 1; min-width: 0; background: #0d1117; color: var(--text); border: 1px solid #444c56;
        border-radius: 6px; padding: 8px; font: inherit; }
#err { color: var(--bad); padding: 0 10px; min-height: 0; }
#tv { flex: 1; min-height: 0; display: flex; flex-direction: column; }
#tbox { flex: 1; min-height: 0; position: relative; overflow: hidden; touch-action: none; }
#ti { position: absolute; left: 0; top: 0; transform-origin: 0 0; pointer-events: none; user-select: none;
      -webkit-user-select: none; max-width: none; }
/* The room's tracker page (archipelago.gg's WebHost) keeps its logo header fixed at the top, 110 px tall, or 220
   px on a screen up to 768 px wide (its base.css). A page from another site cannot be restyled, so the frame
   is moved up by that much inside a box that cuts it off (--cut, set in the script). */
#twebbox { flex: 1; min-height: 0; position: relative; overflow: hidden; background: #fff; }
#twebbox[hidden] { display: none; }
#tweb { position: absolute; left: 0; top: calc(-1 * var(--cut, 0px)); width: 100%; height: calc(100% + var(--cut, 0px));
        border: 0; background: #fff; }
#tmsg { display: flex; align-items: flex-start; gap: 8px; padding: 12px; color: var(--dim); max-width: 36em; }
#tmsg[hidden] { display: none; }
#tmsgt { flex: 1; }
#tmsgx { flex: none; background: none; border: 0; color: var(--dim); font: inherit; font-size: 22px; line-height: 1;
         padding: 0 4px; cursor: pointer; }
body.tracker #log, body.tracker .quick, body.tracker #f, body.tracker #cbar { display: none; }
body:not(.tracker) #tv { display: none; }
/* The companion app's small floating window (picture-in-picture; ddPip below): nothing to tap, only the newest item
   and hint lines in larger text, or only the tracker's picture. */
body.pip header, body.pip .bar, body.pip .quick, body.pip #f, body.pip #err, body.pip #tmsg, body.pip #vmenu { display: none; }
body.pip:not(.tracker) #log { overflow: hidden; display: flex; flex-direction: column; justify-content: flex-end; padding: 4px 6px;
                font: 600 15px/1.25 system-ui, sans-serif; }
body.pip #log div { flex: none; padding: 2px 0; }
body.pip #log div:not(.item):not(.hint) { display: none; }
body.pip #log div.item[hidden], body.pip #log div.hint[hidden] { display: block; }
</style></head><body>
<header><span id="status">Waiting for the game...</span><a id="room" target="_blank" rel="noopener" hidden>Room
 page</a><span class="seg" id="views" hidden><button id="vmsg" class="on">Messages</button><button
 id="tb">Tracker</button></span><button id="fs" title="Full screen" hidden>&#x26F6;</button></header>
<div class="bar" id="cbar"><nav><button data-f="all" class="on">All</button><button data-f="item">Items</button><button
 data-f="hint">Hints</button></nav></div>
<div id="log"></div>
<div id="tv"><div class="bar" id="tbar"><div id="tnav"></div><span id="tdiv" aria-hidden="true"></span><span id="tconn" role="img"></span><button
 id="fit" hidden disabled>Fit</button><button id="rbtn" class="icon" title="Right click: while on, every tap is a right click (it switches tracker items off)"
 aria-label="Right click" hidden><svg viewBox="0 0 16 20" aria-hidden="true"><rect x="1.5"
 y="1.5" width="13" height="17" rx="6.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 1.5V9M1.5
 9h13" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8.8 2.3a5.7 5.7 0 0 1 5 5.9H8.8z"
 fill="currentColor"/></svg></button><button id="trst" class="icon" title="Restart PopTracker" aria-label="Restart PopTracker"
 hidden><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M16 10a6 6 0 1 1-1.8-4.3" fill="none"
 stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="M15.5 2.5v4h-4" fill="none" stroke="currentColor"
 stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></button><div id="tsel"><button id="vpt"
 title="PopTracker: the map and item tracker">Pop</button><button id="vweb" title="The room's own tracker on its web page">Room</button></div></div><div id="tmsg"><span id="tmsgt">Starting the tracker...</span><button
 id="tmsgx" title="Close this note" aria-label="Close this note">&#x2715;</button></div><div
 id="tbox"><img id="ti" alt="" draggable="false" hidden><div id="tload" hidden></div></div><div id="vmenu" hidden></div><div id="twebbox" hidden><iframe id="tweb" title="Room tracker"></iframe></div></div>
<div id="err"></div>
<div class="quick"><button data-q="!hint ">!hint</button><button data-q="!status">!status</button><button
 data-q="/missing">/missing</button><button data-q="/received">/received</button><button
 data-q="!help">!help</button><button id="more" aria-expanded="false">More &#x25BE;</button><div
 id="cmds" hidden></div></div>
<form id="f"><input id="t" autocomplete="off" placeholder="!hint item, or a chat message"><button>Send</button></form>
<script>
const log = document.getElementById('log'), input = document.getElementById('t'), err = document.getElementById('err');
let from = -1, filter = 'all', stick = true;
// The companion app keeps this page open from one game to the next, and the next game may answer on the same
// address with a newer version of this page: load that one.
const PAGE_ID = '__PAGE_ID__';
// A line under the log for a few seconds: a send that failed, or a ! command the room did not answer.
let notice = '', noticeUntil = 0, askedAt = 0, failed = 0;
function say(text, ms) { notice = text; noticeUntil = Date.now() + (ms || 8000); err.textContent = text; }
// Follow new lines unless the player has scrolled up to read (kept across the browser being frozen while
// the handheld sleeps, when a size change would otherwise leave the view stuck above the newest lines).
log.addEventListener('scroll', () => { stick = log.scrollTop + log.clientHeight >= log.scrollHeight - 30; });
addEventListener('resize', () => { if (stick) log.scrollTop = log.scrollHeight; });
// The client's colour codes (SGR): the eight basic colours as the main client's window draws them
// (NetUtils.JSONtoTextParser.color_codes), and the exact 24-bit colour patch_ap.py (12) has it write after each.
const BASIC = {30: '#000000', 31: '#EE0000', 32: '#00FF7F', 33: '#FAFAD2', 34: '#6495ED', 35: '#EE00EE', 36: '#00EEEE',
               37: '#FFFFFF'};
// Fills d with the line as text and coloured spans; returns the line's text without the codes, and whether it had colour.
function paint(l, d) {
  const re = /\x1b\[([\d;]*)m/g;
  let last = 0, st = {}, m, plain = '', any = false;
  const put = t => {
    if (!t) return;
    plain += t;
    if (!st.fg && !st.bg && !st.b && !st.u) { d.append(t); return; }
    any = true;
    const s = document.createElement('span'); s.textContent = t;
    if (st.fg) s.style.color = st.fg;
    if (st.bg) s.style.background = st.bg;
    if (st.b) s.style.fontWeight = 'bold';
    if (st.u) s.style.textDecoration = 'underline';
    d.append(s);
  };
  while ((m = re.exec(l))) {
    put(l.slice(last, m.index)); last = re.lastIndex;
    const p = m[1] === '' ? [0] : m[1].split(';').map(Number);
    for (let i = 0; i < p.length; i++) {
      const c = p[i];
      if (c === 0) st = {};
      else if (c === 1) st.b = 1;
      else if (c === 4) st.u = 1;
      else if (c >= 30 && c <= 37) st.fg = BASIC[c];
      else if (c === 39) delete st.fg;
      else if (c >= 40 && c <= 47) st.bg = BASIC[c - 10];
      else if (c === 49) delete st.bg;
      else if ((c === 38 || c === 48) && p[i + 1] === 2) {
        const v = 'rgb(' + p.slice(i + 2, i + 5).join(',') + ')';
        if (c === 38) st.fg = v; else st.bg = v;
        i += 4;
      }
    }
  }
  put(l.slice(last).replace(/\x1b\[[\d;]*[A-Za-z]/g, ''));
  return [plain, any];
}
function kind(l) {
  if (/\[Hint\]:/.test(l)) return 'hint';
  if (/ sent .+ to .+ \(.+\)$| found their .+ \(.+\)$|^Received /.test(l)) return 'item';
  if (/^== /.test(l)) return 'note';
  return '';
}
function show(d) { d.hidden = filter !== 'all' && !d.classList.contains(filter); }
async function poll() {
  try {
    const r = await fetch('/api/log?from=' + from + (document.body.classList.contains('tracker') ? '&tracker=1' : ''),
                          {headers: {'X-Droidipelago': '1'}});
    const j = await r.json();
    if (j.page && j.page !== PAGE_ID) { location.reload(); return; }
    const end = stick;
    if (j.next < from) log.textContent = '';
    failed = 0;
    if (j.lines.length) askedAt = 0;
    for (const l of j.lines) {
      const d = document.createElement('div'), [plain, coloured] = paint(l, d);
      d.className = kind(plain); if (coloured) d.classList.add('ansi'); show(d); log.append(d);
    }
    while (log.childElementCount > 3000) log.firstChild.remove();
    from = j.next;
    if (end) log.scrollTop = log.scrollHeight;
    const s = document.getElementById('status');
    s.textContent = j.status || 'Starting...'; s.className = j.bad ? 'bad' : '';
    const a = document.getElementById('room'); if (j.room) { a.href = j.room; a.hidden = false; }
    tracker(j.tracker || {});
    // "!" commands go to the room's server; "/" commands are answered by the client itself. The server only
    // answers once the client is logged in to the room, which needs the game to be connected first.
    if (askedAt && Date.now() - askedAt > 6000) {
      askedAt = 0;
      say('No answer from the room. The client is probably not logged in to the room right now (it waits for ' +
          'the game to connect first). Try again in a moment.', 20000);
    }
    err.textContent = Date.now() < noticeUntil ? notice : '';
  } catch (e) {
    err.textContent = 'The game has ended or is starting; trying again...';
    // In the companion app: after 5 s the app looks for the page again (the next game may be on another port).
    if (++failed >= 5 && app && app.lost) { failed = 0; app.lost(); }
  }
  setTimeout(poll, 1000);
}
// Full screen hides the browser's tab and address bars (and covers a desktop's taskbar). Browsers only allow
// it from a tap, so it is a button; Back or Esc leaves it.
const fs = document.getElementById('fs'), root = document.documentElement;
// In the Droidipelago Companion app (companion/), the window leaves the controller with the game except while
// the player types in the box, and is full screen already.
const app = window.DroidipelagoCompanion;
// Android moves the keyboard to this screen only when the player touches a window that can take it. While the
// player is in the game the app's window cannot, so the first touch makes it able to (the app says whether it
// already could) and the second one brings up the keyboard.
const hint = input.placeholder;
if (app) {
  input.addEventListener('pointerdown', e => {
    if (app.typing(true)) return;
    e.preventDefault(); input.placeholder = 'Tap again to type';
    setTimeout(() => {          // no second tap: give the controller back
      if (document.activeElement !== input) { input.placeholder = hint; app.typing(false); }
    }, 5000);
  });
  input.addEventListener('focus', () => { input.placeholder = hint; });
  input.addEventListener('blur', () => { input.placeholder = hint; app.typing(false); });
}
if (root.requestFullscreen && !app) {
  fs.hidden = false;
  fs.onclick = () => document.fullscreenElement ? document.exitFullscreen() : root.requestFullscreen().catch(() => {});
}
document.querySelectorAll('nav button').forEach(b => b.onclick = () => {
  filter = b.dataset.f; document.querySelectorAll('nav button').forEach(x => x.classList.toggle('on', x === b));
  for (const d of log.children) show(d); log.scrollTop = log.scrollHeight;
});
// The other commands, under More. One that needs a name, or that cannot be undone (!release, !collect), is
// put in the text box instead of being sent, to be finished or confirmed with Send.
const COMMANDS = [
  ['Asked of the room', [
    ['!players', 'who is in the room'],
    ['!remaining', 'your items still out in the world (if the room allows it)'],
    ['!checked', 'the locations you have checked'],
    ['!hint_location ', 'what is at a location: type its name'],
    ['!alias ', 'your name in the chat: type it'],
    ['!countdown 10', 'a countdown for everyone in the room', true],
    ['!release', 'give out all the items still in your world (cannot be undone)', true],
    ['!collect', 'take all your items from the other worlds now', true]]],
  ['Answered on the handheld', [
    ['/items', 'every item name in this game'],
    ['/locations', 'every location name in this game'],
    ['/item_groups', 'names that stand for several items, for !hint'],
    ['/location_groups', 'names that stand for several locations'],
    ['/help', "the client's own commands"]]]];
const more = document.getElementById('more'), cmds = document.getElementById('cmds');
function quick(q, edit) {
  if (edit || q.endsWith(' ')) { input.value = q; input.focus(); } else send(q);
}
for (const [title, list] of COMMANDS) {
  const h = document.createElement('h4'); h.textContent = title; cmds.append(h);
  for (const [q, what, edit] of list) {
    const b = document.createElement('button'), c = document.createElement('b'), d = document.createElement('span');
    c.textContent = q.trim(); d.textContent = ' ' + what; b.append(c, d);
    b.onclick = () => { openCmds(false); quick(q, edit); };
    cmds.append(b);
  }
}
function openCmds(on) {
  cmds.hidden = !on; more.classList.toggle('on', on); more.setAttribute('aria-expanded', on);
}
more.onclick = e => { e.stopPropagation(); openCmds(cmds.hidden); };
document.addEventListener('pointerdown', e => { if (!cmds.hidden && !cmds.contains(e.target) && e.target !== more) openCmds(false); });
document.querySelectorAll('.quick > button[data-q]').forEach(b => b.onclick = () => quick(b.dataset.q));
// !release and !collect cannot be undone: the first Send only asks, and the same line sent again within 15 seconds
// goes, marked as confirmed (ap_panel.py refuses them otherwise).
let armed = '', armedAt = 0;
async function send(text) {
  const line = text.trim(), undoable = /^!(release|collect)\b/i.test(line);
  if (undoable && !(armed === line && Date.now() - armedAt < 15000)) {
    armed = line; armedAt = Date.now();
    say(line.split(/\s/)[0] + ' cannot be undone. Tap Send again within 15 seconds to send it.', 15000);
    return false;
  }
  armed = '';
  try {
    const r = await fetch('/api/send', {method: 'POST', headers: {'X-Droidipelago': '1', 'Content-Type':
      'application/json'}, body: JSON.stringify({text, confirm: undoable})});
    const j = await r.json();
    if (j.error) { say(j.error); return false; }
    noticeUntil = 0; err.textContent = '';
    if (text.trim().startsWith('!')) askedAt = Date.now();
    return true;
  } catch (e) { say('Could not reach the game.'); return false; }
}
document.getElementById('f').onsubmit = async e => {
  e.preventDefault(); if (await send(input.value)) { input.value = ''; if (app) input.blur(); }
};
// ---- Tracker tab. Two views:
// - PopTracker (ap_tracker.py) as a picture of its window. A tap is a left click where it lands (the pointer
//   stays there, so PopTracker shows its hover pop-ups), a long press a right click, and so is every tap while
//   the "Right click" button is on (PopTracker switches items off with a right click). Two fingers zoom and
//   move the picture; zoomed in, one finger moves it too, otherwise dragging up or down turns the wheel.
// - The room's own tracker page from the website the room is on (archipelago.gg), for any game, with no
//   pack: items and checks, no map. Needs internet; loaded once, the site's page keeps itself up to date.
const tmsgt = document.getElementById('tmsgt'), twebbox = document.getElementById('twebbox');
let closedNote = '';
document.getElementById('tmsgx').onclick = () => { closedNote = tmsgt.textContent; tmsg.hidden = true; };
document.documentElement.style.setProperty('--cut', (screen.width <= 768 ? 220 : 110) + 'px');
const tb = document.getElementById('tb'), ti = document.getElementById('ti'), tmsg = document.getElementById('tmsg'),
      tbox = document.getElementById('tbox'), tweb = document.getElementById('tweb'), fitb = document.getElementById('fit'),
      vpt = document.getElementById('vpt'), vweb = document.getElementById('vweb'), tsel = document.getElementById('tsel'),
      views = document.getElementById('views'), vmsg = document.getElementById('vmsg'),
      trst = document.getElementById('trst'), tconn = document.getElementById('tconn'), rbtn = document.getElementById('rbtn'),
      tnav = document.getElementById('tnav'), tload = document.getElementById('tload');
// "Right click" on: every tap is a right click until it is pressed again (a long press is one right click too).
let rightTaps = false;
rbtn.onclick = () => { rightTaps = !rightTaps; rbtn.classList.toggle('on', rightTaps); };
let shownView = '';                       // the view just asked for, until the server reports it
let tinfo = {}, frameAt = '', fastUntil = 0, frameTimer = 0, fetching = false, roomPage = '', mode = '', webAt = 0;
let z = 1, tx = 0, ty = 0;                // zoom (1 = whole window fits) and where the picture sits
function tracker(t) {
  tinfo = t; roomPage = document.getElementById('room').href || '';
  if (t.view === shownView) shownView = '';           // the server has it now (and knows when PopTracker restarts)
  const web = /^https:\/\/[^/]+\/room\/[^/?#]+/.test(roomPage);
  views.hidden = !(t.width || t.problem || t.startable || (t.slot && web));
  // Room without a room page (a room not on a WebHost such as archipelago.gg, and no ROOM= in settings.conf):
  // shown, but disabled like Pop without a pack, so the player can see the view exists and why it is off.
  vpt.disabled = !t.width && !t.busy && !t.startable; vweb.disabled = !web;
  vpt.title = vpt.disabled ? 'PopTracker: no tracker pack for this game' : 'PopTracker: the map and item tracker';
  vweb.title = vweb.disabled ? 'Room: no room page is known for this room (set ROOM= in settings.conf)'
                             : "The room's own tracker on its web page";
  if (!mode || (mode === 'pt' && vpt.disabled) || (mode === 'web' && vweb.disabled)) mode = t.width || t.busy || t.startable ? 'pt' : 'web';
  show();
  if (views.hidden && document.body.classList.contains('tracker')) view(false);
  if (pipWant) pipTracker();
}
function show() {
  const on = document.body.classList.contains('tracker');
  vpt.classList.toggle('on', mode === 'pt'); vweb.classList.toggle('on', mode === 'web');
  const pt = mode === 'pt' && tinfo.width;
  tbox.hidden = !pt; ti.hidden = !pt; twebbox.hidden = mode !== 'web';
  fitb.hidden = !pt; fitb.disabled = z <= 1.01; trst.hidden = !pt; rbtn.hidden = !pt;
  views2(pt ? tinfo.views || [] : []);
  // PopTracker's own connection light is in its menu bar, which is not shown (ap_tracker.py, MENU_BAR).
  tconn.hidden = !pt; tconn.className = tinfo.ap ? 'up' : 'down';
  tconn.title = tinfo.ap ? 'PopTracker is tracking the room' : 'PopTracker is not connected to the room';
  tconn.setAttribute('aria-label', tconn.title);
  lineUp();
  const note = mode === 'web' ? (tinfo.problem && !tinfo.busy ? tinfo.problem : '') :
                     (tinfo.problem || (tinfo.width ? '' : 'Starting the tracker...'));
  // A note the player closed stays closed until it says something else.
  tmsgt.textContent = note; tmsg.hidden = !note || note === closedNote;
  if (on && mode === 'web' && !tweb.getAttribute('src') && Date.now() - webAt > 30000) loadWeb();
}
// Parts of the tracker (ap_tracker.py, views; docs/TRACKER-VIEWS.md), as buttons in the bar's free left part:
// a tap makes PopTracker show that part alone, in a window of its size, so the picture fills the screen. A part
// that is a set of tabs in the pack (such as one map per region) has a "..." after it with one view per tab;
// while one of those is shown, the "..." carries its name, and if that tab has tabs of its own, another "..."
// follows it, and so on.
const vmenu = document.getElementById('vmenu');
function views2(list) {
  const cur = shownView || tinfo.view, key = JSON.stringify(list) + '|' + cur;
  if (key === tnav.dataset.key) return;
  tnav.dataset.key = key; tnav.textContent = ''; vmenu.hidden = true;
  const byId = {}, chain = new Set();
  for (const v of list) byId[v.id] = v;
  for (let v = byId[cur]; v && !chain.has(v.id); v = byId[v.parent]) chain.add(v.id);
  const subOf = id => list.filter(v => v.parent === id);
  // After a view with views of its own: its "..." (the one shown, by name, when it is one of them), and so on
  // down to the view shown, which gets a "..." of its own when it has views below it.
  const subs = id => {
    const kids = subOf(id);
    if (!kids.length) return;
    const sel = kids.find(x => chain.has(x.id)), m = document.createElement('button');
    m.className = 'sub' + (sel ? ' on' : ''); m.textContent = sel ? sel.title + ' \u25BE' : '\u2026';
    m.title = byId[id].title + ': ' + kids.map(x => x.title).join(', ');
    m.onclick = e => { e.stopPropagation(); menu(m, id, kids, cur); };
    tnav.appendChild(m);
    if (sel) subs(sel.id);
  };
  for (const v of list.filter(v => !v.parent)) {
    const b = document.createElement('button');
    b.textContent = v.title; b.classList.toggle('on', chain.has(v.id));
    b.onclick = () => pickView(v.id);
    tnav.appendChild(b);
    subs(v.id);
  }
  requestAnimationFrame(showCurrent);
}
// When the buttons do not all fit, scroll the bar so the current view's button (or its "...") is in sight.
function showCurrent() {
  const on = [...tnav.querySelectorAll('button.on')].pop();
  if (!on || !tnav.clientWidth) return;
  const r = on.getBoundingClientRect(), box = tnav.getBoundingClientRect();
  if (r.left < box.left) tnav.scrollLeft -= box.left - r.left + 8;
  else if (r.right > box.right) tnav.scrollLeft += r.right - box.right + 8;
}
function menu(at, id, subs, cur) {
  if (!vmenu.hidden && vmenu.dataset.at === id) { vmenu.hidden = true; return; }
  vmenu.textContent = ''; vmenu.dataset.at = id;
  for (const v of subs) {
    const b = document.createElement('button');
    b.textContent = v.title; b.classList.toggle('on', v.id === cur);
    b.onclick = () => { vmenu.hidden = true; pickView(v.id); };
    vmenu.appendChild(b);
  }
  const r = at.getBoundingClientRect();
  vmenu.hidden = false;
  vmenu.style.top = r.bottom + 4 + 'px';
  vmenu.style.left = Math.max(4, Math.min(r.left, innerWidth - vmenu.offsetWidth - 4)) + 'px';
}
document.addEventListener('pointerdown', e => { if (!vmenu.hidden && !vmenu.contains(e.target) && !e.target.closest('#tnav .sub')) vmenu.hidden = true; }, true);
// From a tap on a view until PopTracker has drawn it, the picture is hidden behind a spinner: the window first
// takes the view's size with the old view in it, then the new view comes. The server answers once PopTracker
// has drawn the view (set_view); the picture shows again with the next new one after that; at most 6 s.
let loading = null;
function loaded() { loading = null; tbox.classList.remove('loading'); tload.hidden = true; place(); }
async function pickView(id) {
  shownView = id; views2(tinfo.views || []);
  if (id !== tinfo.view) {
    loading = {posted: false, still: 0, timer: setTimeout(loaded, 6000)};
    tbox.classList.add('loading'); tload.hidden = false;
  }
  const l = loading;
  try {
    const r = await fetch('/api/tracker/view', {method: 'POST', headers: {'X-Droidipelago': '1',
      'Content-Type': 'application/json'}, body: JSON.stringify({id})});
    const j = await r.json(); if (j.error) { say(j.error); if (l === loading) { clearTimeout(l.timer); loaded(); } }
  } catch (e) { say('Could not reach the tracker.'); if (l && l === loading) { clearTimeout(l.timer); loaded(); } }
  if (l && l === loading) l.posted = true;
  z = 1; soon();
}
async function loadWeb() {
  webAt = Date.now();
  const m = roomPage.match(/^(https:\/\/[^/]+)\/room\/([^/?#]+)/);
  if (!m) return;
  try {
    const r = await fetch(m[1] + '/api/room_status/' + m[2]);
    const j = await r.json();
    const i = (j.players || []).findIndex(p => p[0] === tinfo.slot);
    const url = m[1] + '/tracker/' + j.tracker + (i >= 0 ? '/0/' + (i + 1) : '');
    tweb.onload = keepFocus;
    if (tweb.src !== url) tweb.src = url; else tweb.contentWindow.location.replace(url);
  } catch (e) { say('Could not reach the room\'s website for its tracker.'); }
}
// The website's tracker page puts the cursor in its search box when it loads, which brings up the keyboard and
// (in the companion app) takes the controller from the game. Take focus back from it for a few seconds.
function keepFocus() {
  const until = Date.now() + 5000;
  (function check() {
    if (document.activeElement === tweb) { tweb.blur(); window.focus(); if (app) app.typing(false); }
    if (Date.now() < until) setTimeout(check, 100);
  })();
}
function view(on) {
  document.body.classList.toggle('tracker', on); tb.classList.toggle('on', on); vmsg.classList.toggle('on', !on);
  if (on) { show(); requestAnimationFrame(place); requestAnimationFrame(showCurrent); soon(); } else log.scrollTop = log.scrollHeight;   // (sized while hidden: fit again)
}
tb.onclick = () => view(true);
vmsg.onclick = () => view(false);
// The companion app's small floating window (picture-in-picture, MainActivity.pip): on, the page shows only the
// newest item and hint lines ('msg') or only the tracker ('tracker'); off, the view the player had before comes back.
// Returns whether this game has a tracker to show; when that changes later (the page learns it with its first
// answer from the game), it tells the app (pipHasTracker) and shows the view asked for.
let pipWas = null, pipWant = '', pipHas = null;
window.ddPip = (on, which) => {
  const has = !views.hidden;
  if (on) {
    if (pipWas === null) pipWas = document.body.classList.contains('tracker');
    pipWant = which; pipHas = has;
    document.body.classList.add('pip'); openCmds(false); vmenu.hidden = true;
    view(which === 'tracker' && has);
    stick = true; log.scrollTop = log.scrollHeight;
  } else if (pipWas !== null) {
    pipWant = ''; pipHas = null;
    document.body.classList.remove('pip'); view(pipWas && has); pipWas = null;
  }
  return has;
};
function pipTracker() {
  const has = !views.hidden, on = document.body.classList.contains('tracker');
  if (pipWant === 'tracker' && has && !on) view(true);
  if (has !== pipHas) { pipHas = has; if (app && app.pipHasTracker) app.pipHasTracker(has); }
}
trst.onclick = async () => {
  try {
    const r = await fetch('/api/tracker/restart', {method: 'POST', headers: {'X-Droidipelago': '1'}, body: '{}'});
    const j = await r.json(); say(j.error || 'Starting PopTracker again; it takes a few seconds.', 6000);
  } catch (e) { say('Could not reach the tracker.'); }
  z = 1; setTimeout(soon, 4000);
};
vpt.onclick = () => { mode = 'pt'; show(); requestAnimationFrame(place); soon(); };
vweb.onclick = () => { mode = 'web'; show(); };
fitb.onclick = () => { z = 1; place(); };
// Look again now and keep looking quickly for three seconds (the tab was opened, or the player tapped).
function soon() { fastUntil = Date.now() + 3000; if (!fetching) { clearTimeout(frameTimer); frames(); } }
async function frames() {
  fetching = true;
  if (document.body.classList.contains('tracker') && mode === 'pt' && tinfo.width && !document.hidden) {
    try {
      const r = await fetch('/api/tracker/frame?have=' + frameAt);
      // (The server answers a change of view once PopTracker has drawn it: the next new picture is the view,
      // or, if that came in already, the same picture again.)
      const done = loading && loading.posted && (r.status === 200 || (r.status === 204 && ++loading.still >= 1));
      if (r.status === 200) {
        frameAt = r.headers.get('X-Frame') || '';
        const url = URL.createObjectURL(await r.blob()), old = ti.src, l = done ? loading : null;
        ti.onload = () => { if (old.startsWith('blob:')) URL.revokeObjectURL(old); place();
                            if (l && l === loading) { clearTimeout(l.timer); loaded(); } };
        ti.src = url;
      }
      else if (done) { clearTimeout(loading.timer); loaded(); }
    } catch (e) {}
  }
  // Every 10 s while nobody touches it (a tracker does not need more, and the game must not pay for it),
  // every 0.2 s for three seconds after a tap or after opening the tab.
  fetching = false;
  frameTimer = setTimeout(frames, Date.now() < fastUntil || loading ? 200 : 10000);
}
// The picture's size on screen: fit * z, kept inside the box (centred where it is smaller than the box).
function fit() { return Math.min(tbox.clientWidth / (ti.naturalWidth || 1), tbox.clientHeight / (ti.naturalHeight || 1)); }
function place() {
  if (!ti.naturalWidth || !tbox.clientHeight) return;      // not shown: done when it is
  z = Math.min(Math.max(z, 1), 8);
  const s = fit() * z, w = ti.naturalWidth * s, h = ti.naturalHeight * s, bw = tbox.clientWidth, bh = tbox.clientHeight;
  tx = w <= bw ? (bw - w) / 2 : Math.min(0, Math.max(bw - w, tx));
  ty = h <= bh ? (bh - h) / 2 : Math.min(0, Math.max(bh - h, ty));
  ti.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + s + ')';
  fitb.disabled = z <= 1.01;
}
addEventListener('resize', place);
addEventListener('resize', lineUp);
// Pop and Room sit right under the Tracker button and share its width, so they read as its two kinds.
function lineUp() {
  if (!document.body.classList.contains('tracker')) return;
  const r = tb.getBoundingClientRect(), bar = tsel.parentElement.getBoundingClientRect();
  if (!r.width) return;
  tsel.style.width = r.width + 'px';
  tsel.style.marginRight = Math.max(0, bar.right - 10 - r.right) + 'px';
}
function at(e) {
  const r = ti.getBoundingClientRect();
  return {x: Math.floor((e.clientX - r.left) * ti.naturalWidth / r.width),
          y: Math.floor((e.clientY - r.top) * ti.naturalHeight / r.height)};
}
function inside(p) { return p.x >= 0 && p.y >= 0 && p.x < ti.naturalWidth && p.y < ti.naturalHeight; }
async function press(p, button, move) {
  try {
    const r = await fetch('/api/tracker/input', {method: 'POST', headers: {'X-Droidipelago': '1',
      'Content-Type': 'application/json'}, body: JSON.stringify({x: p.x, y: p.y, button, move: !!move})});
    const j = await r.json(); if (j.error) say(j.error);
  } catch (e) { say('Could not reach the tracker.'); }
  soon();
}
const fingers = new Map();
let touch = null, pinch = null;
function spread() { const [a, b] = [...fingers.values()]; return {d: Math.hypot(a.x - b.x, a.y - b.y) || 1,
  x: (a.x + b.x) / 2 - tbox.getBoundingClientRect().left, y: (a.y + b.y) / 2 - tbox.getBoundingClientRect().top}; }
tbox.addEventListener('contextmenu', e => e.preventDefault());
tbox.addEventListener('pointerdown', e => {
  e.preventDefault(); try { tbox.setPointerCapture(e.pointerId); } catch (x) {}
  fingers.set(e.pointerId, {x: e.clientX, y: e.clientY});
  if (fingers.size === 2) {                     // a second finger: zooming, so no click from the first one
    if (touch) { clearTimeout(touch.timer); touch.done = true; }
    const g = spread(); pinch = {d: g.d, x: g.x, y: g.y, z, tx, ty};
    return;
  }
  if (fingers.size > 2) return;
  const p = at(e);
  touch = {p, y: e.clientY, x: e.clientX, tx, ty, drag: false, sent: 0, done: !inside(p)};
  if (!touch.done) touch.timer = setTimeout(() => { if (touch && !touch.drag && !touch.done) { touch.done = true; press(p, 3); } }, 450);
});
tbox.addEventListener('pointermove', e => {
  if (!fingers.has(e.pointerId)) return;
  fingers.set(e.pointerId, {x: e.clientX, y: e.clientY});
  if (pinch && fingers.size === 2) {
    const g = spread(), s0 = fit() * pinch.z;
    z = pinch.z * g.d / pinch.d;
    const s1 = fit() * Math.min(Math.max(z, 1), 8);
    tx = g.x - (pinch.x - pinch.tx) * s1 / s0; ty = g.y - (pinch.y - pinch.ty) * s1 / s0;   // the spot under the fingers stays there
    place(); return;
  }
  if (!touch || touch.done) return;
  const dx = e.clientX - touch.x, dy = e.clientY - touch.y;
  if (!touch.drag && Math.abs(dy) < 14 && Math.abs(dx) < 14) return;
  clearTimeout(touch.timer); touch.drag = true;          // a drag: no click when it ends
  if (z > 1.01) { tx = touch.tx + dx; ty = touch.ty + dy; place(); return; }
  const want = Math.trunc(dy / 40);                      // not zoomed: one wheel step per 40 pixels; down = wheel up
  for (; touch.sent < want; touch.sent++) press(touch.p, 4);
  for (; touch.sent > want; touch.sent--) press(touch.p, 5);
});
function lift(e) {
  fingers.delete(e.pointerId);
  if (fingers.size < 2) pinch = null;
  if (!touch || fingers.size) { if (!fingers.size) touch = null; return; }
  clearTimeout(touch.timer);
  if (e.type === 'pointerup' && !touch.done && !touch.drag) press(touch.p, rightTaps ? 3 : 1);
  touch = null;
}
tbox.addEventListener('pointerup', lift);
tbox.addEventListener('pointercancel', lift);
frames();
poll();
</script></body></html>
"""
PAGE_ID = "%08x" % zlib.adler32(PAGE.encode("utf-8"))      # changes with any change to the page



def bind(port: int):
    try:
        return ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError:
        return None


def main() -> int:
    server = None
    for _ in range(10):          # the usual port, for up to 5 s (a previous game's server may be stopping)
        server = bind(FIRST_PORT)
        if server or os.path.exists(STOP):
            break
        time.sleep(0.5)
    for port in range(FIRST_PORT + 1, FIRST_PORT + 10):
        if server:
            break
        server = bind(port)
    if server is None:
        print(f"no free port in {FIRST_PORT}-{FIRST_PORT + 9}")
        return 1
    server.daemon_threads = True
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    with open(URL_FILE, "w") as f:
        f.write(url + "\n")
    print(f"panel: {url}", flush=True)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True).start()
    while aputil.keep_running(STOP, PARENT):
        time.sleep(1)
    try:
        os.remove(URL_FILE)
    except OSError:
        pass
    server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
