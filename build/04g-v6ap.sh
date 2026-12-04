#!/bin/bash
# Run as root (build.sh runs it before 05-runtime.sh). Builds V6AP (N00byKing/VVVVVV, branch "archipelago"):
# VVVVVV with Archipelago built in. Like Meritous and APDOOM it joins the room itself; the player brings only
# data.zip, the game's graphics and music, from their own copy of VVVVVV. V6AP publishes Windows builds only,
# so it is compiled here from pinned source tarballs (build/v6ap.lock) in the Debian 11 library donor (DONOR:
# the chroot of 04-chroot.sh, or empty inside the build container), with Kitware's CMake for the build only.
# Its sound library (FAudio) needs SDL 2.24 or newer and Debian 11 has 2.0.14, so it gets its own SDL 2.30.9
# (the release PopTracker uses, built here with sound, OpenGL and gamepads, which PopTracker's leaves out).
# VVVVVV's source licence allows passing it on, changed or not, only non-commercially, with its notice.
# Output: ~/apbuild/stage/v6ap/{VVVVVV,fonts/,lang/,lib/,licenses/,debian-files.txt,VERSION} and the source
# tarballs in ~/apbuild/dl (the release carries them).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/../tools/env.sh"
C=$DONOR; B=$APBUILD; OUT=$B/stage/v6ap
PINS=$HERE/v6ap.lock
. "$HERE/lib-source.sh"
if [ -z "$C" ]; then grep -q '^11' /etc/debian_version 2>/dev/null || { echo "STOP: DONOR is empty but this is not Debian 11"; exit 1; }; fi

V6_COMMIT=9688465fc4786f32906ea224b20b00bc0af8d4c0
# Its git submodules, and those of its APCpp (N00byKing's fork): <repository> <commit> <folder>. APCpp's zlib
# submodule is not needed: Debian's zlib is used.
SUBMODULES="lvandeve/lodepng 18964554bc769255401942e0e6dfd09f2fab2093 third_party/lodepng
icculus/physfs bfa7997c671957eb0a340ff1cf3c634e6269904a third_party/physfs
leethomason/tinyxml2 e45d9d16d430a3f5d3eee9fe40d5e194e1e5e63a third_party/tinyxml2
FNA-XNA/FAudio 38e9da7264641c9cc69a80d09082f166d9b8eaf9 third_party/FAudio
Mashpoe/c-hashmap dedf70e0a769bc52a17a36da840d96770fc26d12 third_party/c-hashmap
Tehreer/SheenBidi e667eb3a63ee704194f8d94834d8e12b18db5b21 third_party/SheenBidi
N00byKing/APCpp c267af96baef7b7ffb7975e982c2bab3330a2997 third_party/APCpp
machinezone/IXWebSocket 150e3d83b5f6a2a47f456b79330a9afe87cd379c third_party/APCpp/IXWebSocket
open-source-parsers/jsoncpp 89e2973c754a9c02a49974d839779b151e95afd6 third_party/APCpp/jsoncpp"
SDL_VER=2.30.9

fetch_gh N00byKing/VVVVVV "$V6_COMMIT"
echo "$SUBMODULES" | while read -r repo commit dir; do fetch_gh "$repo" "$commit"; done
fetch_url "https://github.com/libsdl-org/SDL/releases/download/release-$SDL_VER/SDL2-$SDL_VER.tar.gz" "SDL2-$SDL_VER.tar.gz"
# (After the downloads, so that the pinned sources are in $B/dl even when the build is skipped: build.sh
# copies them into the release. CI keeps the built program but not always the downloads.)
STAMP=$(cat "$PINS" "$0" "$HERE/lib-source.sh" | sha256sum | cut -c1-16)
if [ -x "$OUT/VVVVVV" ] && [ "$(cat "$OUT/.stamp" 2>/dev/null)" = "$STAMP" ]; then
  echo "V6AP: already built from this source ($OUT)"; exit 0
fi

need_cmake

echo "== build tools and libraries in the Debian 11 system"
inroot bash -c 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
  build-essential ninja-build pkg-config libx11-dev libxext-dev libxrandr-dev libxcursor-dev libxi-dev libxss-dev \
  libxinerama-dev libxfixes-dev libxxf86vm-dev libgl1-mesa-dev libegl1-mesa-dev libasound2-dev libpulse-dev \
  libudev-dev libssl-dev zlib1g-dev >/dev/null'

W=/tmp/v6build; P=$W/sdl; SRC=$W/VVVVVV-$V6_COMMIT
rm -rf "$C$W"; mkdir -p "$C$W"
echo "== SDL $SDL_VER"
tar -C "$C$W" -xzf "$B/dl/SDL2-$SDL_VER.tar.gz"
# X11 with OpenGL, ALSA and PulseAudio sound, gamepads; no Wayland, Vulkan or KMS (DroidDeck draws through X11).
inroot bash -euc "cd $W/SDL2-$SDL_VER && ./configure -q --prefix=$P --disable-static --disable-video-wayland \
  --disable-video-vulkan --disable-video-kmsdrm --disable-pipewire --disable-jack --disable-sndio --disable-esd \
  --disable-arts --disable-nas --disable-fusionsound --disable-ibus --disable-fcitx > $W/sdl.log 2>&1 \
  && make -s -j\$(nproc) >> $W/sdl.log 2>&1 && make -s install >> $W/sdl.log 2>&1 || { tail -30 $W/sdl.log; exit 1; }"

echo "== V6AP ($V6_COMMIT)"
tar -C "$C$W" -xzf "$B/dl/VVVVVV-$V6_COMMIT.tar.gz"
echo "$SUBMODULES" | while read -r repo commit dir; do unpack_gh "$repo" "$commit" "$SRC/$dir"; done
inroot bash -euc "cd $SRC && $CMAKE -S desktop_version -B b -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_PREFIX_PATH=$P -DSDL2_DIR=$P/lib/cmake/SDL2 > build.log 2>&1 \
  && ninja -C b VVVVVV >> build.log 2>&1 || { grep -m20 -B2 -A5 -E 'error|Error' build.log; tail -20 build.log; exit 1; }
  strip b/VVVVVV b/apcppout/libAPCpp.so"

echo "== stage"
rm -rf "$OUT"; mkdir -p "$OUT/lib" "$OUT/licenses"
cp "$C$SRC/b/VVVVVV" "$OUT/"
cp "$C$SRC/b/apcppout/libAPCpp.so" "$OUT/lib/"
cp -r "$C$SRC/desktop_version/fonts" "$C$SRC/desktop_version/lang" "$OUT/"
cp "$C$SRC/LICENSE.md" "$OUT/licenses/V6AP-LICENSE.txt"
for l in lodepng:LICENSE physfs:LICENSE.txt tinyxml2:LICENSE.txt FAudio:LICENSE c-hashmap:LICENSE SheenBidi:LICENSE \
         APCpp:LICENSE APCpp/IXWebSocket:LICENSE.txt APCpp/jsoncpp:LICENSE; do
  d=${l%%:*}; cp "$C$SRC/third_party/$d/${l#*:}" "$OUT/licenses/V6AP-$(basename "$d")-LICENSE.txt"
done
cp "$C$W/SDL2-$SDL_VER/LICENSE.txt" "$OUT/licenses/V6AP-SDL-LICENSE.txt"

# Libraries: its own SDL (copied last) and APCpp, then what they need from Debian (OpenSSL for wss:// rooms,
# zlib); the same ones are left to the system as for snes9x-nwa. SDL loads the X11, sound and udev libraries
# itself when it starts, so ldd does not list them: those it needs beyond the system's are added by hand.
DEBLIBS=$OUT/debian-files.txt; : > "$DEBLIBS"
stage_libs "$SRC/b/VVVVVV" "$SRC/b/apcppout/libAPCpp.so" "$P/lib/libSDL2-2.0.so.0" "$OUT/lib" "$DEBLIBS"
for lib in libXext.so.6 libXrandr.so.2 libXcursor.so.1 libXi.so.6 libXss.so.1 libXinerama.so.1 libXfixes.so.3 \
           libXrender.so.1 libXxf86vm.so.1; do
  f=$(inroot ls /usr/lib/x86_64-linux-gnu/$lib 2>/dev/null) && { cp -aL "$C$f" "$OUT/lib/"; echo "$f" >> "$DEBLIBS"; }
done
# Its own SDL last: the Debian system it was built in also has an SDL 2 of that name (2.0.14), which ldd may
# have found and copied above.
cp -aL "$C$P/lib/libSDL2-2.0.so.0" "$OUT/lib/"
grep -v 'libSDL2-2.0' "$DEBLIBS" > "$DEBLIBS.new" || true; mv "$DEBLIBS.new" "$DEBLIBS"
sort -u -o "$DEBLIBS" "$DEBLIBS"
rm -rf "$C$W"

echo "$V6_COMMIT" > "$OUT/VERSION"
echo "$STAMP" > "$OUT/.stamp"
chown -R "$BUILD_USER:$BUILD_GROUP" "$OUT"
echo "V6AP staged: $(ls "$OUT/lib" | wc -l) libraries, $(du -sh "$OUT" | cut -f1)"
