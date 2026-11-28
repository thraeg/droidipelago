#!/bin/bash
# Downloads the three upstream pieces into ~/apbuild/dl (run inside WSL / Linux x86-64).
set -euo pipefail
mkdir -p ~/apbuild/dl && cd ~/apbuild/dl

BIZHAWK_VER=2.11.1
AP_VER=0.6.8

[ -s bizhawk.tar.gz ] || curl -fsSL -o bizhawk.tar.gz \
  "https://github.com/TASEmulators/BizHawk/releases/download/$BIZHAWK_VER/BizHawk-$BIZHAWK_VER-linux-x64.tar.gz"
[ -s archipelago-src.tar.gz ] || curl -fsSL -o archipelago-src.tar.gz \
  "https://github.com/ArchipelagoMW/Archipelago/archive/refs/tags/$AP_VER.tar.gz"

# SNI (for SNES games): the manylinux build needs only the C library.
SNI_VER=v0.0.103
[ -s sni.tar.xz ] && tar tf sni.tar.xz | grep -q libdbusmenu || curl -fsSL -o sni.tar.xz   "https://github.com/alttpo/sni/releases/download/$SNI_VER/sni-$SNI_VER-manylinux_2_28-amd64.tar.xz"

# ARM builds of the two helpers that run natively on a handheld: SNI and a static busybox.
[ -s sni-arm64.tar.xz ] || curl -fsSL -o sni-arm64.tar.xz "https://github.com/alttpo/sni/releases/download/$SNI_VER/sni-$SNI_VER-linux-arm64-notray.tar.xz"
if [ ! -s busybox-arm64.deb ]; then
  BBDEB=$(curl -fsSL "https://deb.debian.org/debian/pool/main/b/busybox/" | grep -o 'busybox-static_1\.3[0-9][^"]*_arm64\.deb' | sort -V | tail -1)
  curl -fsSL -o busybox-arm64.deb "https://deb.debian.org/debian/pool/main/b/busybox/$BBDEB"
fi

# RetroArch (for SNES games) and the SNES core Archipelago's SNES clients require.
RA_VER=1.22.2
[ -s retroarch-x64.7z ] || curl -fsSL -o retroarch-x64.7z "https://buildbot.libretro.com/stable/$RA_VER/linux/x86_64/RetroArch.7z"
[ -s bsnes_mercury_performance.zip ] || curl -fsSL -o bsnes_mercury_performance.zip "https://buildbot.libretro.com/nightly/linux/x86_64/latest/bsnes_mercury_performance_libretro.so.zip"
# Cores for the systems played through the bridge (PlayStation, Genesis, DS, N64).
for core in pcsx_rearmed genesis_plus_gx melondsds mupen64plus_next; do
  [ -s "core-$core.zip" ] || curl -fsSL -o "core-$core.zip" "https://buildbot.libretro.com/nightly/linux/x86_64/latest/${core}_libretro.so.zip"
done

# The buildbot only has "latest", so the cores are pinned by checksum in cores.lock (see that file).
HERE=$(cd "$(dirname "$0")" && pwd)
grep -v '^#' "$HERE/cores.lock" | while IFS='|' read -r z want rest; do
  z=$(echo $z); want=$(echo $want); [ -n "$z" ] || continue
  got=$(sha256sum "$z" | cut -d' ' -f1)
  if [ "$got" != "$want" ]; then
    if [ "${UPDATE_CORES:-0}" = 1 ]; then echo "cores.lock: new checksum for $z: $got  (version: run tools/core-versions.py on the unpacked core)"
    else echo "STOP: $z is not the build pinned in cores.lock (got $got). Restore the pinned zip, or see cores.lock for how to move to a newer build."; exit 1; fi
  fi
done

if [ ! -s python.tar.gz ]; then
  PBS=$(curl -fsSL https://api.github.com/repos/astral-sh/python-build-standalone/releases/latest |
    python3 -c '
import sys, json
d = json.load(sys.stdin)
for a in d["assets"]:
    n = a["name"]
    if n.startswith("cpython-3.12") and n.endswith("x86_64-unknown-linux-gnu-install_only.tar.gz"):
        print(a["browser_download_url"]); break
')
  echo "python: $PBS"
  curl -fsSL -o python.tar.gz "$PBS"
fi
ls -la
sha256sum bizhawk.tar.gz archipelago-src.tar.gz python.tar.gz
