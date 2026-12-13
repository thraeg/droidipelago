#!/bin/bash
# Run as root. Builds the game-independent runtime payload once:
#   BizHawk + Archipelago + relocatable Python + Mono + the x86-64 libraries they need.
# Output: ~/apbuild/payload/{layers/,payload.id,Droidipelago.zip,tree/}: the runtime tree, packed into
# one archive per layer by build/layers.py (layers/layers.txt names them; payload.id is the start of that
# file's sha256, one id for the whole runtime).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$(dirname "$0")/../tools/env.sh"
# C: the Debian 11 library donor, a chroot (WSL path) or, when DONOR is empty, this system (build container).
C=$DONOR; B=$APBUILD; S=$B/stage; OUT=$B/payload/tree
inroot() { if [ -n "$C" ]; then chroot "$C" "$@"; else "$@"; fi; }
if [ -n "$C" ]; then [ -x "$C/usr/bin/mono-sgen" ] || { echo "STOP: no Mono in $C: run build/04-chroot.sh first"; exit 1; }
else grep -q '^11' /etc/debian_version 2>/dev/null && [ -x /usr/bin/mono-sgen ] || { echo "STOP: DONOR is empty but this is not Debian 11 with build/donor-setup.sh applied"; exit 1; }; fi
rm -rf "$B/payload"; mkdir -p "$OUT"/{runtime/lib,runtime/mono/bin,runtime/mono/lib/mono,runtime/mono/etc}
DEBLIBS=$B/payload/debian-files.txt; : > "$DEBLIBS"     # every file copied out of the Debian build root (for the licence notices)

echo "== BizHawk"
cp -a "$S"/bizhawk/*/ "$OUT/bizhawk"
V=$(ls "$S/bizhawk" | head -1); V=${V#BizHawk-}; echo "${V%%-*}" > "$OUT/bizhawk/.version"
rm -rf "$OUT"/bizhawk/config.ini "$OUT"/bizhawk/EmuHawkMono_last*.txt "$OUT"/bizhawk/dll/*.pdb "$OUT"/bizhawk/GBA/State "$OUT"/bizhawk/GBA/SaveRAM
# The cores that cannot load on any of these handhelds stay out (57 MB of the download): those in BizHawk's
# "waterbox" sandbox, which needs more address space than Android gives a program, and the PSP one, which needs a
# newer C library (docs/DEVELOPMENT.md, "Which systems can work on a handheld"). BizHawk asks for a core's file
# only when a game uses it; test-norom.sh's bizhawk-homemade-roms runs the systems that are played in it.
rm -f "$OUT"/bizhawk/dll/*.wbx "$OUT"/bizhawk/dll/*.wbx.zst "$OUT"/bizhawk/dll/libppsspp.so
mkdir -p "$OUT/bizhawk/GBA"     # empty; every build tested on a handheld had it (from running BizHawk in staging)

echo "== Archipelago"
cp -a "$S/archipelago" "$OUT/archipelago"
rm -rf "$OUT"/archipelago/{.github,test,docs,WebHostLib,deploy,typings,logs} "$OUT"/archipelago/host.yaml "$OUT"/archipelago/*.gba
rm -f "$OUT"/archipelago/custom_worlds/*.apworld      # community worlds travel with each game folder
mkdir -p "$OUT/archipelago/custom_worlds"               # kept empty, as in every build tested on a handheld
find "$OUT/archipelago" -name __pycache__ -prune -exec rm -rf {} +

echo "== SNI"
mkdir -p "$OUT/sni" && cp -a "$S"/sni/sni "$S"/sni/sni-arm64 "$S"/sni/lua "$S"/sni/LICENSE "$OUT/sni/"

echo "== RetroArch"
cp -a "$S/retroarch" "$OUT/retroarch"
# Libraries RetroArch links against that its AppImage leaves to the system (JACK audio and friends).
[ -e "$C/usr/lib/x86_64-linux-gnu/libjack.so.0" ] || inroot bash -c 'DEBIAN_FRONTEND=noninteractive apt-get install -y -qq libjack-jackd2-0 >/dev/null 2>&1'
{ echo /usr/lib/x86_64-linux-gnu/libjack.so.0; inroot ldd /usr/lib/x86_64-linux-gnu/libjack.so.0 | awk '$3 ~ /^\// {print $3}';   for l in libffi.so.7 libgpg-error.so.0; do inroot sh -c "ls /usr/lib/x86_64-linux-gnu/$l /lib/x86_64-linux-gnu/$l 2>/dev/null | head -1"; done; } |
while read -r lib; do
  base=$(basename "$lib")
  case "$base" in libc.so*|libm.so*|libdl.*|libpthread.*|librt.*|libstdc++*|libgcc_s*|ld-linux*) continue ;; esac
  [ -e "$OUT/retroarch/usr/lib/$base" ] || { cp -L "$C$lib" "$OUT/retroarch/usr/lib/$base"; echo "$lib" >> "$DEBLIBS"; }
done

echo "== loopback preload"
# RetroArch and snes9x-nwa open their control ports on every network; build/loopback.c keeps them on this device.
# In the launcher layer (preload/), which both launchers reach. Built at the same fixed path every time, so the
# same source gives the same bytes and the layer id holds.
inroot sh -c 'command -v gcc >/dev/null' || inroot bash -c 'DEBIAN_FRONTEND=noninteractive apt-get install -y -qq gcc libc6-dev >/dev/null 2>&1'
mkdir -p "$C/tmp/loopback" "$OUT/preload" && cp "$HERE/loopback.c" "$C/tmp/loopback/loopback.c"
inroot gcc -O2 -s -shared -fPIC -Wall -Werror -o /tmp/loopback/droidipelago-loopback.so /tmp/loopback/loopback.c -ldl
cp "$C/tmp/loopback/droidipelago-loopback.so" "$OUT/preload/" && rm -rf "$C/tmp/loopback"

echo "== Python"
cp -a "$S/python" "$OUT/runtime/python"
P=$OUT/runtime/python
rm -rf "$P"/lib/python3.12/{test,idlelib,tkinter,ensurepip,turtledemo} "$P"/lib/{tcl*,tk*,itcl*,thread*,libtcl*,libtk*} "$P"/share "$P"/include
rm -rf "$P"/lib/python3.12/site-packages/{pip,Cython,cython*,pyximport}
find "$P" -name __pycache__ -prune -exec rm -rf {} +
strip --strip-unneeded "$P"/lib/libpython3.12.so.1.0 "$P"/bin/python3.12 2>/dev/null || true

echo "== PopTracker"
# Built by 04b-poptracker.sh: PopTracker, its SDL, and the Xvfb screen it draws into (docs/TRACKERS.md).
[ -x "$S/poptracker/poptracker" ] || { echo "STOP: run build/04b-poptracker.sh first"; exit 1; }
cp -a "$S/poptracker" "$OUT/poptracker"
rm -f "$OUT"/poptracker/{debian-files.txt,LICENSE,asset-licenses.txt,CREDITS.md,SDL-LICENSE.txt,.stamp}
cat "$S/poptracker/debian-files.txt" >> "$DEBLIBS"

echo "== Mono"
cp -aL "$C/usr/bin/mono-sgen" "$OUT/runtime/mono/bin/mono"
cp -a "$C/usr/lib/mono/4.5" "$C/usr/lib/mono/gac" "$OUT/runtime/mono/lib/mono/"
cp -a "$C/etc/mono" "$OUT/runtime/mono/etc/"
find "$OUT/runtime/mono" \( -name '*.pdb' -o -name '*.mdb' \) -delete

echo "== native libraries"
# Left to the system: the C library, C++ runtime, GPU/GL/Vulkan stack, core X11, audio servers, udev/dbus.
SKIP='^(ld-linux|linux-vdso|libc\.so|libm\.so|libdl\.|libpthread\.|librt\.|libresolv\.|libnsl\.|libnss_|libutil\.|libgcc_s|libstdc\+\+|libGL|libEGL|libGLX|libOpenGL|libdrm|libgbm|libvulkan|libX|libxcb\.so|libwayland|libasound|libpulse|libdbus|libsystemd|libudev)'
ROOTS=("$C/usr/bin/mono-sgen" "$C"/usr/lib/libmono-native.so* "$C"/usr/lib/libMonoPosixHelper.so* "$C"/usr/lib/libMonoSupportW.so* \
       "$C"/usr/lib/libmono-btls-shared.so* "$C"/usr/lib/libgdiplus.so* "$C"/usr/lib/x86_64-linux-gnu/liblua5.4.so* \
       "$C"/usr/lib/x86_64-linux-gnu/libopenal.so.1)
for r in "${ROOTS[@]}"; do [ -e "$r" ] && { echo "${r#$C}" >> "$DEBLIBS"; case "$r" in *mono-sgen) ;; *) cp -aL "$r" "$OUT/runtime/lib/";; esac; }; done
echo /usr/lib/mono/4.5/mscorlib.dll >> "$DEBLIBS"; echo /etc/mono/config >> "$DEBLIBS"
{
  for r in "${ROOTS[@]}"; do [ -e "$r" ] && inroot ldd "${r#$C}" 2>/dev/null; done
  for so in "$OUT"/bizhawk/dll/*.so; do
    cp "$so" "$C/tmp/probe.so"; inroot ldd /tmp/probe.so 2>/dev/null || true
  done
  rm -f "$C/tmp/probe.so"
} | awk '$2=="=>" && $3 ~ /^\// {print $3}' | sort -u | while read -r lib; do
  base=$(basename "$lib")
  [[ $base =~ $SKIP ]] && continue
  [ -e "$OUT/bizhawk/dll/$base" ] && continue
  cp -aL "$C$lib" "$OUT/runtime/lib/$base"; echo "$lib" >> "$DEBLIBS"
done
# Mono looks for its own helper libraries relative to its install prefix (<prefix>/lib).
cp -a "$OUT"/runtime/lib/libmono-native* "$OUT"/runtime/lib/libMono* "$OUT"/runtime/lib/libmono-btls* "$OUT/runtime/mono/lib/"
( cd "$OUT/runtime/lib" && ln -sf libgdiplus.so.0 libgdiplus.so; [ -e liblua5.4.so.0 ] && ln -sf liblua5.4.so.0 liblua5.4.so; true )
echo "bundled: $(ls "$OUT/runtime/lib" | tr '\n' ' ')"

echo "== snes9x-nwa"
# Built by 04c-snes9x.sh, with GTK 3 and its helpers in snes9x/lib; those that runtime/lib already has (the
# same Debian 11 files) are dropped, and found there through the launcher's library path.
[ -x "$S/snes9x/snes9x-gtk" ] || { echo "STOP: run build/04c-snes9x.sh first"; exit 1; }
cp -a "$S/snes9x" "$OUT/snes9x"
rm -rf "$OUT"/snes9x/{debian-files.txt,licenses,.stamp}
# coreutils' line-buffering helper serves the PC games and Secret of Evermore's client too: in the shared folder.
mv "$OUT/snes9x/lib/libstdbuf.so" "$OUT/runtime/lib/"
for l in "$OUT"/snes9x/lib/*; do [ -e "$OUT/runtime/lib/$(basename "$l")" ] && rm -f "$l"; done
cat "$S/snes9x/debian-files.txt" >> "$DEBLIBS"
echo "snes9x bundled: $(ls "$OUT/snes9x/lib" | wc -l) libraries, $(du -sh "$OUT/snes9x" | cut -f1)"

echo "== ap-soeclient"
# Secret of Evermore's client, built by 04d-soeclient.sh; it needs only the C library.
[ -x "$S/soeclient/soeclient" ] || { echo "STOP: run build/04d-soeclient.sh first"; exit 1; }
mkdir -p "$OUT/soeclient" && cp -a "$S/soeclient/soeclient" "$OUT/soeclient/"
cat "$S/soeclient/debian-files.txt" >> "$DEBLIBS"

echo "== Meritous"
# The game, built by 04e-meritous.sh, with SDL and its other libraries in meritous/lib; those that runtime/lib
# already has, byte for byte, are dropped (V6AP brings a newer SDL under the same name). launch-pcgame.sh starts it.
[ -x "$S/meritous/meritous" ] || { echo "STOP: run build/04e-meritous.sh first"; exit 1; }
cp -a "$S/meritous" "$OUT/meritous"
rm -rf "$OUT"/meritous/{debian-files.txt,licenses,.stamp}
for l in "$OUT"/meritous/lib/*; do if cmp -s "$l" "$OUT/runtime/lib/$(basename "$l")"; then rm -f "$l"; fi; done
cat "$S/meritous/debian-files.txt" >> "$DEBLIBS"
echo "Meritous bundled: $(ls "$OUT/meritous/lib" | wc -l) libraries, $(du -sh "$OUT/meritous" | cut -f1)"

# The other PC games, the same way: APDOOM (Crispy DOOM and Crispy Heretic with Archipelago, 04f-apdoom.sh),
# V6AP (VVVVVV, 04g-v6ap.sh) and the Aquaria randomizer (04h-aquaria.sh). launch-pcgame.sh starts each with
# the player's own game data. <stage folder> <program the build step makes> <name>:
for game in "apdoom crispy-doom APDOOM" "v6ap VVVVVV V6AP" "aquaria aquaria_randomizer Aquaria"; do
  set -- $game
  echo "== $3"
  [ -x "$S/$1/$2" ] || { echo "STOP: run the build step that makes $S/$1/$2 first"; exit 1; }
  cp -a "$S/$1" "$OUT/$1"
  rm -rf "$OUT/$1"/{debian-files.txt,licenses,.stamp}
  for l in "$OUT/$1"/lib/*; do if cmp -s "$l" "$OUT/runtime/lib/$(basename "$l")"; then rm -f "$l"; fi; done
  cat "$S/$1/debian-files.txt" >> "$DEBLIBS"
  echo "$3 bundled: $(ls "$OUT/$1/lib" | wc -l) libraries, $(du -sh "$OUT/$1" | cut -f1)"
done

echo "== Libraries shared by the PC games"
# The PC games are built against the same Debian libraries (SDL, OpenSSL, the sound libraries), and the payload's
# compression does not notice a file it has already packed, so a library that two or more games carry,
# byte for byte the same, moves to pcgames/lib, once. launch-pcgame.sh looks in the game's own lib folder,
# then there, then runtime/lib. Where the games carry different builds under one name (V6AP's newer SDL), the
# build most of them share moves, and the others stay with their games, which find their own first.
PCGAMES=(meritous apdoom v6ap aquaria)
mkdir -p "$OUT/pcgames/lib"
for name in $(for g in "${PCGAMES[@]}"; do ls "$OUT/$g/lib"; done | sort | uniq -d); do
  sums=$(for g in "${PCGAMES[@]}"; do f=$OUT/$g/lib/$name; if [ -e "$f" ]; then echo "$(sha256sum < "$f" | cut -c1-64) $f"; fi; done)
  top=$(echo "$sums" | cut -d' ' -f1 | sort | uniq -c | sort -rn | head -1)
  [ "$(echo "$top" | awk '{print $1}')" -ge 2 ] || { echo "  $name: a different build in each game; each keeps its own"; continue; }
  want=$(echo "$top" | awk '{print $2}'); first=
  for f in $(echo "$sums" | awk -v w="$want" '$1==w {print $2}'); do
    if [ -z "$first" ]; then mv "$f" "$OUT/pcgames/lib/$name"; first=1; else rm -f "$f"; fi
  done
  other=$(echo "$sums" | awk -v w="$want" '$1!=w {print $2}' | sed "s#$OUT/##; s#/lib/.*##" | tr '\n' ' ')
  if [ -n "$other" ]; then echo "  $name: shared; a different build stays with $other"; fi
done
echo "shared: $(ls "$OUT/pcgames/lib" | wc -l) libraries, $(du -sh "$OUT/pcgames" | cut -f1)"
for g in "${PCGAMES[@]}"; do echo "  $g keeps $(ls "$OUT/$g/lib" | wc -l): $(ls "$OUT/$g/lib" | tr '\n' ' ')"; done

echo "== debug symbols"
# Some packages come with them, and they are never used here: 23 MB of the download, most of it Kivy's. Only what
# "strip" itself calls unneeded goes. The *.libs folders are left alone (their files were edited by patchelf when
# the wheels were made, which strip can break), and so are the parts that ship exactly as their projects built
# them and gain little (BizHawk, RetroArch, SNI).
BEFORE=$(du -sk "$OUT" | cut -f1)
find "$OUT/runtime/python" "$OUT/poptracker" "$OUT/v6ap" -type f -size +20k -not -path '*.libs/*' | while read -r f; do
  [ "$(head -c 4 "$f" | od -An -tx1 | tr -d ' ')" = 7f454c46 ] || continue
  strip --strip-unneeded "$f" || { echo "STOP: strip failed on ${f#"$OUT"/}"; exit 1; }
done
echo "debug symbols: $(( (BEFORE - $(du -sk "$OUT" | cut -f1)) / 1024 )) MB removed (unpacked)"

cp "$HERE/files/launch.sh" "$HERE/files/readconf.sh" "$OUT/"
cp "$HERE/files/hidewin.py" "$OUT/hidewin.py"
cp "$HERE/files/apmenu.lua" "$OUT/apmenu.lua"
cp "$HERE/files/ap-console.sh" "$OUT/ap-console.sh"; chmod +x "$OUT/ap-console.sh"
cp "$HERE/files/patch_any.py" "$HERE/files/app_emulator.py" "$HERE/files/rom_match.py" "$HERE/files/run_client.py" "$OUT/"
cp "$HERE/files/launch-retroarch.sh" "$HERE/files/launch-retroarch-android.sh" "$OUT/"
cp "$HERE/files/launch-snes9x.sh" "$OUT/launch-snes9x.sh"
cp "$HERE/files/launch-pcgame.sh" "$OUT/launch-pcgame.sh"
cp "$HERE/files/launch-armsx2.sh" "$HERE/files/ps2.py" "$OUT/"
# PS2 games: makes the worlds' PINE client use loopback TCP to reach ARMSX2 (launch.sh, CLIENT=component)
mkdir -p "$OUT/pine_tcp"; cp "$HERE/files/pine_tcp/sitecustomize.py" "$OUT/pine_tcp/"
# GameCube games in Dolphin: the disc maker, the start screen, and the stand-in for the dolphin_memory_engine module
cp "$HERE/files/launch-dolphin.sh" "$HERE/files/gamecube.py" "$HERE/files/free_memory.py" "$OUT/"
mkdir -p "$OUT/dme_shim/dolphin_memory_engine"; cp "$HERE/../bridge/dme_shim/sitecustomize.py" "$OUT/dme_shim/"
cp "$HERE/../bridge/dme_shim/dolphin_memory_engine/__init__.py" "$OUT/dme_shim/dolphin_memory_engine/"
# 3DS games in Azahar: the mod maker and installer, and the start screen
cp "$HERE/files/launch-azahar.sh" "$HERE/files/azahar.py" "$OUT/"
cp "$HERE/files/savesync.sh" "$OUT/savesync.sh"
cp "$HERE/files/pcgame.py" "$HERE/files/recipe.py" "$HERE/files/steam_mods.py" "$HERE/files/proton_client.py" "$OUT/"
# One recipe per PC game (docs/RECIPES.md). A player's own go in Droidipelago/recipes, where README.txt and the
# examples are.
rm -rf "$OUT/recipes"; mkdir "$OUT/recipes"; cp "$HERE"/files/recipes/*.yaml "$OUT/recipes/"; chmod 644 "$OUT"/recipes/*
cp "$HERE/files/steam_wrap.sh" "$OUT/steam_wrap.sh"     # the steam-starts recipes' Steam launch option (docs/STEAM-WINDOWS.md)
# The community snapshot (community/: tracker pack list, Steam mod pins) is its own layer, versioned apart from
# the launcher (docs/COMMUNITY-SNAPSHOTS.md). Checked first: well formed, every pin with its sha256.
"$S/python/bin/python3" "$HERE/../tools/check-community-updates.py" --check
rm -rf "$OUT/community" && mkdir "$OUT/community"
cp "$HERE/../community/snapshot.json" "$HERE/../community/steam_mods.lock" "$HERE/../community/tracker_packs.json" "$OUT/community/"
chmod 644 "$OUT"/community/*
cp "$HERE/files/s9x_config.py" "$OUT/s9x_config.py"
cp "$HERE/files/ra_import.py" "$OUT/ra_import.py"
cp "$HERE/files/wake_room.py" "$HERE/files/aputil.py" "$OUT/"     # aputil.py: what the Python helpers share
cp "$HERE/files/ap_status.py" "$OUT/ap_status.py"
cp "$HERE/files/ap_panel.py" "$OUT/ap_panel.py"
cp "$HERE/files/ap_tracker.py" "$OUT/"
cp "$HERE/files/msgbox.py" "$HERE/files/check_update.py" "$HERE/files/fetch_part.py" "$OUT/"
mkdir -p "$OUT/bridge" && cp "$HERE/../bridge/ra_bridge.py" "$HERE/../bridge/ra_wait.py" "$HERE/../bridge/systems.py" "$OUT/bridge/"
# The same file modes whatever the checkout gave (git stores these as 644; a Windows drive shows 755).
chmod 644 "$OUT"/*.py "$OUT"/*.lua "$OUT"/bridge/*.py "$OUT"/dme_shim/*.py "$OUT"/dme_shim/*/*.py; chmod 755 "$OUT"/*.sh
"$S/python/bin/python3" "$HERE/files/patch_ap.py" "$OUT/archipelago"
ln -sfn ../sni "$OUT/archipelago/SNI"       # where the SNES client looks for SNI by default

echo "== payload"
# Nothing about the build machine goes into the download: no user name in the archive, no build paths.
for f in "$OUT"/runtime/python/bin/*; do
  [ -f "$f" ] && [ ! -L "$f" ] && head -c 2 "$f" | grep -q '#!' && sed -i '1s|^#!.*/python3[0-9.]*$|#!/usr/bin/env python3|' "$f"
done
# One reproducible archive per layer (build/layers.py): a layer whose files did not change keeps its id, and a
# handheld that already has it does not unpack it again.
python3 "$HERE/layers.py" pack "$OUT" "$B/payload/layers"
sha256sum "$B/payload/layers/layers.txt" | cut -c1-16 > "$B/payload/payload.id"
# The one download every player gets: one "Droidipelago" folder, which the player unzips anywhere on the
# handheld (the top of internal storage is suggested). Droidipelago.sh sits at the top of it, next to labelled
# folders for the player's own files; its name is the tile's name in DroidDeck. The folder must not
# contain any program (ELF) files: DroidDeck would then copy the whole folder, ROMs included, into its own
# storage instead of running the script where it is.
Z=$B/payload/zip/Droidipelago; R=$Z/runtime; rm -rf "$B/payload/zip"
mkdir -p "$R" "$Z/roms" "$Z/patches" "$Z/apworlds" "$Z/retroarch" "$Z/trackers" "$Z/saves" "$Z/mods/3ds"
cp "$B"/payload/layers/* "$R/"
# Which optional layers each game needs: for the companion app, and for the names on fetch_part.py's screen.
PYTHONDONTWRITEBYTECODE=1 python3 "$HERE/files/game_routes.py" parts-file > "$R/parts.txt"
# Which release this is (CI sets it on a tag): what a player looks at to choose the right small update.
[ -n "${DROIDIPELAGO_RELEASE:-}" ] && echo "$DROIDIPELAGO_RELEASE" > "$R/release.txt"
cp "$HERE/files/README-runtime.txt" "$Z/README.txt"
mkdir -p "$Z/recipes/examples"; cp "$HERE"/files/recipe-examples/*.yaml "$Z/recipes/examples/"
cp "$HERE/files/recipe-examples/README.txt" "$Z/recipes/README.txt"; chmod 644 "$Z"/recipes/README.txt "$Z"/recipes/examples/*

# Licences: the texts for every part, and LICENSES.txt naming each part, its version and where its source is.
L=$Z/licenses; mkdir -p "$L/debian"
cp "$HERE"/files/licenses/*.txt "$L/"
cp "$S/retroarch/usr/share/doc/retroarch/COPYING" "$L/RetroArch-COPYING.txt"
cp "$S/archipelago/LICENSE" "$L/Archipelago-LICENSE.txt"
cp "$S/sni/LICENSE" "$L/SNI-LICENSE.txt"
cp "$S"/snes9x/licenses/*.txt "$L/"
cp "$S"/soeclient/licenses/*.txt "$L/"
cp "$S"/meritous/licenses/*.txt "$L/"
cp "$S"/apdoom/licenses/*.txt "$S"/v6ap/licenses/*.txt "$S"/aquaria/licenses/*.txt "$L/"
cp "$HERE/../LICENSE" "$L/Droidipelago-LICENSE.txt"      # Droidipelago's own scripts
cp "$S/python/lib/python3.12/LICENSE.txt" "$L/Python-LICENSE.txt"
cp "$S/poptracker/LICENSE" "$L/PopTracker-LICENSE.txt"
cp "$S/poptracker/asset-licenses.txt" "$L/PopTracker-assets.txt"
cp "$S/poptracker/SDL-LICENSE.txt" "$L/SDL-LICENSE.txt"
: > "$B/payload/debian-packages.txt"
sort -u "$DEBLIBS" | while read -r f; do
  inroot dpkg -S "$f" 2>/dev/null || inroot dpkg -S "*/$(basename "$f")" 2>/dev/null | head -1 || echo "licences: no Debian package found for $f" >&2
done | cut -d: -f1 | tr ',' '\n' | tr -d ' ' | sort -u | while read -r p; do
  [ -n "$p" ] || continue
  # the package and version, and the source package it was built from (LICENSES.txt links to that source)
  inroot dpkg-query -W -f='${Package} ${Version} ${source:Package} ${source:Version}\n' "$p" >> "$B/payload/debian-packages.txt"
  cp "$C/usr/share/doc/$p/copyright" "$L/debian/$p.txt"
done
"$S/python/bin/python3" -c '
import importlib.metadata as m
for d in sorted(m.distributions(), key=lambda d: d.metadata["Name"].lower()):
    md = d.metadata
    if md["Name"].lower() in ("pip", "cython"): continue      # removed from the runtime above
    lic = md.get("License-Expression") or md.get("License") or ""
    if not lic or len(lic) > 80:
        lic = "; ".join(c.split(" :: ")[-1] for c in md.get_all("Classifier", []) if c.startswith("License")) or "see the package"
    print("%-28s %-14s %s" % (md["Name"], d.version, lic.splitlines()[0]))
' > "$L/python-packages.txt"
find "$L" -type f -name '*.txt' -exec sed -i 's/\r$//' {} +     # some upstream texts have CRLF; the download is LF
eval "$(grep -E '^(BIZHAWK_VER|AP_VER|SNI_VER|RA_VER)=' "$HERE/01-download.sh")"
python3 "$HERE/files/mknotices.py" "$Z/LICENSES.txt" "$HERE/cores.lock" "$B/payload/debian-packages.txt" \
  BIZHAWK="$BIZHAWK_VER" AP="$AP_VER" RA="$RA_VER" SNI="$SNI_VER" PYTHON="$("$S/python/bin/python3" -V | cut -d' ' -f2)"   SNES9X="$(cat "$S/snes9x/VERSION")" SOECLIENT="$(cat "$S/soeclient/VERSION")" MERITOUS="$(cat "$S/meritous/VERSION")" APDOOM="$(cat "$S/apdoom/VERSION")" V6AP="$(cat "$S/v6ap/VERSION")" AQUARIA="$(cat "$S/aquaria/VERSION")" POPTRACKER="$(cat "$S/poptracker/.version")" SDL="$(cat "$S/poptracker/.sdl-versions")"
# The pinned cores must be the ones actually staged.
grep -v '^#' "$HERE/cores.lock" | while IFS='|' read -r z want rest; do
  z=$(echo $z); [ -n "$z" ] || continue
  [ "$(sha256sum "$B/dl/$z" | cut -d' ' -f1)" = "$(echo $want)" ] || { echo "STOP: $z differs from cores.lock"; exit 1; }
done
cp "$HERE/files/Droidipelago.sh" "$Z/Droidipelago.sh"
echo "Put your own game ROM here: the one your patch file is for. File names usually do not matter and .zip files are fine. See README.txt in the Droidipelago folder." > "$Z/roms/PUT YOUR GAME ROMS HERE.txt"
echo "Put the patch file from your Archipelago room page (P3_YourName_....ap...) in this folder. The newest one decides which game starts, and so which ROM must be in the roms folder. See README.txt in the Droidipelago folder." > "$Z/patches/PUT YOUR PATCH FILE HERE.txt"
echo "Only for community (unofficial) games: put the game's .apworld file in this folder. See README.txt in the Droidipelago folder." > "$Z/apworlds/ONLY FOR COMMUNITY GAMES - APWORLD FILES GO HERE.txt"
echo "Optional, for a tracker in the Droidipelago app: put the PopTracker pack for your game here (the .zip from the pack's download page, as it is). See README.txt in the Droidipelago folder." > "$Z/trackers/OPTIONAL - POPTRACKER PACKS GO HERE.txt"
echo "Optional, for games that run in RetroArch: put the retroarch.cfg from your Android RetroArch in this folder to carry over its look-and-feel settings. See README.txt in the Droidipelago folder." > "$Z/retroarch/OPTIONAL - YOUR RETROARCH.CFG GOES HERE.txt"
echo "Only for games whose randomized game is made on a computer (Mario & Luigi: Dream Team, made by Pi'illomizer): put the folder it makes, named after the game's title id such as 00040000000D5A00, in this folder. A .zip of that folder will do too. See Nintendo 3DS in README.txt in the Droidipelago folder." > "$Z/mods/3ds/ONLY FOR MODS MADE ON A COMPUTER.txt"
echo "Droidipelago keeps a copy of your saves here, one folder per game, so you can back them up or move them to another handheld. Quit the game before copying. See \"Your saves\" in README.txt in the Droidipelago folder." > "$Z/saves/YOUR SAVES ARE COPIED HERE.txt"
find "$Z" -type f -exec chmod 644 {} +; chmod 755 "$Z/Droidipelago.sh"
( cd "$B/payload/zip" && rm -f ../Archipelago-Runtime.zip ../Droidipelago.zip && python3 "$HERE/files/mkzip.py" ../Droidipelago.zip Droidipelago )
chown -R "$BUILD_USER:$BUILD_GROUP" "$B/payload"
du -sh "$OUT" "$B/payload/layers"; cat "$B/payload/payload.id"
