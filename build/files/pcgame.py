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
ONE_CORE STRICT USER GAMEDIR TELL STARTS ("steam": Steam starts the game, not the launcher); ARG and ENV (repeated); STOP (a message that ends the start) with STOP_TITLE and
STOP_OK (it is not a failure); ASK (a question) with ASK_ID. What was done goes to standard output, for the log.
"""
import fnmatch
import hashlib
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
import zlib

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
        self.steam = self.r.get("steam") or {}
        self.start = self.r.get("start") or {}
        self.needed = self.copy = self.gamedir = self.user = self.program = ""
        self.windows = self.kind in rc.WINDOWS_KINDS
        self.needs_steam = rc.is_yes(self.steam.get("needs_steam"))
        self.version = self.r.get("game_version") or ({"version": self.steam["version"]} if "version" in self.steam else {})

    def unknown(self, own, shipped):
        games = {}
        for folder in (shipped, own):
            for gid, path in (rc.recipe_files(folder) if folder else {}).items():
                games[gid] = rc.quick(path)[0] or gid
        listed = ", ".join(f"{name} (GAME={gid})" for gid, name in sorted(games.items(), key=lambda x: x[1].lower()))
        return (f"GAME={self.value} is not a game Droidipelago can start this way. The games that use a GAME= line are: {listed}. "
                "Also Mario & Luigi: Dream Team, from a mod made on a computer (GAME=dreamteam), played in Azahar."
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
        self.put("APPID", self.appid)
        say(f"recipe {self.id} ({'your own, from Droidipelago/recipes' if self.whose == 'own' else 'from Droidipelago'}): "
            f"{self.title}, {rc.KINDS[self.kind]}")
        self.in_droiddeck()
        self.find_needed()
        if self.needed:
            self.put("DATA", self.needed)
        self.put("STARTS", self.starts)

    @property
    def appid(self):
        """The number of the game's Wine prefix (droiddeck-proton-run --prefix), which is its Steam number when it has one: so
        a copy from another shop has the saves Steam's copy has. Others get one as Steam gives to games added to it by hand, and
        so does a Steam game with  separate_saves: yes , whose copy then has a Windows user folder of its own."""
        if "app_id" in self.steam and not rc.is_yes(self.steam.get("separate_saves")):
            return str(self.steam["app_id"])
        return str(zlib.crc32(("droidipelago " + self.id).encode()) | 0x80000000) if self.windows else ""

    @property
    def starts(self):
        """Who starts the game: "steam" for one that needs Steam, unless the player brought a copy that does not."""
        return "steam" if self.kind == "steam-starts" or self.needs_steam and not self.needed else ""

    def in_droiddeck(self):
        """The Steam kinds need something only DroidDeck has."""
        t = self.title
        old = "(If you did, your DroidDeck is too old for this: update it.)"
        if self.kind == "steam-linux" and not tool("droiddeck-fex"):
            raise Stop(f"{t} is a Steam game: Droidipelago starts it inside DroidDeck, from your own copy installed by Steam there. "
                       "Start Droidipelago from DroidDeck to play it.")
        request = os.environ.get("AP_PROTON_REQ", "")
        if self.kind == "windows-download" and not (os.environ.get("AP_PROTON_PID") and request and os.path.isdir(request)):
            raise Stop(f"{t} is a game for Windows: Droidipelago starts it inside DroidDeck. Start Droidipelago from DroidDeck to play it. "
                       f"{old}")
        # (Steam starts a game that needs it, and the launcher stops the Proton starter then.)
        if self.kind == "steam-windows" and self.starts != "steam" and not (os.environ.get("AP_PROTON_PID") and request
                                                                           and os.path.isdir(request)):
            raise Stop(f"{t} is a Steam game for Windows: Droidipelago starts it inside DroidDeck, from your own copy installed by "
                       f"Steam there. Start Droidipelago from DroidDeck to play it. {old}")
        if (self.kind == "steam-starts" or self.needs_steam) and not (tool("droiddeck-steam-launch") and os.environ.get("DD_LAUNCH_DIR")):
            raise Stop(f"{t} is a Steam game for Windows: Droidipelago starts it through DroidDeck's Steam, from your own copy "
                       f"installed there. Start Droidipelago from DroidDeck to play it. {old}")

    def find_needed(self):
        """The file or folder the player copies in (needs:, own_copy:), in any upper or lower case. ROM= names another."""
        if self.r.get("own_copy"):
            self.find_own_copy()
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

    def find_own_copy(self):
        """A copy of a Steam game from another shop: a folder or an archive in roms. When there is one, it is used, and Steam is
        not looked at. Only an archive for a Linux game (see rc.LOOSE_LINUX)."""
        name = env("ROM") or str(self.r.get("own_copy")["name"])
        name = os.path.basename(name.replace("\\", "/").rstrip("/")) or name
        base = next((name[:-len(e)] for e in rc.ARCHIVES if name.lower().endswith(e)), name)
        folder = ""
        for place in (os.path.join(self.shared, "roms"), self.shared):
            for n in dict.fromkeys((name, *(base + e for e in rc.ARCHIVES))):
                self.needed = any_case(place, n, os.path.isfile) or ""
                if self.needed.lower().endswith(rc.ARCHIVES):
                    return
            folder = folder or any_case(place, base, os.path.isdir) or ""
        self.needed = folder
        if folder and not self.windows:
            at = os.path.basename(folder)
            raise Stop(f"Droidipelago found the folder {at} with your copy of {self.title}. This game's Linux version has to be one zip "
                       f"file instead: put the folder into {at}.zip on a PC, copy that to Droidipelago/roms, and delete the folder here. "
                       "(DroidDeck does not start Droidipelago correctly with a loose Linux program in its folder.)")
        if env("ROM") and not folder:
            raise Stop(f"The game file's ROM= line names {name}, which is not in Droidipelago/roms as a folder or a zip file. Put your "
                       f"copy of {self.title} there, or take the ROM= line out.")

    def own_copy_hint(self):
        """How to use a copy from another shop, for the messages when Steam has no usable one; "" when the recipe has no such way."""
        own = self.r.get("own_copy")
        if not own:
            return ""
        version = f" (version {self.version['version']})" if self.version else ""
        what = (f"the game's installed folder, named {own['name']}, or {own['name']}.zip" if self.windows
                else f"its Linux version in one file, {own['name']}.zip")
        return (f"\n\nWithout Steam: a copy from another shop, without copy protection, works too{version}. Put {what}, in "
                "Droidipelago/roms." + (f" {own['message']}" if "message" in own else ""))

    # ---- prepare
    def prepare(self):
        self.in_droiddeck()
        self.find_needed()
        self.ask_once()
        getattr(self, "prepare_" + self.kind.replace("-", "_"))()
        self.own = os.path.join(self.data, str(self.start.get("folder", "game")))
        if not self.check:
            os.makedirs(self.own, exist_ok=True)
        self.about_world()
        if self.starts == "steam":
            self.put("USER", self.user)
            self.put("GAMEDIR", self.gamedir)
            self.put("TELL", self.r.get("tell_player", ""))
        if self.kind == "steam-starts":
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
        self.copied_in(self.r.get("program"))

    def prepare_windows_download(self):
        self.copied_in(self.r.get("program"))
        self.own_prefix()

    def prepare_steam_linux(self):
        self.any_copy()

    def prepare_steam_windows(self):
        self.any_copy()
        if self.starts == "steam":
            self.ready_for_steam(os.path.join(self.base, "steam"))
        else:
            self.own_prefix()
            self.steam_appid()

    def steam_appid(self):
        """With a prefix of its own (separate_saves), DroidDeck's Proton tells the game Steam number 0. A game built with Steam's
        library then quits at once to have Steam start it again (One Step From Eden did, on an AYN Thor). steam_appid.txt beside
        the program, in Droidipelago's copy only, tells that library the number, as it does for the game's own developers."""
        if not rc.is_yes(self.steam.get("separate_saves")) or self.check or not self.copy:
            return
        rel = os.path.join(os.path.dirname(os.path.relpath(self.program, self.copy)), "steam_appid.txt")
        if not os.path.isfile(path_of(self.copy, rel)):
            write_real(self.copy, rel, str(self.steam["app_id"]).encode())
            say(f"{self.title}: wrote steam_appid.txt in its copy (its own saves, so Steam does not tell it its number)")

    def any_copy(self):
        """A Steam game: from the player's copy from another shop when there is one, else from Steam's."""
        if self.needed:
            own = self.r.get("own_copy")
            self.copied_in(own.get("program", self.steam["program"]), rc.list_of(own, "must_have"))
            return
        work = os.path.join(self.base, "steam")
        inst = self.install(work)
        self.copy = os.path.join(work, self.id)
        program = str(self.steam["program"])
        self.build(lambda tmp: self.link_game(inst["folder"], tmp, program), json.dumps([inst["folder"], inst["buildid"]]), work,
                   program, f" from Steam build {inst['buildid']}")

    def own_prefix(self):
        """The Windows user folder in the prefix that droiddeck-proton-run --prefix <number> uses, which for a game with a Steam
        number is Steam's own one. Proton's user is always steamuser."""
        root = os.environ.get("STEAM_COMPAT_CLIENT_INSTALL_PATH") or os.path.expanduser("~/.local/share/Steam")
        self.user = os.path.join(root, "steamapps/compatdata", self.appid, "pfx/drive_c/users/steamuser")
        self.put("USER", self.user)
        say(f"{self.title}: its Windows files are in Steam's compatdata folder {self.appid}")

    def copied_in(self, program, must_have=()):
        """A game from an archive or a folder: a download, or what the player put in roms."""
        program = str(program)
        work = os.path.join(self.base, "games")
        self.copy = os.path.join(work, self.id)
        d = self.r.get("download")
        folder, what = self.needed if os.path.isdir(self.needed) else "", None
        if self.needed:
            self.note(f"{self.title}: from the copy in roms, {os.path.basename(self.needed)}")
        if folder:
            # (A folder in a folder, as unpacking a zip often leaves it.)
            inside = os.listdir(folder)
            if len(inside) == 1 and os.path.isdir(os.path.join(folder, inside[0])) and not program.startswith(inside[0] + "/"):
                folder = os.path.join(folder, inside[0])
            self.fits(folder, program, must_have)
            stamp = json.dumps([folder, fingerprint(folder)])
        elif d:
            what = dict(name=self.id, version=str(d.get("version", "")), sha256=str(d["sha256"]).lower(), url=str(d["url"]))
            stamp = what["sha256"]
        else:
            st = os.stat(self.needed)
            stamp = f"{os.path.basename(self.needed)} {st.st_size} {int(st.st_mtime)}"

        def start(tmp):
            if folder:
                self.link_game(folder, tmp, program)
                return
            os.makedirs(tmp)
            unpack_archive(self.fetch(what, work) if what else self.needed, tmp)
            self.fits(tmp, program, must_have)
        self.build(start, stamp, work, program)

    def link_game(self, folder, tmp, program):
        """tmp becomes a folder of links to the game in folder, with real copies of what the recipe names (copy_whole)."""
        whole = [str(x) for x in rc.list_of(self.r.tree, "copy_whole")]
        if not self.windows and program not in whole and os.path.isfile(path_of(folder, program)):
            whole.append(program)                      # (a linked program would look for its data in Steam's install)
        real = {"/".join(w.split("/")[:n]) for w in whole for n in range(1, w.count("/") + 1)}
        dirs = {w for w in whole if os.path.isdir(path_of(folder, w))}
        sm.link_copy(folder, tmp, real, dirs, set(whole) - dirs)

    def patch_data(self, name):
        """The bytes of a patch in an Archipelago world: one that comes with Archipelago, or an .apworld the player added."""
        world, _, rest = name.partition("/")
        try:
            with open(path_of(os.path.join(self.app, "archipelago/worlds"), name), "rb") as f:
                return f.read()
        except OSError:
            pass
        added = self.added_world(world)
        if not added:
            raise Stop(f"{self.title} needs the file {world}.apworld, which has the patch for the game in it. Get it from the game's "
                       "Archipelago page, or from whoever made the room, and put it in the Droidipelago/apworlds folder. " + AGAIN)
        try:
            with zipfile.ZipFile(added) as z:
                inside = next((n for n in z.namelist() if n.lower() == name.lower()), None)
                if inside:
                    return z.read(inside)
        except (zipfile.BadZipFile, OSError, RuntimeError):
            raise Stop(f"{os.path.basename(added)} in Droidipelago/apworlds is damaged or incomplete. Get it again and replace it.")
        raise Stop(f"{os.path.basename(added)} in Droidipelago/apworlds has no {rest} in it, which {self.title}'s recipe needs. It may be "
                   "another version of that file than the recipe was made for: ask whoever wrote the recipe which one it needs.")

    def added_world(self, name):
        return any_case(os.path.join(self.shared, "apworlds"), name + ".apworld", os.path.isfile)

    def about_world(self):
        """world: is its .apworld here, and is it the version the mods are made for? The room decides in the end (it was made
        with someone else's copy of the world), so another version is only said."""
        world = self.r.get("world")
        if not world:
            return
        name, want, have = str(world["file"]), str(world.get("version", "")), None
        ships = os.path.join(self.app, "archipelago/worlds", name)
        there, added = os.path.isdir(ships), self.added_world(name)
        try:
            if there:
                with open(os.path.join(ships, "archipelago.json"), encoding="utf-8") as f:
                    have = json.load(f).get("world_version")
            elif added:
                with zipfile.ZipFile(added) as z:
                    have = json.loads(z.read(f"{name}/archipelago.json")).get("world_version")
        except (OSError, ValueError, KeyError, AttributeError, RuntimeError, zipfile.BadZipFile):
            pass
        if not there and not added and (self.client == "component" or self.kind == "archipelago"):
            raise Stop(f"{self.title} needs the file {name}.apworld. Get it from the game's Archipelago page, or from whoever made the "
                       "room, and put it in the Droidipelago/apworlds folder. " + AGAIN)
        if want:
            have = have if isinstance(have, str) else ""
            self.note(f"made for version {want} of the Archipelago world {name}" + (f"; the one here is {have}" if have else ""))
            if have and not rc.version_fits(have, want):
                self.note(f"may not work: this recipe is made for version {want} of the Archipelago world {name}, and the one on this "
                          f"device is {have}. What counts is the one the room was made with.")

    def build(self, start, stamp, work, program, where=""):
        """The game's own copy in self.copy: start(tmp) makes it, then the recipe's mods and changes go in. Kept until what it
        is made from changes. It appears under its name only when it is complete."""
        self.program = path_of(self.copy, program)
        self.make(start, stamp, work, program, where)
        self.look(program)

    def make(self, start, stamp, work, program, where):
        t = self.r.tree
        parts = {k: t[k] for k in ("mods", "copy_whole", "copy_files", "remove", "patches", "game_version") if k in t}
        patches = [(p, self.patch_data(str(p["with"]))) for p in t.get("patches") or []]
        stamp = [stamp, [hashlib.sha256(data).hexdigest() for _, data in patches]]
        mods = [(m, self.mod_source(m)) for m in self.r.get("mods") or []]
        stamp = json.dumps([stamp, program, parts, [src for _, src in mods]], sort_keys=True)
        try:
            with open(os.path.join(self.copy, STAMP), encoding="utf-8") as f:
                if f.read() == stamp:
                    self.note(f"{self.title}: its copy is up to date")
                    with open(os.path.join(self.copy, STAMP + ".txt"), encoding="utf-8") as was:
                        for x in was.read().splitlines():     # (where its mods went, for the check's report)
                            self.note(x)
                    return
        except OSError:
            pass
        archives = [(m, src, self.fetch(src, work)) for m, src in mods]
        self.note(f"{self.title}: building its copy{where}")
        tmp = self.copy + ".new"
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(work, exist_ok=True)
        start(tmp)
        before = len(self.notes)
        for p, data in patches:                          # (fits() has looked at the file)
            import bsdiff4
            with open(path_of(tmp, str(p["file"])), "rb") as f:
                write_real(tmp, str(p["file"]), bsdiff4.patch(f.read(), data))
        for m, src, archive in archives:
            into = str(m.get("into", "")).rstrip("/")
            if "unpack" in m and not rc.is_yes(m["unpack"]):
                name = "/".join(x for x in (into, rc.file_name(src["url"])) if x)
                with open(archive, "rb") as f:
                    write_real(tmp, name, f.read())
                self.note(f"   {src['name']} {src['version']}".rstrip() + f" -> {name}")
                continue
            with opened(archive, str(m["archive_inside"]) if "archive_inside" in m else "", self.title) as zf:
                top = sm.common_top(zf)
                if rc.is_yes(m.get("keep_top_folder")):
                    into = "/".join(x for x in (into, top.rstrip("/") or src["name"]) if x)
                unpack_zip(zf, tmp, into, top)
                went = rc.first_parts([n[len(top):] for n in (i.filename.replace("\\", "/") for i in zf.infolist()) if n[-1:] != "/"])
            # (Said so that a mod that landed in the wrong place can be seen in the check's report.)
            self.note(f"   {src['name']} {src['version']}".rstrip() + f" -> {into or 'the top folder'}: {went}")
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
        if not self.windows and not os.path.islink(path_of(tmp, program)):
            os.chmod(path_of(tmp, program), 0o755)
        # Started without the Steam client, a Steam build asks Steam to restart it (SteamAPI_RestartAppIfNecessary) unless
        # steam_appid.txt names the game; with it, the game runs without Steam's overlay and achievements.
        if self.kind == "steam-linux" and not self.needed and not os.path.exists(os.path.join(tmp, "steam_appid.txt")):
            write_real(tmp, "steam_appid.txt", (str(self.steam["app_id"]) + "\n").encode())
        for pattern in rc.list_of(t, "keep_files"):
            for rel in matching(self.copy, str(pattern).split("/")):
                with open(path_of(self.copy, rel), "rb") as f:
                    write_real(tmp, rel, f.read())
                self.note(f"   kept {rel}")
        write_real(tmp, STAMP + ".txt", "\n".join(self.notes[before:]).encode("utf-8", "surrogateescape"))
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

    # ---- is it the right build and version of the game? If not: which one is needed, and how to get it
    def fits(self, folder, program, must_have=()):
        """Stops when folder has another build or version of the game than the recipe is for."""
        build = rc.build_of(folder)
        if not os.path.exists(path_of(folder, program)) and build == ("linux" if self.windows else "windows"):
            self.wrong_build(f"(It is the {build.capitalize()} version.)")
        have = [str(x) for x in must_have]
        if not self.r.get("mods"):                       # (a mod can bring the program)
            have.append(program)
        for f in have:
            if not os.path.exists(path_of(folder, f)):
                self.wrong_build(f"(It has no {f}.)")
        for p in self.r.get("patches") or []:
            if rc.version_here({"file": p["file"], "sha256": p["original_sha256"]}, folder)[0] == "no":
                self.wrong_version(f"its {p['file']} is not the file the patch is made for")
        if self.version:
            fit, found = rc.version_here(self.version, folder)
            if fit == "no":
                self.wrong_version(found)
            self.note(f"{self.title}: needs version {self.version['version']}, "
                      + ("which was not checked" + (f" ({found})" if found else "") if fit == "unknown" else f"has {found or 'it'}"))

    def install(self, work):
        """Steam's copy of the game, in the right build and version. If not: offers to set Steam up, or says what to do."""
        t, steam = self.title, self.steam
        branch = str(steam.get("branch", ""))
        try:
            inst = sm.find_install(str(steam["app_id"]))
        except sm.Fail:
            self.offer_setup(work, "install")
            beta = f" Then choose \"{steam.get('branch_name', branch)}\" under Properties, Betas." if branch not in ("", "public") else ""
            if not self.windows:
                raise Stop(f"{t} is not installed in DroidDeck's Steam on this device. In DroidDeck, open Steam, install {t} from your "
                           f"library (on internal storage) and set it to run with \"Linux x86 (FEX)\" (Properties, Compatibility).{beta} "
                           + AGAIN + self.own_copy_hint())
            raise Stop(f"{t} is not installed in DroidDeck's Steam on this device. In DroidDeck, open Steam, install {t} from your library "
                       f"(on internal storage), start it once from Steam to its first screen, then close it and Steam.{beta} " + AGAIN
                       + self.own_copy_hint())
        self.inst = inst
        self.note(f"{t}: Steam build {inst['buildid']}, branch {inst['branch']}")
        if inst["state"].isdigit() and not int(inst["state"]) & 4:         # (4: fully installed, whatever else is still to come)
            raise Stop(f"Steam has not finished downloading {t}. In DroidDeck, open Steam and leave it open until {t} is ready (you can "
                       "watch it under Downloads). Then close Steam. " + AGAIN)
        if branch and inst["branch"] != branch:
            unity = sm.unity_version(path_of(inst["folder"], str(steam.get("unity_data", ""))))
            if not ("or_unity" in steam and unity.startswith(str(steam["or_unity"]))):
                self.switch_branch(work, branch)
        self.fits(inst["folder"], str(steam["program"]), rc.list_of(steam, "must_have"))
        self.gamedir = inst["folder"]
        return inst

    def switch_branch(self, work, branch):
        self.offer_setup(work, "switch", branch)
        t = self.title
        if branch == "public":
            raise Stop(f"{t} is set to one of its betas in Steam ({self.inst['branch']}), and Archipelago needs its normal version. In "
                       f"DroidDeck's Steam: {t}, Properties, Betas, choose \"None\" and let Steam download it. {AGAIN}{self.own_copy_hint()}")
        raise Stop(f"{t}'s Archipelago mods need the game's {branch} version, which Steam offers as a beta. In DroidDeck's Steam: "
                   f"{t}, Properties, Betas, choose \"{self.steam.get('branch_name', branch)}\" and let Steam download it. {AGAIN}"
                   f"{self.own_copy_hint()}")

    def replace_copy(self, what):
        """What to do when the copy in roms, or the recipe's own download, is not the right one."""
        if not self.needed:
            return self.ask_writer("another one")
        return (f"Replace {os.path.basename(self.needed)} in Droidipelago/roms with {what}: the game's installed files, not its installer. "
                + AGAIN + ("\n\nTo use your Steam copy instead, take the one in roms out of there." if self.steam else ""))

    def ask_writer(self, what):
        return (f"Look for a newer Droidipelago, whose recipe may take {what}." if self.whose == "shipped"
                else f"Ask whoever wrote the recipe for one that takes {what}.")

    def wrong_build(self, detail):
        t, linux = self.title, not self.windows
        version = f" ({self.version['version']})" if self.version else ""
        needs = f"Droidipelago needs the {'Linux' if linux else 'Windows'} version of {t}{version}, and this is not it."
        if self.needed or not self.steam:
            raise Stop(f"{needs} {self.replace_copy('that version')}\n\n{detail}")
        self.offer_setup(os.path.join(self.base, "steam"), "build")
        raise Stop(f"{needs} In DroidDeck's Steam: {t}, Properties, Compatibility: "
                   + ("choose \"Linux x86 (FEX)\"" if linux else "leave it on DroidDeck's Proton (not \"Linux x86 (FEX)\")")
                   + f", and let Steam download that version. {AGAIN}{self.own_copy_hint()}\n\n{detail}")

    def wrong_version(self, found):
        t, want = self.title, self.version
        what = f"version {want['version']}" if want else "another version"
        text = (f"The Archipelago mods for {t} need {what} of the game, and this is not it: "
                + (f"it is {found}." if found[:1].isdigit() else f"{found}."))
        how = f"{want['how_to_get']} " if "how_to_get" in want else ""
        if self.needed or not self.steam:
            raise Stop(f"{text}\n\n{how}{self.replace_copy(what)}")
        branch = str(self.steam.get("branch", "public"))
        if self.inst["branch"] != branch and "or_unity" not in self.steam:
            self.note(text)
            self.switch_branch(os.path.join(self.base, "steam"), branch)
        raise Stop(f"{text}\n\n" + (how or "If Steam has an update for it waiting, open Steam in DroidDeck and let it finish. If not, Steam has "
                                    f"no simple way to get another version. {self.ask_writer('the version you have')} ")
                   + AGAIN + self.own_copy_hint())

    def offer_setup(self, work, what, branch=None):
        """Offers to set Steam up so that it downloads the right build and version by itself (steam_mods.steam_setup): these are
        the player's own Steam settings, so only after a yes. STEAM_SETUP=0 in settings.conf turns the offer off."""
        t, folder = self.title, str(self.steam.get("folder", ""))
        branch = str(self.steam.get("branch", "")) if branch is None else branch
        answer = self.answers.get("steam-setup")
        if os.environ.get("STEAM_SETUP", "1") == "0" or answer == "no" or not folder:
            return
        if answer != "yes":
            changes = f"This changes {t}'s settings in your Steam (a copy of the old ones is kept)."
            build = "the Windows version" if self.windows else "the Linux version (\"Linux x86 (FEX)\")"
            beta = branch not in ("", "public")
            if what == "install":
                raise Ask("steam-setup", f"{t} is not installed in DroidDeck's Steam on this device.\n\nDroidipelago can set Steam up to "
                          f"install it for you: on internal storage, as {build}" + (f", on the {branch} version the mods need" if beta else "")
                          + f". Steam then downloads it the next time you open Steam. You need to own {t} on Steam.{self.own_copy_hint()}"
                          f"\n\n{changes} Set it up?")
            if what == "build":
                raise Ask("steam-setup", f"Archipelago needs {build} of {t}, and Steam has installed another one.\n\nDroidipelago can "
                          f"switch it for you. Steam then downloads that version the next time you open Steam.\n\n{changes} Switch it?")
            if not beta:
                raise Ask("steam-setup", f"{t} is set to one of its betas in Steam ({self.inst['branch']}), and Archipelago needs its normal "
                          "version.\n\nDroidipelago can switch it back for you. Steam then downloads it the next time you open Steam.\n\n"
                          f"{changes} Switch it?")
            raise Ask("steam-setup", f"{t}'s Archipelago mods need the game's {branch} version, which Steam offers as a beta.\n\n"
                      f"Droidipelago can switch {t} to that version for you" + ("" if self.windows else " (and to \"Linux x86 (FEX)\")")
                      + f". Steam then downloads it the next time you open Steam.\n\n{changes} Switch it?")
        try:
            say(sm.steam_setup(str(self.steam["app_id"]), folder, branch, work, self.windows))
        except sm.Fail as e:
            say(f"Steam set-up did not work ({e.code} {e.detail}); falling back to the manual steps")
            self.steam_first(e)
            return
        once = f" When it is there, start {t} once from Steam, to its first screen, and close it." if self.windows and what == "install" else ""
        raise Stop(f"Done: Steam is set up for {t}. Now open Steam in DroidDeck and leave it open until {t} has finished downloading (it "
                   f"starts by itself; you can watch it under Downloads).{once} Then close Steam and start this game file again.",
                   "Steam is set up", ok=True)

    def steam_first(self, e):
        if e.code == "steam-running":
            raise Stop("Steam is open, so its settings could not be changed (Steam writes them back when it closes). Close Steam in "
                       "DroidDeck, then start this game file again.")
        if e.code == "no-steam":
            raise Stop("DroidDeck's Steam has not been set up on this device yet. Open Steam in DroidDeck and sign in once, close it, "
                       "then start this game file again.")

    def prepare_steam_starts(self):
        work = os.path.join(self.base, "steam")
        os.makedirs(work, exist_ok=True)
        self.install(work)
        self.ready_for_steam(work)

    def ready_for_steam(self, work):
        """Steam starts the game through steam_wrap.sh: its Wine prefix and the launch option."""
        t, appid, inst = self.title, str(self.steam["app_id"]), self.inst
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
            if pattern.endswith("*?"):                   # (a * at the end is the rest of the line)
                pattern = pattern[:-1]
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
            # (Those of a Windows game go through a file with one to a line.)
            self.put("ARG", " ".join(self.fill(a).splitlines()) if self.windows else self.fill(a))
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
        looks = rc.look_at_game(self.copy, program, self.kind, glibc_here(), self.starts == "steam")
        if not self.windows:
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

def fingerprint(folder):
    """A value that changes when a file in folder or in the folders right below it does: a copy in roms has no build number."""
    h = hashlib.sha256()
    for d, dirs, names in os.walk(folder):
        dirs.sort()
        if d != folder:
            dirs[:] = []
        for n in sorted(names):
            st = os.stat(os.path.join(d, n))
            h.update(f"{os.path.relpath(os.path.join(d, n), folder)} {st.st_size} {int(st.st_mtime)}\n".encode("utf-8", "surrogateescape"))
    return h.hexdigest()


def private(text, ident=""):
    """text without anything that says who or where the player is. ident: the game's id."""
    for var, name in (("DATA", "<game data>"), ("APP", "<runtime>"), ("BASE", "<Droidipelago data>"), ("SHARED", "Droidipelago")):
        if len(env(var)) > 1:
            text = text.replace(env(var), name)
    home = os.path.expanduser("~")
    text = text.replace(home, "~") if len(home) > 1 else text
    # (A game file named after its game says nothing about the player, and taking that out would hide the game's file names.)
    for var in ("SERVER", "PASSWORD", *(() if ident and rc.game_id(env("NAME")) == ident else ("FILE", "NAME")), "SLOT"):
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
    lines += [f"System: C library {g[0]}.{g[1]}" if g else "System: unknown", f"Result: {verdict}", "", private(text, game.id if game else "")]
    if game and game.notes:
        lines += ["", "What was done:"] + ["  " + private(n, game.id) for n in game.notes]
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
                          "line out of the game file and start it again. Only that shows whether the game really runs."
                          + "".join(f"\n\n{n[0].upper()}{n[1:]}" for n in game.notes if n.startswith("may not work: ")), value)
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
