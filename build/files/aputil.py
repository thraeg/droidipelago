"""Pieces the Python helpers share (ap_status, ap_panel, ap_tracker, wake_room, check_update, steam_mods).

Standard library only, and Python 3.8 or later: ap_status.py and ap_panel.py may run on the handheld's own ARM
Python (Droidipelago.sh, NATIVE_HELPERS), which has no certifi and may be old. A helper imports it after putting
its own folder first on sys.path, since the launcher and the tests run helpers with -I.
"""
import os
import re
import ssl

ANSI = re.compile(r"\x1b\[[\d;]*m")

# What the client's log says when it is not connected to the room (ap_status.py, ap_panel.py).
ROOM_DOWN = ("Lost connection to the multiworld server", "Connection refused by the server",
             "no active multiworld server connection", "Failed to connect to the multiworld server")


def strip_ansi(text: str) -> str:
    return ANSI.sub("", text)


def ssl_context() -> ssl.SSLContext:
    """The runtime's Python has no certificates of its own: use certifi's when it is there (the x86 Python has
    it), else the system's (the native Python)."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def keep_running(stop_file: str, parent: int = 0) -> bool:
    """False once the launcher has asked its helpers to stop (the .stop file) or, given its pid, has gone."""
    if os.path.exists(stop_file):
        return False
    if parent:
        try:
            os.kill(parent, 0)
        except ProcessLookupError:
            return False
        except OSError:
            pass                     # exists, owned by someone else
    return True


def split_server(server: str, default_port: int = 38281):
    """("host", port) from "host:port", "wss://host:port" or "[::1]:port"; the default port when none is given."""
    server = server.strip().split("://", 1)[-1].rstrip("/")
    host, sep, port = server.rpartition(":")
    if not sep or not port.isdigit() or host.count(":") and not host.startswith("["):
        return server.strip("[]"), default_port
    return host.strip("[]"), int(port)


class LogTail:
    """Reads a growing log a whole line at a time: each call to lines() gives the lines added since the last
    one. An unfinished last line waits for the next call; a log that got shorter was started again and is read
    from its beginning (restarted is then True until the next call)."""

    def __init__(self, path: str, pos: int = 0):
        self.path, self.pos, self.restarted = path, pos, False

    def lines(self) -> list:
        self.restarted = False
        try:
            size = os.path.getsize(self.path)
            if size < self.pos:
                self.pos, self.restarted = 0, True
            if size == self.pos:
                return []
            with open(self.path, "rb") as f:
                f.seek(self.pos)
                chunk = f.read(size - self.pos)
        except OSError:
            return []
        cut = chunk.rfind(b"\n") + 1
        self.pos += cut
        return chunk[:cut].decode("utf-8", "replace").splitlines()
