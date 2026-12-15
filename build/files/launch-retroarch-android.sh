# Sourced by launch-retroarch.sh when RETROARCH=android (settings.conf or the game's own .conf): the game runs
# in the RetroArch app installed on the handheld (natively on ARM, no x86 translation), not in the RetroArch
# inside the runtime. Everything else stays here: the Archipelago client, the bridge for BizHawk Client games,
# SNI for SNES games, the status notifications and the companion page. They reach the app over loopback, on
# its network command port (UDP 55355), which the player switches on once in the app.
#
# The app keeps its log, settings, core options and saves to itself, so (docs/RETROARCH-ANDROID.md):
# - nothing is sent to it until its port answers steadily (bridge/ra_wait.py, VERSION only, then one memory
#   read), and ra_wait.py writes the "NetCMD" line the bridge and ap_status.py wait for into retroarch.log;
# - the player starts the game in the app (or with the companion's button), from Droidipelago/play/;
# - the player's saves stay in the app's own folders: Droidipelago/saves does not follow this route.

# The app's cores: the same as the runtime's, built for Android, except that Mupen64Plus-Next is the GLES3 build.
case "$(echo "$ROM" | tr 'A-Z' 'a-z')" in
  *.sfc|*.smc) ACORE=bsnes_mercury_performance; ACORE_NAME="bsnes-mercury Performance (or Snes9x)" ;;
  *) [ -n "${BRIDGE_CORE:-}" ] || stop_early "$(basename "$ROM"): no emulator is set up for this kind of file."
     ACORE=$BRIDGE_CORE
     case "$ACORE" in
       mupen64plus_next) ACORE=mupen64plus_next_gles3; ACORE_NAME="Mupen64Plus-Next" ;;
       pcsx_rearmed) ACORE_NAME="PCSX-ReARMed" ;;
       genesis_plus_gx) ACORE_NAME="Genesis Plus GX" ;;
       melondsds) ACORE_NAME="melonDS DS" ;;
       *) ACORE_NAME=$ACORE ;;
     esac ;;
esac
ACORE_FILE=${ACORE}_libretro_android.so

# ---- the game where the app can open it. A game already in the player's folder (a game file's ROM= in
# Droidipelago/roms) is used where it is; a patched ROM, which lives in DroidDeck's own storage, is copied to
# Droidipelago/play/ under the game's name. Only that one file is written; nothing in play/ is deleted.
[ -n "$SHARED" ] || stop_early "RETROARCH=android needs the Droidipelago folder in the handheld's shared storage, where the RetroArch app can open the game."
REAL_ROM=$(readlink -f "$ROM"); REAL_SHARED=$(readlink -f "$SHARED")
case "$REAL_ROM" in
  "$REAL_SHARED"/*) PLAYROM=$REAL_ROM ;;
  *) case "$(echo "$ROM" | tr 'A-Z' 'a-z')" in
       *.cue|*.m3u|*.gdi|*.ccd) stop_early "$(basename "$ROM"): a disc made of several files cannot be handed to the RetroArch app from here. Put the disc in Droidipelago/roms (a .chd file is easiest) and name it with ROM= in a game file, or play it without RETROARCH=android." ;;
     esac
     mkdir "$SHARED/play" 2>/dev/null                # (a plain mkdir: mkdir -p does nothing on shared storage here)
     PLAYROM=$SHARED/play/$NAME.${ROM##*.}
     if ! cmp -s "$ROM" "$PLAYROM"; then
       cp "$ROM" "$PLAYROM.tmp" && mv -f "$PLAYROM.tmp" "$PLAYROM" ||
         stop_early "The game could not be copied to Droidipelago/play for the RetroArch app. Is the storage full?"
     fi
     PLAYROM=$(readlink -f "$PLAYROM") ;;
esac

# The same file as the app sees it. DroidDeck shows internal storage as /root/Storage; an SD card keeps its
# Android name (/storage/XXXX-XXXX). RA_ANDROID_ROOT=<Android path of the Droidipelago folder> overrides this.
android_path() {
  local p=$1
  if [ -n "${RA_ANDROID_ROOT:-}" ]; then
    case "$p" in "$REAL_SHARED"/*) echo "${RA_ANDROID_ROOT%/}/${p#"$REAL_SHARED"/}"; return ;; esac
  fi
  case "$p" in
    /root/Storage/*) echo "/storage/emulated/0/${p#/root/Storage/}" ;;
    "$HOME"/Storage/*) echo "/storage/emulated/0/${p#"$HOME"/Storage/}" ;;
    /sdcard/*) echo "/storage/emulated/0/${p#/sdcard/}" ;;
    *) echo "$p" ;;
  esac
}
APATH=$(android_path "$PLAYROM")
SHOWN=${APATH#/storage/emulated/0/}
echo "== RetroArch app: game $APATH, core $ACORE_FILE"

# For the companion app's "Start in RetroArch" button (it starts the app with this game and core).
mkdir "$SHARED/play" 2>/dev/null
printf 'GAME=%s\nROM=%s\nCORE=%s\nCORE_NAME=%s\n' "$NAME" "$APATH" "$ACORE_FILE" "$ACORE_NAME" > "$SHARED/play/.retroarch-start.tmp" 2>/dev/null &&
  mv -f "$SHARED/play/.retroarch-start.tmp" "$SHARED/play/retroarch-start.txt" 2>/dev/null

# ---- wait for the app's command port, and stand in for its log (bridge/ra_wait.py)
# play/retroarch-state.txt: STATE=waiting|answering|running, SINCE=, VERSION= (ra_wait.py --state), for the
# message below and the companion app.
RA_STATE=$SHARED/play/retroarch-state.txt
WAIT_ARGS=(--log "$LOGS/retroarch.log" --ready "$LOGS/ra.ready" --stop "$LOGS/.stop" --state "$RA_STATE")
[ -n "${AP_SNI_GO:-}" ] && WAIT_ARGS+=(--ready "$AP_SNI_GO")
case "$(echo "$ROM" | tr 'A-Z' 'a-z')" in
  *.sfc|*.smc) WAIT_ARGS+=(--probe mem:0x7e0000:2) ;;         # WRAM on the SNES bus, as SNI reads it
  *.sms) WAIT_ARGS+=(--probe ram:0:2) ;;                       # Zillion: Master System RAM
  *) WAIT_ARGS+=(--system "$("$PY" -c 'import sys; sys.path.insert(0, sys.argv[1]); import systems; print(systems.system_for_rom(sys.argv[2]) or "")' "$APP/bridge" "$ROM" 2>/dev/null)" --core "$ACORE") ;;
esac
"$PY" "$APP/bridge/ra_wait.py" "${WAIT_ARGS[@]}" > "$LOGS/ra_wait.log" 2>&1 &
PIDS+=($!)

if [ "${BRIDGE:-0}" = 1 ]; then
  "$PY" "$APP/bridge/ra_bridge.py" --rom "$ROM" --core "$ACORE" --wait-log "$LOGS/retroarch.log" > "$LOGS/bridge.log" 2>&1 &
  PIDS+=($!)
fi

# ---- what the player does, on this session's screen. It stays up (it is also the window DroidDeck needs
# for picture-in-picture) until the player stops: msgbox.py --stop, where neither the controller nor a stray tap
# can end the game (a tap on Stop playing, then on Stop in a second question).
EXTRA=
[ "${CLIENT:-}" = gl ] && EXTRA="
Gauntlet Legends, once: in RetroArch's Quick Menu > Core Options, set Count Per Op to 1 for this game."
MSG="1. On a handheld with one screen, press Home first, and leave DroidDeck's small window open: without it DroidDeck pauses and no items arrive. (Or set DroidDeck's Background behavior to Never: Steam tab > Options > Session.) Keep RetroArch in front; Android pauses it otherwise.

2. Open RetroArch, choose Load Content, and pick:
   $SHOWN
   with the core $ACORE_NAME.
   Or tap Start in RetroArch in the Droidipelago app.

3. Once only, in RetroArch: Settings > Network > Network Commands ON (port 55355). This needs a RetroArch nightly from 25 March 2026 or later (it may still call itself 1.22.2), or a release after 1.22.2: the 1.22.2 release and older cannot be reached.$EXTRA

Droidipelago connects to the game by itself once it is running; RetroArch then shows \"Archipelago: connected to the room\". If the screen turns off, open DroidDeck once after turning it back on, then go back to RetroArch."

# What has gone wrong, if anything, from ra_wait.py's state: nothing answering for a while (Network Commands
# off, or a RetroArch too old to have them), or RetroArch answering with no game for a while (most often the
# core is missing, so the game never loaded). RA_APP_WARN_AFTER: seconds before saying so (default 180).
WARN_AFTER=${RA_APP_WARN_AFTER:-180}
T0=$(date +%s)
ra_state() { sed -n "s/^$1=//p" "$RA_STATE" 2>/dev/null | tr -d '\r' | head -1; }
minutes() { [ "$1" = 1 ] && echo "1 minute" || echo "$1 minutes"; }
ra_problem() {
  local st since now
  st=$(ra_state STATE); since=$(ra_state SINCE); now=$(date +%s)
  case "$since" in ''|*[!0-9]*) since=$T0 ;; esac
  [ "$since" -lt "$T0" ] && since=$T0
  [ $((now - since)) -ge "$WARN_AFTER" ] || return 0
  case "$st" in
    answering) echo "RetroArch answers, but no game has been running in it for $(minutes $(( (now - since) / 60 ))). If you loaded the game and RetroArch showed an error or stayed in its menu, the core $ACORE_NAME is probably missing: in RetroArch, open Main Menu > Online Updater > Core Downloader, get $ACORE_NAME, then load the game again." ;;
    running) ;;
    *) echo "Droidipelago has not reached RetroArch for $(minutes $(( (now - since) / 60 ))). If the game is already running in RetroArch, either Network Commands is off (step 3 below), or this RetroArch is from before 25 March 2026 (the 1.22.2 release or older), which Droidipelago cannot reach. The guide (README.txt, \"Play in the RetroArch app instead\") says where to get a newer one." ;;
  esac
}

if [ -n "${AP_SELFTEST:-}" ]; then              # (tools/test-norom.sh: what would be shown, then stop)
  echo "!! self-test: waiting for the RetroArch app to run $SHOWN with $ACORE_FILE"
  sleep 3                                         # (ra_wait.py writes its first line and its state)
  PROBLEM=$(ra_problem); [ -n "$PROBLEM" ] && echo "!! self-test: $PROBLEM"
  cp "$SHARED/play/retroarch-start.txt" "$RA_STATE" "$LOGS/" 2>/dev/null   # (play/'s copies go when the session ends)
  "$PY" "$APP/msgbox.py" --stop --seconds 2 --png "$LOGS/retroarch-app.png" --title "Play in the RetroArch app" "${PROBLEM:+$PROBLEM

}$MSG" 2>&1 | grep '^msgbox'
  exit 0
fi

# Shown again every two minutes, so a problem appears without the player doing anything (never while the player is
# being asked whether to stop: msgbox.py waits for that answer).
while :; do
  PROBLEM=$(ra_problem); TITLE="Play in the RetroArch app"
  [ "$(ra_state STATE)" = running ] && TITLE="Playing in the RetroArch app: connected"
  [ -n "$PROBLEM" ] && { TITLE="Droidipelago cannot reach the game in RetroArch"; echo "!! $PROBLEM"; }
  "$PY" "$APP/msgbox.py" --stop --seconds 120 --title "$TITLE" "${PROBLEM:+$PROBLEM

}$MSG" > "$LOGS/msgbox.log" 2>&1
  rc=$?
  [ "$rc" = 0 ] && break                             # the player stopped
  [ "$rc" = 1 ] && { echo "!! the message could not be shown; waiting until the session ends"; while [ ! -f "$LOGS/.stop" ]; do sleep 5; done; break; }
done
echo "== the player stopped (RetroArch app route)"
exit 0
