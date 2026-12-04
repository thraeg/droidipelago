#!/bin/bash
# Run as root (build.sh runs it before 05-runtime.sh). Builds Meritous, the Archipelago edition
# (FelicitusNeko/meritous-ap): a standalone game that joins the room itself, so it needs no ROM, no emulator
# and no Archipelago client. Its only Linux build is for a newer C library than the handheld's, so it is
# compiled here from pinned source tarballs (build/meritous.lock), with the patches in
# build/patches/meritous-ap/ (one fix for Debian 11's compiler, and gamepad support), in the Debian 11 library
# donor (DONOR: the chroot of 04-chroot.sh, or empty inside the build container).
# The game's music is left out: most of it came from modarchive.org with unclear terms (Debian removed it from
# its own Meritous package, bug #465532). Only the music list goes along; without the files the game is silent
# where the music would play.
# Output: ~/apbuild/stage/meritous/{meritous,dat/,lib/,licenses/,debian-files.txt,VERSION} and the source
# tarballs in ~/apbuild/dl (the release carries them: Meritous is GPL-3.0).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/../tools/env.sh"
C=$DONOR; B=$APBUILD; OUT=$B/stage/meritous
inroot() { if [ -n "$C" ]; then chroot "$C" "$@"; else "$@"; fi; }
if [ -z "$C" ]; then grep -q '^11' /etc/debian_version 2>/dev/null || { echo "STOP: DONOR is empty but this is not Debian 11"; exit 1; }; fi

MERITOUS_TAG=v1.4.2
MERITOUS_COMMIT=f5cc7ff0b5c9e5509b6d369eed50670ea432a02d
# The git submodules at that commit: <repository> <commit> <folder under src/submodules>.
SUBMODULES="black-sliver/apclientpp 4ab7ba634809459196f476d3a485ddb076d62565 apclientpp
nlohmann/json 3cca3ad21012e289d34970e2e3060d255494c548 json
tristanpenman/valijson 4edda758546436462da479bb8c8514f8a95c35ad valijson
zaphoyd/websocketpp 4dfe1be74e684acca19ac1cf96cce0df9eac2a2d websocketpp
black-sliver/wswrap 47438193ec50427ee28aadf294ba57baefd9f3f1 wswrap"
PINS=$HERE/meritous.lock
PATCHES=$HERE/patches/meritous-ap

mkdir -p "$B/dl"
fetch() {   # <repository> <commit>
  local n f want have
  n=$(basename "$1")-$2.tar.gz; f=$B/dl/$n
  [ -s "$f" ] || { echo "== download $n"; curl -fsSL -o "$f.part" "https://github.com/$1/archive/$2.tar.gz" && mv "$f.part" "$f"; }
  want=$(awk -v f="$n" '$1==f {print $2}' "$PINS"); have=$(sha256sum "$f" | cut -d' ' -f1)
  [ "$want" = "$have" ] || { echo "STOP: $n is $have, meritous.lock says ${want:-nothing}"; exit 1; }
  chown "$BUILD_USER:$BUILD_GROUP" "$f"
}
fetch FelicitusNeko/meritous-ap "$MERITOUS_COMMIT"
echo "$SUBMODULES" | while read -r repo commit dir; do fetch "$repo" "$commit"; done

# (After the downloads, so that the pinned sources are in $B/dl even when the build is skipped: build.sh
# copies them into the release. CI keeps the built program but not always the downloads.)
STAMP=$(cat "$PINS" "$0" "$PATCHES"/*.patch | sha256sum | cut -c1-16)
if [ -x "$OUT/meritous" ] && [ "$(cat "$OUT/.stamp" 2>/dev/null)" = "$STAMP" ]; then
  echo "Meritous $MERITOUS_TAG: already built from this source ($OUT)"; exit 0
fi

echo "== build tools and libraries in the Debian 11 system"
inroot bash -c 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
  build-essential libsdl2-dev libsdl2-image-dev libsdl2-mixer-dev libssl-dev zlib1g-dev libasio-dev >/dev/null'

echo "== Meritous $MERITOUS_TAG ($MERITOUS_COMMIT)"
W=/tmp/meritousbuild; SRC=$W/meritous-ap-$MERITOUS_COMMIT
rm -rf "$C$W"; mkdir -p "$C$W"
tar -C "$C$W" -xzf "$B/dl/meritous-ap-$MERITOUS_COMMIT.tar.gz"
echo "$SUBMODULES" | while read -r repo commit dir; do
  n=$(basename "$repo")
  rmdir "$C$SRC/src/submodules/$dir" 2>/dev/null || true
  tar -C "$C$W" -xzf "$B/dl/$n-$commit.tar.gz"; mv "$C$W/$n-$commit" "$C$SRC/src/submodules/$dir"
done
# (patch comes with build-essential, so it is run in the Debian 11 system like the compiler.)
mkdir -p "$C$W/patches"; cp "$PATCHES"/*.patch "$C$W/patches/"
for p in "$PATCHES"/*.patch; do
  echo "   patch $(basename "$p")"
  inroot patch -d "$SRC" -p1 --forward --quiet -i "$W/patches/$(basename "$p")" || { echo "STOP: $(basename "$p") does not apply"; exit 1; }
done
# Asio is not one of the submodules: Debian's standalone Asio headers stand in for src/submodules/asio. The
# C++ part needs C++17, which Debian 11's compiler does not use by default.
inroot bash -euc "cd $SRC && make -j\$(nproc) meritous_linux AP_DEFINES='-DASIO_STANDALONE -std=gnu++17' \
  AP_INCLUDES='-Isrc/submodules/wswrap/include -Isrc/submodules/json/include -Isrc/submodules/websocketpp -Isrc/submodules/valijson/include -Isrc/submodules' \
  > build.log 2>&1 || { grep -m20 -B2 -A5 -E 'error|Error' build.log; exit 1; }
  strip meritous"

echo "== stage"
rm -rf "$OUT"; mkdir -p "$OUT/lib" "$OUT/dat/m" "$OUT/licenses"
cp "$C$SRC/meritous" "$OUT/"
cp -r "$C$SRC/dat/a" "$C$SRC/dat/d" "$C$SRC/dat/i" "$OUT/dat/"
cp "$C$SRC/dat/m/manifest.json" "$OUT/dat/m/"          # the music list only (see the top of this file)
cp "$C$SRC/LICENSE" "$OUT/licenses/Meritous-LICENSE.txt"
cp "$C$SRC/src/submodules/apclientpp/LICENSE" "$OUT/licenses/Meritous-apclientpp-LICENSE.txt"
cp "$C$SRC/src/submodules/wswrap/LICENSE" "$OUT/licenses/Meritous-wswrap-LICENSE.txt"
cp "$C$SRC/src/submodules/json/LICENSE.MIT" "$OUT/licenses/Meritous-json-LICENSE.txt"
cp "$C$SRC/src/submodules/valijson/LICENSE" "$OUT/licenses/Meritous-valijson-LICENSE.txt"
cp "$C$SRC/src/submodules/websocketpp/COPYING" "$OUT/licenses/Meritous-websocketpp-COPYING.txt"

# Libraries: SDL 2 with its image and mixer libraries (and their codecs), and OpenSSL. As for snes9x-nwa, only
# libX11 and libxcb are left to the system, with the C library, the GPU stack, audio servers and dbus; the
# X11 extension and Wayland client libraries that SDL links to are bundled. (05-runtime.sh drops the ones
# that runtime/lib already has.)
DEBLIBS=$OUT/debian-files.txt; : > "$DEBLIBS"
SKIP='^(ld-linux|linux-vdso|libc\.so|libm\.so|libdl\.|libpthread\.|librt\.|libresolv\.|libnsl\.|libnss_|libutil\.|libgcc_s|libstdc\+\+|libGL|libEGL|libGLX|libOpenGL|libdrm|libgbm|libvulkan|libX11\.|libX11-xcb|libxcb\.so|libXau\.|libXdmcp\.|libasound|libpulse|libdbus|libsystemd|libudev)'
inroot ldd "$SRC/meritous" | awk '$2=="=>" && $3 ~ /^\// {print $3}' | sort -u | while read -r lib; do
  base=$(basename "$lib"); [[ $base =~ $SKIP ]] && continue
  cp -aL "$C$lib" "$OUT/lib/$base"; echo "$lib" >> "$DEBLIBS"
done
# Compiled in from Debian: the Asio headers.
echo /usr/include/asio.hpp >> "$DEBLIBS"
rm -rf "$C$W"

echo "$MERITOUS_TAG $MERITOUS_COMMIT" > "$OUT/VERSION"
echo "$STAMP" > "$OUT/.stamp"
chown -R "$BUILD_USER:$BUILD_GROUP" "$OUT"
echo "Meritous staged: $(ls "$OUT/lib" | wc -l) libraries, $(du -sh "$OUT" | cut -f1)"
