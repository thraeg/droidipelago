# Sourced by launch.sh for PC games (EMU=pcgame). pcgame.py has made the game ready from its recipe and worked out its
# command (PG_PROGRAM, PG_ARGS, PG_ENV, PG_FOLDER). The game joins the room itself, with the slot and room address from the
# game file; Archipelago's text client, started by launch.sh, joins the same slot beside it for the companion page.
# Closing the game ends everything. What differs between the kinds of game is here; what differs between games is in
# their recipes.
GAME_NAME=$PG_TITLE
case "$PG_KIND" in
bundled)
  # The libraries beside the program, then those that several PC games share.
  GAME_CMD=("$PG_PROGRAM")
  GAME_LIBS=$(dirname "$PG_PROGRAM")/lib:$APP/pcgames/lib:$APP/runtime/lib
  ;;
steam-linux|linux-download)
  # A program from outside the runtime: the player's Steam game in its modded copy, or a downloaded game. This script
  # already runs under DroidDeck's FEX, so the game starts directly (droiddeck-fex called from inside FEX cannot find
  # FEX's own program). steam_appid.txt in a Steam copy keeps the game from asking Steam to restart it, so Steam's own
  # client need not be running, which also leaves its memory to the game.
  # The runtime's Mono settings must not reach the game's own Mono: with them its mods hang while loading.
  GAME_CMD=(env -u MONO_CFG_DIR -u MONO_GAC_PREFIX -u MONO_CRASH_NOFILE -u MONO_WINFORMS_XIM_STYLE "$PG_PROGRAM")
  # Nothing from the runtime's own lib folders, but DroidDeck's own (its Vulkan layer among them) must stay:
  # without them the game's window aborts in Gamescope's Vulkan layer.
  GAME_LIBS=$(printf '%s' "$LD_LIBRARY_PATH" | tr ':' '\n' | grep -v "^$APP/" | paste -sd:); GAME_PRELOAD=
  ;;
steam-windows|windows-download)
  # A Windows game (the copy pcgame.py made), started under DroidDeck's Proton by Droidipelago.sh's native loop:
  # droiddeck-proton-run cannot be started from here, under translation. proton_game stands in for the game's process:
  # it hands the start over and waits for the game to end.
  proton_game() {
    rm -f "$AP_PROTON_REQ/pid" "$AP_PROTON_REQ/rc" "$AP_PROTON_REQ/stop"
    { printf 'PREFIX=%s\nEXE=%s\nLOG=%s\n' "$PG_APPID" "$PG_PROGRAM" "$LOGS/game.log"
      for a in "${PG_ARGS[@]}"; do printf 'ARG=%s\n' "$a"; done; } > "$AP_PROTON_REQ/go.tmp" &&
      mv "$AP_PROTON_REQ/go.tmp" "$AP_PROTON_REQ/go"
    # Stopped from here (the player closed Droidipelago's side first): the loop stops the game.
    trap 'touch "$AP_PROTON_REQ/stop"; exit 143' TERM INT
    n=0; until [ -f "$AP_PROTON_REQ/pid" ] || [ "$n" -ge 30 ]; do sleep 1; n=$((n + 1)); done
    [ -f "$AP_PROTON_REQ/pid" ] || { echo "== the Proton starter did not answer"; exit 70; }
    until [ -f "$AP_PROTON_REQ/rc" ]; do sleep 1 & wait $!; done
    exit "$(cat "$AP_PROTON_REQ/rc")"
  }
  GAME_CMD=(proton_game)
  ;;
archipelago)
  # The game is a client of Archipelago's own (APQuest) or of an .apworld: its window is the whole game, with its own
  # connection to the room. It is not one of the bundled client's dialogs, so AP_HEADLESS does not apply.
  GAME_CMD=(env -u AP_HEADLESS "$PY" "$APP/run_client.py" --component "$PG_PROGRAM"); PG_FOLDER=$AP
  GAME_LIBS=$LD_LIBRARY_PATH
  ;;
esac
# FEX's full memory-ordering emulation (TSO), for games that crash or hang without it.
[ "$PG_STRICT" = 1 ] && export FEX_TSOENABLED=1 FEX_VECTORTSOENABLED=1 FEX_MEMCPYSETTSOENABLED=1 FEX_HALFBARRIERTSOENABLED=1 FEX_X87REDUCEDPRECISION=0
WINDOWS=; case "$PG_KIND" in steam-windows|windows-download) WINDOWS=1 ;; esac
if [ -z "$WINDOWS" ]; then
  GAME_CMD+=("${PG_ARGS[@]}")
  # (env sets the recipe's variables as data; recipe.py refuses those that would change which code runs.)
  [ "${#PG_ENV[@]}" = 0 ] || GAME_CMD=(env "${PG_ENV[@]}" "${GAME_CMD[@]}")
fi
# One core: for games whose threads race under translation. The core is the highest this process may use now (Android
# sometimes limits a session to its small cores, and asking for one outside that set fails).
if [ "$PG_ONE_CORE" = 1 ] && command -v taskset >/dev/null 2>&1; then
  CORE=$(taskset -pc $$ 2>/dev/null | sed 's/.*: //' | tr ',' '\n' | tail -1 | sed 's/.*-//')
  [ -n "$CORE" ] && { GAME_CMD=(taskset -c "$CORE" "${GAME_CMD[@]}"); echo "== $GAME_NAME on core $CORE"; }
fi

cd "$PG_FOLDER" || exit 1
n=0; until x_ready || [ "$n" -ge 15 ]; do sleep 1; n=$((n + 1)); done
[ "$n" -gt 0 ] && echo "== waited ${n}s for the display"
# Wait until the room answers (the text client beside the game has joined; launch.sh's loop wakes a paused
# room meanwhile). APDOOM gives up on a room that does not answer within about a minute and stops with an
# error box, so the game starts only once the room is there, or after a minute and a half regardless.
# (A game that does not talk to the room itself, such as Undertale, starts at once: wait_for_room in its recipe.)
n=0; [ "$PG_WAIT" = 0 ] && n=-1
[ "$n" = 0 ] && until grep -q '^Connected$\|has joined' "$LOGS/client.log" 2>/dev/null || [ "$n" -ge 90 ]; do sleep 2; n=$((n + 2)); done
if [ "$n" -ge 90 ]; then echo "== the room has not answered after ${n}s; starting the game anyway"
elif [ "$n" -gt 0 ]; then echo "== the room answered after ${n}s"; fi
ATTEMPT=0
while :; do
  ATTEMPT=$((ATTEMPT + 1)); STARTED=$(date +%s)
  # (Its output line by line, for the log, through coreutils' stdbuf helper, in runtime/lib; not
  # for the Steam games, which start through droiddeck-fex, a script for DroidDeck's own native Python.)
  if [ -n "$WINDOWS" ]; then
    ( "${GAME_CMD[@]}" ) >> "$LOGS/launcher-proton.log" 2>&1 &     # (the game's own output goes to game.log)
  else
    LD_LIBRARY_PATH="$GAME_LIBS" LD_PRELOAD=${GAME_PRELOAD-$APP/runtime/lib/libstdbuf.so} _STDBUF_O=L "${GAME_CMD[@]}" > "$LOGS/game.log" 2>&1 &
  fi
  GPID=$!
  echo "== $GAME_NAME started (attempt $ATTEMPT)"
  wait "$GPID"; RC=$?
  RAN=$(( $(date +%s) - STARTED ))
  echo "== $GAME_NAME exited ($RC) after ${RAN}s"
  # A crash in the first half minute is a start-up problem, not the player quitting: try again, up to three times.
  if [ "$RC" -ge 128 ] && [ "$RC" != 143 ] && [ "$RAN" -lt 30 ] && [ "$ATTEMPT" -lt 3 ]; then
    cp "$LOGS/game.log" "$LOGS/game-crashed-$ATTEMPT.log" 2>/dev/null; sleep 2; continue
  fi
  if [ "$RC" = 3 ] && [ "$PG_KIND" = archipelago ]; then
    stop_early "$(basename "$GAMEFILE")

Archipelago has no \"$PG_PROGRAM\". It comes with the game's .apworld file: put that in the Droidipelago/apworlds folder. If it is there, the name in the recipe may be wrong."
  fi
  if [ "$RC" = 69 ] && [ -n "$WINDOWS" ] && grep -q 'no Proton is installed' "$LOGS/game.log" 2>/dev/null; then
    stop_early "$GAME_NAME is a Windows game, and DroidDeck has not downloaded what it needs to run those (Proton) yet. In DroidDeck, open Steam once and sign in, wait until its downloads have finished, then close it and start this game file again."
  fi
  if [ "$RC" != 0 ] && [ "$RAN" -lt 30 ]; then
    # (Steam's library for games, or the Lua one some use, in the log of a crash: most often a game that found no Steam.)
    HINT=; [ -n "$WINDOWS" ] && grep -qi 'steam_api\|SteamAPI\|luasteam' "$LOGS/game.log" 2>/dev/null && HINT="It may need Steam to be running. If so, whoever wrote its recipe can add  needs_steam: yes .

"
    stop_early "$GAME_NAME stopped while starting (exit code $RC).

${HINT}See Droidipelago/logs/$NAME/game.log, and launcher.log next to it."
  fi
  # Closed again at once without an error: what a game does that insists on being started by Steam, and without this
  # the player would be back at the home screen with no reason. (Proton alone takes several seconds to start.)
  case "$PG_KIND" in steam-windows|windows-download) QUICK=20 ;; steam-linux|linux-download) QUICK=8 ;; *) QUICK=0 ;; esac
  if [ "$RC" = 0 ] && [ "$RAN" -lt "$QUICK" ]; then
    stop_early "$GAME_NAME closed again right after it started, without an error.

If you closed it yourself, all is well. If not, it may only work when Steam starts it. Whoever wrote its recipe can then add  needs_steam: yes  (for a game's Windows version).

See Droidipelago/logs/$NAME/game.log."
  fi
  break
done
emu_ended "$GAME_NAME" "$RC" game.log
exit 0
