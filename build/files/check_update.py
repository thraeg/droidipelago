"""Says whether a newer Droidipelago release exists. Off unless the player sets UPDATE_CHECK=1 in settings.conf.

usage: check_update.py <unpacked runtime folder>

Asks GitHub's public release list of the project for the newest release, reads that release's layers.txt
(build/layers.py) and compares its layer ids with the ones unpacked on this handheld ($RT/.layers). Prints
one line starting "update: " either way. Nothing about the player, the game or the handheld is sent: two
plain HTTPS requests with no identifier beyond what every web request carries (the address it comes from).
"""
import json
import os
import sys
import urllib.request

REPO = os.environ.get("UPDATE_REPO", "thraeg/droidipelago")
RT = sys.argv[1]
UA = {"User-Agent": "Droidipelago-update-check", "Accept": "application/vnd.github+json"}


def context():
    """The bundled Python has no certificates of its own (as in wake_room.py): use certifi's."""
    try:
        import certifi
        import ssl
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return None


CONTEXT = context()


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20, context=CONTEXT) as r:
        return r.read()


def main():
    have = {}
    d = os.path.join(RT, ".layers")
    for name in os.listdir(d) if os.path.isdir(d) else []:
        if not name.endswith(".roots"):
            with open(os.path.join(d, name), encoding="utf-8") as f:
                have[name] = f.read().strip()
    if not have:
        print("update: not checked (this runtime has no layers)")
        return
    releases = json.loads(get(f"https://api.github.com/repos/{REPO}/releases?per_page=10"))
    # Test builds (pre-releases) are offered only while there is no stable release to offer instead.
    stable = any(not r.get("draft") and not r.get("prerelease") for r in releases)
    for rel in releases:
        if rel.get("draft") or (stable and rel.get("prerelease")):
            continue
        assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
        if "layers.txt" not in assets:
            continue
        want = {}
        for line in get(assets["layers.txt"]).decode().splitlines():
            p = line.split()
            if len(p) == 4 and not line.startswith("#"):
                want[p[0]] = p[1]
        tag = rel.get("tag_name", "?")
        changed = sorted(n for n in want if have.get(n) != want[n])
        if not changed:
            print(f"update: this is the newest release ({tag})")
        else:
            small = [n for n in assets if n.startswith("Droidipelago-update-from-")]
            how = (f" Its release page has a small update ({small[0]}) for players who have the release before it."
                   if small else "")
            print(f"update: Droidipelago {tag} is available (changed: {', '.join(changed)}). Download it from "
                  f"github.com/{REPO}/releases.{how}")
        return
    print("update: no release with layers found")


try:
    main()
except Exception as exc:          # no network, GitHub refused, unexpected reply: say so, quietly
    print(f"update: could not check ({exc.__class__.__name__})")
