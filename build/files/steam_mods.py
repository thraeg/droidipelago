"""Prepares a Steam game for Archipelago: finds the player's own Steam install, downloads the pinned mods
(community/steam_mods.lock) and builds a modded copy of the game that only Droidipelago starts.

usage: steam_mods.py prepare <game> <work folder>        prints the program to start (exit 0), or an error line
       steam_mods.py prepare undertale <work folder> <Archipelago folder>
       steam_mods.py steam-setup <game> <work folder>   sets Steam up to download the version the mods need
       steam_mods.py prepare wargroove                  prints the prefix's user folder and the game folder
       steam_mods.py launch-option wargroove <work folder> <option> [check]   sets the game's Steam launch
                     option (check: only prints NEEDED when it is not set)
       steam_mods.py hk-settings <server> <slot> [password]

The copy is a folder of symbolic links to the Steam install, with real copies of only what the mods change
(Hollow Knight: its program and its Managed folder; Stardew Valley: SMAPI's files beside the game's). So
Steam's own install stays as Steam left it: playing the game from Steam is still the unmodded game, a Steam
update or "Verify integrity" cannot break the mods, and the mod versions stay the pinned ones. The copy is
rebuilt when the game's Steam build or the pinned mods change.

Undertale (a Windows game, run under DroidDeck's Proton) has no mod to download: its copy is the Windows build
with data.win patched by the bsdiff patch in Archipelago's own Undertale world, as the Undertale client's
/auto_patch makes it, and without steam_api.dll (so that it runs without Steam, as /auto_patch also leaves it).

Errors are printed as one line "ERROR <code> <detail>" (exit 2), for launch-pcgame.sh to turn into a message:
  not-installed   the game is in no Steam library on this device
  wrong-branch    Hollow Knight is not on its 1.5.78.11833 branch (the mods need it)
  wrong-build     Undertale's install is not the Windows build the patch is for (Steam set to "Linux x86 (FEX)"
                  for it, or another version); Wargroove's has no win64_bin/wargroove64.exe
  not-started     Wargroove has no Proton prefix yet: it was never started from Steam on this device
  download        a mod could not be downloaded (no network?)
  checksum        a download did not match its sha256

Wargroove only starts from Steam's own client (its program carries Steam's DRM wrapper), so Droidipelago does
not start it: Steam does, with the launch option
    <runtime>/steam_wrap.sh wargroove %command%
which starts Archipelago's client beside the game when Droidipelago asked for it (steam_wrap.sh;
docs/STEAM-WINDOWS.md, "Route 1"). The client puts its mod and campaign files into the prefix by itself.
launch-option writes that option into Steam's per-account settings (userdata/<account>/config/localconfig.vdf,
for every account that has signed in on this device), with Steam closed and the file backed up first, as
steam-setup does. It prints "OK <what was done>" or "ERROR <code> <detail>": steam-running, no-steam,
steam-layout as below, or
  player-option   the player has a launch option of their own for the game; nothing was changed

steam-setup is what launch.sh offers the player after not-installed or wrong-branch (it asks first: these are
the player's own Steam settings). With Steam closed, it writes into Steam's own files what the player would
otherwise choose by hand, so that Steam downloads the right build by itself at its next start:
  - config/config.vdf, CompatToolMapping: the game runs with "Linux x86 (FEX)" (internal name droiddeck-fex),
    so Steam downloads the Linux build;
  - not installed: a seed install record, steamapps/appmanifest_<appid>.acf, that tells Steam the game is to
    be installed (StateFlags 1026) with high priority (AutoUpdateBehavior 2), on Hollow Knight's branch;
  - installed on the wrong branch: BetaKey and AutoUpdateBehavior 2 in its install record (without the
    priority, Steam schedules the switch days later).
Both files are backed up first into <work folder>/steam-backup. Tested on DroidDeck's Steam (docs/PC-GAMES.md);
neither file is a documented interface. Prints "OK <what was done>" (exit 0) or "ERROR <code> <detail>":
  steam-running   Steam is open (it rewrites config.vdf when it closes, undoing the change)
  no-steam        Steam has not been set up on this device (no config.vdf: never opened or signed in)
  steam-layout    config.vdf or the install record is not laid out as expected; nothing was changed
"""
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import time
import urllib.request
import traceback
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # (helpers run with -I)
import aputil  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LOCK = os.path.join(HERE, "community", "steam_mods.lock")     # the community snapshot (its own layer)
GAMES = {
    # game: Steam app id, the program to start in the modded copy
    "hollowknight": ("367520", "hollow_knight.x86_64"),
    "stardew": ("413150", "StardewModdingAPI"),
    "undertale": ("391540", "UNDERTALE.exe"),
    "wargroove": ("607050", "win64_bin/wargroove64.exe"),
}
# Games whose Windows build runs under Proton: steam-setup does not apply to them (DroidDeck's Steam gives a
# game with a Windows build its Proton by default).
PROTON_GAMES = {"undertale", "wargroove"}
# Undertale's Windows data.win from Steam (version 1.08), the file Archipelago 0.6.8's patch.bsdiff is made for
UNDERTALE_DATA = "b718f8223a5bb31979ffeed10be6140c857b882fc0d0462b89d6287ae38c81c7"
HK_BRANCH = "1.5.78.11833"
# Steam's install folder names (installdir) and display names, for the seed install record
STEAM_NAMES = {"hollowknight": "Hollow Knight", "stardew": "Stardew Valley"}
COMPAT_TOOL = "droiddeck-fex"


class Fail(Exception):
    def __init__(self, code, detail):
        super().__init__(f"{code} {detail}")
        self.code, self.detail = code, detail


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def lock_entries(game):
    out = []
    with open(LOCK, encoding="utf-8") as f:
        for line in f:
            w = line.split()
            if len(w) == 6 and not w[0].startswith("#") and w[0] == game:
                out.append(dict(kind=w[1], name=w[2], version=w[3], sha256=w[4].lower(), url=w[5]))
    return out


# ---- Steam: which library has the game, and its install record

def steam_roots():
    home = os.path.expanduser("~")
    seen, out = set(), []
    for r in (os.path.join(home, ".local/share/Steam"), os.path.join(home, ".steam/steam")):
        if os.path.isdir(r) and os.path.realpath(r) not in seen:
            seen.add(os.path.realpath(r)); out.append(r)
    return out


def libraries():
    libs = []
    for root in steam_roots():
        libs.append(root)
        vdf = os.path.join(root, "steamapps/libraryfolders.vdf")
        try:
            libs += re.findall(r'"path"\s+"([^"]+)"', open(vdf, encoding="utf-8", errors="replace").read())
        except OSError:
            pass
    out, seen = [], set()
    for l in libs:
        if os.path.isdir(os.path.join(l, "steamapps")) and os.path.realpath(l) not in seen:
            seen.add(os.path.realpath(l)); out.append(l)
    return out


def find_install(appid):
    for lib in libraries():
        acf = os.path.join(lib, "steamapps", f"appmanifest_{appid}.acf")
        try:
            text = open(acf, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        val = lambda k: (re.search(rf'"{k}"\s+"([^"]*)"', text) or [None, ""])[1]
        folder = os.path.join(lib, "steamapps/common", val("installdir"))
        if val("installdir") and os.path.isdir(folder):
            return dict(folder=folder, buildid=val("buildid"), branch=val("BetaKey") or "public",
                        state=val("StateFlags"))
    raise Fail("not-installed", appid)


# ---- downloads, checked against the lock

def fetch(entry, cache):
    os.makedirs(cache, exist_ok=True)
    path = os.path.join(cache, f"{entry['name']}-{entry['version']}-{entry['sha256'][:12]}.zip")
    if os.path.isfile(path) and sha256(path) == entry["sha256"]:
        return path
    log(f"== downloading {entry['name']} {entry['version']}: {entry['url']}")
    part = path + ".part"
    try:
        req = urllib.request.Request(entry["url"], headers={"User-Agent": "Droidipelago"})
        with urllib.request.urlopen(req, context=aputil.ssl_context(), timeout=60) as r, open(part, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
    except Exception as e:
        raise Fail("download", f"{entry['name']} ({e})")
    got = sha256(part)
    if got != entry["sha256"]:
        os.remove(part)
        raise Fail("checksum", f"{entry['name']} {got}")
    os.replace(part, path)
    return path


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def unpack(zf, dest, strip=""):
    """Unpacks every file of zf whose name starts with strip into dest (strip removed). A symbolic link
    already at a target (a file of the Steam install) is replaced, never written through."""
    for info in zf.infolist():
        name = info.filename.replace("\\", "/")
        if not name.startswith(strip) or name.endswith("/"):
            continue
        rel = name[len(strip):]
        if not rel or rel.startswith("/") or ".." in rel.split("/"):
            continue
        target = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if os.path.islink(target):
            os.remove(target)
        with zf.open(info) as src, open(target, "wb") as out:
            shutil.copyfileobj(src, out)
        mode = (info.external_attr >> 16) & 0o777
        if mode:
            os.chmod(target, mode | stat.S_IRUSR | stat.S_IWUSR)


def common_top(zf):
    """The one folder every entry of zf is in ("name/"), or "" when the files are at the top."""
    tops = {i.filename.replace("\\", "/").split("/", 1)[0] for i in zf.infolist()}
    files_at_top = any("/" not in i.filename.replace("\\", "/").rstrip("/") and not i.is_dir() for i in zf.infolist())
    return tops.pop() + "/" if len(tops) == 1 and not files_at_top else ""


# ---- the modded copy

def link_copy(src, dst, real, copy_dirs=(), copy_files=()):
    """dst gets a symbolic link to each entry of src, except: the folders in real (relative paths, "" for the
    top) become real folders treated the same way, those in copy_dirs are copied whole, and copy_files are
    copied."""
    def walk(rel):
        here = os.path.join(dst, rel)
        os.makedirs(here, exist_ok=True)
        for name in sorted(os.listdir(os.path.join(src, rel))):
            r = os.path.join(rel, name) if rel else name
            s, d = os.path.join(src, r), os.path.join(dst, r)
            if r in real:
                walk(r)
            elif r in copy_dirs:
                shutil.copytree(s, d, symlinks=True)
            elif r in copy_files:
                shutil.copy2(s, d)
            else:
                os.symlink(s, d)
    walk("")


def unity_version(data_folder):
    """The Unity version a game was built with, from the start of globalgamemanagers."""
    try:
        head = open(os.path.join(data_folder, "globalgamemanagers"), "rb").read(256)
    except OSError:
        return ""
    m = re.search(rb"(\d{4}\.\d+\.\d+[abfp]\d+)", head)
    return m.group(1).decode() if m else ""


def prepare_undertale(work, ap):
    appid, program = GAMES["undertale"]
    inst = find_install(appid)
    data = os.path.join(inst["folder"], "data.win")
    if not os.path.isfile(os.path.join(inst["folder"], program)) or not os.path.isfile(data):
        raise Fail("wrong-build", "no UNDERTALE.exe and data.win (the Linux build?)")
    patch = os.path.join(ap, "worlds", "undertale", "data", "patch.bsdiff")
    dst = os.path.join(work, "undertale")
    stamp = json.dumps(dict(folder=inst["folder"], build=inst["buildid"], data=sha256(data),
                            patch=sha256(patch)), sort_keys=True)
    stamp_file = os.path.join(dst, ".droidipelago-mods")
    if os.path.isfile(stamp_file) and open(stamp_file, encoding="utf-8").read() == stamp:
        log(f"== undertale: patched copy up to date (Steam build {inst['buildid']})")
        print(os.path.join(dst, program))
        return
    if json.loads(stamp)["data"] != UNDERTALE_DATA:
        raise Fail("wrong-build", f"data.win {json.loads(stamp)['data'][:12]} is not the Windows 1.08 one")
    import bsdiff4
    log(f"== undertale: building the patched copy from {inst['folder']} (Steam build {inst['buildid']})")
    shutil.rmtree(dst, ignore_errors=True)
    tmp = dst + ".new"
    shutil.rmtree(tmp, ignore_errors=True)
    link_copy(inst["folder"], tmp, real=set())
    for name in ("data.win", "steam_api.dll"):
        os.remove(os.path.join(tmp, name))
    with open(data, "rb") as f, open(patch, "rb") as p:
        patched = bsdiff4.patch(f.read(), p.read())
    with open(os.path.join(tmp, "data.win"), "wb") as f:
        f.write(patched)
    # The patched game reads which sprites to draw the player with from this file, and stops with "File is not
    # opened for reading" on entering the first room without it (/auto_patch writes the same).
    os.makedirs(os.path.join(tmp, "Custom Sprites"))
    with open(os.path.join(tmp, "Custom Sprites", "Which Character.txt"), "w") as f:
        f.write("// Put the folder name of the sprites you want to play as, make sure it is the only line "
                "other than this one.\nfrisk")
    with open(os.path.join(tmp, ".droidipelago-mods"), "w", encoding="utf-8") as f:
        f.write(stamp)
    os.rename(tmp, dst)
    print(os.path.join(dst, program))


def prepare(game, work):
    appid, program = GAMES[game]
    inst = find_install(appid)
    entries = lock_entries(game)
    if game == "hollowknight":
        uv = unity_version(os.path.join(inst["folder"], "hollow_knight_Data"))
        # 1.5.78.11833 was built with Unity 2020; the later 1.5.12xxx builds with Unity 6, which the Modding
        # API does not support.
        if inst["branch"] != HK_BRANCH and not uv.startswith("2020."):
            raise Fail("wrong-branch", f"{inst['branch']} (Unity {uv or '?'})")
    dst = os.path.join(work, game)
    stamp = json.dumps(dict(folder=inst["folder"], build=inst["buildid"],
                            mods=[(e["name"], e["version"], e["sha256"]) for e in entries]), sort_keys=True)
    stamp_file = os.path.join(dst, ".droidipelago-mods")
    if os.path.isfile(stamp_file) and open(stamp_file, encoding="utf-8").read() == stamp:
        log(f"== {game}: modded copy up to date (Steam build {inst['buildid']})")
        print(os.path.join(dst, program))
        return
    zips = [(e, fetch(e, os.path.join(work, "downloads"))) for e in entries]
    log(f"== {game}: building the modded copy from {inst['folder']} (Steam build {inst['buildid']})")
    shutil.rmtree(dst, ignore_errors=True)
    tmp = dst + ".new"
    shutil.rmtree(tmp, ignore_errors=True)
    if game == "hollowknight":
        link_copy(inst["folder"], tmp, real={"hollow_knight_Data"},
                  copy_dirs={"hollow_knight_Data/Managed"}, copy_files={"hollow_knight.x86_64"})
        managed = os.path.join(tmp, "hollow_knight_Data/Managed")
        for e, path in zips:
            with zipfile.ZipFile(path) as zf:
                if e["kind"] == "api":
                    unpack(zf, managed, common_top(zf))
                    log(f"   Modding API {e['version']}")
                else:
                    unpack(zf, os.path.join(managed, "Mods", e["name"]), common_top(zf))
                    log(f"   {e['name']} {e['version']}")
    else:
        link_copy(inst["folder"], tmp, real=set())
        for e, path in zips:
            with zipfile.ZipFile(path) as zf:
                if e["kind"] == "smapi":
                    # The installer zip holds each system's files as a zip of their own, install.dat. What
                    # the installer would do on Linux: unpack it into the game folder, then copy the game's
                    # deps.json for SMAPI. (Its other step, putting SMAPI's launcher in place of the game's,
                    # is not needed: Droidipelago starts StardewModdingAPI itself.)
                    dat = next(n for n in zf.namelist() if n.endswith("internal/linux/install.dat"))
                    inner = os.path.join(work, "downloads", "smapi-install.dat")
                    with zf.open(dat) as s, open(inner, "wb") as o:
                        shutil.copyfileobj(s, o)
                    with zipfile.ZipFile(inner) as dz:
                        unpack(dz, tmp, common_top(dz))
                    os.remove(inner)
                    shutil.copy2(os.path.join(tmp, "Stardew Valley.deps.json"),
                                 os.path.join(tmp, "StardewModdingAPI.deps.json.new"))
                    os.replace(os.path.join(tmp, "StardewModdingAPI.deps.json.new"),
                               os.path.join(tmp, "StardewModdingAPI.deps.json"))
                    log(f"   SMAPI {e['version']}")
                else:
                    top = common_top(zf)
                    unpack(zf, os.path.join(tmp, "Mods", top.rstrip("/") or e["name"]), top)
                    log(f"   {e['name']} {e['version']}")
        os.chmod(os.path.join(tmp, program), 0o755)
    # Started without the Steam client, a Steam build asks Steam to restart it (SteamAPI_RestartAppIfNecessary)
    # unless steam_appid.txt names the game; with it, the game runs without Steam's overlay and achievements.
    # (SMAPI brings its own.)
    if not os.path.exists(os.path.join(tmp, "steam_appid.txt")):
        with open(os.path.join(tmp, "steam_appid.txt"), "w") as f:
            f.write(appid + "\n")
    with open(os.path.join(tmp, ".droidipelago-mods"), "w", encoding="utf-8") as f:
        f.write(stamp)
    os.rename(tmp, dst)
    print(os.path.join(dst, program))


def prepare_wargroove():
    appid, program = GAMES["wargroove"]
    inst = find_install(appid)
    if not os.path.isfile(os.path.join(inst["folder"], program)):
        raise Fail("wrong-build", f"no {program} (the Linux build?)")
    # The prefix Proton made at the game's first start, in the same library as the game
    lib = os.path.dirname(os.path.dirname(os.path.dirname(inst["folder"])))
    user = os.path.join(lib, "steamapps/compatdata", appid, "pfx/drive_c/users/steamuser")
    if not os.path.isdir(user):
        raise Fail("not-started", user)
    log(f"== wargroove: Steam build {inst['buildid']} in {inst['folder']}")
    print(user)
    print(inst["folder"])


# ---- launch options, in Steam's per-account settings (localconfig.vdf)

def vdf_child(lines, open_at, key):
    """In the block whose "{" is lines[open_at]: the line numbers (key, "{", "}") of its child block key
    (case ignored, as Steam does), or None. Steam writes one key, value or brace per line."""
    depth, n = 0, open_at + 1
    while n < len(lines):
        s = lines[n].strip()
        if s == "{":
            depth += 1
        elif s == "}":
            if depth == 0:
                return None
            depth -= 1
        elif depth == 0 and s.lower() == f'"{key.lower()}"' and n + 1 < len(lines) and lines[n + 1].strip() == "{":
            return n, n + 1, vdf_close(lines, n + 1)
        n += 1
    return None


def vdf_close(lines, open_at):
    depth = 0
    for n in range(open_at, len(lines)):
        s = lines[n].strip()
        if s == "{":
            depth += 1
        elif s == "}":
            depth -= 1
            if depth == 0:
                return n
    raise Fail("steam-layout", "a block is not closed")


def vdf_quote(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def vdf_unquote(text):
    return re.sub(r'\\(.)', r'\1', text)


def set_launch_option(text, appid, option, ours):
    """localconfig.vdf's text with the game's LaunchOptions set to option (the app's block made when missing),
    or None when it already is. Fail player-option when it holds another option that ours() does not claim."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != '"UserLocalConfigStore"' or len(lines) < 2 or lines[1].strip() != "{":
        raise Fail("steam-layout", "localconfig.vdf does not start with UserLocalConfigStore")
    at = 1
    for key in ("Software", "Valve", "Steam", "apps"):
        found = vdf_child(lines, at, key)
        if not found:
            raise Fail("steam-layout", f"localconfig.vdf has no {key} block")
        at = found[1]
    ind = lines[at][:len(lines[at]) - len(lines[at].lstrip())] + "\t"
    app = vdf_child(lines, at, appid)
    if not app:
        lines[at + 1:at + 1] = [f'{ind}"{appid}"', f"{ind}{{", f"{ind}}}"]
        app = (at + 1, at + 2, at + 3)
    ind += "\t"
    old, old_at, depth = None, None, 0
    for n in range(app[1] + 1, app[2]):
        s = lines[n].strip()
        depth += (s == "{") - (s == "}")
        m = re.match(r'"LaunchOptions"\s+"(.*)"$', s, re.I)
        if depth == 0 and m:
            old, old_at = vdf_unquote(m.group(1)), n
    if old == option or (old is None and not option):
        return None
    if old and old.strip() and not ours(old):
        raise Fail("player-option", old)
    new = f'{ind}"LaunchOptions"\t\t{vdf_quote(option)}'
    if old_at is None:
        lines.insert(app[1] + 1, new)
    else:
        lines[old_at] = new
    return "\n".join(lines)


def account_configs():
    """localconfig.vdf of every account that has signed in to Steam on this device."""
    out = []
    for root in steam_roots():
        users = os.path.join(root, "userdata")
        for acct in sorted(os.listdir(users)) if os.path.isdir(users) else ():
            cfg = os.path.join(users, acct, "config/localconfig.vdf")
            if acct.isdigit() and acct != "0" and os.path.isfile(cfg):
                out.append(cfg)
    return out


def launch_option(game, work, option, check=False):
    """With check, only says whether the option is set: "OK launch option already set" or "NEEDED"."""
    appid = GAMES[game][0]
    cfgs = account_configs()
    if not cfgs:
        raise Fail("no-steam", "no userdata/<account>/config/localconfig.vdf")
    ours = lambda o: "steam_wrap.sh" in o
    # Work out every change before writing any, as steam-setup does.
    changes = []
    for cfg in cfgs:
        new = set_launch_option(open(cfg, encoding="utf-8", errors="replace").read(), appid, option, ours)
        if new is not None:
            changes.append((cfg, new))
    if not changes:
        log(f"== Steam already starts {game} ({appid}) with {option}")
        print("OK launch option already set")
        return
    if check:
        print("NEEDED")
        return
    running = steam_running()
    if running:
        raise Fail("steam-running", running)
    log(f"== setting the launch option of {game} ({appid}) to {option}")
    for cfg, new in changes:
        backup(cfg, work)
        write_atomic(cfg, new)
        log(f"   {cfg}")
    print(f"OK launch option set for {len(changes)} Steam account(s)")


# ---- setting Steam up: the compatibility tool, the branch, a seed install (see the top of this file)

def steam_running():
    """The command line of a running Steam client, or None. Steam keeps its pid in ~/.steam/steam.pid; the
    process list is checked as well, for a client started some other way."""
    pat = re.compile(rb"(steamwebhelper|steam\.sh|ubuntu12_32/steam|steamrtarm64/steam|/steam(\s|$))")
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or int(pid) == os.getpid():
            continue
        try:
            cmd = open(f"/proc/{pid}/cmdline", "rb").read().replace(b"\0", b" ")
        except OSError:
            continue
        if pat.search(cmd) and b"steam_mods.py" not in cmd:
            return cmd[:160].decode(errors="replace")
    return None


def write_atomic(path, text):
    with open(path + ".droidipelago-new", "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(path + ".droidipelago-new", path)


def backup(path, work):
    folder = os.path.join(work, "steam-backup")
    os.makedirs(folder, exist_ok=True)
    base = os.path.join(folder, f"{os.path.basename(path)}.{time.strftime('%Y%m%d-%H%M%S')}")
    dst, n = base, 1
    while os.path.exists(dst):                # never overwrite an earlier copy (the first is the player's own)
        dst, n = f"{base}-{n}", n + 1
    shutil.copy2(path, dst)
    log(f"   backed up {path} -> {dst}")


def set_compat_tool(cfg_text, appid):
    """config.vdf with the game mapped to COMPAT_TOOL (any earlier entry for it replaced)."""
    m = re.search(r'\n(\t+)"CompatToolMapping"\n\1\{', cfg_text)
    if not m:
        # No mapping yet at all (no game was ever given a tool): add the section to Valve/Steam's block.
        s = re.search(r'\n(\t+)"Steam"\n\1\{', cfg_text)
        if not s:
            raise Fail("steam-layout", "config.vdf has no Software/Valve/Steam section")
        ind = s.group(1) + "\t"
        cfg_text = cfg_text[:s.end()] + f'\n{ind}"CompatToolMapping"\n{ind}{{\n{ind}}}' + cfg_text[s.end():]
        m = re.search(r'\n(\t+)"CompatToolMapping"\n\1\{', cfg_text)
    ind = m.group(1)
    # the section's end: the first line that is only its own indent and "}"
    end = cfg_text.find(f"\n{ind}}}", m.end())
    if end < 0:
        raise Fail("steam-layout", "CompatToolMapping is not closed")
    body = cfg_text[m.end():end]
    body = re.sub(r'\n%s\t"%s"\n%s\t\{\n.*?\n%s\t\}' % (ind, appid, ind, ind), "", body, flags=re.S)
    e = ind + "\t"
    entry = (f'\n{e}"{appid}"\n{e}{{\n{e}\t"name"\t\t"{COMPAT_TOOL}"\n{e}\t"config"\t\t""\n'
             f'{e}\t"priority"\t\t"250"\n{e}}}')
    return cfg_text[:m.end()] + entry + body + cfg_text[end:]


def set_manifest_keys(acf_text, branch):
    """An install record with AutoUpdateBehavior 2 and, when branch is set, UserConfig's BetaKey = branch."""
    top = re.compile(r'\n\t"AutoUpdateBehavior"\t\t"[^"]*"')
    if top.search(acf_text):
        acf_text = top.sub('\n\t"AutoUpdateBehavior"\t\t"2"', acf_text)
    elif '\n\t"UserConfig"' in acf_text:
        acf_text = acf_text.replace('\n\t"UserConfig"', '\n\t"AutoUpdateBehavior"\t\t"2"\n\t"UserConfig"', 1)
    else:
        raise Fail("steam-layout", "install record has no UserConfig")
    if branch:
        m = re.search(r'(\n\t"UserConfig"\n\t\{)(.*?)(\n\t\})', acf_text, re.S)
        if not m:
            raise Fail("steam-layout", "install record's UserConfig is not as expected")
        body = re.sub(r'\n\t\t"BetaKey"\t\t"[^"]*"', "", m.group(2)) + f'\n\t\t"BetaKey"\t\t"{branch}"'
        acf_text = acf_text[:m.start(2)] + body + acf_text[m.end(2):]
    return acf_text


def steam_language(root):
    try:
        text = open(os.path.join(root, "registry.vdf"), encoding="utf-8", errors="replace").read()
        m = re.search(r'"language"\s+"([a-z_]+)"', text)
        return m.group(1) if m else "english"
    except OSError:
        return "english"


def seed_manifest(appid, game, language):
    lines = ['"AppState"', "{", f'\t"appid"\t\t"{appid}"', '\t"Universe"\t\t"1"',
             f'\t"name"\t\t"{STEAM_NAMES[game]}"', '\t"StateFlags"\t\t"1026"',
             f'\t"installdir"\t\t"{STEAM_NAMES[game]}"', '\t"AutoUpdateBehavior"\t\t"2"',
             '\t"UserConfig"', "\t{", f'\t\t"language"\t\t"{language}"']
    if game == "hollowknight":
        lines.append(f'\t\t"BetaKey"\t\t"{HK_BRANCH}"')
    return "\n".join(lines + ["\t}", "}", ""])


def steam_setup(game, work):
    appid = GAMES[game][0]
    running = steam_running()
    if running:
        raise Fail("steam-running", running)
    roots = steam_roots()
    cfg = os.path.join(roots[0], "config/config.vdf") if roots else ""
    if not cfg or not os.path.isfile(cfg):
        raise Fail("no-steam", cfg or "no Steam folder")
    branch = HK_BRANCH if game == "hollowknight" else ""
    try:
        inst = find_install(appid)
    except Fail:
        inst = None
    # Work out every change before writing any, so a layout problem leaves both files as they were.
    new_cfg = set_compat_tool(open(cfg, encoding="utf-8", errors="replace").read(), appid)
    # (a game file can name a library on an SD card; the seed goes to Steam's own folder, internal storage)
    if inst:
        acf = next(os.path.join(l, "steamapps", f"appmanifest_{appid}.acf") for l in libraries()
                   if os.path.isfile(os.path.join(l, "steamapps", f"appmanifest_{appid}.acf")))
        new_acf = set_manifest_keys(open(acf, encoding="utf-8", errors="replace").read(), branch)
        what = (f"{STEAM_NAMES[game]} switched to branch {branch}" if branch
                else f"{STEAM_NAMES[game]} set to the Linux build")
    else:
        acf = os.path.join(roots[0], "steamapps", f"appmanifest_{appid}.acf")
        new_acf = seed_manifest(appid, game, steam_language(roots[0]))
        what = f"{STEAM_NAMES[game]} queued for install" + (f" on branch {branch}" if branch else "")
    old_cfg = open(cfg, encoding="utf-8", errors="replace").read()
    old_acf = open(acf, encoding="utf-8", errors="replace").read() if os.path.isfile(acf) else None
    if new_cfg == old_cfg and new_acf == old_acf:
        log(f"== Steam is already set up for {STEAM_NAMES[game]} ({appid})")
        print(f"OK {what}")
        return
    log(f"== setting Steam up for {STEAM_NAMES[game]} ({appid})")
    backup(cfg, work)
    if os.path.isfile(acf):
        backup(acf, work)
    write_atomic(cfg, new_cfg)
    log(f"   {cfg}: {appid} runs with {COMPAT_TOOL}")
    os.makedirs(os.path.dirname(acf), exist_ok=True)
    write_atomic(acf, new_acf)
    log(f"   {acf}: {what}")
    print(f"OK {what}")


# ---- Hollow Knight's connection settings

split_server = aputil.split_server


def hk_settings(server, slot, password=""):
    """Fills in the Archipelago mod's menu (Server URL, Port, Slot Name, Password) for a new save, through its
    global settings file. The mod keeps a save's own details in the save, so this changes only what a new
    save starts with. (The mod blanks the password in this file itself when it saves it.)"""
    folder = os.path.expanduser("~/.config/unity3d/Team Cherry/Hollow Knight")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "ArchipelagoMod.GlobalSettings.json")
    try:
        data = json.load(open(path, encoding="utf-8-sig"))
    except (OSError, ValueError):
        data = {}
    host, port = split_server(server)
    d = data.setdefault("MenuConnectionDetails", {})
    d.update(ServerUrl=host, ServerPort=port, SlotName=slot, ServerPassword=password or None)
    data.setdefault("EnableGifting", True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(path + ".tmp", path)
    log(f"== Hollow Knight: menu filled in for {slot} at {host}:{port}")


def main(argv):
    try:
        if len(argv) >= 4 and argv[0] == "prepare" and argv[1] == "undertale":
            prepare_undertale(argv[2], argv[3])
        elif len(argv) >= 2 and argv[0] == "prepare" and argv[1] == "wargroove":
            prepare_wargroove()
        elif len(argv) >= 3 and argv[0] == "prepare" and argv[1] in GAMES and argv[1] not in PROTON_GAMES:
            prepare(argv[1], argv[2])
        elif len(argv) >= 3 and argv[0] == "steam-setup" and argv[1] in GAMES and argv[1] not in PROTON_GAMES:
            steam_setup(argv[1], argv[2])
        elif len(argv) >= 4 and argv[0] == "launch-option" and argv[1] == "wargroove":
            launch_option(argv[1], argv[2], argv[3], argv[4:5] == ["check"])
        elif len(argv) >= 3 and argv[0] == "hk-settings":
            hk_settings(*argv[1:4])
        else:
            print(__doc__, file=sys.stderr)
            return 1
    except Fail as e:
        print(f"ERROR {e.code} {e.detail}")
        return 2
    except Exception as e:           # a bug here: say so on the launcher's message, the details go to the log
        traceback.print_exc()
        print(f"ERROR internal {type(e).__name__}: {e} (a fault in Droidipelago itself; please report it with "
              "this game's logs folder)")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
