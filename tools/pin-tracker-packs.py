#!/usr/bin/env python3
"""Pins each PopTracker pack in build/files/tracker_packs.json to one release file and its checksum.

usage: python3 tools/pin-tracker-packs.py [--only GAME ...] [--cache DIR] [--dry-run]

For each pack it asks GitHub for the repository's newest release, picks its .zip (the one the list names, or the
only one, or the one whose name matches the listed one with its version numbers taken out), else the release's
source zip, downloads it, checks that it is a PopTracker pack whose package_uid is the one listed, and records:
  "tag"    the release tag
  "asset"  the file's name (none for a source zip)
  "url"    where ap_tracker.py and the companion app download it from
  "sha256" and "size" of that file
A pack that fails a check keeps its earlier pin (if any) and is listed at the end; the list's "pinned" field
gets today's date. A pack with no uid listed gets the one its manifest names. Then commit the changed file.

Players get these exact files (TRACKER_DOWNLOAD=1, the default); TRACKER_DOWNLOAD=latest fetches each
repository's newest release instead, still only a pack with the listed uid. Uses GITHUB_TOKEN, or `gh auth
token` when the GitHub CLI is signed in (GitHub allows 60 unsigned API requests an hour; the list has ~240).
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIST = os.path.join(H, "build", "files", "tracker_packs.json")
sys.path.insert(0, os.path.join(H, "build", "files"))
import ap_tracker  # noqa: E402


def token():
    if os.environ.get("GITHUB_TOKEN"):
        return os.environ["GITHUB_TOKEN"]
    try:
        return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=20).stdout.strip()
    except OSError:
        return ""


TOKEN = token()


def get(url, accept="application/vnd.github+json", api=True):
    head = {"User-Agent": "droidipelago-pin-tracker-packs", "Accept": accept}
    if api and TOKEN:
        head["Authorization"] = "Bearer " + TOKEN
    return urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=120)


def unversioned(name):
    return re.sub(r"[-_.]?v?\d+(\.\d+)+", "", name or "").lower()


def pick_asset(entry, assets):
    zips = [a for a in assets if a.get("name", "").lower().endswith(".zip")]
    named = [a for a in zips if a["name"] == entry.get("asset")]
    if named:
        return named[0]
    if len(zips) == 1:
        return zips[0]
    like = [a for a in zips if entry.get("asset") and unversioned(a["name"]) == unversioned(entry["asset"])]
    if len(like) == 1:
        return like[0]
    return None if zips else False          # None: several and none clearly the one; False: no zip at all


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--cache", default=os.path.join(tempfile.gettempdir(), "tracker-pack-cache"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.cache, exist_ok=True)
    data = json.load(open(LIST, encoding="utf-8"))
    problems, changed = [], 0
    for e in data["packs"]:
        if a.only and e["game"] not in a.only:
            continue
        repo = e["repo"]
        try:
            rel = json.load(get(f"https://api.github.com/repos/{repo}/releases/latest"))
        except urllib.error.HTTPError as x:
            problems.append(f"{e['game']}: {repo}: no release ({x.code})"); continue
        except OSError as x:
            problems.append(f"{e['game']}: {repo}: {x}"); continue
        tag = rel.get("tag_name") or ""
        asset = pick_asset(e, rel.get("assets") or [])
        if asset is None:
            problems.append(f"{e['game']}: {repo} {tag}: several .zip files, none clearly the listed one: "
                            + ", ".join(x["name"] for x in rel["assets"] if x["name"].lower().endswith(".zip")))
            continue
        if asset:
            name, url = asset["name"], asset["browser_download_url"]
        else:
            name, url = "", f"https://codeload.github.com/{repo}/zip/refs/tags/{tag}"
        if not (url.startswith(f"https://github.com/{repo}/releases/download/") or
                url.startswith(f"https://codeload.github.com/{repo}/zip/")):
            problems.append(f"{e['game']}: {repo}: unexpected download address {url}"); continue
        cached = os.path.join(a.cache, re.sub(r"[^\w.-]", "_", f"{repo}-{tag}-{name or 'source'}.zip"))
        try:
            if not os.path.exists(cached):
                with get(url, "application/octet-stream", api=False) as r, open(cached + ".part", "wb") as f:
                    f.write(r.read())
                os.replace(cached + ".part", cached)
        except OSError as x:
            problems.append(f"{e['game']}: {repo}: download failed: {x}"); continue
        raw = open(cached, "rb").read()
        m = ap_tracker.read_pack(cached)
        uid = m.get("package_uid") if isinstance(m, dict) else None
        if not uid:
            problems.append(f"{e['game']}: {repo} {tag}: {name or 'the source zip'} is not a PopTracker pack"); continue
        if e.get("uid") and str(uid) != e["uid"]:
            problems.append(f"{e['game']}: {repo} {tag}: the pack is {uid!r}, the list says {e['uid']!r}"); continue
        new = dict(e, uid=e.get("uid") or str(uid), tag=tag, url=url, sha256=hashlib.sha256(raw).hexdigest(), size=len(raw))
        if name:
            new["asset"] = name
        else:
            new.pop("asset", None)
        if new != e:
            changed += 1
            print(f"{e['game']}: {repo} {e.get('tag', '-')} -> {tag} {name or '(source zip)'}")
            e.clear(); e.update(new)
    if not a.only:
        data["pinned"] = datetime.date.today().isoformat()
    if not a.dry_run:
        with open(LIST, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    pinned = sum(1 for e in data["packs"] if e.get("sha256"))
    print(f"\n{changed} changed; {pinned} of {len(data['packs'])} packs pinned" + (" (dry run: nothing written)" if a.dry_run else ""))
    if problems:
        print(f"{len(problems)} not pinned this time:")
        for p in problems:
            print("  " + p)


if __name__ == "__main__":
    main()
