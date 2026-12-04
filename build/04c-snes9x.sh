#!/bin/bash
# Run as root (build.sh runs it before 05-runtime.sh). Builds snes9x-nwa: Snes9x with an "emulator network
# access" (NWA) server, which SNI talks to. Kirby's Dream Land 3 and Yoshi's Island use it, because their
# setup guides rule out RetroArch. Only Windows builds are published, so its GTK frontend is compiled here from
# a pinned source tarball (build/snes9x.lock), in the Debian 11 library donor (DONOR: the chroot of
# 04-chroot.sh, or empty inside the build container), and staged with the libraries and GTK data it needs.
# Output: ~/apbuild/stage/snes9x/{snes9x-gtk,lib/,pixbuf/,schemas/,share/mime/,licenses/,VERSION,...} and the
# source tarball in ~/apbuild/dl (the release carries it: parts compiled into Snes9x are LGPL and GPL).
set -euo pipefail
. "$(dirname "$0")/../tools/env.sh"
C=$DONOR; B=$APBUILD; OUT=$B/stage/snes9x
inroot() { if [ -n "$C" ]; then chroot "$C" "$@"; else "$@"; fi; }
if [ -z "$C" ]; then grep -q '^11' /etc/debian_version 2>/dev/null || { echo "STOP: DONOR is empty but this is not Debian 11"; exit 1; }; fi

# Pinned: the fork's newest release tag, by commit; the tarball's checksum is in snes9x.lock.
S9X_TAG=1.63-sa1
S9X_COMMIT=77608cbd8eb2b1dcd69780b9c6af473839d482aa
S9X_TAR=snes9x-emunwa-$S9X_COMMIT.tar.gz
S9X_URL=https://github.com/Skarsnik/snes9x-emunwa/archive/$S9X_COMMIT.tar.gz
PINS=$(dirname "$0")/snes9x.lock

mkdir -p "$B/dl"
f=$B/dl/$S9X_TAR
[ -s "$f" ] || { echo "== download $S9X_TAR"; curl -fsSL -o "$f.part" "$S9X_URL" && mv "$f.part" "$f"; }
want=$(awk -v f="$S9X_TAR" '$1==f {print $2}' "$PINS"); have=$(sha256sum "$f" | cut -d' ' -f1)
[ "$want" = "$have" ] || { echo "STOP: $S9X_TAR is $have, snes9x.lock says ${want:-nothing}"; exit 1; }
chown "$BUILD_USER:$BUILD_GROUP" "$f"

# (After the downloads, so that the pinned sources are in $B/dl even when the build is skipped: build.sh
# copies them into the release. CI keeps the built program but not always the downloads.)
# Nothing to do when the staged build came from this pin and this script.
STAMP=$(cat "$PINS" "$0" | sha256sum | cut -c1-16)
if [ -x "$OUT/snes9x-gtk" ] && [ "$(cat "$OUT/.stamp" 2>/dev/null)" = "$STAMP" ]; then
  echo "snes9x-nwa $S9X_TAG: already built from this source ($OUT)"; exit 0
fi

echo "== build tools and libraries in the Debian 11 system"
inroot bash -c 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
  build-essential cmake pkg-config gettext libgtkmm-3.0-dev libsdl2-dev libpng-dev zlib1g-dev libminizip-dev \
  libxrandr-dev libx11-dev libxext-dev libasound2-dev libpulse-dev shared-mime-info libgdk-pixbuf2.0-bin >/dev/null'

echo "== snes9x-nwa $S9X_TAG ($S9X_COMMIT)"
W=/tmp/s9xbuild
rm -rf "$C$W"; mkdir -p "$C$W"; tar -C "$C$W" -xzf "$f"
SRC=$W/snes9x-emunwa-$S9X_COMMIT
# Vulkan/slang shaders, Wayland, XVideo, PortAudio and OSS are switched off: the handheld runs it on X11
# with OpenGL, and those parts need extra libraries (and git submodules) for nothing. Debian 11's C library
# still keeps threads in a separate libpthread, which the project does not link by itself.
inroot bash -euc "cd $SRC/gtk && mkdir build && cd build
  cmake .. -DCMAKE_BUILD_TYPE=Release -DUSE_SLANG=OFF -DUSE_WAYLAND=OFF -DUSE_XV=OFF -DUSE_PORTAUDIO=OFF \
    -DUSE_OSS=OFF -DDEBUGGER=OFF -DCMAKE_EXE_LINKER_FLAGS=-pthread > ../cmake.log 2>&1 || { tail -30 ../cmake.log; exit 1; }
  make -j\$(nproc) snes9x-gtk > ../make.log 2>&1 || { grep -m20 -B2 -A5 error ../make.log; exit 1; }
  strip snes9x-gtk"

echo "== stage"
rm -rf "$OUT"; mkdir -p "$OUT/lib" "$OUT/pixbuf" "$OUT/schemas" "$OUT/share/mime" "$OUT/licenses"
cp "$C$SRC/gtk/build/snes9x-gtk" "$C$SRC/data/cheats.bml" "$OUT/"
cp "$C$SRC/LICENSE" "$OUT/LICENSE"
# Licence texts: Snes9x's own, and those of the parts compiled in that carry their own (JMA, the NTSC and
# xBRZ filters, fmt, Dear ImGui).
cp "$C$SRC/LICENSE" "$OUT/licenses/Snes9x-LICENSE.txt"
cp "$C$SRC/jma/license.txt" "$OUT/licenses/Snes9x-JMA-license.txt"
cp "$C$SRC/filter/snes_ntsc-license.txt" "$OUT/licenses/Snes9x-snes_ntsc-license.txt"
cp "$C$SRC/filter/xbrz-license.txt" "$OUT/licenses/Snes9x-xBRZ-license.txt"
cp "$C$SRC/external/fmt/LICENSE.rst" "$OUT/licenses/Snes9x-fmt-LICENSE.txt"
cp "$C$SRC/external/imgui/LICENSE.txt" "$OUT/licenses/Snes9x-imgui-LICENSE.txt"

# GTK 3 and its helpers. Unlike for Mono, the smaller X11 extension and the Wayland client libraries (which
# GTK and SDL link to even when running on X11) are bundled too: only libX11 and libxcb are left to the
# system, with the C library, the GPU stack, audio servers and dbus. (05-runtime.sh drops the ones that
# runtime/lib already has.)
DEBLIBS=$OUT/debian-files.txt; : > "$DEBLIBS"
SKIP='^(ld-linux|linux-vdso|libc\.so|libm\.so|libdl\.|libpthread\.|librt\.|libresolv\.|libnsl\.|libnss_|libutil\.|libgcc_s|libstdc\+\+|libGL|libEGL|libGLX|libOpenGL|libdrm|libgbm|libvulkan|libX11\.|libX11-xcb|libxcb\.so|libXau\.|libXdmcp\.|libasound|libpulse|libdbus|libsystemd|libudev)'
PB=/usr/lib/x86_64-linux-gnu/gdk-pixbuf-2.0/2.10.0
{ inroot ldd "$SRC/gtk/build/snes9x-gtk"; inroot ldd "$PB/loaders/libpixbufloader-png.so"; } |
  awk '$2=="=>" && $3 ~ /^\// {print $3}' | sort -u | while read -r lib; do
  base=$(basename "$lib"); [[ $base =~ $SKIP ]] && continue
  cp -aL "$C$lib" "$OUT/lib/$base"; echo "$lib" >> "$DEBLIBS"
done
# GTK stops with "could not load image-missing" when it cannot read a PNG, so the PNG loader and a loader list
# go along; the launcher rewrites the list's path to wherever the runtime is unpacked. The loader is only
# chosen once GIO recognises the data as a PNG, which takes the shared MIME database.
# coreutils' stdbuf helper, preloaded so that Snes9x writes its output line by line (launch-snes9x.sh reads
# its network-access port and controller lines from it while it runs).
cp -L "$C/usr/libexec/coreutils/libstdbuf.so" "$OUT/lib/"
cp -L "$C$PB/loaders/libpixbufloader-png.so" "$OUT/pixbuf/"
inroot /usr/lib/x86_64-linux-gnu/gdk-pixbuf-2.0/gdk-pixbuf-query-loaders "$PB/loaders/libpixbufloader-png.so" |
  sed "s|$PB/loaders|@PIXBUF@|" > "$OUT/pixbuf/loaders.cache.in"
cp "$C/usr/share/mime/mime.cache" "$OUT/share/mime/"
# GTK's settings schemas, without which its file and colour choosers abort.
mkdir -p "$C$W/schemas"; cp "$C"/usr/share/glib-2.0/schemas/org.gtk.Settings.*.gschema.xml "$C$W/schemas/"
inroot glib-compile-schemas "$W/schemas" && cp "$C$W/schemas/gschemas.compiled" "$OUT/schemas/"
printf '%s\n' "$PB/loaders/libpixbufloader-png.so" /usr/share/mime/packages/freedesktop.org.xml \
  /usr/share/glib-2.0/schemas/org.gtk.Settings.FileChooser.gschema.xml >> "$DEBLIBS"
rm -rf "$C$W"

echo "$S9X_TAG $S9X_COMMIT" > "$OUT/VERSION"
echo "$STAMP" > "$OUT/.stamp"
chown -R "$BUILD_USER:$BUILD_GROUP" "$OUT"
echo "snes9x-nwa staged: $(ls "$OUT/lib" | wc -l) libraries, $(du -sh "$OUT" | cut -f1)"
