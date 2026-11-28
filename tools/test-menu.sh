#!/bin/bash
# Run as root in WSL. Drives the in-game menu by itself in the clean chroot: opens it at frame 600, saves
# to slot 3, tries to load slot 2, then chooses "Pause emulation" (so the run ends by timeout, paused).
. "$(dirname "$0")/env.sh"
R=$APBUILD; H=$H
export EXTRA_ENV="AP_MENU_AUTOOPEN=600 AP_MENU_AUTOKEYS=${KEYS:-down,down,right,right,ok,down,left,ok,ok,up,up,ok}"
export TIMEOUT=${TIMEOUT:-75}
bash "$H/build/09-test-generic.sh" "$PATCH_TMC" \
  "$R/roms-in/Legend of Zelda, The - The Minish Cap (Europe) (En,Fr,De,Es,It).gba" 100000 \
  "$R/stage/archipelago/custom_worlds/tmc.apworld" | sed -n 1,3p
bash "$H/tools/chk-generic.sh" 2>/dev/null | sed -n '/^---- \/opt/,$p'
