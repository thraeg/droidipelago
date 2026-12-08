# Sourced by launch.sh for PlayStation 2 games (EMU=armsx2). The game runs in ARMSX2, the Android PS2
# emulator, outside DroidDeck: nothing in the DroidDeck session can start it with the disc loaded (an intent
# does not boot a disc; docs/CONSOLES-TUNING.md, part 2), so the player starts it from ARMSX2's own game list.
# The Archipelago client, started by launch.sh, keeps trying ARMSX2's PINE server on 127.0.0.1:28011 until the
# game is running. This shows the player what to do, in a window that stays open: DroidDeck needs a window to
# keep the session in picture-in-picture, and closing it is how the player ends the session.
#
# Three settings outside Droidipelago must be right, once (the player guide explains each):
# - ARMSX2: PINE on (port 28011), and RetroAchievements Hardcore mode off (Hardcore closes PINE when a game
#   starts).
# - DroidDeck: Background behavior "Never", or the session in picture-in-picture (Home while it is in front);
#   otherwise DroidDeck stops the client as soon as ARMSX2 is in front.

DISC=$(basename "$ROM")
# Where the disc went, as the player wrote it (PS2_FOLDER) or Droidipelago/ps2.
WHERE=$(cat "$DATA/rom/.where" 2>/dev/null); WHERE=${WHERE:-Droidipelago/ps2}
echo "== ARMSX2: disc $ROM; waiting for the game on PINE (127.0.0.1:28011)"
GUIDE="Your game disc is ready: $DISC, in the $WHERE folder. Droidipelago stays connected to the room while you play.

1. Press Home. DroidDeck shrinks to a small window and keeps running.
2. Open ARMSX2 and start $DISC from its game list. (If it is not there, add the $WHERE folder to ARMSX2's game folders.)

Before your first game, in ARMSX2's settings: turn PINE on (port 28011) and turn RetroAchievements Hardcore mode off. If DroidDeck's Background behavior setting is Never, step 1 is not needed."
if [ -n "${AP_SELFTEST:-}" ]; then
  "$PY" "$APP/msgbox.py" --seconds 2 --title "Play $GTITLE in ARMSX2" --png "$LOGS/message.png" "$GUIDE" 2>&1 | grep '^msgbox'
  exit 0
fi
"$PY" "$APP/msgbox.py" --seconds 0 --title "Play ${GTITLE:-this game} in ARMSX2" --foot "To stop playing, come back to this screen and tap it or press a key." "$GUIDE" > "$LOGS/msgbox.log" 2>&1 &
GUIDE_PID=$!
PIDS+=("$GUIDE_PID")
wait "$GUIDE_PID"
if grep -q '^msgbox: closed by' "$LOGS/msgbox.log"; then
  echo "== the player closed the ARMSX2 screen; stopping"
else
  # No display for the window: keep the client running until DroidDeck ends the session.
  echo "== could not show the ARMSX2 screen ($(tail -1 "$LOGS/msgbox.log")); the client keeps running"
  while [ ! -f "$LOGS/.stop" ]; do nap 30; done
fi
exit 0
