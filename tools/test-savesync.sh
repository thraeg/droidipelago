#!/bin/bash
# Checks the save copying between Droidipelago/saves and the emulators' own folders (build/files/savesync.sh)
# with made-up save files: no ROM, emulator or handheld needed. Runs anywhere with bash 4; build/build.sh runs
# it before the no-ROM tests. Exit code: the number of failed checks.
#
# usage: test-savesync.sh [savesync.sh]
set -u
LIB=${1:-$(cd "$(dirname "$0")/.." && pwd)/build/files/savesync.sh}
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
. "$LIB"
PASS=0; FAIL=0
check() {  # check <description> <command...>
  local d=$1; shift
  if "$@"; then PASS=$((PASS + 1)); else FAIL=$((FAIL + 1)); echo "FAIL  $d"; fi
}
same() { cmp -s "$1" "$2"; }
has() { [ "$(cat "$1" 2>/dev/null)" = "$2" ]; }
old() { touch -d '2020-01-01 00:00' "$1"; }       # a file copied with its old date kept (adb push, say)
later() { sleep 1.1; }                            # so the next write is newer than the last copy

SAVES=$W/Droidipelago/saves; mkdir -p "$W/Droidipelago"
D=$W/data/P1_Player_xxxxxxxx; N=P1_Player_xxxxxxxx
RS=$D/retroarch/saves; RT=$D/retroarch/states; P=$SAVES/$N
mkdir -p "$RS" "$RT"
echo one > "$RS/$N.srm"; echo state1 > "$RT/$N.state"; echo backup > "$RS/$N.srm.bak"

# 1. First start with saves already inside: copied out, states in their own folder, .bak files left behind.
saves_in "$D" "$N" "$RS" "$RT" > "$W/out" 2>&1; saves_out "$D" "$N" all >> "$W/out" 2>&1
check "1 battery save copied out" has "$P/$N.srm" one
check "1 save state copied out to states/" has "$P/states/$N.state" state1
check "1 .bak files not copied" test ! -e "$P/$N.srm.bak"
check "1 nothing said for a plain copy" test ! -s "$W/out"

# 2. The emulator writes the save: the next pass copies only what changed.
later; echo two > "$RS/$N.srm"
saves_out "$D" "$N" > /dev/null
check "2 new save copied out" has "$P/$N.srm" two
check "2 no .bak in the player's folder" test ! -e "$P/$N.srm.bak"

# 3. The player brings in a save from another handheld, with an old file date: taken at the next start
#    (changed since the last copy), and the replaced internal save is kept as .bak.
later; echo from-other > "$P/$N.srm"; old "$P/$N.srm"
saves_in "$D" "$N" "$RS" "$RT" > "$W/out" 2>&1; saves_out "$D" "$N" all >> "$W/out" 2>&1
check "3 save brought in despite its old date" has "$RS/$N.srm" from-other
check "3 replaced internal save kept as .replaced" has "$RS/$N.srm.replaced" two
check "3 said so in the log" grep -q "brought in Droidipelago/saves/$N/$N.srm" "$W/out"
check "3 player's file unchanged" has "$P/$N.srm" from-other

# 4. The player replaces the file while the game is open: not overwritten by the emulator's next write,
#    then brought in at the next start.
later; echo while-open > "$P/$N.srm"
later; echo emu-wrote > "$RS/$N.srm"
saves_out "$D" "$N" > "$W/out" 2>&1
check "4 player's file left alone while the game is open" has "$P/$N.srm" while-open
check "4 said so in the log" grep -q "changed while the game was open" "$W/out"
saves_in "$D" "$N" "$RS" "$RT" > /dev/null 2>&1
check "4 brought in at the next start" has "$RS/$N.srm" while-open

# 5. A game never played on this handheld (no internal save yet): battery save and state brought in.
D2=$W/data/P2_Player_xxxxxxxx; N2=P2_Player_xxxxxxxx
mkdir -p "$SAVES/$N2/states"; echo pc-save > "$SAVES/$N2/$N2.srm"; echo st > "$SAVES/$N2/states/$N2.state1"
echo half > "$SAVES/$N2/$N2.srm.part"
saves_in "$D2" "$N2" "$D2/snes9x/saves" "$D2/snes9x/states" > /dev/null 2>&1
check "5 save brought in to a new game" has "$D2/snes9x/saves/$N2.srm" pc-save
check "5 save state brought in" has "$D2/snes9x/states/$N2.state1" st
check "5 .part file ignored" test ! -e "$D2/snes9x/saves/$N2.srm.part"

# 6. Another Droidipelago folder (no record for it) holding an older, different save: the internal one wins
#    and the folder's own file is kept as .bak, never lost.
SAVES=$W/Other/saves; mkdir -p "$W/Other/saves/$N"
echo stale > "$SAVES/$N/$N.srm"; old "$SAVES/$N/$N.srm"
saves_in "$D" "$N" "$RS" "$RT" > /dev/null 2>&1; saves_out "$D" "$N" all > "$W/out" 2>&1
check "6 internal save kept" has "$RS/$N.srm" while-open
check "6 folder's copy updated" has "$SAVES/$N/$N.srm" while-open
check "6 folder's older file kept as .bak" has "$SAVES/$N/$N.srm.bak" stale
check "6 said so in the log" grep -q "kept the older" "$W/out"
# ... and a second, different older file is kept under a dated .bak name rather than replacing that one.
echo state2 > "$RT/$N.state2"
echo stale2 > "$SAVES/$N/states/$N.state2"; old "$SAVES/$N/states/$N.state2"
echo stale3 > "$SAVES/$N/states/$N.state2.bak"
saves_out "$D" "$N" all > /dev/null 2>&1
check "6 state copied out" has "$SAVES/$N/states/$N.state2" state2
check "6 existing .bak not overwritten" has "$SAVES/$N/states/$N.state2.bak" stale3
check "6 dated .bak made" test "$(ls "$SAVES/$N/states/" | grep -c '\.[0-9-]*\.bak$')" = 1

# 7. No record and the folder's file is newer: brought in.
SAVES=$W/Third/saves; mkdir -p "$SAVES/$N"; later; echo newer > "$SAVES/$N/$N.srm"
saves_in "$D" "$N" "$RS" "$RT" > /dev/null 2>&1
check "7 newer save from a new folder brought in" has "$RS/$N.srm" newer

# 8. BizHawk: each system's SaveRAM and State folders; copied out for a game not being played (the
#    first-start copy of every game's saves).
SAVES=$W/Droidipelago/saves
D3=$W/data/P3_Player_xxxxxxxx; N3=P3_Player_xxxxxxxx
mkdir -p "$D3/bizhawk/GBA/SaveRAM" "$D3/bizhawk/GBA/State" "$D3/bizhawk/NES"
echo gba > "$D3/bizhawk/GBA/SaveRAM/$N3.SaveRAM"; echo gst > "$D3/bizhawk/GBA/State/$N3.QuickSave1.State"
saves_out "$D3" "$N3" all > /dev/null 2>&1
check "8 BizHawk battery save copied out" has "$SAVES/$N3/$N3.SaveRAM" gba
check "8 BizHawk state copied out" has "$SAVES/$N3/states/$N3.QuickSave1.State" gst
later; echo gba2 > "$SAVES/$N3/$N3.SaveRAM"
saves_in "$D3" "$N3" "$D3/bizhawk/GBA/SaveRAM" "$D3/bizhawk/GBA/State" > /dev/null 2>&1
check "8 BizHawk save brought in" has "$D3/bizhawk/GBA/SaveRAM/$N3.SaveRAM" gba2
# BizHawk's own AutoSaveRAM copy (which it loads when newer) gets the brought-in save too; BizHawk's own .bak
# files are not touched. File names with spaces, as BizHawk makes them.
B3="P3 Player xxxxxxxx"; SR=$D3/bizhawk/GBA/SaveRAM
echo main > "$SR/$B3.SaveRAM"; echo auto > "$SR/$B3.AutoSaveRAM.SaveRAM"; echo bizbak > "$SR/$B3.AutoSaveRAM.SaveRAM.bak"
saves_out "$D3" "$N3" all > /dev/null 2>&1
check "8 AutoSaveRAM copied out" has "$SAVES/$N3/$B3.AutoSaveRAM.SaveRAM" auto
later; echo brought > "$SAVES/$N3/$B3.SaveRAM"
saves_in "$D3" "$N3" "$SR" "$D3/bizhawk/GBA/State" > /dev/null 2>&1
check "8 name with spaces brought in" has "$SR/$B3.SaveRAM" brought
check "8 AutoSaveRAM replaced by the brought-in save" has "$SR/$B3.AutoSaveRAM.SaveRAM" brought
check "8 old AutoSaveRAM kept as .replaced" has "$SR/$B3.AutoSaveRAM.SaveRAM.replaced" auto
check "8 BizHawk's own .bak untouched" has "$SR/$B3.AutoSaveRAM.SaveRAM.bak" bizbak
saves_out "$D3" "$N3" > /dev/null 2>&1
check "8 player's AutoSaveRAM copy updated" has "$SAVES/$N3/$B3.AutoSaveRAM.SaveRAM" brought
check "8 AutoSaveRAM not newer than SaveRAM (BizHawk would ask)" test ! "$SR/$B3.AutoSaveRAM.SaveRAM" -nt "$SR/$B3.SaveRAM"
# Only the AutoSaveRAM brought in: the SaveRAM gets it too.
later; echo auto-only > "$SAVES/$N3/$B3.AutoSaveRAM.SaveRAM"
saves_in "$D3" "$N3" "$SR" "$D3/bizhawk/GBA/State" > /dev/null 2>&1
check "8 AutoSaveRAM alone: SaveRAM gets it" test "$(cat "$SR/$B3.SaveRAM")/$(cat "$SR/$B3.AutoSaveRAM.SaveRAM")" = auto-only/auto-only
check "8 AutoSaveRAM alone: not newer" test ! "$SR/$B3.AutoSaveRAM.SaveRAM" -nt "$SR/$B3.SaveRAM"
# Both brought in together (a whole folder from another handheld): the newer of the two is used for both.
later; echo m2 > "$SAVES/$N3/$B3.SaveRAM"; later; echo a2 > "$SAVES/$N3/$B3.AutoSaveRAM.SaveRAM"
saves_in "$D3" "$N3" "$SR" "$D3/bizhawk/GBA/State" > /dev/null 2>&1
check "8 both, AutoSaveRAM newer: used for both" test "$(cat "$SR/$B3.SaveRAM")/$(cat "$SR/$B3.AutoSaveRAM.SaveRAM")" = a2/a2
later; echo a3 > "$SAVES/$N3/$B3.AutoSaveRAM.SaveRAM"; later; echo m3 > "$SAVES/$N3/$B3.SaveRAM"
saves_in "$D3" "$N3" "$SR" "$D3/bizhawk/GBA/State" > /dev/null 2>&1
check "8 both, SaveRAM newer: used for both" test "$(cat "$SR/$B3.SaveRAM")/$(cat "$SR/$B3.AutoSaveRAM.SaveRAM")" = m3/m3
check "8 both: AutoSaveRAM not newer" test ! "$SR/$B3.AutoSaveRAM.SaveRAM" -nt "$SR/$B3.SaveRAM"
saves_out "$D3" "$N3" > /dev/null 2>&1
check "8 player's copies updated to match" test "$(cat "$SAVES/$N3/$B3.SaveRAM")/$(cat "$SAVES/$N3/$B3.AutoSaveRAM.SaveRAM")" = m3/m3

# 9. No player folder (SAVES empty): nothing happens.
SAVES=; saves_out "$D" "$N" all; saves_in "$D" "$N" "$RS" "$RT"
check "9 no folder, no error" true

echo "======== save copying: $PASS passed, $FAIL failed"
exit "$FAIL"
