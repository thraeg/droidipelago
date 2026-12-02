#!/bin/bash
# Installs, in a Debian 11 (bullseye) x86-64 system, the packages the download's libraries and Mono are copied
# from: Debian's Mono 6.8 and BizHawk's and RetroArch's runtime libraries. Run inside the chroot made by
# 04-chroot.sh, or as a step of build/Dockerfile.
#
# Mono is Debian 11's own 6.8.0.105, the version every build so far shipped and was tested with on handhelds.
# (An earlier version of this script tried the Mono project's repository for 6.12 first; apt rejected that
# repository's key, and the script quietly fell back to Debian's package.) Moving to another Mono needs
# testing BizHawk on a handheld first.
set -e
export DEBIAN_FRONTEND=noninteractive
grep -q '^11' /etc/debian_version || { echo "STOP: this needs Debian 11 (bullseye), found $(cat /etc/debian_version)"; exit 1; }
dpkg --configure -a          # finish anything an interrupted earlier run left half installed
apt-get update -qq
apt-get install -y -qq --no-install-recommends ca-certificates curl
apt-get install -y -qq --no-install-recommends mono-complete libgdiplus liblua5.4-0 lsb-release procps \
  libgl1 libegl1 libx11-6 libxrandr2 libxi6 libxcursor1 libxinerama1 libopenal1 libasound2 libpulse0 \
  fontconfig fonts-dejavu-core libgtk2.0-0 libjack-jackd2-0 busybox-static
mono --version | head -1
mono --version | grep -q 'version 6\.8\.' || { echo "STOP: expected Debian's Mono 6.8"; exit 1; }
