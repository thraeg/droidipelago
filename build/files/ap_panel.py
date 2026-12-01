"""A web page for the running game's Archipelago client, for a second screen or a browser beside the game.

usage: ap_panel.py <logs dir> [launcher pid]   (started by launch.sh; AP_PANEL=0 in settings.conf: off)

Serves http://127.0.0.1:38290/ for as long as the game runs. If that port is taken (another app, or a
previous game's server still stopping) it waits a few seconds for it, then takes the next free port up to
38299. The address goes in <logs dir>/panel.url (removed again on exit), and /api/hello answers with a
Droidipelago marker, so the companion app and the desktop icon find the page on whichever port it got. The page
shows what the client prints (items sent and received, hints, chat, the launcher's "==" notes), the room
status line that ap_status.py keeps, and a link to the room's page, where the room's trackers are. A text box
sends a line to the client the way the `ap` console does: "!hint <item>", "!status", chat, or client
commands such as "/missing".

How it reaches the second screen: DroidDeck runs the session without a network namespace of its own, so a
server on 127.0.0.1 here is reachable from Android apps on the same device (a browser, or a small WebView
app on the bottom screen) and from Firefox in DroidDeck's bottom-screen KDE desktop. See docs/SECOND-SCREEN.md.

Safety: it listens on 127.0.0.1 only. Requests must name 127.0.0.1 or localhost as their Host (so a web page
cannot reach it through DNS rebinding), and sending needs a POST with the X-Droidipelago header, which web
pages from elsewhere cannot add without a CORS preflight this server never approves. Lines that would move
the client to another room or stop it (/connect, /disconnect, /exit) are refused. Nothing is ever sent to
the emulator.

Uses only the standard library. Stops when <logs dir>/.stop appears, or when the launcher (its pid as the
second argument) is gone, so a launcher that was killed does not leave it holding the port.
"""
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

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

ANSI = re.compile(r"\x1b\[[\d;]*m")
ROOM_PAGE = re.compile(r"^== room page: .*?(https?://\S+)")
# Noise in the client's log: Python's (same list as ap-console.sh), the x86 translator's own notes, and
# warnings about community .apworld manifests that the player can do nothing about. (Seen on an AYN Thor.)
NOISE = re.compile(r"^(Traceback|  File |    |During handling|The above exception)|ModuleNotFoundError|UserWarning|"
                   r"warnings\.warn|Could not load world|_speedups|logging initialized|^ *\^*$|"
                   r"^[EDIW] (Failed to remap|Hiding directory entry)|^  import pkg_resources|"
                   r"^ERROR:root:(Invalid or missing manifest|compatible_version)")
REFUSED = re.compile(r"^/(connect|disconnect|exit)\b", re.I)

room_page = ""


def clean(raw: str):
    global room_page
    out = []
    for line in raw.splitlines():
        line = ANSI.sub("", line).rstrip()
        if not line or NOISE.search(line):
            continue
        m = ROOM_PAGE.match(line)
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
ROOM_DOWN = ("Lost connection to the multiworld server", "Connection refused by the server",
             "no active multiworld server connection", "Failed to connect to the multiworld server")
GAME_UP = ("Connected to BizHawk",)
GAME_DOWN = ("Waiting to connect to BizHawk", "Awaiting connection to BizHawk", "Connection closed",
             "Lost connection to BizHawk")
STATUS_TAIL = 128 * 1024
_seen = (-1, None, None)       # (log size, room, game): the log is only read again when it grows


def status() -> tuple:
    """(status line, whether it is a problem). The room part is ap_status.py's line (status.txt) when that
    helper runs, else read from the client's log; "waiting for the game" is added while the client is not
    connected to the emulator, because the room only answers ! commands once the client is logged in, and
    it logs in only with the game connected."""
    global _seen
    room = game = None
    try:
        size = os.path.getsize(LOG)
        if size == _seen[0]:
            room, game = _seen[1], _seen[2]
            tail = ""
        else:
            with open(LOG, "rb") as f:
                f.seek(max(0, size - STATUS_TAIL))
                tail = f.read().decode("utf-8", "replace")
    except OSError:
        size, tail = -1, ""
    for line in tail.splitlines():
        line = ANSI.sub("", line).strip()
        if line == "Connected" or any(s in line for s in ROOM_UP):
            room = True
        elif any(s in line for s in ROOM_DOWN):
            room = False
        if any(s in line for s in GAME_UP):
            game = True
        elif any(s in line for s in GAME_DOWN):
            game = False
    _seen = (size, room, game)
    try:
        with open(STATUS, encoding="utf-8", errors="replace") as f:
            text = f.read().strip()
    except OSError:
        text = ""
    if not text:
        text = {True: "Connected to the room", False: "NOT connected to the room, retrying",
                None: "Connecting to the room..."}[room]
    bad = "NOT connected" in text
    if game is False:
        text += " - waiting for the game to connect"
        bad = True
    return text, bad


def send(text: str) -> str:
    text = text.replace("\r", " ").replace("\n", " ").strip()[:MAX_LINE]
    if not text:
        return "nothing to send"
    if REFUSED.match(text):
        return "that command is not available here"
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
            return self.reply(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        if path == "/api/hello":
            return self.json({"droidipelago": "companion-page", "version": 1})
        if path == "/api/log":
            params = dict(p.split("=", 1) for p in query.split("&") if "=" in p)
            try:
                start = int(params.get("from", "-1"))
            except ValueError:
                start = -1
            lines, nxt = read_log(start)
            st, bad = status()
            return self.json({"lines": lines, "next": nxt, "status": st, "bad": bad, "room": room_page})
        self.reply(404, b"not found", "text/plain")

    def do_POST(self):
        if not self.allowed_host() or self.headers.get(HEADER) != "1":
            return self.reply(403, b"forbidden", "text/plain")
        if self.path != "/api/send":
            return self.reply(404, b"not found", "text/plain")
        try:
            n = min(int(self.headers.get("Content-Length", "0")), 4096)
            text = json.loads(self.rfile.read(n).decode("utf-8")).get("text", "")
        except (ValueError, AttributeError):
            return self.json({"error": "bad request"}, 400)
        problem = send(str(text))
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
header { display: flex; gap: 8px; align-items: center; padding: 6px 10px; background: var(--panel);
         flex-wrap: wrap; }
#status { flex: 1; min-width: 10em; font-weight: 600; }
#status.bad { color: var(--bad); }
header a { color: var(--accent); }
nav { display: flex; gap: 4px; }
nav button, form button, .quick button, #fs { background: #2d333b; color: var(--text); border: 1px solid #444c56;
         border-radius: 6px; padding: 6px 10px; font: inherit; }
nav button.on { background: var(--accent); color: #000; }
#log { flex: 1; overflow-y: auto; padding: 6px 10px; font-family: ui-monospace, monospace; font-size: 14px;
       white-space: pre-wrap; word-break: break-word; }
#log div { padding: 1px 0; }
.item { color: var(--item); } .hint { color: var(--hint); } .note { color: var(--note); }
.quick { display: flex; gap: 4px; padding: 4px 10px 0; flex-wrap: wrap; }
form { display: flex; gap: 6px; padding: 6px 10px 8px; }
input { flex: 1; min-width: 0; background: #0d1117; color: var(--text); border: 1px solid #444c56;
        border-radius: 6px; padding: 8px; font: inherit; }
#err { color: var(--bad); padding: 0 10px; min-height: 0; }
</style></head><body>
<header><span id="status">Waiting for the game...</span><a id="room" target="_blank" rel="noopener" hidden>Room
 and trackers</a><nav><button data-f="all" class="on">All</button><button data-f="item">Items</button><button
 data-f="hint">Hints</button></nav><button id="fs" title="Full screen" hidden>&#x26F6;</button></header>
<div id="log"></div>
<div id="err"></div>
<div class="quick"><button data-q="!hint ">!hint</button><button data-q="!status">!status</button><button
 data-q="/missing">/missing</button><button data-q="/received">/received</button><button
 data-q="!help">!help</button></div>
<form id="f"><input id="t" autocomplete="off" placeholder="!hint item, or a chat message"><button>Send</button></form>
<script>
const log = document.getElementById('log'), input = document.getElementById('t'), err = document.getElementById('err');
let from = -1, filter = 'all', stick = true;
// A line under the log for a few seconds: a send that failed, or a ! command the room did not answer.
let notice = '', noticeUntil = 0, askedAt = 0, failed = 0;
function say(text, ms) { notice = text; noticeUntil = Date.now() + (ms || 8000); err.textContent = text; }
// Follow new lines unless the player has scrolled up to read (kept across the browser being frozen while
// the handheld sleeps, when a size change would otherwise leave the view stuck above the newest lines).
log.addEventListener('scroll', () => { stick = log.scrollTop + log.clientHeight >= log.scrollHeight - 30; });
addEventListener('resize', () => { if (stick) log.scrollTop = log.scrollHeight; });
function kind(l) {
  if (/\[Hint\]:/.test(l)) return 'hint';
  if (/ sent .+ to .+ \(.+\)$| found their .+ \(.+\)$|^Received /.test(l)) return 'item';
  if (/^== /.test(l)) return 'note';
  return '';
}
function show(d) { d.hidden = filter !== 'all' && d.className !== filter; }
async function poll() {
  try {
    const r = await fetch('/api/log?from=' + from);
    const j = await r.json();
    const end = stick;
    if (j.next < from) log.textContent = '';
    failed = 0;
    if (j.lines.length) askedAt = 0;
    for (const l of j.lines) {
      const d = document.createElement('div'); d.textContent = l; d.className = kind(l); show(d); log.append(d);
    }
    while (log.childElementCount > 3000) log.firstChild.remove();
    from = j.next;
    if (end) log.scrollTop = log.scrollHeight;
    const s = document.getElementById('status');
    s.textContent = j.status || 'Starting...'; s.className = j.bad ? 'bad' : '';
    const a = document.getElementById('room'); if (j.room) { a.href = j.room; a.hidden = false; }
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
document.querySelectorAll('.quick button').forEach(b => b.onclick = () => {
  if (b.dataset.q.endsWith(' ')) { input.value = b.dataset.q; input.focus(); } else send(b.dataset.q);
});
async function send(text) {
  try {
    const r = await fetch('/api/send', {method: 'POST', headers: {'X-Droidipelago': '1', 'Content-Type':
      'application/json'}, body: JSON.stringify({text})});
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
poll();
</script></body></html>
"""


def parent_alive() -> bool:
    if not PARENT:
        return True
    try:
        os.kill(PARENT, 0)
    except ProcessLookupError:
        return False
    except OSError:
        pass                     # exists, owned by someone else
    return True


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
    while not os.path.exists(STOP) and parent_alive():
        time.sleep(1)
    try:
        os.remove(URL_FILE)
    except OSError:
        pass
    server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
