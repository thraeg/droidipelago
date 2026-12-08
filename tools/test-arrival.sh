#!/bin/bash
# The launcher's choice of the newest game (arrival_order in build/files/launch.sh) on made-up Droidipelago
# folders: the file that arrived last wins, whatever its file time, and patches/.arrived keeps that record.
# The companion's copy of the rule (Arrival.java) has the same cases in companion/test/UnitTests.java.
# usage: test-arrival.sh <launch.sh>     exit code: number of failed checks
set -u
L=${1:?launch.sh}
# The three functions, taken from launch.sh as they are.
eval "$(sed -n -e '/^is_gamefile() /p' -e '/^is_patch_name() /p' -e '/^arrival_order() {/,/^}/p' "$L")"
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
FAIL=0; PASS=0
is() {  # is <description> <expected> <actual>
  if [ "$2" = "$3" ]; then PASS=$((PASS + 1)); else FAIL=$((FAIL + 1)); printf 'FAIL %s:\n  expected [%s]\n  got      [%s]\n' "$1" "$2" "$3"; fi
}
order() { arrival_order | sed "s|^$SHARED/||" | tr '\n' ',' ; }
record() { tr '\n' ',' < "$SHARED/patches/.arrived"; }

SHARED=$W/Droidipelago
mkdir -p "$SHARED/patches" "$SHARED/roms"
P=$SHARED/patches
echo x > "$P/AP_1_P1_Ann.apsm"; touch -d '2026-01-01 10:00' "$P/AP_1_P1_Ann.apsm"
echo x > "$P/AP_2_P1_Ann.apsmz3"; touch -d '2026-01-02 10:00' "$P/AP_2_P1_Ann.apsmz3"
printf 'SLOT=Ann\nSERVER=archipelago.gg:12345\nROM=x.gba\n' > "$P/Ann - x.txt"; touch -d '2026-01-03 10:00' "$P/Ann - x.txt"
echo 'just notes' > "$P/notes.txt"; touch -d '2026-01-04 10:00' "$P/notes.txt"
echo x > "$P/old.apsave"; touch -d '2026-01-05 10:00' "$P/old.apsave"
echo x > "$P/world.apworld"; touch -d '2026-01-06 10:00' "$P/world.apworld"

# No record yet (the first start, or a folder from an older Droidipelago): file time, as before.
is "no record: newest file time first" "patches/Ann - x.txt,patches/AP_2_P1_Ann.apsmz3,patches/AP_1_P1_Ann.apsm," "$(order)"
is "the record is written, oldest first, games only" "patches/AP_1_P1_Ann.apsm,patches/AP_2_P1_Ann.apsmz3,patches/Ann - x.txt," "$(record)"

# A patch file copied in with its original (old) date is still the newest.
echo x > "$P/AP_3_P2_Bob.apsoe"; touch -d '2025-06-01 10:00' "$P/AP_3_P2_Bob.apsoe"
is "an old-dated file that arrived last comes first" "patches/AP_3_P2_Bob.apsoe,patches/Ann - x.txt,patches/AP_2_P1_Ann.apsmz3,patches/AP_1_P1_Ann.apsm," "$(order)"
is "it goes at the end of the record" "patches/AP_1_P1_Ann.apsm,patches/AP_2_P1_Ann.apsmz3,patches/Ann - x.txt,patches/AP_3_P2_Bob.apsoe," "$(record)"

# A file the player only touched (opened, copied over itself) does not move.
touch -d '2026-02-01 10:00' "$P/AP_1_P1_Ann.apsm"
is "a newer file time on a recorded file changes nothing" "patches/AP_3_P2_Bob.apsoe,patches/Ann - x.txt,patches/AP_2_P1_Ann.apsmz3,patches/AP_1_P1_Ann.apsm," "$(order)"

# The record is left alone when nothing changed.
touch -d '2020-01-01 00:00' "$P/.arrived"; arrival_order > /dev/null
is "an unchanged record is not written again" "2020-01-01" "$(date -r "$P/.arrived" +%F)"

# Two new files at once: among themselves, by file time. A patch file at the top of the folder counts too.
echo x > "$P/AP_4_P1_Cy.apz5"; touch -d '2026-03-01 10:00' "$P/AP_4_P1_Cy.apz5"
echo x > "$SHARED/AP_5_P1_Di.apl2ac"; touch -d '2026-03-02 10:00' "$SHARED/AP_5_P1_Di.apl2ac"
is "new files: by file time, before the recorded ones" "AP_5_P1_Di.apl2ac,patches/AP_4_P1_Cy.apz5,patches/AP_3_P2_Bob.apsoe,patches/Ann - x.txt,patches/AP_2_P1_Ann.apsmz3,patches/AP_1_P1_Ann.apsm," "$(order)"
is "both recorded, the newer last" "patches/AP_1_P1_Ann.apsm,patches/AP_2_P1_Ann.apsmz3,patches/Ann - x.txt,patches/AP_3_P2_Bob.apsoe,patches/AP_4_P1_Cy.apz5,AP_5_P1_Di.apl2ac," "$(record)"

# Deleted files leave the record; a record edited on Windows (CR), with doubled or unknown lines, still reads.
rm "$P/AP_4_P1_Cy.apz5" "$SHARED/AP_5_P1_Di.apl2ac"
printf 'patches/AP_2_P1_Ann.apsmz3\r\npatches/gone.apsm\r\n\r\npatches/AP_1_P1_Ann.apsm\r\npatches/AP_2_P1_Ann.apsmz3\r\n' > "$P/.arrived"
# (The two left out of it are new again, so they go by file time: the game file is newer than Bob's old date.)
is "CR, doubled and unknown lines: the order they give" "patches/Ann - x.txt,patches/AP_3_P2_Bob.apsoe,patches/AP_1_P1_Ann.apsm,patches/AP_2_P1_Ann.apsmz3," "$(order)"
is "the record is tidied" "patches/AP_2_P1_Ann.apsmz3,patches/AP_1_P1_Ann.apsm,patches/AP_3_P2_Bob.apsoe,patches/Ann - x.txt," "$(record)"

# No patches folder: the top of the folder still works, and no record is made.
SHARED=$W/Other; mkdir -p "$SHARED"
echo x > "$SHARED/AP_9_P1_Ed.apsm"
is "no patches folder" "AP_9_P1_Ed.apsm," "$(order)"
is "no record without a patches folder" "no" "$([ -e "$SHARED/patches/.arrived" ] && echo yes || echo no)"

# An empty folder: nothing, and no error.
SHARED=$W/Empty; mkdir -p "$SHARED/patches"
is "empty folder" "" "$(order)"

echo "arrival: $PASS passed, $FAIL failed"
exit "$FAIL"
