# Sourced by launch.sh when the game runs in RetroArch instead of BizHawk (SNES games).
# BizHawk's SNES cores need its "waterbox" sandbox, which cannot run on Android handhelds, so SNES goes
# through RetroArch with the bsnes-mercury core. SNI talks to RetroArch over its network command port.
# RETROARCH=android: the RetroArch app installed on the handheld runs the game instead (launch-retroarch-android.sh).
if [ "${RA_ANDROID:-0}" = 1 ]; then . "$APP/launch-retroarch-android.sh"; fi
RA=$APP/retroarch
RDATA=$DATA/retroarch
mkdir -p "$RDATA/saves" "$RDATA/states" "$RDATA/system" "$RDATA/screenshots"

case "$(echo "$ROM" | tr 'A-Z' 'a-z')" in
  *.sfc|*.smc) CORE=bsnes_mercury_performance_libretro.so ;;
  *) [ -n "${BRIDGE_CORE:-}" ] || stop_early "$(basename "$ROM"): no emulator is set up for this kind of file."
     CORE=${BRIDGE_CORE}_libretro.so ;;
esac
[ -f "$RA/cores/$CORE" ] || stop_early "The emulator core $CORE is missing from the runtime. Replace the Droidipelago/runtime folder with the one from the newest download."

# Created once; RetroArch keeps the player's own changes (button remaps and so on) after that.
RCFG=$RDATA/retroarch.cfg
if [ ! -f "$RCFG" ]; then
  FS=false; [ "$FULLSCREEN" = 1 ] && FS=true
  cat > "$RCFG" <<EOF
network_cmd_enable = "true"
network_cmd_port = "55355"
video_fullscreen = "$FS"
video_driver = "${RA_VIDEO_DRIVER:-gl}"
menu_driver = "rgui"
input_joypad_driver = "${RA_JOYPAD_DRIVER:-sdl2}"
input_autodetect_enable = "true"
joypad_autoconfig_dir = "$RA/autoconfig"
libretro_directory = "$RA/cores"
system_directory = "$RDATA/system"
savefile_directory = "$RDATA/saves"
savestate_directory = "$RDATA/states"
screenshot_directory = "$RDATA/screenshots"
sort_savefiles_enable = "false"
sort_savestates_enable = "false"
autosave_interval = "10"
pause_nonactive = "false"
suspend_screensaver_enable = "false"
quit_press_twice = "false"
config_save_on_exit = "true"
menu_show_online_updater = "false"
video_font_enable = "true"
notification_show_autoconfig = "false"
EOF
fi

# Settings the launcher needs on every start, also in a config RetroArch has since rewritten.
setcfg() {
  if grep -q "^$1 = " "$RCFG"; then sed -i "s|^$1 = .*|$1 = \"$2\"|" "$RCFG"; else echo "$1 = \"$2\"" >> "$RCFG"; fi
}
setcfg network_cmd_enable true
setcfg network_cmd_port 55355
# Same buttons as the BizHawk games: the right stick click (R3) opens RetroArch's menu and the left stick
# click (L3) pauses. (Button numbers are those of the SDL2 controller driver: 7 = L3, 8 = R3.) No button
# combination is used: the usual L+R+Start+Select is Super Metroid's own reset.
setcfg input_menu_toggle_gamepad_combo 0
setcfg input_menu_toggle_btn "${RA_MENU_BTN:-8}"
setcfg input_pause_toggle_btn "${RA_PAUSE_BTN:-7}"

# ---- the player's own RetroArch settings, only if they put a retroarch.cfg in Droidipelago/retroarch
# It is read for its look-and-feel settings. Paths, drivers, button numbers and accounts are NOT taken:
# Android and Linux RetroArch use different ones, and a wrong one stops the game from starting or from being
# controlled. The settings that are taken are listed in ra_import.py. Nothing is looked for anywhere else.
USERCFG=
[ -n "$SHARED" ] && [ -r "$SHARED/retroarch/retroarch.cfg" ] && USERCFG=$SHARED/retroarch/retroarch.cfg
RA_APPEND=()
if [ -n "$USERCFG" ] && "$PY" "$APP/ra_import.py" "$USERCFG" "$RDATA/imported.cfg"; then
  RA_APPEND=(--appendconfig "$RDATA/imported.cfg")
fi

# RetroArch brings its own SDL2, audio and helper libraries.
export LD_LIBRARY_PATH="$RA/usr/lib:$APP/runtime/lib"

if [ -n "${AP_SELFTEST:-}" ]; then
  # Self-test: after N frames' worth of time, take a screenshot and quit, through the network command port.
  (
    sleep $(( AP_SELFTEST / 60 ))
    "$PY" - <<'PYEOF'
import socket, time
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
for cmd, wait in ((b"SCREENSHOT", 2), (b"QUIT", 1), (b"QUIT", 0)):
    s.sendto(cmd, ("127.0.0.1", 55355)); time.sleep(wait)
PYEOF
  ) &
  PIDS+=($!)
fi

# Gauntlet Legends' client needs Mupen64Plus-Next to count one cycle per instruction (its guide sets this
# up on Windows). It is set as a game-specific core option, so other N64 games keep their settings.
if [ "${CLIENT:-}" = gl ]; then
  GOPT=${XDG_CONFIG_HOME:-$HOME/.config}/retroarch/config/Mupen64Plus-Next
  mkdir -p "$GOPT" && GOPT=$GOPT/$(basename "${ROM%.*}").opt
  grep -q '^mupen64plus-CountPerOp = "1"' "$GOPT" 2>/dev/null || { sed -i '/^mupen64plus-CountPerOp/d' "$GOPT" 2>/dev/null; echo 'mupen64plus-CountPerOp = "1"' >> "$GOPT"; }
fi

# ---- BizHawk Client games: the bridge answers the Archipelago client in BizHawk's place and passes its
# memory reads and writes on to RetroArch. It waits for RetroArch's command port by watching the log, and
# carries on across RetroArch restarts, so it is started once.
if [ "${BRIDGE:-0}" = 1 ]; then
  "$PY" "$APP/bridge/ra_bridge.py" --rom "$ROM" --core "${CORE%_libretro.so}" --wait-log "$LOGS/retroarch.log" > "$LOGS/bridge.log" 2>&1 &
  PIDS+=($!)
fi

# The command port stays on this device (LOOPBACK, from launch.sh: build/loopback.c), added to any LD_PRELOAD the
# session already has.
RA_ENV=(env DROIDIPELAGO_LOOPBACK_PORTS=55355)
[ -n "$LOOPBACK" ] && RA_ENV+=("LD_PRELOAD=${LD_PRELOAD:+$LD_PRELOAD:}$LOOPBACK")

cd "$RDATA" || exit 1
ATTEMPT=0
while :; do
  ATTEMPT=$((ATTEMPT + 1)); STARTED=$(date +%s); rm -f "$LOGS/ra.ready"
  "${RA_ENV[@]}" "$RA/usr/bin/retroarch" -v --config "$RCFG" "${RA_APPEND[@]}" -L "$RA/cores/$CORE" "$ROM" > "$LOGS/retroarch.log" 2>&1 &
  EMUPID=$!
  # Let SNI start only once RetroArch has loaded the game and opened its command port.
  (
    n=0
    until grep -q "NetCMD" "$LOGS/retroarch.log" 2>/dev/null || [ "$n" -ge 90 ] || ! kill -0 "$EMUPID" 2>/dev/null; do sleep 1; n=$((n + 1)); done
    sleep 4
    [ "$ATTEMPT" = 1 ] && kill -0 "$EMUPID" 2>/dev/null && port_where udp 55355 RetroArch
    [ -n "${AP_SNI_GO:-}" ] && kill -0 "$EMUPID" 2>/dev/null && touch "$AP_SNI_GO"
    kill -0 "$EMUPID" 2>/dev/null && touch "$LOGS/ra.ready"
  ) &
  wait "$EMUPID"; RC=$?
  RAN=$(( $(date +%s) - STARTED ))
  echo "== RetroArch exited ($RC) after ${RAN}s (attempt $ATTEMPT)"
  # A crash in the first minute is a startup problem, not the player quitting: try again, up to three times.
  if [ "$RC" -ge 128 ] && [ "$RAN" -lt 60 ] && [ "$ATTEMPT" -lt 3 ]; then
    cp "$LOGS/retroarch.log" "$LOGS/retroarch-crashed-$ATTEMPT.log" 2>/dev/null
    sleep 2; continue
  fi
  break
done
emu_ended RetroArch "$RC" retroarch.log
cp "$RDATA"/screenshots/*.png "$LOGS/selftest.png" 2>/dev/null
exit 0
