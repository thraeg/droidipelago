"""Room connection status for the player, who on a handheld has no client window to look at.

usage: ap_status.py <logs dir> [--retroarch]

Follows the Archipelago client's log (client.log, which also holds the launcher's own "==" notes) and keeps
<logs dir>/status.txt to one line, for example "connected to the room (archipelago.gg:12345)" or
"NOT connected to the room for 3 min, retrying (archipelago.gg:12345)". BizHawk's in-game menu (apmenu.lua)
shows that line. For a minute after a reconnect it also says how many checks went through.

With --retroarch it also puts the line on the game screen as a RetroArch notification: once the game is up,
whenever the connection changes, after the handheld wakes from sleep, and every 30 seconds while the room is
not connected. After a reconnect it also says how many checks went through. (Checks made while disconnected
are not counted beforehand: game clients stop reading the game while the room is away. The game keeps them,
and the client sends them all as soon as it is connected again.)

Also with --retroarch, unless NOTIFY_ITEMS=0 (settings.conf): a notification for every item this player
sends to someone, finds for themself, or gets from someone, taken from the room's own announcements, so it
works the same for every game. Items that arrive in a burst are shown as one notification with counts.
Items sent to this player while the client was disconnected arrive without an announcement and are not shown.

With --retroarch, a "Droidipelago ... is available" line from the launcher's optional update check
(UPDATE_CHECK=1, check_update.py) is shown once as well, after the first connection status.

Only RetroArch's SHOW_MSG command is ever sent. Asking RetroArch for its state with GET_STATUS crashed it on
the handheld, and nothing is sent while it is still loading the game. A notification lasts a few seconds;
sending the same one again before it ends stacks a second copy, so it is not kept on screen permanently.
"""
import os
import re
import socket
import sys
import time

LOGS = sys.argv[1]
RETROARCH = "--retroarch" in sys.argv
LOG = os.path.join(LOGS, "client.log")
RA_LOG = os.path.join(LOGS, "retroarch.log")
OUT = os.path.join(LOGS, "status.txt")
STOP = os.path.join(LOGS, ".stop")
RA_ADDR = ("127.0.0.1", int(os.environ.get("RA_CMD_PORT", "55355")))
RA_SETTLE = 15              # seconds after RetroArch opens its command port before the first message
REPEAT = 30                 # seconds between reminders while not connected
CHECKS_WINDOW = 20          # seconds after a reconnect in which "New Check" lines are counted

NOTIFY_ITEMS = os.environ.get("NOTIFY_ITEMS", "1") != "0"
BATCH_QUIET = 2             # item notes are gathered until none has come for this long (seconds)...
BATCH_MAX = 4               # ...or this long has gone by since the first, then shown together

ANSI = re.compile(r"\x1b\[[\d;]*m")
# The room announces every item that changes hands, the same way for every game:
#   "<finder> sent <item> to <receiver> (<location>)"     "<finder> found their <item> (<location>)"
SENT = re.compile(r"^(.+?) sent (.+) to (.+?) \((.+)\)$")
FOUND = re.compile(r"^(.+?) found their (.+) \((.+)\)$")
JOINED = re.compile(r"^(.+?) \(Team #\d+\) playing .+ has joined")
ADDRESS = re.compile(r"Connecting to Archipelago server at wss?://([^/\s]+)")
NEW_ADDRESS = re.compile(r"^== the room's address is now (\S+)")
UPDATE = re.compile(r"^== (Droidipelago \S+ is available)")
DOWN = ("Lost connection to the multiworld server", "Connection refused by the server",
        "no active multiworld server connection", "Failed to connect to the multiworld server")

start = time.time()
state = "starting"          # starting / connecting / connected / down
address = os.environ.get("AP_SERVER", "")
ever_connected = False
lost_at = start             # when the room connection was last lost (or the start, before the first one)
back_at = None              # when it came back after having been lost, for the "checks sent" note
back_checks = 0
woke_at = None              # when the launcher noted that the handheld had been asleep
slot = os.environ.get("AP_SLOT", "")
slot_next = not slot        # the first "playing ... has joined" after a connection is this player's own
items = []                  # item notes not shown yet
items_first = items_last = 0.0


def minutes(seconds):
    m = int(seconds // 60)
    return f"{m} min" if m >= 1 else "under a minute"


def status_line(now):
    where = f" ({address})" if address else ""
    if state == "connected":
        line = "connected to the room" + where
        if back_at is not None and CHECKS_WINDOW <= now - back_at < CHECKS_WINDOW + 60 and back_checks:
            line += f", {back_checks} check{'s' if back_checks != 1 else ''} sent after reconnecting"
        return line
    if not ever_connected:
        if state == "starting":
            return "waiting for the Archipelago client" + where
        # A first attempt that fails is normal (a paused room, or one that moved to another port, is woken
        # and asked again by the launcher), so for the first two minutes it is only "connecting".
        if state == "connecting" or now - start < 120:
            return "connecting to the room" + where
    # Whole minutes only, so the line (and the file) changes at most once a minute.
    return f"NOT connected to the room for {minutes(now - lost_at)}, retrying" + where


def write_file(line):
    try:
        with open(OUT + ".tmp", "w") as f:
            f.write(line + "\n")
        os.replace(OUT + ".tmp", OUT)
    except OSError:
        pass


def on_screen(line):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.sendto(("SHOW_MSG Archipelago: " + line).encode(), RA_ADDR)
        s.close()
    except OSError:
        pass


def item_note(line):
    """(short note, location) for an item that this player sent or received, or None."""
    if not slot:
        return None
    m = FOUND.match(line)
    if m and m.group(1) == slot:
        return f"found {m.group(2)}", m.group(3)
    m = SENT.match(line)
    if m:
        finder, item, receiver, where = m.groups()
        if finder == slot and receiver != slot:
            return f"sent {item} to {receiver}", where
        if receiver == slot and finder != slot:
            return f"got {item} from {finder}", where
    return None


def items_message():
    notes = [n for n, _ in items]
    sent = sum(1 for n in notes if not n.startswith("got "))
    got = len(notes) - sent
    if len(items) == 1:
        return "%s (%s)" % items[0]             # the check's name, as the client shows it
    if len(items) == 2:
        return "; ".join(notes)
    parts = []
    if sent:
        parts.append(f"{sent} check{'s' if sent != 1 else ''} sent")
    if got:
        parts.append(f"{got} item{'s' if got != 1 else ''} received")
    return ", ".join(parts) + " (latest: " + notes[-1] + ")"


def read(raw, now):
    global state, address, ever_connected, lost_at, back_at, back_checks, woke_at, slot, slot_next
    global items_first, items_last, update_note
    line = ANSI.sub("", raw.decode("utf-8", "replace")).rstrip()
    if not line or line[0].isspace() or line.startswith("Traceback") or line.startswith("["):
        return
    m = JOINED.match(line)
    if m and slot_next:
        slot, slot_next = m.group(1), False
    if NOTIFY_ITEMS:
        note = item_note(line)
        if note:
            if not items:
                items_first = now
            items.append(note)
            items_last = now
            return
    m = UPDATE.match(line)
    if m:
        update_note = m.group(1) + " (see its release page)"
        return
    m = ADDRESS.search(line)
    if m:
        address = m.group(1)
        if state != "connected":
            state = "connecting"
        return
    m = NEW_ADDRESS.search(line)
    if m:
        address = m.group(1)
    elif line == "Connected" or " has joined. Client(" in line:
        if line == "Connected" and not os.environ.get("AP_SLOT"):
            slot_next = True
        if state != "connected" and ever_connected:
            back_at, back_checks = now, 0
        state, ever_connected = "connected", True
    elif any(d in line for d in DOWN):
        if state == "connected":
            lost_at = now
        state = "down"
    elif line.startswith("New Check: "):
        if back_at is not None and now - back_at < CHECKS_WINDOW:
            back_checks += 1
    elif line.startswith("== the handheld was asleep"):
        woke_at = now
        # The room has certainly dropped the client while everything was stopped; the client may not have
        # noticed yet. Until it shows a fresh connection, count the time from when the sleep began.
        m = re.search(r"about (\d+) min (\d+) s", line)
        if state == "connected" and m:
            lost_at = now - int(m.group(1)) * 60 - int(m.group(2))


pos = 0
written = None
update_note = None          # from the optional update check, shown once
ra_seen = None              # when RetroArch was seen ready (its log names the command port)
ra_log_size = 0             # its log starts again from nothing when the launcher restarts RetroArch
ra_shown, ra_shown_at = None, 0.0
while not os.path.exists(STOP):
    now = time.time()
    try:
        if os.path.getsize(LOG) < pos:
            pos = 0                         # the log was started again
        with open(LOG, "rb") as f:
            f.seek(pos)
            chunk = f.read()
        cut = chunk.rfind(b"\n") + 1        # an unfinished last line waits for the next round
        pos += cut
        for raw in chunk[:cut].splitlines():
            read(raw, now)
    except OSError:
        pass
    line = status_line(now)
    if line != written:
        write_file(line)
        print(time.strftime("%H:%M:%S"), line, flush=True)
        written = line

    if RETROARCH:
        try:
            size = os.path.getsize(RA_LOG)
        except OSError:
            size = 0
        if size < ra_log_size:
            ra_seen, ra_shown = None, None      # RetroArch restarted: wait for it to load the game again
        ra_log_size = size
        if ra_seen is None:
            try:
                with open(RA_LOG, "rb") as f:
                    if b"NetCMD" in f.read():
                        ra_seen = now
            except OSError:
                pass
        elif now - ra_seen >= RA_SETTLE:
            if woke_at is not None and now - woke_at >= 20:
                woke_at, ra_shown = None, None      # after waking: show it again once the client has settled
            # Changes are shown, except the minute count ticking up (the reminder carries it), and except
            # "connected" right after a reconnect, which waits until the checks it sends have been counted.
            connected = state == "connected"
            settling = connected and back_at is not None and now - back_at < CHECKS_WINDOW
            changed = ra_shown is None or (connected != ra_shown.startswith("connected")) or \
                (connected and "sent after" in line and line != ra_shown)
            due = not connected and now - ra_shown_at >= REPEAT
            if woke_at is None and not settling and (changed or due):
                on_screen(line)
                print(time.strftime("%H:%M:%S"), "shown in RetroArch", flush=True)
                ra_shown, ra_shown_at = line, now
            if update_note and ra_shown is not None and now - ra_shown_at >= 8:
                on_screen(update_note)
                print(time.strftime("%H:%M:%S"), "shown in RetroArch:", update_note, flush=True)
                update_note = False
            if items and (now - items_last >= BATCH_QUIET or now - items_first >= BATCH_MAX):
                msg = items_message()
                on_screen(msg)
                print(time.strftime("%H:%M:%S"), "shown in RetroArch:", msg, flush=True)
                items.clear()
    if len(items) > 50:
        del items[:-50]                         # nowhere to show them yet: keep only the latest
    time.sleep(1)
