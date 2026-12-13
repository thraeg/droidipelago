#!/bin/bash
# Builds Droidipelago.zip from a fresh clone with one command, then checks and tests it.
#
# usage: bash build/build.sh [--docker | --chroot | --here] [--no-test] [--ref <earlier Droidipelago.zip>]
#
#   --docker  (the default when Docker works) builds in a Debian 11 container from build/Dockerfile. Needs only
#             Docker. Downloads and staging are kept in the Docker volume "droidipelago-apbuild" between runs
#             (APBUILD_VOLUME= another volume name, or an absolute folder to bind instead).
#   --chroot  the WSL / Linux path, run with sudo: Debian 11 chroots under $APCHROOT (default /opt/apchroot) and
#             the build folder $APBUILD (default ~/apbuild of the user running sudo), both made if missing.
#   --here    inside a Debian 11 x86-64 system with build/donor-setup.sh applied (--docker runs this inside
#             the container; it builds and checks, the tests are started from outside).
#   --no-test skip tools/test-norom.sh.   --ref  also compare the file list with an earlier zip.
#
# Output in DIST (default dist/): Droidipelago.zip, the same without the PC games (Droidipelago-core.zip) and without
# the emulators too (Droidipelago-minimal.zip), payload.id (one id for the whole runtime), layers.txt (the
# runtime's layers and their ids, build/layers.py), unzipped/Droidipelago,
# pinned-cores/pinned-retroarch-cores.tar.gz, poptracker-sources/, snes9x-sources/, meritous-sources/,
# apdoom-sources/, v6ap-sources/ and aquaria-sources/ (the source of the parts built here, which go with each
# release), messages-norom/ (the test cases' screen pictures).
# Checks: tools/test-game-routes.py --strict (the routing table agrees with the launcher's case branches),
# tools/check-zip.py (layout, no programs outside the layer archives), tools/test-readconf.sh (settings
# read as data), tools/test-arrival.sh (which game is the newest), tools/test-savesync.sh (save copying),
# tools/check-private.sh on the tracked files and on the built payload, tools/test-norom.sh in a clean Debian 11
# system. Exit code non-zero on any failure. The pinned inputs are in build/01-download.sh,
# build/cores.lock and build/python-constraints.txt.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/../tools/env.sh"
MODE=; TEST=1; REF=
while [ $# -gt 0 ]; do
  case "$1" in
    --docker|--chroot|--here) MODE=${1#--} ;;
    --no-test) TEST=0 ;;
    --ref) REF=$(readlink -f "$2"); shift ;;
    *) echo "unknown option $1 (see the top of build/build.sh)"; exit 2 ;;
  esac
  shift
done
if [ -z "$MODE" ]; then
  if docker info >/dev/null 2>&1; then MODE=docker
  elif [ "$(id -u)" = 0 ]; then MODE=chroot
  else echo "Docker is not running here. Start it, or on WSL / Linux run: sudo bash build/build.sh --chroot"; exit 2; fi
fi
DIST=${DIST:-$H/dist}
mkdir -p "$DIST"
step() { echo; echo "######## $*"; }

# Optional: where to take missing pinned RetroArch cores from instead of the address in cores.lock.
export PINNED_CORES_URL=${PINNED_CORES_URL:-}
# Optional: the release tag this build is for (CI sets it on a tag), written to runtime/release.txt for players.
export DROIDIPELAGO_RELEASE=${DROIDIPELAGO_RELEASE:-}

# After 05-runtime.sh: copy the download out, unpack a copy for the tests, pack the pinned cores, check.
export_and_check() {
  step "output in $DIST"
  cp "$APBUILD/payload/Droidipelago.zip" "$APBUILD/payload/payload.id" "$APBUILD/payload/layers/layers.txt" "$DIST/"
  rm -rf "$DIST/unzipped"; mkdir -p "$DIST/unzipped"
  python3 -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$DIST/Droidipelago.zip" "$DIST/unzipped"
  DIST=$DIST bash "$H/tools/pack-cores.sh" >/dev/null
  # PopTracker is GPL and built with changes (04b-poptracker.sh): its source and SDL's go with every release.
  rm -rf "$DIST/poptracker-sources"; mkdir -p "$DIST/poptracker-sources"
  grep -v '^#' "$HERE/poptracker.lock" | awk 'NF {print $1}' | while read -r f; do cp "$APBUILD/dl/$f" "$DIST/poptracker-sources/"; done
  # snes9x-nwa is built from source and has LGPL and GPL parts compiled in (04c-snes9x.sh): its source too.
  rm -rf "$DIST/snes9x-sources"; mkdir -p "$DIST/snes9x-sources"
  grep -v '^#' "$HERE/snes9x.lock" | awk 'NF {print $1}' | while read -r f; do cp "$APBUILD/dl/$f" "$DIST/snes9x-sources/"; done
  # Meritous is GPL-3.0 and built with patches (04e-meritous.sh): its source tarballs and the patches too.
  rm -rf "$DIST/meritous-sources"; mkdir -p "$DIST/meritous-sources"
  grep -v '^#' "$HERE/meritous.lock" | awk 'NF {print $1}' | while read -r f; do cp "$APBUILD/dl/$f" "$DIST/meritous-sources/"; done
  tar -C "$HERE/patches" -czf "$DIST/meritous-sources/meritous-ap-droidipelago-patches.tar.gz" meritous-ap
  # APDOOM is GPL and built with a patch (04f-apdoom.sh): its source tarballs and the patch too (not the CMake).
  rm -rf "$DIST/apdoom-sources"; mkdir -p "$DIST/apdoom-sources"
  grep -v '^#' "$HERE/apdoom.lock" | awk 'NF && $1 !~ /^cmake-/ {print $1}' | while read -r f; do cp "$APBUILD/dl/$f" "$DIST/apdoom-sources/"; done
  tar -C "$HERE/patches" -czf "$DIST/apdoom-sources/apdoom-droidipelago-patches.tar.gz" apdoom
  # V6AP has an LGPL part (its APCpp) and the Aquaria randomizer is GPL (04g-v6ap.sh, 04h-aquaria.sh): their
  # source tarballs too (not the CMake).
  for g in v6ap aquaria; do
    rm -rf "$DIST/$g-sources"; mkdir -p "$DIST/$g-sources"
    grep -v '^#' "$HERE/$g.lock" | awk 'NF && $1 !~ /^cmake-/ {print $1}' | while read -r f; do cp "$APBUILD/dl/$f" "$DIST/$g-sources/"; done
  done
  ls -la "$DIST/Droidipelago.zip" "$DIST/pinned-cores/pinned-retroarch-cores.tar.gz"; echo "runtime id $(cat "$DIST/payload.id")"; grep -v '^#' "$DIST/layers.txt"
  step "game routing table agrees with the launcher"
  python3 "$H/tools/test-game-routes.py" --strict
  step "check the zip"
  python3 "$H/tools/check-zip.py" "$DIST/Droidipelago.zip" ${REF:+"$REF"}
  step "the smaller downloads (without the PC games, and without the emulators too)"
  for w in core minimal; do
    python3 "$HERE/layers.py" $w "$DIST/Droidipelago.zip" "$DIST/Droidipelago-$w.zip"
    python3 "$H/tools/check-zip.py" --$w "$DIST/Droidipelago-$w.zip"
  done
  step "ROM matching (no ROM needed)"
  python3 "$H/tools/test-rom-match.py"
  step "save copying (no ROM needed)"
  bash "$H/tools/test-savesync.sh" "$H/build/files/savesync.sh"
  step "settings reading (no ROM needed)"
  bash "$H/tools/test-readconf.sh" "$H/build/files/readconf.sh"
  step "the newest game, by when it arrived (no ROM needed)"
  bash "$H/tools/test-arrival.sh" "$H/build/files/launch.sh"
  # With the runtime's own Python (the bridge needs 3.10 or newer; Debian 11's is 3.9).
  step "the bridge against a fake RetroArch (no emulator needed)"
  "$APBUILD/stage/python/bin/python3" "$H/tools/test-bridge.py"
  step "the Dolphin module stand-in against a fake GDB stub (no emulator needed)"
  "$APBUILD/stage/python/bin/python3" "$H/bridge/test_native_probes.py"
  step "making and finding GameCube discs, on made-up worlds and discs"
  "$APBUILD/stage/python/bin/python3" "$H/tools/test-gamecube.py"
  step "3DS games: making, installing and watching a mod, on made-up games"
  "$APBUILD/stage/python/bin/python3" "$H/tools/test-azahar.py"
  step "the Python helpers on made-up inputs"
  "$APBUILD/stage/python/bin/python3" "$H/tools/test-helpers.py"
  step "game recipes: the reader, the shipped ones, and a made-up game"
  "$APBUILD/stage/python/bin/python3" "$H/tools/test-recipes.py"
  step "check the payload for personal details"
  bash "$H/tools/check-private.sh" "$APBUILD/payload/tree" "$APBUILD/payload/zip"
}

check_tracked() {
  step "check the tracked files for personal details"
  if git -C "$H" rev-parse --show-toplevel >/dev/null 2>&1; then bash "$H/tools/check-private.sh" --tracked
  else echo "WARNING: git cannot read this checkout here (a worktree made on Windows?); run tools/check-private.sh --tracked where it can."; fi
}

case "$MODE" in
here)
  export DONOR=
  step "download (pinned)";   bash "$HERE/01-download.sh"
  step "stage";               bash "$HERE/02-stage.sh"
  step "PopTracker (pinned)"; bash "$HERE/04b-poptracker.sh"
  step "snes9x-nwa (pinned)"; bash "$HERE/04c-snes9x.sh"
  step "SoE client (pinned)"; bash "$HERE/04d-soeclient.sh"
  step "Meritous (pinned)";   bash "$HERE/04e-meritous.sh"
  step "APDOOM (pinned)";     bash "$HERE/04f-apdoom.sh"
  step "V6AP (pinned)";       bash "$HERE/04g-v6ap.sh"
  step "Aquaria (pinned)";    bash "$HERE/04h-aquaria.sh"
  step "runtime and zip";     bash "$HERE/05-runtime.sh"
  export_and_check
  ;;

docker)
  check_tracked
  # Docker on Windows (Git Bash) wants Windows paths and no MSYS path rewriting.
  HM=$H; DM=$DIST
  if command -v cygpath >/dev/null 2>&1; then export MSYS_NO_PATHCONV=1; HM=$(cygpath -m "$H"); DM=$(cygpath -m "$DIST"); fi
  VOL=${APBUILD_VOLUME:-droidipelago-apbuild}
  step "container images (several minutes the first time)"
  # Quiet when it works; on failure show the end of Docker's output, which says which command failed and why.
  IMGLOG=$(mktemp)
  for t in build clean xvfb; do
    docker build --progress=plain --target $t -t droidipelago-$t -f "$HM/build/Dockerfile" "$HM/build" >"$IMGLOG" 2>&1 \
      || { echo "STOP: building the $t image failed; the end of Docker's output:"; tail -n 80 "$IMGLOG"; rm -f "$IMGLOG"; exit 1; }
  done
  rm -f "$IMGLOG"
  docker images --format '{{.Repository}} {{.ID}} {{.CreatedSince}}' | grep '^droidipelago-'
  [ -n "$REF" ] && cp "$REF" "$DIST/ref.zip"
  docker run --rm -v "$HM:/src:ro" -v "$VOL:/apbuild" -v "$DM:/dist" -e APBUILD=/apbuild -e DIST=/dist \
    -e PINNED_CORES_URL -e PRIVATE_PATTERNS -e DROIDIPELAGO_RELEASE droidipelago-build bash /src/build/build.sh --here ${REF:+--ref /dist/ref.zip} || exit 1
  rm -f "$DIST/ref.zip"
  if [ "$TEST" = 1 ]; then
    step "no-ROM failure cases in the clean container"
    docker rm -f droidipelago-xvfb >/dev/null 2>&1 || true
    docker run -d --rm --name droidipelago-xvfb -v droidipelago-x11:/tmp/.X11-unix droidipelago-xvfb >/dev/null
    rm -rf "$DIST/messages-norom"
    set +e
    docker run --rm -v "$HM:/src:ro" -v "$DM:/dist" -v droidipelago-x11:/tmp/.X11-unix -e DISPLAY=:0 -e REQUIRE_DISPLAY=1 \
      droidipelago-clean bash /src/tools/test-norom.sh /dist/unzipped/Droidipelago /dist/messages-norom
    RC=$?
    set -e
    docker stop droidipelago-xvfb >/dev/null 2>&1 || true
    [ "$RC" = 0 ] || exit 1
  fi
  ;;

chroot)
  [ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 2; }
  # One chroot build at a time on this machine. Two at once break each other even with separate build folders:
  # they share the donor system's work folders (04b-poptracker.sh's /tmp/ptbuild) and the clean system's test
  # folders (/root/Storage, /root/test-norom.sh). A second build waits here for the first to finish.
  mkdir -p "$APCHROOT"; exec 9> "$APCHROOT/.build.lock"
  flock -n 9 || { echo "== another chroot build is running on this machine; waiting for it to finish"; flock 9; }
  check_tracked
  DONOR=${DONOR:-$APCHROOT/bullseye}; export DONOR
  step "Debian 11 library donor ($DONOR)"
  bash "$HERE/04-chroot.sh"
  # Download and stage as the user who ran sudo, so the build folder stays theirs.
  AS=(); if [ -n "${SUDO_USER:-}" ]; then mkdir -p "$APBUILD"; chown "$SUDO_USER:" "$APBUILD"; AS=(sudo -u "$SUDO_USER" env APBUILD="$APBUILD" PINNED_CORES_URL="$PINNED_CORES_URL"); fi
  step "download (pinned)";   "${AS[@]}" bash "$HERE/01-download.sh"
  step "stage";               "${AS[@]}" bash "$HERE/02-stage.sh"
  step "PopTracker (pinned)"; bash "$HERE/04b-poptracker.sh"
  step "snes9x-nwa (pinned)"; bash "$HERE/04c-snes9x.sh"
  step "SoE client (pinned)"; bash "$HERE/04d-soeclient.sh"
  step "Meritous (pinned)";   bash "$HERE/04e-meritous.sh"
  step "APDOOM (pinned)";     bash "$HERE/04f-apdoom.sh"
  step "V6AP (pinned)";       bash "$HERE/04g-v6ap.sh"
  step "Aquaria (pinned)";    bash "$HERE/04h-aquaria.sh"
  step "runtime and zip";     bash "$HERE/05-runtime.sh"
  export_and_check
  if [ "$TEST" = 1 ]; then
    step "no-ROM failure cases in the clean chroot"
    C=$APCHROOT/clean
    if [ ! -x "$C/bin/bash" ]; then
      mkdir -p "$C"; debootstrap --variant=minbase bullseye "$C" http://deb.debian.org/debian >/dev/null
      cp "$HERE/clean-setup.sh" "$C/root/clean-setup.sh"; chroot "$C" bash /root/clean-setup.sh
    fi
    mountpoint -q "$C/proc" || mount -t proc proc "$C/proc"
    # rslave: unmounting this copy later must not unmount WSL's own /dev/pts and friends (see AGENTS.md).
    mountpoint -q "$C/dev" || { mount --rbind /dev "$C/dev"; mount --make-rslave "$C/dev"; }
    # The messages go to a virtual display: Xvfb run in the donor system (so that the display server's
    # libraries stay out of the clean one), its socket folder shown to the clean system. WSLg's own display
    # would pop every message up on the desktop.
    XS=$C/tmp/.X11-unix; mkdir -p "$XS"
    mountpoint -q "$XS" && umount "$XS"
    [ -x "$DONOR/usr/bin/Xvfb" ] || chroot "$DONOR" bash -c 'apt-get install -y -qq --no-install-recommends xvfb' >/dev/null 2>&1 || true
    mkdir -p "$DONOR/tmp/.X11-unix"; chmod 1777 "$DONOR/tmp/.X11-unix"; rm -f "$DONOR/tmp/.X99-lock" "$DONOR/tmp/.X11-unix/X99"
    chroot "$DONOR" Xvfb :99 -screen 0 1280x720x24 -nolisten tcp >/dev/null 2>&1 &
    XPID=$!
    for _ in $(seq 50); do [ -S "$DONOR/tmp/.X11-unix/X99" ] && break; sleep 0.2; done
    RD=0
    if [ -S "$DONOR/tmp/.X11-unix/X99" ]; then mount --bind "$DONOR/tmp/.X11-unix" "$XS"; RD=1
    else echo "!! no virtual display (Xvfb in $DONOR did not start): messages are checked in the logs only"; fi
    rm -rf "$C/root/norom-src" "$C/root/norom-pics"; cp -r "$DIST/unzipped/Droidipelago" "$C/root/norom-src"
    cp "$H/tools/test-norom.sh" "$C/root/test-norom.sh"
    set +e
    # In a PID namespace of its own: the chroot shares WSL's process list, and the launcher's start-up check
    # would otherwise stop the programs of another build or test running in WSL at the same time (and they
    # these). test-norom.sh also takes a lock, for two runs in this same chroot.
    ISO=(); command -v unshare >/dev/null 2>&1 && ISO=(unshare --pid --fork --mount-proc="$C/proc")
    "${ISO[@]}" chroot "$C" env DISPLAY=:99 REQUIRE_DISPLAY=$RD HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin bash /root/test-norom.sh /root/norom-src /root/norom-pics
    RC=$?
    mountpoint -q "$XS" && umount "$XS"
    kill "$XPID" 2>/dev/null; wait "$XPID" 2>/dev/null
    set -e
    rm -rf "$DIST/messages-norom"; cp -r "$C/root/norom-pics" "$DIST/messages-norom" 2>/dev/null || true
    [ -n "${SUDO_USER:-}" ] && chown -R "$SUDO_USER:" "$DIST"
    [ "$RC" = 0 ] || exit 1
  fi
  ;;
esac
step "done: $DIST/Droidipelago.zip, runtime id $(cat "$DIST/payload.id")"
