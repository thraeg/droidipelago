#!/bin/bash
# Run as root. Builds a Debian 11 (bullseye) x86-64 chroot with Mono 6.8 and BizHawk's runtime libraries
# (the packages are in donor-setup.sh, which build/Dockerfile uses too).
# Debian 11 is the base of Steam Linux Runtime "sniper", which DroidDeck uses for x86 Linux programs,
# so libraries harvested from here match the oldest C library the bundle will meet.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/../tools/env.sh"
C=$APCHROOT/bullseye
command -v debootstrap >/dev/null || { apt-get update -qq; apt-get install -y -qq debootstrap; }
if [ ! -x "$C/bin/bash" ]; then
  mkdir -p "$C"
  debootstrap --variant=minbase bullseye "$C" http://deb.debian.org/debian
fi
# Mono's package scripts need /proc (the test scripts mount it too, and leave it mounted).
mountpoint -q "$C/proc" || mount -t proc proc "$C/proc"
cp "$HERE/donor-setup.sh" "$C/root/setup.sh"
chroot "$C" /bin/bash /root/setup.sh 2>&1 | tail -6
