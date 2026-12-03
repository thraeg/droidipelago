#!/bin/bash
# Run as root (build.sh runs it before 05-runtime.sh). Builds ap-soeclient, Secret of Evermore's Archipelago
# client: Archipelago has no client of its own for this game. Its author publishes it as a web page and as
# Windows builds; the same source builds as a console program for Linux (its build-native.sh), which is what
# is done here, in the Debian 11 library donor (DONOR: the chroot of 04-chroot.sh, or empty inside the build
# container). OpenSSL, zlib and the C++ runtime are linked in, so it needs only the C library.
# It talks to SNI (usb2snes protocol, ws://localhost:23074) and to the room; it reads commands on stdin.
# Output: ~/apbuild/stage/soeclient/{soeclient,licenses/,debian-files.txt,VERSION}.
set -euo pipefail
. "$(dirname "$0")/../tools/env.sh"
C=$DONOR; B=$APBUILD; OUT=$B/stage/soeclient
inroot() { if [ -n "$C" ]; then chroot "$C" "$@"; else "$@"; fi; }
if [ -z "$C" ]; then grep -q '^11' /etc/debian_version 2>/dev/null || { echo "STOP: DONOR is empty but this is not Debian 11"; exit 1; }; fi

SOE_TAG=v0.6.0
SOE_COMMIT=9bba4e1ce9fc10500813e9570329daf1dffdf606
APCLIENTPP_COMMIT=a5b7b96b6bfbdc7f2831796a4e126bcc09c35da1
WSWRAP_COMMIT=47438193ec50427ee28aadf294ba57baefd9f3f1
PINS=$(dirname "$0")/soeclient.lock

STAMP=$(cat "$PINS" "$0" | sha256sum | cut -c1-16)
if [ -x "$OUT/soeclient" ] && [ "$(cat "$OUT/.stamp" 2>/dev/null)" = "$STAMP" ]; then
  echo "ap-soeclient $SOE_TAG: already built from this source ($OUT)"; exit 0
fi

mkdir -p "$B/dl"
fetch() {   # <repo> <commit>
  local n f want have
  n=$(basename "$1")-$2.tar.gz; f=$B/dl/$n
  [ -s "$f" ] || { echo "== download $n"; curl -fsSL -o "$f.part" "https://github.com/$1/archive/$2.tar.gz" && mv "$f.part" "$f"; }
  want=$(awk -v f="$n" '$1==f {print $2}' "$PINS"); have=$(sha256sum "$f" | cut -d' ' -f1)
  [ "$want" = "$have" ] || { echo "STOP: $n is $have, soeclient.lock says ${want:-nothing}"; exit 1; }
  chown "$BUILD_USER:$BUILD_GROUP" "$f"
}
fetch black-sliver/ap-soeclient "$SOE_COMMIT"
fetch black-sliver/apclientpp "$APCLIENTPP_COMMIT"
fetch black-sliver/wswrap "$WSWRAP_COMMIT"

echo "== build tools and libraries in the Debian 11 system"
inroot bash -c 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
  build-essential libssl-dev zlib1g-dev >/dev/null'

echo "== ap-soeclient $SOE_TAG ($SOE_COMMIT)"
W=/tmp/soebuild; SRC=$W/ap-soeclient-$SOE_COMMIT
rm -rf "$C$W"; mkdir -p "$C$W"
tar -C "$C$W" -xzf "$B/dl/ap-soeclient-$SOE_COMMIT.tar.gz"
rmdir "$C$SRC/subprojects/apclientpp" "$C$SRC/subprojects/wswrap" 2>/dev/null || true
tar -C "$C$W" -xzf "$B/dl/apclientpp-$APCLIENTPP_COMMIT.tar.gz"; mv "$C$W/apclientpp-$APCLIENTPP_COMMIT" "$C$SRC/subprojects/apclientpp"
tar -C "$C$W" -xzf "$B/dl/wswrap-$WSWRAP_COMMIT.tar.gz"; mv "$C$W/wswrap-$WSWRAP_COMMIT" "$C$SRC/subprojects/wswrap"
# The flags are build-native.sh's, with OpenSSL, zlib and the C++ runtime linked in statically (Debian 11's
# OpenSSL 1.1 is not on every system, and the payload's Python brings its own).
cat > "$C$W/build.sh" <<'EOF'
set -eu
cd "$1"; . ./build.cfg
g++ $SRC "src/games/$GAME_C" $INCLUDE_DIRS -Isubprojects/asio/include -Isubprojects/websocketpp   -DASIO_STANDALONE -DWSWRAP_SEND_EXCEPTIONS -DGAME_H="\"games/$GAME_H\""   -Wl,-Bstatic -lssl -lcrypto -lz -Wl,-Bdynamic -pthread -ldl -static-libgcc -static-libstdc++   -Wno-deprecated-declarations -fexceptions -Os -flto -o soeclient > build.log 2>&1 || { grep -m20 -B2 -A5 error build.log; exit 1; }
strip soeclient
EOF
inroot bash "$W/build.sh" "$SRC"
if inroot ldd "$SRC/soeclient" | grep -vE 'linux-vdso|ld-linux|lib(c|m|dl|pthread)\.so' | grep -q '=>'; then
  echo "STOP: soeclient needs more than the C library:"; inroot ldd "$SRC/soeclient"; exit 1
fi

echo "== stage"
rm -rf "$OUT"; mkdir -p "$OUT/licenses"
cp "$C$SRC/soeclient" "$OUT/"
cp "$C$SRC/LICENSE" "$OUT/licenses/ap-soeclient-LICENSE.txt"
cp "$C$SRC/subprojects/apclientpp/LICENSE" "$OUT/licenses/ap-soeclient-apclientpp-LICENSE.txt"
cp "$C$SRC/subprojects/wswrap/LICENSE" "$OUT/licenses/ap-soeclient-wswrap-LICENSE.txt"
cp "$C$SRC/subprojects/json/LICENSE.MIT" "$OUT/licenses/ap-soeclient-json-LICENSE.txt"
cp "$C$SRC/subprojects/valijson/LICENSE" "$OUT/licenses/ap-soeclient-valijson-LICENSE.txt"
cp "$C$SRC/subprojects/asio/LICENSE_1_0.txt" "$OUT/licenses/ap-soeclient-asio-LICENSE.txt"
cp "$C$SRC/subprojects/websocketpp/websocketpp/COPYING" "$OUT/licenses/ap-soeclient-websocketpp-COPYING.txt"
# OpenSSL and zlib are linked in: their Debian copyright files go with the other Debian ones (05-runtime.sh).
printf '%s\n' /usr/lib/x86_64-linux-gnu/libssl.a /usr/lib/x86_64-linux-gnu/libcrypto.a \
  /usr/lib/x86_64-linux-gnu/libz.a > "$OUT/debian-files.txt"
rm -rf "$C$W"

echo "$SOE_TAG $SOE_COMMIT" > "$OUT/VERSION"
echo "$STAMP" > "$OUT/.stamp"
chown -R "$BUILD_USER:$BUILD_GROUP" "$OUT"
echo "ap-soeclient staged: $(du -sh "$OUT/soeclient" | cut -f1)"
