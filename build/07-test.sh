#!/bin/bash
# Run as root. End-to-end test of a package the way DroidDeck would run it:
#  - inside a *clean* Debian 11 x86-64 chroot (no Mono, Python or BizHawk libraries installed; Debian 11
#    is the base of the Steam Linux Runtime that DroidDeck uses for x86 programs),
#  - as root, from a copy of the package folder, started with "bash ./Play.sh".
# usage: 07-test.sh <package name> [frames to run, default 2400] [command to send to the local server]
set -uo pipefail
NAME=${1:?package name}; FRAMES=${2:-2400}; SEND=${3:-}
. "$(dirname "$0")/../tools/env.sh"
C=/opt/apchroot/clean; T=/opt/apchroot/bullseye; B=$APBUILD; PKG=$B/package/$NAME
if [ ! -x "$C/bin/bash" ]; then
  mkdir -p "$C"
  debootstrap --variant=minbase bullseye "$C" http://deb.debian.org/debian >/dev/null
  chroot "$C" bash -c 'export DEBIAN_FRONTEND=noninteractive; apt-get update -qq; apt-get install -y -qq --no-install-recommends \
     libx11-6 libxext6 libxrandr2 libxi6 libxcursor1 libxinerama1 libxrender1 libxfixes3 libxss1 libxxf86vm1 libgl1 libegl1 libgl1-mesa-dri \
     libasound2 libpulse0 libudev1 libdbus-1-3 fontconfig fonts-dejavu-core >/dev/null 2>&1'
fi
for X in $C $T; do
  mountpoint -q $X/proc || mount -t proc proc $X/proc
  mountpoint -q $X/dev || mount --rbind /dev $X/dev
  mkdir -p $X/tmp/.X11-unix; mountpoint -q $X/tmp/.X11-unix || mount --bind /tmp/.X11-unix $X/tmp/.X11-unix
done
mkdir -p $C/mnt/wslg; mountpoint -q $C/mnt/wslg || mount --bind /mnt/wslg $C/mnt/wslg   # audio, as a device session has

pkill -f "/opt/droiddeck-apps/" 2>/dev/null; sleep 1
APPDIR=$C/opt/droiddeck-apps/test/files
rm -rf "$C/opt/droiddeck-apps"; if [ "${KEEP:-0}" != 1 ]; then rm -rf "$C/root/.local/share/archipelago-android" "$C/root/Storage"; fi
mkdir -p "$APPDIR"; cp -r "$PKG/." "$APPDIR/"
# The shared runtime, where a player would have copied it on internal storage (skipped for FULL packages).
if [ ! -f "$PKG/payload.tar.gz" ] && [ "${NORUNTIME:-0}" != 1 ]; then
  mkdir -p "$C/root/Storage/Droidipelago/runtime"
  cp -u "$B/payload/payload.tar.gz" "$B/payload/payload.id" "$C/root/Storage/Droidipelago/runtime/"
fi
# ROMS=<folder>: the player's own ROM folder on internal storage (for game folders that carry a patch file).
if [ -n "${ROMS:-}" ]; then mkdir -p "$C/root/Storage/Droidipelago/roms"; cp -u "$ROMS"/* "$C/root/Storage/Droidipelago/roms/"; fi
DATA=$C/root/.local/share/archipelago-android/$NAME

START=$(date +%s)
chroot $C env -i DISPLAY=:0 PULSE_SERVER=unix:/mnt/wslg/PulseServer HOME=/root PATH=/usr/bin:/bin TERM=xterm AP_SELFTEST=$FRAMES ${EXTRA_ENV:-} \
  bash -c 'cd /opt/droiddeck-apps/test/files && timeout '"${TIMEOUT:-240}"' bash ./Play.sh' > /tmp/aptest.out 2>&1 &
LP=$!
if [ -x $T/usr/bin/xdotool ]; then
  sleep ${WINWAIT:-45}
  echo "---- windows at ${WINWAIT:-45}s"
  chroot $T env DISPLAY=:0 bash -c 'for id in $(xdotool search --name "." 2>/dev/null | head -30); do echo "  $(xdotool getwindowname $id | head -c 300 | tr "\n" " ")"; done' | grep -v "Weston WM"
fi
if [ -n "$SEND" ]; then echo "---- sending to server: $SEND"; echo "$SEND" > "$DATA/logs/server.in"; fi
wait $LP
echo "launcher exit=$?  elapsed=$(( $(date +%s) - START ))s"
tail -4 /tmp/aptest.out
for f in emuhawk client server; do echo "---- $f.log"; grep -v "^ALSA\|zilliandomizer\|^  File\|^    \|^Traceback\|UserWarning\|warnings.warn" "$DATA/logs/$f.log" 2>/dev/null | tail -${TAILN:-12}; done
ls -la "$DATA" "$DATA/logs" "$DATA/bizhawk/GBA" 2>/dev/null | grep -v "^total"
cp "$DATA/logs/selftest.png" "$B/selftest.png" 2>/dev/null
