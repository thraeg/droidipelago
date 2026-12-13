"""Steam on the handheld, for pcgame.py: finds the player's installed games, sets Steam up for one, fetches pinned files
and makes a game's modded copy. What is particular to one game is in its recipe (recipe.py), not here.

The copy is a folder of symbolic links to the Steam install, with real copies of only what the mods change. So Steam's
own install stays as Steam left it: playing the game from Steam is still the unmodded game, a Steam update or "Verify
integrity" cannot break the mods, and the mod versions stay the pinned ones.

launch_option writes a game's launch option into Steam's per-account settings
(userdata/<account>/config/localconfig.vdf, for every account that has signed in on this device), with Steam closed and
the file backed up first. steam_setup writes into Steam's own files what the player would otherwise choose by hand, so
that Steam downloads the right build by itself at its next start (pcgame.py asks first: these are the player's settings):
  - config/config.vdf, CompatToolMapping: the game runs with "Linux x86 (FEX)" (internal name droiddeck-fex), so Steam
    downloads the Linux build; for a game's Windows build, that entry is taken out again (DroidDeck's Proton is the default);
  - not installed: a seed install record, steamapps/appmanifest_<appid>.acf, that tells Steam the game is to be installed
    (StateFlags 1026) with high priority (AutoUpdateBehavior 2), on the branch the mods need;
  - installed on the wrong branch: BetaKey and AutoUpdateBehavior 2 in its install record (without the priority, Steam
    schedules the switch days later). The branch "public" is the game's normal version: BetaKey is taken out.
Both files are backed up first into <work folder>/steam-backup. Tested on DroidDeck's Steam (docs/PC-GAMES.md); neither
file is a documented interface.

Fail carries a code and a detail:
  not-installed   the game is in no Steam library on this device
  download        a file could not be downloaded (no network?)
  checksum        a download did not match its sha256
  player-option   the player has a launch option of their own for the game; nothing was changed
  steam-running   Steam is open (it rewrites its settings when it closes, undoing the change)
  no-steam        Steam has not been set up on this device (never opened or signed in)
  steam-layout    a Steam file is not laid out as expected; nothing was changed
"""
import hashlib
import os
import re
import shutil
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # (helpers run with -I)
import aputil  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LOCK = os.path.join(HERE, "community", "steam_mods.lock")     # the community snapshot (its own layer)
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
    path = os.path.join(cache, re.sub(r"[^A-Za-z0-9._+-]", "_", f"{entry['name']}-{entry['version']}-{entry['sha256'][:12]}.zip"))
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


def launch_option(appid, work, option, check=False):
    """Sets a game's launch option for every account, and says what was done. With check, only says whether it is set:
    "OK launch option already set" or "NEEDED"."""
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
        log(f"== Steam already starts {appid} with {option}")
        return "OK launch option already set"
    if check:
        return "NEEDED"
    running = steam_running()
    if running:
        raise Fail("steam-running", running)
    log(f"== setting the launch option of {appid} to {option}")
    for cfg, new in changes:
        backup(cfg, work)
        write_atomic(cfg, new)
        log(f"   {cfg}")
    return f"OK launch option set for {len(changes)} Steam account(s)"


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
        if pat.search(cmd) and b"pcgame.py" not in cmd:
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


def unset_compat_tool(cfg_text, appid):
    """config.vdf without the game's COMPAT_TOOL entry, so that Steam takes the Windows build again. Another tool the player
    chose for it (a Proton) stays."""
    m = re.search(r'\n(\t+)"CompatToolMapping"\n\1\{', cfg_text)
    if not m:
        return cfg_text
    ind = m.group(1)
    end = cfg_text.find(f"\n{ind}}}", m.end())
    if end < 0:
        raise Fail("steam-layout", "CompatToolMapping is not closed")
    body = re.sub(r'\n%s\t"%s"\n%s\t\{\n(.*?)\n%s\t\}' % (ind, appid, ind, ind),
                  lambda e: "" if f'"{COMPAT_TOOL}"' in e.group(1) else e.group(0), cfg_text[m.end():end], flags=re.S)
    return cfg_text[:m.end()] + body + cfg_text[end:]


def set_manifest_keys(acf_text, branch):
    """An install record with AutoUpdateBehavior 2 and, when branch is set, UserConfig's BetaKey = branch ("public": none)."""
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
        body = re.sub(r'\n\t\t"BetaKey"\t\t"[^"]*"', "", m.group(2))
        if branch != "public":
            body += f'\n\t\t"BetaKey"\t\t"{branch}"'
        acf_text = acf_text[:m.start(2)] + body + acf_text[m.end(2):]
    return acf_text


def steam_language(root):
    try:
        text = open(os.path.join(root, "registry.vdf"), encoding="utf-8", errors="replace").read()
        m = re.search(r'"language"\s+"([a-z_]+)"', text)
        return m.group(1) if m else "english"
    except OSError:
        return "english"


def seed_manifest(appid, folder, branch, language):
    lines = ['"AppState"', "{", f'\t"appid"\t\t"{appid}"', '\t"Universe"\t\t"1"',
             f'\t"name"\t\t"{folder}"', '\t"StateFlags"\t\t"1026"',
             f'\t"installdir"\t\t"{folder}"', '\t"AutoUpdateBehavior"\t\t"2"',
             '\t"UserConfig"', "\t{", f'\t\t"language"\t\t"{language}"']
    if branch and branch != "public":
        lines.append(f'\t\t"BetaKey"\t\t"{branch}"')
    return "\n".join(lines + ["\t}", "}", ""])


def steam_setup(appid, folder, branch, work, windows=False):
    """Sets Steam up to download the Linux (or Windows) build of a game (see the top of this file), on branch when that is not "".
    folder is the game's folder name in steamapps/common. Returns what was done."""
    running = steam_running()
    if running:
        raise Fail("steam-running", running)
    roots = steam_roots()
    cfg = os.path.join(roots[0], "config/config.vdf") if roots else ""
    if not cfg or not os.path.isfile(cfg):
        raise Fail("no-steam", cfg or "no Steam folder")
    try:
        inst = find_install(appid)
    except Fail:
        inst = None
    # Work out every change before writing any, so a layout problem leaves both files as they were.
    new_cfg = (unset_compat_tool if windows else set_compat_tool)(open(cfg, encoding="utf-8", errors="replace").read(), appid)
    # (a game file can name a library on an SD card; the seed goes to Steam's own folder, internal storage)
    if inst:
        acf = next(os.path.join(l, "steamapps", f"appmanifest_{appid}.acf") for l in libraries()
                   if os.path.isfile(os.path.join(l, "steamapps", f"appmanifest_{appid}.acf")))
        new_acf = set_manifest_keys(open(acf, encoding="utf-8", errors="replace").read(), branch)
        what = (f"{folder} switched to branch {branch}" if branch
                else f"{folder} set to the {'Windows' if windows else 'Linux'} build")
    else:
        acf = os.path.join(roots[0], "steamapps", f"appmanifest_{appid}.acf")
        new_acf = seed_manifest(appid, folder, branch, steam_language(roots[0]))
        what = f"{folder} queued for install" + (f" on branch {branch}" if branch else "")
    old_cfg = open(cfg, encoding="utf-8", errors="replace").read()
    old_acf = open(acf, encoding="utf-8", errors="replace").read() if os.path.isfile(acf) else None
    if new_cfg == old_cfg and new_acf == old_acf:
        log(f"== Steam is already set up for {folder} ({appid})")
        return f"OK {what}"
    log(f"== setting Steam up for {folder} ({appid})")
    if new_cfg != old_cfg:
        backup(cfg, work)
    if old_acf is not None:
        backup(acf, work)
    if new_cfg != old_cfg:
        write_atomic(cfg, new_cfg)
        log(f"   {cfg}: {appid} runs with {'the default Proton' if windows else COMPAT_TOOL}")
    os.makedirs(os.path.dirname(acf), exist_ok=True)
    write_atomic(acf, new_acf)
    log(f"   {acf}: {what}")
    return f"OK {what}"
