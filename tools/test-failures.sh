#!/bin/bash
# Run as root in WSL. Runs the generic download in the clean chroot through every "something is missing or
# broken" case the player guide mentions and prints what the launcher said. Nothing here should start a game.
# usage: test-failures.sh [case letters, default all]
. "$(dirname "$0")/env.sh"
B=$APBUILD; H=$H
C=/opt/apchroot/clean; S=$C/root/Storage/Droidipelago; D=$C/root/.local/share/archipelago-android
W=/tmp/failcases; rm -rf $W; mkdir -p $W
TMC=${PATCH_TMC:?set PATCH_TMC and PATCH_SM in tools/local.env}
SM=$PATCH_SM; TMCN=$(basename "$TMC"); SMN=$(basename "$SM")
COTM=$(ls "$B"/seed/out/AP_*_P1_Test.apcvcotm 2>/dev/null | head -1)   # a seed generated locally for the tests
EU="$B/roms-in/Legend of Zelda, The - The Minish Cap (Europe) (En,Fr,De,Es,It).gba"
US="$B/roms-in/tmc/Legend of Zelda, The - The Minish Cap (USA).gba"
SMROM=${SMROM:-/tmp/roms/Super Metroid (Japan, USA) (En,Ja).sfc}
TMCW=$(ls $B/stage/archipelago/custom_worlds/tmc.apworld $B/*/tmc.apworld $B/*/*/tmc.apworld 2>/dev/null | head -1)
echo "files: tmc=$([ -f "$TMC" ] && echo ok) sm=$([ -f "$SM" ] && echo ok) cotm=$([ -f "$COTM" ] && echo ok) eu=$([ -f "$EU" ] && echo ok) us=$([ -f "$US" ] && echo ok) smrom=$([ -f "$SMROM" ] && echo ok) tmcw=${TMCW:-MISSING}"

head -c 20000 "$TMC" > "$W/$TMCN"; mkdir $W/trunc; mv "$W/$TMCN" $W/trunc/
mkdir $W/garbage $W/empty $W/badworld $W/badrom $W/badzip $W/gf
head -c 30000 /dev/urandom > "$W/garbage/$SMN"
: > "$W/empty/$SMN"
head -c 40000 /dev/urandom > $W/badworld/tmc.apworld
head -c 9000000 "$EU" > "$W/badrom/Minish Cap (Europe) damaged.gba"
head -c 50000 /dev/urandom > "$W/badzip/Super Metroid.zip"
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\nROM=mgs1.chd\n' > "$W/gf/J missing rom.txt"
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\n' > "$W/gf/K no rom line.txt"
printf 'SLOT=Player\nROM=dummy.chd\n' > "$W/gf/L no server.txt"
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\nROM=dummy.pce\n' > "$W/gf/M unsupported.txt"
echo dummy > $W/gf/dummy.chd; echo dummy > $W/gf/dummy.pce

run() {  # run <letter> <description> <patch|none> <rom|none> [apworld] ; env GF=<game file>
  local L=$1 DESC=$2 P=$3 R=$4 A=${5:-}
  case " $WANT " in *" all "*|*" $L "*) ;; *) return ;; esac
  # start clean: the player's folders, per-game data, installed community worlds (the unpacked runtime stays)
  rm -rf "$S"/patches/* "$S"/roms/* "$S"/apworlds/* "$S"/logs "$S"/settings.conf 2>/dev/null
  find "$D" -mindepth 1 -maxdepth 1 ! -name runtime -exec rm -rf {} + 2>/dev/null
  rm -f "$D"/runtime/archipelago/custom_worlds/*.apworld 2>/dev/null
  echo; echo "######## $L. $DESC"
  KEEP=1 TIMEOUT=${TIMEOUT:-75} TAILN=1 GAMEFILE=${GF:-} bash $H/build/09-test-generic.sh "$P" "$R" 300 $A > $W/out.txt 2>&1
  grep -m1 'launcher exit' $W/out.txt
  # the on-screen message is everything from the "!! " line to the end of the launcher log
  LOG=$(ls -t "$D"/*/logs/launcher.log 2>/dev/null | head -1)
  if [ -n "$LOG" ] && grep -q '^!! ' "$LOG"; then sed -n '/^!! /,$p' "$LOG" | cut -c1-400
  else echo "(no !! message)"; tail -5 /tmp/aptest.out | cut -c1-300; [ -n "$LOG" ] && tail -4 "$LOG" | cut -c1-300; fi
  echo "   logs copied to the player's folder: $(ls "$S"/logs/*/ 2>/dev/null | tr '\n' ' ')"
  PNG=$(dirname "${LOG:-/x/y}")/message.png; mkdir -p $H/dist/messages
  if [ -f "$PNG" ]; then cp "$PNG" "$H/dist/messages/$L.png"; echo "   screen picture saved: $L.png"; else echo "   NO SCREEN PICTURE"; fi
}
WANT=${*:-all}
run A "nothing added at all" none none
run B "community patch, ROM present, no apworld" "$TMC" "$EU"
run C "patch + apworld, no ROM at all" "$TMC" none "$TMCW"
run D "patch + apworld, wrong version of the ROM (USA instead of Europe)" "$TMC" "$US" "$TMCW"
run E "patch + apworld, damaged ROM (cut short)" "$TMC" "$W/badrom/Minish Cap (Europe) damaged.gba" "$TMCW"
run F "patch file cut short (incomplete download)" "$W/trunc/$TMCN" "$EU" "$TMCW"
run G "patch file is garbage" "$W/garbage/$SMN" "$SMROM"
run P "patch file is empty (0 bytes)" "$W/empty/$SMN" "$SMROM"
run H "core-game patch, only a different game's ROM present" "$SM" "$EU"
run O "core-game patch, ROM zip is damaged" "$SM" "$W/badzip/Super Metroid.zip"
run I "patch + damaged apworld file + right ROM" "$TMC" "$EU" "$W/badworld/tmc.apworld"
run N "patch from the host (no room address inside), right ROM, no settings.conf" "$COTM" "$B/seed/base.gba"
GF="$W/gf/J missing rom.txt" run J "game file names a ROM that is not there" none none
GF="$W/gf/K no rom line.txt" run K "game file without a ROM line" none none
GF="$W/gf/L no server.txt" run L "game file without a SERVER line" none "$W/gf/dummy.chd"
GF="$W/gf/M unsupported.txt" run M "game file for an unsupported system" none "$W/gf/dummy.pce"
