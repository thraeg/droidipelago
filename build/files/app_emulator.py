"""Which Android emulator app plays a patch file's game, outside DroidDeck: "dolphin" (GameCube, gamecube.py),
"azahar" (3DS, azahar.py), "armsx2" (PS2, ps2.py), or "" for a game played inside DroidDeck.

The one place this is decided. patch_any.py goes by it to make the game, and the launcher asks before patching, to know
where a disc goes (PS2_FOLDER, GC_FOLDER). Only the world's own files are read, so nothing of Archipelago is loaded:

    python app_emulator.py <patch file>    (from the Archipelago folder; prints the app, or nothing)

The order matters: a GameCube or 3DS world is known by its code whatever its patch file makes.
"""
import json
import sys
import zipfile

import azahar                                    # next to this file
import gamecube
import ps2


def which(meta):
    """The app for a patch file's manifest (archipelago.json), or ""."""
    game = meta.get("game") or ""
    if gamecube.uses_dolphin(game):
        return "dolphin"
    if azahar.is_3ds(game):
        return "azahar"
    if ps2.makes_disc(meta):
        return "armsx2"
    return ""


if __name__ == "__main__":
    try:
        manifest = json.loads(zipfile.ZipFile(sys.argv[1]).read("archipelago.json"))
    except Exception:                            # not a patch file: patch_any.py says so
        sys.exit(0)
    print(which(manifest))
