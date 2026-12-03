# Sourced by launch.sh for the PC games built into the runtime (EMU=pcgame; PCGAME names the game, from the
# GAME= line of the player's game file). The game joins the room itself, with the slot and room address from
# the game file; Archipelago's text client, started by launch.sh, joins the same slot beside it for the
# companion page. Closing the game ends everything.

case "$PCGAME" in
meritous)
  # Built by build/04e-meritous.sh. It reads its settings (meritous-ap.json), its save (SaveAP.sav) and its
  # data (dat/) from the folder it runs in: a folder of this game's own, with dat/ linked from the runtime.
  GD=$DATA/meritous; mkdir -p "$GD"
  ln -sfn "$APP/meritous/dat" "$GD/dat"
  "$PY" - "$GD/meritous-ap.json" "$SERVER" "$SLOT" "$PASSWORD" <<'PYEOF'
import json, sys
path, server, slot, password = sys.argv[1:5]
# host:port, with or without ws:// or wss:// in front (Meritous puts ws:// in front of an address without one).
scheme = ""
if "://" in server:
    scheme, server = server.split("://", 1)
    scheme += "://"
host, sep, port = server.rpartition(":")
if not sep or not port.isdigit():
    host, port = server, "38281"
with open(path, "w", encoding="utf-8") as f:
    json.dump({"ap-enable": True, "server": scheme + host, "port": int(port),
               "password": password or None, "slotname": slot}, f, indent=4)
PYEOF
  GAME_NAME=Meritous; GAME_CMD=("$APP/meritous/meritous"); GAME_LIBS=$APP/meritous/lib:$APP/runtime/lib
  ;;
esac

cd "$GD" || exit 1
n=0; until x_ready || [ "$n" -ge 15 ]; do sleep 1; n=$((n + 1)); done
[ "$n" -gt 0 ] && echo "== waited ${n}s for the display"
ATTEMPT=0
while :; do
  ATTEMPT=$((ATTEMPT + 1)); STARTED=$(date +%s)
  # (Its output line by line, for the log, through coreutils' stdbuf helper, which comes with snes9x-nwa.)
  LD_LIBRARY_PATH="$GAME_LIBS" LD_PRELOAD=$APP/snes9x/lib/libstdbuf.so _STDBUF_O=L "${GAME_CMD[@]}" > "$LOGS/game.log" 2>&1 &
  GPID=$!
  echo "== $GAME_NAME started (attempt $ATTEMPT)"
  wait "$GPID"; RC=$?
  RAN=$(( $(date +%s) - STARTED ))
  echo "== $GAME_NAME exited ($RC) after ${RAN}s"
  # A crash in the first half minute is a start-up problem, not the player quitting: try again, up to three times.
  if [ "$RC" -ge 128 ] && [ "$RC" != 143 ] && [ "$RAN" -lt 30 ] && [ "$ATTEMPT" -lt 3 ]; then
    cp "$LOGS/game.log" "$LOGS/game-crashed-$ATTEMPT.log" 2>/dev/null; sleep 2; continue
  fi
  if [ "$RC" != 0 ] && [ "$RAN" -lt 30 ]; then
    stop_early "$GAME_NAME stopped while starting (exit code $RC).

See Droidipelago/logs/$NAME/game.log, and launcher.log next to it."
  fi
  break
done
exit 0
