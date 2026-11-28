#!/bin/bash
# Run as root in WSL. Reports the version each RetroArch core gives for itself, and which upstream licence
# files exist at the candidate addresses (HTTP status only).
. "$(dirname "$0")/env.sh"
B=$APBUILD; H=$H
python3 $H/tools/core-versions.py $B/stage/retroarch/cores/*.so 2>&1 | grep '|'
probe() { printf '%s %s\n' "$(curl -s -o /dev/null -w '%{http_code}' -L "$1")" "$1"; }
R=https://raw.githubusercontent.com
for u in TASEmulators/BizHawk/2.11.1/LICENSE \
  libretro/pcsx_rearmed/master/COPYING libretro/Genesis-Plus-GX/master/LICENSE.txt \
  JesseTG/melonds-ds/main/LICENSE libretro/mupen64plus-libretro-nx/develop/LICENSE \
  libretro/bsnes-mercury/master/COPYING libretro/bsnes-mercury/master/LICENSE libretro/bsnes-mercury/master/license \
  alttpo/sni/main/LICENSE; do probe $R/$u; done
C=/opt/apchroot/bullseye
ls $C/usr/share/doc/busybox-static/copyright $C/usr/share/doc/mono-runtime-sgen/copyright 2>&1
dpkg-deb --fsys-tarfile $B/dl/busybox-arm64.deb | tar t | grep -i copyright
grep -iE 'version|built|commit' $B/stage/retroarch/usr/share/doc/retroarch/* 2>/dev/null | head -5; ls $B/stage/retroarch/usr/share/doc/retroarch
$B/stage/python/bin/python3 -V
chroot $C dpkg-query -W -f='${Package} ${Version}\n' mono-runtime-sgen libgdiplus liblua5.4-0 libopenal1 busybox-static 2>&1
