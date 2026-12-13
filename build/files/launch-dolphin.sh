# Sourced by launch.sh for GameCube games (EMU=dolphin). The game runs in Dolphin, the Android GameCube emulator,
# outside DroidDeck, and the player starts it from Dolphin's own game list. The Archipelago client, started by
# launch.sh, keeps trying Dolphin's GDB stub on 127.0.0.1:2345 until the game is there (dme_shim/, in place of
# the dolphin_memory_engine module the clients use). As with ARMSX2 (launch-armsx2.sh), a window here shows what
# to do and stays open: DroidDeck needs a window to keep the session in picture-in-picture, and closing it is how
# the player ends the session.
#
# How Dolphin's stub behaves decides what the player is told (docs/NATIVE-EMULATORS.md):
# - It is turned on by GDBPort in Dolphin's settings, which the app has no page for. With it on, Dolphin holds
#   the game at a black screen when it starts, until the client connects. Set for every game, that would keep all
#   the player's other games from starting, so Droidipelago writes a settings file for this game's id only, which
#   the player copies into Dolphin's GameSettings folder once (only Dolphin and Android's Files app can write there).
# - RetroAchievements Hardcore mode keeps the stub off: the same file turns Hardcore off for this game.
# - It takes one connection for each time the game starts: when the client has gone (the session ended, DroidDeck
#   was paused for too long), the game has to be started again in Dolphin.

DISC=$(basename "$ROM")
WHERE=$(cat "$DATA/rom/.where" 2>/dev/null); WHERE=${WHERE:-Droidipelago/patched_games/gamecube}
GAMEID=$(cat "$DATA/rom/.gameid" 2>/dev/null)
# The settings file goes to Droidipelago/patched_games/gamecube, wherever the disc is, so the player guide can name one place.
mkdir "$SHARED/patched_games" 2>/dev/null; mkdir "$SHARED/patched_games/gamecube" 2>/dev/null
INI=$GAMEID.ini
case "$GAMEID" in
  [A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9][A-Z0-9])
    printf '%s\n' "# Made by Droidipelago (unofficial): lets its Archipelago client reach $GTITLE in Dolphin." \
      "# Copy this file into Dolphin's GameSettings folder. Delete it there to play without Archipelago." \
      "[Dolphin.General]" "GDBPort = 2345" "[Achievements.Achievements]" "HardcoreEnabled = False" > "$SHARED/patched_games/gamecube/$INI"
    # What the game's own setup guide asks for, dual core off say (gamecube.py reads it from there).
    [ ! -s "$DATA/rom/.dolphincore" ] || { echo "[Core]"; cat "$DATA/rom/.dolphincore"; } >> "$SHARED/patched_games/gamecube/$INI" ;;
  *) INI="the settings file" ;;
esac
echo "== Dolphin: disc $ROM (${GAMEID:-no game id}); waiting for the game on 127.0.0.1:2345"
GUIDE="Your game disc is ready: $DISC, in the $WHERE folder. Droidipelago stays connected to the room while you play.

1. Press Home. DroidDeck shrinks to a small window and keeps running; leave that window open while you play. (Opening Dolphin any other way can pause DroidDeck, and then no items arrive.)
2. Open Dolphin and start ${GTITLE:-the game} from its list. The screen stays black until Droidipelago connects, up to a minute. If DroidDeck closes by itself, open the Droidipelago tile again.
3. After the handheld has been asleep, DroidDeck is paused. Open it, tap its play button, press Home and go back to Dolphin.

Before the first time: copy $INI from Droidipelago/patched_games/gamecube into Dolphin's GameSettings folder, and add the $WHERE folder to Dolphin (see GAMECUBE in the player guide, README.txt). To do without the small window, set DroidDeck's Background behavior to Never (Steam tab > Options > Session); step 1 is then not needed."
if [ -n "${AP_SELFTEST:-}" ]; then
  "$PY" "$APP/msgbox.py" --seconds 2 --title "Play $GTITLE in Dolphin" --png "$LOGS/message.png" "$GUIDE" 2>&1 | grep '^msgbox'
  exit 0
fi
# Memory for Dolphin, which Android otherwise finds by closing DroidDeck's session. Before the screen that tells the
# player to open Dolphin; it takes a few seconds.
"$PY" "$APP/free_memory.py" 2>&1 | sed 's/^/== /'
# The player has no client window, so the companion page is told when the client has not reached Dolphin for three
# minutes of play time, and when a connection that was there is lost (the game was closed, or the client started
# again: the game has to be started again for a new connection). The state comes from dme_shim.
(
  failing=0; said=0; was=
  while [ ! -f "$LOGS/.stop" ]; do
    nap 15
    now=$(cat "$LOGS/dolphin.state" 2>/dev/null)
    if [ "$now" = up ]; then
      failing=0; said=0
      [ "$was" = up ] || echo "== connected to the game in Dolphin" | tee -a "$LOGS/client.log"
    else
      failing=$((failing + 15))
      [ "$was" = up ] && echo "== the connection to Dolphin has ended. To go on, start the game again in Dolphin." | tee -a "$LOGS/client.log"
    fi
    was=$now
    if [ "$failing" -ge 180 ] && [ "$said" = 0 ]; then
      echo "== Dolphin is not answering. Check that $DISC has been started in Dolphin (if it was already running, close it and start it again), and that $INI from Droidipelago/patched_games/gamecube is in Dolphin's GameSettings folder." | tee -a "$LOGS/client.log"
      said=1
    fi
  done
) &
PIDS+=($!)
"$PY" "$APP/msgbox.py" --seconds 0 --title "Play ${GTITLE:-this game} in Dolphin" --foot "To stop playing, come back to this screen and tap it or press a key." "$GUIDE" > "$LOGS/msgbox.log" 2>&1 &
GUIDE_PID=$!
PIDS+=("$GUIDE_PID")
wait "$GUIDE_PID"
if grep -q '^msgbox: closed by' "$LOGS/msgbox.log"; then
  echo "== the player closed the Dolphin screen; stopping"
else
  # No display for the window: keep the client running until DroidDeck ends the session.
  echo "== could not show the Dolphin screen ($(tail -1 "$LOGS/msgbox.log")); the client keeps running"
  while [ ! -f "$LOGS/.stop" ]; do nap 30; done
fi
exit 0
