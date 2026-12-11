#!/bin/bash
# Downloads the upstream pieces into $APBUILD/dl (default ~/apbuild/dl; run inside WSL / Linux x86-64 or the
# build container). Every download is pinned: a version here and the sha256 of the file. A file that is
# missing or differs is fetched again and checked; the build stops if it still differs.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/../tools/env.sh"
mkdir -p "$APBUILD/dl" && cd "$APBUILD/dl"

BIZHAWK_VER=2.11.1
AP_VER=0.6.8
SNI_VER=v0.0.103
RA_VER=1.22.2
PBS_REL=20261124; PBS_PY=3.12.16          # python-build-standalone release and the CPython it carries
BUSYBOX_DEB=busybox-static_1.38.0-3+b2_arm64.deb

# fetch <file> <sha256> <url> [fallback url]
fetch() {
  local f=$1 want=$2; shift 2
  [ -s "$f" ] && [ "$(sha256sum "$f" | cut -d' ' -f1)" = "$want" ] && return 0
  for url in "$@"; do
    echo "download: $f"
    curl -fsSL --retry 3 -o "$f.part" "$url" || { echo "  failed: $url"; continue; }
    local got; got=$(sha256sum "$f.part" | cut -d' ' -f1)
    if [ "$got" = "$want" ]; then mv "$f.part" "$f"; return 0; fi
    echo "  $url gave a file with sha256 $got, expected $want"
  done
  rm -f "$f.part"
  echo "STOP: could not get the pinned $f. If upstream changed it on purpose, update the version and checksum in build/01-download.sh."
  exit 1
}

fetch bizhawk.tar.gz 38c9c12287e337a0a6923fd527767c853457d61d71e7d8ad1a772d64ce8bc93f \
  "https://github.com/TASEmulators/BizHawk/releases/download/$BIZHAWK_VER/BizHawk-$BIZHAWK_VER-linux-x64.tar.gz"
fetch archipelago-src.tar.gz 2e957e6cd466d311a3db05f71d4a7525c71858ddfe0eebb7465380a1fa80c3ff \
  "https://github.com/ArchipelagoMW/Archipelago/archive/refs/tags/$AP_VER.tar.gz"
fetch python.tar.gz 6774c7f49ee21c1723f7ac91961a5bf9f3ee3ae6e4d82ff58bd358958b546461 \
  "https://github.com/astral-sh/python-build-standalone/releases/download/$PBS_REL/cpython-$PBS_PY%2B$PBS_REL-x86_64-unknown-linux-gnu-install_only.tar.gz"

# Randomizer libraries that two core games need and Archipelago installs only on demand: Secret of Evermore
# (pyevermizer, a small compiled wheel) and Zillion (zilliandomizer, pure Python, at the commit Archipelago
# 0.6.8's Zillion world names). 02-stage.sh installs them; without them those worlds do not load.
PYEVERMIZER_WHL=pyevermizer-0.50.1-cp312-cp312-manylinux_2_5_x86_64.manylinux1_x86_64.manylinux_2_17_x86_64.manylinux2014_x86_64.whl
ZILLIANDOMIZER_COMMIT=96d9a20f8278cee64bb4db859fbd874e0f332d36
fetch "$PYEVERMIZER_WHL" 569b98352fc6e1fae85a8c2ee3f2e61276762bc158ac5b7e07a476ee0f9e2617   "https://files.pythonhosted.org/packages/38/97/09ead143c1da930a6aa2d7d718d22dd66a17fbed9fc7ed85a3f7c645f0ae/$PYEVERMIZER_WHL"
fetch zilliandomizer.zip 622fd834fede48198b38eb5d01585f68fdf96967e5152e986db4dc42864b5e93   "https://github.com/beauxq/zilliandomizer/archive/$ZILLIANDOMIZER_COMMIT.zip"
# KivyMD, which Archipelago's requirements.txt takes from git at this commit: as a checked tarball instead, since
# pip installs nothing from git with --require-hashes (02-stage.sh).
KIVYMD_COMMIT=5ff9d0de78260383fae0737716879781257155a8
fetch kivymd.tar.gz c4149f0bcfe07c4871b684d30d3cd0051e1495f65de734ea83f56e6878e18cc1   "https://codeload.github.com/kivymd/KivyMD/tar.gz/$KIVYMD_COMMIT"

# SNI (for SNES games): the manylinux build needs only the C library.
fetch sni.tar.xz 9554bb60ab2d0c370d770d1db2ffa4fa517c4ec72ece15b563172f9dabd76514 \
  "https://github.com/alttpo/sni/releases/download/$SNI_VER/sni-$SNI_VER-manylinux_2_28-amd64.tar.xz"

# ARM builds of the two helpers that run natively on a handheld: SNI and a static busybox. Debian drops old
# package versions from its pool, so snapshot.debian.org (by the file's sha1) is the fallback.
fetch sni-arm64.tar.xz 6f3f7bc09f1db8dbdbb0b6febc26f5d3f3ab2a1201e9457650b754f54e748caf \
  "https://github.com/alttpo/sni/releases/download/$SNI_VER/sni-$SNI_VER-linux-arm64-notray.tar.xz"
fetch busybox-arm64.deb 1b094307f3d13b2b15841cf42ba2c8610e8f9b7fa1fbe141f762442e609bc89e \
  "https://deb.debian.org/debian/pool/main/b/busybox/${BUSYBOX_DEB/+/%2B}" \
  "https://snapshot.debian.org/file/c99d4c901afdd11d2e87927bf48250dcb7bf54fc"

# RetroArch (for SNES games and the bridge).
fetch retroarch-x64.7z 7d62da9a21397d6e1b9490785cedbeafd262781b50115076736fbe8a77ef30e9 \
  "https://buildbot.libretro.com/stable/$RA_VER/linux/x86_64/RetroArch.7z"

# RetroArch cores: the buildbot only has "latest nightly", so they are pinned by checksum in cores.lock and the
# pinned zips are attached to a release (the "# pinned zips:" line in cores.lock gives the address). A missing
# core is taken from there; with UPDATE_CORES=1 from the buildbot's latest build instead, to move to a new one.
core_url() {  # zip name in cores.lock -> buildbot address
  case "$1" in
    bsnes_mercury_performance.zip) echo "https://buildbot.libretro.com/nightly/linux/x86_64/latest/bsnes_mercury_performance_libretro.so.zip" ;;
    core-*.zip) local c=${1#core-}; echo "https://buildbot.libretro.com/nightly/linux/x86_64/latest/${c%.zip}_libretro.so.zip" ;;
  esac
}
LOCKED=$(grep -v '^#' "$HERE/cores.lock" | cut -d'|' -f1,2 | tr -d ' ')
missing=0
for l in $LOCKED; do
  z=${l%%|*}; want=${l#*|}
  [ -s "$z" ] && [ "$(sha256sum "$z" | cut -d' ' -f1)" = "$want" ] || missing=1
done
if [ "$missing" = 1 ] && [ "${UPDATE_CORES:-0}" != 1 ]; then
  # PINNED_CORES_URL= overrides the address in cores.lock (a fork's own release, or a local file:// copy).
  PINNED_CORES_URL=${PINNED_CORES_URL:-$(sed -n 's/^# pinned zips: *\([^ ]*\).*/\1/p' "$HERE/cores.lock" | head -1)}
  if [ -n "$PINNED_CORES_URL" ]; then
    echo "download: pinned cores from $PINNED_CORES_URL"
    curl -fsSL --retry 3 -o pinned-cores.tar.gz "$PINNED_CORES_URL" && tar xzf pinned-cores.tar.gz $(echo "$LOCKED" | cut -d'|' -f1) || echo "  could not get the pinned cores"
    rm -f pinned-cores.tar.gz
  fi
fi
for l in $LOCKED; do
  z=${l%%|*}; want=${l#*|}
  [ -s "$z" ] || { echo "download: $z (buildbot latest)"; curl -fsSL --retry 3 -o "$z" "$(core_url "$z")"; }
  got=$(sha256sum "$z" | cut -d' ' -f1)
  if [ "$got" != "$want" ]; then
    if [ "${UPDATE_CORES:-0}" = 1 ]; then echo "cores.lock: new checksum for $z: $got  (version: run tools/core-versions.py on the unpacked core)"
    else echo "STOP: $z is not the build pinned in cores.lock (got $got). Restore the pinned zip (PINNED_CORES_URL= a release's pinned-retroarch-cores.tar.gz), or see cores.lock for how to move to a newer build."; exit 1; fi
  fi
done
ls -la
