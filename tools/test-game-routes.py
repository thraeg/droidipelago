"""Checks that build/files/game_routes.py says what the launcher's case branches do today.

The table is not used by the launcher yet (see its docstring and docs/REFACTOR-PLAN.md). Until it is, this
reads the `case` branches in launch.sh, launch-retroarch.sh and Droidipelago.sh and fails when they and the
table disagree, so a game added to one and not the other is caught by build/build.sh. Once the launcher reads
the table, the branch parsing here goes and the routing checks stay.

usage: python3 tools/test-game-routes.py [--strict]
Prints every disagreement. Exit code 0 unless --strict (or GAME_ROUTES_STRICT=1), then the number of
disagreements. build/build.sh runs it with --strict, so a game, ending or core added to the launcher and
not to build/files/game_routes.py fails the build; without --strict (by hand) it only reports.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = os.path.join(os.path.dirname(HERE), "build", "files")
sys.path.insert(0, FILES)
import game_routes as gr                   # noqa: E402

problems = []


def read(name):
    with open(os.path.join(FILES, name), encoding="utf-8") as fh:
        return fh.read()


def arms(text):
    """(file endings, body) for every case arm whose patterns are all *.<ending>."""
    # (An arm starts a line, or follows "in " or the ";;" of the arm before it on the same line.)
    for m in re.finditer(r"(?<![\w.|*])((?:\*\.[A-Za-z0-9]+\|)*\*\.[A-Za-z0-9]+)\)(.*?);;", text, re.S):
        yield tuple("." + p[2:].lower() for p in m.group(1).split("|")), m.group(2)


def expect(what, shell, table):
    if shell == table:
        return
    if isinstance(shell, dict):                # only the entries that differ, with both values
        keys = sorted(k for k in set(shell) | set(table) if shell.get(k) != table.get(k))
        shell = {k: shell.get(k) for k in keys}
        table = {k: table.get(k) for k in keys}
    else:
        shell, table = sorted(shell), sorted(table)
    problems.append(f"{what}:\n    scripts: {shell}\n    table:   {table}")


def by_ending(text, var):
    """{ending: value} from arms whose body sets VAR=value."""
    out = {}
    for ends, body in arms(text):
        m = re.search(r"\b" + var + r"=([^\s;]+)", body)
        if m:
            for e in ends:
                out[e] = m.group(1)
    return out


launch = read("launch.sh")
retroarch = read("launch-retroarch.sh")
start = read("Droidipelago.sh")
ROM, PATCH = gr.ROM_ENDINGS, gr.PATCH_ENDINGS

# ---- ROM endings
unsupported = {e for ends, body in arms(launch) if "not supported yet" in body for e in ends}
expect("ROM endings that stop as unsupported (launch.sh)", unsupported,
       {e for e, v in ROM.items() if v.get("unsupported")})
cores = {e: v for e, v in by_ending(launch, "BRIDGE_CORE").items() if not e.startswith(".ap")}
expect("bridge cores by ROM ending (launch.sh BRIDGE_CORE)", cores,
       {e: v["bridge_core"] for e, v in ROM.items() if "bridge_core" in v})
expect("BizHawk save folders by ROM ending (launch.sh BIZSYS)", by_ending(launch, "BIZSYS"),
       {e: v["bizhawk_system"] for e, v in ROM.items() if "bizhawk_system" in v})
sni = {e for e, v in by_ending(launch, "CLIENT").items() if v == "sni"}
expect("ROM endings played through SNI (launch.sh CLIENT=sni)", sni,
       {e for e, v in ROM.items() if v.get("client") == "sni"})
ra_core = {e: v.replace("_libretro.so", "") for e, v in by_ending(retroarch, "CORE").items()}
expect("RetroArch cores by ROM ending (launch-retroarch.sh CORE)", ra_core,
       {e: v["retroarch_core"] for e, v in ROM.items() if "retroarch_core" in v})

# ---- patch file endings
clients = {e: v for e, v in by_ending(launch, "CLIENT").items() if e.startswith(".ap")}
expect("clients by patch ending (launch.sh CLIENT=)", clients,
       {e: v["client"] for e, v in PATCH.items() if "client" in v})
patch_cores = {e: v for e, v in by_ending(launch, "BRIDGE_CORE").items() if e.startswith(".ap")}
expect("bridge cores by patch ending (launch.sh BRIDGE_CORE)", patch_cores,
       {e: v["bridge_core"] for e, v in PATCH.items() if "bridge_core" in v})
SNES9X = {"snes9x": "1", "prefer-snes9x": "2"}
expect("patch endings that need or prefer snes9x-nwa (launch.sh NEEDS_SNES9X)", by_ending(launch, "NEEDS_SNES9X"),
       {e: SNES9X[v["snes_emulator"]] for e, v in PATCH.items() if "snes_emulator" in v})
expect("BizHawk connector scripts by patch ending (launch.sh CONNECTOR_LUA)", by_ending(launch, "CONNECTOR_LUA"),
       {e: v["connector"] for e, v in PATCH.items() if "connector" in v})
exe = {e: v.replace("$APP/", "") for e, v in by_ending(launch, "CLIENT_EXE").items()}
expect("client programs by patch ending (launch.sh CLIENT_EXE)", exe,
       {e: v["client_exe"] for e, v in PATCH.items() if "client_exe" in v})
for e, v in PATCH.items():
    if "client_cmd" in v:
        body = dict((ends, b) for ends, b in arms(launch) if e in ends)
        script = v["client_cmd"][0] if v["client_cmd"][0] != "-c" else v["client_cmd"][1].split("import ")[-1].split()[0]
        if not any(script in b for b in body.values()):
            problems.append(f"{e}: launch.sh's client command does not mention {script}")
# Droidipelago.sh cannot know the game (the launcher picks it later), so it readies the native SNI for every
# start and the launcher stops it when the game is not an SNES one.
if "\nSNES=1\n" not in start:
    problems.append("Droidipelago.sh no longer readies the native SNI for every start (SNES=1)")
for e, v in gr.PATCH_RESULTS.items():
    if f"= {e} ]" not in launch or f"EMU={v['emulator']}" not in launch or f"CLIENT={v['client']}" not in launch:
        problems.append(f"launch.sh does not send a patch that makes {e} to {v['emulator']} with client {v['client']}")
for m, v in gr.WORLD_MODULES.items():
    if f'= {v["emulator"]} ]' not in launch or f"CLIENT={v['client']}; BRIDGE_CORE=; EMU={v['emulator']};" not in launch:
        problems.append(f"launch.sh does not send a game that uses {m} to {v['emulator']} with client {v['client']}")
    if m not in read("gamecube.py"):
        problems.append(f"gamecube.py does not look for {m}")
with open(os.path.join(os.path.dirname(HERE), "companion", "src", "org", "droidipelago", "companion", "Catalog.java"),
          encoding="utf-8") as fh:
    companion = re.search(r"AZAHAR_NAMES = \{(.*?)\}", fh.read(), re.S).group(1)
with open(os.path.join(os.path.dirname(HERE), "companion", "src", "org", "droidipelago", "companion", "Screens.java"),
          encoding="utf-8") as fh:
    screens = re.search(r"PC_GAMES = \{(.*?)\n    \};", fh.read(), re.S).group(1)
for g, v in gr.AZAHAR_GAMES.items():
    if f'= {v["emulator"]} ]' not in launch or f"CLIENT={v['client']}; BRIDGE_CORE=; EMU={v['emulator']};" not in launch:
        problems.append(f"launch.sh does not send {g} to {v['emulator']} with client {v['client']}")
    if f'    "{g}": {{' not in read("azahar.py"):
        problems.append(f"azahar.py does not know {g}")
    if f'"{g}"' not in companion:
        problems.append(f"the Companion (Catalog.java, AZAHAR_NAMES) does not know {g} is played in Azahar")
    if "game_file" in v:                         # (no patch file: a game file's GAME= line, a mod in mods/3ds)
        if not re.search(r'^MODGAME=; case "\$PCGAME" in [a-z0-9|]*\b%s\b[a-z0-9|]*\) MODGAME=' % v["game_file"], launch, re.M):
            problems.append(f"launch.sh does not take GAME={v['game_file']} for {g} (MODGAME)")
        if f'"game_file": "{v["game_file"]}"' not in read("azahar.py"):
            problems.append(f"azahar.py does not know GAME={v['game_file']}")
        if 'CLIENT_CMD=("$APP/run_client.py" --component "$MODCLIENT")' not in launch:
            problems.append(f"launch.sh does not start {g}'s client by its name")
        names = v["component"].split("|")
        if f'"client": ({", ".join(repr(n).replace(chr(39), chr(34)) for n in names)}),' not in read("azahar.py"):
            problems.append(f"azahar.py's client names for {g} are not {names}")
        if f'{{"{v["game_file"]}", ' not in screens:
            problems.append(f"the Companion (Screens.java, PC_GAMES) does not list GAME={v['game_file']}")
        if f"(GAME={v['game_file']})" not in launch:
            problems.append(f"launch.sh's list of GAME= values does not name GAME={v['game_file']}")
for e, v in PATCH.items():
    for core, opts in v.get("core_options", {}).items():
        for k, val in opts.items():
            if f"/{core}" not in retroarch or f'{k} = "{val}"' not in retroarch:
                problems.append(f"{e}: launch-retroarch.sh does not set {core} option {k} = \"{val}\"")

# ---- PC games (launch.sh's case "$PCGAME" in the game section)
section = launch.split('if [ -n "$PCGAME" ]; then', 1)[1].split("\nelif ", 1)[0]
labels = set()
for m in re.finditer(r"^    ([a-z0-9|]+)\)", section, re.M):
    labels.update(m.group(1).split("|"))
expect("GAME= names launch.sh accepts", labels,
       {n for g, v in gr.PC_GAMES.items() for n in [g, *v.get("aliases", [])]})
programs = set(re.findall(r'\[ -x "\$APP/([^"]+)" \]', section)) | set(re.findall(r"\bPCPROG=([\w/-]+)", section))
expect("PC game programs launch.sh looks for", programs, {v["program"] for v in gr.PC_GAMES.values() if "program" in v})
# ---- the optional parts each game needs (launch.sh's PARTS=, runtime/parts.txt for the companion)
block = launch.split("\nPARTS=\n", 1)[1].split("\nGET_PARTS=", 1)[0]
parts = {}
for m in re.finditer(r'(?:^|in )\s*([a-z0-9|*.]+)\) (?:\[[^\]]*\] \|\| )?PARTS=("[^"]*"|\w+)', block, re.M):
    for n in m.group(1).split("|"):
        parts[n] = m.group(2).strip('"').replace("$PARTS ", "").split()
expect("optional parts by emulator, PC game and patch ending (launch.sh PARTS)", parts,
       {**{e: v for e, v in gr.EMULATOR_PARTS.items() if v}, **{g: v["parts"] for g, v in gr.PC_GAMES.items() if "parts" in v},
        **{"*" + e: [v["client_exe"].split("/")[0]] for e, v in PATCH.items() if "client_exe" in v}})
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "build"))
import layers                              # noqa: E402
expect("optional layers (build/layers.py OPTIONAL) and parts with a name (game_routes.py PARTS)", set(layers.OPTIONAL), set(gr.PARTS))
expect("parts that games use", {p for v in parts.values() for p in v}, set(gr.PARTS))

wads = dict(re.findall(r"(\w+)\) IWADNAME=([\w.]+)", section))
for g, v in gr.PC_GAMES.items():
    if v.get("data_file", "").endswith(".WAD") and wads.get(g) != v["data_file"]:
        problems.append(f"{g}: launch.sh's IWADNAME is {wads.get(g)}, the table says {v['data_file']}")
for g, v in gr.PC_GAMES.items():
    if "data_folder" in v and "WANT=${WANT:-%s}" % v["data_folder"] not in section:
        problems.append(f"{g}: launch.sh does not look for the folder {v['data_folder']}")
    if v.get("data_file") == "data.zip" and "${WANT:-data.zip}" not in section:
        problems.append(f"{g}: launch.sh does not look for data.zip")
    if "in_archipelago" in v and f'$AP/{v["in_archipelago"]}' not in section:
        problems.append(f"{g}: launch.sh does not check $AP/{v['in_archipelago']}")
    if "steam_appid" in v and str(v["steam_appid"]) not in launch:
        problems.append(f"{g}: launch.sh does not use Steam app id {v['steam_appid']}")
pc_clients = dict(re.findall(r'\[ "\$PCGAME" = (\w+) \] && CLIENT=(\w+)', launch))
expect("PC games with a client other than the text client (launch.sh)", pc_clients,
       {g: v["client"] for g, v in gr.PC_GAMES.items() if "client" in v})
need = {}
for m in re.finditer(r"^\s*([a-z0-9|*]+)\) SC_NEED=(\d+)", launch, re.M):
    for n in m.group(1).split("|"):
        need[n] = int(m.group(2))
expect("free memory needed by game (launch.sh SC_NEED)", need,
       {**{n: v["memory_mb"] for g, v in gr.PC_GAMES.items() if "memory_mb" in v
           for n in [g, *v.get("aliases", [])]}, "*": gr.DEFAULT_MEMORY_MB})

# ---- the table's own answers for a few games, as launch.sh decides them today
for args, want in [
    (dict(rom="x.sfc", patch="x.apsm"), dict(CLIENT="sni", NEEDS_SNES9X="0")),
    (dict(rom="x.sfc", patch="x.apkdl3"), dict(CLIENT="sni", NEEDS_SNES9X="1")),
    (dict(rom="x.sfc", patch="x.apl2ac"), dict(CLIENT="sni", NEEDS_SNES9X="2")),
    (dict(rom="x.sms", patch="x.apzl"), dict(CLIENT="zillion", BRIDGE_CORE="genesis_plus_gx", BIZSYS="SMS")),
    (dict(rom="x.z64", patch="x.apgl"), dict(CLIENT="gl", BRIDGE_CORE="mupen64plus_next")),
    (dict(rom="x.chd"), dict(CLIENT="bizhawk", BRIDGE_CORE="pcsx_rearmed")),
    (dict(rom="x.gba", patch="x.aptmc"), dict(CLIENT="bizhawk", BIZSYS="GBA")),
    (dict(rom="x.nes", patch="x.aptloz"), dict(CLIENT="bizhawk", CONNECTOR_LUA="connector_tloz.lua")),
    (dict(rom="x.PCE"), dict(UNSUPPORTED="1")),
    (dict(pcgame="Hollow Knight"), dict(PCGAME="hollowknight", CLIENT="text", MEMORY_MB="2800")),
    (dict(pcgame="v6"), dict(PCGAME="vvvvvv", MEMORY_MB="1000")),
    (dict(pcgame="Undertale"), dict(PCGAME="undertale", CLIENT="undertale")),
    (dict(pcgame="dreamteam"), dict(CLIENT="component", EMU="azahar")),
]:
    got = gr.route(**args)
    for k, v in want.items():
        if got.get(k) != v:
            problems.append(f"route({args}): {k} is {got.get(k)!r}, expected {v!r}")

for p in problems:
    print("game-routes: " + p)
print(f"game-routes: {'table and launcher agree' if not problems else f'{len(problems)} disagreement(s)'}")
strict = "--strict" in sys.argv[1:] or os.environ.get("GAME_ROUTES_STRICT") == "1"
if problems and not strict:
    print("game-routes: (reported only: run with --strict to fail on these)")
sys.exit(len(problems) if strict else 0)
