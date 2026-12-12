#!/bin/bash
# Tests tools/make-updates.sh and the update lines of tools/release-notes.sh against a built Droidipelago.zip, with
# made-up earlier releases served by a stand-in for gh (its --jq expression is run by the real jq). No network.
#   v9-test  the release being made (left out)
#   v8-test  launcher changed                    -> an update
#   v7-test  from before the layers (no layers.txt) -> skipped, not counted
#   v6-test  launcher and sni changed             -> an update
#   v5-test  launcher changed                    -> an update (the third)
#   v4-test  launcher changed                    -> not tried: three is the most
# The PC games (v5-test changed one) are never in an update: the launcher fetches them.
# Then again with v6-test changing most of the runtime (more than three quarters of the zip): v8-test only, and
# nothing from v6-test or older.
# usage: test-make-updates.sh <Droidipelago.zip>       exit code: number of failed checks
set -u
FULL=$(cd "$(dirname "${1:?Droidipelago.zip}")" && pwd)/$(basename "$1")
H=$(cd "$(dirname "$0")/.." && pwd)
command -v jq >/dev/null || { echo "test-make-updates: needs jq"; exit 1; }
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
PASS=0; FAIL=0
check() { if eval "$2"; then PASS=$((PASS + 1)); else FAIL=$((FAIL + 1)); echo "FAIL: $1"; fi; }

unzip -p "$FULL" Droidipelago/runtime/layers.txt > "$W/now.txt"
# release <tag> <date> [layer names whose id differs | none]: a made-up earlier release with its layers.txt
release() {
  mkdir -p "$W/rel/$1"; echo "$1 $2" >> "$W/rel/order"
  [ "${3-x}" = nolayers ] && return
  local changed=" ${*:3} "
  awk -v c="$changed" '!/^#/ && index(c, " " $1 " ") { $2 = "0000000000000000" } { print }' "$W/now.txt" > "$W/rel/$1/layers.txt"
}
mkdir -p "$W/bin"
cat > "$W/bin/gh" <<'EOF'
#!/bin/bash
# Stand-in for gh: release list --json ... --jq <expr>, release download <tag> --pattern layers.txt --dir <dir>
REL=$FAKE_RELEASES
if [ "$1 $2" = "release list" ]; then
  while [ $# -gt 0 ] && [ "$1" != --jq ]; do shift; done
  awk '{printf "%s{\"tagName\":\"%s\",\"createdAt\":\"%s\"}", (NR > 1 ? "," : "["), $1, $2} END {print "]"}' "$REL/order" | jq -r "$2"
elif [ "$1 $2" = "release download" ]; then
  tag=$3; dir=; while [ $# -gt 0 ]; do [ "$1" = --dir ] && dir=$2; shift; done
  [ -f "$REL/$tag/layers.txt" ] || { echo "no asset matches" >&2; exit 1; }
  cp "$REL/$tag/layers.txt" "$dir/"
else
  exit 2
fi
EOF
chmod +x "$W/bin/gh"

mkdir -p "$W/rel"; : > "$W/rel/order"
release v4-test 2026-01-04T00:00:00Z launcher
release v5-test 2026-01-05T00:00:00Z launcher snes9x apdoom
release v6-test 2026-01-06T00:00:00Z launcher sni
release v7-test 2026-01-07T00:00:00Z nolayers
release v8-test 2026-01-08T00:00:00Z launcher
release v9-test 2026-01-09T00:00:00Z launcher

mkdir "$W/out1"
PATH="$W/bin:$PATH" FAKE_RELEASES=$W/rel bash "$H/tools/make-updates.sh" v9-test "$FULL" "$W/out1" > "$W/list1" 2> "$W/err1"
RC=$?
cat "$W/list1"
check "make-updates.sh exits 0 ($RC; $(tail -1 "$W/err1"))" '[ "$RC" = 0 ]'
check "three updates, newest first: v8, v6, v5" '[ "$(cut -d" " -f2 "$W/list1" | tr "\n" " ")" = "v8-test v6-test v5-test " ]'
check "no update from v4-test (three is the most) or v7-test (no layers)" '[ ! -e "$W/out1/Droidipelago-update-from-v4-test.zip" ] && [ ! -e "$W/out1/Droidipelago-update-from-v7-test.zip" ]'
for t in v8-test v6-test v5-test; do
  Z=$W/out1/Droidipelago-update-from-$t.zip
  check "$t: update-base.txt names it" '[ "$(unzip -p "$Z" Droidipelago/runtime/update-base.txt)" = "$t" ]'
  check "$t: it has the launcher layer" 'unzip -l "$Z" | grep -q "runtime/launcher-"'
done
check "v8-test: only the launcher layer" '[ "$(unzip -l "$W/out1/Droidipelago-update-from-v8-test.zip" | grep -c "runtime/[a-z0-9]*-[0-9a-f]*\.tar\.gz")" = 1 ]'
check "v6-test: the launcher and sni layers" '[ "$(unzip -l "$W/out1/Droidipelago-update-from-v6-test.zip" | grep -cE "runtime/(launcher|sni)-")" = 2 ]'

check "v5-test: the changed emulator, not the changed PC game" '[ "$(unzip -l "$W/out1/Droidipelago-update-from-v5-test.zip" | grep -oE "runtime/[a-z0-9]+-[0-9a-f]{16}" | grep -oE "/[a-z0-9]+" | sort | tr "\n" " ")" = "/launcher /snes9x " ]'

for w in core minimal; do
  python3 "$H/build/layers.py" $w "$FULL" "$W/Droidipelago-$w.zip" >/dev/null && python3 "$H/tools/check-zip.py" --$w "$W/Droidipelago-$w.zip" >/dev/null
  check "Droidipelago-$w.zip passes check-zip" "[ $? = 0 ]"
done
check "check-zip: the core download is not a minimal one" '! python3 "$H/tools/check-zip.py" --minimal "$W/Droidipelago-core.zip" >/dev/null'
check "check-zip: the core download is not the full one" '! python3 "$H/tools/check-zip.py" "$W/Droidipelago-core.zip" >/dev/null'

bash "$H/tools/release-notes.sh" v9-test 0123456789abcdef 0123456789abcdef0123456789abcdef01234567 "$W/now.txt" "$W/list1" "$W" > "$W/notes"
check "release notes: the core download comes first, with its size" 'grep -m1 "^- \*\*" "$W/notes" | grep -qE "Droidipelago-core.zip\*\* \([0-9]+ MB\)"'
check "release notes: a line for each update" '[ "$(grep -c "^- \*\*Droidipelago-update-from-v[0-9]-test.zip\*\*" "$W/notes")" = 3 ]'
check "release notes: each says which version it is for" 'grep -q "already have Droidipelago v6-test" "$W/notes"'
bash "$H/tools/release-notes.sh" v9-test 0123456789abcdef 0123456789abcdef0123456789abcdef01234567 "$W/now.txt" "$W/empty" > "$W/notes0" 2>&1
check "release notes: no updates, no update lines" '! grep -q "update-from" "$W/notes0"'

# v6-test now changed most of the runtime: its update is not much smaller than the zip, so it and older ones go
sed -i '/^v[0-9]-test /d' "$W/rel/order"; rm -rf "$W/rel"/v*
for x in "v4-test 2026-01-04T00:00:00Z launcher" "v5-test 2026-01-05T00:00:00Z launcher" \
         "v6-test 2026-01-06T00:00:00Z python archipelago bizhawk retroarch poptracker snes9x launcher" "v8-test 2026-01-08T00:00:00Z launcher"; do
  release $x
done
mkdir "$W/out2"
PATH="$W/bin:$PATH" FAKE_RELEASES=$W/rel bash "$H/tools/make-updates.sh" v9-test "$FULL" "$W/out2" > "$W/list2" 2> "$W/err2"
RC=$?
cat "$W/list2"
check "second run exits 0 ($RC)" '[ "$RC" = 0 ]'
check "only v8-test once v6-test's update is too big" '[ "$(cut -d" " -f2 "$W/list2" | tr "\n" " ")" = "v8-test " ]'
check "the too-big update is not left behind" '[ ! -e "$W/out2/Droidipelago-update-from-v6-test.zip" ] && [ ! -e "$W/out2/Droidipelago-update-from-v5-test.zip" ]'
check "it says why" 'grep -q "not much smaller than the full zip" "$W/err2"'

echo "make-updates: $PASS passed, $FAIL failed"
exit "$FAIL"
