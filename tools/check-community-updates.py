"""Checks the community snapshot (community/) against upstream and proposes bumps. Changes nothing unless asked.

usage: python3 tools/check-community-updates.py [--check] [--mods] [--packs] [--sums] [--write] [--cache DIR]

  --check   offline: is community/ well formed? (snapshot.json, every mod pinned by sha256, every pinned pack
            has tag, asset and sha256, Archipelago version the same as build/01-download.sh). Exit 1 if not.
            The build runs this.
  --mods    the Steam games' mods (community/steam_mods.lock): Hollow Knight's from hk-modding/modlinks
            (ModLinks.xml and ApiLinks.xml carry each file's sha256), Stardew Valley's from their GitHub releases.
  --packs   the PopTracker packs (community/tracker_packs.json): each repository's latest GitHub release.
  --sums    download what is newer and work out its sha256 (packs: also the pinned ones that have no sum yet).
  --write   put the new versions and sums into community/ and move the snapshot version to today. Implies
            --sums. A mod bump is never written for Hollow Knight's Modding API (it is tied to a game branch)
            and never written across a major version (Archipelago world compatibility): those are listed only.
  --cache   where downloads are kept between runs (default: a folder in the system's temporary folder).

With neither --mods nor --packs, both. Prints one line per item: "current", "NEWER <version> (<date>)",
"GONE" (the repository or release is no longer there) or "? <why>". A GITHUB_TOKEN in the environment raises
GitHub's limit of 60 requests an hour, which --packs needs (one request per pack). docs/COMMUNITY-SNAPSHOTS.md
is the procedure around this script.

Nothing about anyone is sent: plain HTTPS requests to GitHub for public release lists and files.
"""
import concurrent.futures
import datetime
import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
C = os.path.join(H, "community")
SNAP = os.path.join(C, "snapshot.json")
LOCK = os.path.join(C, "steam_mods.lock")
PACKS = os.path.join(C, "tracker_packs.json")
UA = "droidipelago-community-check"
MODLINKS = "https://raw.githubusercontent.com/hk-modding/modlinks/main/"

args = sys.argv[1:]
WRITE = "--write" in args
SUMS = "--sums" in args or WRITE
CHECK = "--check" in args
DO_MODS = "--mods" in args or not ({"--mods", "--packs"} & set(args))
DO_PACKS = "--packs" in args or not ({"--mods", "--packs"} & set(args))
CACHE = args[args.index("--cache") + 1] if "--cache" in args else os.path.join(tempfile.gettempdir(), "droidipelago-community")


# ---- network

def get(url, accept=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    if accept:
        req.add_header("Accept", accept)
    if os.environ.get("GITHUB_TOKEN") and url.startswith("https://api.github.com/"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def gh(path):
    return json.loads(get("https://api.github.com/" + path, "application/vnd.github+json"))


def fetch_sum(url, limit=600 << 20):
    """sha256 and size of the file at url, kept in CACHE by the address so a second run asks nothing."""
    os.makedirs(CACHE, exist_ok=True)
    key = os.path.join(CACHE, hashlib.sha256(url.encode()).hexdigest()[:24])
    if not os.path.isfile(key):
        data = get(url)
        if len(data) > limit:
            raise OSError("bigger than %d MB" % (limit >> 20))
        with open(key + ".part", "wb") as f:
            f.write(data)
        os.replace(key + ".part", key)
    h = hashlib.sha256()
    with open(key, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest(), os.path.getsize(key), key


def ver_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v))


# ---- the files in community/

def read_lock():
    """(lines, entries): the lock's lines as they are, and for each entry its line number and fields."""
    with open(LOCK, encoding="utf-8") as f:
        lines = f.read().split("\n")
    out = []
    for i, line in enumerate(lines):
        w = line.split()
        if len(w) == 6 and not line.startswith("#"):
            out.append(dict(line=i, game=w[0], kind=w[1], name=w[2], version=w[3], sha256=w[4], url=w[5]))
    return lines, out


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path, data):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")


def ap_version():
    m = re.search(r"^AP_VER=(\S+)", open(os.path.join(H, "build", "01-download.sh"), encoding="utf-8").read(), re.M)
    return m.group(1) if m else "?"


# ---- --check

def check():
    bad = []
    try:
        s = load(SNAP)
    except (OSError, ValueError) as e:
        sys.exit(f"community: snapshot.json: {e}")
    if s.get("format") != 1:
        bad.append(f"snapshot.json: format {s.get('format')!r}, this build reads format 1")
    if not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}(\.\d+)?", str(s.get("snapshot", ""))):
        bad.append(f"snapshot.json: snapshot {s.get('snapshot')!r} is not YYYY.MM.DD[.N]")
    needs = s.get("needs", {})
    if ap_version() not in needs.get("archipelago", []):
        bad.append(f"snapshot.json: needs.archipelago {needs.get('archipelago')} does not include the bundled "
                   f"Archipelago {ap_version()} (build/01-download.sh AP_VER)")
    if not re.fullmatch(r"\d+(\.\d+)*", str(needs.get("droidipelago", ""))):
        bad.append("snapshot.json: needs.droidipelago must be a version such as 0.5.1")
    # Only addresses and checksums live here: never a pack, a mod or an .apworld itself.
    allowed = {"snapshot.json", "CHANGES.md"} | set(s.get("files", []))
    for f in sorted(os.listdir(C)):
        if f not in allowed:
            bad.append(f"{f}: community/ holds only {', '.join(sorted(allowed))} (no packs, mods or .apworld files)")
    _, mods = read_lock()
    if not mods:
        bad.append("steam_mods.lock: no entries")
    for m in mods:
        if not re.fullmatch(r"[0-9a-f]{64}", m["sha256"]):
            bad.append(f"steam_mods.lock: {m['name']}: sha256 is not 64 hex digits")
        if not m["url"].startswith("https://"):
            bad.append(f"steam_mods.lock: {m['name']}: not an https address")
    packs = load(PACKS).get("packs", [])
    for p in packs:
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", p.get("repo", "")):
            bad.append(f"tracker_packs.json: {p.get('game')}: repo {p.get('repo')!r}")
        pinned = [k for k in ("tag", "sha256") if k in p]
        if pinned and not ("tag" in p and "asset" in p and re.fullmatch(r"[0-9a-f]{64}", p.get("sha256") or "")):
            bad.append(f"tracker_packs.json: {p.get('game')} ({p['repo']}): a pinned pack needs tag, asset and sha256")
        if p.get("asset") == "source" and "sha256" in p and not re.fullmatch(r"[0-9a-f]{40}", p.get("commit", "")):
            bad.append(f"tracker_packs.json: {p.get('game')} ({p['repo']}): a pinned source archive needs its commit")
    n = sum(1 for p in packs if "sha256" in p)
    for b in bad:
        print("community: " + b)
    print(f"community: snapshot {s.get('snapshot')}, {len(mods)} mods pinned, {n} of {len(packs)} packs pinned"
          f"{'' if bad else ', well formed'}")
    return not bad


# ---- --mods

def modlinks():
    """{name: (version, linux url, sha256)} for the Modding API and every mod hk-modding/modlinks lists."""
    out = {}
    ns = {"m": "https://github.com/HollowKnight-Modding/HollowKnight.ModLinks/HollowKnight.ModManager"}
    api = ET.fromstring(get(MODLINKS + "ApiLinks.xml"))
    m = api.find("m:Manifest", ns)
    link = m.find("m:Links/m:Linux", ns)
    out["ModdingAPI"] = (m.findtext("m:Version", "", ns), link.text.strip(), link.get("SHA256", "").lower())
    for mf in ET.fromstring(get(MODLINKS + "ModLinks.xml")).findall("m:Manifest", ns):
        link = mf.find("m:Link", ns)
        if link is None:
            link = mf.find("m:Links/m:Linux", ns)
        if link is not None:
            out[mf.findtext("m:Name", "", ns)] = (mf.findtext("m:Version", "", ns), link.text.strip(),
                                                  link.get("SHA256", "").lower())
    return out


def gh_repo_of(url):
    m = re.match(r"https://github\.com/([^/]+/[^/]+)/releases/download/([^/]+)/(.+)$", url)
    return m.groups() if m else (None, None, None)


def newest_release_asset(repo, old_asset, old_version):
    """(version, url, published) of the newest release's file that matches the pinned file's name, the
    pinned version in that name taken as a wildcard."""
    rel = gh(f"repos/{repo}/releases/latest")
    pat = re.escape(urllib.parse.unquote(old_asset)).replace(re.escape(old_version), r"([\w.+-]+)")
    for a in rel.get("assets", []):
        if re.fullmatch(pat, a["name"]):
            return rel["tag_name"].lstrip("v"), a["browser_download_url"], rel.get("published_at", "")[:10]
    zips = [a for a in rel.get("assets", []) if a["name"].lower().endswith(".zip")]
    if len(zips) == 1:
        return rel["tag_name"].lstrip("v"), zips[0]["browser_download_url"], rel.get("published_at", "")[:10]
    raise LookupError(f"latest release {rel['tag_name']} has no file like {old_asset}")


def mods():
    lines, entries = read_lock()
    links = None
    changed = False
    for e in entries:
        label = f"{e['game']:12} {e['name']:20} {e['version']:12}"
        try:
            if e["game"] == "hollowknight":
                links = links or modlinks()
                if e["name"] not in links:
                    print(f"{label} GONE from hk-modding/modlinks")
                    continue
                ver, url, sha = links[e["name"]]
                date = ""
            else:
                repo, _, asset = gh_repo_of(e["url"])
                ver, url, date = newest_release_asset(repo, asset, e["version"])
                sha = ""
            if url == e["url"] and sha and sha != e["sha256"]:
                print(f"{label} MISMATCH: modlinks gives sha256 {sha[:12]} for the pinned file, the lock {e['sha256'][:12]}")
                continue
            if url == e["url"] or ver_tuple(ver) <= ver_tuple(e["version"]):
                state = "current" if url == e["url"] else f"current (modlinks names {url})"
                print(f"{label} {state}")
                continue
            if SUMS:
                got, size, _ = fetch_sum(url)
                if sha and got != sha:
                    print(f"{label} NEWER {ver}: STOP, the download's sha256 {got[:12]} is not the one modlinks gives ({sha[:12]})")
                    continue
                sha = got
            major = ver_tuple(ver)[:1] != ver_tuple(e["version"])[:1]
            hold = e["kind"] == "api" or major
            why = " [held: the Modding API follows the game branch]" if e["kind"] == "api" else (
                " [held: a new major version; check its Archipelago world first]" if major else "")
            print(f"{label} NEWER {ver}{' (' + date + ')' if date else ''}{why}")
            if sha:
                print(f"    {e['game']} {e['kind']} {e['name']} {ver} {sha} {url}")
            if WRITE and sha and not hold:
                lines[e["line"]] = f"{e['game']} {e['kind']} {e['name']} {ver} {sha} {url}"
                changed = True
        except Exception as exc:
            print(f"{label} ? ({exc.__class__.__name__}: {str(exc)[:80]})")
    if changed:
        with open(LOCK, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines))
    return changed


# ---- --packs

def pick_asset(rel, entry):
    """The file of a release ap_tracker.py would take: the one the entry names, else one whose name is the
    named one with another version in it, else the first zip; None when the release has no zip."""
    zips = [a for a in rel.get("assets", []) if a["name"].lower().endswith(".zip")]
    name = entry.get("asset")
    if name:
        same = [a for a in zips if a["name"] == name]
        if same:
            return same[0]
        stem = re.sub(r"\d+(?:[._-]\d+)*", "#", name)
        like = [a for a in zips if re.sub(r"\d+(?:[._-]\d+)*", "#", a["name"]) == stem]
        if like:
            return like[0]
    return zips[0] if zips else None


def pack_uid(path):
    """The package_uid of a pack zip (manifest.json at its top or one folder down, as ap_tracker.read_pack)."""
    try:
        z = zipfile.ZipFile(path)
        names = sorted((n for n in z.namelist() if n.endswith("manifest.json") and n.count("/") <= 1), key=len)
        if names:
            m = re.search(rb'"package_uid"\s*:\s*"([^"]+)"', z.read(names[0]))
            return m.group(1).decode("utf-8", "replace") if m else ""
    except (OSError, zipfile.BadZipFile):
        pass
    return ""


def pack_state(entry):
    try:
        rel = gh(f"repos/{entry['repo']}/releases/latest")
    except urllib.error.HTTPError as e:
        return entry, ("GONE" if e.code == 404 else f"? HTTP {e.code}"), None
    except Exception as e:
        return entry, f"? {e.__class__.__name__}", None
    a = pick_asset(rel, entry)
    date = rel.get("published_at", "")[:10]
    if a is None:
        # Only GitHub's archive of the tagged source, as a player would download it. Pinned by the commit the
        # tag names (a tag can be moved; a commit's archive is what the build's own .lock files pin too).
        try:
            commit = gh(f"repos/{entry['repo']}/commits/{urllib.parse.quote(rel['tag_name'], safe='')}")["sha"]
        except Exception as e:
            return entry, f"? commit of {rel['tag_name']}: {e.__class__.__name__}", None
        new = dict(tag=rel["tag_name"], asset="source", commit=commit, published=date,
                   url=f"https://github.com/{entry['repo']}/archive/{commit}.zip")
    else:
        new = dict(tag=rel["tag_name"], asset=a["name"], published=date, url=a["browser_download_url"])
    if entry.get("tag") == new["tag"] and entry.get("asset") == new["asset"]:
        if "sha256" in entry or not SUMS:
            return entry, "current", None
    if SUMS:
        try:
            new["sha256"], new["size"], path = fetch_sum(new["url"])
        except Exception as e:
            return entry, f"? download: {e.__class__.__name__}", None
    state = "current" if entry.get("tag") == new["tag"] else f"NEWER {new['tag']} ({date})"
    if SUMS:
        uid = pack_uid(path)
        if not uid:
            return entry, f"NOT A PACK {new['tag']}: no manifest.json with a package_uid in the download", None
        if entry.get("uid") and uid != entry["uid"]:
            # ap_tracker.py refuses a download with another uid, so this pin would never install: a person decides.
            return entry, f"{state} [held: its package_uid is now {uid}, the list says {entry['uid']}]", None
        new["uid"] = uid
    return entry, state, new


def packs():
    data = load(PACKS)
    found = {}
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for entry, state, new in pool.map(pack_state, data["packs"]):
            pinned = entry.get("tag", "-")
            print(f"{entry['game'][:30]:30} {entry['repo'][:44]:44} {pinned[:14]:14} {state}")
            if new:
                found[id(entry)] = new
    changed = False
    if WRITE:
        for entry in data["packs"]:
            new = found.get(id(entry))
            if new and "sha256" in new:
                entry.pop("commit", None)
                entry.update({k: new[k] for k in ("uid", "tag", "asset", "commit", "sha256", "published") if k in new})
                changed = True
        if changed:
            save(PACKS, data)
    return changed


def bump_snapshot():
    s = load(SNAP)
    today = datetime.date.today().strftime("%Y.%m.%d")
    old = str(s.get("snapshot", ""))
    s["snapshot"] = today if not old.startswith(today) else f"{today}.{int((old.split('.') + ['0'])[3]) + 1}"
    save(SNAP, s)
    print(f"community: snapshot {old} -> {s['snapshot']}")


if __name__ == "__main__":
    if CHECK:
        sys.exit(0 if check() else 1)
    changed = False
    if DO_MODS:
        changed |= mods()
    if DO_PACKS:
        changed |= packs()
    if changed:
        bump_snapshot()
