#!/bin/bash
# Generates a solo test multiworld from one yaml and patches the ROM.
# usage: 03-seed.sh <player.yaml> <base rom>
# For a real group game skip generation: pass the host's patch file to 03b-patch.sh instead.
set -euo pipefail
YAML=${1:?yaml}; ROM=${2:?rom}
B=~/apbuild; S=$B/stage; AP=$S/archipelago; PY=$S/python/bin/python3
W=$B/seed; rm -rf "$W"; mkdir -p "$W/players" "$W/out"
cp "$YAML" "$W/players/"
cp "$ROM" "$W/base.gba"

cd "$AP"
export SKIP_REQUIREMENTS_UPDATE=1
"$PY" Generate.py --player_files_path "$W/players" --outputpath "$W/out" 2>&1 | tail -15
cd "$W/out"
ZIP=$(ls AP_*.zip | head -1)
"$PY" -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall('.')" "$ZIP"
ls -la
