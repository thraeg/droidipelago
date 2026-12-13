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
# moves the folder somewhere else. layer-damaged, update-one-layer and update-wrong-base change the layer archives,
# update-regrouped-layers the unpacked runtime's records; bizhawk-homemade-roms runs BizHawk on ROMs made here;
# the part- cases download Meritous from a made-up release page on 127.0.0.1, and minimal-download starts from nothing without
# the optional parts;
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
CASES=$(sed -n -e 's/^run \([^ ]*\) .*/\1/p' -e 's/^if want_own \([^; ]*\)[; ].*/\1/p' "${BASH_SOURCE[0]}")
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

# A made-up community world whose ROM setting lists no checksum, two patch files for it (one with the base ROM's
# checksum in archipelago.json, as a procedure patch has it, one without), a zip of two made-up DS ROMs with
# the game code the world's usual file name gives, and a zip of one made-up DS ROM of another game.
mknochecksum() {  # mknochecksum <folder>
  "$PY" - "$1" <<'PYEOF'
import json, os, sys, zipfile
d = sys.argv[1]
init = """import settings
from worlds.AutoWorld import World


class NoChecksumSettings(settings.Group):
    class RomFile(settings.UserFilePath):
        \"\"\"A made-up game whose ROM setting lists no checksum.\"\"\"
        description = "No Checksum Test ROM"
        copy_to = "NOCHECKSUM_NCSE01_00.nds"
    rom_file: RomFile = RomFile(RomFile.copy_to)


class NoChecksumWorld(World):
    \"\"\"A made-up world for Droidipelago's no-ROM tests.\"\"\"
    game = "No Checksum Test"
    settings_key = "nochecksum_options"
    settings: NoChecksumSettings
    item_name_to_id = {}
    location_name_to_id = {}
"""
with zipfile.ZipFile(os.path.join(d, "nochecksum.apworld"), "w") as z:
    z.writestr("nochecksum/archipelago.json", json.dumps({"game": "No Checksum Test", "compatible_version": 7, "version": 7}))
    z.writestr("nochecksum/__init__.py", init)
for name, extra in (("P1_Player_xxxxxxxx.apncs", {}), ("P2_Player_xxxxxxxx.apncs", {"base_checksum": "0" * 32})):
    with zipfile.ZipFile(os.path.join(d, name), "w") as z:
        z.writestr("archipelago.json", json.dumps(dict({"game": "No Checksum Test", "player_name": "Player", "player": 1,
            "server": "archipelago.gg:12345", "compatible_version": 5, "version": 6, "result_file_ending": ".nds"}, **extra)))
def ds_rom(code, filler):
    """A made-up DS ROM: title, game code, maker code and the header's CRC (as rom_match.crc16), then filler."""
    head = bytearray(0x200)
    head[0:10] = b"NOCHECKSUM"
    head[0x0C:0x10] = code.encode()
    head[0x10:0x12] = b"01"
    crc = 0xFFFF
    for b in head[:0x15E]:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    head[0x15E:0x160] = crc.to_bytes(2, "little")
    return bytes(head) + filler
with zipfile.ZipFile(os.path.join(d, "roms.zip"), "w") as z:
    z.writestr("one.nds", ds_rom("NCSE", b"made-up"))
    z.writestr("two.nds", ds_rom("NCSE", b"made-up too"))
with zipfile.ZipFile(os.path.join(d, "wrong.zip"), "w") as z:
    z.writestr("other.nds", ds_rom("ABCE", b"another game"))
PYEOF
}

PASS=0; FAIL=0; RESULTS=
TESTENV=(); PICNAME=; POSTCHECK=; RECIPE=      # extra environment, the picture to expect, an extra check (the startcheck cases)
run() {  # run <name> <description> <expected text> [patch|-] [rom|-] [apworld|-] [game file|-] [settings.conf line]
  local L=$1 DESC=$2 EXPECT=$3 P=${4:--} R=${5:--} A=${6:--} G=${7:--} CONF=${8:-}
  want "$L" || return
  rm -rf "$S"/patches/* "$S"/patches/.arrived "$S"/roms/* "$S"/apworlds/* "$S"/logs "$S"/settings.conf "$S"/recipes/*.yaml 2>/dev/null
  find "$D" -mindepth 1 -maxdepth 1 ! -name runtime -exec rm -rf {} + 2>/dev/null
  rm -f "$D"/runtime/archipelago/custom_worlds/*.apworld 2>/dev/null
  [ "$P" != - ] && { cp "$P" "$S/patches/"; touch -d '-1 minute' "$S/patches/$(basename "$P")"; }
  [ "$R" != - ] && cp "$R" "$S/roms/"
  [ "$A" != - ] && cp "$A" "$S/apworlds/"
  [ "$G" != - ] && { cp "$G" "$S/patches/"; touch "$S/patches/$(basename "$G")"; }
  [ -n "$CONF" ] && echo "$CONF" > "$S/settings.conf"
  [ -n "$RECIPE" ] && cp "$RECIPE" "$S/recipes/"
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
# Mario & Luigi: Dream Team has no patch file: a game file names it (GAME=dreamteam) and its mod, made on a computer by
# Pi'illomizer, is copied into mods/3ds. Here the mod is two made-up files in Pi'illomizer's RomFS/ExeFS layout, and the
# stand-in .apworld registers only a client of the real one's name.
mkdir -p "$W/dt/mod/00040000000D5A00/RomFS/FMap" "$W/dt/mod/00040000000D5A00/ExeFS"
echo "made for this room" > "$W/dt/mod/00040000000D5A00/RomFS/FMap/FMapDat.dat"; echo "code" > "$W/dt/mod/00040000000D5A00/ExeFS/code.bin"
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\nGAME=dreamteam\n' > "$W/dt/Dream Team.txt"
printf 'SLOT=Player\nSERVER=archipelago.gg:23456\nGAME=dreamteam\n' > "$W/dt/Dream Team 2.txt"
"$PY" - "$W/dt/mldt.apworld" <<'EOF2'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1], "w") as z:
    z.writestr("mldt/archipelago.json", '{"game": "Mario and Luigi Dream Team", "compatible_version": 7, "version": 7}')
    z.writestr("mldt/__init__.py", """
import time
from worlds.AutoWorld import World
from worlds.LauncherComponents import Component, Type, components
class StandIn(World):
    game = "Mario and Luigi Dream Team"
    item_name_to_id = {}
    location_name_to_id = {}
def client(*args):
    time.sleep(600)
components.append(Component("Mario & Luigi Dream Team Client", func=client, component_type=Type.CLIENT))
""")
EOF2
DTG="$W/dt/Dream Team.txt"; DTA=$W/dt/mldt.apworld
rm -rf "$S/mods/3ds"/0004*
run dt-no-mod "Dream Team game file, no mod in mods/3ds" "The randomized game for Mario & Luigi: Dream Team was not found" - - "$DTA" "$DTG"
cp -r "$W/dt/mod/00040000000D5A00" "$S/mods/3ds/"
run dt-no-client "Dream Team game file and mod, no .apworld" "Put mldt.apworld, from Pi'illomizer's download" - - - "$DTG"
dt_check() {
  local why=
  [ "$(cat "$AZ/load/mods/00040000000D5A00/romfs/FMap/FMapDat.dat" 2>/dev/null)" = "made for this room" ] || why="$why the mod is not in Azahar's load/mods, with romfs in lower case;"
  [ -f "$AZ/load/mods/00040000000D5A00/exefs/code.bin" ] || why="$why no exefs/code.bin in Azahar's load/mods;"
  [ -f "$S/mods/3ds/00040000000D5A00/RomFS/FMap/FMapDat.dat" ] || why="$why the player's folder in mods/3ds was changed;"
  grep -q "client=component emulator=azahar" "$1" || why="$why the game was not sent to Azahar;"
  grep -q "RPC server on, mod new" "$1" || why="$why the switch or the new mod was not seen;"
  grep -q "msgbox: " "$1" || why="$why no start screen;"
  echo "$why"
}
mkdir -p "$AZ/config" "$AZ/nand"; printf '[Debugging]\nenable_rpc_server = true\n' > "$AZ/config/config.ini"
WANTRC=0; POSTCHECK=dt_check
run dt-ready "Dream Team ready: the mod from mods/3ds installed, the start screen for Azahar" "game file Dream Team.txt: slot=Player game=dreamteam mod=00040000000D5A00" - - "$DTA" "$DTG"
POSTCHECK=
run dt-same-mod-new-room "Dream Team, the same mod with another room: the player is asked to check" "azahar other room: Player archipelago.gg:12345" - - "$DTA" "$W/dt/Dream Team 2.txt"
WANTRC=; rm -rf "$AZ" "$S/mods/3ds"/0004*
run patch-too-new "patch file from a newer Archipelago" "made by a newer Archipelago than this Droidipelago can read" "$W/newer/P1_Player_xxxxxxxx.apsm"
run apworld-too-new "apworld that needs a newer Archipelago" "tmc.apworld (for 'The Minish Cap') needs Archipelago 9.9.9 or newer" "$W/community/P1_Player_xxxxxxxx.aptmc" - "$W/newworld/tmc.apworld"
# A world that lists no checksum: the patch file's base_checksum is used, and without one the ROM is the only
# file with the right ending and a right header; two of them cannot be told apart, and another game is turned down.
mkdir "$W/nochecksum"; mknochecksum "$W/nochecksum"
run no-checksum-two-roms "no checksum anywhere, two .nds files" "gives no checksum to tell which one is its ROM" "$W/nochecksum/P1_Player_xxxxxxxx.apncs" "$W/nochecksum/roms.zip" "$W/nochecksum/nochecksum.apworld"
run no-checksum-wrong-game "no checksum anywhere, a DS ROM of another game" "it is another DS game (game code ABCE" "$W/nochecksum/P1_Player_xxxxxxxx.apncs" "$W/nochecksum/wrong.zip" "$W/nochecksum/nochecksum.apworld"
run checksum-only-in-patch "checksum only in the patch file, wrong ROM" "Its md5 checksum is 00000000000000000000000000000000" "$W/nochecksum/P2_Player_xxxxxxxx.apncs" "$W/nochecksum/roms.zip" "$W/nochecksum/nochecksum.apworld"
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
# A game that is not in the download, from a recipe of the player's (docs/RECIPES.md): a made-up Linux game, in an archive
# the player puts in roms. The same one starts and joins a room at the end of this file (recipe-game-starts).
mkdir -p "$W/mygame/good" "$W/mygame/typo"
cat > "$W/mygame/good/mygame.yaml" <<'EOF'
recipe: 1
name: My Made-up Game
kind: linux-download
needs:
  file: mygame.zip
  message: My Made-up Game needs {wanted} in Droidipelago/roms.
program: mygame.sh
files:
  - write_json: "{own}/room.json"
    set: {host: "{host}", port: "{port}", slot: "{slot}", password: "{password}"}
start:
  arguments: ["{own}/room.json", "{slot}"]
  environment:
    MYGAME_DIR: "{copy}"
EOF
sed 's/^program:/progam:/' "$W/mygame/good/mygame.yaml" > "$W/mygame/typo/mygame.yaml"
"$PY" - "$W/mygame/mygame.zip" <<'EOF'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1], "w") as z:
    z.writestr("mygame-1.0/mygame.sh", '#!/bin/bash\n{ echo "folder=$MYGAME_DIR"; echo "slot=$2"; cat "$1"; } > /tmp/norom/mygame/ran\nsleep $(cat /tmp/norom/mygame/seconds 2>/dev/null || echo 10)\n')
EOF
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\nGAME=My Game\n' > "$W/Q my game.txt"
printf 'SLOT=Player\nSERVER=archipelago.gg:12345\nGAME=My Game\nCHECK=1\n' > "$W/Q my game check.txt"
RECIPE=$W/mygame/typo/mygame.yaml
run recipe-typo "a recipe with a misspelt field" "Did you mean \"program\"" - - - "$W/Q my game.txt"
RECIPE=$W/mygame/good/mygame.yaml
run recipe-needs-file "a recipe whose file is not in roms" "My Made-up Game needs mygame.zip" - - - "$W/Q my game.txt"
PICNAME=question.png
run recipe-not-allowed "a recipe the player does not allow" "was not allowed" - "$W/mygame/mygame.zip" - "$W/Q my game.txt"
PICNAME=; WANTRC=0; TESTENV=(AP_SELFTEST_ANSWER=yes)
recipe_report() {
  local r; r=$(ls "$S"/logs/*/recipe-check.txt 2>/dev/null | head -1)
  [ -f "$r" ] || { echo " no recipe-check.txt in the player's folder;"; return; }
  grep -q 'archipelago\.gg\|Player' "$r" && echo " recipe-check.txt has the room or the slot in it;"
  [ ! -e "$W/mygame/ran" ] || echo " the game was started;"
}
POSTCHECK=recipe_report
run recipe-check "CHECK=1: made ready, reported, not started" "the recipe is fine, and everything it needs is here" - "$W/mygame/mygame.zip" - "$W/Q my game check.txt"
POSTCHECK=; WANTRC=; TESTENV=(); RECIPE=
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

# From the seven layers of v0.5 and v0.6 to today's: the folders are the same, in other layers (helpers became sni,
# poptracker, snes9x and soeclient; runtime/lib left bizhawk; archipelago left python). Clearing away the old layers
# must not take a folder the new ones have just put there. The runtime is real, its layer records are made to look
# like the old ones.
if want_own update-regrouped-layers; then
  echo; echo "######## update-regrouped-layers. from the layers of v0.6 to today's"
  rm -rf "$S"/patches/* "$S/logs"; WHY=; LR=$D/runtime/.layers; rm -rf "$LR"; mkdir -p "$LR"
  old_layer() { local n=$1; shift; echo 1111111111111111 > "$LR/$n"; printf '%s\n' "$@" > "$LR/$n.roots"; }
  old_layer python runtime/python archipelago
  old_layer bizhawk bizhawk runtime/mono runtime/lib
  old_layer retroarch retroarch
  old_layer helpers snes9x poptracker sni soeclient
  old_layer pcgames meritous apdoom v6ap aquaria pcgames
  old_layer community community
  ( cd "$D/runtime" && ls -A | grep -vxE 'runtime|archipelago|bizhawk|retroarch|snes9x|poptracker|sni|soeclient|meritous|apdoom|v6ap|aquaria|pcgames|community|\.layers' ) > "$LR/launcher.roots"
  echo 1111111111111111 > "$LR/launcher"
  echo old > "$D/runtime/gone-since-v0.6.txt"; echo gone-since-v0.6.txt >> "$LR/launcher.roots"
  start_dd 400
  [ "$RC" = 2 ] || WHY="$WHY exit code $RC, expected 2 (nothing added);"
  while read -r name id _; do
    case "$name" in ""|\#*) continue ;; esac
    [ "$(cat "$LR/$name" 2>/dev/null)" = "$id" ] || WHY="$WHY $name is not recorded as unpacked;"
    for r in $(cat "$LR/$name.roots" 2>/dev/null); do [ -e "$D/runtime/$r" ] || WHY="$WHY $r is gone;"; done
  done < "$S/runtime/layers.txt"
  [ -e "$LR/helpers" ] || [ -e "$LR/helpers.roots" ] && WHY="$WHY the old helpers layer is still recorded;"
  [ -e "$D/runtime/gone-since-v0.6.txt" ] && WHY="$WHY an old file was not removed;"
  for f in sni/sni-arm64 runtime/lib/libstdbuf.so runtime/mono/bin/mono archipelago/CommonClient.py poptracker/poptracker; do
    [ -e "$D/runtime/$f" ] || WHY="$WHY no $f;"
  done
  record update-regrouped-layers "from the layers of v0.6 to today's" "$WHY"
fi

# BizHawk starts games of each system that is played in it without the cores the download leaves out
# (build/05-runtime.sh). The ROMs are made here: a few bytes of program each, no game.
if want_own bizhawk-homemade-roms; then
  echo; echo "######## bizhawk-homemade-roms. BizHawk runs home-made ROMs of each system"
  WHY=; BT=$W/bizhawk; mkdir -p "$BT"; RT=$D/runtime; BV=$(cat "$RT/bizhawk/.version" 2>/dev/null)
  "$PY" - "$BT" <<'EOF'
import struct, sys
d = sys.argv[1] + "/t."
def save(ext, data):
    open(d + ext, "wb").write(bytes(data))
# NES: SEI; loop: INC $10; JMP loop
prg = bytearray(b"\xea" * 16384); prg[0:6] = b"\x78\xe6\x10\x4c\x01\x80"; prg[0x3ffa:] = struct.pack("<3H", 0x8000, 0x8000, 0x8000)
save("nes", b"NES\x1a\x01\x01\0\0" + bytes(8) + bytes(prg) + bytes(8192))
# Game Boy and Color: 0x100 jumps to 0x150, which loops (the logo is left blank)
for ext, colour in (("gb", 0), ("gbc", 0x80)):
    g = bytearray(32768); g[0x100:0x104] = b"\x00\xc3\x50\x01"; g[0x150:0x153] = b"\x3c\x18\xfd"; g[0x143] = colour
    x = 0
    for b in g[0x134:0x14d]:
        x = (x - b - 1) & 255
    g[0x14d] = x; save(ext, g)
# Game Boy Advance: a branch over the header, then a loop
a = bytearray(0x10000); a[0:4] = struct.pack("<I", 0xea00002e); a[0xb2] = 0x96; a[0xc0:0xc8] = struct.pack("<2I", 0xe2800001, 0xeafffffd)
save("gba", a)
# Atari 2600: one 262-line frame, over and over (the core turns a ROM down that makes no picture)
c = bytes.fromhex("78d8a2ff9a"); frame = 0xf000 + len(c)
c += bytes.fromhex("a9028500850285028502a9008500a2008502cad0fb850285028502") + b"\x4c" + struct.pack("<H", frame)
b = bytearray(b"\xea" * 4096); b[:len(c)] = c; b[0xffa:] = struct.pack("<3H", 0xf000, 0xf000, 0xf000)
save("a26", b)
EOF
  cat > "$BT/t.lua" <<EOF
for n = 1, 300 do emu.frameadvance() end
local f = io.open("$BT/result", "w"); f:write(emu.getsystemid() .. " " .. emu.framecount()); f:close()
client.exit()
EOF
  # (ALSOFT_DRIVERS=null: without a sound device, as here, BizHawk stops at a message about it.)
  for e in nes gb gbc gba a26; do
    rm -f "$BT/result"
    # (With another version, or none, in LastWrittenFrom, BizHawk asks a question first and waits.)
    echo '{"LastWrittenFrom":"'"$BV"'","LastWrittenFromDetailed":"Version '"$BV"'","SkipSuperuserPrivsCheck":true,"PreferredCores":{"A26":"Atari2600Hawk"}}' > "$BT/config.json"
    ( cd "$RT/bizhawk" && env -i DISPLAY="${DISPLAY:-}" HOME=/root PATH=/usr/bin:/bin LIBGL_ALWAYS_SOFTWARE=1 MONO_CRASH_NOFILE=1 ALSOFT_DRIVERS=null \
        LD_LIBRARY_PATH="$RT/bizhawk/dll:$RT/bizhawk:$RT/runtime/lib" MONO_CFG_DIR="$RT/runtime/mono/etc" MONO_GAC_PREFIX="$RT/runtime/mono" \
        timeout 90 "$RT/runtime/mono/bin/mono" EmuHawk.exe --config="$BT/config.json" --lua="$BT/t.lua" "$BT/t.$e" > "$BT/$e.log" 2>&1 )
    R=$(cat "$BT/result" 2>/dev/null); echo "  .$e: ${R:-no result: $(grep -iE 'exception|error|not found' "$BT/$e.log" | head -1 | cut -c1-200)}"
    case "$R" in *" "[1-9]*) ;; *) WHY="$WHY .$e did not run;" ;; esac
  done
  if [ -n "$WHY" ] && [ "${REQUIRE_DISPLAY:-0}" != 1 ]; then echo "  (no display here: not counted)"; WHY=; fi
  record bizhawk-homemade-roms "BizHawk runs home-made ROMs of each system" "$WHY"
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

# ---- optional parts (build/layers.py OPTIONAL): an emulator or PC game that is not in this folder is downloaded when a
# game needs it (fetch_part.py), here from a made-up release page: a server on 127.0.0.1 with the archives of
# Meritous in a Droidipelago.zip. /cut.zip stops in the middle once, /slow.zip takes its time, /bad.zip is damaged.
parts_server() {
  mkdir -p "$W/web"
  # (a copy of Python: the launcher's start-up check stops programs running out of the runtime as leftovers)
  cp "$PY" "$W/web/python3"
  PYTHONHOME=${PY%/bin/*} LD_LIBRARY_PATH=${PY%/bin/*}/lib "$W/web/python3" - "$W/web" "$PARTSTORE"/pcgames-*.tar.gz "$PARTSTORE"/meritous-*.tar.gz > "$W/web/log.txt" 2>&1 <<'EOF' &
import http.server, os, sys, time, zipfile
web, archives = sys.argv[1], sys.argv[2:]
path = os.path.join(web, "good.zip")
with zipfile.ZipFile(path, "w") as z:
    for a in archives:
        z.write(a, "Droidipelago/runtime/" + os.path.basename(a))
good = open(path, "rb").read()
bad = bytearray(good)
with zipfile.ZipFile(path) as z:
    for i in z.infolist():
        bad[i.header_offset + i.file_size // 2] ^= 255
cut = []
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def do_GET(self):
        data = bytes(bad) if self.path == "/bad.zip" else good
        first, last = self.headers["Range"].split("=")[1].split("-")
        body = data[int(first):int(last) + 1]
        self.send_response(206)
        self.send_header("Content-Range", f"bytes {first}-{last}/{len(data)}")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        print(self.path, first, last, flush=True)
        if self.path == "/cut.zip" and len(body) > 1 << 20 and not cut:
            cut.append(1)
            self.wfile.write(body[:len(body) // 2]); self.wfile.flush()
            self.connection.close(); self.close_connection = True
            return
        for k in range(0, len(body), 1 << 15):
            self.wfile.write(body[k:k + (1 << 15)])
            if self.path == "/slow.zip" and len(body) > 1 << 20:
                time.sleep(0.2)
    def log_message(self, *a):
        pass
s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)          # (any free port: another test may run on this PC)
with open(os.path.join(web, "port.new"), "w") as f:
    f.write(str(s.server_port))
os.rename(os.path.join(web, "port.new"), os.path.join(web, "port"))
s.serve_forever()
EOF
  PARTS_SRV=$!
  for _ in $(seq 50); do [ -s "$W/web/port" ] && { WEB=http://127.0.0.1:$(cat "$W/web/port"); return 0; }; sleep 0.2; done
  echo "  (the made-up release page did not start)"; return 1
}
PARTSTORE=$W/parts; PARTS_SRV=; WEB=
if want part-no-release || want part-offline || want_own part-removed || want_own part-fetched || want_own part-cancelled || want_own part-damaged; then
  # Meritous's archives leave the folder; release.txt too, if this build has one.
  mkdir -p "$PARTSTORE"; mv "$S"/runtime/meritous-*.tar.gz "$S"/runtime/pcgames-*.tar.gz "$PARTSTORE/"
  [ -f "$S/runtime/release.txt" ] && mv "$S/runtime/release.txt" "$PARTSTORE/release.txt"
  parts_server
fi
# put_away: the state the cases below start from, Meritous neither in the folder nor unpacked
put_away() {
  rm -f "$S"/runtime/meritous-*.tar.gz* "$S"/runtime/pcgames-*.tar.gz*
  rm -rf "$D"/runtime/meritous "$D"/runtime/pcgames "$D"/runtime/.layers/{meritous,pcgames}{,.roots}
}
has_meritous() { [ -x "$D/runtime/meritous/meritous" ] && [ -d "$D/runtime/pcgames/lib" ] && [ -f "$D/runtime/.layers/meritous" ] && [ -f "$D/runtime/.layers/pcgames" ]; }
printf 'SLOT=Player\nSERVER=127.0.0.1:9\nGAME=meritous\n' > "$W/E meritous here.txt"

# The player removed a part in the companion app: its archive is gone, so the unpacked copy goes too, and only it.
if want_own part-removed; then
  echo; echo "######## part-removed. a removed part's unpacked copy goes at the next start"
  rm -rf "$S"/patches/* "$S/logs"; WHY=
  has_meritous || WHY="$WHY Meritous was not there to begin with;"
  start_dd 120
  [ "$RC" = 2 ] || WHY="$WHY exit code $RC, expected 2 (nothing added);"
  for p in meritous pcgames .layers/meritous .layers/pcgames .layers/meritous.roots; do [ -e "$D/runtime/$p" ] && WHY="$WHY $p is still there;"; done
  for p in apdoom/crispy-doom bizhawk/EmuHawk.exe snes9x retroarch; do [ -e "$D/runtime/$p" ] || WHY="$WHY $p is gone too;"; done
  grep -q 'removed the meritous part' "$S/logs/runtime-updates.txt" 2>/dev/null || WHY="$WHY runtime-updates.txt does not say so;"
  record part-removed "a removed part's unpacked copy goes at the next start" "$WHY"
fi

parts_log() { grep -q '== parts: ' "$1" || echo " launcher.log has nothing about the parts;"; }
POSTCHECK=parts_log
if want part-no-release; then put_away; fi
run part-no-release "missing part, and a build that is not on the releases page" "This copy of Droidipelago is a test build" - - - "$W/E meritous here.txt"
if want part-offline; then put_away; fi
TESTENV=(AP_PARTS_URL=http://127.0.0.1:9/Droidipelago.zip)
run part-offline "missing part, no internet" "the handheld is not online" - - - "$W/E meritous here.txt"
TESTENV=(); POSTCHECK=

# The whole way: Meritous is started, its two archives are fetched (the connection stops once half way and the download
# carries on), unpacked and recorded, and the game starts. No room answers; the game is stopped after a while.
if want_own part-fetched; then
  echo; echo "######## part-fetched. a missing part is downloaded and the game starts"
  put_away; rm -rf "$S"/patches/* "$S/logs"; WHY=; : > "$W/web/log.txt"
  cp "$W/E meritous here.txt" "$S/patches/"
  ( for _ in $(seq 100); do
      for q in /proc/[0-9]*; do [ "$(readlink "$q/exe" 2>/dev/null)" = "$D/runtime/meritous/meritous" ] && { echo yes > "$W/meritous-ran"; sleep 3; kill "${q#/proc/}"; exit; }; done
      sleep 1
    done ) & WATCH=$!
  env -i DISPLAY="${DISPLAY:-}" HOME=/root PATH=/usr/bin:/bin TERM=xterm AP_SELFTEST=300 AP_PARTS_URL=$WEB/cut.zip \
    bash -c 'cd -P '"$APPDIR"' && timeout 110 bash ./Droidipelago.sh' > "$W/out.txt" 2>&1
  RC=$?; kill "$WATCH" 2>/dev/null
  LOG=$(ls -t "$D"/*/logs/launcher.log 2>/dev/null | head -1)
  echo "launcher exit=$RC"; grep 'parts' "$LOG" | cut -c1-200; sed 's/^/  asked for: /' "$W/web/log.txt"
  has_meritous || WHY="$WHY the parts are not in the runtime;"
  ls "$S"/runtime/*.part >/dev/null 2>&1 && WHY="$WHY a .part file was left;"
  for n in pcgames meritous; do
    read -r _ _ f _ _ sha < <(grep "^$n " "$S/runtime/layers.txt")
    [ "$(sha256sum "$S/runtime/$f" 2>/dev/null | cut -d' ' -f1)" = "$sha" ] || WHY="$WHY $f is not in the folder, or not whole;"
  done
  grep -q 'the connection ended early' "$LOG" || WHY="$WHY the connection was not cut;"
  [ -f "$W/meritous-ran" ] || WHY="$WHY Meritous did not start;"
  PNG=$(dirname "$LOG")/parts.png; [ -f "$PNG" ] && [ -n "$PICS" ] && cp "$PNG" "$PICS/part-fetched.png"
  [ -f "$PNG" ] || WHY="$WHY no screen picture;"
  # The next start finds them in place and unpacks nothing.
  rm -rf "$S"/patches/* "$S/logs"; start_dd 120
  has_meritous || WHY="$WHY the parts are gone after another start;"
  grep -q 'unpacked ' "$S/logs/runtime-updates.txt" 2>/dev/null && WHY="$WHY something was unpacked again at the next start;"
  record part-fetched "a missing part is downloaded and the game starts" "$WHY"
fi

fetch_meritous() { env -i DISPLAY="${DISPLAY:-}" HOME=/root PATH=/usr/bin:/bin AP_SELFTEST=300 AP_PARTS_URL="$1" "$PY" "$D/runtime/fetch_part.py" "$D/runtime" "$S/runtime" pcgames meritous; }
# Escape on the download's screen stops it; what was downloaded stays, and the next try carries on from there.
if want_own part-cancelled; then
  echo; echo "######## part-cancelled. the player cancels a download; the next one carries on"
  put_away; WHY=
  if [ "${REQUIRE_DISPLAY:-0}" != 1 ]; then echo "  (no display here: not tested)"; else
    fetch_meritous $WEB/slow.zip > "$W/cancel.out" 2> "$W/cancel.log" & P=$!
    sleep 7
    "$PY" - <<'EOF'
import ctypes
x = ctypes.CDLL("libX11.so.6"); V, U, I = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int
x.XOpenDisplay.restype = V; x.XDefaultRootWindow.restype = U; x.XDefaultRootWindow.argtypes = [V]
d = x.XOpenDisplay(None); root = x.XDefaultRootWindow(d)
r, p, kids, n = U(), U(), ctypes.POINTER(U)(), ctypes.c_uint()
x.XQueryTree.argtypes = [V, U] + [V] * 4
x.XQueryTree(d, root, ctypes.byref(r), ctypes.byref(p), ctypes.byref(kids), ctypes.byref(n))
x.XKeysymToKeycode.argtypes = [V, U]; x.XKeysymToKeycode.restype = ctypes.c_ubyte
class Key(ctypes.Structure):
    _fields_ = [("type", I), ("serial", U), ("send", I), ("display", V), ("window", U), ("root", U), ("sub", U), ("time", U),
                ("x", I), ("y", I), ("xr", I), ("yr", I), ("state", ctypes.c_uint), ("code", ctypes.c_uint), ("same", I), ("pad", ctypes.c_long * 24)]
x.XSendEvent.argtypes = [V, U, I, ctypes.c_long, V]
for w in kids[:n.value]:
    x.XSendEvent(d, w, 1, 1, ctypes.byref(Key(type=2, display=d, window=w, root=root, code=x.XKeysymToKeycode(d, 0xff1b), same=1)))
x.XSync.argtypes = [V, I]; x.XSync(d, 0)
EOF
    wait "$P"; RC=$?; cat "$W/cancel.log" | cut -c1-160
    [ "$RC" = 3 ] || WHY="$WHY exit code $RC, expected 3;"
    [ -d "$D/runtime/meritous" ] && WHY="$WHY Meritous was unpacked all the same;"
    ls "$S"/runtime/*.part >/dev/null 2>&1 || WHY="$WHY nothing was kept to carry on from;"
    fetch_meritous $WEB/good.zip > "$W/again.out" 2> "$W/again.log"; RC=$?
    [ "$RC" = 0 ] && has_meritous || WHY="$WHY the second try failed ($RC);"
    grep -q 'carrying on from' "$W/again.log" || WHY="$WHY the second try started from nothing;"
  fi
  record part-cancelled "the player cancels a download; the next one carries on" "$WHY"
fi

if want_own part-damaged; then
  echo; echo "######## part-damaged. a download that does not match its checksum"
  put_away; WHY=
  fetch_meritous $WEB/bad.zip > "$W/bad.out" 2> "$W/bad.log"; RC=$?; cat "$W/bad.out"
  [ "$RC" = 1 ] || WHY="$WHY exit code $RC, expected 1;"
  grep -q 'What was downloaded is damaged' "$W/bad.out" || WHY="$WHY no message about it;"
  ls "$S"/runtime/pcgames-* >/dev/null 2>&1 && WHY="$WHY the damaged copy was kept;"
  [ -d "$D/runtime/pcgames" ] && WHY="$WHY the damaged copy was unpacked;"
  record part-damaged "a download that does not match its checksum" "$WHY"
fi
if [ -n "$PARTS_SRV" ]; then
  kill "$PARTS_SRV" 2>/dev/null; wait "$PARTS_SRV" 2>/dev/null
  mv "$PARTSTORE"/release.txt "$S/runtime/" 2>/dev/null; cp "$PARTSTORE"/*.tar.gz "$S/runtime/"
fi

# A new handheld with the minimal download: no optional part is unpacked, and nothing is said to be missing. The folder
# and the runtime stay that way for APQuest below, which must do without any of them.
if want_own minimal-download; then
  echo; echo "######## minimal-download. a first start without the optional parts"
  rm -rf "$S"/patches/* "$S/logs"; WHY=; OPT=$(awk '!/^#/ && NF == 6 {print $1}' "$S/runtime/layers.txt")
  for n in $OPT; do rm -f "$S/runtime/$n"-*.tar.gz; done
  rm -rf "$D/runtime"; start_dd 300
  [ "$RC" = 2 ] || WHY="$WHY exit code $RC, expected 2 (nothing added);"
  [ -n "$OPT" ] || WHY="$WHY layers.txt has no optional parts;"
  for n in $OPT; do [ -e "$D/runtime/$n" ] && WHY="$WHY $n is there;"; done
  for n in $(awk '!/^#/ && NF == 4 {print $1}' "$S/runtime/layers.txt"); do [ -f "$D/runtime/.layers/$n" ] || WHY="$WHY $n was not unpacked;"; done
  grep -q 'No Archipelago patch file was found' "$W/out.txt" || WHY="$WHY the launcher did not get to the usual message;"
  du -sm "$D/runtime" | sed 's/\t.*/ MB unpacked/'
  record minimal-download "a first start without the optional parts" "$WHY"
fi

# The made-up game of the recipe cases above, started for real while APQuest's room is open: the text client joins, the
# game gets its settings file, its arguments and its environment, and the start ends without a message.
recipe_game() {
if want_own recipe-game-starts; then
  echo; echo "######## recipe-game-starts. a game only a player's recipe knows joins the room hosted here"
  rm -rf "$S"/patches/* "$S/logs" "$S"/roms/*; rm -f "$W/mygame/ran"; WHY=
  cp "$W/mygame/good/mygame.yaml" "$S/recipes/"; cp "$W/mygame/mygame.zip" "$S/roms/"
  printf 'SLOT=Tester\nSERVER=127.0.0.1:38283\nGAME=mygame\n' > "$S/patches/MyGame.txt"
  # (A self-test answers yes to the recipe's question.)
  env -i DISPLAY="${DISPLAY:-}" HOME=/root PATH=/usr/bin:/bin TERM=xterm AP_SELFTEST=300 AP_SELFTEST_ANSWER=yes \
    bash -c 'cd -P '"$APPDIR"' && timeout 200 bash ./Droidipelago.sh' > "$W/out.txt" 2>&1
  RC=$?; echo "launcher exit=$RC"; LOG=$D/MyGame/logs/launcher.log; cat "$W/mygame/ran" 2>/dev/null
  [ "$RC" = 0 ] || WHY="$WHY exit code $RC, expected 0;"
  grep -qx 'slot=Tester' "$W/mygame/ran" 2>/dev/null || WHY="$WHY the game did not get its arguments;"
  grep -q '^folder=.*/games/mygame$' "$W/mygame/ran" 2>/dev/null || WHY="$WHY the game did not get its environment;"
  grep -q '"port": 38283' "$W/mygame/ran" 2>/dev/null || WHY="$WHY its settings file lacks the room;"
  grep -q '^Connected' "$D/MyGame/logs/client.log" 2>/dev/null || WHY="$WHY the text client did not join;"
  grep -q '^!! ' "$LOG" 2>/dev/null && WHY="$WHY launcher.log has a problem line: $(grep -m1 '^!! ' "$LOG" | cut -c1-120);"
  # The same game, ending as soon as it starts: the player must be told.
  echo 0 > "$W/mygame/seconds"
  env -i DISPLAY="${DISPLAY:-}" HOME=/root PATH=/usr/bin:/bin TERM=xterm AP_SELFTEST=300 AP_SELFTEST_ANSWER=yes \
    bash -c 'cd -P '"$APPDIR"' && timeout 200 bash ./Droidipelago.sh' > "$W/out2.txt" 2>&1
  grep -q 'closed again right after it started' "$LOG" 2>/dev/null || WHY="$WHY a game that ends at once gave no message;"
  rm -f "$S"/recipes/*.yaml "$S/patches/MyGame.txt" "$S/roms/mygame.zip" "$W/mygame/seconds"
  record recipe-game-starts "a game only a player's recipe knows joins a room" "$WHY"
fi
# A Windows game of a Steam recipe, from a copy the player put in roms and with no Steam here, under a stand-in for
# DroidDeck's Proton. Then the same without a Proton, with the wrong version, and by way of Steam (needs_steam) up to the
# handover. Droidipelago.sh starts its Proton loop on ARM only, so a stand-in uname says aarch64 to it, and a stand-in
# droiddeck-fex runs the launcher directly, without the stand-in uname. What the case makes outside the test's folder is moved
# into that folder at the end.
if want_own recipe-windows-game; then
  echo; echo "######## recipe-windows-game. a Windows game from the player's own copy"
  WHY=; R=$W/wingame; PR=/usr/local/bin/droiddeck-proton-run; SL=/usr/local/bin/droiddeck-steam-launch; ST=/root/.local/share/Steam
  FX=/usr/local/bin/droiddeck-fex
  mkdir -p "$R/before" "$R/after" "$R/bin"; mv "$S"/patches/* "$S"/roms/* "$R/before/" 2>/dev/null
  MYWIN="$S/roms/My Windows Game"; mkdir -p "$MYWIN/bin"; LOG=$D/MyWin/logs/launcher.log
  cat > "$S/recipes/mywin.yaml" <<'EOF'
recipe: 1
name: My Windows Game
kind: steam-windows
steam:
  app_id: 987654
  folder: My Windows Game
  program: Game.exe
own_copy:
  name: My Windows Game
  program: bin/Game.exe
game_version:
  version: "1.2"
  file: version.txt
  contains: v1.2
files:
  - write: "{copy}/room.ini"
    when: always
    text: "{address}"
start:
  arguments: ["-slot", "{slot}"]
EOF
  printf 'MZ' > "$MYWIN/bin/Game.exe"; echo v1.2 > "$MYWIN/version.txt"
  printf 'SLOT=Tester\nSERVER=127.0.0.1:38283\nGAME=mywin\n' > "$S/patches/MyWin.txt"
  win_start() {  # win_start [VARIABLE=value]
    env -i DISPLAY="${DISPLAY:-}" HOME=/root PATH="$R/bin:/usr/local/bin:/usr/bin:/bin" TERM=xterm AP_SELFTEST=300 AP_SELFTEST_ANSWER=yes "$@" \
      bash -c 'cd -P '"$APPDIR"' && timeout 200 bash ./Droidipelago.sh' > "$W/out.txt" 2>&1
    RC=$?; N=$((N + 1)); echo "launcher exit=$RC"; cp "$W/out.txt" "$R/out.$N"; cp "$LOG" "$R/log.$N" 2>/dev/null; cp "$D/MyWin/logs/pcgame.log" "$R/pcg.$N" 2>/dev/null
  }; N=0
  if [ -e "$PR" ] || [ -e "$SL" ] || [ -e "$ST" ] || [ -e "$FX" ]; then WHY=" a DroidDeck or a Steam is here already;"; else
    printf '#!/bin/sh\n[ "$1" = -m ] && { echo aarch64; exit 0; }\nexec /bin/uname "$@"\n' > "$R/bin/uname"
    printf '#!/bin/bash\nwhile [ "$1" != -- ]; do shift; done; shift\nexport PATH=/usr/local/bin:/usr/bin:/bin\nexec "$@"\n' > "$FX"
    chmod 755 "$R/bin/uname" "$FX"
    printf '#!/bin/bash\n{ printf "%%s|" "$@"; cat "${3%%/bin/Game.exe}/room.ini"; } > %s/ran\nsleep 24\n' "$R" > "$PR"; chmod 755 "$PR"
    win_start; cat "$R/ran" 2>/dev/null; echo
    [ "$RC" = 0 ] || WHY="$WHY exit code $RC, expected 0;"
    [ "$(cat "$R/ran" 2>/dev/null)" = "--prefix|987654|$D/games/mywin/bin/Game.exe|-slot|Tester|127.0.0.1:38283" ] || WHY="$WHY Proton was not called as expected;"
    grep -q '^!! ' "$LOG" 2>/dev/null && WHY="$WHY launcher.log has a problem line: $(grep -m1 '^!! ' "$LOG" | cut -c1-120);"
    printf '#!/bin/bash\necho "droiddeck-proton-run: no Proton is installed yet; open Steam once and it is downloaded for you"\nexit 69\n' > "$PR"
    win_start; grep -q 'has not downloaded what it needs to run those' "$LOG" 2>/dev/null || WHY="$WHY no Proton gave no message;"
    echo v1.3 > "$MYWIN/version.txt"
    win_start; grep -q 'need version 1.2 of the game' "$LOG" 2>/dev/null || WHY="$WHY the wrong version gave no message;"
    # needs_steam: a made-up Steam that has the game, and a stand-in for DroidDeck's starter of Steam
    mv "$MYWIN" "$R/after/own"
    mkdir -p "$ST/steamapps/common/My Windows Game" "$ST/steamapps/compatdata/987654/pfx/drive_c/users/steamuser" "$ST/userdata/1/config"
    printf 'MZ' > "$ST/steamapps/common/My Windows Game/Game.exe"; echo v1.2 > "$ST/steamapps/common/My Windows Game/version.txt"
    printf '"AppState"\n{\n\t"installdir"\t\t"My Windows Game"\n\t"buildid"\t\t"1"\n\t"StateFlags"\t\t"4"\n}\n' > "$ST/steamapps/appmanifest_987654.acf"
    printf '"UserLocalConfigStore"\n{\n"Software"\n{\n"Valve"\n{\n"Steam"\n{\n"apps"\n{\n}\n}\n}\n}\n}\n' > "$ST/userdata/1/config/localconfig.vdf"
    sed -i 's/^  program: Game.exe/&\n  needs_steam: yes/' "$S/recipes/mywin.yaml"
    printf '#!/bin/bash\necho "$@" > %s/steam\n' "$R" > "$SL"; chmod 755 "$SL"
    win_start DD_LAUNCH_DIR="$R"; cat "$D/steam/mywin.request" 2>/dev/null
    [ "$(cat "$R/steam" 2>/dev/null)" = "bigpicture 987654" ] || WHY="$WHY Steam was not asked to start the game;"
    grep -q 'steam_wrap.sh mywin %command%' "$ST/userdata/1/config/localconfig.vdf" || WHY="$WHY the launch option is missing;"
    { grep -qx "PROGRAM=$D/steam/mywin/Game.exe" "$D/steam/mywin.request" && grep -qx 'CLIENT=text' "$D/steam/mywin.request" &&
      grep -qx 'ARG=Tester' "$D/steam/mywin.request"; } 2>/dev/null || WHY="$WHY the request for steam_wrap.sh is not right;"
    mv "$PR" "$SL" "$ST" "$FX" "$R/after/"
  fi
  mv "$S/recipes/mywin.yaml" "$S/patches/MyWin.txt" "$R/after/"
  record recipe-windows-game "a Windows game from the player's own copy, and by way of Steam" "$WHY"
fi
}

# The happy path: APQuest (a game inside Archipelago, no game data needed) joins a solo multiworld hosted here.
# Passes when the launcher's text client and the game's own client have both joined the room, the companion page
# answers, and the game ends without any message once it is closed.
if want_own apquest-happy-path || want recipe-game-starts || want recipe-windows-game; then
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
        [ -z "$g" ] && for q in /proc/[0-9]*; do tr '\0' ' ' 2>/dev/null < "$q/cmdline" | grep -q 'component APQuest Client' && { g=${q#/proc/}; G0=$SECONDS; break; }; done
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
    rm -f "$S/patches/APQuest.txt"
    record apquest-happy-path "APQuest joins a room hosted here" "$WHY"
    recipe_game
    exec 7>&-; kill "$SRV" 2>/dev/null; wait "$SRV" 2>/dev/null
  fi
fi

echo; echo "======== no-ROM cases: $PASS passed, $FAIL failed$RESULTS"
exit "$FAIL"
