"""Wake a sleeping Archipelago room by requesting its web page, as a player would in a browser.

archipelago.gg (and other sites running the same web host) pause a room's server after two hours without
activity and start it again when the room page is opened. A patch file downloaded from a room page is named
P<n>_<player>_<room id>.<ext>, so the page address can be worked out from the file name and the server's
host name; ROOM=<page address or room id> in Droidipelago/settings.conf overrides that.

Usage: wake_room.py <host:port> <patch file name> [ROOM setting]
Prints what it did, and as the last line the room's current "host:port" when the page shows one (the port
can change when a room is restarted), or an empty line.
"""
import re
import ssl
import sys
import urllib.request


def room_url(server: str, patch_name: str, setting: str) -> str:
    setting = setting.strip()
    if setting.startswith(("http://", "https://")):
        return setting
    host = server.rsplit(":", 1)[0].strip("[]")
    if host in ("", "localhost", "127.0.0.1", "::1"):
        return ""
    room = setting
    if not room:
        stem = re.sub(r"\.[A-Za-z0-9]+$", "", patch_name)
        stem = re.sub(r"[ _]?\(\d+\)$", "", stem)          # "name (1).apsm" from a second download
        found = re.search(r"^P\d+_.*_([A-Za-z0-9_-]{22})$", stem)
        room = found.group(1) if found else ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{22}", room):
        return ""
    return f"https://{host}/room/{room}"


def main() -> int:
    server, patch_name = sys.argv[1], sys.argv[2]
    setting = sys.argv[3] if len(sys.argv) > 3 else ""
    url = room_url(server, patch_name, setting)
    if not url:
        print("room page: not known (the patch file name carries no room id; set ROOM= in settings.conf)")
        print()
        return 1
    try:
        import certifi
        context = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        context = ssl.create_default_context()
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; room-wake)"})
    try:
        with urllib.request.urlopen(request, timeout=20, context=context) as reply:
            page = reply.read(400_000).decode("utf-8", "replace")
            status = reply.status
    except Exception as problem:
        print(f"room page: {url} could not be opened ({problem})")
        print()
        return 1
    found = re.search(r"/connect\s+([A-Za-z0-9.\-\[\]:]+:\d{2,5})", page)
    address = found.group(1) if found else ""
    print(f"room page: opened {url} (HTTP {status}){', room address ' + address if address else ''}")
    print(address)
    return 0


if __name__ == "__main__":
    sys.exit(main())
