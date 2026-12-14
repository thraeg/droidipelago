#!/bin/bash
# Unit tests of the companion app's parts that need no Android (companion/test): reading a zip in pieces,
# planning a folder update, ROM checksums, the game list and name matching (Catalog),
# background work that outlives its screen (Worker). Runs on a PC with a JDK 11 or later; no Android SDK needed.
#   bash tools/test-companion.sh          # offline
#   bash tools/test-companion.sh --net    # also reads the newest release's Droidipelago.zip from GitHub in pieces
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [ -z "${JAVA_HOME:-}" ]; then
  for d in "/c/Program Files/Android/Android Studio/jbr" "/opt/android-studio/jbr" "$HOME/android-studio/jbr"; do
    [ -x "$d/bin/javac" ] || [ -x "$d/bin/javac.exe" ] && { JAVA_HOME=$d; break; }
  done
fi
J=${JAVA_HOME:+$JAVA_HOME/bin/}
W=dist/companion-tests
rm -rf "$W"; mkdir -p "$W/classes"
S=companion/src/org/droidipelago/companion
"${J}javac" -encoding UTF-8 -d "$W/classes" "$S/RemoteZip.java" "$S/Net.java" "$S/Release.java" "$S/RomMatch.java" \
  "$S/Catalog.java" "$S/Conf.java" "$S/Arrival.java" "$S/Signed.java" "$S/Parts.java" "$S/Places.java" "$S/Worker.java" companion/test/org/droidipelago/companion/UnitTests.java
ARGS=()
PY=$(command -v python3 || command -v python || true)
if [ -n "$PY" ]; then
  # a zip with zip64 records, as Python writes them for big downloads
  "$PY" -I - "$W/zip64.zip" <<'EOF'
import sys, zipfile
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as z:
    with z.open("Droidipelago/runtime/big-0123456789abcdef.tar.gz", "w", force_zip64=True) as f:
        f.write(b"x" * 300000)
    z.writestr("Droidipelago/README.txt", "hello\n")
EOF
  ARGS+=("$(cd "$W" && pwd -W 2>/dev/null || pwd)/zip64.zip")
fi
# The release's signed file list end to end: tools/release-files.py writes it for that zip (and --check catches a
# list that does not match), openssl signs it as tools/sign-release.sh does, and Signed.java must accept that
# signature (and refuse it for a changed list: UnitTests).
PROPS=()
if [ -n "$PY" ]; then
  # runtime/parts.txt as the download has it: which optional parts each game needs (Parts.Needs reads it)
  "$PY" build/files/game_routes.py parts-file > "$W/parts.txt"
  PROPS+=(-Dparts.txt="$(cd "$W" && pwd -W 2>/dev/null || pwd)/parts.txt")
fi
if [ -n "$PY" ] && command -v openssl >/dev/null 2>&1; then
  "$PY" -I tools/release-files.py "$W/zip64.zip" v9.9-test "$W/files.txt" > /dev/null
  "$PY" -I tools/release-files.py --check "$W/zip64.zip" "$W/files.txt" > /dev/null \
    || { echo "FAIL: release-files.py --check refuses its own list"; exit 1; }
  sed 's/^\([0-9a-f]\)/0/' "$W/files.txt" > "$W/files-bad.txt"
  "$PY" -I tools/release-files.py --check "$W/zip64.zip" "$W/files-bad.txt" > /dev/null \
    && { echo "FAIL: release-files.py --check accepts a changed list"; exit 1; }
  openssl ecparam -name prime256v1 -genkey -noout -out "$W/key.pem" 2>/dev/null
  openssl dgst -sha256 -sign "$W/key.pem" -out "$W/files.txt.sig" "$W/files.txt"
  KEYB64=$(openssl ec -in "$W/key.pem" -pubout -outform DER 2>/dev/null | base64 | tr -d '\n')
  win() { (cd "$(dirname "$1")" && echo "$(pwd -W 2>/dev/null || pwd)/$(basename "$1")"); }
  PROPS+=(-Dsigned.list="$(win "$W/files.txt")" -Dsigned.sig="$(win "$W/files.txt.sig")" -Dsigned.key="$KEYB64")
else
  echo "test-companion: no openssl or python: the openssl signature check is skipped"
fi
"${J}java" "${PROPS[@]}" -cp "$W/classes" org.droidipelago.companion.UnitTests "${ARGS[@]}" "$@"
