#!/usr/bin/env python3
"""Wait for a RetroArch whose log cannot be read (RetroArch for Android, in another app), and say when its
game is up.

The launcher and the bridge normally wait for "NetCMD" in RetroArch's log before sending it anything, because
probing a RetroArch that is still loading has crashed it. RetroArch for Android keeps its log to itself, so
this waits on the command port instead, in a way that is safe in every state RetroArch can be in:

1. Nothing is sent until --confirm FILE exists (when given: the player has said the game is running).
2. Only VERSION is sent, every 2 seconds, until it has been answered without a miss for --settle seconds.
   VERSION answers a fixed string and touches neither the core nor the achievements code. RetroArch
   handles commands on its main thread between frames, so a datagram sent while a game loads simply waits
   in the socket. (The Android nightlies open the port as soon as the app starts, before any game.)
3. Then one small memory read every 3 seconds (the bridge's "ready" read for the system, or --probe), until
   it returns data. In RetroArch's menu with no game it answers "-1" and nothing else happens.
4. Ready: a line containing "NetCMD" is appended to --log FILE and every --ready FILE is created. With --once
   it exits 0 here. Otherwise it keeps sending VERSION every 5 seconds; when RetroArch's port closes (it
   quit) or it stays silent for 20 seconds, --log is emptied to one "waiting" line (shorter than before, which
   is how ap_status.py and ra_bridge.py --wait-log notice a restart), the --ready files are removed, and it
   starts again from 2.

So the bridge, ap_status.py, and clients that talk to RetroArch themselves can go on waiting for "NetCMD" in
--log (or for a --ready file) exactly as with the RetroArch the launcher starts itself. GET_STATUS is never
sent (it crashes RetroArch 1.22.2).

--state FILE always holds where it stands, for the launcher's message and the companion app: STATE=waiting
(nothing answers VERSION), answering (VERSION answers but no game does: RetroArch's menu, a game still
loading, or a game that failed to load, such as a missing core) or running; SINCE= the time it got there
(seconds since 1970) and VERSION= RetroArch's version when known.

usage: ra_wait.py [--ra-port 55355] [--settle 6] [--system N64 [--core C] | --probe mem:0x80000000:4]
                  [--confirm FILE] [--log FILE] [--ready FILE ...] [--state FILE] [--stop FILE] [--once]
                  [--timeout SECONDS]

Unofficial; not affiliated with or endorsed by Archipelago, RetroArch or DroidDeck.
"""
from __future__ import annotations

import argparse
import os
import socket
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

POLL = 2.0          # seconds between VERSION commands while waiting
PROBE_EVERY = 3.0   # seconds between memory reads while RetroArch is up but no game answers yet
WATCH = 5.0         # seconds between VERSION commands once the game is up
GONE = 20.0         # seconds of silence after which RetroArch counts as gone
REPLY = 1.0         # seconds to wait for one reply

READ = {"mem": "READ_CORE_MEMORY", "ram": "READ_CORE_RAM"}


def stamp():
    return time.strftime("%H:%M:%S")


class Port:
    """RetroArch's UDP command port, through a connected socket: when RetroArch is not running, the
    "port unreachable" answer comes back at once as ConnectionError instead of a silent timeout."""

    def __init__(self, port: int):
        self.addr = ("127.0.0.1", port)
        self.sock = None
        self.reopen()

    def reopen(self):
        if self.sock is not None:
            self.sock.close()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.connect(self.addr)

    def ask(self, cmd: str, key: str | None) -> str | None:
        """Send one command, return its reply (None: no reply in time). Raises ConnectionError when
        nothing listens on the port. Replies that do not start with key (late answers to earlier commands)
        are skipped; for VERSION (key None) the reply starts with a digit."""
        while True:                                   # drop anything left over
            self.sock.setblocking(False)
            try:
                self.sock.recv(65535)
            except (BlockingIOError, InterruptedError):
                break
            except ConnectionError:
                break
            finally:
                self.sock.setblocking(True)
        self.sock.send(cmd.encode("latin-1"))
        end = time.monotonic() + REPLY
        while True:
            left = end - time.monotonic()
            if left <= 0:
                return None
            self.sock.settimeout(left)
            try:
                r = self.sock.recv(65535).decode("latin-1")
            except socket.timeout:
                return None
            if (r.startswith(key) if key else r[:1].isdigit()):
                return r.strip()

    def version(self) -> str | None:
        try:
            return self.ask("VERSION", None)
        except ConnectionError:
            return None

    def readable(self, space: str, addr: int, n: int) -> tuple[bool, str]:
        cmd = f"{READ[space]} {addr:x} {n}"
        try:
            r = self.ask(cmd, " ".join(cmd.split(" ", 2)[:2]) + " ")
        except ConnectionError:
            return False, "port closed"
        if r is None:
            return False, "no reply"
        tok = r.split()
        if len(tok) >= 3 and tok[2] == "-1":
            return False, " ".join(tok[3:]) or "-1"
        return len(tok) >= 3, r[:60]


def parse_probe(s: str) -> tuple[str, int, int]:
    space, addr, n = s.split(":")
    if space not in READ:
        raise argparse.ArgumentTypeError("space must be mem or ram")
    return space, int(addr, 0), int(n, 0)


class Waiter:
    def __init__(self, a):
        self.a = a
        self.port = Port(a.ra_port)

    def say(self, *msg):
        print(stamp(), "[ra_wait]", *msg, file=sys.stderr, flush=True)

    def stopped(self) -> bool:
        return bool(self.a.stop) and os.path.exists(self.a.stop)

    def nap(self, seconds: float) -> bool:
        """Sleep, in short steps so --stop is seen; False when told to stop."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self.stopped():
                return False
            time.sleep(min(0.5, max(0.0, end - time.monotonic())))
        return not self.stopped()

    def write_log(self, line: str, truncate: bool = False):
        if not self.a.log:
            return
        try:
            with open(self.a.log, "w" if truncate else "a") as f:
                f.write(f"{stamp()} {line}\n")
        except OSError as e:
            self.say(f"cannot write {self.a.log}: {e}")

    def set_state(self, state: str, version: str | None = None):
        """--state FILE: written (whole, then renamed) only when the state changes."""
        if not self.a.state or (state, version) == getattr(self, "_state", None):
            return
        self._state = (state, version)
        tmp = self.a.state + ".tmp"
        try:
            with open(tmp, "w") as f:
                f.write(f"STATE={state}\nSINCE={int(time.time())}\nVERSION={version or ''}\n")
            os.replace(tmp, self.a.state)
        except OSError as e:
            self.say(f"cannot write {self.a.state}: {e}")

    def set_ready(self, on: bool):
        for p in self.a.ready or []:
            try:
                if on:
                    open(p, "a").close()
                elif os.path.exists(p):
                    os.remove(p)
            except OSError as e:
                self.say(f"cannot {'create' if on else 'remove'} {p}: {e}")

    def wait_up(self, started: float) -> str | None:
        """Steps 1-3. Returns RetroArch's version once a game answers, None when told to stop or timed out."""
        a = self.a
        if a.confirm and not os.path.exists(a.confirm):
            self.say(f"waiting for {a.confirm} (the player says the game is running)")
            while not os.path.exists(a.confirm):
                if not self.nap(1) or self.timed_out(started):
                    return None
        said_up = said_menu = False
        steady_since = None
        while True:
            if self.timed_out(started):
                return None
            v = self.port.version()
            now = time.monotonic()
            if not v:
                if said_up:
                    self.say("RetroArch stopped answering; waiting again")
                    self.set_state("waiting")
                said_up = said_menu = False
                steady_since = None
                if not self.nap(POLL):
                    return None
                continue
            if not said_up:
                self.say(f"RetroArch {v} answers on UDP {a.ra_port}; waiting {a.settle:.0f}s before reading memory")
                self.write_log(f"RetroArch {v} answers VERSION on UDP {a.ra_port}")
                self.set_state("answering", v)
                said_up = True
            steady_since = steady_since or now
            if now - steady_since < a.settle:
                if not self.nap(POLL):
                    return None
                continue
            if self.probe is None:
                return v
            ok, why = self.port.readable(*self.probe)
            if ok:
                return v
            if why in ("port closed", "no reply"):
                steady_since = None                   # start the settle time again
                continue
            if not said_menu:
                self.say(f"RetroArch is up but no game answers yet ({why}): menu, or still loading")
                self.write_log("RetroArch is up; no game answers memory reads yet")
                said_menu = True
            if not self.nap(PROBE_EVERY):
                return None

    def timed_out(self, started: float) -> bool:
        return bool(self.a.timeout) and time.monotonic() - started > self.a.timeout

    def run(self) -> int:
        a = self.a
        self.probe = a.probe
        if self.probe is None and a.system:
            import systems
            self.probe = systems.ready_probe(a.system, a.core)
        started = time.monotonic()
        self.set_ready(False)
        self.set_state("waiting")
        self.write_log(f"waiting for RetroArch on UDP {a.ra_port} (no log: RetroArch runs in another app)", truncate=True)
        while True:
            v = self.wait_up(started)
            if v is None:
                if self.timed_out(started):
                    self.say(f"no game answered within {a.timeout:.0f}s")
                    return 3
                return 0
            what = f"{READ[self.probe[0]]} {self.probe[1]:x}" if self.probe else "VERSION"
            self.say(f"RetroArch {v}: the game is up ({what} answers)")
            self.write_log(f"[NetCMD] RetroArch {v} is running a game ({what} answers) on UDP {a.ra_port}")
            self.set_ready(True)
            self.set_state("running", v)
            if a.once:
                return 0
            silent_since = None
            while True:
                if not self.nap(WATCH):
                    return 0
                try:
                    r = self.port.ask("VERSION", None)
                except ConnectionError:
                    why = "its command port closed (RetroArch quit)"
                    break
                if r:
                    silent_since = None
                    continue
                silent_since = silent_since or time.monotonic()
                if time.monotonic() - silent_since >= GONE:
                    why = f"no answer for {GONE:.0f}s"
                    break
            self.say(f"RetroArch is gone: {why}")
            self.set_ready(False)
            self.set_state("waiting")
            self.write_log(f"waiting for RetroArch again ({why})", truncate=True)
            self.port.reopen()
            started = time.monotonic()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ra-port", type=int, default=55355)
    ap.add_argument("--settle", type=float, default=6.0,
                    help="seconds VERSION must keep answering before memory is read (default 6)")
    ap.add_argument("--system", help="read the bridge's 'ready' address for this BizHawk system id (systems.py)")
    ap.add_argument("--core", help="core name, for per-core 'ready' addresses")
    ap.add_argument("--probe", type=parse_probe, help="space:address:length to read instead, e.g. mem:0x7e0000:2")
    ap.add_argument("--confirm", help="send nothing until this file exists")
    ap.add_argument("--log", help="append status lines here; a 'NetCMD' line once the game is up")
    ap.add_argument("--ready", action="append", help="create this file once the game is up (repeatable)")
    ap.add_argument("--state", help="keep STATE=waiting|answering|running, SINCE= and VERSION= in this file")
    ap.add_argument("--stop", help="exit when this file appears")
    ap.add_argument("--once", action="store_true", help="exit 0 as soon as the game is up")
    ap.add_argument("--timeout", type=float, default=0, help="give up (exit 3) after this many seconds; 0: never")
    a = ap.parse_args()
    if a.core:
        a.core = os.path.basename(a.core).removesuffix(".so").removesuffix("_android").removesuffix("_libretro")
        a.core = {"mupen64plus_next_gles3": "mupen64plus_next", "mupen64plus_next_gles2": "mupen64plus_next"}.get(a.core, a.core)
    if a.system:
        import systems
        if a.system not in systems.SYSTEMS:
            ap.error(f"unknown --system (known: {', '.join(systems.SYSTEMS)})")
    try:
        sys.exit(Waiter(a).run())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
