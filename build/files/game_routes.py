"""Which client, emulator and core each kind of game uses: one table instead of case branches in several scripts.

NOT USED YET. Today these decisions are `case` branches in launch.sh, launch-retroarch.sh, launch-pcgame.sh and
Droidipelago.sh, and this file is not in the download (05-runtime.sh copies build/files one by one). It holds
the same facts as those branches, and tools/test-game-routes.py (run by build/build.sh) lists every place the
two disagree (and fails on them with --strict), so the table can replace the branches later without changing
what any game does. See
docs/REFACTOR-PLAN.md, step "Game routing table".

A new game that only needs a row here (a patch file ending with its own client, a ROM ending on a known core)
should, once the launcher reads this table, need no change to the launcher.

usage:
    python3 game_routes.py shell [--rom FILE] [--patch FILE] [--pcgame NAME]
        prints shell assignments (BRIDGE_CORE=..., CLIENT=..., ...) for what the table says about that game
    python3 game_routes.py snes-patch-endings
        prints the patch file endings of SNES games (for the native SNI start in Droidipelago.sh)
"""
import os
import shlex
import sys

# ---- ROM file endings (lower case). Keys of an entry:
#   unsupported   True: the launcher stops with "this system is not supported yet".
#   client        the Archipelago client when no patch file entry names one ("sni"; otherwise BizHawk Client).
#   bridge_core   the RetroArch core (without _libretro.so) that plays it through the bridge (bridge/), because
#                 BizHawk's core for this system cannot run on these handhelds.
#   retroarch_core  the core when RetroArch plays it with its own client (SNES through SNI).
#   bizhawk_system  the folder BizHawk keeps this system's saves in (battery saves and states).
ROM_ENDINGS = {
    ".pce": {"unsupported": True}, ".32x": {"unsupported": True},
    ".gdi": {"unsupported": True}, ".cso": {"unsupported": True},
    ".sfc": {"client": "sni", "retroarch_core": "bsnes_mercury_performance"},
    ".smc": {"client": "sni", "retroarch_core": "bsnes_mercury_performance"},
    ".cue": {"bridge_core": "pcsx_rearmed"}, ".chd": {"bridge_core": "pcsx_rearmed"},
    ".iso": {"bridge_core": "pcsx_rearmed"}, ".pbp": {"bridge_core": "pcsx_rearmed"},
    ".m3u": {"bridge_core": "pcsx_rearmed"},
    ".md": {"bridge_core": "genesis_plus_gx"}, ".gen": {"bridge_core": "genesis_plus_gx"},
    ".smd": {"bridge_core": "genesis_plus_gx"},
    ".nds": {"bridge_core": "melondsds"},
    ".z64": {"bridge_core": "mupen64plus_next"}, ".n64": {"bridge_core": "mupen64plus_next"},
    ".v64": {"bridge_core": "mupen64plus_next"},
    ".gba": {"bizhawk_system": "GBA"},
    ".gb": {"bizhawk_system": "Gameboy"}, ".gbc": {"bizhawk_system": "Gameboy"},
    ".nes": {"bizhawk_system": "NES"},
    ".sms": {"bizhawk_system": "SMS"},
    ".a26": {"bizhawk_system": "A26"},
}

# ---- Archipelago patch file endings (lower case). Keys of an entry:
#   snes          True: an SNES game, so the native SNI is wanted. (Droidipelago.sh lists such endings only for
#                 the old per-game folders; for the usual folder it starts SNI for every game.)
#   client        a client of its own instead of BizHawk Client or SNI: "zillion" and "gl" read and write
#                 RetroArch's memory themselves (they start once RetroArch has loaded the game).
#   bridge_core   the RetroArch core, overriding the ROM ending's (Zillion: a Master System game in Genesis
#                 Plus GX).
#   snes_emulator "snes9x": the game's guide rules out RetroArch. "prefer-snes9x": snes9x-nwa when the runtime
#                 has it, else RetroArch.
#   client_exe    a client program (not a Python script) in the runtime, talking to SNI.
#   client_cmd    the client's command line after python3, for games in BizHawk with a client of their own.
#   connector     their BizHawk connector script (in archipelago/data/lua).
#   core_options  {core folder name: {option: value}} set per game in RetroArch (a game-specific .opt file).
PATCH_ENDINGS = {
    ".apsm": {"snes": True},
    ".aplttp": {"snes": True, "snes_emulator": "prefer-snes9x"},
    ".apsmz3": {"snes": True, "snes_emulator": "prefer-snes9x"},
    ".apl2ac": {"snes": True, "snes_emulator": "prefer-snes9x"},
    ".apeb": {"snes": True, "snes_emulator": "prefer-snes9x"},
    ".apkdl3": {"snes": True, "snes_emulator": "snes9x"},
    ".apyi": {"snes": True, "snes_emulator": "snes9x"},
    ".apsoe": {"snes": True, "client_exe": "soeclient/soeclient"},
    ".apzl": {"client": "zillion", "bridge_core": "genesis_plus_gx"},
    ".apgl": {"client": "gl", "core_options": {"Mupen64Plus-Next": {"mupen64plus-CountPerOp": "1"}}},
    ".aptloz": {"client_cmd": ["Zelda1Client.py"], "connector": "connector_tloz.lua"},
    ".apbn3": {"client_cmd": ["MMBN3Client.py"], "connector": "connector_mmbn3.lua"},
    ".apadvn": {"client_cmd": ["AdventureClient.py", "<patch>"], "connector": "connector_adventure.lua"},
    ".apladx": {"client_cmd": ["-c", "import sys; from worlds.ladx.LinksAwakeningClient import launch; "
                               "launch(*sys.argv[1:])"],
                "connector": "connector_ladx_bizhawk.lua"},
}

# ---- what a patch file makes (its manifest's result_file_ending), when that decides the emulator. Keys:
#   emulator      the emulator ("armsx2": the Android PS2 app; patch_any.py makes the disc and records the route).
#   client        the Archipelago client ("component": the world's own client component).
PATCH_RESULTS = {
    ".iso": {"emulator": "armsx2", "client": "component"},
}
# The exception, whatever the patch file makes: a game whose world uses one of these Python modules to reach its
# emulator (gamecube.py looks for it in the world's files). Same keys.
WORLD_MODULES = {
    "dolphin_memory_engine": {"emulator": "dolphin", "client": "component"},
}
# 3DS games, by the game's name in Archipelago (azahar.py, GAMES). Same keys.
AZAHAR_GAMES = {
    "A Link Between Worlds": {"emulator": "azahar", "client": "component"},
}

# ---- PC games started by a game file's GAME= line (lower case, spaces removed). Keys of an entry:
#   aliases       other GAME= values that mean this game.
#   title         the name in messages.
#   program       the game's program in the runtime (missing: "not in this copy of the runtime").
#   in_archipelago  a folder inside the runtime's Archipelago that must exist instead (APQuest).
#   data_file     the file from the player's own copy, looked for in roms (any case); ROM= names another.
#   data_folder   a folder from the player's own copy, looked for in roms; ROM= names another.
#   steam         True: the player's own Steam copy in DroidDeck, prepared by steam_mods.py.
#   windows       True: the Windows build, run by Proton in Steam's prefix (docs/STEAM-WINDOWS.md).
#   steam_appid   the game's Steam app id, where the launcher needs it.
#   client        the Archipelago client beside the game, when not the text client ("text").
#   memory_mb     free memory needed at the start (the start-up check), when not DEFAULT_MEMORY_MB.
DEFAULT_MEMORY_MB = 1000
PC_GAMES = {
    "meritous": {"title": "Meritous", "program": "meritous/meritous"},
    "doom": {"title": "The Ultimate DOOM", "program": "apdoom/crispy-doom", "data_file": "DOOM.WAD"},
    "doom2": {"title": "DOOM II", "program": "apdoom/crispy-doom", "data_file": "DOOM2.WAD"},
    "heretic": {"title": "Heretic", "program": "apdoom/crispy-doom", "data_file": "HERETIC.WAD"},
    "vvvvvv": {"title": "VVVVVV", "aliases": ["v6"], "program": "v6ap/VVVVVV", "data_file": "data.zip"},
    "aquaria": {"title": "Aquaria", "program": "aquaria/aquaria_randomizer", "data_folder": "Aquaria"},
    "hollowknight": {"title": "Hollow Knight", "aliases": ["hk"], "steam": True, "memory_mb": 2800},
    "stardew": {"title": "Stardew Valley", "aliases": ["stardewvalley", "sdv"], "steam": True, "memory_mb": 2800},
    "undertale": {"title": "Undertale", "steam": True, "windows": True, "steam_appid": 391540, "client": "undertale"},
    # Steam starts Wargroove; the runtime's steam_wrap.sh starts its client beside it.
    "wargroove": {"title": "Wargroove", "steam": True, "windows": True, "steam_appid": 607050,
                  "program": "steam_wrap.sh"},
    "apquest": {"title": "APQuest", "in_archipelago": "worlds/apquest/client"},
}


def ending(path):
    return os.path.splitext(path or "")[1].lower()


def pc_game(name):
    """(canonical name, entry) for a GAME= value, or (None, None)."""
    key = (name or "").lower().replace(" ", "")
    for game, entry in PC_GAMES.items():
        if key == game or key in entry.get("aliases", ()):
            return game, entry
    return None, None


def route(rom=None, patch=None, pcgame=None):
    """What the table says about one game, as the launcher's variable names. Mirrors launch.sh's choices of
    BRIDGE_CORE, CLIENT, NEEDS_SNES9X, CONNECTOR_LUA and BIZSYS, without settings.conf overrides."""
    out = {}
    if pcgame:
        game, entry = pc_game(pcgame)
        out.update(PCGAME=game or "", CLIENT=(entry or {}).get("client", "text"), EMU="pcgame")
        if entry:
            out["MEMORY_MB"] = str(entry.get("memory_mb", DEFAULT_MEMORY_MB))
        return out
    r = ROM_ENDINGS.get(ending(rom), {})
    p = PATCH_ENDINGS.get(ending(patch), {})
    if r.get("unsupported"):
        out["UNSUPPORTED"] = "1"
    core = p.get("bridge_core") or r.get("bridge_core")
    if core:
        out["BRIDGE_CORE"] = core
    out["CLIENT"] = p.get("client") or r.get("client") or "bizhawk"
    out["NEEDS_SNES9X"] = {"snes9x": "1", "prefer-snes9x": "2"}.get(p.get("snes_emulator"), "0")
    if p.get("connector"):
        out["CONNECTOR_LUA"] = p["connector"]
    if r.get("bizhawk_system"):
        out["BIZSYS"] = r["bizhawk_system"]
    out["MEMORY_MB"] = str(DEFAULT_MEMORY_MB)
    return out


def main(argv):
    if argv[:1] == ["snes-patch-endings"]:
        print(" ".join(e for e, v in PATCH_ENDINGS.items() if v.get("snes")))
        return 0
    if argv[:1] == ["shell"]:
        opts = dict(zip(argv[1::2], argv[2::2]))
        for k, v in route(opts.get("--rom"), opts.get("--patch"), opts.get("--pcgame")).items():
            print(f"{k}={shlex.quote(v)}")
        return 0
    print(__doc__.split("usage:", 1)[1].rstrip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
