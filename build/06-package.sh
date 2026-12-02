#!/bin/bash
# Builds one ready-to-import game folder (and a .zip of it) for one player in one multiworld.
# usage: 06-package.sh <package name> <rom | patch file> <server host:port | auto | local> [multiworld .archipelago] [password]
#   Give a patch file (.apsm, .apygo06 ...) instead of a ROM and the handheld patches the player's own ROM,
#   found by checksum in Droidipelago/roms on internal storage. "auto" takes the room address from the patch file.
#   SLOT=<player name> in the environment: needed only for games whose ROM is not patched (no patch file)
#   APWORLDS="a.apworld b.apworld" in the environment: community world files this game needs
#   server = the room address players connect to, e.g. archipelago.gg:12345
#   "local" + a .archipelago file = self-contained solo game hosted inside the container
# The folder is small (ROM + settings + launcher). It uses the shared runtime installed once per device
# from Archipelago-Runtime.zip. Set FULL=1 to embed the runtime instead (one big all-in-one folder).
set -euo pipefail
NAME=${1:?package name}; ROM=${2:?patched rom}; SERVER=${3:?server or local}; MW=${4:-}; PASSWORD=${5:-}
HERE=$(cd "$(dirname "$0")" && pwd)
. "$(dirname "$0")/../tools/env.sh"
B=$APBUILD; PL=$B/payload; OUT=$B/package/$NAME
[ -s "$PL/busybox" ] || { echo "run 05-runtime.sh first"; exit 1; }
rm -rf "$OUT"; mkdir -p "$OUT/game"
# busybox unpacks the runtime on first use. Having programs in the folder makes DroidDeck copy it into
# its own storage, and having an ARM one next to the x86 one makes DroidDeck run Droidipelago.sh natively.
cp "$PL/busybox" "$PL/busybox-arm64" "$OUT/"
[ "${FULL:-0}" = 1 ] && cp "$PL/payload.tar.gz" "$PL/payload.id" "$OUT/"
cp "$HERE/files/Droidipelago.sh" "$OUT/Droidipelago.sh"
[ -f "$HERE/files/icon.png" ] && cp "$HERE/files/icon.png" "$OUT/icon.png"
cp "$HERE/files/README.txt" "$OUT/README.txt"
cp "$ROM" "$OUT/game/"
[ -n "$MW" ] && cp "$MW" "$OUT/game/"
if [ -n "${APWORLDS:-}" ]; then mkdir -p "$OUT/apworlds"; for w in $APWORLDS; do cp "$w" "$OUT/apworlds/"; done; fi
echo "$NAME" > "$OUT/name"
cat > "$OUT/ap.conf" <<EOF
# Where the multiworld is hosted. "local" runs the bundled solo game inside this container.
SERVER=$SERVER
PASSWORD=$PASSWORD
# Slot (player) name. Leave empty for patched ROMs, which carry it.
SLOT=${SLOT:-}
# 1 = also show Archipelago's own window (useful in desktop mode), 0 = keep it hidden.
GUI=0
FULLSCREEN=1
EOF
chmod +x "$OUT/Droidipelago.sh" "$OUT/busybox" "$OUT/busybox-arm64"
( cd "$B/package" && rm -f "$NAME.zip" && python3 "$HERE/files/mkzip.py" "$NAME.zip" "$NAME" )
chown -R "$BUILD_USER:$BUILD_GROUP" "$B/package"
du -sh "$OUT"; ls -la "$B/package/$NAME.zip"
