# Sourced by launch.sh for 3DS games (EMU=azahar). The game runs in Azahar, the Android 3DS emulator, outside
# DroidDeck, and the player starts it from Azahar's own game list: their own copy, over which Azahar lays the mod that
# launch.sh has already put in Azahar's user folder (azahar.py install; AZ_FOLDER, AZ_RPC and AZ_MOD come from it).
# The Archipelago client, started by launch.sh, keeps trying the game on 127.0.0.1 until it is there. As with ARMSX2
# and Dolphin, a window here shows what to do and stays open: DroidDeck needs a window to keep the session in
# picture-in-picture, and closing it is how the player ends the session.
#
# How Azahar behaves decides what the player is told (docs/NATIVE-EMULATORS.md):
# - Its "RPC server", which the client needs, is a switch in its settings, off by default. It is read from
#   Azahar's settings file, so the screen can ask for it before the game is started and say nothing when it is on.
# - It lists a folder once and remembers that until the app is closed, so it does not see a mod that was added while
#   it was open: after a new mod it has to be closed completely and opened again.

echo "== Azahar: user folder $AZ_FOLDER, RPC server $AZ_RPC, mod $AZ_MOD; waiting for the game on 127.0.0.1"
FIRST=
if [ "$AZ_RPC" != on ]; then
  FIRST="Do this first, once: open Azahar, then Settings > Debug, and turn on Enable RPC Server. Without it Droidipelago cannot reach the game.

"
fi
# A mod made on a computer (GAME=dreamteam) belongs to one room, and nothing tells whether it is this room's: when the
# one in Droidipelago/mods/3ds is the very one played before with another room or slot, the player is asked to check.
if [ -n "${AZ_OTHER:-}" ]; then
  FIRST="${FIRST}Check first: the randomized game in Droidipelago/mods/3ds has not changed since you played it with another room or name ($AZ_OTHER). Each room needs its own, made with Pi'illomizer from that room's .bin file. If this is a new room, make it again and replace the folder; if it is the same room, carry on.

"
fi
CLOSE=; [ "$AZ_MOD" = new ] && CLOSE=" If Azahar was already open, close it completely first (swipe it away in the list of recent apps), or it starts the game without the room's changes."
GUIDE="${FIRST}Your randomized game is ready in Azahar's folder. Droidipelago stays connected to the room while you play.

1. Press Home. DroidDeck shrinks to a small window and keeps running; leave that window open while you play. If it is in the way, drag it partly off the side of the screen. (Opening Azahar any other way can pause DroidDeck, and then no items arrive.)
2. Open Azahar and start your own copy of $GTITLE from its list.$CLOSE If Azahar closes by itself, start the game again; if DroidDeck does, open the Droidipelago tile again.
3. In the game, start a new file for a new room. A file from another room, or from before, does not work.
4. After the handheld has been asleep, DroidDeck is paused. Open it, tap its play button, press Home and go back to Azahar.

To do without the small window, set DroidDeck's Background behavior to Never (Steam tab > Options > Session); step 1 is then not needed. More help: Nintendo 3DS in the player guide, README.txt."
if [ -n "${AP_SELFTEST:-}" ]; then
  "$PY" "$APP/msgbox.py" --seconds 2 --title "Play $GTITLE in Azahar" --png "$LOGS/message.png" "$GUIDE" 2>&1 | grep '^msgbox'
  exit 0
fi
# Memory for Azahar, which Android otherwise finds by closing DroidDeck's session. Before the screen that tells the
# player to open Azahar; it takes a few seconds.
"$PY" "$APP/free_memory.py" 2>&1 | sed 's/^/== /'
# The player has no client window, so the companion page is told when the game is reached, when it is lost, and, after
# three minutes of play time without it, what is the matter. "azahar.py watch" finds that out: from what the client
# logs, and by asking Azahar's RPC server which game is running.
rm -f "$LOGS/azahar.state"
"$PY" "$APP/azahar.py" watch "$GTITLE" "$LOGS/client.log" "$LOGS/azahar.state" "$LOGS/.stop" > "$LOGS/azahar.log" 2>&1 &
PIDS+=($!)
(
  failing=0; said=; was=
  while [ ! -f "$LOGS/.stop" ]; do
    nap 15
    now=$(cat "$LOGS/azahar.state" 2>/dev/null)
    case "$now" in
      up)
        failing=0; said=
        [ "$was" = up ] || echo "== connected to the game in Azahar" | tee -a "$LOGS/client.log" ;;
      unpatched)
        failing=0
        [ "$said" = unpatched ] || echo "== Azahar is running the game without the room's changes. Close Azahar completely (swipe it away in the list of recent apps), open it again and start the game." | tee -a "$LOGS/client.log"
        said=unpatched ;;
      *)
        [ "$was" = up ] && { echo "== the connection to the game in Azahar has stopped. To go on, go back to the game in Azahar, or start it again if it was closed." | tee -a "$LOGS/client.log"; failing=0; said=; }
        failing=$((failing + 15))
        if [ "$failing" -ge 180 ] && [ "$said" != "$now" ]; then
          case "$now" in
            other) WHAT="Azahar is running another game. Start $GTITLE there." ;;
            started) WHAT="$GTITLE is running in Azahar, but the Archipelago client has not reached it yet. If this stays, close the game in Azahar and start it again. If that does not help either, the .apworld may be older than this Azahar and not know how to talk to it: see Nintendo 3DS in the player guide." ;;
            *) WHAT="Azahar is not answering. Check that $GTITLE has been started in Azahar, and that Enable RPC Server is on in Azahar (Settings > Debug). After turning it on, start the game again." ;;
          esac
          echo "== $WHAT" | tee -a "$LOGS/client.log"
          said=$now
        fi ;;
    esac
    was=$now
  done
) &
PIDS+=($!)
"$PY" "$APP/msgbox.py" --seconds 0 --title "Play $GTITLE in Azahar" --foot "To stop playing, come back to this screen and tap it or press a key." "$GUIDE" > "$LOGS/msgbox.log" 2>&1 &
GUIDE_PID=$!
PIDS+=("$GUIDE_PID")
wait "$GUIDE_PID"
if grep -q '^msgbox: closed by' "$LOGS/msgbox.log"; then
  echo "== the player closed the Azahar screen; stopping"
else
  # No display for the window: keep the client running until DroidDeck ends the session.
  echo "== could not show the Azahar screen ($(tail -1 "$LOGS/msgbox.log")); the client keeps running"
  while [ ! -f "$LOGS/.stop" ]; do nap 30; done
fi
exit 0
