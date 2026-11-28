#!/bin/bash
# Run as root in WSL after 09-test-generic.sh: shows what the last generic test left behind.
C=/opt/apchroot/clean
. "$(dirname "$0")/env.sh"
Z=$APBUILD/payload/zip/Droidipelago
echo "---- download folder"; ls "$Z"
echo "---- program (ELF) files in it (must be none)"
find "$Z" -type f | while read -r f; do [ "$(head -c4 "$f" | tail -c3)" = ELF ] && echo "ELF: $f"; done
for D in "$C"/root/.local/share/archipelago-android/*/; do
  case "$D" in */runtime/) continue ;; esac
  echo "---- $D"
  grep -h "Lua\|apmenu\|rror" "$D/logs/emuhawk.log" 2>/dev/null | cut -c1-200 | tail -${TAILN:-8}
  grep -h "RetroArch settings\|menu_toggle\|pause_toggle" "$D/logs/launcher.log" "$D/retroarch/retroarch.cfg" 2>/dev/null
  cat "$D/retroarch/imported.cfg" 2>/dev/null
  find "$D/bizhawk" "$D/retroarch/states" -type f \( -name "*State*" -o -name "*.state*" \) 2>/dev/null
done
