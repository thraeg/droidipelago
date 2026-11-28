#!/bin/bash
# Run as root in WSL. Copies the freshly built download into dist/ (zip and unzipped), and with "mgs" as
# argument also the PS1 test files into dist/thor-test for pushing to the handheld.
. "$(dirname "$0")/env.sh"
B=$APBUILD; H=$H
cp $B/payload/Droidipelago.zip $H/dist/ && cd $H/dist && rm -rf unzipped && mkdir unzipped && cd unzipped && unzip -q ../Droidipelago.zip
cat Droidipelago/runtime/payload.id; ls -la ../Droidipelago.zip
if [ "$1" = mgs ]; then
  mkdir -p $H/dist/thor-test
  cp -u $B/bridge-test/roms/mgs1.chd $B/stage/archipelago/custom_worlds/mgsalad.apworld "/tmp/gf/Metal Gear Solid.txt" $H/dist/thor-test/
  ls -la $H/dist/thor-test
fi
