#!/bin/bash
# Unit tests of the companion app's parts that need no Android (companion/test): reading a zip in pieces,
# planning a folder update, ROM checksums, the game list and name matching (Catalog). Runs on a PC with a JDK 11
# or later; no Android SDK needed.
#   bash tools/test-companion.sh          # offline
#   bash tools/test-companion.sh --net    # also reads the v0.4-test release's Droidipelago.zip from GitHub in pieces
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
  "$S/Catalog.java" "$S/Conf.java" "$S/Arrival.java" companion/test/org/droidipelago/companion/UnitTests.java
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
"${J}java" -cp "$W/classes" org.droidipelago.companion.UnitTests "${ARGS[@]}" "$@"
