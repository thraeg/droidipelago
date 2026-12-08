#!/bin/bash
# The launcher's "something is missing or broken" cases that need no ROM, no patch file from a real room and
# no handheld, so they can run anywhere, CI included. The cases that need those are in tools/test-failures.sh.
#
# usage: test-norom.sh <unpacked Droidipelago folder> [folder for the screen pictures] ["case-name case-name ..."]
#
# Every case has a name of its own that says what it tests (lower case, digits and dashes: patch-garbage), used
# for choosing cases, in the results and for its picture (<name>.png). Before anything runs, the names of all
# `run` lines in this file are checked: a name used twice, or a chosen name that no case has, stops the script
# (exit code 99). Give a new case a new descriptive name; single letters collided when several branches each
# added a case.
#
# Run as root inside a clean Debian 11 x86-64 system (build/clean-setup.sh applied): build/build.sh starts it
# in the clean container, or in the clean chroot on the WSL path. It installs the folder where DroidDeck would
# see it (/root/Storage/Droidipelago, linked from /opt/droiddeck-apps/test/files) and starts Droidipelago.sh
# the way DroidDeck does. Each case must stop with exit code 2 (0 when a question is answered no), show the
# expected message (and save its picture), and copy the logs to the player's folder. The last case first moves
# the folder somewhere else.
# With REQUIRE_DISPLAY=1 the message must also have reached the X display named by DISPLAY. Exit code: the
# number of failed cases.
set -u
SRC=${1:?unpacked Droidipelago folder}; PICS=${2:-}; WANT=${3:-all}
# ---- case names: the registry is this file's own `run <name>` lines, checked before any case runs
CASES=$(sed -n 's/^run \([^ ]*\) .*/\1/p' "${BASH_SOURCE[0]}")
DUPS=$(printf '%s\n' $CASES | sort | uniq -d)
[ -z "$DUPS" ] || { echo "test-norom: case names used more than once: $(echo $DUPS); give each case a name of its own"; exit 99; }
for c in $CASES; do
  [[ $c =~ ^[a-z0-9][a-z0-9-]{2,}$ ]] || echo "test-norom: note: case name '$c' says nothing about the case; use a descriptive one (lower case, digits, dashes)"
done
for c in $WANT; do
  [ "$c" = all ] || case " $(echo $CASES) " in *" $c "*) ;; *) echo "test-norom: no case is named '$c'. Cases: $(echo $CASES)"; exit 99 ;; esac
done
want() { case " $WANT " in *" all "*|*" $1 "*) return 0 ;; esac; return 1; }   # want <name>: that case was chosen

S=/root/Storage/Droidipelago; D=/root/.local/share/archipelago-android; APPDIR=/opt/droiddeck-apps/test/files
W=/tmp/norom; rm -rf "$W"; mkdir -p "$W"
[ -f "$SRC/Droidipelago.sh" ] || { echo "no Droidipelago.sh in $SRC"; exit 99; }
if [ "$(readlink -f "$SRC")" != "$S" ]; then rm -rf "$S"; mkdir -p /root/Storage; cp -r "$SRC" "$S"; fi
rm -rf "$D" /opt/droiddeck-apps; mkdir -p "$(dirname "$APPDIR")"; ln -s "$S" "$APPDIR"
[ -n "$PICS" ] && mkdir -p "$PICS"
PY=$D/runtime/runtime/python/bin/python3   # exists once the first case has unpacked the runtime

# Made-up inputs: no real room, player or game data in any of them.
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\nROM=mgs1.chd\n' > "$W/J missing rom.txt"
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\n' > "$W/K no rom line.txt"
printf 'SLOT=Player\nROM=dummy.chd\n' > "$W/L no server.txt"
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\nROM=dummy.pce\n' > "$W/M unsupported.txt"
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\nGAME=nonesuch\n' > "$W/N unknown game.txt"
printf 'SLOT=Player\nGAME=meritous\n' > "$W/O meritous no server.txt"
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\nGAME=doom\n' > "$W/P doom no wad.txt"
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\nGAME=VVVVVV\n' > "$W/B vvvvvv no data.txt"
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\nGAME=aquaria\n' > "$W/C aquaria no game.txt"
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\nGAME=Hollow Knight\n' > "$W/D hollow knight no droiddeck.txt"
echo dummy > "$W/dummy.chd"; echo dummy > "$W/dummy.pce"
mkdir "$W/garbage" "$W/empty" "$W/badworld" "$W/core" "$W/community"
head -c 30000 /dev/urandom > "$W/garbage/P1_Player_xxxxxxxx.apsm"
: > "$W/empty/P1_Player_xxxxxxxx.apsm"
head -c 40000 /dev/urandom > "$W/badworld/tmc.apworld"
# A patch file that reads as a real one (only its archipelago.json), for a core game and a community game.
mkpatch() {  # mkpatch <file> <game> [patch format version] [what it makes, e.g. .iso]
  "$PY" -c 'import json, sys, zipfile
m = {"game": sys.argv[2], "player_name": "Player", "player": 1, "server": "archipelago.gg:12345",
     "compatible_version": int(sys.argv[3]), "version": 6}
if sys.argv[4]:
    m.update(result_file_ending=sys.argv[4], procedure=[["apply_tokens", ["token_data.bin"]]],
             base_checksum="0" * 32)
with zipfile.ZipFile(sys.argv[1], "w") as z:
    z.writestr("archipelago.json", json.dumps(m))' "$1" "$2" "${3:-5}" "${4:-}"
}
# An .apworld that says it needs a far newer Archipelago (only its manifest and an empty module: it never loads).
mkworld() {  # mkworld <file> <game> <minimum Archipelago version>
  "$PY" -c 'import json, sys, zipfile
with zipfile.ZipFile(sys.argv[1], "w") as z:
    z.writestr("tmc/archipelago.json", json.dumps({"game": sys.argv[2], "minimum_ap_version": sys.argv[3],
                                                   "compatible_version": 7, "version": 7}))
    z.writestr("tmc/__init__.py", "")' "$1" "$2" "$3"
}

PASS=0; FAIL=0; RESULTS=
TESTENV=(); PICNAME=; POSTCHECK=      # extra environment, the picture to expect, an extra check (the startcheck cases)
run() {  # run <name> <description> <expected text> [patch|-] [rom|-] [apworld|-] [game file|-] [settings.conf line]
  local L=$1 DESC=$2 EXPECT=$3 P=${4:--} R=${5:--} A=${6:--} G=${7:--} CONF=${8:-}
  want "$L" || return
  rm -rf "$S"/patches/* "$S"/roms/* "$S"/apworlds/* "$S"/logs "$S"/settings.conf 2>/dev/null
  find "$D" -mindepth 1 -maxdepth 1 ! -name runtime -exec rm -rf {} + 2>/dev/null
  rm -f "$D"/runtime/archipelago/custom_worlds/*.apworld 2>/dev/null
  [ "$P" != - ] && { cp "$P" "$S/patches/"; touch -d '-1 minute' "$S/patches/$(basename "$P")"; }
  [ "$R" != - ] && cp "$R" "$S/roms/"
  [ "$A" != - ] && cp "$A" "$S/apworlds/"
  [ "$G" != - ] && { cp "$G" "$S/patches/"; touch "$S/patches/$(basename "$G")"; }
  [ -n "$CONF" ] && echo "$CONF" > "$S/settings.conf"
  echo; echo "######## $L. $DESC"
  local START=$(date +%s)
  env -i DISPLAY="${DISPLAY:-}" HOME=/root PATH=/usr/bin:/bin TERM=xterm AP_SELFTEST=300 "${TESTENV[@]}" \
    bash -c 'cd -P '"$APPDIR"' && timeout '"${TIMEOUT:-300}"' bash ./Droidipelago.sh' > "$W/out.txt" 2>&1
  local RC=$? WHY=
  echo "launcher exit=$RC  elapsed=$(( $(date +%s) - START ))s"
  local LOG; LOG=$(ls -t "$D"/*/logs/launcher.log 2>/dev/null | head -1)
  local MSG=; [ -n "$LOG" ] && MSG=$(sed -n '/^!! /,$p' "$LOG")
  if [ -n "$MSG" ]; then echo "$MSG" | grep -v '^msgbox' | cut -c1-300; else tail -8 "$W/out.txt"; fi
  [ "$RC" = "${WANTRC:-2}" ] || WHY="$WHY exit code $RC, expected ${WANTRC:-2};"
  echo "$MSG" | grep -qF -- "$EXPECT" || WHY="$WHY message lacks '$EXPECT';"
  local PNG; PNG=$(dirname "${LOG:-/x/y}")/${PICNAME:-message.png}
  if [ -f "$PNG" ]; then [ -n "$PICS" ] && cp "$PNG" "$PICS/$L.png"; else WHY="$WHY no screen picture;"; fi
  if [ "${REQUIRE_DISPLAY:-0}" = 1 ]; then grep -q '^msgbox: .*display open' "$LOG" 2>/dev/null || WHY="$WHY message not shown on the display;"; fi
  ls "$S"/logs/*/launcher.log >/dev/null 2>&1 || WHY="$WHY logs not copied to the player's folder;"
  [ -n "${POSTCHECK:-}" ] && WHY="$WHY$($POSTCHECK "$LOG")"
  record "$L" "$DESC" "$WHY"
}
# record <name> <description> <what went wrong, empty if nothing>: counts the case and adds it to the results.
# A case that does not go through run (one that must start Droidipelago.sh some other way) calls it itself.
record() {
  if [ -z "$3" ]; then PASS=$((PASS + 1)); RESULTS="$RESULTS
  ok    $1. $2"
  else FAIL=$((FAIL + 1)); RESULTS="$RESULTS
  FAIL  $1. $2:$3"; fi
}

run no-patch "nothing added at all" "No Archipelago patch file was found"
[ -x "$PY" ] || { echo "the runtime was not unpacked; stopping"; exit 99; }
mkpatch "$W/core/P1_Player_xxxxxxxx.apsm" "Super Metroid"
mkpatch "$W/community/P1_Player_xxxxxxxx.aptmc" "The Minish Cap"
mkdir "$W/newer" "$W/newworld"
mkpatch "$W/newer/P1_Player_xxxxxxxx.apsm" "Super Metroid" 99
# A patch file that makes a disc (.iso), for a game whose client cannot reach ARMSX2 over PINE.
mkdir -p "$W/disc"; mkpatch "$W/disc/P1_Player_xxxxxxxx.apsm" "Super Metroid" 5 .iso
mkworld "$W/newworld/tmc.apworld" "The Minish Cap" 9.9.9
run core-no-rom "core-game patch, no ROM at all" "ROM not found for Super Metroid" "$W/core/P1_Player_xxxxxxxx.apsm"
run community-no-apworld "community patch, no apworld" "is a community game" "$W/community/P1_Player_xxxxxxxx.aptmc"
run patch-garbage "patch file is garbage, no ROM" "This patch file is damaged or incomplete (30000 bytes)" "$W/garbage/P1_Player_xxxxxxxx.apsm"
run patch-empty "patch file is empty (0 bytes), no ROM" "This patch file is damaged or incomplete (0 bytes)" "$W/empty/P1_Player_xxxxxxxx.apsm"
run apworld-damaged "damaged apworld file" "This .apworld file in Droidipelago/apworlds is damaged" "$W/community/P1_Player_xxxxxxxx.aptmc" - "$W/badworld/tmc.apworld"
run disc-no-pine "disc patch for a game whose client has no PINE" "its Archipelago client does not talk to ARMSX2" "$W/disc/P1_Player_xxxxxxxx.apsm"
run patch-too-new "patch file from a newer Archipelago" "made by a newer Archipelago than this Droidipelago can read" "$W/newer/P1_Player_xxxxxxxx.apsm"
run apworld-too-new "apworld that needs a newer Archipelago" "tmc.apworld (for 'The Minish Cap') needs Archipelago 9.9.9 or newer" "$W/community/P1_Player_xxxxxxxx.aptmc" - "$W/newworld/tmc.apworld"
run gamefile-rom-missing "game file names a ROM that is not there" "'mgs1.chd' was not found there" - - - "$W/J missing rom.txt"
run gamefile-no-rom-line "game file without a ROM line" "This game file needs a line  ROM=" - - - "$W/K no rom line.txt"
run gamefile-no-server "game file without a SERVER line" "No room address is set for this game" - "$W/dummy.chd" - "$W/L no server.txt"
run gamefile-unsupported-system "game file for an unsupported system" "this system is not supported yet" - "$W/dummy.pce" - "$W/M unsupported.txt"
run gamefile-unknown-game "game file names a game the runtime does not have" "is not a game Droidipelago can start this way" - - - "$W/N unknown game.txt"
run meritous-no-server "Meritous game file without a SERVER line" "No room address is set for this game" - - - "$W/O meritous no server.txt"
run doom-no-wad "DOOM game file, no DOOM.WAD" "needs its game data file, DOOM.WAD" - - - "$W/P doom no wad.txt"
run vvvvvv-no-data "VVVVVV game file, no data.zip" "needs its data file, data.zip" - - - "$W/B vvvvvv no data.txt"
run aquaria-no-game "Aquaria game file, no game folder" "needs the game's own files" - - - "$W/C aquaria no game.txt"
run steam-outside-droiddeck "Steam game file outside DroidDeck (no FEX)" "is a Steam game" - - - "$W/D hollow knight no droiddeck.txt"
# GAME= in settings.conf (the companion app's "play next" choice) starts that file although a game file is newer,
# and is ignored when the file it names is gone.
run settings-game-picks-older "GAME= picks the older patch file" "ROM not found for Super Metroid" "$W/core/P1_Player_xxxxxxxx.apsm" - - "$W/J missing rom.txt" "GAME='P1_Player_xxxxxxxx.apsm'"
run settings-game-file-gone "GAME= names a missing file: newest starts" "'mgs1.chd' was not found there" "$W/core/P1_Player_xxxxxxxx.apsm" - - "$W/J missing rom.txt" "GAME=gone.apsm"

# The start-up check (Droidipelago.sh, start_check): programs an earlier start left running are stopped, only
# when they are Droidipelago's (by the runtime's path or the AP_DROIDIPELAGO_START mark), never by name alone, and
# never Steam; memory or storage that is short leads to a question (no, in a self-test), and the start stops.
printf 'SLOT=Player
SERVER=archipelago.gg:12345
GAME=meritous
' > "$W/E meritous.txt"
printf 'SLOT=Player
SERVER=archipelago.gg:12345
GAME=Hollow Knight
' > "$W/F hollow knight.txt"
fake() {  # fake <name> <argv0> [VAR=value]: a sleeping program whose parent has gone, as an earlier start's are
  ( ( exec env ${3:+"$3"} bash -c 'exec -a "$0" sleep 600' "$2" ) & echo $! > "$W/fake-$1" ); }
alive() { kill -0 "$(cat "$W/fake-$1")" 2>/dev/null; }
leftovers_check() {  # what the case below expects of the fake programs
  local why=
  alive path && why="$why our runtime's program still running;"
  alive mark && why="$why a marked program still running;"
  alive held && why="$why a suspended program of ours still running;"
  alive name || why="$why a program that only shares a name was stopped;"
  alive steam || why="$why Steam was stopped;"
  grep -q 'start-up check: stopped 3 programs' "$1" || why="$why launcher.log does not say what was stopped;"
  grep -q 'start-up check: also running: Steam' "$1" || why="$why launcher.log does not mention Steam;"
  grep -q 'start-up check took' "$1" || why="$why no time for the check;"
  echo "$why"
}
if want startcheck-leftovers; then
  fake path "$D/runtime/runtime/python/bin/python3"
  fake mark retroarch AP_DROIDIPELAGO_START=1
  fake held "$D/runtime/retroarch/usr/bin/retroarch"
  fake name retroarch
  fake steam /root/.local/share/Steam/ubuntu12_32/steam AP_DROIDIPELAGO_START=1
  sleep 0.5; kill -STOP "$(cat "$W/fake-held")"         # (once it runs under its new name)
fi
POSTCHECK=leftovers_check
run startcheck-leftovers "start-up check: earlier start's programs stopped, others left" "No Archipelago patch file was found"
POSTCHECK=
for f in path mark held name steam; do [ -f "$W/fake-$f" ] && kill -9 "$(cat "$W/fake-$f")" 2>/dev/null; done
PICNAME=question.png; WANTRC=0       # no answer counts as no, and a no ends quietly (exit code 0)
TESTENV=(AP_TEST_MEMAVAIL_MB=600)
run startcheck-low-memory "start-up check: low memory, player asked" "This handheld is short of free memory: 0.6 GB is free, and this game needs about 1.0 GB" - - - "$W/E meritous.txt"
TESTENV=(AP_TEST_MEMAVAIL_MB=2000)
run startcheck-steam-memory "start-up check: Hollow Knight needs more memory" "needs about 2.7 GB" - - - "$W/F hollow knight.txt"
TESTENV=(AP_TEST_FREE_MB=120)
run startcheck-low-storage "start-up check: low storage, player asked" "This handheld is almost out of storage space: 120 MB on internal storage" - - - "$W/E meritous.txt"
TESTENV=(); PICNAME=; WANTRC=

# RETROARCH=android: a game that runs in RetroArch goes to the RetroArch app on the handheld instead
# (launch-retroarch-android.sh). A disc in Droidipelago/roms is handed over where it is, at its Android path, and
# nothing starts the runtime's own RetroArch; ra_wait.py waits on the app's port. (Exit 0: the self-test stops
# once it has said what the player is to do. RA_APP_WARN_AFTER=0: the warning for a RetroArch that never
# answers is shown at once.)
printf 'SLOT=Player
SERVER=archipelago.gg:12345
ROM=dummy.chd
' > "$W/I retroarch app.txt"
android_check() {
  local why= L; L=$(dirname "$1")
  grep -qx 'ROM=/storage/emulated/0/Droidipelago/roms/dummy.chd' "$L/retroarch-start.txt" 2>/dev/null || why="$why play/retroarch-start.txt lacks the ROM's Android path;"
  grep -qx 'CORE=pcsx_rearmed_libretro_android.so' "$L/retroarch-start.txt" 2>/dev/null || why="$why play/retroarch-start.txt lacks the core;"
  grep -q 'waiting for RetroArch on UDP 55355' "$L/retroarch.log" 2>/dev/null || why="$why ra_wait.py did not start;"
  grep -q 'RetroArch exited' "$1" && why="$why the runtime's RetroArch was started;"
  grep -qx 'STATE=waiting' "$L/retroarch-state.txt" 2>/dev/null || why="$why play/retroarch-state.txt does not say waiting;"
  grep -q 'has not reached RetroArch' "$1" || why="$why no warning about RetroArch not answering (RA_APP_WARN_AFTER=0);"
  ls "$S"/play/retroarch-*.txt >/dev/null 2>&1 && why="$why play/retroarch-*.txt left after the session ended;"
  echo "$why"
}
PICNAME=retroarch-app.png; WANTRC=0; POSTCHECK=android_check
run retroarch-app "RETROARCH=android: the game goes to the RetroArch app" "waiting for the RetroArch app to run Droidipelago/roms/dummy.chd with pcsx_rearmed_libretro_android.so" - "$W/dummy.chd" - "$W/I retroarch app.txt" $'RETROARCH=android
RA_APP_WARN_AFTER=0'
PICNAME=; WANTRC=; POSTCHECK=
rm -rf "$S/play"

# The folder may be anywhere (Download, an SD card), not only at the top of internal storage: the patch file
# must be found in the folder the script is in. /root/Storage stays, without a Droidipelago folder in it.
if want folder-elsewhere; then
  S2=/media/card/Games/Droidipelago; rm -rf "$(dirname "$S2")"; mkdir -p "$(dirname "$S2")"; mv "$S" "$S2"
  rm -f "$APPDIR"; ln -s "$S2" "$APPDIR"; S=$S2
fi
run folder-elsewhere "folder elsewhere: core-game patch, no ROM" "ROM not found for Super Metroid" "$W/core/P1_Player_xxxxxxxx.apsm"

echo; echo "======== no-ROM failure cases: $PASS passed, $FAIL failed$RESULTS"
exit "$FAIL"
