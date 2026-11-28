#!/bin/bash
# Run as root in WSL. Shows what the build has to work with for licences: top-level parts of the payload,
# licence files present upstream, and version strings inside the RetroArch cores.
. "$(dirname "$0")/env.sh"
B=$APBUILD
cd $B
echo "== dl"; ls -la dl | cut -c1-160
echo "== sha256 cores"; sha256sum dl/core-*.zip dl/bsnes_mercury_performance.zip dl/busybox-arm64.deb dl/sni*.tar.xz dl/retroarch-x64.7z dl/python.tar.gz dl/bizhawk.tar.gz dl/archipelago-src.tar.gz
echo "== stage top"; ls stage
echo "== payload top"; ls payload; ls payload/runtime 2>/dev/null | head -40
echo "== bizhawk licence-ish"; tar tzf dl/bizhawk.tar.gz | grep -iE 'licen|copying|notice|readme' | head -40
echo "== mono location"; find stage payload -maxdepth 4 -iname '*mono*' 2>/dev/null | head -20
echo "== mono licence-ish"; find stage -ipath '*mono*' \( -iname '*licen*' -o -iname 'COPYING*' -o -iname 'NOTICE*' \) 2>/dev/null | head
echo "== busybox deb"; mkdir -p /tmp/bb && cd /tmp/bb && rm -rf x && mkdir x && dpkg-deb -x $B/dl/busybox-arm64.deb x && find x -ipath '*doc*' | head; dpkg-deb -f $B/dl/busybox-arm64.deb Version
cd $B
echo "== retroarch doc"; find stage/retroarch -ipath '*doc*' | head
echo "== cores"; ls -la stage/retroarch/cores 2>/dev/null || find stage/retroarch -name '*_libretro.so' | head
for f in $(find stage/retroarch -name '*_libretro.so'); do
  echo "-- $f"; strings -n 6 "$f" | grep -iE '^(v?[0-9]+\.[0-9]+(\.[0-9]+)? [0-9a-f]{7,}|[0-9a-f]{7,40})$|GIT_VERSION|git[ _-]?(hash|rev|version)|r[0-9]+ [0-9a-f]{7}' | head -8
done
echo "== other runtime libs"; find payload stage -maxdepth 3 -type d \( -name 'lib' -o -name 'usr' -o -name 'rootfs' \) 2>/dev/null | head -20
echo "== stage sizes"; du -sh stage/* 2>/dev/null
