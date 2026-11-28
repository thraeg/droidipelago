#!/bin/bash
# Run as root in WSL. Unpacks the bridge cores downloaded by build/01-download.sh into the staged RetroArch
# (the same step build/02-stage.sh does) without redoing the rest of the staging, and lists what they link to.
. "$(dirname "$0")/env.sh"
B=$APBUILD
ls -la $B/dl/core-*.zip
cd $B/stage || exit 1
for z in $B/dl/core-*.zip; do
  c=$(basename "$z" .zip); c=${c#core-}
  [ -f "retroarch/cores/${c}_libretro.so" ] || ( cd retroarch/cores && $B/stage/python/bin/python3 -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall('.')" "$z" )
done
ls -la retroarch/cores
for c in retroarch/cores/*.so; do
  echo "-- $c"; ldd "$c" | grep -v "libc.so\|libm.so\|libdl\|libpthread\|ld-linux\|vdso\|libgcc\|libstdc\|librt"
done
