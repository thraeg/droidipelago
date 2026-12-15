#!/usr/bin/env python3
"""The launcher's Python helpers, on made-up inputs: no room, no game, no display.

- steam_mods.py: the edits it makes to the player's own Steam files (config.vdf's CompatToolMapping, a game's
  install record) and how it reads a room address.
- ap_tracker.py: reading a pack's manifest as PopTracker does, which variants count, which one is chosen, and
  which pack is chosen for a game; downloading a pack (GitHub replaced by a fake): the pinned file and its
  sha256, the listed uid, TRACKER_DOWNLOAD=latest; and the pinned entries of tracker_packs.json.
- ap_panel.py, run as the launcher runs it: only 127.0.0.1/localhost as Host, POST only with X-Droidipelago,
  /connect, /disconnect and /exit refused, a line sent reaching the client's pipe, and the tracker started
  only with the header.
- aputil.StopScreen: msgbox.py --stop's answers, which no key and no stray tap can turn into stopping the game.
- ap_status.py, run as the launcher runs it: the status line it writes as client.log goes from connecting to
  connected to lost.

usage: python3 tools/test-helpers.py        exit code: number of failed checks (ap_panel's pipe needs Linux)
"""
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

FILES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build", "files")
sys.path.insert(0, FILES)
import ap_tracker  # noqa: E402
import aputil  # noqa: E402
import ps2  # noqa: E402
import steam_mods  # noqa: E402

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print(f"FAIL {name}" + (f": {detail}" if detail else ""))


# ---------------------------------------------------------------- steam_mods
T = "\t"
CFG = ('"InstallConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n'
       '\t\t\t\t"CompatToolMapping"\n\t\t\t\t{\n'
       '\t\t\t\t\t"367520"\n\t\t\t\t\t{\n\t\t\t\t\t\t"name"\t\t"proton_9"\n\t\t\t\t\t\t"config"\t\t""\n'
       '\t\t\t\t\t\t"priority"\t\t"250"\n\t\t\t\t\t}\n'
       '\t\t\t\t\t"413150"\n\t\t\t\t\t{\n\t\t\t\t\t\t"name"\t\t"proton_8"\n\t\t\t\t\t\t"config"\t\t""\n'
       '\t\t\t\t\t\t"priority"\t\t"250"\n\t\t\t\t\t}\n'
       '\t\t\t\t}\n\t\t\t\t"other"\t\t"1"\n\t\t\t}\n\t\t}\n\t}\n}\n')
out = steam_mods.set_compat_tool(CFG, "367520")
check("compat tool: the game's old entry replaced", out.count('"367520"') == 1 and "proton_9" not in out, out)
check("compat tool: the game mapped to droiddeck-fex", '"367520"\n\t\t\t\t\t{\n\t\t\t\t\t\t"name"\t\t"droiddeck-fex"' in out)
check("compat tool: another game's entry kept", '"413150"' in out and "proton_8" in out)
check("compat tool: the rest of the file kept", out.endswith('\t\t\t\t}\n\t\t\t\t"other"\t\t"1"\n\t\t\t}\n\t\t}\n\t}\n}\n'))
check("compat tool: applying it twice changes nothing more", steam_mods.set_compat_tool(out, "367520") == out)
check("compat tool: taken out again, the other game's kept", '"367520"' not in steam_mods.unset_compat_tool(out, "367520")
      and "proton_8" in steam_mods.unset_compat_tool(out, "367520"))
check("compat tool: a Proton the player chose stays", steam_mods.unset_compat_tool(CFG, "367520") == CFG)
bare = '"InstallConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n\t\t\t\t"x"\t\t"1"\n\t\t\t}\n\t\t}\n\t}\n}\n'
out = steam_mods.set_compat_tool(bare, "413150")
check("compat tool: section added when there is none", '"CompatToolMapping"' in out and '"droiddeck-fex"' in out and '"x"\t\t"1"' in out, out)
try:
    steam_mods.set_compat_tool('"InstallConfigStore"\n{\n}\n', "413150")
    check("compat tool: a config.vdf without Steam's section is refused", False)
except steam_mods.Fail as e:
    check("compat tool: a config.vdf without Steam's section is refused", e.code == "steam-layout")

ACF = ('"AppState"\n{\n\t"appid"\t\t"367520"\n\t"AutoUpdateBehavior"\t\t"0"\n\t"UserConfig"\n\t{\n'
       '\t\t"language"\t\t"english"\n\t\t"BetaKey"\t\t"public"\n\t}\n}\n')
out = steam_mods.set_manifest_keys(ACF, "1.5.78.11833")
check("manifest: AutoUpdateBehavior 2", '\n\t"AutoUpdateBehavior"\t\t"2"' in out and '"AutoUpdateBehavior"\t\t"0"' not in out, out)
check("manifest: BetaKey replaced, language kept", out.count('"BetaKey"') == 1 and '"BetaKey"\t\t"1.5.78.11833"' in out
      and '"language"\t\t"english"' in out, out)
out = steam_mods.set_manifest_keys(ACF.replace('"public"', '"old"'), "public")
check("manifest: the normal version has no BetaKey", "BetaKey" not in out and '"language"\t\t"english"' in out, out)
out = steam_mods.set_manifest_keys('"AppState"\n{\n\t"appid"\t\t"413150"\n\t"UserConfig"\n\t{\n\t}\n}\n', "")
check("manifest: AutoUpdateBehavior added, no branch given", '\t"AutoUpdateBehavior"\t\t"2"\n\t"UserConfig"' in out
      and "BetaKey" not in out, out)
for server, want in (("archipelago.gg:12345", ("archipelago.gg", 12345)), ("wss://archipelago.gg:12345", ("archipelago.gg", 12345)),
                     ("localhost", ("localhost", 38281)), ("host:port", ("host:port", 38281))):
    check(f"split_server {server}", aputil.split_server(server) == want, repr(aputil.split_server(server)))

# ---------------------------------------------------------------- ap_tracker
m = ap_tracker.parse_manifest(b'\xef\xbb\xbf{\n // a comment\n "name": "x // not a comment", /* block */\n'
                              b' "variants": {"a": {"flags": ["ap"],},},\n}')
check("manifest with comments and trailing commas", isinstance(m, dict) and m.get("name") == "x // not a comment"
      and "a" in m.get("variants", {}), repr(m))
check("a manifest that is not JSON at all", ap_tracker.parse_manifest(b"not json {") is None)
v = ap_tracker.pack_variants({"variants": {"ok": {}, "../up": {}, "a/b": {}, "a\\b": {}, ".hidden": {}, "": {},
                                           "text": "not a table", "fine_2": {"display_name": "Fine"}}})
check("variants: only usable names and tables", sorted(v) == ["fine_2", "ok"], repr(sorted(v)))
check("variants: none at all", ap_tracker.pack_variants({"variants": "x"}) == {} and ap_tracker.pack_variants(None) == {})
man = {"variants": {"standard": {"flags": []}, "ap_wide": {"flags": ["ap"]},
                    "ap_tall": {"flags": ["ap"], "display_name": "Vertical layout"}}}
os.environ.pop("TRACKER_VARIANT", None)
check("variant: Archipelago and tall preferred", ap_tracker.choose_variant(man) == "ap_tall", ap_tracker.choose_variant(man))
os.environ["TRACKER_VARIANT"] = "standard"
check("variant: TRACKER_VARIANT wins", ap_tracker.choose_variant(man) == "standard")
os.environ["TRACKER_VARIANT"] = "../etc"
check("variant: TRACKER_VARIANT that is not one of them is ignored", ap_tracker.choose_variant(man) == "ap_tall")
os.environ.pop("TRACKER_VARIANT")
check("variant: none without variants", ap_tracker.choose_variant({}) == "")

with tempfile.TemporaryDirectory() as d:
    def pack(name, manifest, when):
        p = os.path.join(d, name)
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("pack/manifest.json", json.dumps(manifest))
        os.utime(p, (when, when))
    pack("old-mc.zip", {"package_uid": "mc_old", "game_name": "The Minish Cap Randomizer"}, 1000)
    pack("new-mc.zip", {"package_uid": "mc_new", "game_name": "Minish Cap"}, 2000)
    pack("sm.zip", {"package_uid": "sm", "game_name": "Super Metroid"}, 3000)
    pack("broken.zip", {"game_name": "no uid"}, 4000)
    os.environ.pop("TRACKER_PACK", None)
    got, n = ap_tracker.choose_pack([d], "The Minish Cap")
    check("pack: the newest that names the game", got and os.path.basename(got[0]) == "new-mc.zip" and n == 3,
          f"{got and got[0]}, {n} packs")
    os.environ["TRACKER_PACK"] = "old-mc"
    got, _ = ap_tracker.choose_pack([d], "The Minish Cap")
    check("pack: TRACKER_PACK wins", got and os.path.basename(got[0]) == "old-mc.zip", got and got[0])
    os.environ.pop("TRACKER_PACK")
    got, _ = ap_tracker.choose_pack([d], "Pokemon Emerald")
    check("pack: none for another game", got is None, got and got[0])

# download_pack with GitHub replaced by a fake: the pinned file must match its sha256 and the listed uid
with tempfile.TemporaryDirectory() as d:
    def zipped(uid):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("pack/manifest.json", json.dumps({"package_uid": uid, "game_name": "Test"}))
        return b.getvalue()
    good = zipped("tp")
    served = {"body": good, "asked": []}

    class Answer(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.close()

    def fake_urlopen(req, timeout=None, context=None):
        url = req.full_url if hasattr(req, "full_url") else req
        served["asked"].append(url)
        if url.startswith("https://api.github.com/"):
            return Answer(json.dumps({"tag_name": "v9", "assets": [
                {"name": "tp.zip", "browser_download_url": "https://github.com/a/tp/releases/download/v9/tp.zip"}]}).encode())
        return Answer(served["body"])
    import hashlib
    real_urlopen = urllib.request.urlopen
    urllib.request.urlopen = fake_urlopen
    try:
        said = []
        entry = {"repo": "a/tp", "uid": "tp", "tag": "v1", "asset": "tp.zip",
                 "sha256": hashlib.sha256(good).hexdigest()}
        got = ap_tracker.download_pack(entry, d, said.append)
        check("download: the pinned file", os.path.basename(got) == "a_tp-v1.zip" and served["asked"] == ["https://github.com/a/tp/releases/download/v1/tp.zip"],
              f"{got} {served['asked']} {said}")
        served["body"] = zipped("tp") + b"x"
        said.clear()
        check("download: a changed file is refused",
              ap_tracker.download_pack(dict(entry, tag="v2"), d, said.append) == ""
              and "sha256" in " ".join(said) and not os.path.exists(os.path.join(d, "a_tp-v2.zip")), said)
        said.clear(); served["asked"].clear()
        check("download: a source pack without a full commit is refused",
              ap_tracker.download_pack(dict(entry, asset="source", commit="main"), d, said.append) == ""
              and not served["asked"], said)
        check("pack_url: a source pack is its commit's archive; a tag and a file name are percent-encoded",
              ap_tracker.pack_url(dict(entry, asset="source", commit="a" * 40)) == f"https://github.com/a/tp/archive/{'a' * 40}.zip"
              and ap_tracker.pack_url(dict(entry, tag="a/b", asset="My pack+1.zip"))
              == "https://github.com/a/tp/releases/download/a%2Fb/My%20pack%2B1.zip")
        said.clear()
        check("download: no pinned version, nothing fetched",
              ap_tracker.download_pack({"repo": "a/tp", "uid": "tp"}, d, said.append) == "" and not served["asked"]
              and "TRACKER_DOWNLOAD=latest" in " ".join(said), said)
        served["body"] = zipped("other")
        said.clear()
        check("download: latest, but another pack's uid is refused",
              ap_tracker.download_pack(entry, d, said.append, latest=True) == "" and "not 'tp'" in " ".join(said), said)
        served["body"] = good
        said.clear()
        got = ap_tracker.download_pack(entry, d, said.append, latest=True)
        check("download: latest takes the newest release", os.path.basename(got) == "a_tp-v9.zip", f"{got} {said}")
        for v, want in (("", "pinned"), ("1", "pinned"), ("0", "never"), ("off", "never"), ("latest", "latest")):
            os.environ["TRACKER_DOWNLOAD"] = v
            check(f"TRACKER_DOWNLOAD={v!r} is {want}", ap_tracker.download_mode() == want, ap_tracker.download_mode())
        os.environ.pop("TRACKER_DOWNLOAD")
    finally:
        urllib.request.urlopen = real_urlopen

# the shipped list: every pinned pack gives an address and has the uid the download is checked against
packs = json.load(open(os.path.join(FILES, "..", "..", "community", "tracker_packs.json"), encoding="utf-8"))["packs"]
bad = [e["game"] for e in packs if e.get("sha256") and not (e.get("uid") and e.get("tag") and ap_tracker.pack_url(e))]
check("tracker_packs.json: pinned entries are well formed", not bad, bad[:5])


# ---------------------------------------------------------------- aputil (what the helpers share)
import ssl  # noqa: E402

import aputil  # noqa: E402

for server, want in (("archipelago.gg:12345", ("archipelago.gg", 12345)), ("wss://archipelago.gg:12345/", ("archipelago.gg", 12345)),
                     ("[::1]:38281", ("::1", 38281)), ("::1", ("::1", 38281)), ("localhost", ("localhost", 38281))):
    check(f"aputil: split_server {server}", aputil.split_server(server) == want, repr(aputil.split_server(server)))
check("aputil: strip_ansi", aputil.strip_ansi("\x1b[32mConnected\x1b[0m") == "Connected")
check("aputil: ssl_context is a context", isinstance(aputil.ssl_context(), ssl.SSLContext))
with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, "x.log")
    t = aputil.LogTail(path)
    check("aputil: LogTail, no file yet", t.lines() == [])
    with open(path, "wb") as f:
        f.write(b"one\ntw")
    check("aputil: LogTail, whole lines only", t.lines() == ["one"])
    with open(path, "ab") as f:
        f.write(b"o\n\xff three\n")
    check("aputil: LogTail, the rest, bad bytes replaced", t.lines() == ["two", "\ufffd three"], repr(t.lines()))
    with open(path, "wb") as f:
        f.write(b"again\n")
    got = t.lines()
    check("aputil: LogTail, a log started again", got == ["again"] and t.restarted, repr(got))
    stop = os.path.join(d, ".stop")
    check("aputil: keep_running", aputil.keep_running(stop, os.getpid()))
    open(stop, "w").close()
    check("aputil: keep_running, .stop", not aputil.keep_running(stop, os.getpid()))
check("aputil: keep_running, launcher gone", not aputil.keep_running("/nonexistent/.stop", 2 ** 22 + 12345)
      if os.name == "posix" else True)

# aputil.StopScreen: msgbox.py --stop, the screen kept up while a game runs in an Android app. Neither a key (the
# controller's A is Enter) nor a tap where the pointer already is may stop the game; only Stop playing, then Stop.
STOP_BOX, KEEP_BOX, SURE_BOX = (500, 500, 780, 590), (200, 500, 580, 590), (700, 500, 1080, 590)
ss = aputil.StopScreen(STOP_BOX, KEEP_BOX, SURE_BOX)
check("StopScreen: no key does anything on the first screen", all(ss.key(t) is None for t in (2, 5, 60)) and ss.phase == "main")
check("StopScreen: a tap on Stop playing without moving the pointer does nothing", ss.click(640, 540, 3) is None)
ss.motion(0.2)
check("StopScreen: the pointer put back as the screen comes up is not a move", ss.click(640, 540, 3) is None)
ss.motion(4)
check("StopScreen: a tap away from Stop playing does nothing", ss.click(100, 100, 5) is None and ss.phase == "main")
check("StopScreen: Stop playing, pointer moved, asks again", ss.click(640, 540, 6) == "confirm")
check("StopScreen: a second tap at once does not stop", ss.click(900, 540, 6.5) is None)
check("StopScreen: a key on the question keeps playing (A is Enter)", ss.key(8) == "main" and ss.phase == "main")
ss.motion(9)
ss.click(640, 540, 10)
check("StopScreen: on the question, a tap without moving the pointer does nothing", ss.click(900, 540, 12) is None)
ss.motion(12)
check("StopScreen: Keep playing goes back", ss.click(300, 540, 13) == "main")
ss.motion(14)
ss.click(640, 540, 15)
check("StopScreen: no answer goes back after CONFIRM_SECONDS", ss.tick(20) is None and ss.tick(15 + ss.CONFIRM_SECONDS) == "main")
ss.motion(50)
ss.click(640, 540, 51)
ss.motion(52)
check("StopScreen: Stop on the question stops", ss.click(900, 540, 53) == "stop" and ss.phase == "stop")

# ---------------------------------------------------------------- ap_panel and ap_status, as the launcher runs them
def wait_for(cond, limit=10.0):
    end = time.time() + limit
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.1)
    return False


def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


with tempfile.TemporaryDirectory() as logs:
    open(os.path.join(logs, "client.log"), "w").close()
    open(os.path.join(logs, "tracker.ask"), "w").close()
    with open(os.path.join(logs, "folder.txt"), "w") as f:
        f.write("/root/Storage/Droidipelago\n")
    fifo = os.path.join(logs, "client.in")
    if hasattr(os, "mkfifo"):
        os.mkfifo(fifo)
    env = dict(os.environ, AP_PANEL_PORT="38390")
    p = subprocess.Popen([sys.executable, "-I", os.path.join(FILES, "ap_panel.py"), logs, str(os.getpid())], env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        url_file = os.path.join(logs, "panel.url")
        check("panel: started", wait_for(lambda: os.path.exists(url_file) and open(url_file).read().strip()))
        url = open(url_file).read().split()[0].rstrip("/")
        port = url.rsplit(":", 1)[1]
        code, body = http(url + "/api/hello")
        check("panel: answers on 127.0.0.1", code == 200 and b"droidipelago" in body, f"{code} {body[:60]!r}")
        hello = json.loads(body) if code == 200 else {}
        check("panel: says which folder the game is from", hello.get("folder") == "/root/Storage/Droidipelago", repr(hello))
        code, _ = http(url + "/api/hello", headers={"Host": "evil.example:" + port})
        check("panel: another Host is refused", code == 403, str(code))
        code, _ = http(url + "/api/hello", headers={"Host": "localhost:" + port})
        check("panel: localhost as Host", code == 200, str(code))
        code, body = http(url + "/api/send", json.dumps({"text": "!hint"}).encode())
        check("panel: POST without the header is refused", code == 403, str(code))
        H = {"X-Droidipelago": "1", "Content-Type": "application/json"}
        for line in ("/connect elsewhere:1234", "/DISCONNECT", "/exit"):
            code, body = http(url + "/api/send", json.dumps({"text": line}).encode(), H)
            check(f"panel: {line.split()[0]} refused", code == 200 and b"not available" in body, f"{code} {body!r}")
        for line in ("!release", "!COLLECT now"):
            code, body = http(url + "/api/send", json.dumps({"text": line}).encode(), H)
            check(f"panel: {line.split()[0]} without confirm refused", code == 200 and b"confirm" in body, f"{code} {body!r}")
        code, body = http(url + "/api/send", json.dumps({"text": "!release", "confirm": "yes"}).encode(), H)
        check("panel: confirm must be true itself", b"confirm" in body, f"{code} {body!r}")
        page = http(url + "/")[1]
        check("panel: the page asks before !release", b"undoable = /^!(release|collect)\\b/i" in page and b"confirm: undoable" in page)
        if hasattr(os, "mkfifo"):
            fd = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)
            code, body = http(url + "/api/send", json.dumps({"text": "!collect", "confirm": True}).encode(), H)
            time.sleep(0.2)
            got = os.read(fd, 4096); os.close(fd)
            check("panel: a confirmed !collect reaches the client", code == 200 and got == b"!collect\n", f"{body!r} {got!r}")
            fd = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)      # stands in for the client reading its pipe
            code, body = http(url + "/api/send", json.dumps({"text": "!hint Bombs\nsecond"}).encode(), H)
            time.sleep(0.2)
            got = os.read(fd, 4096); os.close(fd)
            check("panel: a line reaches the client, as one line", code == 200 and got == b"!hint Bombs second\n", f"{body!r} {got!r}")
        http(url + "/api/log?from=0&tracker=1")
        time.sleep(0.3)
        check("panel: no tracker without the header", not os.path.exists(os.path.join(logs, "tracker.go")))
        http(url + "/api/log?from=0&tracker=1", headers={"X-Droidipelago": "1"})
        check("panel: tracker asked for with the header", wait_for(lambda: os.path.exists(os.path.join(logs, "tracker.go")), 3))
        code, _ = http(url + "/nonesuch", b"{}", H)
        check("panel: unknown POST path", code == 404, str(code))
        with open(os.path.join(logs, "client.log"), "a") as f:
            f.write("Connected\nConnected to BizHawk\n" + "Someone sent Something to Someone Else (Somewhere)\n" * 4000)

        def panel_status():
            return json.loads(http(url + "/api/log?from=0")[1])["status"]
        st = panel_status()
        check("panel: the game stays connected after 200 KB of room chatter", st == "Connected", st)
        with open(os.path.join(logs, "client.log"), "a") as f:
            f.write("Lost connection to BizHawk\n")
        st = panel_status()
        check("panel: ... and a lost game is seen", st == "Waiting for the game", st)
    finally:
        p.terminate(); p.wait(5)

with tempfile.TemporaryDirectory() as logs:
    log = os.path.join(logs, "client.log")
    status = os.path.join(logs, "status.txt")
    open(log, "w").close()
    p = subprocess.Popen([sys.executable, "-I", os.path.join(FILES, "ap_status.py"), logs], env=dict(os.environ, AP_SLOT="Tester"),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def say(*lines):
        with open(log, "a") as f:
            f.write("".join(x + "\n" for x in lines))

    def status_is(text):
        return wait_for(lambda: os.path.exists(status) and text in open(status).read(), 8)
    try:
        check("status: waiting for the client", status_is("waiting for the Archipelago client"))
        say("Connecting to Archipelago server at wss://archipelago.gg:12345")
        check("status: connecting, with the address", status_is("connecting to the room (archipelago.gg:12345)"),
              open(status).read() if os.path.exists(status) else "no status.txt")
        say("\x1b[32mConnected\x1b[0m", "Tester (Team #1) playing APQuest has joined. Client(0.6.6), ['AP'].")
        check("status: connected (colour codes ignored)", status_is("connected to the room (archipelago.gg:12345)"))
        say("Lost connection to the multiworld server")
        check("status: lost", status_is("NOT connected to the room for under a minute, retrying (archipelago.gg:12345)"),
              open(status).read())
        say("== the room's address is now archipelago.gg:1", "Connected")
        check("status: a new address", status_is("connected to the room (archipelago.gg:1)"), open(status).read())
    finally:
        open(os.path.join(logs, ".stop"), "w").close()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()

# ---- ps2.py: a PS2 disc from the player's .iso and a patch file of token writes, on a made-up disc and world
with tempfile.TemporaryDirectory() as t:
    import hashlib
    import types
    roms, out = os.path.join(t, "roms"), os.path.join(t, "out")
    os.makedirs(roms); os.makedirs(out)
    base = bytes(range(256)) * 64
    open(os.path.join(roms, "other.iso"), "wb").write(b"x" * 100)
    open(os.path.join(roms, "game.iso"), "wb").write(base)
    tokens = (4).to_bytes(4, "little")
    for kind, off, data in ((0, 10, b"AB"), (5, 20, b"\xff"), (2, 30, (3).to_bytes(4, "little") + b"\x07"),
                            (1, 40, (2).to_bytes(4, "little") + (10).to_bytes(4, "little"))):
        tokens += bytes([kind]) + off.to_bytes(4, "little") + len(data).to_bytes(4, "little") + data
    patch = os.path.join(t, "P1_Player.aprac2")
    meta = {"game": "Made-up PS2 Game", "result_file_ending": ".iso", "procedure": [["apply_tokens", ["token_data.bin"]]],
            "base_checksum": hashlib.md5(base).hexdigest()}
    with zipfile.ZipFile(patch, "w") as z:
        z.writestr("token_data.bin", tokens)
    ended = []

    def die(msg, code=1):
        ended.append((msg, code))
        raise SystemExit
    ps2.world_has_pine = lambda world: True              # (the made-up world has no worlds.<name> package)
    printed = io.StringIO()
    try:
        from contextlib import redirect_stdout
        with redirect_stdout(printed):
            ps2.disc(patch, meta, types.SimpleNamespace(), None, [roms], out, die)
    except SystemExit:
        pass
    want = bytearray(base); want[10:12] = b"AB"; want[20] ^= 0xFF; want[30:33] = b"\x07" * 3; want[40:42] = want[10:12]
    made = ended[0][0] if ended and ended[0][1] == 0 else ""
    check("ps2: the disc is the player's with the token writes", made.endswith("P1_Player.iso") and os.path.isfile(made)
          and open(made, "rb").read() == bytes(want), ended)
    check("ps2: the launcher is told ARMSX2", "emulator: armsx2" in printed.getvalue(), printed.getvalue())
    check("ps2: makes_disc goes by the manifest", ps2.makes_disc(meta) and ps2.makes_disc({"result_file_ending": ".ISO"})
          and not ps2.makes_disc({"result_file_ending": ".gba"}))

print(f"helpers: {passed} passed, {failed} failed")
sys.exit(failed)
