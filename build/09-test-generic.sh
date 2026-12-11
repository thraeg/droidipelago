#!/bin/bash
# Run as root. End-to-end test of the generic download (Droidipelago.zip) the way a player uses it:
# the unzipped "Droidipelago" folder on internal storage, the player's patch file in Droidipelago/patches,
# their ROM in Droidipelago/roms, optional .apworld files in Droidipelago/apworlds, and only the launcher
# folder added to DroidDeck. In the clean Debian 11 chroot that build.sh --chroot makes for the no-ROM tests.
# usage: 09-test-generic.sh <patch file | none> <rom file | none> [frames, default 2400] [apworld ...]
set -uo pipefail
PATCH=${1:?patch file or none}; ROM=${2:?rom file or none}; FRAMES=${3:-2400}; shift 3 2>/dev/null || shift $#
. "$(dirname "$0")/../tools/env.sh"
C=$APCHROOT/clean; T=$APCHROOT/bullseye; B=$APBUILD
[ -x "$C/bin/bash" ] || { echo "run sudo bash build/build.sh --chroot once first (it creates the clean chroot)"; exit 1; }
for X in $C $T; do
  mountpoint -q $X/proc || mount -t proc proc $X/proc
  mountpoint -q $X/dev || mount --rbind /dev $X/dev
  mkdir -p $X/tmp/.X11-unix; mountpoint -q $X/tmp/.X11-unix || mount --bind /tmp/.X11-unix $X/tmp/.X11-unix
done
mkdir -p $C/mnt/wslg; mountpoint -q $C/mnt/wslg || mount --bind /mnt/wslg $C/mnt/wslg

pkill -f "/opt/droiddeck-apps/" 2>/dev/null; sleep 1
S=$C/root/Storage/Droidipelago
APPDIR=$C/opt/droiddeck-apps/test/files
rm -rf "$C/opt/droiddeck-apps"
if [ "${KEEP:-0}" != 1 ]; then rm -rf "$C/root/.local/share/archipelago-android" "$C/root/Storage"; fi
mkdir -p "$C/root/Storage"; cp -ru "$B/payload/zip/Droidipelago" "$C/root/Storage/"
# DroidDeck links to the folder that holds the chosen script (it has no programs in it) and runs it there.
mkdir -p "$(dirname "$APPDIR")"; ln -s /root/Storage/Droidipelago "$APPDIR"
[ -n "${RACFG:-}" ] && cp "$RACFG" "$S/retroarch/retroarch.cfg"
# SETTINGS=<file>: copied as Droidipelago/settings.conf (SERVER= for a locally generated seed, SNES_EMULATOR=, ...).
[ -n "${SETTINGS:-}" ] && cp "$SETTINGS" "$S/settings.conf"
NAME=setup
if [ "$PATCH" != none ]; then cp "$PATCH" "$S/patches/"; NAME=$(basename "$PATCH" | sed 's/\.[^.]*$//' | tr -c 'A-Za-z0-9._\n-' '_'); fi
[ "$ROM" != none ] && cp "$ROM" "$S/roms/"
# GAMEFILE=<text file>: a game without a patch file (SLOT=, SERVER=, ROM= lines), copied into patches.
if [ -n "${GAMEFILE:-}" ]; then cp "$GAMEFILE" "$S/patches/"; touch "$S/patches/$(basename "$GAMEFILE")"; NAME=$(basename "$GAMEFILE" | sed 's/\.[^.]*$//' | tr -c 'A-Za-z0-9._
-' '_'); fi
for w in "$@"; do cp "$w" "$S/apworlds/"; done
DATA=$C/root/.local/share/archipelago-android/$NAME

START=$(date +%s)
chroot $C env -i DISPLAY=:0 PULSE_SERVER=unix:/mnt/wslg/PulseServer HOME=/root PATH=/usr/bin:/bin TERM=xterm AP_SELFTEST=$FRAMES ${EXTRA_ENV:-} \
  bash -c 'cd -P /opt/droiddeck-apps/test/files && timeout '"${TIMEOUT:-240}"' bash ./Droidipelago.sh' > /tmp/aptest.out 2>&1
echo "launcher exit=$?  elapsed=$(( $(date +%s) - START ))s  name=$NAME"
tail -6 /tmp/aptest.out
for f in launcher patch emuhawk retroarch snes9x s9x_config sni bridge client; do echo "---- $f.log"; grep -v "^ALSA\|zilliandomizer\|^  File\|^    \|^Traceback\|UserWarning\|warnings.warn" "$DATA/logs/$f.log" 2>/dev/null | tail -${TAILN:-12}; done
echo "---- shared logs"; ls "$S/logs/$NAME" 2>/dev/null
cp "$DATA/logs/selftest.png" "$B/selftest.png" 2>/dev/null
