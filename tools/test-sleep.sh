#!/bin/bash
# Run as root in WSL. Checks the launcher's handling of a suspended session: Minish Cap in the clean chroot,
# then every process of the game is stopped (as DroidDeck does while the screen is off) for STOP seconds
# and continued. The client log should show the sleep being noticed and the room connection coming back.
. "$(dirname "$0")/env.sh"
R=$APBUILD; H=$H
STOP=${STOP:-120}
export TIMEOUT=$((STOP + 170))
(
  sleep 75
  P=$(pgrep -f "/opt/droiddeck-apps/|archipelago-android/runtime" | tr '\n' ' ')
  echo "stopping $(echo $P | wc -w) processes for ${STOP}s" > /tmp/sleep-test.out
  kill -STOP $P; sleep "$STOP"; kill -CONT $P
  echo "continued at $(date +%T)" >> /tmp/sleep-test.out
) &
bash "$H/build/09-test-generic.sh" "$PATCH_TMC" \
  "$R/roms-in/Legend of Zelda, The - The Minish Cap (Europe) (En,Fr,De,Es,It).gba" 100000 \
  "$R/stage/archipelago/custom_worlds/tmc.apworld" | sed -n 1,2p
cat /tmp/sleep-test.out
D=$(ls -d /opt/apchroot/clean/root/.local/share/archipelago-android/P3*/)
grep -n "^==\|room page\|has joined\|^Connected\|Lost connection\|reconnect\|refused\|Connecting" "$D/logs/client.log" | cut -c1-200
echo "---- launcher"; grep "^==" "$D/logs/launcher.log" | cut -c1-200
