#!/bin/bash
# Run as root (build.sh runs it before 05-runtime.sh). Builds PopTracker (the map and item tracker many setup
# guides recommend) for x86-64 Linux in the Debian 11 library donor (DONOR: the chroot of 04-chroot.sh, or
# empty inside the build container), with the SDL 2 it needs (Debian 11's is too old), and stages
# the X server it runs in (Xvfb: PopTracker draws into a screen nobody sees, and the companion page shows
# that screen; see docs/TRACKERS.md).
# Output: ~/apbuild/stage/poptracker/{poptracker,assets/,lib/,xvfb/} and its source tarballs in ~/apbuild/dl
# (the GPL needs the source of what is shipped; the release carries those tarballs).
set -euo pipefail
. "$(dirname "$0")/../tools/env.sh"
C=$DONOR; B=$APBUILD; OUT=$B/stage/poptracker
inroot() { if [ -n "$C" ]; then chroot "$C" "$@"; else "$@"; fi; }
if [ -z "$C" ]; then grep -q '^11' /etc/debian_version 2>/dev/null || { echo "STOP: DONOR is empty but this is not Debian 11"; exit 1; }; fi

# Pinned versions and checksums of the source tarballs.
PT_VER=0.36.0
PT_TAR=poptracker_${PT_VER//./-}_full-source.tar.xz
PT_URL=https://github.com/black-sliver/PopTracker/releases/download/v$PT_VER/$PT_TAR
SDL_VER=2.30.9;   SDL_URL=https://github.com/libsdl-org/SDL/releases/download/release-$SDL_VER/SDL2-$SDL_VER.tar.gz
TTF_VER=2.22.0;   TTF_URL=https://github.com/libsdl-org/SDL_ttf/releases/download/release-$TTF_VER/SDL2_ttf-$TTF_VER.tar.gz
IMG_VER=2.8.2;    IMG_URL=https://github.com/libsdl-org/SDL_image/releases/download/release-$IMG_VER/SDL2_image-$IMG_VER.tar.gz
PINS=$(dirname "$0")/poptracker.lock     # "<file> <sha256>" lines

mkdir -p "$B/dl"
for u in "$PT_URL" "$SDL_URL" "$TTF_URL" "$IMG_URL"; do
  f=$B/dl/$(basename "$u")
  [ -s "$f" ] || { echo "== download $(basename "$u")"; curl -fsSL -o "$f.part" "$u" && mv "$f.part" "$f"; }
  want=$(awk -v f="$(basename "$u")" '$1==f {print $2}' "$PINS")
  have=$(sha256sum "$f" | cut -d' ' -f1)
  [ "$want" = "$have" ] || { echo "STOP: $(basename "$u") is $have, poptracker.lock says ${want:-nothing}"; exit 1; }
done
chown "$BUILD_USER:$BUILD_GROUP" "$B"/dl/*

# (After the downloads, so that the pinned sources are in $B/dl even when the build is skipped: build.sh
# copies them into the release. CI keeps the built program but not always the downloads.)
# Nothing to do when the staged build came from these pins and this script (it takes several minutes).
STAMP=$(cat "$PINS" "$0" | sha256sum | cut -c1-16)
if [ -x "$OUT/poptracker" ] && [ "$(cat "$OUT/.stamp" 2>/dev/null)" = "$STAMP" ]; then
  echo "PopTracker $PT_VER: already built from these sources ($OUT)"; exit 0
fi

echo "== build tools and libraries in the Debian 11 system"
inroot bash -c 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq build-essential pkg-config python3-pip ninja-build \
  libssl-dev zlib1g-dev libfreetype6-dev libpng-dev libjpeg62-turbo-dev libx11-dev libxext-dev libxrandr-dev libxi-dev \
  libxcursor-dev libxfixes-dev libxss-dev xvfb x11-xkb-utils xkb-data libxtst6 >/dev/null'
inroot bash -c 'command -v meson >/dev/null && meson --version | grep -qx "1.5.2" || pip3 install -q "meson==1.5.2"'

W=/tmp/ptbuild; P=/opt/ptdeps
rm -rf "$C$W" "$C$P"; mkdir -p "$C$W"
for f in "$PT_TAR" "SDL2-$SDL_VER.tar.gz" "SDL2_ttf-$TTF_VER.tar.gz" "SDL2_image-$IMG_VER.tar.gz"; do tar -C "$C$W" -xf "$B/dl/$f"; done
inroot bash -euc "
cd $W/SDL2-$SDL_VER
# X11 only, drawn by SDL's software renderer: no audio, no GL, no Wayland (it only ever runs in Xvfb).
./configure -q --prefix=$P --disable-static --disable-audio --disable-video-wayland --disable-video-opengl \
  --disable-video-opengles --disable-video-vulkan --disable-video-kmsdrm --disable-joystick --disable-haptic \
  --disable-hidapi --disable-sensor --disable-libudev --disable-dbus --disable-ime --disable-ibus --disable-fcitx
make -s -j\$(nproc) && make -s install
export PKG_CONFIG_PATH=$P/lib/pkgconfig PATH=$P/bin:\$PATH
cd $W/SDL2_ttf-$TTF_VER && ./configure -q --prefix=$P --disable-static --disable-harfbuzz && make -s -j\$(nproc) && make -s install
cd $W/SDL2_image-$IMG_VER && ./configure -q --prefix=$P --disable-static --disable-webp --disable-avif --disable-jxl \
  --disable-tif --enable-png --enable-jpg && make -s -j\$(nproc) && make -s install
cd $W/\$(ls $W | grep -i '^poptracker' | head -1)
# Debian 11's GCC 10 lacks the C++ library change that lets (std::stringstream{} << x).str() compile; cast
# the stream back (same result).
sed -i 's/(std::stringstream{}/static_cast<std::stringstream\&>(std::stringstream{}/' src/core/jsonitem.cpp src/core/tracker.cpp
# Between frames PopTracker waits for input in 1 ms naps; under x86 translation those thousand wake-ups a
# second cost more than drawing. 8 ms naps still answer a tap within a frame.
grep -q 'SDL_Delay(1); // let the kernel' src/uilib/ui.cpp && sed -i 's|SDL_Delay(1); // let the kernel|SDL_Delay(8); // let the kernel|' src/uilib/ui.cpp
# On every pack load PopTracker looks for a newer version of the pack, and for a pack whose update address is
# not on GitHub it first asks whether it may (a console question here, with no one to answer it). Nothing
# here can install an update anyway: skip the check.
grep -q '    _packManager->checkForUpdate(_pack, \[\]' src/poptracker.cpp &&
  sed -i 's|    _packManager->checkForUpdate(_pack, \[\]|    if (false) _packManager->checkForUpdate(_pack, []|' src/poptracker.cpp
# When the pack's layout is replaced while running (the companion page's tracker views, docs/TRACKER-VIEWS.md),
# PopTracker keeps the old layout's minimum size, so its window could only ever grow. Start the new layout's
# minimum from nothing, so the window fits a smaller view once ap_tracker.py has made it smaller.
grep -q '^    _layoutRefs.clear();\$' src/ui/trackerview.cpp &&
  sed -i 's|^    _layoutRefs.clear();\$|    _layoutRefs.clear();\n    _minSize = {0,0}; // Droidipelago: let a smaller layout shrink the window|' src/ui/trackerview.cpp
# ... and lower the window's minimum size before resizing it: SDL holds a resize to the old minimum.
grep -q '^                resize(newSize);\$' src/ui/trackerwindow.cpp &&
  perl -0pi -e 's/(\n\s*)resize\(newSize\);(\s*)setMinSize\(newSize\);/\$1setMinSize(newSize);\$2resize(newSize);/' src/ui/trackerwindow.cpp
LDFLAGS='-Wl,-rpath,\$ORIGIN/lib' meson setup -Dbuildtype=release -Dauto-lto=false -Dwerror=false build >/dev/null
meson compile -C build poptracker
"
SRC=$C$W/$(ls "$C$W" | grep -i '^poptracker' | head -1)

echo "== stage"
rm -rf "$OUT"; mkdir -p "$OUT/lib" "$OUT/xvfb/bin" "$OUT/xvfb/lib"
cp "$SRC/build/poptracker" "$OUT/"; strip "$OUT/poptracker"
cp -a "$SRC/assets" "$OUT/assets"
cp "$SRC/LICENSE" "$OUT/LICENSE"; cp "$SRC/asset-licenses.txt" "$OUT/asset-licenses.txt"
cp "$C$W/SDL2-$SDL_VER/LICENSE.txt" "$OUT/SDL-LICENSE.txt"        # the same zlib licence for SDL_ttf and SDL_image
cp -aL "$C$P"/lib/libSDL2-2.0.so.0 "$C$P"/lib/libSDL2_ttf-2.0.so.0 "$C$P"/lib/libSDL2_image-2.0.so.0 "$OUT/lib/"
# Xvfb and xkbcomp from Debian 11, with the libraries they and PopTracker need that a desktop-less system may
# lack. The C library, C++ runtime and core X client libraries are left to the system, as for everything else.
cp -aL "$C/usr/bin/Xvfb" "$C/usr/bin/xkbcomp" "$OUT/xvfb/bin/"
# coreutils' stdbuf helper: preloaded into PopTracker so that its log is written line by line (ap_tracker.py).
cp -aL "$C/usr/libexec/coreutils/libstdbuf.so" "$OUT/xvfb/lib/"
# Xvfb runs the keymap compiler as /usr/bin/xkbcomp (built in, no option changes it), which a handheld's
# Linux may not have. Make that "bin/xkbcomp", relative to the folder ap_tracker.py starts Xvfb in.
python3 - "$OUT/xvfb/bin/Xvfb" <<'PYEOF'
import sys
p = sys.argv[1]; b = open(p, "rb").read()
old, new = b"\0/usr/bin\0", b"\0bin\0\0\0\0\0\0"
assert b.count(old) == 1, "Xvfb: expected one /usr/bin string"
open(p, "wb").write(b.replace(old, new))
PYEOF
# xkbcomp finds the keyboard data only through an include path, which Xvfb does not pass: a wrapper adds it.
mv "$OUT/xvfb/bin/xkbcomp" "$OUT/xvfb/bin/xkbcomp.bin"
cat > "$OUT/xvfb/bin/xkbcomp" <<'SHEOF'
#!/bin/sh
d=$(cd "$(dirname "$0")/.." && pwd)
exec "$d/bin/xkbcomp.bin" -I"$d/share/xkb" "$@"
SHEOF
chmod +x "$OUT/xvfb/bin/xkbcomp"
mkdir -p "$OUT/xvfb/share" && cp -a "$C/usr/share/X11/xkb" "$OUT/xvfb/share/xkb"
DEBLIBS=$OUT/debian-files.txt; printf '%s\n' /usr/bin/Xvfb /usr/bin/xkbcomp /usr/share/X11/xkb/rules/evdev /usr/libexec/coreutils/libstdbuf.so > "$DEBLIBS"
SKIP='^(ld-linux|linux-vdso|libc\.so|libm\.so|libdl\.|libpthread\.|librt\.|libgcc_s|libstdc\+\+|libX11\.|libxcb\.so|libXext\.|libXau\.|libXdmcp\.)'
{ inroot ldd /usr/bin/Xvfb; inroot ldd /usr/bin/xkbcomp; cp "$OUT/poptracker" "$C/tmp/probe"; inroot env LD_LIBRARY_PATH=$P/lib ldd /tmp/probe
  for l in "$OUT"/lib/*.so*; do cp "$l" "$C/tmp/probe.so"; inroot ldd /tmp/probe.so; done
  echo "x => /usr/lib/x86_64-linux-gnu/libXtst.so.6 (0)"; rm -f "$C/tmp/probe" "$C/tmp/probe.so"; } |
  awk '$2=="=>" && $3 ~ /^\// {print $3}' | sort -u | while read -r lib; do
  base=$(basename "$lib"); [[ $base =~ $SKIP ]] && continue
  case "$lib" in $P/*) continue ;; esac
  cp -aL "$C$lib" "$OUT/xvfb/lib/$base"; echo "$lib" >> "$DEBLIBS"
done
echo "$PT_VER" > "$OUT/.version"; echo "SDL2 $SDL_VER, SDL2_ttf $TTF_VER, SDL2_image $IMG_VER" > "$OUT/.sdl-versions"
echo "$STAMP" > "$OUT/.stamp"
chown -R "$BUILD_USER:$BUILD_GROUP" "$OUT"
ls "$OUT" "$OUT/lib" "$OUT/xvfb/lib"; du -sh "$OUT"
