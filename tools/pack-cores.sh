#!/bin/bash
# Packs the RetroArch core zips pinned in build/cores.lock into dist/pinned-cores/ for attaching to a
# release (the libretro buildbot keeps no old builds). No user name goes into the archive.
. "$(dirname "$0")/env.sh"
mkdir -p "$H/dist/pinned-cores"
cd "$APBUILD/dl" || exit 1
tar --owner=0 --group=0 --numeric-owner -czf "$H/dist/pinned-cores/pinned-retroarch-cores.tar.gz" \
  $(grep -v '^#' "$H/build/cores.lock" | cut -d'|' -f1)
tar tzf "$H/dist/pinned-cores/pinned-retroarch-cores.tar.gz"
