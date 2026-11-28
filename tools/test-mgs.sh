#!/bin/bash
# Run as root in WSL. The PS1 game without a patch file (Metal Gear Solid, community world "mgsalad", slot
# from local.env) through the generic download in the clean chroot: game file in patches, disc image in roms,
# RetroArch + PCSX-ReARMed + the bridge + BizHawkClient.
. "$(dirname "$0")/env.sh"
R=$APBUILD; H=$H
SERVER=$($R/stage/python/bin/python3 $H/build/files/wake_room.py archipelago.gg:1 P1_x_$ROOM_ID.apx | tail -1)
mkdir -p /tmp/gf
printf 'SLOT=%s\nSERVER=%s\nROM=mgs1.chd\nROOM=https://archipelago.gg/room/%s\n' "${GAMEFILE_SLOT:?set GAMEFILE_SLOT and ROOM_ID in tools/local.env}" "$SERVER" "$ROOM_ID" > "/tmp/gf/Metal Gear Solid.txt"
export GAMEFILE="/tmp/gf/Metal Gear Solid.txt" TIMEOUT=${TIMEOUT:-150}
bash "$H/build/09-test-generic.sh" none "$R/bridge-test/roms/mgs1.chd" ${FRAMES:-6000} \
  "$R/stage/archipelago/custom_worlds/mgsalad.apworld" | cut -c1-220
D="/opt/apchroot/clean/root/.local/share/archipelago-android/Metal_Gear_Solid"
echo "---- bridge"; tail -8 "$D/logs/bridge.log" | cut -c1-200
echo "---- client"; grep -n "^==\|has joined\|^Connected\|Running handler\|BizHawk\|refused" "$D/logs/client.log" | cut -c1-200
cp "$D/logs/selftest.png" "$H/dist/mgs-pc.png" 2>/dev/null
