"""PopTracker for the running game, drawn into a screen nobody sees and shown on the companion page.

usage: ap_tracker.py <logs dir> <launcher pid> --server HOST:PORT [--slot NAME] [--password PW]
                     [--patch FILE] [--packs DIR ...]        (started by launch.sh; TRACKER=0 in settings.conf: off)

Many setup guides recommend PopTracker with a game's "pack" (a map and item tracker that follows the room by
itself). PopTracker is a desktop program and DroidDeck gives a game's session no way to put a window on the
bottom screen (docs/SECOND-SCREEN.md), so it runs in a virtual X server (Xvfb) of its own, and the companion
page (ap_panel.py) shows that screen as a picture and passes taps back as mouse clicks. See docs/TRACKERS.md.

The player supplies the pack, as with community .apworld files: a .zip (or an unzipped folder) in
Droidipelago/trackers (see choose_pack). With none for this game, a known pack for it (tracker_packs.json) is
downloaded into that folder. The variant with Archipelago auto-tracking is chosen when the pack has one. PopTracker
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
import shutil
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
# PopTracker's own menu bar, the top 32 pixels of its window (src/ui/defaulttrackerwindow.cpp): Load Pack (a
# chooser over the whole window that only knows packs installed in PopTracker's own folders, with no way back
# on a touch screen), state import and export (file dialogs nobody can answer here), pack settings, and the
# auto-trackers' on/off switches. None of it is for the player here: the page leaves it out of the picture,
# no tap reaches it, and the page shows the room connection itself (from PopTracker's log, below).
MENU_BAR = 32
AP_STATE = re.compile(r"^APClient: Server (connected|disconnected)")
RESIZED = re.compile(r"^Resizing\.\.\. \((\d+),(\d+)\)")


def log(msg):
    print(msg, flush=True)


# ---- choosing the pack --------------------------------------------------------------------------------------

def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def parse_manifest(raw: bytes):
    """A pack's manifest.json, read as leniently as PopTracker reads it (comments, trailing commas)."""
    try:
        return json.loads(raw.decode("utf-8-sig", "replace"))
    except ValueError:
        return jsonc(raw)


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


KNOWN = os.path.join(APP, "tracker_packs.json")
# Words pack authors add to a game's name ("Minish Cap Randomizer" for Archipelago's "The Minish Cap").
EXTRA_WORDS = re.compile(r"\b(the|randomi[sz]er|rando|archipelago|ap|auto|map|items?|tracker|pack|poptracker)\b")


def game_key(name: str) -> str:
    name = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", EXTRA_WORDS.sub(" ", name))


def known_packs(game: str) -> list:
    """Packs known to track this game from an Archipelago room (tracker_packs.json, from the official setup
    guides, the Archipelago wiki and PopTracker's own pack list), the guides' first."""
    try:
        with open(KNOWN, encoding="utf-8") as f:
            packs = json.load(f)["packs"]
    except (OSError, ValueError, KeyError):
        return []
    mine = [p for p in packs if p.get("game") == game]
    return sorted(mine, key=lambda p: ("guide" not in p.get("source", ""), "packlist" not in p.get("source", "")))


def list_packs(dirs) -> list:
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
    return packs


def choose_pack(dirs, game: str):
    """The pack for this game among those in the folders: one whose manifest names the game (allowing for
    words like "Randomizer" or "Tracker") or whose id is a known pack for it. Several: the newest file (as
    with patch files). TRACKER_PACK=<file name> in settings.conf picks one regardless. When the game is not
    known (a game file without a patch), the only pack there is. Returns ((path, manifest) or None, how many packs there are)."""
    packs = list_packs(dirs)
    g = game_key(game)
    uids = {k.get("uid") for k in known_packs(game) if k.get("uid")}
    def names_game(m):
        n = game_key(m.get("game_name", ""))
        return m.get("package_uid") in uids or (g and n and (n in g or g in n))
    named = [pm for pm in packs if names_game(pm[1])]
    want = (os.environ.get("TRACKER_PACK") or "").strip().lower()
    if want:
        pick = [pm for pm in packs if os.path.basename(pm[0]).lower() in (want, want + ".zip")]
        if pick:
            return pick[0], len(packs)
    if named:
        return max(named, key=lambda pm: os.path.getmtime(pm[0])), len(packs)
    if len(packs) == 1 and not g:                 # a game file names no game: the only pack there is
        return packs[0], 1
    return None, len(packs)


def download_mode() -> str:
    """TRACKER_DOWNLOAD in settings.conf: "0" never, "latest" each pack's newest release, else (the default)
    the release tracker_packs.json pins, checked against its sha256."""
    v = (os.environ.get("TRACKER_DOWNLOAD") or "1").strip().lower()
    return "never" if v in ("0", "no", "off") else "latest" if v == "latest" else "pinned"


def download_pack(entry: dict, dest: str, say, latest: bool = False) -> str:
    """Best effort: fetch a known pack from GitHub into the player's trackers folder. Normally the exact file
    tracker_packs.json pins (tools/pin-tracker-packs.py), which must match its sha256: a pack is code that
    PopTracker runs, so only a file someone has looked at is fetched. With latest, the repository's newest
    release instead (its zip, else its source zip). Either way it must be a pack with the listed package_uid.
    Returns the path or "" (and why, through say)."""
    import hashlib
    import urllib.request
    repo = entry.get("repo", "")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        return ""
    want_sha = None
    if not latest:
        url, tag, want_sha = entry.get("url", ""), entry.get("tag", ""), entry.get("sha256", "")
        if not (url and want_sha):
            say(f"{repo}: no checked version of this pack is known (TRACKER_DOWNLOAD=latest in settings.conf "
                "fetches its newest release)")
            return ""
        if not (url.startswith(f"https://github.com/{repo}/releases/download/") or
                url.startswith(f"https://codeload.github.com/{repo}/zip/")):
            say(f"{repo}: the listed download address is not this repository's")
            return ""
    head = {"User-Agent": "Droidipelago", "Accept": "application/vnd.github+json"}
    try:                                        # the bundled Python has no certificates of its own (as wake_room.py)
        import certifi
        import ssl
        context = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        context = None
    try:
        if latest:
            with urllib.request.urlopen(urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
                                                               headers=head), timeout=20, context=context) as r:
                rel = json.load(r)
            zips = [a for a in rel.get("assets", []) if a.get("name", "").lower().endswith(".zip")]
            pick = [a for a in zips if a.get("name") == entry.get("asset")] or zips
            url = pick[0]["browser_download_url"] if pick else rel.get("zipball_url")
            tag = rel.get("tag_name") or "latest"
            if not url:
                say(f"{repo}: its latest release has nothing to download")
                return ""
        tag = re.sub(r"[^\w.-]", "_", tag or "latest")
        name = f"{repo.replace('/', '_')}-{tag}.zip"
        part = os.path.join(dest, "." + name + ".part")
        size = 0
        digest = hashlib.sha256()
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Droidipelago"}),
                                    timeout=60, context=context) as r, open(part, "wb") as f:
            while True:
                chunk = r.read(1 << 16)
                if not chunk:
                    break
                size += len(chunk)
                if size > 600 << 20:
                    raise OSError("bigger than 600 MB")
                digest.update(chunk)
                f.write(chunk)
        if want_sha and digest.hexdigest() != want_sha.lower():
            os.remove(part)
            say(f"{repo}: the file at {url} is not the one that was checked (its sha256 differs); not used. "
                "TRACKER_DOWNLOAD=latest in settings.conf takes it anyway, if it is still this pack")
            return ""
        m = read_pack(part)
        if not (isinstance(m, dict) and m.get("package_uid")):
            os.remove(part)
            say(f"{repo}: the download is not a PopTracker pack")
            return ""
        # The pack must be the one the list names: a repository that now publishes something else is not used.
        if entry.get("uid") and str(m.get("package_uid")) != entry["uid"]:
            os.remove(part)
            say(f"{repo}: the download is the pack {m.get('package_uid')!r}, not {entry['uid']!r}; not used")
            return ""
        final = os.path.join(dest, name)
        os.replace(part, final)
        return final
    except Exception as e:                          # no network, GitHub's limit, a full disk ...
        say(f"{repo}: {e}")
        try:
            os.remove(part)
        except (OSError, UnboundLocalError):
            pass
        return ""


def choose_variant(manifest: dict) -> str:
    """TRACKER_VARIANT from settings.conf if the pack has it; else a variant with Archipelago auto-tracking,
    preferring one made for a tall screen (the bottom screen is taller than wide); else the pack's first."""
    variants = pack_variants(manifest)
    if not variants:
        return ""
    want = os.environ.get("TRACKER_VARIANT", "")
    if want in variants:
        return want
    ap = [k for k, v in variants.items() if "ap" in (v.get("flags") or [])] or list(variants)
    tall = [k for k in ap if "vertical" in (k + " " + str(variants[k].get("display_name", ""))).lower()]
    return (tall or ap)[0]


def pack_variants(manifest: dict) -> dict:
    """The pack's variants that can be used: each a table, with a name that is a plain folder name (it becomes
    part of a path when the views are installed)."""
    variants = (manifest or {}).get("variants") if isinstance(manifest, dict) else None
    if not isinstance(variants, dict):
        return {}
    return {k: v for k, v in variants.items()
            if isinstance(k, str) and k and isinstance(v, dict) and "/" not in k and "\\" not in k and not k.startswith(".")}


def has_tall_layout(path: str, variant: str, manifest: dict = None) -> bool:
    """Whether the pack lays itself out for a window taller than wide: a "vertical" variant, or a
    "tracker_vertical" layout (PopTracker uses that one when the window is taller than wide)."""
    label = str(pack_variants(manifest).get(variant, {}).get("display_name", ""))
    if "vertical" in (variant + " " + label).lower():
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


# ---- views: parts of the pack's tracker the page can switch to (docs/TRACKER-VIEWS.md) ---------------------------
# A pack's window is a tree of layouts, chosen by name: tracker_horizontal / tracker_vertical by the window's
# shape, else tracker_default. Most packs put an items block beside a set of map tabs. To show one part on
# its own, filling the window, PopTracker is given a layout file that names that part as the root, and loads
# it while running (Tracker:AddLayouts rebuilds the window; item and location state is not touched).
#
# How the file reaches PopTracker without changing the pack: PopTracker reads files from
# $HOME/PopTracker/user-override/<package_uid>/ in front of the pack's own. There go a copy of the pack's
# scripts/init.lua that also loads droidipelago/hook.lua, that hook (it reads droidipelago/view.txt a few times
# a second and runs the lines in it when they change), and one layout file per view. The page writes view.txt
# (ap_panel.py, /api/tracker/view). Which layout files the pack loaded, in order, comes from PopTracker's own
# log ('Loading layouts from "..."'): "All" loads the ones that define the window's root again.

ROOTS = ("tracker_default", "tracker_horizontal", "tracker_vertical")
OURS = "droidipelago"                         # our folder in the pack's user override
LOADING = re.compile(r'^Loading layouts from "([^"]+)"')
SMALL = 120                                   # window size asked for a view that is not a map
HOOK = r'''-- Droidipelago: the companion page chooses which part of the tracker fills the window.
-- droidipelago/view.txt (written by the page) holds lines "layouts <file>" and "tab <title>".
local seen, wait = nil, 0
ScriptHost:AddOnFrameHandler("droidipelago_view", function(elapsed)
    wait = wait - (elapsed or 0)
    if wait > 0 then return end
    wait = 0.2
    local f = io.open("droidipelago/view.txt")
    if not f then return end
    local text = f:read("*all")
    f:close()
    if text == seen then return end
    seen = text
    for line in text:gmatch("[^\n]+") do
        local kind, arg = line:match("^(%a+) (.+)$")
        if kind == "layouts" then
            Tracker:AddLayouts(arg)
        elseif kind == "tab" then
            Tracker:UiHint("ActivateTab", arg)
        end
    end
end)
'''


def jsonc(raw: bytes):
    """Pack JSON as PopTracker reads it: // and /* */ comments and trailing commas allowed. None if bad."""
    text = raw.decode("utf-8-sig", "replace")
    text = re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*|/\*.*?\*/', lambda m: m.group(1) or "", text, flags=re.S)
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    try:
        return json.loads(text)
    except ValueError:
        return None


class PackFiles:
    """A pack's files by the names PopTracker uses: inside the folder that holds manifest.json, the variant's
    copy first."""

    def __init__(self, path: str, variant: str):
        self.path, self.variant, self.zip, self.top = path, variant or "", None, ""
        if os.path.isdir(path):
            for d in [path] + [os.path.join(path, d) for d in sorted(os.listdir(path))]:
                if os.path.isfile(os.path.join(d, "manifest.json")):
                    self.top = d
                    break
        else:
            self.zip = zipfile.ZipFile(path)
            names = [n for n in self.zip.namelist() if n.endswith("manifest.json") and n.count("/") <= 1]
            self.top = sorted(names, key=len)[0][:-len("manifest.json")] if names else ""

    def _raw(self, name: str):
        try:
            if self.zip:
                return self.zip.read(self.top + name)
            with open(os.path.join(self.top, *name.split("/")), "rb") as f:
                return f.read()
        except (KeyError, OSError):
            return None

    def names(self) -> list:
        """Every file of the pack, by the names PopTracker uses (variant copies under their variant folder)."""
        if self.zip:
            return [n[len(self.top):] for n in self.zip.namelist() if n.startswith(self.top) and not n.endswith("/")]
        out = []
        for d, _, files in os.walk(self.top or self.path):
            out += [os.path.relpath(os.path.join(d, f), self.top or self.path).replace(os.sep, "/") for f in files]
        return out

    def read(self, name: str):
        """(bytes, the name it was found under) or (None, "")."""
        name = re.sub(r"^(\./|/)+", "", name.replace("\\", "/"))
        for cand in ([f"{self.variant}/{name}"] if self.variant else []) + [name]:
            data = self._raw(cand)
            if data is not None:
                return data, cand
        return None, ""


def install_views(home: str, manifest: dict, pf: PackFiles) -> str:
    """Write the pack's user override (see above). Returns its folder, or "" when the pack cannot have views."""
    uid = str(manifest.get("package_uid") or "")
    init, where = pf.read("scripts/init.lua")
    if not uid or "/" in uid or "\\" in uid or uid.startswith(".") or init is None:
        return ""
    over = os.path.join(home, "PopTracker", "user-override", uid)
    shutil.rmtree(os.path.join(home, "PopTracker", "user-override"), ignore_errors=True)   # only ever ours
    os.makedirs(os.path.join(over, OURS, "views"), exist_ok=True)
    target = os.path.join(over, *where.split("/"))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    # The pack's own init.lua runs first, unchanged; wrapped in a function so a "return" at its end stays legal.
    text = init.decode("utf-8-sig", "replace")
    with open(target, "w", encoding="utf-8", newline="\n") as f:
        f.write("(function(...)\n" + text + "\nend)(...)\n"
                f'ScriptHost:LoadScript("{OURS}/hook.lua")\n')
    with open(os.path.join(over, OURS, "hook.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write(HOOK)
    write_view(over, "")
    return over


def write_view(over: str, text: str):
    """view.txt, replaced in one step (PopTracker must never read half of it)."""
    p = os.path.join(over, OURS, "view.txt")
    with open(p + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(p + ".tmp", p)


def loaded_layouts(pf: PackFiles, files: list) -> tuple:
    """The named layouts PopTracker holds after loading these files in this order, and the files that defined
    a root name (in order, each once)."""
    named, roots = {}, []
    for name in files:
        data, _ = pf.read(name)
        j = jsonc(data) if data is not None else None
        if isinstance(j, dict) and isinstance(j.get("layouts"), dict):
            j = j["layouts"]                                   # legacy layout file
        elif isinstance(j, dict) and isinstance(j.get("type"), str) and "content" in j:
            j = {"tracker_broadcast": j}                       # legacy broadcast layout
        if not isinstance(j, dict):
            continue
        for k, v in j.items():
            if isinstance(v, dict):
                named[k] = v
                if k in ROOTS:
                    roots = [r for r in roots if r != name] + [name]
    return named, roots


def humanize(key: str) -> str:
    words = [w for w in re.split(r"[_\-\s]+", key or "") if w and w.lower() not in ("grid", "layout", "shared", "tracker", "main")]
    title = " ".join(words).strip().title() or "Part"
    return {"Item": "Items", "Event": "Events"}.get(title, title)


def _children(node: dict) -> list:
    c = node.get("content")
    return c if isinstance(c, list) else [c] if isinstance(c, dict) else []


def _has_map(node, named, depth=0) -> bool:
    if not isinstance(node, dict) or depth > 8:
        return False
    if node.get("type") == "map":
        return True
    if node.get("type") == "layout":
        return _has_map(named.get(node.get("key")), named, depth + 1)
    kids = [t.get("content") for t in node.get("tabs") or [] if isinstance(t, dict)] + _children(node)
    return any(_has_map(k, named, depth + 1) for k in kids)


STRUCTURE = ("container", "dock", "array", "tab")


def view_parts(node, named: dict, context: str = "", refs: tuple = (), depth: int = 0) -> list:
    """The parts of a layout tree worth showing on their own: [(title, layout node)]. Walks through plain
    containers and docks; stops at a titled group, a set of tabs, a map, an item grid or pinned locations."""
    if not isinstance(node, dict) or depth > 12:
        return []
    t = node.get("type")
    if t == "group":
        kids = _children(node)
        if not kids:
            return []
        child = kids[0] if len(kids) == 1 else {"type": "array", "orientation": "vertical", "content": kids}
        if node.get("header"):
            return [(str(node["header"]), child)]
        return view_parts(child, named, context, refs, depth + 1)
    if t == "tabbed":
        return [("Map" if _has_map(node, named) else context or "Tabs", node)]
    if t == "map":
        return [("Map", node)]
    if t == "itemgrid":
        return [(context or "Items", node)]
    if t == "recentpins":
        return [("Pinned", node)]
    if t == "layout":
        key = node.get("key")
        target = named.get(key)
        if not isinstance(target, dict) or key in refs:
            return []
        if target.get("type") in STRUCTURE + ("group",):
            inner = view_parts(target, named, humanize(key), refs + (key,), depth + 1)
            # One part inside: show it through the reference, so a pack that swaps that layout at runtime
            # (Emerald's map split) still shows its current one.
            # So is a layout made only of maps (Emerald splits its map into two at the player's choice).
            if len(inner) == 1:
                return [(inner[0][0], node)]
            if inner and all(title.startswith("Map") for title, _ in inner):
                return [("Map", node)]
            return inner
        title = "Map" if _has_map(target, named) else humanize(key)
        return [(title, node)]
    if t in STRUCTURE:
        return [p for c in _children(node) for p in view_parts(c, named, context, refs, depth + 1)]
    return []


def image_size(data: bytes):
    """(width, height) of a PNG or GIF, or None."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    if data[:6] in (b"GIF87a", b"GIF89a") and len(data) >= 10:
        return int.from_bytes(data[6:8], "little"), int.from_bytes(data[8:10], "little")
    return None


def map_sizes(pf: PackFiles) -> dict:
    """{map name: (width, height) of its picture}, from the map files the pack's scripts load."""
    files = []
    for n in pf.names():
        if n.endswith(".lua"):
            data = pf._raw(n) or b""
            files += re.findall(r'AddMaps\s*\(\s*["\']([^"\']+)["\']', data.decode("utf-8", "replace"))
    sizes = {}
    for name in dict.fromkeys(files):
        data, _ = pf.read(name)
        maps = jsonc(data) if data is not None else None
        for m in maps if isinstance(maps, list) else []:
            if isinstance(m, dict) and isinstance(m.get("img"), str) and m.get("name"):
                img, _ = pf.read(m["img"])
                size = image_size(img) if img else None
                if size and min(size) > 0:
                    sizes[str(m["name"])] = size
    return sizes


SUB_DEPTH = 4                                 # levels of tabs inside tabs that get views of their own
MAX_VIEWS = 200
TAB_BAR = 22                                  # height of PopTracker's row of tab buttons over a tabbed part


def _inner(node, named, depth=0):
    """The node a part really is: through layout references and single-child containers and groups."""
    while isinstance(node, dict) and depth < 12:
        t = node.get("type")
        if t == "layout" and isinstance(named.get(node.get("key")), dict):
            node = named[node["key"]]
        elif t in STRUCTURE + ("group",) and len(_children(node)) == 1:
            node = _children(node)[0]
        else:
            return node
        depth += 1
    return node


def _tab_sets(node, named, refs=(), depth=0) -> list:
    """The sets of tabs in a part, through references and plain containers (not inside another set of tabs)."""
    if not isinstance(node, dict) or depth > 12:
        return []
    t = node.get("type")
    if t == "tabbed":
        return [node]
    if t == "layout":
        key = node.get("key")
        return [] if key in refs else _tab_sets(named.get(key), named, refs + (key,), depth + 1)
    if t in STRUCTURE + ("group",):
        return [s for c in _children(node) for s in _tab_sets(c, named, refs, depth + 1)]
    return []


def view_size(node, named: dict, maps: dict, start: tuple) -> list:
    """The window size to ask for a part. One map (or tabs that start with one): the map's own shape, as big as
    fits in the starting window, so the map fills the window. Other maps: the starting size. Anything else: a
    small one (PopTracker then makes the window just big enough for that part)."""
    inner, extra = _inner(node, named), 0
    if isinstance(inner, dict) and inner.get("type") == "tabbed":
        tabs = [t for t in inner.get("tabs") or [] if isinstance(t, dict)]
        inner, extra = (_inner(tabs[0].get("content"), named) if tabs else None), TAB_BAR
    if isinstance(inner, dict) and inner.get("type") == "map" and len(inner.get("maps") or []) == 1:
        size = maps.get(str(inner["maps"][0]))
        if size:
            w, h = start[0], start[1] - extra
            if w * size[1] > h * size[0]:
                w = round(h * size[0] / size[1])
            else:
                h = round(w * size[1] / size[0])
            return [max(w, SMALL), max(h, SMALL) + extra]
    return list(start) if _has_map(node, named) else [SMALL, SMALL]


def make_views(over: str, pf: PackFiles, files: list, width: int, height: int, start: tuple) -> list:
    """Write a layout file per part of the window's current root and return the page's list of views:
    [{"id", "title", "lines", "size"}], "All" first; [] when the window has fewer than two parts. "size" is
    the window size to ask for (view_size). A part that is a set of tabs (PopTracker's "tabbed": the
    general way packs put named screens behind buttons, such as one map per region) also gets one view per
    tab, marked with "parent", and so on for tabs inside those tabs (SUB_DEPTH levels at most)."""
    named, root_files = loaded_layouts(pf, files)
    have = [r for r in ROOTS if r in named]
    if not have or not root_files:
        return []
    pref = "tracker_horizontal" if width > height else "tracker_vertical" if width < height else "tracker_default"
    root = pref if pref in named else next(r for r in ("tracker_default", "tracker_horizontal", "tracker_vertical") if r in named)
    parts, titles = [], {}
    for title, node in view_parts(named[root], named, refs=(root,)):
        n = titles[title.lower()] = titles.get(title.lower(), 0) + 1
        parts.append((title if n == 1 else f"{title} {n}", node))
    if len(parts) < 2:
        return []
    try:
        maps = map_sizes(pf)
    except (OSError, ValueError, zipfile.BadZipFile):
        maps = {}
    views = [{"id": "all", "title": "All", "lines": [f"layouts {f}" for f in root_files], "size": list(start)}]

    def add(vid, title, node, parent=""):
        rel = f"{OURS}/views/{vid}.json"
        # Only the root names the pack itself defines, so that "All" puts every one of them back.
        with open(os.path.join(over, *rel.split("/")), "w", encoding="utf-8", newline="\n") as f:
            json.dump({r: node for r in have}, f)
        v = {"id": vid, "title": title[:24], "lines": [f"layouts {rel}"], "size": view_size(node, named, maps, start)}
        if parent:
            v["parent"] = parent
        views.append(v)

    # Level by level, so that when a pack has more than MAX_VIEWS, it is the deepest ones that are left out.
    level = []
    for i, (title, node) in enumerate(parts, 1):
        add(f"v{i}", title, node)
        level.append((f"v{i}", node))
    for _ in range(SUB_DEPTH):
        below = []
        for vid, node in level:
            sets = _tab_sets(node, named)
            tabs = sets[0].get("tabs") if len(sets) == 1 else None
            tabs = [t for t in tabs or [] if isinstance(t, dict) and t.get("title") and isinstance(t.get("content"), dict)][:30]
            if len(tabs) < 2 or len(views) + len(tabs) > MAX_VIEWS:
                continue
            for j, tab in enumerate(tabs, 1):
                add(f"{vid}t{j}", str(tab["title"]), tab["content"], vid)
                below.append((f"{vid}t{j}", tab["content"]))
        level = below
    return views


def set_view(logs: str, view_id: str) -> str:
    """For the page: show the view with this id. Returns a problem, or ""."""
    t = info(logs)
    view = next((v for v in t.get("views") or [] if v.get("id") == view_id), None)
    if not view or not t.get("override"):
        return "That view is not available."
    # PopTracker only ever grows its window, when a new layout needs more room than the window has. So the
    # window gets the view's size first (small for a part that is not a map), and a frame later the view's
    # layout, which makes PopTracker grow the window to just what that part needs.
    switching = os.path.join(logs, "tracker.switching")    # resizes until view.txt says so are not All's
    open(switching, "w").close()
    try:
        return _switch(logs, t, view_id, view)
    finally:
        try:
            os.remove(switching)
        except OSError:
            pass


def _switch(logs, t, view_id, view) -> str:
    if view.get("size") and t.get("display"):
        problem = resize_window(t["display"], *view["size"])
        if not problem:
            time.sleep(0.7)                 # PopTracker draws three frames a second
    ptlog = os.path.join(logs, "poptracker.log")
    try:
        pos = os.path.getsize(ptlog)
    except OSError:
        pos = -1
    write_view(t["override"], f"view {view_id} {time.time():.0f}\n" + "".join(l + "\n" for l in view["lines"]))
    # Answer once PopTracker has loaded the view (its log says so, line by line) and had time to draw it, so
    # that the page can keep the in-between pictures hidden. At most 4 s.
    want = f'Loading layouts from "{view["lines"][-1].split(" ", 1)[1]}"'
    end = time.time() + 4
    while pos >= 0 and time.time() < end:
        try:
            with open(ptlog, "rb") as f:
                f.seek(pos)
                text = f.read()
            at = text.find(want.encode())
            if at >= 0:
                # PopTracker then rebuilds the window, and resizes it if the view needs another size: wait
                # for that (or 0.8 s), then a moment for it to draw.
                upto = time.time() + 0.8
                while time.time() < upto and b"Resizing..." not in text[at:]:
                    time.sleep(0.1)
                    with open(ptlog, "rb") as f:
                        f.seek(pos)
                        text = f.read()
                time.sleep(0.35)
                break
        except OSError:
            break
        time.sleep(0.1)
    return ""


def shown_view(over: str) -> str:
    """The view view.txt asks for ("all" when it is empty)."""
    try:
        with open(os.path.join(over, OURS, "view.txt"), encoding="utf-8") as f:
            first = f.readline().split()
        return first[1] if len(first) > 1 and first[0] == "view" else "all"
    except OSError:
        return "all"


def current_view(logs: str) -> str:
    return shown_view(info(logs).get("override", ""))


def patch_meta(patch: str) -> dict:
    try:
        return json.loads(zipfile.ZipFile(patch).read("archipelago.json"))
    except Exception:
        return {}


def room_game(server: str, slot: str, password: str = "", timeout: float = 15) -> str:
    """The game a slot plays, asked of the room itself: for a game file, which has no patch file to read it
    from. It connects the way PopTracker does, as a tracker (it sends nothing and takes no items), reads the
    slot's game from the room's answer and leaves. "" when the room cannot be reached or does not know the
    slot. A room with one game only needs no slot name."""
    if not server or server in ("local", "auto"):
        return ""
    try:
        from websockets.sync.client import connect
    except Exception as e:
        log(f"tracker: no websockets to ask the room for the game: {e}")
        return ""
    addr = re.sub(r"^\w+://", "", server.strip()).rstrip("/")
    tries = [server] if re.match(r"^wss?://", server) else [f"wss://{addr}", f"ws://{addr}"]
    for url in tries:
        try:
            ssl_ctx = None
            if url.startswith("wss://"):
                import ssl
                try:
                    import certifi
                    ssl_ctx = ssl.create_default_context(cafile=certifi.where())
                except Exception:
                    ssl_ctx = ssl.create_default_context()
            with connect(url, ssl=ssl_ctx, open_timeout=timeout, close_timeout=2, max_size=None) as ws:
                deadline = time.time() + timeout
                sent = False
                while time.time() < deadline:
                    for cmd in json.loads(ws.recv(timeout=max(deadline - time.time(), 0.1))):
                        kind = cmd.get("cmd")
                        if kind == "RoomInfo":
                            games = [g for g in cmd.get("games", []) if g != "Archipelago"]
                            if len(set(games)) == 1:
                                return games[0]
                            if not slot:
                                return ""
                            ws.send(json.dumps([{
                                "cmd": "Connect", "game": "", "name": slot, "password": password or None,
                                "uuid": "droidipelago-tracker-lookup", "items_handling": 0,
                                "tags": ["Tracker"], "slot_data": False,
                                "version": cmd.get("version") or {"major": 0, "minor": 6, "build": 0},
                            }]))
                            sent = True
                        elif kind == "Connected":
                            me = (cmd.get("slot_info") or {}).get(str(cmd.get("slot")), {})
                            return me.get("game", "")
                        elif kind == "ConnectionRefused":
                            log(f"tracker: the room refused the game lookup: {cmd.get('errors')}")
                            return ""
                if not sent:
                    return ""
        except Exception as e:
            log(f"tracker: asking {url} for the game: {type(e).__name__}: {e}")
    return ""


# ---- the page's side: the screen as a picture, and taps --------------------------------------------------------

def info(logs: str) -> dict:
    try:
        with open(os.path.join(logs, "tracker.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def frame(fb: str, width: int, height: int, have: str = "", top: int = 0):
    """(checksum, BMP bytes) of the top-left width x height of the X screen that Xvfb keeps in the XWD file fb
    (PopTracker's window sits there), without its first `top` rows (PopTracker's menu bar, MENU_BAR), or (checksum, None) when the checksum is still `have`. BMP because the
    pixels can go out as they are (32-bit BGRX, top-down), with no encoding work for Python under x86
    translation; the checksum runs over the screen's rows in place, so an unchanged picture costs little."""
    with open(fb, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        head = [int.from_bytes(data[i:i + 4], "big") for i in range(0, 100, 4)]
        size, sw, sh, bpp, stride, ncolors = head[0], head[4], head[5], head[11], head[12], head[19]
        if bpp != 32:
            raise ValueError(f"screen is {bpp}-bit")
        width, height = max(1, min(width, sw)), max(1, min(height, sh) - top)
        start, row = size + 12 * ncolors + top * stride, width * 4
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
    try:
        problem = _open(display)
        if problem:
            return problem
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


def _open(display) -> str:
    """Load Xlib and XTest and connect to this display, once. Returns a problem, or ""."""
    import ctypes
    import ctypes.util
    if not _x:
        x11 = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
        # The runtime's own XTest, else the system's. On a handheld the runtime's is x86, which the companion
        # page cannot load when it runs on the device's own ARM Python (docs/NATIVE-ARM-HELPERS.md).
        lib, xt = os.path.join(XVFB, "lib", "libXtst.so.6"), None
        if os.path.exists(lib):
            try:
                xt = ctypes.CDLL(lib)
            except OSError:
                pass
        xt = xt or ctypes.CDLL(ctypes.util.find_library("Xtst") or "libXtst.so.6")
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
    return ""


def resize_window(display: str, width: int, height: int) -> str:
    """Set the size of PopTracker's window (the biggest one on its screen; there is no window manager). Asked
    for less than its layout needs, PopTracker grows it back to exactly that, which is how a small view
    gets a window of its own size. Returns a problem, or ""."""
    try:
        with _xlock:
            problem = _open(display)
            return problem or _resize(display, width, height)
    except (OSError, AttributeError) as e:
        _x.clear()
        return f"cannot resize the tracker's window: {e}"


def window_size(display: str):
    """(width, height) of PopTracker's window, from the X server itself (tracker.json learns it from PopTracker's
    log, about a second later), or None."""
    with _xlock:
        try:
            if _open(display):
                return None
            best, size = _main_window()
            return size if best else None
        except OSError:
            _x.clear()
            return None


def _main_window():
    """PopTracker's window (the biggest one on its screen) and its (width, height); (0, None) if none."""
    import ctypes
    x11, d = _x["x11"], _x["dpy"]
    u, i, p = ctypes.c_ulong, ctypes.c_int, ctypes.c_void_p
    x11.XDefaultRootWindow.restype = u
    x11.XDefaultRootWindow.argtypes = [p]
    x11.XQueryTree.argtypes = [p, u, ctypes.POINTER(u), ctypes.POINTER(u), ctypes.POINTER(ctypes.POINTER(u)),
                               ctypes.POINTER(ctypes.c_uint)]
    x11.XGetGeometry.argtypes = [p, u, ctypes.POINTER(u)] + [ctypes.POINTER(i)] * 2 + [ctypes.POINTER(ctypes.c_uint)] * 4
    x11.XResizeWindow.argtypes = [p, u, ctypes.c_uint, ctypes.c_uint]
    x11.XFree.argtypes = [p]
    root, parent, kids, n = u(), u(), ctypes.POINTER(u)(), ctypes.c_uint()
    if not x11.XQueryTree(d, x11.XDefaultRootWindow(d), ctypes.byref(root), ctypes.byref(parent),
                          ctypes.byref(kids), ctypes.byref(n)):
        return 0, None
    best, area, size = 0, 0, None
    for k in range(n.value):
        r, gx, gy, gw, gh, bw, dp = u(), i(), i(), ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint()
        if x11.XGetGeometry(d, kids[k], ctypes.byref(r), ctypes.byref(gx), ctypes.byref(gy), ctypes.byref(gw),
                            ctypes.byref(gh), ctypes.byref(bw), ctypes.byref(dp)) and gw.value * gh.value > area:
            best, area, size = kids[k], gw.value * gh.value, (gw.value, gh.value)
    if n.value:
        x11.XFree(kids)
    return best, size


def _resize(display: str, width: int, height: int) -> str:
    x11, d = _x["x11"], _x["dpy"]
    best, _ = _main_window()
    if not best:
        return "PopTracker has no window yet"
    x11.XResizeWindow(d, best, max(1, int(width)), max(1, int(height)))
    x11.XFlush(d)
    return ""


# ---- running Xvfb and PopTracker ------------------------------------------------------------------------------

# (" started (attempt ": launch-pcgame.sh's line once a PC game is running.)
EMULATOR_UP = ("== BizHawk up after", "Attached to ra://", "Connected to BizHawk", " started (attempt ")


def wait_for_emulator(logs: str, alive, limit: float = 90, settle: float = 20):
    """Until the launcher's or the client's log says the emulator is up (at most `limit` seconds), then
    `settle` seconds more. When it was up already (the page starts the tracker when its tab is first opened,
    usually long after the game), no settling. TRACKER_DELAY=0 in the environment skips it all
    (tools/test-tracker.sh has no game)."""
    if os.environ.get("TRACKER_DELAY") == "0":
        return
    end, first = time.time() + limit, True
    while alive() and time.time() < end:
        text = ""
        for name in ("launcher.log", "client.log"):
            try:
                with open(os.path.join(logs, name), "rb") as f:
                    text += f.read().decode("utf-8", "replace")
            except OSError:
                pass
        if any(m in text for m in EMULATOR_UP):
            if first:
                return
            break
        first = False
        time.sleep(2)
    end = time.time() + settle
    while alive() and time.time() < end:
        time.sleep(1)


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

    base = {}                    # in every note: the game and slot (the page's room-tracker view needs the slot)

    def publish(**kw):
        tmp = out + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dict(base, **kw), f)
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
    if not game and server:
        # A game file has no patch file to read the game from: ask the room (it may still be waking up).
        publish(problem="Asking the room which game this is ...", busy=True)
        for attempt in range(6):
            game = room_game(server, slot, opt.get("--password", ""))
            if game or not alive():
                break
            time.sleep(10)
        log(f"tracker: the room says the game is {game!r}")
    dirs = opt["--packs"]
    base.update(game=game, slot=slot)
    found, count = choose_pack(dirs, game)
    # No pack for this game: fetch a known one (TRACKER_DOWNLOAD=0 in settings.conf: never). It goes into the
    # player's own trackers folder, as if they had downloaded it, and is used from then on.
    known = known_packs(game) if game else []
    mode = download_mode()
    if not found and known and mode != "never":
        dest = dirs[-1] if dirs else ""
        if dest and not os.path.isdir(dest):
            try:
                os.mkdir(dest)               # (plain mkdir: see AGENTS.md about shared storage)
            except OSError:
                pass
        for entry in known:
            publish(problem=f"Downloading the PopTracker pack for {game} from github.com/{entry['repo']} ...",
                    busy=True)
            log(f"tracker: downloading {entry['repo']} into {dest}")
            got = download_pack(entry, dest, lambda m: log(f"tracker: download failed: {m}"), latest=mode == "latest")
            if got:
                log(f"tracker: downloaded {os.path.basename(got)}")
                break
        found, count = choose_pack(dirs, game)
    if not found:
        why = (f"No PopTracker pack names {game or 'this game'}." if count else "No PopTracker pack was found.")
        hint = (f" One is known for this game (github.com/{known[0]['repo']}), but it could not be downloaded."
                if known and mode != "never" else "")
        publish(problem=why + hint + " To see a map tracker here, put the game's PopTracker pack (the .zip from "
                "the pack's download page) in the Droidipelago/trackers folder, then start the "
                "game again.")
        log(f"tracker: no pack for {game!r} in {dirs} ({count} pack(s) seen)")
        return 0
    path, manifest = found
    variant = choose_variant(manifest)
    name = manifest.get("name") or os.path.basename(path)
    log(f"tracker: game={game!r} pack={os.path.basename(path)} uid={manifest.get('package_uid')} variant={variant!r}"
        f" tall={has_tall_layout(path, variant, manifest)}")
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
    size = os.environ.get("TRACKER_SIZE") or (TALL if has_tall_layout(path, variant, manifest) else WIDE)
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
    # Views the page can switch to (above). Never in the way of the tracker itself.
    try:
        pf = PackFiles(path, variant)
        over = install_views(home, manifest, pf)
    except Exception as e:                     # noqa: BLE001 (a pack we cannot read: just no views)
        pf, over = None, ""
        log(f"tracker: no views ({e})")

    # Start PopTracker only once the game's emulator is up and has settled: twice on an AYN Thor, BizHawk
    # crashed under translation about 10 s after starting while PopTracker was loading a large pack next
    # to it. Not proven to be the cause, but waiting costs nothing.
    publish(problem="The tracker starts once the game is running...", busy=True)
    wait_for_emulator(logs, alive)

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
    # The launcher may already have found the room on a new port before we got here (it starts us with the
    # address it had, then wakes the room): take the newest note now, or PopTracker joins the old port.
    try:
        with open(client_log, "rb") as f:
            chunk = f.read()
        cpos = chunk.rfind(b"\n") + 1
        for line in chunk[:cpos].decode("utf-8", "replace").splitlines():
            m = MOVED.match(line.strip())
            if m and m.group(1) != server:
                server = m.group(1)
                log(f"tracker: the room moved to {server} before PopTracker started")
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
                # Without a dialog program PopTracker asks its questions on the console, where nobody can answer.
                # Every question gets "no" (the build already removes the one known to come up).
                answers = os.path.join(home, "answers.txt")
                with open(answers, "w") as f:
                    f.write("n\n" * 2000)
                if over:
                    write_view(over, "")        # every start shows the whole tracker (the window's size is set for it)
                try:
                    os.remove(os.path.join(logs, "tracker.switching"))
                except OSError:
                    pass
                # Into a file, C's stdio would hold PopTracker's output back in a buffer, and the lines read below
                # (window size, room connection) would arrive late or not at all: coreutils' stdbuf helper
                # makes it write line by line, the way `stdbuf -oL` does.
                penv = dict(env, DISPLAY=display)
                stdbuf = os.path.join(XVFB, "lib", "libstdbuf.so")
                if os.path.exists(stdbuf):
                    penv.update(LD_PRELOAD=stdbuf, _STDBUF_O="L")
                pt = subprocess.Popen(cmd, cwd=PT, env=penv, stdin=open(answers),
                                      stdout=open(ptlog, "a"), stderr=subprocess.STDOUT)
                state = dict(display=display, fb=os.path.join(fbdir, "Xvfb_screen0"), width=w, height=h, pack=name,
                             game=game, pid=pt.pid, top=MENU_BAR, ap=False, override=over, views=[])
                layout_files, views_due, all_size = [], False, (w, h)
                publish(**state)
                open(seen, "a").close()
                os.utime(seen, None)
                paused, pos = False, os.path.getsize(ptlog)
            # PopTracker's window grows to what the pack's layout needs; the page shows exactly the window.
            loading = False
            size = os.path.getsize(ptlog)
            if size > pos:
                with open(ptlog, "rb") as f:
                    f.seek(pos)
                    chunk = f.read(size - pos)
                pos += chunk.rfind(b"\n") + 1
                for line in chunk.decode("utf-8", "replace").splitlines():
                    m = LOADING.match(line)
                    if m and not m.group(1).lstrip("./").startswith(OURS + "/"):
                        layout_files.append(m.group(1))
                        loading = views_due = True

                    m = RESIZED.match(line)
                    if m and (int(m.group(1)), int(m.group(2))) != (state["width"], state["height"]):
                        state.update(width=int(m.group(1)), height=int(m.group(2)))
                        # The views come from the whole tracker's window: a part shown on its own has a window
                        # of its own shape, which could make PopTracker's other root (wide or tall) look current.
                        if not over or (shown_view(over) == "all" and
                                        not os.path.exists(os.path.join(logs, "tracker.switching"))):
                            views_due, all_size = True, (state["width"], state["height"])
                        publish(**state)
                    m = AP_STATE.match(line)
                    if m and state["ap"] != (m.group(1) == "connected"):
                        state["ap"] = m.group(1) == "connected"
                        publish(**state)
            # Once the pack has stopped loading layouts for a moment: the views of the window it ended up with.
            if over and views_due and not loading:
                views_due = False
                try:
                    views = make_views(over, pf, layout_files, all_size[0], all_size[1], (w, h))
                except Exception as e:             # noqa: BLE001
                    views = []
                    log(f"tracker: no views ({e})")
                if [v["title"] for v in views] != [v["title"] for v in state["views"]]:
                    log("tracker: views " + ", ".join(v["title"] + (" (in %s)" % v["parent"] if v.get("parent") else "")
                                                      for v in views))
                if views != state["views"]:
                    state["views"] = views
                    publish(**state)
            # The page's "Restart" button (logs/tracker.restart): start PopTracker afresh, out of any state the
            # player cannot get out of by tapping.
            want_restart = os.path.join(logs, "tracker.restart")
            if os.path.exists(want_restart):
                os.remove(want_restart)
                log("tracker: restart asked for on the page")
                pt.send_signal(signal.SIGCONT)
                pt.terminate()
                try:
                    pt.wait(5)
                except subprocess.TimeoutExpired:
                    pt.kill()
                restarts -= 1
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
