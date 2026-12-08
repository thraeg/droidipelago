# Sourced by launch.sh for the PC games built into the runtime, and the Steam games (EMU=pcgame; PCGAME names the game, from the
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
vvvvvv)
  # V6AP (VVVVVV with Archipelago), from build/04g-v6ap.sh. launch.sh found the player's data.zip ($IWAD). Its
  # settings and saves go in a folder of this game's own (-basedir); its fonts and translations, which come
  # from its source rather than data.zip, are in the runtime beside it.
  GD=$DATA/game; mkdir -p "$GD"
  A=$APP/v6ap
  GAME_NAME=VVVVVV
  GAME_CMD=("$A/VVVVVV" -basedir "$GD/" -assets "$IWAD" -langdir "$A/lang/" -fontsdir "$A/fonts/"
            -v6ap_name "$SLOT" -v6ap_ip "${SERVER#*://}")
  [ -n "$PASSWORD" ] && GAME_CMD+=(-v6ap_passwd "$PASSWORD")
  GAME_LIBS=$A/lib:$APP/pcgames/lib:$APP/runtime/lib
  ;;
aquaria)
  # The Aquaria randomizer, from build/04h-aquaria.sh. It runs in a folder that looks like an Aquaria game
  # folder: everything in the player's own copy ($IWAD, found by launch.sh) linked in, with the randomizer's
  # files beside it, which it lays over the game's own. It keeps its settings and saves in ~/.Aquaria_Randomizer
  # (a save per room and slot).
  GD=$DATA/game; mkdir -p "$GD"
  A=$APP/aquaria
  ls "$IWAD" | while read -r e; do
    case "$e" in randomizer_files|usersettings.xml|cacert.pem|aquaria_randomizer) continue ;; esac
    ln -sfn "$IWAD/$e" "$GD/$e"
  done
  ln -sfn "$A/randomizer_files" "$GD/randomizer_files"; ln -sfn "$A/cacert.pem" "$GD/cacert.pem"
  # Its settings, in ~/.Aquaria_Randomizer/preferences: full screen at the screen's own size, with the pad on.
  # Set the first time, and again while they still hold its own default size, 800x600, which draws in a corner
  # of a handheld's screen; after that it keeps them itself, so a size chosen in its options stays.
  PREFS=$HOME/.Aquaria_Randomizer/preferences; mkdir -p "$PREFS"; US=$PREFS/usersettings.xml
  if [ ! -s "$US" ] || grep -q 'resx="800" resy="600"' "$US"; then
    SIZE=$("$PY" - <<'PYEOF' 2>/dev/null
import ctypes, ctypes.util
x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
x.XOpenDisplay.restype = ctypes.c_void_p
x.XOpenDisplay.argtypes = [ctypes.c_char_p]
d = x.XOpenDisplay(None)
for f in (x.XDefaultScreen, x.XDisplayWidth, x.XDisplayHeight):
    f.argtypes = [ctypes.c_void_p] + ([ctypes.c_int] if f is not x.XDefaultScreen else [])
s = x.XDefaultScreen(d)
print(x.XDisplayWidth(d, s), x.XDisplayHeight(d, s))
PYEOF
)
    read -r SW SH <<< "$SIZE"; SW=${SW:-1280}; SH=${SH:-720}
    echo "== Aquaria settings: full screen, ${SW}x${SH}"
    [ -s "$US" ] && cp "$US" "$US.tmp" || cp "$A/usersettings.xml" "$US.tmp"
    sed -e "s/resx=\"[0-9]*\"/resx=\"$SW\"/; s/resy=\"[0-9]*\"/resy=\"$SH\"/; s/full=\"[0-9]*\"/full=\"1\"/" \
      -e 's/<JoystickEnabled on="[0-9]*"/<JoystickEnabled on="1"/' "$US.tmp" > "$US" && rm -f "$US.tmp"
  fi
  # Without AQUARIA_DATA_PATH it reads its data from the folder its program is in (the runtime's).
  export AQUARIA_DATA_PATH=$GD
  GAME_NAME=Aquaria
  GAME_CMD=("$A/aquaria_randomizer" --name "$SLOT" --server "${SERVER#*://}")
  [ -n "$PASSWORD" ] && GAME_CMD+=(--password "$PASSWORD")
  GAME_LIBS=$A/lib:$APP/pcgames/lib:$APP/runtime/lib
  ;;
hollowknight|stardew)
  # A Steam game (x86-64) from the player's own copy, in the modded copy launch.sh had steam_mods.py build
  # ($IWAD is its program). This script already runs under DroidDeck's FEX, so the game starts directly
  # (droiddeck-fex called from inside FEX cannot find FEX's own program). The Mono games these are need FEX's
  # full memory-ordering emulation (TSO): without it MonoMod crashes or hangs while the mods load.
  # steam_appid.txt in the copy keeps the game from asking Steam to restart it, so Steam's own client need
  # not be running, which also leaves its memory to the game.
  GD=$(dirname "$IWAD")
  export FEX_TSOENABLED=1 FEX_VECTORTSOENABLED=1 FEX_MEMCPYSETTSOENABLED=1 FEX_HALFBARRIERTSOENABLED=1 FEX_X87REDUCEDPRECISION=0
  if [ "$PCGAME" = hollowknight ]; then
    # The Archipelago mod's connection menu starts filled in from its settings file.
    "$PY" "$APP/steam_mods.py" hk-settings "${SERVER#*://}" "$SLOT" "$PASSWORD" >> "$LOGS/steam_mods.log" 2>&1
    GAME_NAME="Hollow Knight"
  else
    # StardewArchipelago asks for the room on the new-farm screen and keeps it in the save. SMAPI opens no
    # terminal window of its own.
    export SMAPI_NO_TERMINAL=true
    GAME_NAME="Stardew Valley"
  fi
  # The runtime's Mono settings must not reach the game's own Mono: with them its mods hang while loading.
  GAME_CMD=(env -u MONO_CFG_DIR -u MONO_GAC_PREFIX -u MONO_CRASH_NOFILE -u MONO_WINFORMS_XIM_STYLE "$IWAD")
  # Hollow Knight's Modding API caches its reflection data on several threads at once (Parallel.ForEach in
  # ReflectionHelper.CacheFields), which races under FEX even with TSO: the start hangs at "Constructing mod
  # ArchipelagoMod" and then crashes, most times. On one core it loads every time and still runs at the
  # screen's 120 fps on the Thor. The core: the highest this process may use now (Android sometimes limits a
  # session to its small cores, and asking for one outside that set fails).
  if [ "$PCGAME" = hollowknight ] && command -v taskset >/dev/null 2>&1; then
    CORE=$(taskset -pc $$ 2>/dev/null | sed 's/.*: //' | tr ',' '\n' | tail -1 | sed 's/.*-//')
    [ -n "$CORE" ] && { GAME_CMD=(taskset -c "$CORE" "${GAME_CMD[@]}"); echo "== Hollow Knight on core $CORE"; }
  fi
  # Nothing from the runtime's own lib folders, but DroidDeck's own (its Vulkan layer among them) must stay:
  # without them the game's window aborts in Gamescope's Vulkan layer.
  GAME_LIBS=$(printf '%s' "$LD_LIBRARY_PATH" | tr ':' '\n' | grep -v "^$APP/" | paste -sd:); GAME_PRELOAD=
  ;;
undertale)
  # A Windows game (the patched copy launch.sh had steam_mods.py build, $IWAD), started under DroidDeck's Proton
  # by Droidipelago.sh's native loop: droiddeck-proton-run cannot be started from here, under translation.
  # proton_game stands in for the game's process: it hands the start over and waits for the game to end.
  GD=$(dirname "$IWAD")
  GAME_NAME=Undertale
  proton_game() {
    rm -f "$AP_PROTON_REQ/pid" "$AP_PROTON_REQ/rc" "$AP_PROTON_REQ/stop"
    printf 'PREFIX=%s
EXE=%s
LOG=%s
' "$PROTON_APPID" "$IWAD" "$LOGS/game.log" > "$AP_PROTON_REQ/go.tmp" &&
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
apquest)
  # APQuest is a game inside Archipelago itself: its client's window (Kivy) is the whole game, with its own
  # connection to the room. patch_ap.py (10) adds the pad; Kivy reads the full-screen setting from the
  # environment. Its window is not one of the bundled client's dialogs, so AP_HEADLESS does not apply.
  GD=$DATA/game; mkdir -p "$GD"
  GAME_NAME=APQuest
  GAME_CMD=(env -u AP_HEADLESS KCFG_GRAPHICS_FULLSCREEN=auto "$PY" -c 'import os, sys
os.chdir(sys.argv[1]); sys.path.insert(0, sys.argv[1])
from worlds.apquest.client.launch import launch_ap_quest_client
launch_ap_quest_client(*sys.argv[2:])' "$AP" --connect "$SERVER" --name "$SLOT")
  [ -n "$PASSWORD" ] && GAME_CMD+=(--password "$PASSWORD")
  GAME_LIBS=$LD_LIBRARY_PATH
  ;;
esac

cd "$GD" || exit 1
n=0; until x_ready || [ "$n" -ge 15 ]; do sleep 1; n=$((n + 1)); done
[ "$n" -gt 0 ] && echo "== waited ${n}s for the display"
# Wait until the room answers (the text client beside the game has joined; launch.sh's loop wakes a paused
# room meanwhile). APDOOM gives up on a room that does not answer within about a minute and stops with an
# error box, so the game starts only once the room is there, or after a minute and a half regardless.
# (Undertale does not talk to the room itself: its client passes files to it, so it starts at once.)
n=0; [ "$PCGAME" = undertale ] && n=-1
[ "$n" = 0 ] && until grep -q '^Connected$\|has joined' "$LOGS/client.log" 2>/dev/null || [ "$n" -ge 90 ]; do sleep 2; n=$((n + 2)); done
if [ "$n" -ge 90 ]; then echo "== the room has not answered after ${n}s; starting the game anyway"
elif [ "$n" -gt 0 ]; then echo "== the room answered after ${n}s"; fi
ATTEMPT=0
while :; do
  ATTEMPT=$((ATTEMPT + 1)); STARTED=$(date +%s)
  # (Its output line by line, for the log, through coreutils' stdbuf helper, which comes with snes9x-nwa; not
  # for the Steam games, which start through droiddeck-fex, a script for DroidDeck's own native Python.)
  if [ "$PCGAME" = undertale ]; then
    ( "${GAME_CMD[@]}" ) >> "$LOGS/launcher-proton.log" 2>&1 &     # (the game's own output goes to game.log)
  else
    LD_LIBRARY_PATH="$GAME_LIBS" LD_PRELOAD=${GAME_PRELOAD-$APP/snes9x/lib/libstdbuf.so} _STDBUF_O=L "${GAME_CMD[@]}" > "$LOGS/game.log" 2>&1 &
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
  if [ "$RC" != 0 ] && [ "$RAN" -lt 30 ]; then
    stop_early "$GAME_NAME stopped while starting (exit code $RC).

See Droidipelago/logs/$NAME/game.log, and launcher.log next to it."
  fi
  break
done
emu_ended "$GAME_NAME" "$RC" game.log
exit 0
