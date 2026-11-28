#!/bin/bash
# Applies an Archipelago patch file (any game: .apcvcotm, .apygo06, .aptmc, .apsm ...) to its base ROM.
# usage: 03b-patch.sh <patch file> <base rom> [output folder]     -> last line printed is the patched ROM
# Community games need their .apworld in ~/apbuild/stage/archipelago/custom_worlds/.
set -euo pipefail
PATCH=$(readlink -f "${1:?patch file}"); ROM=$(readlink -f "${2:?base rom}"); OUT=${3:-$(dirname "$PATCH")}
HERE=$(cd "$(dirname "$0")" && pwd)
S=~/apbuild/stage; cd "$S/archipelago"
"$S/python/bin/python3" "$HERE/files/patch_any.py" "$PATCH" "$ROM" "$OUT" 2>&1 | grep -E "^(patch:|base rom|!!|/)"
