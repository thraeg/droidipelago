#!/bin/bash
# Run as root, after 04-chroot.sh. Builds snes9x-nwa (Snes9x with an "emulator network access" server, which
# SNI talks to) for the SNES games whose guides rule out RetroArch: Kirby's Dream Land 3 and Yoshi's Island.
# Only Windows builds are published, so its GTK frontend is compiled here from a pinned commit, inside the
# Debian 11 donor chroot, so that it links against the same libraries as everything else in the payload.
# Output: $APBUILD/stage/snes9x/{snes9x-gtk,LICENSE,cheats.bml,VERSION}; 05-runtime.sh packs it.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/../tools/env.sh"
C=/opt/apchroot/bullseye; B=$APBUILD; S=$B/stage

# Pinned: the fork's newest release tag and the commit it must point at. Git checks the content against the
# commit id, so a moved tag or a changed repository stops the build instead of building something else.
S9X_REPO=https://github.com/Skarsnik/snes9x-emunwa
S9X_TAG=1.63-sa1
S9X_COMMIT=77608cbd8eb2b1dcd69780b9c6af473839d482aa

SRC=$B/dl/snes9x-emunwa
G() { git -c safe.directory="$SRC" -c advice.detachedHead=false -C "$SRC" "$@"; }   # the clone belongs to the build user
if [ ! -d "$SRC/.git" ]; then
  rm -rf "$SRC"; git clone -q --no-checkout "$S9X_REPO" "$SRC"
fi
G fetch -q --tags origin 2>/dev/null || true
G checkout -q -f "$S9X_COMMIT"
got=$(G rev-parse "refs/tags/$S9X_TAG^{commit}" 2>/dev/null || echo none)
[ "$got" = "$S9X_COMMIT" ] || { echo "STOP: tag $S9X_TAG of $S9X_REPO is $got, not the pinned $S9X_COMMIT"; exit 1; }
[ -n "${BUILD_USER:-}" ] && chown -R "$BUILD_USER:" "$SRC" 2>/dev/null || true

echo "== build tools in the donor chroot"
mountpoint -q "$C/proc" || { mount -t proc proc "$C/proc"; trap 'umount "$C/proc" 2>/dev/null || true' EXIT; }
chroot "$C" bash -c 'DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
  build-essential cmake pkg-config gettext libgtkmm-3.0-dev libsdl2-dev libpng-dev zlib1g-dev libminizip-dev \
  libxrandr-dev libx11-dev libxext-dev libasound2-dev libpulse-dev >/dev/null'

echo "== snes9x-nwa $S9X_TAG ($S9X_COMMIT)"
rm -rf "$C/root/snes9x-src"; mkdir -p "$C/root/snes9x-src"
G archive "$S9X_COMMIT" | tar -x -C "$C/root/snes9x-src"
# Vulkan/slang shaders, Wayland, XVideo, PortAudio and OSS are switched off: the handheld runs it on X11
# with OpenGL, and those parts need extra libraries (and git submodules) for nothing. Debian 11's C library
# still keeps threads in a separate libpthread, which the project does not link by itself.
chroot "$C" bash -c 'cd /root/snes9x-src/gtk && rm -rf build && mkdir build && cd build &&
  cmake .. -DCMAKE_BUILD_TYPE=Release -DUSE_SLANG=OFF -DUSE_WAYLAND=OFF -DUSE_XV=OFF -DUSE_PORTAUDIO=OFF \
    -DUSE_OSS=OFF -DDEBUGGER=OFF -DCMAKE_EXE_LINKER_FLAGS=-pthread > ../cmake.log 2>&1 || { tail -30 ../cmake.log; exit 1; }
  make -j"$(nproc)" snes9x-gtk > ../make.log 2>&1 || { grep -m20 -B2 -A5 "error" ../make.log; exit 1; }
  strip snes9x-gtk && ls -la snes9x-gtk'

rm -rf "$S/snes9x"; mkdir -p "$S/snes9x"
cp "$C/root/snes9x-src/gtk/build/snes9x-gtk" "$S/snes9x/"
# Licence texts: Snes9x's own, and those of the parts compiled in that carry their own (JMA, the NTSC and
# xBRZ filters, fmt, Dear ImGui).
mkdir -p "$S/snes9x/licenses"
T=$C/root/snes9x-src
cp "$T/LICENSE" "$S/snes9x/LICENSE"
cp "$T/LICENSE" "$S/snes9x/licenses/Snes9x-LICENSE.txt"
cp "$T/jma/license.txt" "$S/snes9x/licenses/Snes9x-JMA-license.txt"
cp "$T/filter/snes_ntsc-license.txt" "$S/snes9x/licenses/Snes9x-snes_ntsc-license.txt"
cp "$T/filter/xbrz-license.txt" "$S/snes9x/licenses/Snes9x-xBRZ-license.txt"
cp "$T/external/fmt/LICENSE.rst" "$S/snes9x/licenses/Snes9x-fmt-LICENSE.txt"
cp "$T/external/imgui/LICENSE.txt" "$S/snes9x/licenses/Snes9x-imgui-LICENSE.txt"
cp "$C/root/snes9x-src/data/cheats.bml" "$S/snes9x/"
echo "$S9X_TAG $S9X_COMMIT" > "$S/snes9x/VERSION"
[ -n "${BUILD_USER:-}" ] && chown -R "$BUILD_USER:" "$S/snes9x" 2>/dev/null || true
chroot "$C" ldd /root/snes9x-src/gtk/build/snes9x-gtk | grep -c '=> /' | sed 's/^/linked libraries: /'
