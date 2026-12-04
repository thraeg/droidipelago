"""Compares what the build pins with the newest upstream releases. Changes nothing.

usage: python3 tools/upstream-versions.py

Reads the pins from build/01-download.sh and the .lock files, asks GitHub's public API for each project's
newest release (or newest commit, for the parts pinned to a commit), and prints one line per part:
"current", "NEWER: <version>", or "?" when it could not ask. The RetroArch cores have no releases (the
buildbot only keeps its latest nightly): see build/cores.lock for how to move them. docs/DEVELOPMENT.md,
"Moving to new upstream versions", is what to do about a NEWER line.
"""
import json
import os
import re
import urllib.request

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DL = open(os.path.join(H, "build", "01-download.sh"), encoding="utf-8").read()


def pin(name):
    m = re.search(rf"(?:^|;\s*){name}=([^\s;]+)", DL, re.M)
    return m.group(1) if m else "?"


def lock_line(lock, pattern):
    for line in open(os.path.join(H, "build", lock), encoding="utf-8"):
        m = re.search(pattern, line)
        if m and not line.startswith("#"):
            return m.group(1)
    return "?"


def gh(path):
    req = urllib.request.Request("https://api.github.com/" + path,
                                 headers={"User-Agent": "droidipelago-upstream-versions", "Accept": "application/vnd.github+json"})
    if os.environ.get("GITHUB_TOKEN"):
        req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


def latest_release(repo):
    return gh(f"repos/{repo}/releases/latest")["tag_name"]


def latest_commit(repo):
    return gh(f"repos/{repo}/commits?per_page=1")[0]["sha"]


norm = lambda v: v.lstrip("v").replace("_", ".").replace("-", ".")
PARTS = [
    # name, pinned, how to ask, where the pin is
    ("Archipelago", pin("AP_VER"), lambda: latest_release("ArchipelagoMW/Archipelago"), "build/01-download.sh AP_VER"),
    ("BizHawk", pin("BIZHAWK_VER"), lambda: latest_release("TASEmulators/BizHawk"), "build/01-download.sh BIZHAWK_VER"),
    ("RetroArch", pin("RA_VER"), lambda: latest_release("libretro/RetroArch"), "build/01-download.sh RA_VER"),
    ("SNI", pin("SNI_VER"), lambda: latest_release("alttpo/sni"), "build/01-download.sh SNI_VER"),
    ("python-build-standalone", pin("PBS_REL"), lambda: latest_release("astral-sh/python-build-standalone"),
     "build/01-download.sh PBS_REL (Python " + pin("PBS_PY") + ")"),
    ("PopTracker", lock_line("poptracker.lock", r"^poptracker_([0-9-]+)_full"), lambda: latest_release("black-sliver/PopTracker"),
     "build/poptracker.lock"),
    ("ap-soeclient", re.search(r"at its (v[0-9.]+) commit", open(os.path.join(H, "build", "soeclient.lock")).read()).group(1), lambda: latest_release("black-sliver/ap-soeclient"), "build/soeclient.lock"),
    ("snes9x-nwa", lock_line("snes9x.lock", r"snes9x-emunwa-([0-9a-f]{40})"), lambda: latest_commit("Skarsnik/snes9x-emunwa"),
     "build/snes9x.lock (a commit)"),
    ("zilliandomizer", pin("ZILLIANDOMIZER_COMMIT"), None,
     "build/01-download.sh: the commit Archipelago's Zillion world names (worlds/zillion/requirements.txt)"),
    ("pyevermizer", re.search(r"pyevermizer-([0-9.]+)-", DL).group(1), None,
     "build/01-download.sh: the version Archipelago's Secret of Evermore world names (worlds/soe/requirements.txt)"),
]

for name, pinned, ask, where in PARTS:
    if ask is None:
        print(f"{name:24} {pinned[:16]:18} follows Archipelago: {where}")
        continue
    try:
        newest = ask()
        same = norm(newest) == norm(pinned) or (len(pinned) == 40 and newest == pinned)
        state = "current" if same else f"NEWER: {newest[:16]}"
    except Exception as exc:
        state = f"? ({exc.__class__.__name__})"
    print(f"{name:24} {pinned[:16]:18} {state:28} {where}")
print("RetroArch cores          see build/cores.lock (UPDATE_CORES=1 build/01-download.sh shows the buildbot's latest)")
