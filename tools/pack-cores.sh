#!/bin/bash
# Packs the RetroArch core zips pinned in build/cores.lock into dist/pinned-cores/ for attaching to a
# release (the libretro buildbot keeps no old builds). No user name goes into the archive.
# DIST= another output folder (build/build.sh uses this inside the container).
. "$(dirname "$0")/env.sh"
DIST=${DIST:-$H/dist}
mkdir -p "$DIST/pinned-cores"
cd "$APBUILD/dl" || exit 1
tar --owner=0 --group=0 --numeric-owner --sort=name -czf "$DIST/pinned-cores/pinned-retroarch-cores.tar.gz" \
  $(grep -v '^#' "$H/build/cores.lock" | cut -d'|' -f1)
tar tzf "$DIST/pinned-cores/pinned-retroarch-cores.tar.gz"
