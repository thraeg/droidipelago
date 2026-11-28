#!/bin/bash
# Diagnostic: RetroArch alone under x86 translation (no SNI, no Archipelago client).
RT=/root/.local/share/archipelago-android/runtime; RA=$RT/retroarch
. "$(dirname "$0")/env.sh"
D=/root/.local/share/archipelago-android/${RA_TEST_NAME:-AP-SM-Test}/retroarch
export LD_LIBRARY_PATH="$RA/usr/lib:$RT/runtime/lib"
cd "$D"
"$RA/usr/bin/retroarch" -v --config "$D/retroarch.cfg" -L "$RA/cores/bsnes_mercury_performance_libretro.so" /opt/droiddeck-apps/cotm-test/files/game/*.sfc ${RA_EXTRA:-} > /root/ra-test.log 2>&1
echo "exit=$?" >> /root/ra-test.log
