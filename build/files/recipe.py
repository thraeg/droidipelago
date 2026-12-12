"""Reads and checks game recipes: the text files that say how Droidipelago starts a PC game (docs/RECIPES.md).

usage, on a PC, for someone writing a recipe (needs Python 3.8+ and PyYAML: python -m pip install pyyaml):
  python recipe.py check my-game.yaml                        is the recipe written correctly, and what would it do?
  python recipe.py check my-game.yaml --game-folder FOLDER   also look at an installed copy of the game
  python recipe.py check my-game.yaml --download             also download its mods, and check their checksums
  python recipe.py sha256 https://.../mod.zip                the checksum line for a download
Exit code: 0 when nothing is wrong, 1 when something is.

On a handheld, pcgame.py uses this file for the launcher.

A recipe is data, and may come from a stranger. Nothing in it is ever run as a command or as code: every field
below has a fixed meaning, an unknown field is an error, files are written only in the folders a recipe can name,
and every download needs its sha256. What it can do, once the player has agreed to it: start the program it names,
which can then do whatever any program on DroidDeck can.
"""
import difflib
import hashlib
import os
import re
import sys
import urllib.parse

FORMAT = 1                                      # the "recipe:" line; raised when old recipes would change meaning
MAX_BYTES = 64 * 1024
ENDINGS = (".yaml", ".yml", ".yaml.txt", ".yml.txt")         # (phone text editors like to add .txt)

KINDS = {
    "bundled": "a game program that comes inside Droidipelago",
    "linux-download": "a free Linux game, downloaded or copied in as an archive",
    "steam-linux": "the Linux version of a Steam game, with mods",
    "steam-windows": "the Windows version of a Steam game, run by DroidDeck's Proton",
    "steam-starts": "a Windows game that only starts from Steam itself",
    "archipelago": "a game that is part of Archipelago or of an .apworld",
}
COPY_KINDS = ("linux-download", "steam-linux", "steam-windows")         # Droidipelago makes its own copy of these
STEAM_KINDS = ("steam-linux", "steam-windows", "steam-starts")
# Clients that need code of their own (proton_client.py), by the kind they work with.
OWN_CLIENTS = {"undertale": "steam-windows", "wargroove": "steam-starts"}


# ---------------------------------------------------------------- reading: YAML with every value as text

class Text(str):
    """One value as written, with its line. quoted: it was in quotes (then "true" and "5" stay text in JSON)."""
    line = 0
    quoted = False


class Map(dict):
    line = 0


class List(list):
    line = 0


class Problems(Exception):
    """What is wrong with a recipe: [(line number or 0, sentence)]."""

    def __init__(self, items):
        super().__init__("; ".join(text for _, text in items))
        self.items = items


def _yaml_words(err, text):
    """PyYAML's complaint as (line, a sentence for someone who has never heard of YAML)."""
    mark = getattr(err, "problem_mark", None) or getattr(err, "context_mark", None)
    line = mark.line + 1 if mark else 0
    what = f"{getattr(err, 'context', '') or ''} {getattr(err, 'problem', '') or err}"
    if "\t" in (text.split("\n") + [""] * 2)[max(line - 1, 0)]:
        return line, "this line has a tab in it. Use spaces to move a line to the right."
    if "mapping values are not allowed" in what:
        return line, ("there is a second  :  on this line, or the line above it was not finished. A value with  :  in "
                      "it must be in quotes, like  \"a: b\".")
    if "quoted scalar" in what:
        return line, "a quote was opened here or above and never closed."
    if "flow" in what:
        return line, "a [ or { was opened and not closed, or a comma is missing."
    if "special characters" in what or "unacceptable character" in what:
        return line, "there is a character here that cannot be in a recipe. Save the file as plain UTF-8 text."
    if "could not find expected ':'" in what:
        return line, "this line, or the one above it, needs the form  name: value."
    if "expected <block end>" in what or "block" in what:
        return line, ("this line does not line up with the ones above it. Lines that belong together must start with "
                      "the same number of spaces.")
    return line, f"this line could not be read ({what.strip()})."


def read(text):
    """The recipe's text as Map, List and Text. Raises Problems."""
    import yaml
    if len(text.encode("utf-8", "replace")) > MAX_BYTES:
        raise Problems([(0, f"the file is larger than {MAX_BYTES // 1024} KB, so it is not a recipe.")])
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    try:
        for ev in yaml.parse(text, Loader=loader):
            if isinstance(ev, yaml.AliasEvent) or getattr(ev, "anchor", None):
                raise Problems([(ev.start_mark.line + 1, "a value here starts with & or *, which has a special meaning. "
                                 "Put it in quotes.")])
            if isinstance(ev, (yaml.ScalarEvent, yaml.CollectionStartEvent)) and ev.tag:
                raise Problems([(ev.start_mark.line + 1, "a value here starts with !, which has a special meaning. "
                                 "Put it in quotes.")])
        node = yaml.compose(text, Loader=loader)
    except yaml.YAMLError as err:
        raise Problems([_yaml_words(err, text)])
    except RecursionError:
        raise Problems([(0, "the file has too many levels inside each other, so it is not a recipe.")])
    found = []

    def build(n):
        line = n.start_mark.line + 1
        if isinstance(n, yaml.ScalarNode):
            out = Text(n.value)
            out.quoted = bool(n.style)       # (None or "" for a plain one, by which of PyYAML's readers it is)
        elif isinstance(n, yaml.SequenceNode):
            out = List(build(v) for v in n.value)
        else:
            out = Map()
            # {slot} without quotes is YAML's short form of a block with one name in it.
            if n.flow_style and len(n.value) == 1 and getattr(n.value[0][1], "value", None) == "":
                word = n.value[0][0].value
                found.append((line, f'a value that starts with {{{word}}} must be in quotes, like  "{{{word}}}".'))
            for k, v in n.value:
                if not isinstance(k, yaml.ScalarNode):
                    found.append((k.start_mark.line + 1, "a name is expected before the  :"))
                    continue
                key = Text(k.value)
                key.line = k.start_mark.line + 1
                if key in out:
                    found.append((key.line, f"\"{key}\" is there twice. Keep one of them."))
                val = build(v)
                val.line = key.line if not isinstance(v, yaml.ScalarNode) else val.line
                out[key] = val
        out.line = line
        return out

    tree = build(node) if node is not None else None
    if not isinstance(tree, Map):
        raise Problems([(1, "this is not a recipe: it needs lines of the form  name: value.")])
    if found:
        raise Problems(found)
    return tree


# ---------------------------------------------------------------- placeholders: {slot} and friends

VALUES = {
    "slot": "the player's name in the room",
    "address": "the room's address and port, such as archipelago.gg:12345",
    "address_as_given": "the same, with wss:// in front if the player wrote it",
    "host": "the room's address without the port",
    "host_as_given": "the same, with wss:// in front if the player wrote it",
    "port": "the room's port",
    "password": "the room's password",
    "screen_width": "the screen's width in pixels",
    "screen_height": "the screen's height in pixels",
}
# Folders. "write" ones are the only places a recipe's files: steps may write to.
FOLDERS = {
    "own": ("write", None, "this game's own folder on the device, for its settings and saves"),
    "copy": ("write", COPY_KINDS, "Droidipelago's copy of the game"),
    "windows_user": ("write", ("steam-windows",), "the Windows user folder of the game (C:\\users\\steamuser)"),
    "unity_settings": ("write", ("steam-linux", "linux-download"), "where Unity games keep their settings on Linux"),
    "home": ("write", ("bundled", "steam-linux", "linux-download"), "the home folder: only a folder in it that starts with a dot"),
    "needed": ("read", ("bundled", "linux-download"), "the file or folder named under needs:"),
    "program_folder": ("read", ("bundled",), "the folder of the game's program inside Droidipelago"),
}
PLACEHOLDER = re.compile(r"\{\{([a-z_]+)\}\}|\{([a-z_]+)\}")
# Folders in the home folder that belong to something else: a recipe may not write there.
HOME_TAKEN = {".bash", ".bashrc", ".bash_profile", ".bash_login", ".bash_logout", ".profile", ".zshrc", ".ssh", ".gnupg",
              ".config", ".local", ".cache", ".steam", ".steampath", ".steampid", ".wine", ".mozilla", ".git", ".gitconfig",
              ".pki", ".dbus", ".java", ".android", ".droiddeck", ".fex-emu", ".var", ".netrc", ".npmrc", ".xinitrc", ".xsessionrc"}


def fill(text, values):
    """text with {name} replaced from values; {{name}} gives a plain {name}."""
    return PLACEHOLDER.sub(lambda m: "{%s}" % m.group(1) if m.group(1) else str(values[m.group(2)]), text)


def placeholders(text):
    return [m.group(2) for m in PLACEHOLDER.finditer(text) if m.group(2)]


def a_kind(kind):
    return ("an " if kind.startswith("a") else "a ") + kind


def did_you_mean(word, known):
    near = difflib.get_close_matches(word, known, 1, 0.6)
    return f" Did you mean \"{near[0]}\"?" if near else ""


# ---------------------------------------------------------------- the fields

class Checker:
    """Collects everything wrong with one recipe, so that its writer sees all of it at once."""

    def __init__(self, tree, trusted):
        self.tree, self.trusted = tree, trusted
        self.problems = []
        self.kind = ""

    def bad(self, where, text):
        self.problems.append((getattr(where, "line", 0) or 0, text))

    # ---- shapes: each returns the value, or None after noting what is wrong
    def fields(self, m, where, known, required=()):
        """The Map m has only known fields and all required ones."""
        if not isinstance(m, Map):
            self.bad(m, f"{where} needs its own lines below it, moved to the right, of the form  name: value.")
            return False
        for k in m:
            if k not in known:
                self.bad(k, f"\"{k}\" is not something {where} can have.{did_you_mean(k, known)}")
        for k in required:
            if k not in m:
                self.bad(m, f"{where} has no \"{k}:\" line.")
        return True

    def text(self, m, key, pattern=None, shape=""):
        v = m.get(key)
        if v is None:
            return None
        if not isinstance(v, Text):
            self.bad(v, f"\"{key}\" needs one value, on the same line.")
            return None
        if not v.strip():
            self.bad(v, f"\"{key}\" has no value.")
            return None
        if "\0" in v or pattern and not re.fullmatch(pattern, v):
            self.bad(v, f"\"{key}: {short(v)}\" is not right{': it must be ' + shape if shape else ''}.")
            return None
        return v

    def texts(self, m, key):
        """A list of values; one value alone counts as a list of one."""
        v = m.get(key)
        if v is None:
            return []
        if isinstance(v, Text):
            one = List([v])
            one.line = v.line
            v = one
        if not isinstance(v, List) or not all(isinstance(x, Text) for x in v):
            self.bad(v, f"\"{key}\" needs a list: one value per line, each after a dash.")
            return []
        for x in v:
            if not x:
                self.bad(x, f"\"{key}\" has an empty value in its list.")
        return v

    def maps(self, m, key, where):
        v = m.get(key)
        if v is None:
            return []
        if not isinstance(v, List):
            self.bad(v, f"\"{key}\" needs a list: each {where} starts with a dash.")
            return []
        return v

    def choice(self, m, key, options):
        v = self.text(m, key)
        if v is not None and v not in options:
            self.bad(v, f"\"{key}: {short(v)}\" is not one of: {', '.join(options)}.{did_you_mean(v, options)}")
            return None
        return v

    def yes(self, m, key):
        v = self.text(m, key)
        if v is None:
            return False
        if v.lower() not in ("yes", "no", "true", "false"):
            self.bad(v, f"\"{key}\" must be yes or no.")
        return v.lower() in ("yes", "true")

    def number(self, m, key, low, high):
        v = self.text(m, key, r"[0-9]{1,9}", "a whole number")
        if v is not None and not low <= int(v) <= high:
            self.bad(v, f"\"{key}\" must be between {low} and {high}.")
            return None
        return v

    # ---- what values may say
    def inside(self, v, what):
        """v is a path inside a folder: relative, with / between its parts, and no way out."""
        if v is None:
            return None
        if "\\" in v:
            self.bad(v, f"{what}: write  /  between folders, not  \\ .")
        elif v.startswith(("/", "~")) or re.match(r"[A-Za-z]:", v):
            self.bad(v, f"{what}: \"{short(v)}\" must be a place inside the game's folder, without  /  or a drive letter in front.")
        elif any(p in ("", ".", "..") for p in v.rstrip("/").split("/")) or "\n" in v or "\0" in v:
            self.bad(v, f"{what}: \"{short(v)}\" may not contain  ..  or empty parts.")
        else:
            return v
        return None

    def holds(self, v, names, what):
        """Every {placeholder} in v is one of names."""
        for p in placeholders(v):
            if p in names:
                continue
            if p in FOLDERS:
                self.bad(v, f"{what}: {{{p}}} ({FOLDERS[p][2]}) cannot be used in {a_kind(self.kind)} recipe here.")
            else:
                self.bad(v, f"{what}: {{{p}}} is not a name Droidipelago knows.{did_you_mean(p, [*VALUES, *FOLDERS])} "
                            f"(For the text itself, write {{{{{p}}}}}.)")

    def folder_names(self, write=False):
        return [n for n, (mode, kinds, _) in FOLDERS.items()
                if (kinds is None or self.kind in kinds) and (mode == "write" or not write)
                and (n != "needed" or "needs" in self.tree)]

    def place(self, v, what, write):
        """v is {folder}/path, in a folder this recipe may read (write: write to)."""
        if v is None:
            return None
        names = self.folder_names(write)
        m = re.fullmatch(r"\{([a-z_]+)\}(?:/(.*))?", v, re.S)
        if not m or m.group(1) not in names:
            verb = "write to" if write else "use"
            self.bad(v, f"{what}: \"{short(v)}\" must start with a folder this recipe may {verb}: "
                        + ", ".join("{%s}" % n for n in names) + ".")
            return None
        rest = m.group(2)
        if rest is not None and self.inside(_like(rest, v), what) is None:
            return None
        if write and not rest:
            self.bad(v, f"{what}: \"{v}\" is a folder; name the file in it.")
            return None
        if m.group(1) == "home":
            top, _, below = (rest or "").partition("/")
            if not re.fullmatch(r"\.[A-Za-z0-9][A-Za-z0-9 _.-]*", top) or top.lower() in HOME_TAKEN or (write and not below):
                self.bad(v, f"{what}: in {{home}}, only a folder of the game's own that starts with a dot may be used, such as  "
                            "{home}/.MyGame/settings.txt .")
                return None
        return v

    def download(self, m, what):
        """url:, version: and sha256: of something fetched from the internet."""
        url = self.text(m, "url")
        if url is not None:
            u = urllib.parse.urlsplit(url)
            if u.scheme != "https" or not u.hostname or u.username or u.password or re.search(r"\s", url):
                self.bad(url, f"{what}: the address must start with https:// and have no name or password in it.")
        if "sha256" not in m:
            self.bad(m, f"{what} has no \"sha256:\" line. It makes sure every player gets the same file you tried. "
                        "\"recipe.py sha256 <address>\" prints it.")
        else:
            self.text(m, "sha256", r"[0-9a-fA-F]{64}", "64 letters and digits (a sha256 checksum)")
        self.text(m, "version")


def _like(new, old):
    t = Text(new)
    t.line = getattr(old, "line", 0)
    return t


def short(v, n=60):
    v = " ".join(str(v).split())
    return v if len(v) <= n else v[:n - 3] + "..."


# Variables a recipe may not set: they change which code runs, or belong to the launcher, Steam or DroidDeck.
ENV_REFUSED = re.compile(r"(LD_|PYTHON|BASH|XDG_|AP_|DROID|DD_|FEX_|STEAM|MONO_|GCONV|LC_|DBUS|SSL_|PROTON_)|"
                         r"(PATH|HOME|ENV|IFS|SHELL|SHELLOPTS|PS4|USER|DISPLAY|TMPDIR|WINEPREFIX|WINESERVER|WINELOADER|WINE|LANG)$")

TOP = ("recipe", "name", "also", "kind", "archipelago_game", "about", "memory_mb", "parts", "needs", "program", "download",
       "steam", "mods", "copy_whole", "copy_files", "keep_files", "remove", "patches", "files", "start", "client", "tell_player")
NAME = r"[^\"\\/{}\x00-\x1f]{1,80}"


def check(tree, trusted=False):
    """Everything wrong with the recipe, as [(line, sentence)], in the order of the file. trusted: it came with
    Droidipelago (only those may name programs inside the runtime or pins from the community snapshot)."""
    c = Checker(tree, trusted)
    v = c.text(tree, "recipe")
    if v is None:
        c.bad(tree, f"the first line must be  recipe: {FORMAT}")
    elif not v.isdigit():
        c.bad(v, f"\"recipe\" must be the number {FORMAT}.")
    elif int(v) > FORMAT:
        # Its other lines may mean something this version cannot know, so nothing more is said about them.
        return [(v.line, f"this recipe needs a newer Droidipelago (it has recipe: {v}, and this one reads up to {FORMAT}).")]
    elif int(v) < 1:
        c.bad(v, f"\"recipe\" must be the number {FORMAT}.")
    c.kind = c.choice(tree, "kind", KINDS) or ""
    c.fields(tree, "a recipe", TOP, ("name", "kind"))
    c.text(tree, "name", NAME, "a short name without quotes, slashes or braces")
    c.text(tree, "archipelago_game")
    c.text(tree, "about")
    c.text(tree, "tell_player")
    c.number(tree, "memory_mb", 100, 16000)
    for a in c.texts(tree, "also"):
        if not re.fullmatch(r"[a-z0-9]+", a):
            c.bad(a, f"also: \"{short(a)}\" must be small letters and digits only, as in  GAME=doom2 .")
    parts = c.texts(tree, "parts")
    if not c.kind:
        return sorted(c.problems, key=lambda p: p[0])

    # ---- which fields this kind has
    only = {"parts": ("bundled",), "program": ("bundled", "linux-download"), "download": ("linux-download",),
            "needs": ("bundled", "linux-download"),
            "steam": STEAM_KINDS, "mods": COPY_KINDS, "copy_whole": COPY_KINDS, "copy_files": COPY_KINDS,
            "keep_files": COPY_KINDS, "remove": COPY_KINDS, "patches": COPY_KINDS, "files": tuple(k for k in KINDS if k not in ("steam-starts", "archipelago")),
            "start": tuple(k for k in KINDS if k != "steam-starts"), "tell_player": ("steam-starts",)}
    for key, kinds in only.items():
        if key in tree and c.kind not in kinds:
            k = next(x for x in tree if x == key)
            c.bad(k, f"{a_kind(c.kind)} recipe cannot have \"{key}\". It is for: {', '.join(kinds)}.")
    for key, kinds in (("program", ("bundled", "linux-download")), ("steam", STEAM_KINDS)):
        if c.kind in kinds and key not in tree:
            c.bad(tree, f"{a_kind(c.kind)} recipe needs a \"{key}:\" line.")
    if c.kind == "bundled" and not trusted:
        c.bad(tree["kind"], "\"bundled\" is only for the games that come inside Droidipelago. For a Linux game of your own, "
              "use  kind: linux-download .")
    for p in parts:
        if not re.fullmatch(r"[a-z0-9]+", p):
            c.bad(p, f"parts: \"{short(p)}\" is not the name of a part.")

    _check_source(c)
    _check_copy(c)
    for step in c.maps(tree, "files", "step"):
        _check_step(c, step)
    _check_start(c)
    _check_client(c)
    return sorted(c.problems, key=lambda p: p[0])


def _check_source(c):
    tree = c.tree
    if c.kind in ("bundled", "linux-download"):
        c.inside(c.text(tree, "program"), "program")
    needs = tree.get("needs")
    if needs is not None and c.fields(needs, "needs", ("file", "folder", "also_look_in", "must_have", "message"), ("message",)):
        if ("file" in needs) == ("folder" in needs):
            c.bad(needs, "needs must name one thing the player copies in: a \"file:\" or a \"folder:\".")
        for k in ("file", "folder", "also_look_in"):
            c.text(needs, k, NAME, "one file or folder name")
        c.texts(needs, "must_have")
        if "must_have" in needs and "folder" not in needs:
            c.bad(needs["must_have"], "\"must_have\" lists what is inside a folder, and needs names a file.")
        msg = c.text(needs, "message")
        if msg is not None:
            for p in placeholders(msg):
                if p != "wanted":
                    c.bad(msg, f"needs: the message can only use {{wanted}}, the name that was looked for, not {{{p}}}.")
    if c.kind == "linux-download":
        dl = tree.get("download")
        if dl is None and needs is None:
            c.bad(tree, "a linux-download recipe needs either \"download:\" (an address) or \"needs:\" (an archive the player copies in).")
        if dl is not None and needs is not None:
            c.bad(dl, "a recipe can have \"download:\" or \"needs:\", not both.")
        if dl is not None and c.fields(dl, "download", ("url", "version", "sha256"), ("url",)):
            c.download(dl, "download")
        if needs is not None and isinstance(needs, Map) and not str(needs.get("file", ".zip")).lower().endswith(ARCHIVES):
            c.bad(needs.get("file"), f"needs: the game must be copied in as one archive ({', '.join(ARCHIVES)}). DroidDeck does "
                  "not start Droidipelago correctly when there is a loose Linux program in its folder.")
    steam = tree.get("steam")
    if steam is None or c.kind not in STEAM_KINDS:
        return
    if not c.fields(steam, "steam", ("app_id", "program", "folder", "branch", "branch_name", "or_unity", "unity_data", "must_have",
                                     "version"), ("app_id", "program")):
        return
    c.text(steam, "app_id", r"[1-9][0-9]{0,9}", "the number in the game's address in the Steam store")
    c.inside(c.text(steam, "program"), "steam: program")
    c.text(steam, "folder", NAME, "the name of the game's folder in steamapps/common")
    c.text(steam, "branch", r"[A-Za-z0-9._ -]{1,60}", "the name of a Steam beta")
    c.text(steam, "branch_name", r"[^\"\\{}\x00-\x1f]{1,80}", "the beta as Steam's list shows it")
    c.text(steam, "version", r"[A-Za-z0-9._ -]{1,30}", "a version number")
    c.text(steam, "or_unity", r"[0-9.]{1,20}", "the start of a Unity version, such as 2020.")
    c.inside(c.text(steam, "unity_data"), "steam: unity_data")
    for k in ("branch_name", "or_unity"):
        if k in steam and "branch" not in steam:
            c.bad(steam[k], f"steam: \"{k}\" only means something together with \"branch\".")
    if ("or_unity" in steam) != ("unity_data" in steam):
        c.bad(steam, "steam: \"or_unity\" and \"unity_data\" go together.")
    if "branch" in steam and c.kind != "steam-linux":
        c.bad(steam["branch"], "steam: \"branch\" only works in a steam-linux recipe so far.")
    for f in c.texts(steam, "must_have"):
        c.inside(f, "steam: must_have")


ARCHIVES = (".zip", ".tar.gz", ".tgz", ".tar.xz", ".tar.bz2")


def _check_copy(c):
    tree = c.tree
    if c.kind not in COPY_KINDS:
        return
    for mod in c.maps(tree, "mods", "mod"):
        if not c.fields(mod, "a mod", ("name", "pinned", "url", "version", "sha256", "into", "keep_top_folder", "archive_inside")):
            continue
        name = c.text(mod, "name", NAME, "a short name") or c.text(mod, "pinned", NAME, "a name") or ""
        what = f"the mod {name}".strip()
        if "pinned" in mod:
            if not c.trusted:
                c.bad(mod["pinned"], f"{what}: \"pinned\" is only for recipes that come with Droidipelago. Use url:, version: and sha256:.")
            for k in ("url", "version", "sha256"):
                if k in mod:
                    c.bad(mod[k], f"{what}: a pinned mod has its {k} in Droidipelago's own list already.")
        else:
            if "name" not in mod or "url" not in mod:
                c.bad(mod, "a mod needs a \"name:\" and a \"url:\".")
            c.download(mod, what)
        if "into" in mod:
            c.inside(c.text(mod, "into"), f"{what}: into")
        c.yes(mod, "keep_top_folder")
        c.inside(c.text(mod, "archive_inside"), f"{what}: archive_inside")
    for key in ("copy_whole", "remove", "keep_files"):
        for f in c.texts(tree, key):
            c.inside(f, key)
    for pair in c.maps(tree, "copy_files", "copy"):
        if c.fields(pair, "copy_files", ("from", "to"), ("from", "to")):
            c.inside(c.text(pair, "from"), "copy_files: from")
            c.inside(c.text(pair, "to"), "copy_files: to")
    for p in c.maps(tree, "patches", "patch"):
        if c.fields(p, "patches", ("file", "with", "original_sha256"), ("file", "with", "original_sha256")):
            c.inside(c.text(p, "file"), "patches: file")
            w = c.inside(c.text(p, "with"), "patches: with")
            if w is not None and (w.count("/") < 1 or not w.endswith((".bsdiff", ".bsdiff4"))):
                c.bad(w, "patches: \"with\" names a .bsdiff file in the game's world, such as  mygame/data/patch.bsdiff .")
            c.text(p, "original_sha256", r"[0-9a-fA-F]{64}", "64 letters and digits (a sha256 checksum)")


STEPS = {                                       # step: (what it needs besides, what it may have)
    "link": (("to",), ()),
    "link_everything_in": (("into",), ("except",)),
    "write": ((), ("text", "start_from", "replace", "when", "or_when_it_has")),
    "write_json": (("set",), ("when",)),
    "update_json": (("set",), ("set_if_missing",)),
}


def _check_step(c, step):
    if not isinstance(step, Map):
        c.bad(step, "each step under files starts with a dash and one of: " + ", ".join(STEPS) + ".")
        return
    acts = [k for k in step if k in STEPS]
    if len(acts) != 1:
        odd = next(iter(step), "")
        c.bad(step, "each step under files needs exactly one of: " + ", ".join(STEPS) + "."
              + (did_you_mean(odd, STEPS) if not acts else ""))
        return
    act = acts[0]
    need, may = STEPS[act]
    c.fields(step, f"a \"{act}\" step", (act, *need, *may), need)
    values = list(VALUES)
    if act == "link_everything_in":
        c.place(c.text(step, act), act, False)
        if c.text(step, "into") not in (None, "{own}"):
            c.bad(step["into"], "link_everything_in: \"into\" must be {own}.")
        c.texts(step, "except")
        return
    c.place(c.text(step, act), act, True)
    if act == "link":
        c.place(c.text(step, "to"), "link: to", False)
    elif act == "write":
        if ("text" in step) == ("start_from" in step):
            c.bad(step, "a \"write\" step needs either \"text:\" (what to write) or \"start_from:\" (a file to copy).")
        c.choice(step, "when", ("missing", "always"))
        if step.get("text") is not None and isinstance(step["text"], Text):
            c.holds(step["text"], values, "write: text")
        c.place(c.text(step, "start_from"), "write: start_from", False)
        c.text(step, "or_when_it_has")
        for r in c.maps(step, "replace", "replacement"):
            if c.fields(r, "replace", ("find", "with"), ("find", "with")):
                f = c.text(r, "find")
                if f is not None and ("\n" in f or f.count("*") > 3 or not f.strip("*")):
                    c.bad(f, "replace: \"find\" is a piece of one line, with at most three  *  for the part that differs.")
                w = r.get("with")
                if isinstance(w, Text):
                    c.holds(w, values, "replace: with")
    else:
        c.choice(step, "when", ("missing", "always"))
        for key in ("set", "set_if_missing"):
            if key in step:
                if not isinstance(step[key], Map):
                    c.bad(step[key], f"{act}: \"{key}\" needs its own lines below it, of the form  name: value.")
                else:
                    _check_json(c, step[key], act)


def _check_json(c, v, what):
    if isinstance(v, Map):
        for x in v.values():
            _check_json(c, x, what)
    elif isinstance(v, List):
        for x in v:
            _check_json(c, x, what)
    else:
        c.holds(v, list(VALUES), what)


def _check_start(c):
    start = c.tree.get("start")
    if start is None:
        if c.kind == "archipelago":
            c.bad(c.tree, "an archipelago recipe needs \"start:\" with a \"component:\" line.")
        return
    known = {"archipelago": ("component", "arguments", "password_arguments", "environment"),
             "steam-windows": ("folder", "wait_for_room")}.get(
        c.kind, ("arguments", "password_arguments", "environment", "folder", "wait_for_room", "one_core", "strict_memory"))
    if not c.fields(start, "start", known, ("component",) if c.kind == "archipelago" else ()):
        return
    c.text(start, "component", r"[^\x00-\x1f]{1,80}", "the client's name as Archipelago's launcher shows it")
    for key in ("arguments", "password_arguments"):
        for a in c.texts(start, key):
            c.holds(a, [*VALUES, *c.folder_names()], f"start: {key}")
    if "folder" in start:
        c.text(start, "folder", r"[a-z0-9]{1,30}", "one short folder name")
    env = start.get("environment")
    if env is not None and c.fields(env, "environment", list(env) if isinstance(env, Map) else ()):
        for k, v in env.items():
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,60}", k):
                c.bad(k, f"environment: \"{short(k)}\" is not a name for a setting (letters, digits and _ only).")
            elif ENV_REFUSED.match(k.upper()):
                c.bad(k, f"environment: a recipe may not set {k}.")
            elif not isinstance(v, Text):
                c.bad(v, f"environment: {k} needs one value, on the same line.")
            else:
                c.holds(v, [*VALUES, *c.folder_names()], f"environment: {k}")
    for k in ("wait_for_room", "one_core", "strict_memory"):
        c.yes(start, k)


def _check_client(c):
    v = c.tree.get("client")
    if v is None:
        return
    if isinstance(v, Map):
        if c.fields(v, "client", ("component",), ("component",)):
            c.text(v, "component", r"[^\x00-\x1f]{1,80}", "the client's name as Archipelago's launcher shows it")
        if c.kind in ("archipelago", "steam-starts"):
            c.bad(v, f"a client's component cannot be used in {a_kind(c.kind)} recipe.")
        return
    name = c.choice(c.tree, "client", ("text", *OWN_CLIENTS))
    if name in OWN_CLIENTS and c.kind != OWN_CLIENTS[name]:
        c.bad(v, f"client: \"{name}\" only works in a {OWN_CLIENTS[name]} recipe.")
    if c.kind == "steam-starts" and name in (None, "text"):
        c.bad(v, "a steam-starts recipe needs a client that Droidipelago can start beside the game: " + ", ".join(
            n for n, k in OWN_CLIENTS.items() if k == c.kind) + ".")


# ---------------------------------------------------------------- finding recipes

def game_id(name):
    """A GAME= value, or a recipe's file name without its ending, as the name Droidipelago goes by: small letters,
    digits, - and _ only. It names folders and is part of Steam's launch option (a command line), so nothing else may be in it."""
    return re.sub(r"[^a-z0-9_-]", "", name.lower())


def recipe_files(folder):
    """{id: path} for the recipes in a folder (not in folders inside it)."""
    out = {}
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return out
    for n in names:
        end = next((e for e in ENDINGS if n.lower().endswith(e)), None)
        if end and not n.startswith(".") and os.path.isfile(os.path.join(folder, n)):
            gid = game_id(n[:-len(end)])
            if gid:
                out.setdefault(gid, os.path.join(folder, n))
    return out


def _text_of(path):
    with open(path, "rb") as f:
        raw = f.read(MAX_BYTES + 1)
    return raw.decode("utf-8-sig", "replace")


def quick(path):
    """(name, aliases) without reading the file as YAML, which is slow on a handheld for every recipe there is."""
    text = _text_of(path)
    name = re.search(r"^name:[ \t]*[\"']?(.*?)[\"']?[ \t]*(?:#.*)?$", text, re.M)
    also = re.search(r"^also:[ \t]*(.*(?:\n[ \t]*-.*)*)", text, re.M)
    return (name.group(1) if name else ""), (re.findall(r"[a-z0-9]+", also.group(1).split("#")[0]) if also else [])


def find(game, own, shipped):
    """(id, path, "own" or "shipped") of the recipe for a GAME= value, or None. The player's own recipe comes before
    Droidipelago's for the same game, and a recipe's file name before any "also" name."""
    want = game_id(game)
    sets = [("own", recipe_files(own) if own else {}), ("shipped", recipe_files(shipped))]
    for whose, files in sets:
        if want in files:
            return want, files[want], whose
    for whose, files in sets:
        for gid, path in files.items():
            if want and want in quick(path)[1]:
                # (The name of one of Droidipelago's games still gives the player's recipe for it, if there is one.)
                mine = sets[0][1].get(gid)
                return (gid, mine, "own") if mine else (gid, path, whose)
    return None


class Recipe:
    def __init__(self, path, trusted=False):
        self.path, self.trusted = path, trusted
        base = os.path.basename(path)
        end = next((e for e in ENDINGS if base.lower().endswith(e)), "")
        self.id = game_id(base[:len(base) - len(end)])
        with open(path, "rb") as f:
            raw = f.read(MAX_BYTES + 1)
        self.sha256 = hashlib.sha256(raw).hexdigest()
        self.tree = read(raw.decode("utf-8-sig", "replace"))
        problems = check(self.tree, trusted)
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", self.id):
            problems.insert(0, (0, f"the file's name, {base}, may only have letters, digits, - and _ before .yaml: it is what "
                                   "the player writes after GAME=."))
        if problems:
            raise Problems(problems)

    def get(self, key, default=None):
        return self.tree.get(key, default)

    @property
    def kind(self):
        return str(self.tree["kind"])

    @property
    def name(self):
        return str(self.tree["name"])


def is_yes(value):
    return str(value or "").lower() in ("yes", "true")


def list_of(tree, key):
    """A list field: [] when missing, [value] for one value alone."""
    v = (tree or {}).get(key)
    return [] if v is None else [v] if isinstance(v, Text) else list(v)


# ---------------------------------------------------------------- what a recipe does, in plain words

# May a recipe that did not come with Droidipelago download something and run it? Off until the maintainer has decided
# (docs/RECIPES-DESIGN.md). Everything for it is here and tested: this is the one switch.
PLAYER_DOWNLOADS = False
NO_DOWNLOADS = ("it downloads a game or mods, and Droidipelago does not support that yet in a recipe that did not come with it. "
                "A linux-download recipe can use  needs:  instead, for an archive the player copies in.")


def not_yet(r, trusted):
    """Why this version does not start a recipe that is written correctly, or ""."""
    return NO_DOWNLOADS if not trusted and not PLAYER_DOWNLOADS and downloads(r) else ""


def downloads(r):
    """[(name, version, address, sha256)] for what the recipe itself names (not pins from the snapshot)."""
    out = []
    d = r.get("download")
    if d:
        out.append((r.name, d.get("version", ""), str(d["url"]), str(d["sha256"]).lower()))
    for m in r.get("mods") or []:
        if "url" in m:
            out.append((str(m["name"]), m.get("version", ""), str(m["url"]), str(m["sha256"]).lower()))
    return out


def what_it_does(r):
    """Sentences for the question before a recipe from someone else runs, and for the dry run."""
    out, t = [], r.tree
    steam = t.get("steam") or {}
    hosts = [urllib.parse.urlsplit(u).hostname for _, _, u, _ in downloads(r)]
    if hosts:
        n = len(hosts)
        names = ", ".join(x[0] for x in downloads(r)[:4]) + (", ..." if n > 4 else "")
        out.append(f"Downloads {n} file{'s' if n > 1 else ''} ({names}) from {', '.join(dict.fromkeys(hosts))}, and runs "
                   f"what is in {'them' if n > 1 else 'it'}.")
    if r.kind == "linux-download" and t.get("needs"):
        out.append(f"Unpacks and runs {t['needs'].get('file')} from your roms folder.")
    if r.kind in ("steam-linux", "steam-windows"):
        out.append(f"Makes its own copy of {r.name} from your Steam game (Steam's copy stays as it is), changes the copy and runs it.")
    if r.kind == "steam-linux":
        out.append(f"May offer to change {r.name}'s settings in your Steam (it asks first).")
    if r.kind == "steam-starts":
        out.append(f"Asks to add a launch option to {r.name} in your Steam, and has Steam start the game.")
    if r.kind == "archipelago":
        out.append(f"Starts \"{t['start']['component']}\" from Archipelago or an .apworld file.")
    if isinstance(t.get("client"), Map):
        out.append(f"Starts \"{t['client']['component']}\" from an .apworld file beside the game.")
    outside = [str(s[a]) for s in t.get("files") or [] for a in STEPS if a in s and a != "link_everything_in"
               and str(s[a]).startswith(("{home}", "{unity_settings}", "{windows_user}"))]
    if outside:
        out.append(f"Writes the game's settings ({', '.join(os.path.basename(p) for p in outside[:3])}).")
    used = " ".join(str(x) for x in _all_text(t))
    if "{password}" in used or "{address" in used or "{host" in used:
        out.append("Gives the game your room's address" + (", password" if "{password}" in used else "") + " and your name in it.")
    return out


def _all_text(v):
    if isinstance(v, Map):
        for x in v.values():
            yield from _all_text(x)
    elif isinstance(v, List):
        for x in v:
            yield from _all_text(x)
    else:
        yield v


# ---------------------------------------------------------------- looking at a game's files: can it work at all?

def _head(path, n=64):
    try:
        with open(path, "rb") as f:
            return f.read(n)
    except OSError:
        return b""


def pe_sections(path):
    """The section names of a Windows program, or None when it is not one."""
    try:
        with open(path, "rb") as f:
            if f.read(2) != b"MZ":
                return None
            f.seek(0x3C)
            at = int.from_bytes(f.read(4), "little")
            f.seek(at)
            if f.read(4) != b"PE\0\0":
                return None
            coff = f.read(20)
            f.seek(int.from_bytes(coff[16:18], "little"), 1)
            return [f.read(40)[:8].rstrip(b"\0").decode("latin-1") for _ in range(min(int.from_bytes(coff[2:4], "little"), 96))]
    except OSError:
        return None


def glibc_needed(path):
    """The newest C library version a Linux program asks for, as (2, 34), or None."""
    newest, tail = None, b""
    try:
        with open(path, "rb") as f:
            while True:
                block = f.read(1 << 20)
                if not block:
                    return newest
                for m in re.finditer(rb"GLIBC_2\.(\d{1,2})(?![\d.]*\d)", tail + block):
                    v = (2, int(m.group(1)))
                    newest = max(newest or v, v)
                tail = block[-32:]
    except OSError:
        return newest


def libraries_needed(path):
    """The libraries (DT_NEEDED) a 64-bit Linux program asks for by name."""
    import struct
    try:
        with open(path, "rb") as f:
            head = f.read(64)
            if head[:6] != b"\x7fELF\x02\x01":
                return []
            phoff, (phsize, phnum) = struct.unpack_from("<Q", head, 32)[0], struct.unpack_from("<HH", head, 54)
            f.seek(phoff)
            table = f.read(phsize * phnum)
            loads, dyn = [], None
            for i in range(phnum):
                kind, _, off, vaddr, _, size = struct.unpack_from("<IIQQQQ", table, i * phsize)
                if kind == 1:
                    loads.append((vaddr, off, size))
                elif kind == 2:
                    dyn = off, size
            if not dyn:
                return []
            f.seek(dyn[0])
            raw = f.read(min(dyn[1], 1 << 16))
            tags = [struct.unpack_from("<qQ", raw, i) for i in range(0, len(raw) - 15, 16)]
            names = next((v for t, v in tags if t == 5), -1)
            at = next((off + names - v for v, off, size in loads if v <= names < v + size), None)
            out = []
            for t, v in tags:
                if t == 0 or at is None:
                    break
                if t == 1:
                    f.seek(at + v)
                    out.append(f.read(256).split(b"\0")[0].decode("utf-8", "replace"))
            return out
    except (OSError, struct.error):
        return []


ANTICHEAT = {"easyanticheat": "Easy Anti-Cheat", "easyanticheat_eos": "Easy Anti-Cheat", "battleye": "BattlEye"}
DROIDDECK_GLIBC = (2, 31)                       # what the bundled programs are built for (Debian 11); newer is not certain


def look_at_game(folder, program, kind, system_glibc=None):
    """[("no" | "maybe", sentence)] about a game's folder: what will stop it, and what may."""
    out = []
    path = os.path.join(folder, *program.split("/")) if program else ""
    if program and os.path.isfile(path):
        head = _head(path)
        windows = head[:2] == b"MZ"
        linux = head[:4] == b"\x7fELF"
        if kind in ("steam-windows", "steam-starts"):
            if linux:
                out.append(("no", f"{program} is a Linux program, and this recipe is for the Windows version. Use  kind: steam-linux , "
                                  "or install the Windows version."))
            elif kind == "steam-windows" and ".bind" in (pe_sections(path) or ()):
                out.append(("no", f"{program} is locked with Steam's copy protection, so it only starts from Steam itself. A copy of "
                                  "it cannot work. The steam-starts kind is for games like this."))
        elif windows:
            out.append(("no", f"{program} is a Windows program, and this recipe is for a Linux one. Use  kind: steam-windows  if it is a "
                              "Steam game."))
        elif linux:
            machine = int.from_bytes(head[18:20], "little")
            if machine == 3:
                out.append(("maybe", f"{program} is a 32-bit program. These are untested and may need system files DroidDeck lacks."))
            elif machine != 62:
                out.append(("no", f"{program} is a Linux program for another kind of processor. It must be the x86-64 one."))
            need = glibc_needed(path)
            have = system_glibc or DROIDDECK_GLIBC
            if need and need > have:
                out.append(("no" if system_glibc else "maybe",
                            f"{program} needs version {need[0]}.{need[1]} of the system's C library, and "
                            + (f"this device has {have[0]}.{have[1]}." if system_glibc else "older versions of DroidDeck have 2.31.")))
        elif head[:2] == b"#!":
            out.append(("maybe", f"{program} is a script, not a program. If it starts the game through Steam, name the program itself."))
    seen = set()
    for depth, (d, dirs, names) in enumerate(os.walk(folder)):
        if depth > 400:
            break
        for n in [*dirs, *names]:
            ac = ANTICHEAT.get(n.lower().split(".")[0].replace(" ", ""))
            if ac and ac not in seen:
                seen.add(ac)
                out.append(("no", f"The game uses {ac}, which blocks mods and does not run here."))
    return out


# ---------------------------------------------------------------- the command line

def show_problems(path, items):
    print(f"{os.path.basename(path)}: {len(items)} thing{'s' if len(items) > 1 else ''} to fix")
    for line, text in items:
        print(f"  line {line}: {text}" if line else f"  {text[:1].upper() + text[1:]}")


def fetch(url, out=None):
    """(sha256, size) of a download, written to the file out when given."""
    import urllib.request
    h, size = hashlib.sha256(), 0
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Droidipelago"}), timeout=60) as r:
        while True:
            b = r.read(1 << 20)
            if not b:
                return h.hexdigest(), size
            h.update(b)
            size += len(b)
            if out:
                out.write(b)


def cmd_check(args):
    folder, download, files = None, False, []
    args = list(args)
    while args:
        a = args.pop(0)
        if a == "--game-folder" and args:
            folder = args.pop(0)
        elif a == "--download":
            download = True
        else:
            files.append(a)
    if not files:
        print("Name the recipe to check, for example:  python recipe.py check my-game.yaml")
        return 1
    bad = 0
    for path in files:
        try:
            # (The ones beside this file came with Droidipelago, which may do a little more: see check.)
            trusted = os.path.dirname(os.path.abspath(path)) == os.path.join(os.path.dirname(os.path.abspath(__file__)), "recipes")
            r = Recipe(path, trusted)
        except ImportError:
            print("This needs PyYAML, which this Python does not have. Install it with:  python -m pip install pyyaml")
            return 1
        except OSError as e:
            print(f"{path}: cannot be opened ({e.strerror})")
            bad = 1
            continue
        except Problems as e:
            show_problems(path, e.items)
            bad = 1
            continue
        print(f"{os.path.basename(path)}: the recipe is written correctly.")
        print(f"  {r.name}: {KINDS[r.kind]}. Players start it with  GAME={r.id} .")
        for s in what_it_does(r):
            print(f"  - {s}")
        if not_yet(r, trusted):
            print(f"  NOT SUPPORTED YET: {not_yet(r, trusted)}")
            bad = 1
        if folder:
            steam = r.get("steam") or {}
            program = str(steam.get("program") or r.get("program") or "")
            looks = []
            if not os.path.isdir(folder):
                looks.append(("no", f"there is no folder {folder}."))
            else:
                for f in [program] if not r.get("mods") else []:
                    if f and not os.path.isfile(os.path.join(folder, *f.split("/"))):
                        looks.append(("no", f"{f} is not in the game's folder."))
                for f in list_of(steam, "must_have"):
                    if not os.path.exists(os.path.join(folder, *f.split("/"))):
                        looks.append(("no", f"{f} is not in the game's folder."))
                looks += look_at_game(folder, program, r.kind)
            for grade, text in looks:
                print(f"  {'CANNOT WORK' if grade == 'no' else 'may not work'}: {text}")
                bad = bad or grade == "no"
            if not looks:
                print("  The game's folder looks right.")
        if download:
            for name, _, url, want in downloads(r):
                try:
                    got, size = fetch(url)
                except Exception as e:
                    print(f"  {name}: could not be downloaded ({e})")
                    bad = 1
                    continue
                if got != want:
                    print(f"  {name}: this is not the file the recipe expects. Its line would be  sha256: {got}")
                    bad = 1
                else:
                    print(f"  {name}: {size / (1 << 20):.1f} MB, the right file")
        if not bad:
            print("  This does not prove that the game runs. Try it on a handheld (docs/RECIPES.md, \"Trying it\").")
    return int(bool(bad))


def main(argv):
    if argv[:1] == ["check"]:
        return cmd_check(argv[1:])
    if argv[:1] == ["sha256"] and len(argv) == 2 and argv[1].startswith("https://"):
        digest, size = fetch(argv[1])
        print(f"sha256: {digest}")
        print(f"# {size / (1 << 20):.1f} MB", file=sys.stderr)
        return 0
    print(__doc__.split("\n\n")[1])
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
