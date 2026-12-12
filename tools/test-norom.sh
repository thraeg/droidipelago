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
# expected message (and save its picture), and copy the logs to the player's folder. folder-elsewhere first
# moves the folder somewhere else. layer-damaged, update-one-layer and update-wrong-base change the layer archives;
# emulator-ports-loopback starts the runtime's RetroArch with no game to see where its command port listens;
# apquest-happy-path is the happy path, APQuest joining a solo room this script generates and hosts on 127.0.0.1
# (no network beyond this system).
# With REQUIRE_DISPLAY=1 the message must also have reached the X display named by DISPLAY. Exit code: the
# number of failed cases.
set -u
SRC=${1:?unpacked Droidipelago folder}; PICS=${2:-}; WANT=${3:-all}
# One run at a time in this system: two at once share its folders, and each start-up check stops the other's
# programs as leftovers of an earlier start.
if command -v flock >/dev/null 2>&1; then
  exec 9> /tmp/test-norom.lock
  flock -n 9 || { echo "another test-norom.sh run is going in this system; waiting for it"; flock -w 3600 9 || exit 99; }
fi

# ---- case names: the registry is this file's own `run <name>` lines, checked before any case runs
CASES=$(sed -n -e 's/^run \([^ ]*\) .*/\1/p' -e 's/^if want_own \([^;]*\);.*/\1/p' "${BASH_SOURCE[0]}")
DUPS=$(printf '%s\n' $CASES | sort | uniq -d)
[ -z "$DUPS" ] || { echo "test-norom: case names used more than once: $(echo $DUPS); give each case a name of its own"; exit 99; }
for c in $CASES; do
  [[ $c =~ ^[a-z0-9][a-z0-9-]{2,}$ ]] || echo "test-norom: note: case name '$c' says nothing about the case; use a descriptive one (lower case, digits, dashes)"
done
for c in $WANT; do
  [ "$c" = all ] || case " $(echo $CASES) " in *" $c "*) ;; *) echo "test-norom: no case is named '$c'. Cases: $(echo $CASES)"; exit 99 ;; esac
done
want() { case " $WANT " in *" all "*|*" $1 "*) return 0 ;; esac; return 1; }   # want <name>: that case was chosen
# The same for a case that starts Droidipelago.sh itself (no run line): its `if want_own <name>; then` line is
# what puts it in the registry above.
want_own() { want "$1"; }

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
printf 'SLOT=Player\nSERVER=local\nGAME=meritous\n' > "$W/3 meritous local.txt"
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
  rm -rf "$S"/patches/* "$S"/patches/.arrived "$S"/roms/* "$S"/apworlds/* "$S"/logs "$S"/settings.conf 2>/dev/null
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
  [ -z "$MSG" ] && [ "${WANTRC:-2}" = 0 ] && [ -n "$LOG" ] && MSG=$(cat "$LOG")     # (a start screen, not a problem)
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
# GameCube games run in Dolphin for Android. The Wind Waker's disc is made on a computer: without it the player is
# told so; with one named after the patch file (here only a disc's first bytes), the start screen for Dolphin is
# shown, the settings file for Dolphin is written, and the player's disc is left where it is.
mkdir -p "$W/gc"; mkpatch "$W/gc/P1_Player_xxxxxxxx.aptww" "The Wind Waker"
"$PY" -c 'import sys
b = bytearray(0x500); b[:6] = b"GZLE99"; b[0x1c:0x20] = b"\xc2\x33\x9f\x3d"
open(sys.argv[1], "wb").write(b)' "$W/gc/P1_Player_xxxxxxxx.iso"
run gamecube-no-disc "The Wind Waker with no disc made on a computer" "game disc has to be made on a computer first" "$W/gc/P1_Player_xxxxxxxx.aptww"
gamecube_check() {
  local why=
  grep -qx 'GDBPort = 2345' "$S/patched_games/gamecube/GZLE99.ini" 2>/dev/null || why="$why no Droidipelago/patched_games/gamecube/GZLE99.ini with the port;"
  [ -f "$S/patched_games/gamecube/P1_Player_xxxxxxxx.iso" ] || why="$why the player's disc is gone;"
  grep -q "client=component emulator=dolphin" "$1" || why="$why the game was not sent to Dolphin;"
  grep -q "msgbox: " "$1" || why="$why no start screen;"
  echo "$why"
}
WANTRC=0; POSTCHECK=gamecube_check
mkdir -p "$S/patched_games/gamecube"; cp "$W/gc/P1_Player_xxxxxxxx.iso" "$S/patched_games/gamecube/"
run gamecube-disc-ready "The Wind Waker with its disc: the start screen for Dolphin" "waiting for the game on 127.0.0.1:2345" "$W/gc/P1_Player_xxxxxxxx.aptww"
WANTRC=; POSTCHECK=; rm -rf "$S/patched_games"
# 3DS games run in Azahar for Android. The stand-in for A Link Between Worlds' .apworld has the real one's name,
# setting and patch ending and makes a mod of one file; the "game" is only a card image's headers.
mkdir "$W/n3ds" "$W/n3ds/plain" "$W/n3ds/encrypted"; mkpatch "$W/n3ds/P1_Player_xxxxxxxx.apalbw" "A Link Between Worlds"
"$PY" - "$W/n3ds" <<'EOF'
import struct, sys, zipfile
top = sys.argv[1]
b = bytearray(16 * 0x200)
b[0x100:0x104], b[0x108:0x110] = b"NCSD", struct.pack("<Q", 0x00040000000EC300)
b[0x120:0x128], b[0x300:0x304] = struct.pack("<II", 1, 16), b"NCCH"
open(top + "/encrypted/game.3ds", "wb").write(b)
b[0x38F] = 4
open(top + "/plain/game.3ds", "wb").write(b)
with zipfile.ZipFile(top + "/albw.apworld", "w") as z:
    z.writestr("albw/archipelago.json", '{"game": "A Link Between Worlds", "compatible_version": 7, "version": 7}')
    z.writestr("albw/__init__.py", """
import time
import zipfile
from typing import ClassVar
import settings
from worlds.AutoWorld import World
from worlds.Files import APAutoPatchInterface
from worlds.LauncherComponents import Component, SuffixIdentifier, Type, components
class Rom(settings.UserFilePath):
    description = "ROM"
class Settings(settings.Group):
    rom_file: Rom = Rom("not there.3ds")
class StandIn(World):
    game = "A Link Between Worlds"
    settings: ClassVar[Settings]
    item_name_to_id = {}
    location_name_to_id = {}
class Patch(APAutoPatchInterface):
    game = "A Link Between Worlds"
    patch_file_ending = ".apalbw"
    result_file_ending = ".zip"
    def patch(self, target):
        with zipfile.ZipFile(target, "w") as z:
            z.writestr("00040000000EC300/code.ips", "made for this room")
def client(*args):
    time.sleep(600)
components.append(Component("Stand-in Client", func=client, component_type=Type.CLIENT,
                            file_identifier=SuffixIdentifier(".apalbw")))
""")
EOF
N3P=$W/n3ds/P1_Player_xxxxxxxx.apalbw; N3A=$W/n3ds/albw.apworld; AZ=$(dirname "$S")/azahar; rm -rf "$AZ"
run n3ds-no-game "3DS patch, no game file" "3DS game not found for A Link Between Worlds" "$N3P" - "$N3A"
run n3ds-encrypted "3DS patch, the game is an encrypted copy" "game.3ds is the right game, but it is encrypted" "$N3P" "$W/n3ds/encrypted/game.3ds" "$N3A"
run n3ds-no-azahar "3DS patch and game, Azahar never opened" "Azahar's user folder was not found" "$N3P" "$W/n3ds/plain/game.3ds" "$N3A"
run n3ds-bad-folder "AZAHAR_FOLDER names a folder that is not there" "It should be Azahar's user folder" "$N3P" "$W/n3ds/plain/game.3ds" "$N3A" - "AZAHAR_FOLDER=nowhere"
n3ds_check() {
  local why=
  [ "$(cat "$AZ/load/mods/00040000000EC300/code.ips" 2>/dev/null)" = "made for this room" ] || why="$why no mod in Azahar's load/mods;"
  grep -q "client=component emulator=azahar" "$1" || why="$why the game was not sent to Azahar;"
  grep -q "RPC server off, mod new" "$1" || why="$why the switch or the new mod was not seen;"
  grep -q "msgbox: " "$1" || why="$why no start screen;"
  echo "$why"
}
mkdir -p "$AZ/config" "$AZ/nand"; printf '[Debugging]\nenable_rpc_server = 0\n' > "$AZ/config/config.ini"
WANTRC=0; POSTCHECK=n3ds_check
run n3ds-ready "3DS game ready: the mod installed, the start screen for Azahar" "waiting for the game on 127.0.0.1" "$N3P" "$W/n3ds/plain/game.3ds" "$N3A"
WANTRC=; POSTCHECK=; rm -rf "$AZ"
run patch-too-new "patch file from a newer Archipelago" "made by a newer Archipelago than this Droidipelago can read" "$W/newer/P1_Player_xxxxxxxx.apsm"
run apworld-too-new "apworld that needs a newer Archipelago" "tmc.apworld (for 'The Minish Cap') needs Archipelago 9.9.9 or newer" "$W/community/P1_Player_xxxxxxxx.aptmc" - "$W/newworld/tmc.apworld"
run gamefile-rom-missing "game file names a ROM that is not there" "'mgs1.chd' was not found there" - - - "$W/J missing rom.txt"
run gamefile-no-rom-line "game file without a ROM line" "This game file needs a line  ROM=" - - - "$W/K no rom line.txt"
run gamefile-no-server "game file without a SERVER line" "No room address is set for this game" - "$W/dummy.chd" - "$W/L no server.txt"
run gamefile-unsupported-system "game file for an unsupported system" "this system is not supported yet" - "$W/dummy.pce" - "$W/M unsupported.txt"
run gamefile-unknown-game "game file names a game the runtime does not have" "is not a game Droidipelago can start this way" - - - "$W/N unknown game.txt"
run meritous-no-server "Meritous game file without a SERVER line" "No room address is set for this game" - - - "$W/O meritous no server.txt"
run server-local-nothing-to-host "SERVER=local with no multiworld to host" "SERVER=local is set" - - - "$W/3 meritous local.txt"
run doom-no-wad "DOOM game file, no DOOM.WAD" "needs its game data file, DOOM.WAD" - - - "$W/P doom no wad.txt"
run vvvvvv-no-data "VVVVVV game file, no data.zip" "needs its data file, data.zip" - - - "$W/B vvvvvv no data.txt"
run aquaria-no-game "Aquaria game file, no game folder" "needs the game's own files" - - - "$W/C aquaria no game.txt"
run steam-outside-droiddeck "Steam game file outside DroidDeck (no FEX)" "is a Steam game" - - - "$W/D hollow knight no droiddeck.txt"
# GAME= in settings.conf (the companion app's "play next" choice) starts that file although a game file is newer,
# and is ignored when the file it names is gone.
run settings-game-picks-older "GAME= picks the older patch file" "ROM not found for Super Metroid" "$W/core/P1_Player_xxxxxxxx.apsm" - - "$W/J missing rom.txt" "GAME='P1_Player_xxxxxxxx.apsm'"
run settings-game-file-gone "GAME= names a missing file: newest starts" "'mgs1.chd' was not found there" "$W/core/P1_Player_xxxxxxxx.apsm" - - "$W/J missing rom.txt" "GAME=gone.apsm"
# settings.conf is read as data (readconf.sh): a line that bash would run does nothing, and the start goes on with
# a note in the log.
settings_check() {
  [ -e /tmp/norom-ran ] && { echo " a line in settings.conf was run;"; rm -f /tmp/norom-ran; }
  grep -q '== settings: settings.conf line 3: PASSWORD has a space' "$1" || echo " no note about the password line;"
  grep -q '== settings: settings.conf line 4 is not KEY=value' "$1" || echo " no note about the bad line;"
}
rm -f /tmp/norom-ran; POSTCHECK=settings_check
run settings-lines-not-run "settings.conf with lines bash would run" "ROM not found for Super Metroid" "$W/core/P1_Player_xxxxxxxx.apsm" - - "$W/J missing rom.txt" "# made by hand
export GAME=\"P1_Player_xxxxxxxx.apsm\"
PASSWORD=\$(touch /tmp/norom-ran) ; touch /tmp/norom-ran
touch /tmp/norom-ran"
POSTCHECK=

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

# A layer archive damaged on the way (cut short by an unzip app, say) is caught by its checksum before anything is
# replaced, with Droidipelago.sh's own message (exit code 3: the launcher never starts).
if want_own layer-damaged; then
  echo; echo "######## layer-damaged. damaged layer archive"
  LA=$(ls "$S"/runtime/launcher-*.tar.gz | head -1); cp "$LA" "$W/launcher.good"
  printf 'x' | dd of="$LA" bs=1 seek=1000 conv=notrunc 2>/dev/null
  rm -f "$D/runtime/.layers/launcher"; rm -rf "$S/logs"
  env -i DISPLAY="${DISPLAY:-}" HOME=/root PATH=/usr/bin:/bin TERM=xterm \
    bash -c 'cd -P '"$APPDIR"' && timeout 120 bash ./Droidipelago.sh' > "$W/out.txt" 2>&1
  RC=$?; WHY=
  echo "launcher exit=$RC"; tail -3 "$W/out.txt"
  [ "$RC" = 3 ] || WHY="$WHY exit code $RC, expected 3;"
  grep -q "Part of Droidipelago's download is damaged" "$S/logs/start-problem.txt" 2>/dev/null || WHY="$WHY no message in logs/start-problem.txt;"
  grep -q "is damaged: its checksum" "$S/logs/runtime-updates.txt" 2>/dev/null || WHY="$WHY runtime-updates.txt does not say which file;"
  [ -f "$D/runtime/launch.sh" ] || WHY="$WHY the unpacked launcher was removed;"
  cp "$W/launcher.good" "$LA"
  record layer-damaged "damaged layer archive" "$WHY"
fi

start_dd() {  # start_dd <seconds>: start Droidipelago.sh the way DroidDeck does; sets RC
  env -i DISPLAY="${DISPLAY:-}" HOME=/root PATH=/usr/bin:/bin TERM=xterm \
    bash -c 'cd -P '"$APPDIR"' && timeout '"$1"' bash ./Droidipelago.sh' > "$W/out.txt" 2>&1
  RC=$?; echo "launcher exit=$RC"; tail -3 "$W/out.txt"
}

# The emulators' control ports stay on this device (build/loopback.c, preloaded by the launchers): the runtime's
# RetroArch (no game, null drivers, command port UDP 55355), started the way its launcher starts it, and snes9x-nwa's
# bind (below), must answer on 127.0.0.1 and not on this system's other address, and the launcher's own port_where
# must say "this device only".
if want_own emulator-ports-loopback; then
  echo; echo "######## emulator-ports-loopback. RetroArch's and snes9x-nwa's control ports on this device only"
  WHY=; RT=$D/runtime; LOOP=$RT/preload/droidipelago-loopback.so
  eval "$(sed -n '/^port_where() {/,/^}/p' "$RT/launch.sh")"
  type port_where >/dev/null 2>&1 || WHY="$WHY no port_where in launch.sh;"
  grep -q '"${RA_ENV\[@\]}" "$RA/usr/bin/retroarch"' "$RT/launch-retroarch.sh" || WHY="$WHY launch-retroarch.sh does not start RetroArch with RA_ENV;"
  grep -q 'LD_PRELOAD="$S9X_PRELOAD" DROIDIPELAGO_LOOPBACK_PORTS=' "$RT/launch-snes9x.sh" || WHY="$WHY launch-snes9x.sh does not preload it;"
  # probe <udp|tcp> <port>: "127.0.0.1 yes|no" and "<other address> yes|no|none-here"
  probe() {
    "$PY" - "$1" "$2" <<'EOF'
import socket, sys
kind, port = sys.argv[1], int(sys.argv[2])
try:
    o = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); o.connect(("10.255.255.255", 1)); other = o.getsockname()[0]
except OSError:
    other = ""
for host in ("127.0.0.1", other):
    if host != "127.0.0.1" and (not host or host.startswith("127.")):
        print("other none-here"); continue
    try:
        if kind == "udp":
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(2)
            s.sendto(b"VERSION", (host, port)); s.recvfrom(100)
        else:
            socket.create_connection((host, port), timeout=2).close()
        print(host, "yes")
    except OSError:
        print(host, "no")
EOF
  }
  # judge <name> <probe output> <port_where output>
  judge() {
    echo "$2" | sed 's/^/  /'; echo "  launcher: $3"
    echo "$2" | head -1 | grep -q ' yes$' || WHY="$WHY $1 does not answer on 127.0.0.1;"
    echo "$2" | sed -n 2p | grep -q ' yes$' && WHY="$WHY $1 answers on $(echo "$2" | sed -n 2p | cut -d' ' -f1);"
    case "$3" in *"this device only"*) ;; *) WHY="$WHY the launcher's check for $1 says: $3;" ;; esac
  }
  if [ ! -f "$LOOP" ]; then
    WHY="$WHY no preload/droidipelago-loopback.so in the runtime;"
  else
    RAD=$RT/retroarch
    printf 'network_cmd_enable = "true"\nnetwork_cmd_port = "55355"\nvideo_driver = "null"\naudio_driver = "null"\ninput_driver = "null"\nmenu_driver = "null"\n' > "$W/ra.cfg"
    env -i HOME=/root PATH=/usr/bin:/bin LD_LIBRARY_PATH="$RAD/usr/lib" DROIDIPELAGO_LOOPBACK_PORTS=55355 LD_PRELOAD="$LOOP" \
      timeout 20 "$RAD/usr/bin/retroarch" --menu -c "$W/ra.cfg" > "$W/ra.log" 2>&1 &
    P1=$!
    for _ in $(seq 30); do grep -q ':D83B ' /proc/net/udp && break; sleep 0.5; done
    judge RetroArch "$(probe udp 55355)" "$(port_where udp 55355 RetroArch)"
    kill "$P1" 2>/dev/null; wait "$P1" 2>/dev/null

    # snes9x-nwa itself does not reach its server in this test system, so its bind is made the way its
    # emu-nwaccess/generic_poll_server.c makes it (an IPv6 socket that takes IPv4 too, bound to [::] on 48879),
    # by the runtime's Python with the same preload and ports as launch-snes9x.sh gives Snes9x.
    env -i HOME=/root PATH=/usr/bin:/bin LD_PRELOAD="$LOOP" DROIDIPELAGO_LOOPBACK_PORTS=48879-48888 "$PY" -c '
import socket, time
s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
s.bind(("::", 48879)); s.listen(5)
time.sleep(15)' > "$W/nwa.log" 2>&1 &
    P2=$!
    for _ in $(seq 20); do grep -qE ':BEEF [0-9A-F]+:[0-9A-F]+ 0A ' /proc/net/tcp6 && break; sleep 0.5; done
    judge snes9x-nwa "$(probe tcp 48879)" "$(port_where tcp 48879 snes9x-nwa)"
    kill "$P2" 2>/dev/null; wait "$P2" 2>/dev/null
  fi
  record emulator-ports-loopback "RetroArch's and snes9x-nwa's control ports on this device only" "$WHY"
fi

# An update that changes one layer (here the launcher, with one file added): only that layer is unpacked, the
# archive it replaces is removed, and the others are left as they are.
if want_own update-one-layer; then
  echo; echo "######## update-one-layer. an update that changes one layer"
  rm -rf "$S"/patches/* "$S/logs"; WHY=
  read -r _ OLDID OLDF _ < <(grep '^launcher ' "$S/runtime/layers.txt")
  NEW=$("$PY" - "$S/runtime/$OLDF" "$S/runtime" <<'EOF'
import hashlib, io, os, sys, tarfile
src, outdir = sys.argv[1], sys.argv[2]
buf = io.BytesIO()
with tarfile.open(src) as a, tarfile.open(fileobj=buf, mode="w:gz") as b:
    for m in a.getmembers():
        b.addfile(m, a.extractfile(m) if m.isfile() else None)
    data = b"added by test-norom.sh\n"
    ti = tarfile.TarInfo("update-marker.txt"); ti.size = len(data); ti.mode = 0o644
    b.addfile(ti, io.BytesIO(data))
raw = buf.getvalue()
lid = hashlib.sha256(raw).hexdigest()[:16]
open(os.path.join(outdir, "launcher-%s.tar.gz" % lid), "wb").write(raw)
print(lid, len(raw))
EOF
)
  NEWID=${NEW% *}; NEWSIZE=${NEW#* }
  sed -i "s|^launcher .*|launcher $NEWID launcher-$NEWID.tar.gz $NEWSIZE|" "$S/runtime/layers.txt"
  start_dd 120
  [ "$RC" = 2 ] || WHY="$WHY exit code $RC, expected 2 (nothing added);"
  U=$S/logs/runtime-updates.txt
  grep -q "unpacked launcher $NEWID" "$U" 2>/dev/null || WHY="$WHY the changed layer was not unpacked;"
  [ "$(grep -c 'unpacked ' "$U" 2>/dev/null)" = 1 ] || WHY="$WHY other layers were unpacked too: $(grep 'unpacked ' "$U" 2>/dev/null | grep -v launcher | cut -d' ' -f1-3 | tr '\n' ' ');"
  [ -f "$D/runtime/update-marker.txt" ] || WHY="$WHY the new layer's file is not in the runtime;"
  [ "$(cat "$D/runtime/.layers/launcher" 2>/dev/null)" = "$NEWID" ] || WHY="$WHY .layers/launcher not updated;"
  [ -f "$S/runtime/$OLDF" ] && WHY="$WHY the replaced archive $OLDF is still there;"
  [ -f "$D/runtime/launch.sh" ] || WHY="$WHY launch.sh is gone;"
  record update-one-layer "an update that changes one layer" "$WHY"
fi

# A small update zip unzipped over the wrong version: a layer it needs is not there. Nothing is replaced, and the
# message says which version the update was for.
if want_own update-wrong-base; then
  echo; echo "######## update-wrong-base. an update over the wrong version"
  rm -rf "$S"/patches/* "$S/logs"; WHY=
  cp "$S/runtime/layers.txt" "$W/layers.good"
  read -r _ PYID _ < <(grep '^python ' "$S/runtime/layers.txt")
  sed -i "s|^python .*|python 0000000000000000 python-0000000000000000.tar.gz 1000|" "$S/runtime/layers.txt"
  echo v0.0-test > "$S/runtime/update-base.txt"
  start_dd 120
  [ "$RC" = 3 ] || WHY="$WHY exit code $RC, expected 3;"
  M=$S/logs/start-problem.txt
  grep -q "part of the update is missing (python)" "$M" 2>/dev/null || WHY="$WHY the message does not name the missing layer;"
  grep -q "only works on top of Droidipelago v0.0-test" "$M" 2>/dev/null || WHY="$WHY the message does not name the version it was for;"
  [ "$(cat "$D/runtime/.layers/python" 2>/dev/null)" = "$PYID" ] || WHY="$WHY the unpacked python layer was touched;"
  [ -x "$PY" ] || WHY="$WHY the runtime's Python is gone;"
  cp "$W/layers.good" "$S/runtime/layers.txt"; rm -f "$S/runtime/update-base.txt"
  record update-wrong-base "an update over the wrong version" "$WHY"
fi

# The happy path: APQuest (a game inside Archipelago, no game data needed) joins a solo multiworld hosted here.
# Passes when the launcher's text client and the game's own client have both joined the room, the companion page
# answers, and the game ends without any message once it is closed.
if want_own apquest-happy-path; then
  echo; echo "######## apquest-happy-path. APQuest joins a room hosted here"
  rm -rf "$S"/patches/* "$S/logs" "$S/settings.conf"; WHY=
  AQ=$W/aq; mkdir -p "$AQ/players" "$AQ/out"
  printf 'name: Tester\ngame: APQuest\nAPQuest: {}\n' > "$AQ/players/p.yaml"
  ( cd "$D/runtime/archipelago" && SKIP_REQUIREMENTS_UPDATE=1 "$PY" Generate.py --player_files_path "$AQ/players" \
      --outputpath "$AQ/out" > "$AQ/generate.log" 2>&1 )
  ( cd "$AQ/out" && "$PY" -c 'import glob, zipfile; [zipfile.ZipFile(z).extractall(".") for z in glob.glob("AP_*.zip")]' )
  MW=$(ls "$AQ"/out/*.archipelago 2>/dev/null | head -1)
  if [ -z "$MW" ]; then
    tail -5 "$AQ/generate.log"; record apquest-happy-path "APQuest joins a room hosted here" " the multiworld was not generated;"
  else
    mkfifo "$AQ/srv.in"
    # The room runs on the runtime's Python, but through a link outside the runtime and with a relative script
    # path: Droidipelago.sh's start-up check would otherwise take it for a program an earlier start left running.
    ln -sf "$PY" "$AQ/python3"
    ( cd "$D/runtime/archipelago" && SKIP_REQUIREMENTS_UPDATE=1 exec "$AQ/python3" MultiServer.py --host 127.0.0.1 --port 38283 "$MW" ) < "$AQ/srv.in" > "$AQ/server.log" 2>&1 &
    SRV=$!; exec 7> "$AQ/srv.in"
    printf 'SLOT=Tester\nSERVER=127.0.0.1:38283\nGAME=apquest\n' > "$S/patches/APQuest.txt"
    # Close the game once both clients have joined and it has run 35 s (a crash in its first 30 s is retried).
    (
      g=; for i in $(seq 240); do
        [ -z "$g" ] && for q in /proc/[0-9]*; do tr '\0' ' ' 2>/dev/null < "$q/cmdline" | grep -q launch_ap_quest_client && { g=${q#/proc/}; G0=$SECONDS; break; }; done
        [ -n "$g" ] && [ $((SECONDS - G0)) -ge 35 ] && [ "$(grep -c 'has joined' "$AQ/server.log")" -ge 2 ] && break
        sleep 1
      done
      L=$(ls -d "$D"/APQuest/logs 2>/dev/null)
      U=$(cut -d' ' -f1 "$L/panel.url" 2>/dev/null)
      if [ -n "$U" ] && "$PY" -c 'import sys, urllib.request; d = urllib.request.urlopen(sys.argv[1].rstrip("/") + "/api/log?from=0", timeout=10).read(); sys.exit(0 if d else 1)' "$U"; then
        echo panel-ok > "$AQ/panel"; fi
      echo "closing APQuest (pid ${g:-none})"; [ -n "$g" ] && kill "$g"
    ) &
    CLOSER=$!
    start_dd 300
    wait "$CLOSER" 2>/dev/null
    LOG=$D/APQuest/logs/launcher.log
    grep 'has joined' "$AQ/server.log" | cut -c1-160
    [ "$RC" = 0 ] || WHY="$WHY exit code $RC, expected 0;"
    grep -q 'Tester.*playing APQuest has joined' "$AQ/server.log" || WHY="$WHY no client joined the room as Tester;"
    [ "$(grep -c 'has joined' "$AQ/server.log")" -ge 2 ] || WHY="$WHY the game's own client did not join beside the text client;"
    grep -q '^Connected' "$D/APQuest/logs/client.log" 2>/dev/null || WHY="$WHY client.log does not say Connected;"
    [ -f "$AQ/panel" ] || WHY="$WHY the companion page did not answer;"
    grep -q '^!! ' "$LOG" 2>/dev/null && WHY="$WHY launcher.log has a problem line: $(grep -m1 '^!! ' "$LOG" | cut -c1-120);"
    ls "$S"/logs/APQuest/launcher.log >/dev/null 2>&1 || WHY="$WHY logs not copied to the player's folder;"
    exec 7>&-; kill "$SRV" 2>/dev/null; wait "$SRV" 2>/dev/null
    rm -f "$S/patches/APQuest.txt"
    record apquest-happy-path "APQuest joins a room hosted here" "$WHY"
  fi
fi

echo; echo "======== no-ROM cases: $PASS passed, $FAIL failed$RESULTS"
exit "$FAIL"
