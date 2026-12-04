#!/bin/bash
# Run as root in WSL. Checks Droidipelago/saves with a real game in the clean chroot: the game is started
# twice through build/09-test-generic.sh. After the first run the emulator's saves must be in
# Droidipelago/saves/<game>/. Before the second, the battery save there is changed (one byte in its middle, or a
# made-up file when the game wrote none); the second run must bring it in, keep the replaced one as .replaced, and
# the emulator must have used it (unless the game itself rewrote its save meanwhile, which is reported).
# usage: test-saves.sh <patch> <rom> [frames] [apworld ...]
#   SETTINGS=<file>  copied as Droidipelago/settings.conf (SNES_EMULATOR=snes9x to try snes9x-nwa, say)
# Uses no room by default: SETTINGS without SERVER= gets SERVER=localhost:1 and WAKE_ROOM=0 added, so the
# client never reaches a real room.
set -u
. "$(dirname "$0")/env.sh"
PATCH=${1:?patch}; ROM=${2:?rom}; FRAMES=${3:-1800}; shift 3 2>/dev/null || shift $#
C=$APCHROOT/clean; S=$C/root/Storage/Droidipelago
NAME=$(basename "$PATCH" | sed 's/\.[^.]*$//' | tr -c 'A-Za-z0-9._\n-' '_')
D=$C/root/.local/share/archipelago-android/$NAME; P=$S/saves/$NAME
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
{ [ -n "${SETTINGS:-}" ] && cat "$SETTINGS"; } > "$W/settings.conf"
grep -q '^SERVER=' "$W/settings.conf" || printf 'SERVER=localhost:1\nWAKE_ROOM=0\n' >> "$W/settings.conf"
HADINT=0; FAIL=0; bad() { echo "FAIL  $*"; FAIL=$((FAIL + 1)); }

echo "######## run 1: fresh start"
SETTINGS=$W/settings.conf bash "$H/build/09-test-generic.sh" "$PATCH" "$ROM" "$FRAMES" "$@" | sed -n 1,2p
grep '^== rom=\|^== save\|^!! save' "$D/logs/launcher.log"
echo "-- internal saves:"; (cd "$D" && find . -path ./rom -prune -o -type f \( -path '*saves/*' -o -path '*states/*' -o -path '*SaveRAM/*' -o -path '*State/*' \) -print)
echo "-- Droidipelago/saves/$NAME:"; (cd "$P" 2>/dev/null && find . -type f) || bad "no Droidipelago/saves/$NAME folder"
BAT=$(cd "$P" 2>/dev/null && ls | grep -Ev '\.bak$|AutoSaveRAM' | grep -E '\.(srm|SaveRAM)$' | head -1)
if [ -n "$BAT" ]; then
  INT=$(find "$D" -name "$BAT" -path '*save*' -o -name "$BAT" -path '*SaveRAM*' | head -1)
  cmp -s "$P/$BAT" "$INT" && echo "ok    battery save copied out: $BAT" || bad "copied-out $BAT differs from $INT"
  HADINT=1; cp "$INT" "$W/before"
  python3 -c 'import sys; b = bytearray(open(sys.argv[1], "rb").read()); b[len(b) // 2] ^= 0x5A; open(sys.argv[1], "wb").write(b)' "$P/$BAT"
else
  echo "(the game wrote no battery save in run 1; bringing in a made-up one)"
  case "$(grep -o 'emulator=[a-z0-9]*' "$D/logs/launcher.log" | head -1)" in
    emulator=bizhawk) BAT=$(basename "$(ls "$D"/rom/*.* | grep -v '/\.' | head -1)"); BAT=${BAT%.*}.SaveRAM ;;
    *) BAT=$(basename "$(ls "$D"/rom/*.* | grep -v '/\.' | head -1)"); BAT=${BAT%.*}.srm ;;
  esac
  head -c 8192 /dev/zero | tr '\0' '\132' > "$P/$BAT"
fi
cp "$P/$BAT" "$W/want"; touch -d '2020-01-01' "$P/$BAT"      # an old date, as an adb push leaves it

echo "######## run 2: the changed save in Droidipelago/saves/$NAME/$BAT must be brought in"
KEEP=1 SETTINGS=$W/settings.conf bash "$H/build/09-test-generic.sh" "$PATCH" "$ROM" "$FRAMES" "$@" | sed -n 1,2p
grep '^== save\|^!! save' "$D/logs/launcher.log"
grep -q "^== save: brought in Droidipelago/saves/$NAME/$BAT" "$D/logs/launcher.log" && echo "ok    brought in" || bad "not brought in"
INT=$(find "$D" -name "$BAT" \( -path '*saves/*' -o -path '*SaveRAM/*' \) | head -1)
if [ "$HADINT" = 1 ]; then cmp -s "$INT.replaced" "$W/before" && echo "ok    replaced internal save kept as $BAT.replaced" || bad "no $BAT.replaced with the replaced save"; fi
AUTO=${INT%.SaveRAM}.AutoSaveRAM.SaveRAM
case "$BAT" in *.SaveRAM) [ -f "$AUTO" ] && { cmp -s "$AUTO" "$W/want" && echo "ok    BizHawk's AutoSaveRAM holds the brought-in save too" || echo "note  BizHawk's AutoSaveRAM differs from the brought-in save after the run"; } ;; esac
if cmp -s "$INT" "$W/want"; then echo "ok    the emulator kept the brought-in save (internal file equals it after the run)"
else echo "note  the internal save differs from the brought-in one after the run (the game may have rewritten it)"; fi
cmp -s "$INT" "$P/$BAT" && echo "ok    player's copy equals the internal save after the run" || bad "player's copy differs from the internal save after the run"
echo "======== $NAME: $FAIL failed"
exit "$FAIL"
