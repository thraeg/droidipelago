"""Gets the optional parts of Droidipelago (an emulator, a PC game) that a game needs and this handheld does not have.

usage: fetch_part.py <unpacked runtime> <Droidipelago/runtime folder> <part> [part ...]

The smaller downloads leave some or all of the optional parts out (docs/DEVELOPMENT.md, "Optional parts"). Each is a layer
archive that the folder's layers.txt names with its full sha256. It is read out of Droidipelago.zip on the page of
the release this folder is from (release.txt), in pieces: the archives are stored in that zip as they are, so only
the part itself is downloaded. It goes into Droidipelago/runtime as <archive>.part, which a download that stopped
carries on from (the companion app uses the same name), gets its real name once its sha256 is right, and is then
unpacked into the runtime and recorded in .layers the way Droidipelago.sh does it.

On screen: what is being downloaded, how far it is, and a Cancel button (msgbox.py --progress).
Exit code 0: the parts are there. 3: the player cancelled. 1: something went wrong; standard output then has the
message for the player. Details go to standard error. Standard library only. Nothing about the player, the game or
the handheld is sent.
AP_PARTS_URL=<address of a Droidipelago.zip> replaces the release page (tests); AP_SELFTEST as in launch.sh.
"""
import hashlib
import http.client
import io
import os
import shutil
import socket
import struct
import subprocess
import sys
import tarfile
import threading
import time
import urllib.error
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import aputil  # noqa: E402

REPO = os.environ.get("UPDATE_REPO", "thraeg/droidipelago")
UA = {"User-Agent": "Droidipelago"}
MB = 1 << 20
TRIES = 6                  # in a row without a single byte arriving
BY_HAND = ("Without the internet here: download Droidipelago.zip on another device and unzip it over your Droidipelago "
           "folder (your ROMs, patch files and settings stay).")


class Problem(Exception):
    """Ends the download; its text is for the player."""


def log(text):
    print(f"parts: {text}", file=sys.stderr, flush=True)


# ---- the list of parts

def read_parts(manifest):
    """{name: (id, archive, bytes, sha256)} of the optional layers in a layers.txt."""
    out = {}
    with open(manifest, encoding="utf-8") as f:
        for line in f:
            p = line.split()
            if len(p) == 6 and not line.startswith("#"):
                out[p[0]] = (p[1], p[2], int(p[3]), p[5])
    return out


def read_titles(path):
    """{part: (name, what it is for)} from parts.txt ("part <name> <title> | <for>")."""
    out = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                p = line.split(None, 2)
                if len(p) == 3 and p[0] == "part":
                    title, _, what = p[2].partition("|")
                    out[p[1]] = (title.strip(), what.strip())
    except OSError:
        pass
    return out


# ---- reading one archive out of the zip on the release page

def get(url, first, last):
    """Opens bytes first..last of the address."""
    req = urllib.request.Request(url, headers={**UA, "Range": f"bytes={first}-{last}"})
    r = urllib.request.urlopen(req, timeout=30, context=CONTEXT if url.startswith("https:") else None)
    if r.status != 206:
        r.close()
        raise Problem("The release page did not answer the way it should (no partial downloads). Try again later, or "
                      "download Droidipelago.zip and unzip it over your Droidipelago folder.")
    return r


class Remote(io.RawIOBase):
    """The zip as a file that can be read anywhere, for zipfile to read its index."""

    def __init__(self, url):
        self.url, self.pos = url, 0
        with get(url, 0, 0) as r:
            self.size = int(r.headers["Content-Range"].rsplit("/", 1)[1])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = (0, self.pos, self.size)[whence] + offset
        return self.pos

    def readinto(self, b):
        n = min(len(b), self.size - self.pos)
        if n <= 0:
            return 0
        with get(self.url, self.pos, self.pos + n - 1) as r:
            data = r.read()
        b[:len(data)] = data
        self.pos += len(data)
        return len(data)


def find_in_zip(url, archive, size):
    """Where the archive's bytes start in the zip."""
    z = zipfile.ZipFile(io.BufferedReader(Remote(url), 1 << 16))
    info = next((i for i in z.infolist() if i.filename == "Droidipelago/runtime/" + archive), None)
    if info is None or info.compress_type != zipfile.ZIP_STORED or info.file_size != size:
        raise Problem("This part is not in the release this Droidipelago is from. Update Droidipelago, then start "
                      "this again.")
    with get(url, info.header_offset, info.header_offset + 29) as r:
        head = r.read()
    if head[:4] != b"PK\x03\x04":
        raise OSError("no file header where the zip's index says")
    return info.header_offset + 30 + sum(struct.unpack("<HH", head[26:30]))


# ---- the work

class Work:
    def __init__(self, rt, src, names):
        self.rt, self.src = rt, src
        self.done, self.total, self.say = 0, 1, "Looking for it on the release page..."
        self.cancelled = False
        parts = read_parts(os.path.join(src, "layers.txt"))
        missing = [n for n in names if n not in parts]
        if missing:
            log(f"layers.txt has no optional part named {', '.join(missing)}")
            raise Problem("A part this game needs is not in this copy of Droidipelago. Download Droidipelago.zip from "
                          "the releases page and unzip it over your Droidipelago folder (your ROMs, patch files and "
                          "settings stay), then start this again.")
        self.parts = [(n, *parts[n]) for n in names]
        self.total = sum(p[3] for p in self.parts)

    def check_space(self):
        left = sum(size - have_bytes(os.path.join(self.src, f)) for _, _, f, size, _ in self.parts)
        # Unpacked, a part takes about three times its archive. Internal storage is checked for both: the
        # Droidipelago folder is often on it too, and from in here the two look like different disks.
        for path, need in ((self.src, left + 20 * MB), (self.rt, left + 3 * self.total + 50 * MB)):
            try:
                s = os.statvfs(path)
            except OSError as exc:
                log(f"free space not known: {exc}")
                continue
            free = s.f_bavail * s.f_frsize
            log(f"free: {free // MB} MB, needed: {need // MB} MB")
            if 0 < free < need:
                raise Problem(f"There is not enough free storage space for it: about {need // MB} MB is needed, and "
                              f"{free // MB} MB is free. Delete files or apps you no longer need, then start this again.")

    def url(self):
        if os.environ.get("AP_PARTS_URL"):
            return os.environ["AP_PARTS_URL"]
        try:
            with open(os.path.join(self.src, "release.txt"), encoding="utf-8") as f:
                tag = f.readline().strip()
        except OSError:
            tag = ""
        if not tag:
            raise Problem("This copy of Droidipelago is a test build that is not on the releases page, so the part "
                          "cannot be downloaded. Unzip the full Droidipelago.zip of the same build over your Droidipelago "
                          "folder, then start this again.")
        return f"https://github.com/{REPO}/releases/download/{tag}/Droidipelago.zip"

    def run(self):
        self.check_space()
        url = None
        before = 0
        for name, lid, archive, size, sha in self.parts:
            path = os.path.join(self.src, archive)
            self.done = before
            if not (os.path.isfile(path) and os.path.getsize(path) == size and sha_of(path) == sha):
                url = url or self.url()
                self.download(url, archive, size, sha, before)
            self.done = before = before + size
            self.say = "Unpacking..."
            t = time.time()
            unpack(self.rt, name, lid, path)
            log(f"unpacked {name} {lid} in {time.time() - t:.0f} s")

    def download(self, url, archive, size, sha, before):
        path = os.path.join(self.src, archive)
        part = path + ".part"
        digest, have = hashlib.sha256(), have_bytes(path)
        if have > size:
            os.remove(part)
            have = 0
        if have:
            log(f"{archive}: carrying on from {have} of {size} bytes")
            with open(part, "rb") as f:
                for block in iter(lambda: f.read(MB), b""):
                    digest.update(block)
        start, failed, t = None, 0, time.time()
        while have < size:
            self.done, self.say = before + have, ""
            got = 0
            try:
                if start is None:
                    start = find_in_zip(url, archive, size)
                with get(url, start + have, start + size - 1) as r, open(part, "ab") as f:
                    while have < size:
                        block = r.read(min(1 << 16, size - have))
                        if not block:
                            raise OSError("the connection ended early")
                        f.write(block)
                        digest.update(block)
                        have += len(block)
                        got += len(block)
                        self.done = before + have
            except urllib.error.HTTPError as exc:
                log(f"{archive}: {exc}")
                if exc.code == 404:
                    raise Problem("The release this Droidipelago is from is no longer on the releases page. Update "
                                  "Droidipelago, then start this again.") from exc
                failed += 1
            except (OSError, http.client.HTTPException, zipfile.BadZipFile) as exc:
                log(f"{archive}: {type(exc).__name__}: {exc}")
                if isinstance(exc, OSError) and exc.errno == 28:       # no space left
                    raise Problem("The handheld's storage is full. Delete files or apps you no longer need, then start "
                                  "this again: it carries on from here.") from exc
                failed += 1
            if have >= size:
                break
            # What was buffered but not written is not counted twice: the file says how far it is.
            if have_bytes(path) != have:
                have, digest = have_bytes(path), hashlib.sha256()
                with open(part, "rb") as f:
                    for block in iter(lambda: f.read(MB), b""):
                        digest.update(block)
            if got:
                failed = 1
            if failed >= TRIES:
                raise Problem("It could not be downloaded: the handheld is not online, or the connection keeps stopping. "
                              "Turn on Wi-Fi and start this again"
                              + (": it carries on from where it was. " if have else ". ") + BY_HAND)
            self.say = "No connection. Trying again..."
            time.sleep(1 if os.environ.get("AP_SELFTEST") else 2 * failed)
        if digest.hexdigest() != sha:
            os.remove(part)
            log(f"{archive}: sha256 {digest.hexdigest()}, expected {sha}")
            raise Problem("What was downloaded is damaged, so it was not used. Start this again to download it once more.")
        os.replace(part, path)
        log(f"{archive}: downloaded, {size} bytes, {time.time() - t:.0f} s, checksum right")


def have_bytes(path):
    try:
        return os.path.getsize(path + ".part")
    except OSError:
        return 0


def sha_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(MB), b""):
            digest.update(block)
    return digest.hexdigest()


def unpack(rt, name, lid, archive):
    """The layer's archive into the runtime, recorded as Droidipelago.sh's unpack_layer records it."""
    layers, new = os.path.join(rt, ".layers"), os.path.join(rt, ".new-part")
    os.makedirs(layers, exist_ok=True)
    record = os.path.join(layers, name)
    remove(record)
    remove(new)
    os.makedirs(new)
    try:
        with tarfile.open(archive, "r:gz") as tar:
            tar.extractall(new, filter="tar")
    except (OSError, tarfile.TarError, EOFError) as exc:
        remove(new)
        log(f"{archive}: {type(exc).__name__}: {exc}")
        raise Problem("It could not be unpacked. The handheld may be out of storage space: delete files or apps you no "
                      "longer need, then start this again.") from exc
    roots = []
    for top in sorted(os.listdir(new)):
        roots += [f"runtime/{n}" for n in sorted(os.listdir(os.path.join(new, top)))] if top == "runtime" else [top]
    os.makedirs(os.path.join(rt, "runtime"), exist_ok=True)
    for r in roots:
        remove(os.path.join(rt, r))
        os.rename(os.path.join(new, r), os.path.join(rt, r))
    with open(record + ".roots", "w", encoding="utf-8") as f:
        f.write("".join(r + "\n" for r in roots))
    remove(new)
    with open(record, "w", encoding="utf-8") as f:
        f.write(lid + "\n")


def remove(path):
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path)
    elif os.path.lexists(path):
        os.remove(path)


# ---- the screen

class Screen:
    """msgbox.py --progress in a process of its own; without a display the download goes on unseen."""

    def __init__(self, title):
        cmd = [sys.executable, os.path.join(HERE, "msgbox.py"), "--progress", "--title", title]
        if os.environ.get("AP_PARTS_PNG"):
            cmd += ["--png", os.environ["AP_PARTS_PNG"]]
        self.p = subprocess.Popen(cmd + ["This is needed once."], stdin=subprocess.PIPE,
                                  stdout=sys.stderr, text=True)
        self.last = None

    def show(self, permille, text):
        line = f"{permille} {text}"
        if line != self.last and self.p.poll() is None:
            self.last = line
            try:
                self.p.stdin.write(line + "\n")
                self.p.stdin.flush()
            except OSError:
                pass

    def cancelled(self):
        return self.p.poll() == 3

    def close(self):
        try:
            self.p.stdin.close()
        except OSError:
            pass
        try:
            self.p.wait(10)
        except subprocess.TimeoutExpired:
            self.p.kill()


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    rt, src, names = argv[0], argv[1], argv[2:]
    titles = read_titles(os.path.join(src, "parts.txt"))
    shown = [n for n in names if n != "pcgames"] or names         # (the PC games' shared libraries: not named)
    what = " and ".join(titles.get(n, (n, ""))[0] for n in shown)
    uses = " and ".join(u for u in (titles.get(n, ("", ""))[1] for n in shown) if u)
    screen, outcome = None, {}
    try:
        work = Work(rt, src, names)
        log(f"{' '.join(names)}: {work.total} bytes")

        def worker():
            try:
                work.run()
            except Problem as exc:
                outcome["problem"] = str(exc)
            except Exception as exc:                              # noqa: BLE001 (anything else: say so, with the log)
                log(f"{type(exc).__name__}: {exc}")
                outcome["problem"] = ("Something went wrong while getting it. Start this again; if it happens again, see "
                                      "parts.log in the logs folder.")
        thread = threading.Thread(target=worker, daemon=True)
        screen = Screen(f"Getting {what}" + (f", for {uses}" if uses else ""))
        thread.start()
        while thread.is_alive():
            thread.join(0.4)
            if screen.cancelled():
                log(f"cancelled by the player at {work.done} of {work.total} bytes")
                sys.stderr.flush()
                os._exit(3)                                       # (the download thread may be waiting on the network)
            screen.show(1000 * work.done // max(work.total, 1),
                        f"{work.done // MB} of {max(1, round(work.total / MB))} MB. {work.say}".strip())
        size = f" ({max(1, round(work.total / MB))} MB)"
    except Problem as exc:
        outcome["problem"], size = str(exc), ""
    if screen:
        screen.close()
    if "problem" in outcome:
        print(f"This game needs a part that is not here yet: {what}{size}.\n\n{outcome['problem']}")
        return 1
    return 0


CONTEXT = aputil.ssl_context()
socket.setdefaulttimeout(30)
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
