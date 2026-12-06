#!/bin/bash
# PC test of the tracker on the companion page (ap_tracker.py + ap_panel.py), with no emulator: a solo
# Pokemon Emerald multiworld hosted on this machine, PopTracker in its Xvfb screen auto-tracking that slot,
# and tools/apsay.py standing in for the game by sending location checks.
# usage: [CHECKS=<n>] sudo bash tools/test-tracker.sh <pack zip or folder | none> [game yaml]   (after 04b-poptracker.sh)
# Leaves everything running (the page at http://127.0.0.1:38290/); stop it with: pkill -f /tmp/trk/
HERE=$(cd "$(dirname "$0")/.." && pwd)
. "$HERE/tools/env.sh"            # (before strict mode: a machine's local.env may run commands that fail)
set -euo pipefail
PACK=${1:?PopTracker pack zip or folder, or none (then the known pack is downloaded)}; [ "$PACK" = none ] || PACK=$(readlink -f "$PACK")
S=$APBUILD/stage; PY=$S/python/bin/python3; C=/opt/apchroot/clean
T=/tmp/trk; W=$C$T
rm -rf "$W"; mkdir -p "$W/app" "$W/data/logs" "$W/players" "$W/out" "$W/trackers"
if [ -n "${2:-}" ]; then cp "$2" "$W/players/"; else
  printf 'name: TrackerTest\ngame: Pokemon Emerald\nPokemon Emerald: {}\n' > "$W/players/p.yaml"; fi
[ "$PACK" = none ] || cp -a "$PACK" "$W/trackers/"

echo "== generate"
( cd "$S/archipelago" && SKIP_REQUIREMENTS_UPDATE=1 "$PY" Generate.py --player_files_path "$W/players" --outputpath "$W/out" 2>&1 | tail -3 )
( cd "$W/out" && "$PY" -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall('.')" AP_*.zip )
PATCHF=$(ls "$W"/out/*.ap* 2>/dev/null | grep -v '\.archipelago$' | head -1 || true)

echo "== the runtime's pieces, as 05-runtime.sh lays them out"
cp -a "$S/python" "$W/app/runtime-python"; mkdir -p "$W/app/runtime"; mv "$W/app/runtime-python" "$W/app/runtime/python"
cp -a "$S/archipelago" "$W/app/archipelago"
cp -a "$S/poptracker" "$W/app/poptracker"
cp "$HERE"/build/files/{ap_tracker.py,ap_panel.py} "$HERE/tools/apsay.py" "$W/app/"
mkdir -p "$W/app/community" && cp "$HERE"/community/{snapshot.json,tracker_packs.json} "$W/app/community/"
chroot "$C" bash -c 'dpkg -s libx11-6 >/dev/null 2>&1 || DEBIAN_FRONTEND=noninteractive apt-get install -y -qq libx11-6 >/dev/null'

cat > "$W/run.sh" <<'EOF'
set -u
T=/tmp/trk; PY=$T/app/runtime/python/bin/python3; L=$T/data/logs
cd $T/app/archipelago && SKIP_REQUIREMENTS_UPDATE=1 $PY MultiServer.py --port 38281 $T/out/*.archipelago > $L/server.log 2>&1 &
SRV=$!; sleep 6
touch $L/client.log
sleep 100000 >/dev/null 2>&1 & HOLD=$!          # stands in for the launcher: the helpers stop when it is gone
$PY $T/app/ap_panel.py $L $HOLD > $L/panel.log 2>&1 &
TRACKER_DELAY=0 $PY $T/app/ap_tracker.py $L $HOLD --server localhost:38281 ${PATCHF:+--patch "$PATCHF"} ${SLOT:+--slot "$SLOT"} --packs $T/trackers > $L/tracker.log 2>&1 &
TR=$!
for i in $(seq 40); do [ -s $L/tracker.json ] && grep -q display $L/tracker.json && break; sleep 1; done
cat $L/tracker.log $L/tracker.json; echo
sleep 15; echo "--- poptracker.log"; tail -20 $L/poptracker.log
echo "$SRV $HOLD $TR" > $T/pids
echo "== STARTED"
exec >/dev/null 2>&1
EOF
PATCHF=${PATCHF:+/tmp/trk/out/$(basename "$PATCHF")}
chroot "$C" env PATCHF="$PATCHF" SLOT="${SLOT:-}" bash $T/run.sh < /dev/null 2>&1 | sed "/^== STARTED/q"
echo "== page: http://127.0.0.1:38290/  (tracker frame: /api/tracker/frame)"
# CHECKS=<n>: then stand in for the game and check the slot's first n missing locations.
if [ "${CHECKS:-0}" -gt 0 ]; then
  GAME=$(sed -n 's/^game: *//p' "$W"/players/*.yaml | head -1); NAME=$(sed -n 's/^name: *//p' "$W"/players/*.yaml | head -1)
  chroot "$C" bash -c "cd $T/app && runtime/python/bin/python3 apsay.py localhost:38281 '$NAME' '$GAME' --check-first $CHECKS" |
    grep -E "connected as|found their|sent " | head -5
fi
