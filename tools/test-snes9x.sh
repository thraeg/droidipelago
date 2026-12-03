#!/bin/bash
# Run as root in WSL. Plays Kirby's Dream Land 3 and Yoshi's Island through snes9x-nwa in the clean chroot,
# connected to a solo multiworld served on this PC, and checks that SNI finds the emulator and the client
# joins. Needs a seed made with build/03c-generate-room.sh holding one .apkdl3 and one .apyi slot, and the
# two ROMs; set S9X_SEED, KDL3_ROM and YI_ROM in tools/local.env.
# usage: test-snes9x.sh [kdl3|yi ...]   (default both)   FRAMES=<n> sets how long each game runs (default 3600)
. "$(dirname "$0")/env.sh"
B=$APBUILD; H=$H
SEED=${S9X_SEED:?set S9X_SEED (folder of the unzipped seed) in tools/local.env}
MW=$(ls "$SEED"/AP_*.archipelago | head -1); [ -f "$MW" ] || { echo "no .archipelago in $SEED"; exit 1; }
PORT=38299
W=/tmp/s9xtest; rm -rf $W; mkdir -p $W; cp "$MW" $W/
printf 'SERVER=localhost:%s\nWAKE_ROOM=0\n' $PORT > $W/settings.conf
( cd "$B/stage/archipelago" && SKIP_REQUIREMENTS_UPDATE=1 exec "$B/stage/python/bin/python3" MultiServer.py --host localhost --port $PORT "$W/$(basename "$MW")" ) > $W/server.log 2>&1 &
SPID=$!
trap 'pkill -P $SPID 2>/dev/null; kill $SPID 2>/dev/null' EXIT
sleep 8
for g in ${*:-kdl3 yi}; do
  case $g in
    kdl3) PATCH=$(ls "$SEED"/*.apkdl3 | head -1); ROM=$KDL3_ROM ;;
    yi) PATCH=$(ls "$SEED"/*.apyi | head -1); ROM=$YI_ROM ;;
    *) echo "unknown game $g"; continue ;;
  esac
  echo "################ $g: $(basename "$PATCH")"
  SETTINGS=$W/settings.conf TIMEOUT=${TIMEOUT:-200} bash "$H/build/09-test-generic.sh" "$PATCH" "$ROM" "${FRAMES:-3600}" | sed -n 1,2p
  D=/opt/apchroot/clean/root/.local/share/archipelago-android/$(basename "$PATCH" | sed 's/\.[^.]*$//' | tr -c 'A-Za-z0-9._\n-' '_')
  grep '^== rom=\|snes9x-nwa\|^!!' "$D/logs/launcher.log"
  grep -m3 'NetworkAccess started\|Joystick' "$D/logs/snes9x.log"
  grep -i -m4 'emunwa\|nwa' "$D/logs/sni.log"
  grep -m6 'SNES Device\|Connected\|has joined\|Authenticated\|Finished\|ROM\|Error' "$D/logs/client.log" | cut -c1-160
  grep "self-test" "$D/logs/launcher.log" | cut -c1-200
done
echo "---- server"; grep -i 'has joined\|sent\|found' $W/server.log | cut -c1-160 | head -12
