#!/bin/bash
# Helper for driving DroidDeck on the Thor over adb. Source it:  . tools/dd.sh
# Needs DroidDeck's "Debugging tools" toggle on for nat/guest commands.
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"
export PATH="$H/tools/platform-tools:$PATH"
[ -n "${ANDROID_SERIAL:-}" ] && export ANDROID_SERIAL      # which device; set it in tools/local.env
export MSYS_NO_PATHCONV=1
SCR=${SCR:-$H/dist/work}                                   # screenshots, and by default the DroidDeck clone
CTL="${DROIDDECK_REPO:-$SCR/repos/DroidDeck}/tools/droiddeckctl"
APPF=/opt/droiddeck-apps/cotm-test/files
LOGD=.local/share/archipelago-android/AP-CotM-Test/logs     # relative to the guest's /root
NOISE='Thunks: Adding\|Hiding directory\|Failed to remap\|Gamescope WSI\|^  [a-zA-Z].*: \|Linking address\|Surface state\|LoadLib\|Loaded .* syms'

ctl() { python -I "$CTL" "$@"; }
# run a program from DroidDeck's Linux filesystem (no session needed); cwd is the guest's /root
nat() { ctl native -- "$@" 2>/dev/null | python -I -c "import sys,json; s=sys.stdin.read(); d=json.loads(s[s.index('{'):]); print(d['stdout']['text'], end=''); e=d['stderr']['text']; print('[stderr] '+e if e else '', end='')"; }
phase() { ctl state 2>&1 | grep -E '"(phase|firstFrame|failure)"' | tr -d ' \n'; echo; }
shot() { ctl screenshot "$SCR/shots/$1.png" >/dev/null 2>&1 && echo "shot $1"; }
emulog() { nat /usr/bin/cat $LOGD/emuhawk.log | grep -v "$NOISE" | cut -c1-240 | tail -${1:-14}; }
clientlog() { nat /usr/bin/cat $LOGD/client.log | grep -n "Waiting to connect\|Connected to BizHawk\|Error\|has joined\|Running handler\|restarting\|Lost connection\|received\|found" | cut -c1-170 | tail -${1:-12}; }
windows() { ctl focus 2>&1 | python -I -c "
import sys,json
s=sys.stdin.read(); d=json.loads(s[s.index('{'):])
for disp,ws in d.get('displays',{}).items():
    for w in ws: print(disp, w.get('geometry'), w.get('map'), repr(w.get('title') or w.get('name')), w.get('class'))
print('focused:', d.get('focusedWindow'))"; }
procs() { adb shell 'ps -A -o PID,TIME,ARGS | grep -E "mono/bin/mono|BizHawkClient|MultiServer" | grep -v grep' | sed 's#/data/data/com.droiddeck.launcher/files/linuxfs/opt/droiddeck-apps/cotm-test/files/app/##g' | cut -c1-90; }
start_app() { ctl wake >/dev/null 2>&1; ctl run -- /usr/local/bin/droiddeck-script-run /opt/droiddeck-apps/cotm-test 2>&1 | grep -E '"(phase|error|message)"'; }
stop_app() { ctl stop 2>&1 | grep -E '"phase"'; }
push_launcher() { adb push "$(cygpath -m "$H" 2>/dev/null || echo "$H")/build/files/launch.sh" /sdcard/Download/AP-CotM-Test/launch.sh | tail -1; nat /usr/bin/cp /storage/emulated/0/Download/AP-CotM-Test/launch.sh $APPF/app/launch.sh; }
