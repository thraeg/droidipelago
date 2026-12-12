# Sourced by launch.sh when an SNES game runs in snes9x-nwa instead of RetroArch.
# Kirby's Dream Land 3 and Yoshi's Island do not work with RetroArch (their setup guides say so); snes9x-nwa is
# one of the emulators they support. SNI talks to it over its "emulator network access" server, which listens
# on port 48879 (0xBEEF), the first port SNI looks at (SNI tries the next nine too, which Snes9x moves to if
# that port is still held by a game that has just closed). Other SNES games can use it too with
# SNES_EMULATOR=snes9x in Droidipelago/settings.conf. Built from source by build/04c-snes9x.sh.
SX=$APP/snes9x
SDATA=$DATA/snes9x
[ -x "$SX/snes9x-gtk" ] || stop_early "The snes9x-nwa emulator is missing from the runtime. Replace the Droidipelago/runtime folder with the one from the newest download."
mkdir -p "$SDATA/config/snes9x"

# GTK, the toolkit Snes9x's window is made with, comes with the runtime and must find its own pieces there.
export GDK_PIXBUF_MODULE_FILE=$SDATA/loaders.cache
sed "s|@PIXBUF@|$SX/pixbuf|g" "$SX/pixbuf/loaders.cache.in" > "$GDK_PIXBUF_MODULE_FILE"
export GSETTINGS_SCHEMA_DIR=$SX/schemas GSETTINGS_BACKEND=memory NO_AT_BRIDGE=1
export XDG_DATA_DIRS="$SX/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"   # its MIME database
export XDG_CONFIG_HOME=$SDATA/config          # Snes9x keeps its settings in $XDG_CONFIG_HOME/snes9x
S9X_LIBS="$SX/lib:$APP/runtime/lib"

# Settings the launcher needs, and the controller's buttons on first start (see s9x_config.py). The helper
# opens the controller through the same SDL library that Snes9x uses, so it runs with Snes9x's libraries.
LD_LIBRARY_PATH="$S9X_LIBS" "$PY" "$APP/s9x_config.py" "$SDATA/config/snes9x/snes9x.conf" "$SDATA" "$FULLSCREEN" \
  "$SX/lib/libSDL2-2.0.so.0" "${SNES9X_AUDIO:-}" > "$LOGS/s9x_config.log" 2>&1
grep '^s9x_config:' "$LOGS/s9x_config.log"

# The port Snes9x's network-access server listens on, from its own "NetworkAccess started on port N" line.
# Normally 48879; Snes9x takes the next one while a game that has just closed still holds it. Its output is
# made line-buffered (coreutils' stdbuf helper, preloaded), or the line would only reach the log at exit.
# Nothing connects to the emulator to find out, so it is not disturbed while it loads.
nwa_port() { grep -a -m1 -o 'NetworkAccess started on port [0-9]*' "$LOGS/snes9x.log" 2>/dev/null | grep -o '[0-9]*$'; }
S9X_PRELOAD=; [ -f "$APP/runtime/lib/libstdbuf.so" ] && S9X_PRELOAD=$APP/runtime/lib/libstdbuf.so
# The network-access server stays on this device (LOOPBACK, from launch.sh: build/loopback.c), on whichever of
# the ports it ends up taking.
[ -n "$LOOPBACK" ] && S9X_PRELOAD=${S9X_PRELOAD:+$S9X_PRELOAD:}$LOOPBACK

if [ -n "${AP_SELFTEST:-}" ]; then
  # Self-test: after N frames' worth of time, ask the emulator over its network-access port what it is running
  # (written to the launcher log), then quit.
  (
    nap $(( AP_SELFTEST / 60 ))
    P=$(cat "$SDATA/snes9x.pid" 2>/dev/null)
    "$PY" - "$(nwa_port)" <<'PYEOF'
import socket, sys
s = socket.create_connection(("127.0.0.1", int(sys.argv[1] or 48879)), timeout=5)
for cmd in (b"EMULATION_STATUS", b"GAME_INFO"):
    s.sendall(cmd + b"\n"); data = b""
    while not data.endswith(b"\n\n") or len(data) < 3:
        part = s.recv(4096)
        if not part: break
        data += part
    print("== self-test %s: %s" % (cmd.decode(), " ".join(data.decode("utf-8", "replace").split())))
PYEOF
    # Snes9x shuts down inside its SIGTERM handler, which can hang; it is killed outright if it has not gone.
    kill "$P" 2>/dev/null; n=0; while kill -0 "$P" 2>/dev/null && [ "$n" -lt 10 ]; do sleep 1; n=$((n + 1)); done
    kill -9 "$P" 2>/dev/null
  ) &
  PIDS+=($!)
fi

cd "$SDATA" || exit 1
ATTEMPT=0
while :; do
  ATTEMPT=$((ATTEMPT + 1)); STARTED=$(date +%s)
  LD_LIBRARY_PATH="$S9X_LIBS" LD_PRELOAD="$S9X_PRELOAD" DROIDIPELAGO_LOOPBACK_PORTS=48879-48888 _STDBUF_O=L \
    "$SX/snes9x-gtk" "$ROM" > "$LOGS/snes9x.log" 2>&1 &
  EMUPID=$!; echo "$EMUPID" > "$SDATA/snes9x.pid"
  # Let SNI start only once Snes9x has loaded the game and its network-access server is listening.
  (
    n=0; PORT=
    until [ -n "$PORT" ] || [ "$n" -ge 90 ] || ! kill -0 "$EMUPID" 2>/dev/null; do sleep 1; n=$((n + 1)); PORT=$(nwa_port); done
    if [ -n "$PORT" ]; then echo "== snes9x-nwa network access on port $PORT after ${n}s"; [ "$ATTEMPT" = 1 ] && port_where tcp "$PORT" snes9x-nwa
    else echo "== snes9x-nwa network access not seen after ${n}s"; fi
    sleep 2
    [ -n "${AP_SNI_GO:-}" ] && kill -0 "$EMUPID" 2>/dev/null && touch "$AP_SNI_GO"
  ) &
  wait "$EMUPID"; RC=$?
  RAN=$(( $(date +%s) - STARTED ))
  echo "== snes9x-nwa exited ($RC) after ${RAN}s (attempt $ATTEMPT)"
  # A crash in the first minute is a startup problem, not the player quitting: try again, up to three times.
  if [ "$RC" -ge 128 ] && [ "$RC" != 143 ] && [ "$RAN" -lt 60 ] && [ "$ATTEMPT" -lt 3 ]; then
    cp "$LOGS/snes9x.log" "$LOGS/snes9x-crashed-$ATTEMPT.log" 2>/dev/null
    sleep 2; continue
  fi
  break
done
emu_ended Snes9x "$RC" snes9x.log
exit 0
