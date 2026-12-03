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

# Problems this early cannot use the runtime's own message screen: log them, and show them if the device's
# Linux happens to have a dialog program.
say() {
  echo "!! $*"
  mkdir -p "$HERE/logs" 2>/dev/null && echo "$(date) $*" >> "$HERE/logs/start-problem.txt" 2>/dev/null
  if command -v zenity >/dev/null 2>&1; then zenity --error --width=700 --title=Droidipelago --text="$*" 2>/dev/null
  elif command -v xmessage >/dev/null 2>&1; then echo "$*" | fold -s -w 70 | xmessage -center -file - 2>/dev/null; fi
  return 0
}

# Where a runtime payload may be: in this folder's runtime/ (the download), or on internal storage (an older
# per-game folder, which has none of its own).
SRC=
for d in "$HERE" "$HERE/runtime" /root/Storage/Droidipelago/runtime /root/Storage/Download/Droidipelago/runtime \
         /storage/emulated/0/Droidipelago/runtime /sdcard/Droidipelago/runtime; do
  [ -f "$d/payload.tar.gz" ] && { SRC=$d; break; }
done

if [ -n "$SRC" ]; then
  WANT=$(cat "$SRC/payload.id" 2>/dev/null)
  if [ ! -f "$RT/launch.sh" ] || [ "$(cat "$RT/.payload.id" 2>/dev/null)" != "$WANT" ]; then
    echo "== unpacking Archipelago runtime $WANT from $SRC (one time)"
    rm -rf "$RT" "$RT.tmp"; mkdir -p "$RT.tmp" || exit 1
    chmod +x "$BB" 2>/dev/null
    if tar xzf "$SRC/payload.tar.gz" -C "$RT.tmp" 2>/dev/null || "$BB" tar xzf "$SRC/payload.tar.gz" -C "$RT.tmp"; then
      echo "$WANT" > "$RT.tmp/.payload.id"; mv "$RT.tmp" "$RT"
    else
      rm -rf "$RT.tmp"; say "Droidipelago could not unpack its runtime ($SRC/payload.tar.gz). The file may be incomplete, or the device may be out of storage space (about 600 MB is needed). Copy the Droidipelago/runtime folder from the download again."; exit 3
    fi
  fi
fi

if [ ! -f "$RT/launch.sh" ]; then
  say "Droidipelago's runtime was not found. Unzip Droidipelago.zip again and keep the whole Droidipelago folder together: the runtime folder must sit next to Droidipelago.sh, with payload.tar.gz inside it. Then start this again."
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
