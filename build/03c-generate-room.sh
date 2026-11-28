#!/bin/bash
# Generates a multiworld from a folder of player yamls, for uploading to archipelago.gg to create a room.
# usage: 03c-generate-room.sh <folder of yamls> [output folder]
# Community (non-core) games need their .apworld files in ~/apbuild/stage/archipelago/custom_worlds/ first.
# Base ROMs that a game needs at generation time go in ~/apbuild/roms/ (copied next to Archipelago for the run).
set -euo pipefail
YAMLS=$(readlink -f "${1:?folder of yamls}"); OUTDIR=${2:-$HOME/apbuild/room}
S=~/apbuild/stage; AP=$S/archipelago; PY=$S/python/bin/python3
W=$HOME/apbuild/room-work; rm -rf "$W" "$OUTDIR"; mkdir -p "$W/players" "$OUTDIR"
cp "$YAMLS"/*.yaml "$W/players/"
shopt -s nullglob
for r in ~/apbuild/roms/*; do cp -n "$r" "$AP/"; done
cd "$AP"
export SKIP_REQUIREMENTS_UPDATE=1
"$PY" Generate.py --player_files_path "$W/players" --outputpath "$OUTDIR" 2>&1 | tee "$OUTDIR/generate.log" | grep -v "^ .*: v[0-9]" | tail -${TAILN:-40}
for r in ~/apbuild/roms/*; do rm -f "$AP/$(basename "$r")"; done
ls -la "$OUTDIR"
