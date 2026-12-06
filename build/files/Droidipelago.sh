#!/bin/bash
# Entry point. Add THIS file in DroidDeck (Desktop tab > + > Script).
#
# It sits at the top of the Droidipelago folder, which the player may put anywhere DroidDeck can see (the top
# of internal storage is suggested; Download or an SD card work too). DroidDeck runs it in place, from that
# folder, so updating this file updates the tile. The game comes from the newest Archipelago patch file in the
# folder's patches/, applied to the player's own ROM from its roms/. The emulators and Archipelago client come
# from its runtime/, unpacked on first use.
# (A folder built for one game with 06-package.sh instead carries its patch file or ROM in game/.)
#
# On an ARM handheld DroidDeck runs this script natively when the folder holds no x86-only programs (the
# Droidipelago folder holds none; a per-game folder carries an ARM helper next to the x86 one for the same
# effect). It starts the one helper that must be native (SNI, for SNES games) and then runs the real
# launcher under x86 translation.
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
cd "$HERE" || exit 1
# Archipelago runs optimized, like its official release (also set in launch.sh; here too so that a newer
# Droidipelago.sh fixes an older unpacked runtime): otherwise Utils.deprecate() raises and some community
# .apworlds fail to patch.
export PYTHONOPTIMIZE=1
RT=${XDG_DATA_HOME:-$HOME/.local/share}/archipelago-android/runtime
ARCH=$(uname -m)
BB=$HERE/busybox; [ "$ARCH" = aarch64 ] && BB=$HERE/busybox-arm64      # only in per-game folders

# Problems this early may come before the runtime is unpacked. They are logged, and shown on screen with the
# runtime's own message screen when an earlier runtime is still unpacked, or else with a dialog program if
# the device's Linux happens to have one.
say() {
  echo "!! $*"
  mkdir -p "$HERE/logs" 2>/dev/null && echo "$(date) $*" >> "$HERE/logs/start-problem.txt" 2>/dev/null
  local py=$RT/runtime/python/bin/python3
  if [ -x "$py" ] && [ -f "$RT/msgbox.py" ]; then
    if [ "$ARCH" = aarch64 ] && [ -x /usr/local/bin/droiddeck-fex ]; then
      ( unset DD_BINFMT; export FEX_SILENTLOG=${FEX_SILENTLOG:-1}
        /usr/local/bin/droiddeck-fex run --mode on -- "$py" "$RT/msgbox.py" "$*" ) 2>/dev/null | grep -q '^msgbox: shown' && return 0
    elif [ "$ARCH" != aarch64 ]; then
      "$py" "$RT/msgbox.py" "$*" 2>/dev/null | grep -q '^msgbox: shown' && return 0
    fi
  fi
  if command -v zenity >/dev/null 2>&1; then zenity --error --width=700 --title=Droidipelago --text="$*" 2>/dev/null
  elif command -v xmessage >/dev/null 2>&1; then echo "$*" | fold -s -w 70 | xmessage -center -file - 2>/dev/null; fi
  return 0
}
# What was unpacked when, kept in the player's logs folder (a few lines per update) for whoever helps them.
note() {
  echo "== $*"
  mkdir "$HERE/logs" 2>/dev/null; echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$HERE/logs/runtime-updates.txt" 2>/dev/null
  return 0
}
untar() {  # untar <archive> <folder>: the system's tar, else the busybox a per-game folder carries
  tar xzf "$1" -C "$2" 2>/dev/null || { chmod +x "$BB" 2>/dev/null; "$BB" tar xzf "$1" -C "$2"; }
}

# Where the runtime may be: in this folder's runtime/ (the download), or on internal storage (an older
# per-game folder, which has none of its own).
SRC=
for d in "$HERE" "$HERE/runtime" /root/Storage/Droidipelago/runtime /root/Storage/Download/Droidipelago/runtime \
         /storage/emulated/0/Droidipelago/runtime /sdcard/Droidipelago/runtime; do
  [ -f "$d/layers.txt" ] || [ -f "$d/payload.tar.gz" ] && { SRC=$d; break; }
done

# The runtime comes in layers (Python and Archipelago, BizHawk, RetroArch, the other programs, the launcher
# scripts), each an archive named in runtime/layers.txt with an id that changes only when the layer does. A
# layer is unpacked only when the unpacked one has another id, so an update that changes only the launcher
# scripts unpacks a few hundred kilobytes. $RT/.layers/<name> holds the unpacked layer's id, and
# <name>.roots the folders and files it put in $RT, which are removed before the new one goes in.
L=$RT/.layers
unpack_layer() {  # unpack_layer <name> <id> <archive>
  local name=$1 id=$2 file=$3 new=$RT/.new r t0=$SECONDS
  rm -f "$L/$name"; rm -rf "$new"; mkdir -p "$new" || return 1
  untar "$SRC/$file" "$new" || { rm -rf "$new"; return 1; }
  # What this layer holds at the top of $RT; runtime/ is shared by several layers, so its subfolders count.
  ( cd "$new" && for e in $(ls -A); do
      if [ "$e" = runtime ]; then for r in $(ls -A runtime); do echo "runtime/$r"; done; else echo "$e"; fi
    done ) > "$new.roots"
  for r in $(cat "$L/$name.roots" "$new.roots" 2>/dev/null | sort -u); do rm -rf "${RT:?}/$r"; done
  mkdir -p "$RT/runtime"
  for r in $(cat "$new.roots"); do mv "$new/$r" "$RT/$r" || return 1; done
  mv "$new.roots" "$L/$name.roots"; rm -rf "$new"
  echo "$id" > "$L/$name"
  note "unpacked $name $id from $file in $((SECONDS - t0)) s"
}
if [ -n "$SRC" ] && [ -f "$SRC/layers.txt" ]; then
  # An older runtime unpacked from one single archive (payload.id) is replaced as a whole.
  [ -f "$RT/.payload.id" ] && { note "replacing the runtime $(cat "$RT/.payload.id") unpacked from a single archive"; rm -rf "$RT"; }
  mkdir -p "$L" || exit 1
  NEED=; MISSING=; WANTED=
  while read -r name id file size; do
    case "$name" in ""|\#*) continue ;; esac
    WANTED="$WANTED $name"
    [ "$(cat "$L/$name" 2>/dev/null)" = "$id" ] && continue
    NEED="$NEED $name:$id:$file"
    [ -f "$SRC/$file" ] || MISSING="$MISSING $name"
  done < "$SRC/layers.txt"
  if [ -n "$MISSING" ]; then
    BASE=$(cat "$SRC/update-base.txt" 2>/dev/null)
    say "Droidipelago could not finish updating: part of the update is missing (${MISSING# }).${BASE:+ This small update only works on top of Droidipelago $BASE, and that is not the version that was here.} Download the full Droidipelago.zip from the releases page and unzip it over this Droidipelago folder (your ROMs, patch files and settings stay), then start this again."
    exit 3
  fi
  for n in $NEED; do
    IFS=: read -r name id file <<< "$n"
    unpack_layer "$name" "$id" "$file" || {
      rm -rf "$RT/.new" "$RT/.new.roots"
      say "Droidipelago could not unpack part of its runtime ($SRC/$file). The file may be incomplete, or the device may be out of storage space (about 600 MB is needed). Unzip Droidipelago.zip again over this Droidipelago folder, then start this again."
      exit 3
    }
  done
  # A layer a newer runtime no longer has is removed, and so are archives that layers.txt does not name:
  # those an update replaced, and the single archive of a runtime from before the layers.
  for f in "$L"/*.roots; do
    [ -f "$f" ] || continue
    name=$(basename "$f" .roots)
    case " $WANTED " in *" $name "*) continue ;; esac
    for r in $(cat "$f"); do rm -rf "${RT:?}/$r"; done; rm -f "$f" "$L/$name"
    note "removed the $name layer, which this version no longer has"
  done
  if [ -n "$NEED" ]; then
    for f in "$SRC"/*.tar.gz; do
      [ -f "$f" ] || continue
      grep -q " $(basename "$f") " "$SRC/layers.txt" || { note "removed $(basename "$f"), which this version no longer uses"; rm -f "$f"; }
    done
    rm -f "$SRC/payload.id"
    note "runtime up to date${SRC:+ ($(cat "$SRC/release.txt" 2>/dev/null || echo "no release name"))}: $(grep -v '^#' "$SRC/layers.txt" | while read -r n i f z; do printf '%s ' "$n=$i"; done)"
  fi
elif [ -n "$SRC" ]; then
  # A runtime in one single archive (payload.tar.gz), as in older downloads and per-game folders.
  WANT=$(cat "$SRC/payload.id" 2>/dev/null)
  if [ ! -f "$RT/launch.sh" ] || [ "$(cat "$RT/.payload.id" 2>/dev/null)" != "$WANT" ]; then
    echo "== unpacking Archipelago runtime $WANT from $SRC (one time)"
    rm -rf "$RT" "$RT.tmp"; mkdir -p "$RT.tmp" || exit 1
    if untar "$SRC/payload.tar.gz" "$RT.tmp"; then
      echo "$WANT" > "$RT.tmp/.payload.id"; mv "$RT.tmp" "$RT"
    else
      rm -rf "$RT.tmp"; say "Droidipelago could not unpack its runtime ($SRC/payload.tar.gz). The file may be incomplete, or the device may be out of storage space (about 600 MB is needed). Copy the Droidipelago/runtime folder from the download again."; exit 3
    fi
  fi
fi

if [ ! -f "$RT/launch.sh" ]; then
  say "Droidipelago's runtime was not found. Unzip Droidipelago.zip again and keep the whole Droidipelago folder together: the runtime folder must sit next to Droidipelago.sh, with layers.txt and the .tar.gz files inside it. Then start this again."
  exit 3
fi

# "ap" in a terminal (DroidDeck's bottom-screen Terminal, for one) opens a console for the running game.
ln -sf "$RT/ap-console.sh" /usr/local/bin/ap 2>/dev/null

if [ "$ARCH" != aarch64 ]; then
  exec bash "$RT/launch.sh" "$HERE"          # x86 Linux PC: everything runs directly
fi

# ---- ARM handheld
FEXRUN=/usr/local/bin/droiddeck-fex
[ -x "$FEXRUN" ] || { echo "!! this needs DroidDeck's x86 translation (droiddeck-fex not found)"; exit 3; }

# SNES games talk to the emulator through SNI. Its x86 build crashes under translation, so the ARM build
# is started here, natively, and the launcher is told not to start its own.
SNES=0
for f in "$HERE"/game/*; do
  case "$(echo "$f" | tr 'A-Z' 'a-z')" in *.sfc|*.smc|*.apsm|*.aplttp|*.apsmz3|*.apkdl3|*.apyi|*.apsoe) SNES=1 ;; esac
done
grep -qs '^CLIENT=sni' "$HERE/ap.conf" && SNES=1
# A generic folder (no game/ inside) learns the game only in the launcher, which stops SNI if it is not needed.
[ -d "$HERE/game" ] || SNES=1
if [ "$SNES" = 1 ]; then
  if [ -x "$RT/sni/sni-arm64" ]; then
    export AP_SNI_LOG=/tmp/ap-sni-$$.log
    # SNI must not probe the emulator while it is still loading the game (that can crash RetroArch), so it
    # waits here until the launcher creates the "go" file, or two minutes at most. It finds RetroArch on its
    # command port and snes9x-nwa on its network-access port by itself.
    export AP_SNI_GO=/tmp/ap-sni-go-$$; rm -f "$AP_SNI_GO"
    # The Archipelago client starts the SNI it finds in archipelago/SNI when none answers yet. That is the
    # x86 build: under translation it works for a few minutes and then dies, and while it runs this one
    # refuses to start ("another instance is already running"). An empty folder in place of the link gives
    # it nothing to start, so it keeps waiting for this one. (No folder at all is worse: the client then
    # asks for one, cannot ask without a window, and stops trying to connect.)
    rm -f "$RT/archipelago/SNI"; mkdir -p "$RT/archipelago/SNI"
    PLAY_PID=$$                 # becomes the launcher's PID through exec below
    ( cd "$RT/sni" && unset DBUS_SESSION_BUS_ADDRESS
      n=0; until [ -f "$AP_SNI_GO" ] || [ "$n" -ge 120 ]; do sleep 1; n=$((n + 1)); done
      # Started again if it ever exits while the game is still running. The launcher stops this loop and
      # its child together (pkill -P, then kill).
      while kill -0 "$PLAY_PID" 2>/dev/null; do
        SNI_USB2SNES_LISTEN_ADDRS=127.0.0.1:23074 SNI_GRPC_LISTEN_HOST=127.0.0.1 ./sni-arm64
        echo "== $(date +%T) SNI exited ($?); starting it again"; sleep 5
      done ) > "$AP_SNI_LOG" 2>&1 &
    export AP_SNI_PID=$!
    echo "== native SNI waiting to start (pid $AP_SNI_PID)"
  fi
fi
# The small Python helpers (ap_status.py, and ap_panel.py when no tracker runs) need only the standard library,
# so they can run on the handheld's own ARM Python instead of the runtime's x86 one under translation: half the
# memory or less, and a faster start (docs/NATIVE-ARM-HELPERS.md). Like SNI, they are started from here,
# natively, by a loop that waits for the launcher to say what to run (it learns the logs folder and settings
# only later). The launcher runs them on the x86 Python as before when this loop is missing or does not
# answer, or with NATIVE_HELPERS=0 in settings.conf.
NATPY=/usr/bin/python3
if [ -x "$NATPY" ] && "$NATPY" -c 'import sys, http.server, socket; sys.exit(sys.version_info < (3, 8))' 2>/dev/null; then
  # (Ending a session stops the loop before it can tidy up, so an earlier session's folder and log go here.)
  rm -rf /tmp/ap-native-[0-9]*
  export AP_NATIVE_REQ=/tmp/ap-native-$$; mkdir "$AP_NATIVE_REQ"
  HELPERS_PID=$$              # becomes the launcher's PID through exec below
  ( unset DBUS_SESSION_BUS_ADDRESS
    export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
    until [ -f "$AP_NATIVE_REQ/go" ]; do kill -0 "$HELPERS_PID" 2>/dev/null || exit 0; sleep 1; done
    # The request: key=value lines, read as data, never run.
    LOGS=; SERVER=; SLOT=; NOTIFY=1; RA=0; PANEL=0
    while IFS='=' read -r k v; do
      case "$k" in LOGS) LOGS=$v ;; SERVER) SERVER=$v ;; SLOT) SLOT=$v ;; NOTIFY) NOTIFY=$v ;; RA) RA=$v ;;
                   PANEL) PANEL=$v ;; esac
    done < "$AP_NATIVE_REQ/go"
    [ -d "$LOGS" ] || exit 0
    SA=(); [ "$RA" = 1 ] && SA=(--retroarch)
    [ -n "$SLOT" ] && export AP_SLOT=$SLOT
    AP_SERVER=$SERVER NOTIFY_ITEMS=$NOTIFY "$NATPY" "$RT/ap_status.py" "$LOGS" "${SA[@]}" > "$LOGS/status.log" 2>&1 &
    [ "$PANEL" = 1 ] && { "$NATPY" "$RT/ap_panel.py" "$LOGS" "$HELPERS_PID" > "$LOGS/panel.log" 2>&1 & }
    echo "$("$NATPY" -V 2>&1) ($NATPY)" > "$AP_NATIVE_REQ/ack"
    # They stop on the launcher's .stop file. If the launcher is killed instead (it then cannot write that file),
    # they are stopped here: ap_status.py does not watch the launcher itself.
    while [ -n "$(jobs -pr)" ] && kill -0 "$HELPERS_PID" 2>/dev/null; do sleep 2; done
    kill $(jobs -pr) 2>/dev/null; wait; rm -rf "$AP_NATIVE_REQ" ) > "/tmp/ap-native-$$.log" 2>&1 &
  export AP_NATIVE_PID=$!
  echo "== native helpers waiting to start (pid $AP_NATIVE_PID)"
fi
# Windows games from the player's Steam library (Undertale) run under DroidDeck's Proton, which is started by
# droiddeck-proton-run: a script for the device's own Python that starts the ARM64 Proton. A program under
# translation cannot start a native one, so the launcher cannot run it; this loop runs it for the launcher
# (docs/STEAM-WINDOWS.md). It waits for a request in $AP_PROTON_REQ/go (key=value lines, read as data, never
# run), starts the game, writes its pid and then its exit code (rc), and stops it when the launcher writes
# $AP_PROTON_REQ/stop or is no longer there. The launcher stops this loop for every other game.
PROTONRUN=/usr/local/bin/droiddeck-proton-run
if [ -x "$PROTONRUN" ]; then
  rm -rf /tmp/ap-proton-[0-9]*
  export AP_PROTON_REQ=/tmp/ap-proton-$$; mkdir "$AP_PROTON_REQ"
  PROTON_FOR=$$               # becomes the launcher's PID through exec below
  ( unset DBUS_SESSION_BUS_ADDRESS
    until [ -f "$AP_PROTON_REQ/go" ]; do kill -0 "$PROTON_FOR" 2>/dev/null || exit 0; sleep 1; done
    PREFIX=; EXE=; LOG=
    while IFS='=' read -r k v; do
      case "$k" in PREFIX) PREFIX=$v ;; EXE) EXE=$v ;; LOG) LOG=$v ;; esac
    done < "$AP_PROTON_REQ/go"
    case "$PREFIX" in ""|*[!0-9]*) echo "bad prefix '$PREFIX'"; echo 2 > "$AP_PROTON_REQ/rc"; exit 0 ;; esac
    [ -f "$EXE" ] || { echo "no program '$EXE'"; echo 2 > "$AP_PROTON_REQ/rc"; exit 0; }
    [ -n "$LOG" ] && [ -d "$(dirname "$LOG")" ] || LOG=/tmp/ap-proton-game-$$.log
    # In a session of its own, so that stopping it reaches Wine's processes too.
    setsid "$PROTONRUN" --prefix "$PREFIX" "$EXE" > "$LOG" 2>&1 &
    GAME=$!; echo "$GAME" > "$AP_PROTON_REQ/pid"
    while kill -0 "$GAME" 2>/dev/null; do
      if [ -f "$AP_PROTON_REQ/stop" ] || ! kill -0 "$PROTON_FOR" 2>/dev/null; then
        kill -TERM -- -"$GAME" 2>/dev/null; sleep 5; kill -KILL -- -"$GAME" 2>/dev/null; break
      fi
      sleep 1
    done
    wait "$GAME"; echo "$?" > "$AP_PROTON_REQ/rc.tmp"; mv "$AP_PROTON_REQ/rc.tmp" "$AP_PROTON_REQ/rc"
    # (Left for the launcher to read; the next start clears it.)
  ) > "/tmp/ap-proton-$$.log" 2>&1 &
  export AP_PROTON_PID=$!
  echo "== native Proton starter waiting (pid $AP_PROTON_PID)"
fi
# DroidDeck sets DD_BINFMT for natively started scripts so that x86 programs they start are translated
# one by one. The launcher runs wholly under translation instead, so that mechanism is switched off.
unset DD_BINFMT
# FEX's own log lines ("D Hiding directory entry for /proc FD", "E Failed to remap /proc/pid/cmdline ...")
# otherwise go to the stderr of every translated program, and made up nearly all of launcher.log and the
# emulators' logs. droiddeck-fex keeps a FEX_SILENTLOG that is already set. FEX_LOG=1 in settings.conf keeps
# them, for looking into a crash under translation. (DroidDeck runs a copy of this script from its own folder,
# so settings.conf is looked for next to the runtime too.)
grep -qs '^FEX_LOG=1' "$HERE/settings.conf" "${SRC%/runtime}/settings.conf" || export FEX_SILENTLOG=${FEX_SILENTLOG:-1}
exec "$FEXRUN" run --mode on -- /bin/bash "$RT/launch.sh" "$HERE"
