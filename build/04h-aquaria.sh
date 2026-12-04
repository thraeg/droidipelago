#!/bin/bash
# Run as root (build.sh runs it before 05-runtime.sh). Builds the Aquaria randomizer (tioui/Aquaria_Randomizer):
# the open-source Aquaria engine with Archipelago built in. It joins the room itself; the player brings the
# game's own folder (data, gfx, mus, sfx, ...) from their copy of Aquaria, and the randomizer's own files
# (randomizer_files: its scripts, maps and pictures) go over it. Its Linux release is built against newer
# libraries than Debian 11's, so it is compiled here from pinned source tarballs (build/aquaria.lock) in the
# Debian 11 library donor (DONOR: the chroot of 04-chroot.sh, or empty inside the build container), with
# Kitware's CMake for the build only. Its wxWidgets launcher window is left out (RANDOMIZER_NO_LAUNCHER): the
# launcher passes the room on the command line, and the window would bring GTK with it.
# Output: ~/apbuild/stage/aquaria/{aquaria_randomizer,randomizer_files/,usersettings.xml,cacert.pem,lib/,
# licenses/,debian-files.txt,VERSION} and the source tarballs in ~/apbuild/dl (the release carries them: GPL).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/../tools/env.sh"
C=$DONOR; B=$APBUILD; OUT=$B/stage/aquaria
PINS=$HERE/aquaria.lock
. "$HERE/lib-source.sh"
if [ -z "$C" ]; then grep -q '^11' /etc/debian_version 2>/dev/null || { echo "STOP: DONOR is empty but this is not Debian 11"; exit 1; }; fi

AQ_COMMIT=4cb06327dca8fe69e6f8e0b4250c48e0494e7c72
# The git submodules its Linux build uses: <repository> <commit> <folder>. (Its OpenSSL and wxWidgets
# submodules are for the Windows build; Debian's OpenSSL is used here.)
SUBMODULES="black-sliver/apclientpp 4ab7ba634809459196f476d3a485ddb076d62565 Randomizer/subprojects/apclientpp
chriskohlhoff/asio ed5db1b50136bace796062c1a6eab0df9a74f8fa Randomizer/subprojects/asio
nlohmann/json 0457de21cffb298c22b629e538036bfeb96130b7 Randomizer/subprojects/json
tristanpenman/valijson 27f7e75ca14c2c8a55fec54efe2f20546700b9e8 Randomizer/subprojects/valijson
zaphoyd/websocketpp 1b11fd301531e6df35a6107c1e8665b1e77a2d8e Randomizer/subprojects/websocketpp
black-sliver/wswrap 47438193ec50427ee28aadf294ba57baefd9f3f1 Randomizer/subprojects/wswrap"

fetch_gh tioui/Aquaria_Randomizer "$AQ_COMMIT"
echo "$SUBMODULES" | while read -r repo commit dir; do fetch_gh "$repo" "$commit"; done
# (After the downloads, so that the pinned sources are in $B/dl even when the build is skipped: build.sh
# copies them into the release. CI keeps the built program but not always the downloads.)
STAMP=$(cat "$PINS" "$0" "$HERE/lib-source.sh" | sha256sum | cut -c1-16)
if [ -x "$OUT/aquaria_randomizer" ] && [ "$(cat "$OUT/.stamp" 2>/dev/null)" = "$STAMP" ]; then
  echo "Aquaria randomizer: already built from this source ($OUT)"; exit 0
fi

need_cmake

echo "== build tools and libraries in the Debian 11 system"
inroot bash -c 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
  build-essential ninja-build pkg-config liblua5.1-0-dev libogg-dev libvorbis-dev libfreetype6-dev libftgl-dev \
  libpng-dev libopenal-dev libsdl2-dev libssl-dev zlib1g-dev libgl1-mesa-dev libglu1-mesa-dev >/dev/null'

echo "== Aquaria randomizer ($AQ_COMMIT)"
W=/tmp/aqbuild; SRC=$W/Aquaria_Randomizer-$AQ_COMMIT
rm -rf "$C$W"; mkdir -p "$C$W"
tar -C "$C$W" -xzf "$B/dl/Aquaria_Randomizer-$AQ_COMMIT.tar.gz"
echo "$SUBMODULES" | while read -r repo commit dir; do unpack_gh "$repo" "$commit" "$SRC/$dir"; done
# Debian 11's GCC 10 needs C++17 asked for by name, and two standard headers the code uses without including.
inroot bash -euc "cd $SRC && $CMAKE -S . -B b -G Ninja -DCMAKE_BUILD_TYPE=Release -DRANDOMIZER_NO_LAUNCHER=ON \
    -DCMAKE_CXX_STANDARD=17 '-DCMAKE_CXX_FLAGS=-std=gnu++17 -include functional -include filesystem' > build.log 2>&1 \
  && ninja -C b >> build.log 2>&1 || { grep -m20 -B2 -A5 -E 'error|Error' build.log; tail -20 build.log; exit 1; }
  strip b/aquaria_randomizer"

echo "== stage"
rm -rf "$OUT"; mkdir -p "$OUT/lib" "$OUT/licenses"
cp "$C$SRC/b/aquaria_randomizer" "$C$SRC/usersettings.xml" "$C$SRC/cacert.pem" "$OUT/"
cp -r "$C$SRC/files" "$OUT/randomizer_files"
cp "$C$SRC/COPYING.txt" "$OUT/licenses/Aquaria-COPYING.txt"
cp "$C$SRC/CONTENT-LICENSE.txt" "$OUT/licenses/Aquaria-CONTENT-LICENSE.txt"
for l in apclientpp:LICENSE wswrap:LICENSE json:LICENSE.MIT valijson:LICENSE websocketpp:COPYING asio:asio/LICENSE_1_0.txt; do
  cp "$C$SRC/Randomizer/subprojects/${l%%:*}/${l#*:}" "$OUT/licenses/Aquaria-${l%%:*}-LICENSE.txt"
done

# Libraries: SDL 2, OpenAL, Lua 5.1, Ogg/Vorbis, FreeType and FTGL, libpng, OpenSSL, from Debian; the same ones
# are left to the system as for snes9x-nwa (05-runtime.sh drops those that runtime/lib already has).
DEBLIBS=$OUT/debian-files.txt; : > "$DEBLIBS"
stage_libs "$SRC/b/aquaria_randomizer" "$OUT/lib" "$DEBLIBS"
sort -u -o "$DEBLIBS" "$DEBLIBS"
rm -rf "$C$W"

echo "$AQ_COMMIT" > "$OUT/VERSION"
echo "$STAMP" > "$OUT/.stamp"
chown -R "$BUILD_USER:$BUILD_GROUP" "$OUT"
echo "Aquaria randomizer staged: $(ls "$OUT/lib" | wc -l) libraries, $(du -sh "$OUT" | cut -f1)"
