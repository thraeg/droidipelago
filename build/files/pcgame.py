"""Carries out the game recipes (recipe.py; docs/RECIPES.md) for launch.sh: which recipe a GAME= line means, the game's
files, its modded copy, its settings, and the command that starts it.

usage: pcgame.py find <answer file> <GAME= value>       which recipe, what it needs, what is missing. Changes nothing.
       pcgame.py prepare <answer file> <GAME= value> [--check] [--answer <question>=yes|no]...
                                                        everything up to the start; run again with the player's answer
                                                        after a question
The launcher's own facts come in the environment: PCG_APP (the runtime), PCG_SHARED (the player's folder), PCG_DATA (this
game file's folder), PCG_BASE (archipelago-android), PCG_FILE (the game file), PCG_ROM (its ROM= line), PCG_NAME (its logs'
name), PCG_SERVER, PCG_SLOT, PCG_PASSWORD, STEAM_SETUP.

The answer file holds key, value, key, value, ... each ended by a NUL byte; launch.sh reads it into variables it has
named itself and never runs any of it. Keys: ID TITLE KIND MEMORY PARTS CLIENT COMPONENT APPID DATA PROGRAM FOLDER WAIT
ONE_CORE STRICT USER GAMEDIR TELL; ARG and ENV (repeated); STOP (a message that ends the start) with STOP_TITLE and
STOP_OK (it is not a failure); ASK (a question) with ASK_ID. What was done goes to standard output, for the log.
"""
import fnmatch
import json
import os
import re
import shutil
import stat
import sys
import tarfile
import time
import traceback
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # (helpers run with -I)
import aputil  # noqa: E402
import recipe as rc  # noqa: E402
import steam_mods as sm  # noqa: E402

DEFAULT_MEMORY_MB = 1000
STAMP = ".droidipelago-mods"
AGAIN = "Then start this game file again."


class Stop(Exception):
    """The start ends here, with a full-screen message."""

    def __init__(self, text, title="", ok=False):
        super().__init__(text)
        self.text, self.title, self.ok = text, title, ok


class Ask(Exception):
    """The player has to say yes or no first."""

    def __init__(self, ident, text):
        super().__init__(text)
        self.ident, self.text = ident, text


def env(name):
    return os.environ.get("PCG_" + name, "")


def say(text):
    print("== " + text, flush=True)


def path_of(base, rel):
    return os.path.join(base, *rel.split("/")) if rel else base


def any_case(folder, name, want):
    """The entry of folder called name in any upper or lower case, if want(path) is true."""
    try:
        names = os.listdir(folder)
    except OSError:
        return None
    for n in sorted(names, key=lambda x: (x != name, x)):         # (the exact name first)
        if n.lower() == name.lower() and want(os.path.join(folder, n)):
            return os.path.join(folder, n)
    return None


# ---------------------------------------------------------------- one start of one game

class Game:
    def __init__(self, value, answers=None, check=False):
        self.app, self.shared, self.data, self.base = env("APP"), env("SHARED"), env("DATA"), env("BASE")
        self.answers, self.check = answers or {}, check
        self.out, self.notes = [], []
        self.value = value
        own = os.path.join(self.shared, "recipes") if self.shared else ""
        shipped = os.path.join(self.app, "recipes")
        found = rc.find(value, own, shipped)
        if not found:
            raise Stop(self.unknown(own, shipped))
        self.id, path, self.whose = found
        try:
            self.r = rc.Recipe(path, trusted=self.whose == "shipped")
        except rc.Problems as e:
            lines = "\n".join(f"- line {n}: {t}" if n else f"- {t}" for n, t in e.items[:5])
            more = f"\n(and {len(e.items) - 5} more)" if len(e.items) > 5 else ""
            raise Stop(f"The recipe {os.path.basename(path)} in Droidipelago/recipes has something to fix:\n\n{lines}{more}"
                       if self.whose == "own" else f"Droidipelago's recipe for this game is damaged ({self.id}).\n\n{lines}")
        self.title, self.kind = self.r.name, self.r.kind
        if rc.not_yet(self.r, self.whose == "shipped"):
            raise Stop(f"{self.title} cannot be started from its recipe, {os.path.basename(path)}: {rc.NO_DOWNLOADS}")
        self.steam = self.r.get("steam") or {}
        self.start = self.r.get("start") or {}
        self.needed = self.copy = self.gamedir = self.user = self.program = ""

    def unknown(self, own, shipped):
        games = {}
        for folder in (shipped, own):
            for gid, path in (rc.recipe_files(folder) if folder else {}).items():
                games[gid] = rc.quick(path)[0] or gid
        listed = ", ".join(f"{name} (GAME={gid})" for gid, name in sorted(games.items(), key=lambda x: x[1].lower()))
        return (f"GAME={self.value} is not a game Droidipelago can start this way. The games that use a GAME= line are: {listed}."
                "\n\nOther PC games need a recipe: a text file named after the game, in the Droidipelago/recipes folder. "
                "README.txt there says how.")

    def put(self, key, value):
        self.out.append((key, str(value)))

    def note(self, text):
        self.notes.append(text)
        say(text)

    @property
    def client(self):
        c = self.r.get("client")
        return "component" if isinstance(c, rc.Map) else str(c or "text")

    # ---- find: nothing is changed
    def find(self):
        self.put("ID", self.id)
        self.put("TITLE", self.title)
        self.put("KIND", self.kind)
        self.put("MEMORY", self.r.get("memory_mb", DEFAULT_MEMORY_MB))
        self.put("PARTS", " ".join(rc.list_of(self.r.tree, "parts")))
        self.put("CLIENT", self.client)
        if self.client == "component":
            self.put("COMPONENT", self.r.get("client")["component"])
        self.put("APPID", self.steam.get("app_id", ""))
        say(f"recipe {self.id} ({'your own, from Droidipelago/recipes' if self.whose == 'own' else 'from Droidipelago'}): "
            f"{self.title}, {rc.KINDS[self.kind]}")
        self.in_droiddeck()
        self.find_needed()
        if self.needed:
            self.put("DATA", self.needed)

    def in_droiddeck(self):
        """The Steam kinds need something only DroidDeck has."""
        t = self.title
        old = "(If you did, your DroidDeck is too old for this: update it.)"
        if self.kind == "steam-linux" and not tool("droiddeck-fex"):
            raise Stop(f"{t} is a Steam game: Droidipelago starts it inside DroidDeck, from your own copy installed by Steam there. "
                       "Start Droidipelago from DroidDeck to play it.")
        request = os.environ.get("AP_PROTON_REQ", "")
        if self.kind == "steam-windows" and not (os.environ.get("AP_PROTON_PID") and request and os.path.isdir(request)):
            raise Stop(f"{t} is a Steam game for Windows: Droidipelago starts it inside DroidDeck, from your own copy installed by "
                       f"Steam there. Start Droidipelago from DroidDeck to play it. {old}")
        if self.kind == "steam-starts" and not (tool("droiddeck-steam-launch") and os.environ.get("DD_LAUNCH_DIR")):
            raise Stop(f"{t} is a Steam game for Windows: Droidipelago starts it through DroidDeck's Steam, from your own copy "
                       f"installed there. Start Droidipelago from DroidDeck to play it. {old}")

    def find_needed(self):
        """The file or folder the player copies in (needs:), in any upper or lower case. ROM= names another."""
        needs = self.r.get("needs")
        if not needs:
            return
        folder = "folder" in needs
        want = env("ROM") or str(needs["folder" if folder else "file"])
        want = os.path.basename(want.replace("\\", "/").rstrip("/")) or want
        roms = os.path.join(self.shared, "roms")
        places = [roms, self.shared]
        if "also_look_in" in needs:
            sub = any_case(roms, str(needs["also_look_in"]), os.path.isdir)
            places[:0] = [sub] if sub else []
        inside = rc.list_of(needs, "must_have")

        def good(p):
            return (os.path.isdir(p) and all(any_case(p, str(x), os.path.exists) for x in inside)) if folder else os.path.isfile(p)
        for place in places:
            self.needed = any_case(place, want, good) or ""
            if self.needed:
                return
        raise Stop(rc.fill(str(needs["message"]), {"wanted": want}))

    # ---- prepare
    def prepare(self):
        self.in_droiddeck()
        self.find_needed()
        self.ask_once()
        getattr(self, "prepare_" + self.kind.replace("-", "_"))()
        self.own = os.path.join(self.data, str(self.start.get("folder", "game")))
        if not self.check:
            os.makedirs(self.own, exist_ok=True)
        if self.kind == "steam-starts":
            self.put("USER", self.user)
            self.put("GAMEDIR", self.gamedir)
            self.put("TELL", self.r.get("tell_player", ""))
            return
        self.values = self.room_values()
        for step in self.r.get("files") or []:
            self.step(step)
        self.command()

    def ask_once(self):
        """A recipe that did not come with Droidipelago: say what it does, and start only after a yes. The yes is kept for
        exactly this file (its checksum), on internal storage, where a file put in the Droidipelago folder cannot fake it."""
        if self.whose != "own":
            return
        listed = os.path.join(self.base, "recipes-allowed.txt")
        try:
            with open(listed, encoding="utf-8") as f:
                if any(line.split()[:1] == [self.r.sha256] for line in f):
                    return
        except OSError:
            pass
        answer = self.answers.get("recipe")
        if answer == "no":
            raise Stop(f"{self.title} was not started: its recipe was not allowed to run. Start this game file again to be asked again.",
                       "Nothing was changed")
        if answer != "yes":
            does = "\n".join("- " + s for s in rc.what_it_does(self.r))
            raise Ask("recipe", f"{self.title} uses a recipe that did not come with Droidipelago: {os.path.basename(self.r.path)}\n\n"
                      f"{does}\n\nNobody at Droidipelago has checked it. A game or mod it starts can do anything a program in "
                      "DroidDeck can do, with the files DroidDeck can reach. Go on only if you trust where the recipe came from."
                      "\n\nUse this recipe?")
        os.makedirs(self.base, exist_ok=True)
        with open(listed, "a", encoding="utf-8") as f:
            f.write(f"{self.r.sha256} {self.id} {time.strftime('%Y-%m-%d')}\n")
        say("the player allowed this recipe")

    def prepare_bundled(self):
        self.program = path_of(self.app, str(self.r.get("program")))
        self.gamedir = os.path.dirname(self.program)
        if not os.path.isfile(self.program):
            raise Stop(f"{self.title} is not in this copy of Droidipelago's runtime. Download Droidipelago again (a newer version) and "
                       "replace the whole Droidipelago folder, keeping your own patches and roms folders.")

    def prepare_archipelago(self):
        pass

    def prepare_linux_download(self):
        work = os.path.join(self.base, "games")
        self.copy = os.path.join(work, self.id)
        d = self.r.get("download")
        if d:
            what = dict(name=self.id, version=str(d.get("version", "")), sha256=str(d["sha256"]).lower(), url=str(d["url"]))
            stamp = what["sha256"]
        else:
            st = os.stat(self.needed)
            what, stamp = None, f"{os.path.basename(self.needed)} {st.st_size} {int(st.st_mtime)}"

        def start(tmp):
            os.makedirs(tmp)
            unpack_archive(self.fetch(what, work) if what else self.needed, tmp)
        self.build(start, stamp, work)
        self.program = path_of(self.copy, str(self.r.get("program")))
        self.look(str(self.r.get("program")))

    def prepare_steam_linux(self):
        self.steam_copy()

    def prepare_steam_windows(self):
        self.steam_copy()
        # Steam's Wine prefix for the game (droiddeck-proton-run --prefix <app id> uses this folder); Proton's user is
        # always steamuser.
        root = os.environ.get("STEAM_COMPAT_CLIENT_INSTALL_PATH") or os.path.expanduser("~/.local/share/Steam")
        self.user = os.path.join(root, "steamapps/compatdata", str(self.steam["app_id"]), "pfx/drive_c/users/steamuser")
        self.put("USER", self.user)

    def steam_copy(self):
        work = os.path.join(self.base, "steam")
        inst = self.install(work)
        self.copy = os.path.join(work, self.id)
        patches = [(p, os.path.join(self.app, "archipelago/worlds", *str(p["with"]).split("/"))) for p in self.r.get("patches") or []]
        for p, f in patches:
            if not os.path.isfile(f):
                raise Stop(f"The patch {p['with']} for {self.title} is not in this copy of Archipelago. Download Droidipelago again (a "
                           "newer version).")
        stamp = json.dumps([inst["folder"], inst["buildid"], [sm.sha256(f) for _, f in patches]])

        def start(tmp):
            originals = []
            for p, f in patches:                       # (before anything is copied)
                src = path_of(inst["folder"], str(p["file"]))
                if not os.path.isfile(src) or sm.sha256(src) != str(p["original_sha256"]).lower():
                    self.wrong_build(f"({p['file']} is not the file the patch is made for)")
                originals.append(src)
            whole = [str(x) for x in rc.list_of(self.r.tree, "copy_whole")]
            program = str(self.steam["program"])
            if self.kind == "steam-linux" and program not in whole and os.path.isfile(path_of(inst["folder"], program)):
                whole.append(program)                  # (a linked program would look for its data in Steam's install)
            real = {"/".join(w.split("/")[:n]) for w in whole for n in range(1, w.count("/") + 1)}
            dirs = {w for w in whole if os.path.isdir(path_of(inst["folder"], w))}
            sm.link_copy(inst["folder"], tmp, real, dirs, set(whole) - dirs)
            for (p, f), src in zip(patches, originals):
                import bsdiff4
                with open(src, "rb") as a, open(f, "rb") as b:
                    write_real(tmp, str(p["file"]), bsdiff4.patch(a.read(), b.read()))
        self.build(start, stamp, work, f" from Steam build {inst['buildid']}")
        self.program = path_of(self.copy, str(self.steam["program"]))
        self.look(str(self.steam["program"]))

    def build(self, start, stamp, work, where=""):
        """The game's own copy in self.copy: start(tmp) makes it, then the recipe's mods and changes go in. Kept until what it
        is made from changes. It appears under its name only when it is complete."""
        t = self.r.tree
        program = str(self.r.get("program") or self.steam.get("program"))
        parts = {k: t[k] for k in ("mods", "copy_whole", "copy_files", "remove", "patches") if k in t}
        mods = [(m, self.mod_source(m)) for m in self.r.get("mods") or []]
        stamp = json.dumps([stamp, program, parts, [src for _, src in mods]], sort_keys=True)
        try:
            with open(os.path.join(self.copy, STAMP), encoding="utf-8") as f:
                if f.read() == stamp:
                    self.note(f"{self.title}: its copy is up to date")
                    return
        except OSError:
            pass
        archives = [(m, src, self.fetch(src, work)) for m, src in mods]
        self.note(f"{self.title}: building its copy{where}")
        tmp = self.copy + ".new"
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(work, exist_ok=True)
        start(tmp)
        for m, src, archive in archives:
            into = str(m.get("into", "")).rstrip("/")
            with opened(archive, str(m["archive_inside"]) if "archive_inside" in m else "", self.title) as zf:
                top = sm.common_top(zf)
                if rc.is_yes(m.get("keep_top_folder")):
                    into = "/".join(x for x in (into, top.rstrip("/") or src["name"]) if x)
                unpack_zip(zf, tmp, into, top)
            self.note(f"   {src['name']} {src['version']}".rstrip())
        for pair in self.r.get("copy_files") or []:
            src = path_of(tmp, str(pair["from"]))
            if not os.path.isfile(src):
                raise Stop(f"The recipe's copy_files names {pair['from']}, which is not in {self.title}'s folder.")
            with open(src, "rb") as f:
                write_real(tmp, str(pair["to"]), f.read())
        for name in rc.list_of(t, "remove"):
            make_real(tmp, os.path.dirname(str(name)))
            p = path_of(tmp, str(name))
            if os.path.islink(p) or os.path.isfile(p):
                os.remove(p)
            elif os.path.isdir(p):
                shutil.rmtree(p)
        if not os.path.isfile(path_of(tmp, program)):
            raise Stop(f"The copy of {self.title} has no program named {program}.")
        if self.kind != "steam-windows" and not os.path.islink(path_of(tmp, program)):
            os.chmod(path_of(tmp, program), 0o755)
        # Started without the Steam client, a Steam build asks Steam to restart it (SteamAPI_RestartAppIfNecessary) unless
        # steam_appid.txt names the game; with it, the game runs without Steam's overlay and achievements.
        if self.kind == "steam-linux" and not os.path.exists(os.path.join(tmp, "steam_appid.txt")):
            write_real(tmp, "steam_appid.txt", (str(self.steam["app_id"]) + "\n").encode())
        for pattern in rc.list_of(t, "keep_files"):
            for rel in matching(self.copy, str(pattern).split("/")):
                with open(path_of(self.copy, rel), "rb") as f:
                    write_real(tmp, rel, f.read())
                self.note(f"   kept {rel}")
        write_real(tmp, STAMP, stamp.encode())
        shutil.rmtree(self.copy, ignore_errors=True)
        os.rename(tmp, self.copy)

    def mod_source(self, m):
        if "pinned" in m:
            for e in sm.lock_entries(self.id):
                if e["name"] == str(m["pinned"]):
                    return dict(name=e["name"], version=e["version"], sha256=e["sha256"], url=e["url"])
            raise Stop(f"Droidipelago's list of mods has no {m['pinned']} for {self.title}. Download Droidipelago again (a newer version).")
        return dict(name=str(m["name"]), version=str(m.get("version", "")), sha256=str(m["sha256"]).lower(), url=str(m["url"]))

    def fetch(self, src, work):
        shipped = self.whose == "shipped"
        try:
            return sm.fetch(src, os.path.join(work, "downloads"))
        except sm.Fail as e:
            if e.code == "checksum":
                raise Stop(f"A downloaded file for {self.title} was not the one {'Droidipelago' if shipped else 'its recipe'} expects, so it "
                           "was not used. Start the game file again; if this keeps happening, "
                           + ("download a newer Droidipelago." if shipped else "the recipe needs to be changed (its sha256: line).")
                           + f"\n\n{e.detail}")
            raise Stop(f"The {self.title} {'mods' if self.r.get('mods') else 'files'} could not be downloaded. They come from their "
                       "projects' own pages the first time, so the device needs the internet once. Check the connection and start the "
                       f"game file again.\n\n{e.detail}")

    # ---- Steam: is the game there, in the right version?
    def install(self, work):
        t, steam = self.title, self.steam
        try:
            inst = sm.find_install(str(steam["app_id"]))
        except sm.Fail:
            if self.kind == "steam-linux":
                self.offer_setup(work, "install")
                raise Stop(f"{t} is not installed in DroidDeck's Steam on this device. In DroidDeck, open Steam, install {t} from your "
                           "library (on internal storage) and set it to run with \"Linux x86 (FEX)\" (Properties, Compatibility). " + AGAIN)
            raise Stop(f"{t} is not installed in DroidDeck's Steam on this device. In DroidDeck, open Steam, install {t} from your library "
                       "(on internal storage), start it once from Steam to its first screen, then close it and Steam. " + AGAIN)
        self.note(f"{t}: Steam build {inst['buildid']}, branch {inst['branch']}")
        branch = str(steam.get("branch", ""))
        if branch and inst["branch"] != branch:
            unity = sm.unity_version(path_of(inst["folder"], str(steam.get("unity_data", ""))))
            if not ("or_unity" in steam and unity.startswith(str(steam["or_unity"]))):
                self.offer_setup(work, "switch")
                raise Stop(f"{t}'s Archipelago mods need the game's {branch} version, which Steam offers as a beta. In DroidDeck's Steam: "
                           f"{t}, Properties, Betas, choose \"{steam.get('branch_name', branch)}\" and let Steam download it. " + AGAIN)
        have = [str(x) for x in rc.list_of(steam, "must_have")]
        if not self.r.get("mods"):                       # (a mod can bring the program)
            have.append(str(steam["program"]))
        for f in have:
            if not os.path.exists(path_of(inst["folder"], f)):
                self.wrong_build(f"(no {f})")
        self.gamedir = inst["folder"]
        return inst

    def wrong_build(self, detail):
        t = self.title
        version = f" ({self.steam['version']})" if "version" in self.steam else ""
        linux = self.kind == "steam-linux"
        raise Stop(f"Droidipelago needs the {'Linux' if linux else 'Windows'} version of {t}{version}, and this is not it. In DroidDeck's "
                   f"Steam: {t}, Properties, Compatibility: "
                   + ("choose \"Linux x86 (FEX)\"" if linux else "leave it on DroidDeck's Proton (not \"Linux x86 (FEX)\")")
                   + f", and let Steam download that version. {AGAIN}\n\n{detail}")

    def offer_setup(self, work, what):
        """Offers to set Steam up so that it downloads the right build by itself (steam_mods.steam_setup): these are the
        player's own Steam settings, so only after a yes. STEAM_SETUP=0 in settings.conf turns the offer off."""
        t, branch, folder = self.title, str(self.steam.get("branch", "")), str(self.steam.get("folder", ""))
        answer = self.answers.get("steam-setup")
        if os.environ.get("STEAM_SETUP", "1") == "0" or answer == "no" or not folder:
            return
        if answer != "yes":
            changes = f"This changes {t}'s settings in your Steam (a copy of the old ones is kept)."
            if what == "install":
                raise Ask("steam-setup", f"{t} is not installed in DroidDeck's Steam on this device.\n\nDroidipelago can set Steam up to "
                          "install it for you: on internal storage, as the Linux version (\"Linux x86 (FEX)\")"
                          + (f", on the {branch} version the mods need" if branch else "")
                          + f". Steam then downloads it the next time you open Steam. You need to own {t} on Steam.\n\n{changes} Set it up?")
            raise Ask("steam-setup", f"{t}'s Archipelago mods need the game's {branch} version, which Steam offers as a beta.\n\n"
                      f"Droidipelago can switch {t} to that version for you (and to \"Linux x86 (FEX)\"). Steam then downloads it the next "
                      f"time you open Steam.\n\n{changes} Switch it?")
        try:
            say(sm.steam_setup(str(self.steam["app_id"]), folder, branch, work))
        except sm.Fail as e:
            say(f"Steam set-up did not work ({e.code} {e.detail}); falling back to the manual steps")
            self.steam_first(e)
            return
        raise Stop(f"Done: Steam is set up for {t}. Now open Steam in DroidDeck and leave it open until {t} has finished downloading (it "
                   "starts by itself; you can watch it under Downloads). Then close Steam and start this game file again.",
                   "Steam is set up", ok=True)

    def steam_first(self, e):
        if e.code == "steam-running":
            raise Stop("Steam is open, so its settings could not be changed (Steam writes them back when it closes). Close Steam in "
                       "DroidDeck, then start this game file again.")
        if e.code == "no-steam":
            raise Stop("DroidDeck's Steam has not been set up on this device yet. Open Steam in DroidDeck and sign in once, close it, "
                       "then start this game file again.")

    def prepare_steam_starts(self):
        """Steam starts the game through steam_wrap.sh: the install, its Wine prefix and the launch option."""
        t, work, appid = self.title, os.path.join(self.base, "steam"), str(self.steam["app_id"])
        os.makedirs(work, exist_ok=True)
        inst = self.install(work)
        # The prefix Proton made at the game's first start, in the same library as the game
        lib = os.path.dirname(os.path.dirname(os.path.dirname(inst["folder"])))
        self.user = os.path.join(lib, "steamapps/compatdata", appid, "pfx/drive_c/users/steamuser")
        if not os.path.isdir(self.user):
            raise Stop(f"{t} has not been started on this device yet. In DroidDeck, open Steam and start {t} once, to its title screen, "
                       "then close it and Steam. " + AGAIN)
        wrap = os.path.join(self.app, "steam_wrap.sh")
        if not os.access(wrap, os.X_OK):
            raise Stop("This copy of Droidipelago's runtime has no steam_wrap.sh. Download Droidipelago again (a newer version).")
        option = f"{wrap} {self.id} %command%"
        try:
            if sm.launch_option(appid, work, option, check=True) == "NEEDED":
                answer = self.answers.get("launch-option")
                if answer == "no":
                    raise Stop(f"{t} needs Droidipelago's launch option in Steam to play with Archipelago. Start this game file again and "
                               "choose Yes to add it.")
                if answer != "yes":
                    raise Ask("launch-option", f"To play {t} with Archipelago, Droidipelago needs to add a launch option to {t} in your "
                              "Steam (Properties, General, Launch options). Steam then starts Archipelago's client beside the game, but "
                              f"only when you start it from here; started from Steam, {t} stays the normal game.\n\nThis changes {t}'s "
                              "settings in your Steam (a copy of the old ones is kept). Add it?")
                say(sm.launch_option(appid, work, option))
        except sm.Fail as e:
            if e.code == "player-option":
                raise Stop(f"{t} has a launch option of your own in Steam (Properties, General, Launch options):\n\n{e.detail}\n\n"
                           "Droidipelago needs to put its own there, so that Steam starts Archipelago's client beside the game. Clear that "
                           "box in Steam, close Steam, then start this game file again.")
            self.steam_first(e)
            raise Stop(f"Droidipelago could not set its launch option for {t} in Steam.\n\n{e.code}: {e.detail}")

    # ---- values, files, command
    def room_values(self):
        server = env("SERVER")
        host, port = aputil.split_server(server)
        scheme = server.split("://", 1)[0] + "://" if "://" in server else ""
        return {"slot": env("SLOT"), "address": server.split("://", 1)[-1], "address_as_given": server, "host": host,
                "host_as_given": scheme + host, "port": port, "password": env("PASSWORD")}

    def folders(self):
        home = os.path.expanduser("~")
        return {"own": self.own, "copy": self.copy, "windows_user": self.user, "needed": self.needed, "program_folder": self.gamedir,
                "unity_settings": os.path.join(home, ".config/unity3d"), "home": home}

    def place(self, text):
        name, _, rest = str(text)[1:].partition("}")
        return path_of(self.folders()[name], rest.strip("/"))

    def fill(self, text):
        return rc.fill(str(text), Values(self.values, self.folders()))

    def step(self, step):
        act = next(a for a in rc.STEPS if a in step)
        target = self.place(step[act])
        if self.check:                                   # (the player's settings stay as they are)
            if act != "link_everything_in":
                self.note(f"would set up {os.path.basename(target)}")
            return
        if act == "link_everything_in":
            skip = {str(x).lower() for x in rc.list_of(step, "except")}
            for n in sorted(os.listdir(target)):
                if n.lower() not in skip:
                    link(os.path.join(target, n), os.path.join(self.own, n))
            return
        if str(step[act]).startswith("{copy}"):
            make_real(self.copy, os.path.dirname(os.path.relpath(target, self.copy)))
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if act == "link":
            link(self.place(step["to"]), target)
        elif act == "write":
            self.write(step, target)
        else:
            self.write_json(step, target, act == "update_json")

    def write(self, step, target):
        old = read_text(target) if os.path.isfile(target) else ""
        mark = str(step.get("or_when_it_has", ""))
        again = bool(mark) and mark in old
        if str(step.get("when", "missing")) == "missing" and old and not again:
            return
        if "text" in step:
            text = self.fill(step["text"])
        elif old and again:
            text = old                                   # (the player's other settings in it stay)
        else:
            try:
                text = read_text(self.place(step["start_from"]))
            except OSError:
                raise Stop(f"The recipe starts {os.path.basename(target)} from {step['start_from']}, which is not there.")
        for r in step.get("replace") or []:
            pattern = "[^\r\n]*?".join(re.escape(p) for p in str(r["find"]).split("*"))
            new = self.fill(r["with"])
            text = re.sub(pattern, lambda m: new, text)
        save(target, text)
        self.note(f"wrote {os.path.basename(target)}")

    def write_json(self, step, target, update):
        if not update and str(step.get("when", "always")) == "missing" and os.path.exists(target):
            return
        data = {}
        if update:
            try:
                with open(target, encoding="utf-8-sig") as f:
                    data = json.load(f)
            except (OSError, ValueError):
                pass
            data = data if isinstance(data, dict) else {}
        merge(data, self.json_of(step["set"]), True)
        merge(data, self.json_of(step.get("set_if_missing") or rc.Map()), False)
        save(target, json.dumps(data, indent=4, ensure_ascii=False))
        self.note(f"wrote {os.path.basename(target)}")

    def json_of(self, v):
        """The recipe's values as JSON: true, false, null and numbers as such unless they are in quotes; "{port}" is a number,
        and a room without a password makes "{password}" null."""
        if isinstance(v, rc.Map):
            return {str(k): self.json_of(x) for k, x in v.items()}
        if isinstance(v, rc.List):
            return [self.json_of(x) for x in v]
        if v == "{port}":
            return int(self.values["port"])
        if v == "{password}":
            return self.values["password"] or None
        if not v.quoted:
            if v in ("true", "false", "null", ""):
                return {"true": True, "false": False}.get(str(v))
            if re.fullmatch(r"-?(0|[1-9]\d*)(\.\d+)?", v):
                return float(v) if "." in v else int(v)
        return self.fill(v)

    def command(self):
        args = rc.list_of(self.start, "arguments")
        if env("PASSWORD"):
            args = args + rc.list_of(self.start, "password_arguments")
        self.put("PROGRAM", self.start["component"] if self.kind == "archipelago" else self.program)
        for a in args:
            self.put("ARG", self.fill(a))
        for k, v in (self.start.get("environment") or {}).items():
            self.put("ENV", f"{k}={self.fill(v)}")
        self.put("FOLDER", os.path.dirname(self.program) if self.copy else self.own)
        self.put("WAIT", "0" if "wait_for_room" in self.start and not rc.is_yes(self.start["wait_for_room"]) else "1")
        self.put("ONE_CORE", int(rc.is_yes(self.start.get("one_core"))))
        self.put("STRICT", int(rc.is_yes(self.start.get("strict_memory"))))

    def look(self, program):
        """Can it run at all? A certain "no" ends the start here, with the reason."""
        # (Droidipelago's own games were tried on a handheld. Looking takes a while, so only for others and in a check.)
        if self.whose == "shipped" and not self.check:
            return
        looks = rc.look_at_game(self.copy, program, self.kind, glibc_here())
        if self.kind != "steam-windows":
            missing = [n for n in rc.libraries_needed(path_of(self.copy, program)) if not library_here(n, self.copy)]
            if missing:
                looks.append(("maybe", f"{program} needs system files that were not found: {', '.join(missing[:6])}. They must come "
                                       "with the game."))
        for grade, text in looks:
            self.note(("cannot work: " if grade == "no" else "may not work: ") + text)
        no = [t for g, t in looks if g == "no"]
        if no:
            raise Stop(f"{self.title} cannot run here.\n\n" + "\n".join(no))


class Values(dict):
    """The {placeholders}. The screen's size is asked from the display only when a recipe uses it."""

    def __init__(self, values, folders):
        super().__init__({**values, **folders})

    def __missing__(self, name):
        self["screen_width"], self["screen_height"] = screen_size()
        return self[name]


SCREEN = []


def screen_size(wait=15):
    if not SCREEN:
        size = None
        try:
            import ctypes
            import ctypes.util
            x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
            x.XOpenDisplay.restype = ctypes.c_void_p
            x.XOpenDisplay.argtypes = [ctypes.c_char_p]
            d = x.XOpenDisplay(None)
            while not d and wait > 0:                    # (the display can take some seconds to be there)
                time.sleep(1)
                wait -= 1
                d = x.XOpenDisplay(None)
            if d:
                x.XDefaultScreen.argtypes = [ctypes.c_void_p]
                x.XDisplayWidth.argtypes = x.XDisplayHeight.argtypes = [ctypes.c_void_p, ctypes.c_int]
                s = x.XDefaultScreen(d)
                size = x.XDisplayWidth(d, s), x.XDisplayHeight(d, s)
        except (OSError, AttributeError):
            pass
        SCREEN.append(size or (1280, 720))
        say("screen %dx%d%s" % (*SCREEN[0], "" if size else " (assumed: the display did not answer)"))
    return SCREEN[0]


def tool(name):
    return shutil.which(name) or (os.path.exists("/usr/local/bin/" + name) and "/usr/local/bin/" + name)


def glibc_here():
    try:
        m = re.search(r"(\d+)\.(\d+)", os.confstr("CS_GNU_LIBC_VERSION") or "")
        return (int(m.group(1)), int(m.group(2))) if m else None
    except (ValueError, OSError, AttributeError):
        return None


LIB_FOLDERS = ("/lib/x86_64-linux-gnu", "/usr/lib/x86_64-linux-gnu", "/lib64", "/usr/lib64", "/usr/lib", "/usr/local/lib")


def library_here(name, folder):
    if any(os.path.exists(os.path.join(d, name)) for d in (*LIB_FOLDERS, *os.environ.get("LD_LIBRARY_PATH", "").split(":")) if d):
        return True
    return any(name in names for _, _, names in os.walk(folder))


# ---------------------------------------------------------------- files: never through a link into someone else's folder

def make_real(root, rel):
    """Every folder on the way to root/rel is a real one: a link to a folder (of Steam's install) becomes a folder of links."""
    here = root
    for part in [p for p in rel.replace("\\", "/").split("/") if p]:
        here = os.path.join(here, part)
        if os.path.islink(here):
            src = os.path.realpath(here)
            os.remove(here)
            os.mkdir(here)
            if os.path.isdir(src):
                for n in os.listdir(src):
                    os.symlink(os.path.join(src, n), os.path.join(here, n))
        elif not os.path.isdir(here):
            os.makedirs(here)


def write_real(root, rel, data):
    make_real(root, os.path.dirname(rel))
    p = path_of(root, rel)
    if os.path.islink(p):
        os.remove(p)
    with open(p, "wb") as f:
        f.write(data)


def read_text(path):
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
        return f.read()


def save(target, text):
    with open(target + ".droidipelago-new", "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(text)
    os.replace(target + ".droidipelago-new", target)


def link(to, at):
    if os.path.islink(at) or os.path.isfile(at):
        os.remove(at)
    if not os.path.exists(at):
        os.symlink(to, at)


def merge(into, new, replace):
    for k, v in new.items():
        if isinstance(v, dict) and isinstance(into.get(k), dict):
            merge(into[k], v, replace)
        elif replace or k not in into:
            into[k] = v


def matching(root, parts, done=""):
    """The files under root that match a path with * in it."""
    try:
        names = os.listdir(os.path.join(root, done))
    except OSError:
        return
    for n in sorted(fnmatch.filter(names, parts[0])):
        rel = f"{done}/{n}" if done else n
        p = os.path.join(root, rel)
        if os.path.islink(p):
            continue
        if len(parts) == 1:
            if os.path.isfile(p):
                yield rel
        elif os.path.isdir(p):
            yield from matching(root, parts[1:], rel)


class opened:
    """A zip, or the one inside it whose name ends in `inside`."""

    def __init__(self, path, inside, title):
        self.files = []
        try:
            zf = zipfile.ZipFile(path)
            self.files.append(zf)
            if inside:
                name = next((n for n in zf.namelist() if ("/" + n).endswith("/" + inside)), None)
                if not name:
                    raise Stop(f"A mod for {title} has no {inside} in it.")
                inner = zf.open(name)
                self.files += [inner, zipfile.ZipFile(inner)]
        except zipfile.BadZipFile:
            raise Stop(f"A mod for {title} is not a zip file. Droidipelago can only unpack mods that come as .zip.")

    def __enter__(self):
        return self.files[-1]

    def __exit__(self, *a):
        for f in reversed(self.files):
            f.close()


def unpack_zip(zf, root, into, strip):
    """Every file of zf whose name starts with strip, into root/into."""
    for info in zf.infolist():
        name = info.filename.replace("\\", "/")
        if not name.startswith(strip) or name.endswith("/"):
            continue
        rel = name[len(strip):]
        if not rel or rel.startswith("/") or ".." in rel.split("/") or re.match("[A-Za-z]:", rel):
            continue
        rel = f"{into}/{rel}" if into else rel
        mode = info.external_attr >> 16
        if stat.S_ISLNK(mode):                           # (only one that stays inside the folder)
            to = zf.read(info).decode("utf-8", "replace")
            if os.path.isabs(to) or os.path.normpath(os.path.join(os.path.dirname(rel), to)).split(os.sep)[0] == "..":
                continue
        make_real(root, os.path.dirname(rel))
        target = path_of(root, rel)
        if os.path.islink(target):
            os.remove(target)
        if stat.S_ISLNK(mode):
            if not os.path.exists(target):
                os.symlink(to, target)
            continue
        with zf.open(info) as src, open(target, "wb") as out:
            shutil.copyfileobj(src, out)
        if mode & 0o777:
            os.chmod(target, mode & 0o777 | stat.S_IRUSR | stat.S_IWUSR)


def unpack_archive(path, root):
    """A whole game's archive, without the one folder everything may be in."""
    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as zf:
                return unpack_zip(zf, root, "", sm.common_top(zf))
        with tarfile.open(path) as tf:
            tf.extractall(root, filter="data")           # ("data": nothing outside root, no devices, no odd modes)
    except (zipfile.BadZipFile, tarfile.TarError, EOFError) as e:
        raise Stop(f"The game's archive could not be unpacked: it is damaged, or not a zip or tar file.\n\n{e}")
    names = os.listdir(root)
    one = os.path.join(root, names[0]) if len(names) == 1 else ""
    if one and os.path.isdir(one) and not os.path.islink(one):
        os.rename(one, root + ".top")
        os.rmdir(root)
        os.rename(root + ".top", root)


# ---------------------------------------------------------------- the check's report

def private(text):
    """text without anything that says who or where the player is."""
    for var, name in (("DATA", "<game data>"), ("APP", "<runtime>"), ("BASE", "<Droidipelago data>"), ("SHARED", "Droidipelago")):
        if len(env(var)) > 1:
            text = text.replace(env(var), name)
    home = os.path.expanduser("~")
    text = text.replace(home, "~") if len(home) > 1 else text
    for var in ("SERVER", "PASSWORD", "FILE", "NAME", "SLOT"):
        for v in {env(var), env(var).split("://")[-1]}:
            if len(v) > 2:
                text = re.sub(r"(?<!\w)" + re.escape(v) + r"(?!\w)", f"<{var.lower()}>", text)
    return text


def report(game, verdict, text, value):
    lines = ["Droidipelago recipe check", ""]
    if game:
        lines += [f"Game: {game.title} (GAME={game.id}), {game.kind}",
                  f"Recipe: {os.path.basename(game.r.path)}, "
                  f"{'shipped with Droidipelago' if game.whose == 'shipped' else 'not from Droidipelago'}, checksum {game.r.sha256[:12]}"]
    else:
        lines.append(f"Game: GAME={value}")
    g = glibc_here()
    lines += [f"System: C library {g[0]}.{g[1]}" if g else "System: unknown", f"Result: {verdict}", "", private(text)]
    if game and game.notes:
        lines += ["", "What was done:"] + ["  " + private(n) for n in game.notes]
    folder = os.path.join(env("SHARED"), "logs", env("NAME"))
    try:
        for d in (os.path.dirname(folder), folder):      # (one level at a time: see launch.sh, sync_logs)
            if not os.path.isdir(d):
                os.mkdir(d)
        with open(os.path.join(folder, "recipe-check.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return True
    except OSError as e:
        say(f"the check's report could not be written ({e.strerror})")
        return False


def checked(game, ready, text, value):
    if report(game, "ready to try" if ready else "not ready", text, value):
        text += f"\n\nThis result is also in Droidipelago/logs/{env('NAME')}/recipe-check.txt, without your name or room, to send to " \
                "whoever wrote the recipe."
    return [("STOP", text), ("STOP_TITLE", "Ready to try" if ready else "Not ready yet"), ("STOP_OK", "1")]


def main(argv):
    if len(argv) < 3 or argv[0] not in ("find", "prepare"):
        print(__doc__, file=sys.stderr)
        return 1
    act, out_file, value = argv[:3]
    check = "--check" in argv
    answers = dict(argv[i + 1].split("=", 1) for i, a in enumerate(argv[:-1]) if a == "--answer")
    game = None
    try:
        game = Game(value, answers, check)
        getattr(game, act)()
        out = game.out
        if check and act == "prepare":
            out = checked(game, True, f"{game.title}: the recipe is fine, and everything it needs is here.\n\nTo play, take the CHECK=1 "
                          "line out of the game file and start it again. Only that shows whether the game really runs.", value)
    except Ask as e:
        out = [("ASK", e.text), ("ASK_ID", e.ident)]
    except Stop as e:
        say("stopped: " + " ".join(e.text.split()))
        if check and not e.ok:
            out = (game.out if game and act == "find" else []) + checked(game, False, e.text, value)
        else:
            # (What find has already worked out stays: the start-up check wants the memory the game needs.)
            out = (game.out if game and act == "find" else []) + [("STOP", e.text), ("STOP_TITLE", e.title), ("STOP_OK", int(e.ok) or "")]
    except Exception as e:              # a bug here, or a full disk: say so on screen, the details go to the log
        traceback.print_exc()
        out = [("STOP", f"Something went wrong while preparing the game: {type(e).__name__}: {e}\n\nIf this keeps happening, please report "
                        f"it with the folder Droidipelago/logs/{env('NAME')}.")]
    with open(out_file, "wb") as f:
        f.write("".join(f"{k}\0{v}\0" for k, v in out).encode("utf-8", "surrogateescape"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
