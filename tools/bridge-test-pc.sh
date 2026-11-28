#!/bin/bash
# Run as root in WSL. PC test of the bridge: RetroArch (scratch copy of the runtime's) + bridge/ra_bridge.py
# + Archipelago's BizHawkClient, with nothing shared with a launcher test that may be running at the same
# time: its own ports (RetroArch 55455, bridge 43155), its own copies under ~/apbuild/bridge-test, own HOME.
# usage: bridge-test-pc.sh <core> <rom> <server host:port | none> [slot name] [seconds, default 60]
#   env: SYSTEM=GBA|PSX|...  (default: from the ROM's extension)   DEBUG=1   BIOS=<file to put in system/>
#        APWORLDS="a.apworld ..."   PROBE=1 (run ra_probe.py instead of the client)
#        SELFTEST=1 (with server "none": run bridge/selftest.py; for systems other than GBA add
#        SELFTEST_ARGS="--ram|68K RAM|--expect|68K RAM:0xFFFC:696e6974")   SHOT=1 (screenshot at the end)
set -uo pipefail
CORE=${1:?core, e.g. mgba}; ROM=${2:?rom}; SERVER=${3:?server or none}; SLOT=${4:-}; SECS=${5:-60}
HERE=$(cd "$(dirname "$0")/.." && pwd)
. "$(dirname "$0")/env.sh"
B=$APBUILD; T=$B/bridge-test; RAPORT=55455; BPORT=43155
mkdir -p "$T/syslib"
[ -d "$T/ra" ] || { cp -a "$B/payload/tree/retroarch" "$T/ra"; cp -a "$B/payload/tree/runtime/lib" "$T/rtlib"; }
[ -d "$T/archipelago" ] || cp -a "$B/payload/tree/archipelago" "$T/archipelago"
[ -d "$T/python" ] || cp -a "$B/payload/tree/runtime/python" "$T/python"
for n in libasound.so.2 libjack.so.0; do   # RetroArch needs these; plain WSL lacks them, the chroot has them
  [ -e "$T/syslib/$n" ] || cp -L "$(find /opt/apchroot/bullseye -name "$n*" | head -1)" "$T/syslib/$n"
done
cp -n "$T"/cores/*.so "$T/ra/cores/" 2>/dev/null
mkdir -p "$T/archipelago/custom_worlds"
for w in ${APWORLDS:-}; do cp "$w" "$T/archipelago/custom_worlds/"; done
PY=$T/python/bin/python3
D=$T/run-$CORE; L=$D/logs; rm -rf "$L"; mkdir -p "$L" "$D/saves" "$D/states" "$D/system" "$D/home"
[ -n "${BIOS:-}" ] && cp "$BIOS" "$D/system/"
cat > "$D/retroarch.cfg" <<CFG
network_cmd_enable = "true"
network_cmd_port = "$RAPORT"
video_fullscreen = "false"
video_driver = "gl"
menu_driver = "rgui"
libretro_directory = "$T/ra/cores"
system_directory = "$D/system"
savefile_directory = "$D/saves"
savestate_directory = "$D/states"
screenshot_directory = "$L"
pause_nonactive = "false"
config_save_on_exit = "false"
audio_driver = "null"
audio_enable = "false"
video_font_enable = "true"
CFG
export HOME=$D/home DISPLAY=:0
PIDS=()
cleanup() { for p in "${PIDS[@]}"; do kill "$p" 2>/dev/null; done; sleep 1; for p in "${PIDS[@]}"; do kill -9 "$p" 2>/dev/null; done; }
trap cleanup EXIT

( cd "$D" && LD_LIBRARY_PATH="$T/ra/usr/lib:$T/rtlib:$T/syslib" exec "$T/ra/usr/bin/retroarch" -v --config "$D/retroarch.cfg" \
    -L "$T/ra/cores/${CORE}_libretro.so" "$ROM" ) > "$L/retroarch.log" 2>&1 &
PIDS+=($!); RAPID=$!

if [ "${PROBE:-0}" = 1 ]; then
  until grep -q NetCMD "$L/retroarch.log" || ! kill -0 $RAPID 2>/dev/null; do sleep 1; done; sleep "${SETTLE:-6}"
  if [ -n "${ASK:-}" ]; then   # ASK="CMD one;CMD two"
    IFS=';' read -ra CMDS <<< "$ASK"; ARGS=(); for c in "${CMDS[@]}"; do ARGS+=(--ask "$c"); done
    "$PY" "$HERE/bridge/ra_probe.py" --ra-port $RAPORT "${ARGS[@]}"
  else
    "$PY" "$HERE/bridge/ra_probe.py" --ra-port $RAPORT ${PROBE_ARGS:-}
  fi
  grep -i "bios\|error\|fail" "$L/retroarch.log" | head -8
  exit 0
fi

"$PY" "$HERE/bridge/ra_bridge.py" --rom "$ROM" --core "$CORE" ${SYSTEM:+--system "$SYSTEM"} --ra-port $RAPORT --port $BPORT \
    --wait-log "$L/retroarch.log" ${DEBUG:+--debug} > "$L/bridge.log" 2>&1 &
PIDS+=($!)

if [ "$SERVER" != none ]; then
  rm -f "$L/client.in"; mkfifo "$L/client.in"; exec 3<>"$L/client.in"
  [ -n "$SLOT" ] && export AP_SLOT="$SLOT"
  # Same client as on the handheld, except that it looks for the "connector" on the test port.
  ( cd "$T/archipelago" && SKIP_REQUIREMENTS_UPDATE=1 AP_HEADLESS=1 exec "$PY" -c '
import sys, worlds._bizhawk as b
b.BIZHAWK_SOCKET_PORT_RANGE_START, b.BIZHAWK_SOCKET_PORT_RANGE_SIZE = int(sys.argv[1]), 1
sys.argv = ["BizHawkClient.py"] + sys.argv[2:]
import runpy; runpy.run_path("BizHawkClient.py", run_name="__main__")' $BPORT --connect "$SERVER" --nogui ) <&3 > "$L/client.log" 2>&1 &
  PIDS+=($!)
fi

if [ "${SELFTEST:-0}" = 1 ]; then
  IFS='|' read -ra SELFTEST_ARGV <<< "${SELFTEST_ARGS:-}"      # arguments separated by |
  until grep -q "listening on" "$L/bridge.log" || ! kill -0 $RAPID 2>/dev/null; do sleep 1; done
  "$PY" "$HERE/bridge/selftest.py" --port $BPORT --rom "$ROM" ${SELFTEST_ARGS:+"${SELFTEST_ARGV[@]}"}; sleep 3; SHOT=1; SECS=1
fi
n=0; while [ $n -lt "$SECS" ] && kill -0 $RAPID 2>/dev/null; do sleep 1; n=$((n+1)); done
[ -n "${SHOT:-}" ] && "$PY" -c 'import socket,time; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.sendto(b"SCREENSHOT",("127.0.0.1",'$RAPORT')); time.sleep(2)'
kill -0 $RAPID 2>/dev/null || echo "!! RetroArch exited early"
echo "---- bridge.log"; tail -${TAILN:-25} "$L/bridge.log"
echo "---- client.log"; grep -v "^ALSA\|UserWarning\|warnings.warn" "$L/client.log" 2>/dev/null | tail -${TAILN:-25}
echo "---- retroarch.log (errors)"; grep -i "error\|fail\|bios" "$L/retroarch.log" | head -8
