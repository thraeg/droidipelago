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
  GAME_NAME=Meritous; GAME_CMD=("$APP/meritous/meritous"); GAME_LIBS=$APP/meritous/lib:$APP/pcgames/lib:$APP/runtime/lib
  ;;
doom|doom2|heretic)
  # APDOOM (Crispy DOOM and Crispy Heretic with Archipelago built in), from build/04f-apdoom.sh. launch.sh
  # found the player's IWAD. APDOOM loads its own APDOOM.WAD or APHERETIC.WAD from the folder it runs in, and
  # keeps its saves there (AP_<seed>_<slot>), so it runs in a folder of this game's own.
  GD=$DATA/game; mkdir -p "$GD"
  A=$APP/apdoom
  ln -sfn "$A/APDOOM.WAD" "$GD/APDOOM.WAD"; ln -sfn "$A/APHERETIC.WAD" "$GD/APHERETIC.WAD"
  if [ "$PCGAME" = heretic ]; then BIN=crispy-heretic; GAME_NAME=Heretic; else BIN=crispy-doom; GAME_NAME=DOOM; fi
  [ "$PCGAME" = doom2 ] && GAME_NAME="DOOM II"
  # Crispy reads a pad only when told to, and no button opens its menu unless one is set. Its pad settings
  # are split between its two settings files (use_joystick and the buttons in the first, the pad and its
  # axes in the second), and each ignores the other's lines, so both start with the whole block. The game
  # keeps both files up to date itself after that, so changes made in its own menus stay. The joyb_ lines
  # name Crispy's "virtual" buttons 0 to 19, each standing for an SDL button: by default the same number
  # (A 0, B 1, X 2, Y 3, Back 4, Start 6, left stick 7, right stick 8, shoulders 9 and 10, D-pad 11 to 14).
  # Crispy reads the triggers as SDL buttons 21 (left) and 22 (right), past its 20 virtual ones, so fire goes
  # on virtual button 15 (SDL's "misc" button, which a handheld's pad does not have) pointed at the right
  # trigger by joystick_physical_button15.
  PADCFG=$(cat <<'CFG'
use_joystick 1
use_gamepad 1
joystick_guid "00000000000000000000000000000000"
joystick_index 0
joystick_x_axis 2
joystick_y_axis 1
joystick_strafe_axis 0
joystick_look_axis -1
joystick_physical_button15 22
joyb_fire 15
joyb_use 0
joyb_speed 9
joyb_strafe -1
joyb_menu_activate 6
joyb_toggle_automap 4
joyb_prevweapon 2
joyb_nextweapon 3
joyb_useartifact 1
joyb_invleft 13
joyb_invright 14
CFG
)
  for f in default.cfg extra.cfg; do [ -s "$GD/$f" ] || echo "$PADCFG" > "$GD/$f"; done
  GAME_CMD=("$A/$BIN" -iwad "$IWAD" -config "$GD/default.cfg" -extraconfig "$GD/extra.cfg"
            -game "$PCGAME" -apserver "${SERVER#*://}" -applayer "$SLOT")   # (it tries wss:// and then ws:// itself)
  [ -n "$PASSWORD" ] && GAME_CMD+=(-password "$PASSWORD")
  GAME_LIBS=$A/lib:$APP/pcgames/lib:$APP/runtime/lib
  ;;
esac

cd "$GD" || exit 1
n=0; until x_ready || [ "$n" -ge 15 ]; do sleep 1; n=$((n + 1)); done
[ "$n" -gt 0 ] && echo "== waited ${n}s for the display"
# Wait until the room answers (the text client beside the game has joined; launch.sh's loop wakes a paused
# room meanwhile). APDOOM gives up on a room that does not answer within about a minute and stops with an
# error box, so the game starts only once the room is there, or after a minute and a half regardless.
n=0; until grep -q '^Connected$\|has joined' "$LOGS/client.log" 2>/dev/null || [ "$n" -ge 90 ]; do sleep 2; n=$((n + 2)); done
if [ "$n" -ge 90 ]; then echo "== the room has not answered after ${n}s; starting the game anyway"
elif [ "$n" -gt 0 ]; then echo "== the room answered after ${n}s"; fi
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
