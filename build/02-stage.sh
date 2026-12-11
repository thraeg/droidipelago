#!/bin/bash
# Unpacks Python, Archipelago and BizHawk into $APBUILD/stage and installs Archipelago's Python deps.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/../tools/env.sh"
B=$APBUILD; S=$B/stage
# The same file modes as a normal user's unpack, also when this runs as root (in the build container): tar
# would otherwise keep upstream's group-writable modes and owners.
umask 022; export TAR_OPTIONS="--no-same-permissions --no-same-owner"
mkdir -p "$S" && cd "$S"

if [ ! -x python/bin/python3 ]; then
  tar xf "$B/dl/python.tar.gz"            # creates ./python
fi
if [ ! -f archipelago/Launcher.py ]; then
  mkdir -p archipelago && tar xf "$B/dl/archipelago-src.tar.gz" --strip-components=1 -C archipelago
fi
if ! ls bizhawk/*/EmuHawk.exe >/dev/null 2>&1; then
  mkdir -p bizhawk && tar xf "$B/dl/bizhawk.tar.gz" -C bizhawk
fi

rm -rf sni && mkdir -p sni && tar xf "$B/dl/sni.tar.xz" --strip-components=1 -C sni
tar xf "$B/dl/sni-arm64.tar.xz" --strip-components=1 -C sni --wildcards '*/sni' --transform 's|/sni$|/sni-arm64|'
rm -rf bb-arm && mkdir bb-arm && ( cd bb-arm && ar x "$B/dl/busybox-arm64.deb" && tar xf data.tar.* ./bin/busybox 2>/dev/null || tar xf data.tar.* ./usr/bin/busybox ) && cp bb-arm/bin/busybox busybox-arm64 2>/dev/null || cp bb-arm/usr/bin/busybox busybox-arm64; rm -rf bb-arm

# RetroArch: unpack the AppImage (needs 7z: sudo apt install p7zip-full) and keep the program, its
# libraries, controller profiles and the SNES core.
if [ ! -x retroarch/usr/bin/retroarch ]; then
  rm -rf retroarch ra-tmp && mkdir -p ra-tmp retroarch/cores
  ( cd ra-tmp && 7z x -y "$B/dl/retroarch-x64.7z" >/dev/null && cd RetroArch-Linux-x86_64 && chmod +x *.AppImage && ./RetroArch-Linux-x86_64.AppImage --appimage-extract >/dev/null )
  cp -a ra-tmp/RetroArch-Linux-x86_64/squashfs-root/usr retroarch/usr
  cp -a ra-tmp/RetroArch-Linux-x86_64/RetroArch-Linux-x86_64.AppImage.home/.config/retroarch/autoconfig retroarch/autoconfig
  ( cd retroarch/cores && "$S/python/bin/python3" -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall('.')" "$B/dl/bsnes_mercury_performance.zip" )
  rm -rf ra-tmp
fi
for z in "$B"/dl/core-*.zip; do
  c=$(basename "$z" .zip); c=${c#core-}
  [ -f "retroarch/cores/${c}_libretro.so" ] || ( cd retroarch/cores && "$S/python/bin/python3" -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall('.')" "$z" )
done

PY="$S/python/bin/python3"
# Exact versions and the sha256 of their files (python-lock.txt, written by tools/lock-python.py from
# python-constraints.txt): pip refuses any file whose hash is not listed. setuptools stays below 81 because some
# worlds, Pokemon Emerald among them, still import pkg_resources. KivyMD, which Archipelago takes from git, comes
# from the checked tarball (01-download.sh). Then every line of Archipelago's requirements.txt must be met.
"$PY" -m pip install --no-warn-script-location --disable-pip-version-check -q --require-hashes --no-deps \
  -r "$HERE/python-lock.txt"
"$PY" -m pip install --no-warn-script-location --disable-pip-version-check -q --no-deps --no-build-isolation \
  "$B/dl/kivymd.tar.gz"
"$PY" "$HERE/check_requirements.py" archipelago/requirements.txt
# Secret of Evermore's and Zillion's randomizers (pinned in 01-download.sh). zilliandomizer's only dependency,
# typing-extensions, is already installed above; --no-build-isolation builds it with that setuptools.
"$PY" -m pip install --no-warn-script-location --disable-pip-version-check -q --no-deps --no-build-isolation   "$B"/dl/pyevermizer-*.whl "$B/dl/zilliandomizer.zip"
# Installed from local files, pip notes where they came from (direct_url.json): a build folder path, which
# must not ship (tools/check-private.sh). Archipelago does not read it.
for d in "$("$PY" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"/{pyevermizer,zilliandomizer}-*.dist-info; do
  rm -f "$d/direct_url.json"; sed -i '/^[^,]*direct_url\.json,/d' "$d/RECORD"
done
"$PY" -c "import pyevermizer, zilliandomizer; print('randomizers: pyevermizer', pyevermizer.__version__ if hasattr(pyevermizer, '__version__') else '', 'zilliandomizer ok')"
"$PY" -m pip list 2>/dev/null | grep -iE "kivy|websockets|bsdiff|orjson|yaml" || true
ls bizhawk | head -30
du -sh python archipelago bizhawk
