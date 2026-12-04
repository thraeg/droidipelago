# Sourced by the build steps that compile a PC game from pinned source tarballs (04f-apdoom.sh, 04g-v6ap.sh, 04h-aquaria.sh).
# Needs: B (the build folder), C (the Debian 11 donor, or empty inside the build container), PINS (the step's
# lock file: "<file> <sha256>" lines), BUILD_USER and BUILD_GROUP (tools/env.sh).

inroot() { if [ -n "$C" ]; then chroot "$C" "$@"; else "$@"; fi; }

# fetch_url <url> <file name>: download into $B/dl once, then check it against the lock file.
fetch_url() {
  local f=$B/dl/$2 want have
  mkdir -p "$B/dl"
  [ -s "$f" ] || { echo "== download $2"; curl -fsSL -o "$f.part" "$1" && mv "$f.part" "$f"; }
  want=$(awk -v f="$2" '$1==f {print $2}' "$PINS"); have=$(sha256sum "$f" | cut -d' ' -f1)
  [ "$want" = "$have" ] || { echo "STOP: $2 is $have, $(basename "$PINS") says ${want:-nothing}"; exit 1; }
  chown "$BUILD_USER:$BUILD_GROUP" "$f"
}

# fetch_gh <owner/repository> <commit>: GitHub's archive of that commit, as <repository>-<commit>.tar.gz.
fetch_gh() { fetch_url "https://github.com/$1/archive/$2.tar.gz" "$(basename "$1")-$2.tar.gz"; }

# unpack_gh <owner/repository> <commit> <folder>: unpack that archive as <folder> (a path inside the donor),
# replacing the empty folder a git submodule leaves in its parent's archive.
unpack_gh() {
  local n tmp
  n=$(basename "$1"); tmp=$(dirname "$3")/.unpack-$n
  rm -rf "$C$3" "$C$tmp"; mkdir -p "$C$tmp"
  tar -C "$C$tmp" -xzf "$B/dl/$n-$2.tar.gz"
  mv "$C$tmp/$n-$2" "$C$3"; rmdir "$C$tmp"
}

# need_cmake: Kitware's CMake build (Debian 11's 3.18 is too old for these projects), pinned in the lock file
# like the sources; it only builds, nothing of it ships. Sets CMAKE to its path inside the donor.
CMAKE_VER=3.31.6
need_cmake() {
  local n=cmake-$CMAKE_VER-linux-x86_64.tar.gz
  fetch_url "https://github.com/Kitware/CMake/releases/download/v$CMAKE_VER/$n" "$n"
  CMAKE=/opt/cmake-$CMAKE_VER/bin/cmake
  if [ ! -x "$C$CMAKE" ]; then
    mkdir -p "$C/opt/cmake-$CMAKE_VER"; tar -C "$C/opt/cmake-$CMAKE_VER" --strip-components=1 -xzf "$B/dl/$n"
  fi
}

# stage_libs <program inside the donor>... -> <out lib folder> <debian-files list>: copy the libraries the
# programs need, except those left to the system (as for snes9x-nwa: the C library, the GPU stack, libX11
# and libxcb, audio servers, dbus), and list where each came from.
SKIP_LIBS='^(ld-linux|linux-vdso|libc\.so|libm\.so|libdl\.|libpthread\.|librt\.|libresolv\.|libnsl\.|libnss_|libutil\.|libgcc_s|libstdc\+\+|libGL\.|libGLdispatch|libGLX|libEGL|libOpenGL|libdrm|libgbm|libvulkan|libX11\.|libX11-xcb|libxcb\.so|libXau\.|libXdmcp\.|libasound|libpulse|libdbus|libsystemd|libudev)'
stage_libs() {
  local out=${@: -2:1} list=${@: -1} n=$(($# - 2)) lib base
  mkdir -p "$out"
  for p in "${@:1:$n}"; do inroot env LD_LIBRARY_PATH="$(dirname "$p")" ldd "$p"; done |
    awk '$2=="=>" && $3 ~ /^\// {print $3}' | sort -u | while read -r lib; do
    base=$(basename "$lib"); [[ $base =~ $SKIP_LIBS ]] && continue
    case "$lib" in /usr/*|/lib/*) ;; *) continue ;; esac        # (the project's own libraries are copied by hand)
    cp -aL "$C$lib" "$out/$base"; echo "$lib" >> "$list"
  done
}
