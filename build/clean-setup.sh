#!/bin/bash
# Makes a fresh Debian 11 (bullseye) x86-64 system look like what DroidDeck gives a script: no Mono, Python or
# BizHawk libraries, only the X11, GL and audio client libraries a device session has. Used for the clean test
# chroot (build/build.sh --chroot, then 09-test-generic.sh and the manual tests) and the clean test container
# (build/build.sh, tools/test-norom.sh).
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends \
  libx11-6 libxext6 libxrandr2 libxi6 libxcursor1 libxinerama1 libxrender1 libxfixes3 libxss1 libxxf86vm1 libgl1 libegl1 libgl1-mesa-dri \
  libasound2 libpulse0 libudev1 libdbus-1-3 fontconfig fonts-dejavu-core >/dev/null 2>&1
