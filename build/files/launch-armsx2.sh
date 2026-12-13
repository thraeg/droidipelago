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
# Where the disc went, as the player wrote it (PS2_FOLDER) or Droidipelago/patched_games/ps2.
WHERE=$(cat "$DATA/rom/.where" 2>/dev/null); WHERE=${WHERE:-Droidipelago/patched_games/ps2}
echo "== ARMSX2: disc $ROM; waiting for the game on PINE (127.0.0.1:28011)"
GUIDE="Your game disc is ready: $DISC, in the $WHERE folder. Droidipelago stays connected to the room while you play.

1. Press Home. DroidDeck shrinks to a small window and keeps running; leave that window open while you play. (Opening ARMSX2 any other way can pause DroidDeck, and then no items arrive.)
2. Open ARMSX2 and start $DISC from its game list. (If it is not there, add the $WHERE folder to ARMSX2's game folders.) If DroidDeck closes by itself, open the Droidipelago tile again.
3. After the handheld has been asleep, DroidDeck is paused. Open it, tap its play button, press Home and go back to ARMSX2.

Before your first game, in ARMSX2's settings: turn PINE on (port 28011) and turn RetroAchievements Hardcore mode off. To do without the small window, set DroidDeck's Background behavior to Never (Steam tab > Options > Session); step 1 is then not needed."
if [ -n "${AP_SELFTEST:-}" ]; then
  "$PY" "$APP/msgbox.py" --seconds 2 --title "Play $GTITLE in ARMSX2" --png "$LOGS/message.png" "$GUIDE" 2>&1 | grep '^msgbox'
  exit 0
fi
# The player has no client window: when the client has not reached ARMSX2 for three minutes of play time
# (the clock is not used, since DroidDeck may stop everything for a while), one line on the companion page
# says what to check. Said again after the next connection is lost. The state comes from the PINE shim
# (pine_tcp/sitecustomize.py), which writes "up" or "down" to $LOGS/pine.state for the PINE code every PS2
# world shares (pcsx2_interface/pine.py); no file yet means no connection yet.
(
  failing=0; said=0
  while [ ! -f "$LOGS/.stop" ]; do
    nap 15
    if [ "$(cat "$LOGS/pine.state" 2>/dev/null)" = up ]; then failing=0; said=0; else failing=$((failing + 15)); fi
    if [ "$failing" -ge 180 ] && [ "$said" = 0 ]; then
      echo "== ARMSX2 is not answering. Check that the game has started in ARMSX2, that PINE is on in ARMSX2's settings (port 28011), and that RetroAchievements Hardcore mode is off there." | tee -a "$LOGS/client.log"
      said=1
    fi
  done
) &
PIDS+=($!)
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
