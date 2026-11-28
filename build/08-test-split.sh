#!/bin/bash
# Run as root. Tests the split layout: first game unpacks the shared runtime, a second game reuses it.
cd "$(dirname "$0")"
L=/opt/apchroot/clean/root/.local/share/archipelago-android
report() { grep '^==' "$L/$1/logs/launcher.log"; echo "joined=$(grep -c 'has joined' "$L/$1/logs/client.log")  saves -> $(readlink "$L/runtime/bizhawk/GBA")"; }
echo "##### 1: first game on a fresh device"
TAILN=1 WINWAIT=40 bash 07-test.sh "${1:-AP-CotM-Test}" 2400 2>&1 | grep 'launcher exit'
echo "unpack lines: $(grep -c unpacking /tmp/aptest.out)"; report "${1:-AP-CotM-Test}"
echo "##### 2: second game, runtime already unpacked"
KEEP=1 TAILN=1 WINWAIT=30 bash 07-test.sh "${2:-AP-CotM-Seed2}" 2400 2>&1 | grep 'launcher exit'
echo "unpack lines: $(grep -c unpacking /tmp/aptest.out)"; report "${2:-AP-CotM-Seed2}"
echo "data folders: $(ls $L | tr '\n' ' ')"
echo "mirrored logs: $(ls /opt/apchroot/clean/root/Storage/Droidipelago/logs 2>/dev/null | tr '\n' ' ')"
