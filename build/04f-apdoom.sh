#!/bin/bash
# Run as root (build.sh runs it before 05-runtime.sh). Builds APDOOM (Daivuk/apdoom): Crispy DOOM and Crispy
# Heretic with Archipelago built in, for DOOM 1993, DOOM II and Heretic. Like Meritous they join the room
# themselves, so they need no emulator and no Archipelago client; the player brings only the game's own data
# file (the IWAD) from their copy of the game. APDOOM publishes Windows builds only, so it is compiled here from
# pinned source tarballs (build/apdoom.lock) in the Debian 11 library donor (DONOR: the chroot of 04-chroot.sh,
# or empty inside the build container), with Kitware's CMake (Debian 11's is too old) used for the build only.
# APDOOM's map-generator tool (ENABLE_AP_GEN_TOOL) is not built: it is a Windows editor for the apworld's
# authors, not part of the game. One patch (build/patches/apdoom/) makes A choose and B go back in the menus on
# a gamepad.
# Output: ~/apbuild/stage/apdoom/{crispy-doom,crispy-heretic,APDOOM.WAD,APHERETIC.WAD,lib/,licenses/,
# debian-files.txt,VERSION} and the source tarballs in ~/apbuild/dl (the release carries them: GPL).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/../tools/env.sh"
C=$DONOR; B=$APBUILD; OUT=$B/stage/apdoom
PINS=$HERE/apdoom.lock
PATCHES=$HERE/patches/apdoom
. "$HERE/lib-source.sh"
if [ -z "$C" ]; then grep -q '^11' /etc/debian_version 2>/dev/null || { echo "STOP: DONOR is empty but this is not Debian 11"; exit 1; }; fi

APDOOM_COMMIT=ca74f17c8081520a78ec11ae9c6c27cb16c784d2
# APDOOM's git submodule APCpp (Daivuk's fork) and APCpp's own two: <repository> <commit> <folder>.
SUBMODULES="Daivuk/APCpp 7ba5bdce0d37f36725e9f146054faf35aa811b6e APCpp
machinezone/IXWebSocket 86bc52ee2eacec63cfca8f16284298eff88cfbd1 APCpp/IXWebSocket
open-source-parsers/jsoncpp 8190e061bc2d95da37479a638aa2c9e483e58ec6 APCpp/jsoncpp"
# The fork has no licence file at that commit; its later LICENSE (GPL-3.0) is pinned like the sources.
APCPP_LICENSE_COMMIT=26b6f3ddd8b5879bb14abef19d8b568a3b0e9724

fetch_gh Daivuk/apdoom "$APDOOM_COMMIT"
echo "$SUBMODULES" | while read -r repo commit dir; do fetch_gh "$repo" "$commit"; done
fetch_url "https://raw.githubusercontent.com/Daivuk/APCpp/$APCPP_LICENSE_COMMIT/LICENSE" "APCpp-LICENSE-$APCPP_LICENSE_COMMIT.txt"
# (After the downloads, so that the pinned sources are in $B/dl even when the build is skipped: build.sh
# copies them into the release. CI keeps the built program but not always the downloads.)
STAMP=$(cat "$PINS" "$0" "$HERE/lib-source.sh" "$PATCHES"/*.patch | sha256sum | cut -c1-16)
if [ -x "$OUT/crispy-doom" ] && [ "$(cat "$OUT/.stamp" 2>/dev/null)" = "$STAMP" ]; then
  echo "APDOOM: already built from this source ($OUT)"; exit 0
fi

need_cmake

echo "== build tools and libraries in the Debian 11 system"
inroot bash -c 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
  build-essential ninja-build pkg-config python3 libsdl2-dev libsdl2-mixer-dev libsdl2-net-dev libsamplerate0-dev \
  libpng-dev libssl-dev zlib1g-dev >/dev/null'

echo "== APDOOM ($APDOOM_COMMIT)"
W=/tmp/apdoombuild; SRC=$W/apdoom-$APDOOM_COMMIT
rm -rf "$C$W"; mkdir -p "$C$W"
tar -C "$C$W" -xzf "$B/dl/apdoom-$APDOOM_COMMIT.tar.gz"
echo "$SUBMODULES" | while read -r repo commit dir; do unpack_gh "$repo" "$commit" "$SRC/$dir"; done
mkdir -p "$C$W/patches"; cp "$PATCHES"/*.patch "$C$W/patches/"
for p in "$PATCHES"/*.patch; do
  echo "   patch $(basename "$p")"
  inroot patch -d "$SRC" -p1 --forward --quiet -i "$W/patches/$(basename "$p")" || { echo "STOP: $(basename "$p") does not apply"; exit 1; }
done
inroot bash -euc "cd $SRC && $CMAKE -S . -B b -G Ninja -DCMAKE_BUILD_TYPE=Release -DENABLE_AP_GEN_TOOL=OFF > build.log 2>&1 \
  && ninja -C b crispy-doom crispy-heretic >> build.log 2>&1 || { grep -m20 -B2 -A5 -E 'error|Error' build.log; tail -20 build.log; exit 1; }
  strip b/bin/crispy-doom b/bin/crispy-heretic b/src/archipelago/APCpp/libAPCpp.so"

echo "== stage"
rm -rf "$OUT"; mkdir -p "$OUT/lib" "$OUT/licenses"
APDIR=$SRC/b/src/archipelago/APCpp
cp "$C$SRC/b/bin/crispy-doom" "$C$SRC/b/bin/crispy-heretic" "$OUT/"
cp "$C$APDIR/libAPCpp.so" "$OUT/lib/"
cp "$C$SRC/APDOOM.WAD" "$C$SRC/APHERETIC.WAD" "$OUT/"
cp "$C$SRC/COPYING.md" "$OUT/licenses/APDOOM-COPYING.txt"
cp "$B/dl/APCpp-LICENSE-$APCPP_LICENSE_COMMIT.txt" "$OUT/licenses/APDOOM-APCpp-LICENSE.txt"
cp "$C$SRC/APCpp/IXWebSocket/LICENSE.txt" "$OUT/licenses/APDOOM-IXWebSocket-LICENSE.txt"
cp "$C$SRC/APCpp/jsoncpp/LICENSE" "$OUT/licenses/APDOOM-jsoncpp-LICENSE.txt"

# Libraries: SDL 2 with its mixer and net libraries (and their codecs), libsamplerate, libpng, OpenSSL (for
# wss:// rooms). The same ones are left to the system as for snes9x-nwa. (05-runtime.sh drops the ones that
# runtime/lib already has.)
DEBLIBS=$OUT/debian-files.txt; : > "$DEBLIBS"
stage_libs "$SRC/b/bin/crispy-doom" "$SRC/b/bin/crispy-heretic" "$APDIR/libAPCpp.so" "$OUT/lib" "$DEBLIBS"
sort -u -o "$DEBLIBS" "$DEBLIBS"
rm -rf "$C$W"

echo "$APDOOM_COMMIT" > "$OUT/VERSION"
echo "$STAMP" > "$OUT/.stamp"
chown -R "$BUILD_USER:$BUILD_GROUP" "$OUT"
echo "APDOOM staged: $(ls "$OUT/lib" | wc -l) libraries, $(du -sh "$OUT" | cut -f1)"
