#!/bin/bash
# A Steam launch option for Windows games that only start from Steam's own client (the steam-starts recipes. Wargroove:
# its exe carries Steam's DRM wrapper, so Droidipelago cannot start it; docs/STEAM-WINDOWS.md, "Route 1"). Set in Steam as
#     /root/.local/share/archipelago-android/runtime/steam_wrap.sh wargroove %command%
# Steam then runs this, natively, with the game's whole command (Proton and the game) after the game's name.
#
# It does something only when Droidipelago asked for it: its tile writes a one-time request
# (archipelago-android/steam/<game>.request: key=value lines, read as data, never run) and then asks DroidDeck to
# open Steam on the game. Started any other way (the player plays Wargroove from Steam), it only runs the game.
# With a request it starts Archipelago's client for the game beside it, under DroidDeck's FEX, and stops the
# client when the game ends. (Its request also names the folder to copy the logs to.)
game=${1:-}; shift
# This script lives in <base>/runtime; the request is in <base>/steam.
RT=$(cd "$(dirname "$0")" 2>/dev/null && pwd) || exec "$@"
BASE=$(dirname "$RT")
REQ=$BASE/steam/$game.request
FEXRUN=${AP_TEST_FEXRUN:-/usr/local/bin/droiddeck-fex}      # (AP_TEST_FEXRUN: for a test on a PC only)
case "$game" in ""|*[!a-z0-9_-]*) exec "$@" ;; esac
[ -f "$REQ" ] && [ -x "$FEXRUN" ] && [ -x "$RT/runtime/python/bin/python3" ] || exec "$@"

CLIENT=$game; SERVER=; SLOT=; PASSWORD=; LOGS=; PFXUSER=; GAMEDIR=; COPYTO=; MADE=0
while IFS='=' read -r k v; do
  case "$k" in CLIENT) CLIENT=$v ;; SERVER) SERVER=$v ;; SLOT) SLOT=$v ;; PASSWORD) PASSWORD=$v ;; LOGS) LOGS=$v ;;
               PFXUSER) PFXUSER=$v ;; GAMEDIR) GAMEDIR=$v ;; COPYTO) COPYTO=$v ;; MADE) MADE=$v ;; esac
done < "$REQ"
# One start per request, and not a stale one (made more than ten minutes before the game started).
mv -f "$REQ" "$REQ.used"
[ $(( $(date +%s) - ${MADE:-0} )) -le 600 ] && [ -n "$SERVER" ] && [ -d "$LOGS" ] && [ -d "$PFXUSER" ] && [ -d "$GAMEDIR" ] || exec "$@"

echo "== $(date) steam_wrap.sh $game: $(uname -m), client for $SLOT at $SERVER" >> "$LOGS/launcher.log"
# The client reads commands from this pipe (as with the launcher's client), which must never hit end-of-file.
rm -f "$LOGS/client.in"; mkfifo "$LOGS/client.in"; exec 3<>"$LOGS/client.in"
ARGS=(--connect "$SERVER" --nogui); [ -n "$PASSWORD" ] && ARGS+=(--password "$PASSWORD")
( cd "$RT/archipelago" || exit
  unset DD_BINFMT
  # Steam preloads its overlay into everything it starts; Archipelago's client sees it there and then reads no
  # commands. Keep every other preload (DroidDeck's own).
  KEEP=; IFS=': '; for p in ${LD_PRELOAD:-}; do case "$p" in *gameoverlayrenderer*) ;; *) KEEP=${KEEP:+$KEEP:}$p ;; esac; done
  unset IFS; if [ -n "$KEEP" ]; then export LD_PRELOAD=$KEEP; else unset LD_PRELOAD; fi
  AP_SLOT=$SLOT AP_HEADLESS=1 SKIP_REQUIREMENTS_UPDATE=1 PYTHONOPTIMIZE=1 FEX_SILENTLOG=1 \
    exec setsid "$FEXRUN" run --mode on -- "$RT/runtime/python/bin/python3" "$RT/proton_client.py" \
      "$CLIENT" "$PFXUSER" "$GAMEDIR" "${ARGS[@]}" ) <&3 >> "$LOGS/client.log" 2>&1 &
CPID=$!
echo "== client started (pid $CPID)" >> "$LOGS/launcher.log"
# The launcher's own copying stopped with it: the logs also go to Droidipelago/logs/<game> (COPYTO) every ten
# seconds, since DroidDeck may end this session as soon as the game has gone.
copy_logs() { [ -n "$COPYTO" ] && [ -d "$COPYTO" ] && cp "$LOGS"/*.log "$COPYTO/" 2>/dev/null; return 0; }
( while kill -0 "$CPID" 2>/dev/null; do copy_logs; sleep 10; done ) &
COPIER=$!

"$@"; RC=$?

# Wargroove's client ignores SIGTERM, so its whole group gets SIGKILL after a moment.
kill -TERM -- -"$CPID" 2>/dev/null; sleep 2; kill -KILL -- -"$CPID" 2>/dev/null
exec 3>&-; rm -f "$LOGS/client.in"
echo "== $(date) game exited ($RC); client stopped" >> "$LOGS/launcher.log"
kill "$COPIER" 2>/dev/null; copy_logs
exit "$RC"
