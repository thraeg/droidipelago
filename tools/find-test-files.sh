#!/bin/bash
# Run as root in WSL. Lists the patch files, ROMs and apworlds available for tests.
. "$(dirname "$0")/env.sh"
B=$APBUILD
find $B /tmp $H/dist -maxdepth 4 \( -name '*.ap[a-z0-9]*' -o -name '*.gba' -o -name '*.sfc' -o -name '*.smc' -o -name '*.chd' -o -name '*.zip' -o -name '*.gb' -o -name '*.gbc' \) \
  -not -path '*/stage/*' -not -path '*/payload/*' -not -path '*/dl/*' -not -name '*.apsave' 2>/dev/null | xargs -d '\n' ls -la 2>/dev/null | cut -c24-220
echo; ls /opt/apchroot/clean/usr/bin/zenity 2>&1; ls /opt/apchroot/clean/root/.local/share/archipelago-android 2>/dev/null
