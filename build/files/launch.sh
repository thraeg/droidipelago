#!/bin/bash
# Starts the Archipelago client, then BizHawk with the ROM and the connector script already loaded.
# Closing BizHawk stops everything. Called by Droidipelago.sh with the player's Droidipelago folder as $1.
PKG=${1:?Droidipelago folder}
APP=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
# Settings files are read as KEY=value data (read_conf), never run: a password with a space or a $ in it stays as
# written, and a mistake in one line is noted in the log instead of stopping the start where no one can see it.
. "$APP/readconf.sh"
# The player's folder (patches, roms, settings, logs) is the one Droidipelago.sh is in, wherever the player
# put it: the top of internal storage, Download, an SD card. (SHARED and PKG are the same folder: SHARED dates
# from the retired per-game folders, which kept settings elsewhere.)
SHARED=$PKG

# ---- which game: a patch file (or ROM) inside the game folder, or else the newest Archipelago patch file
# the player put in Droidipelago/patches. The second form needs nothing built per player.
is_patch() { grep -E '\.ap[a-z0-9]+$' | grep -Ev '\.(apsave|apworld|apk)$'; }
# A few games are played from the unmodified ROM and have no patch file. For those the player writes a small
# text file in Droidipelago/patches instead (a "game file") with SLOT=, SERVER= and ROM= lines. The newest
# of all patch files and game files is the game that starts. A game file with a GAME= line instead of ROM=
# starts one of the PC games built into the runtime (launch-pcgame.sh), which join the room themselves.
is_gamefile() { case "$1" in *.txt) grep -q '^SLOT=' "$1" 2>/dev/null ;; *) return 1 ;; esac; }
gf() { sed -n "s/^$1=//p" "$GAMEFILE" | tr -d '\r' | head -1; }
# The same test as is_patch for one path, with no programs started (arrival_order runs it on every file).
is_patch_name() { [[ $1 =~ \.ap[a-z0-9]+$ ]] && ! [[ $1 =~ \.(apsave|apworld|apk)$ ]]; }
# The patch files and game files in Droidipelago (patches/, or the top of the folder), the one that arrived last
# first. "Arrived" is when a start first saw the file, kept in patches/.arrived (one name per line, from the top
# of the Droidipelago folder, oldest first), not the file's own time: a patch file copied with its original date,
# or downloaded long after the room was made, still counts as the newest. Files not yet in the record are newer
# than every recorded one, and among themselves go by file time (the only sign there is), so with no record (the
# first start, or a folder from an older Droidipelago) the order is the file-time order it always was. The
# companion app keeps the same record when it adds a file (Arrival.java).
arrival_order() {
  local rec="$SHARED/patches/.arrived" f n i old= new=
  local -a now=() fresh=() kept=()
  local -A here=() known=()
  while IFS= read -r f; do
    if ! is_patch_name "$f"; then
      case "$f" in "$SHARED"/patches/*) is_gamefile "$f" || continue ;; *) continue ;; esac
    fi
    n=${f#"$SHARED"/}; here[$n]=1; now+=("$n")
  done < <(ls -td "$SHARED"/patches/* "$SHARED"/* 2>/dev/null)
  if [ -f "$rec" ]; then
    old=$(cat "$rec")
    while IFS= read -r n; do
      n=${n%$'\r'}
      [ -n "$n" ] && [ -n "${here[$n]:-}" ] && [ -z "${known[$n]:-}" ] || continue
      known[$n]=1; kept+=("$n")
    done <<< "$old"
  fi
  for n in "${now[@]}"; do [ -n "${known[$n]:-}" ] || fresh+=("$n"); done
  for n in "${fresh[@]}"; do printf '%s\n' "$SHARED/$n"; done
  for ((i = ${#kept[@]} - 1; i >= 0; i--)); do printf '%s\n' "$SHARED/${kept[i]}"; done
  # The record from now on: what is still there, oldest first, then the files seen for the first time.
  for n in "${kept[@]}"; do new+=$n$'\n'; done
  for ((i = ${#fresh[@]} - 1; i >= 0; i--)); do new+=${fresh[i]}$'\n'; done
  if [ -d "$SHARED/patches" ] && [ "$new" != "${old:+$old$'\n'}" ]; then
    { printf '%s' "$new" > "$rec.part" && mv -f "$rec.part" "$rec"; } 2>/dev/null || rm -f "$rec.part" 2>/dev/null
  fi
  return 0
}
PATCH=; FROM_SHARED=0; GAMEFILE=; CHOSEN=; CHOSEN_GONE=; PICKED=
if [ -n "$SHARED" ]; then
  # GAME=<file name> in settings.conf (written by the companion app, or by hand) picks a patch file or game file
  # in Droidipelago/patches instead of the newest. If that file is gone, the newest one starts after all.
  CHOSEN=$( GAME=; [ -f "$SHARED/settings.conf" ] && read_conf "$SHARED/settings.conf" GAME; printf '%s' "$GAME" )
  CHOSEN=${CHOSEN##*/}
  if [ -n "$CHOSEN" ]; then
    for f in "$SHARED/patches/$CHOSEN" "$SHARED/$CHOSEN"; do
      [ -f "$f" ] || continue
      if echo "$f" | is_patch > /dev/null; then PATCH=$f; break; fi
      case "$f" in "$SHARED"/patches/*) is_gamefile "$f" && { GAMEFILE=$f; break; } ;; esac
    done
    [ -n "$PATCH$GAMEFILE" ] || CHOSEN_GONE=$CHOSEN
  fi
  # Always run, so the record of arrivals stays up to date while GAME= picks the game.
  ORDER=$(arrival_order)
  if [ -n "$PATCH$GAMEFILE" ]; then
    PICKED="chosen in the Droidipelago app or settings.conf (GAME=)"
  elif [ -n "$ORDER" ]; then
    f=${ORDER%%$'\n'*}
    if is_patch_name "$f"; then PATCH=$f; else GAMEFILE=$f; fi
    PICKED="the file that arrived last in the Droidipelago folder"
  fi
  [ -n "$PATCH$GAMEFILE" ] && FROM_SHARED=1
fi
if [ "$FROM_SHARED" = 1 ]; then NAME=$(basename "${PATCH:-$GAMEFILE}" | sed 's/\.[^.]*$//' | tr -c 'A-Za-z0-9._\n-' '_')
else NAME=setup
fi

# ---- settings: settings.conf, then the game's own <name>.conf, then a game file's lines
SERVER=local; PASSWORD=; SLOT=; CLIENT=; EMU=; GUI=0; FULLSCREEN=1; ROOM=
[ "$FROM_SHARED" = 1 ] && SERVER=auto
[ -n "$SHARED" ] && [ -f "$SHARED/settings.conf" ] && read_conf "$SHARED/settings.conf"
[ -n "$SHARED" ] && [ -f "$SHARED/$NAME.conf" ] && read_conf "$SHARED/$NAME.conf"
if [ -n "$GAMEFILE" ]; then
  SLOT=$(gf SLOT); v=$(gf SERVER); [ -n "$v" ] && SERVER=$v
  v=$(gf PASSWORD); [ -n "$v" ] && PASSWORD=$v
  v=$(gf ROOM); [ -n "$v" ] && ROOM=$v
fi
PCGAME=; [ -n "$GAMEFILE" ] && PCGAME=$(gf GAME | tr 'A-Z' 'a-z' | tr -d ' ')
# A 3DS game whose randomized game is made on a computer, not from a patch file: the mod is in Droidipelago/mods/3ds
# (azahar.py find), and the game is played in Azahar (launch-azahar.sh). Not a PC game.
MODGAME=; case "$PCGAME" in dreamteam) MODGAME=$PCGAME; PCGAME= ;; esac

# ---- saves and logs live outside the package so removing/updating the app keeps them
DATA=${XDG_DATA_HOME:-$HOME/.local/share}/archipelago-android/$NAME
LOGS=$DATA/logs
mkdir -p "$LOGS" "$DATA/save" "$DATA/bizhawk" || { DATA=$PKG/data; LOGS=$DATA/logs; mkdir -p "$LOGS" "$DATA/save" "$DATA/bizhawk"; }
# The last start's logs are kept in logs/previous (one start back), so a start that went wrong can still be read
# after the player has tried again.
rm -rf "$LOGS/previous"; mkdir "$LOGS/previous" 2>/dev/null && mv "$LOGS"/*.log "$LOGS/previous/" 2>/dev/null
rm -f "$LOGS"/*.log "$LOGS/.stop" "$LOGS/status.txt" "$LOGS/panel.url" "$LOGS/tracker.json"
exec > >(tee "$LOGS/launcher.log") 2>&1
echo "== $(date) $NAME  server=$SERVER  data=$DATA  shared=${SHARED:-none}"
echo "== $(uname -m) $(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-unknown os}") user=$(id -un 2>/dev/null)"
# The same in Droidipelago/logs/<game>: this start's logs at the top, the start before in previous/ (plain mkdir:
# see sync_logs below).
if [ -n "$SHARED" ]; then
  mkdir "$SHARED" 2>/dev/null; mkdir "$SHARED/logs" 2>/dev/null; mkdir "$SHARED/logs/$NAME" 2>/dev/null
  mkdir "$SHARED/logs/$NAME/previous" 2>/dev/null
  rm -f "$SHARED/logs/$NAME"/*.log "$SHARED/logs/$NAME"/*.png "$SHARED/logs/$NAME/previous"/* 2>/dev/null
  cp "$LOGS"/previous/*.log "$SHARED/logs/$NAME/previous/" 2>/dev/null
fi
[ -n "$CONF_NOTES" ] && printf '%s' "$CONF_NOTES" | sed 's/^/== settings: /'
if [ -n "$CHOSEN_GONE" ]; then echo "!! GAME=$CHOSEN_GONE in settings.conf: that file is not in Droidipelago/patches; playing the newest one instead"
elif [ -n "$CHOSEN" ]; then echo "== playing $CHOSEN, chosen with GAME= in settings.conf"; fi

PY=$APP/runtime/python/bin/python3
# Run Archipelago optimized, as its official release build does (setup.py "optimize": 1). Without it
# Utils.deprecate() raises instead of warning, and community .apworlds that still call a deprecated API
# (ActRaiser's Rom.py calls Utils.get_options(), for one) fail to patch.
export PYTHONOPTIMIZE=1
MONO=$APP/runtime/mono/bin/mono
BIZ=$APP/bizhawk
AP=$APP/archipelago
# Show a problem on screen as well as in the log (the handheld has no terminal to read).
notify() {
  echo "!! $*"
  drop_start_box
  # The runtime's own full-screen message needs nothing installed; a tap, a key or 90 seconds closes it.
  # MSG_TITLE replaces the heading ("Droidipelago could not start the game") for a message that is not a failure
  local t=(); [ -n "${MSG_TITLE:-}" ] && t=(--title "$MSG_TITLE")
  if [ -n "${AP_SELFTEST:-}" ]; then "$PY" "$APP/msgbox.py" --seconds 2 --png "$LOGS/message.png" "${t[@]}" "$*" 2>&1 | grep '^msgbox' ; return 0; fi
  "$PY" "$APP/msgbox.py" "${t[@]}" "$*" > "$LOGS/msgbox.log" 2>&1; grep -q '^msgbox: shown' "$LOGS/msgbox.log" && return 0
  if command -v zenity >/dev/null 2>&1; then zenity --error --width=700 --title="Droidipelago" --text="$*" 2>/dev/null
  elif command -v xmessage >/dev/null 2>&1; then xmessage -center "$*" 2>/dev/null; fi
  return 0
}
# The "Starting ..." screen (show_start), closed early when another message or question needs the screen.
START_BOX=
drop_start_box() { [ -n "$START_BOX" ] && kill "$START_BOX" 2>/dev/null; START_BOX=; return 0; }
# A place in the handheld's storage the way a file manager shows it.
pretty_place() {
  case "$1" in
    /storage/emulated/0|/root/Storage|/sdcard) echo "Internal storage" ;;
    /storage/emulated/0/*) echo "Internal storage/${1#/storage/emulated/0/}" ;;
    /root/Storage/*) echo "Internal storage/${1#/root/Storage/}" ;;
    /sdcard/*) echo "Internal storage/${1#/sdcard/}" ;;
    /storage/*/*) local v=${1#/storage/}; echo "SD card ${v%%/*}/${v#*/}" ;;
    *) echo "$1" ;;
  esac
}
# What is starting, and from where, on screen for a few seconds while the game is made ready (patching, the
# client, the emulator): with several patch files, or several Droidipelago folders, the player sees which one
# this is before the black screen. In the background, so it adds no time; the game's name and slot come from the
# patch file's archipelago.json. The log gets the same line.
show_start() {
  local file=${PATCH:-$GAMEFILE} game= slot= place why=$PICKED
  [ -n "$file" ] || return 0
  [ -n "$why" ] || why="the patch file in this game's own folder"
  place=$(pretty_place "$(dirname "$file")")
  if [ -n "$GAMEFILE" ]; then
    game=$(gf GAME); [ -n "$game" ] || game=$(gf ROM); slot=$SLOT
  fi
  echo "== starting $(basename "$file") from $place ($why)"
  [ -z "${AP_SELFTEST:-}" ] || return 0
  [ "${START_SCREEN:-1}" = 0 ] && return 0
  (
    if [ -n "$PATCH" ]; then
      IFS=$'\t' read -r game slot < <("$PY" -c 'import json, sys, zipfile
j = json.loads(zipfile.ZipFile(sys.argv[1]).read("archipelago.json"))
print(str(j.get("game") or "") + "\t" + str(j.get("player_name") or ""))' "$PATCH" 2>/dev/null)
    fi
    exec "$PY" "$APP/msgbox.py" --seconds 6 --title "Starting ${game:-your game}${slot:+ as $slot}" "File: $(basename "$file")
In: $place
Picked because it is $why.

To play another game, choose it under Games in the Droidipelago app, or put its name in settings.conf as GAME=<file name>." > /dev/null 2>&1
  ) &
  START_BOX=$!
}
# The native SNI helper that Droidipelago.sh keeps waiting is only wanted for SNES games.
drop_sni() { [ -n "${AP_SNI_PID:-}" ] && { pkill -P "$AP_SNI_PID" 2>/dev/null; kill "$AP_SNI_PID" 2>/dev/null; }; AP_SNI_PID=; }
# The same for the loop that would run the Python helpers natively (Droidipelago.sh), when they run here instead.
drop_native() { [ -n "${AP_NATIVE_PID:-}" ] && { pkill -P "$AP_NATIVE_PID" 2>/dev/null; kill "$AP_NATIVE_PID" 2>/dev/null; }; AP_NATIVE_PID=; }
# The same for the loop that starts a Windows game under DroidDeck's Proton (Droidipelago.sh), for other games.
drop_proton() { [ -n "${AP_PROTON_PID:-}" ] && { pkill -P "$AP_PROTON_PID" 2>/dev/null; kill "$AP_PROTON_PID" 2>/dev/null; }; AP_PROTON_PID=; }
# Copy the logs where a file manager on the device can read them (plain mkdir: see sync_logs below).
early_logs() {
  [ -n "$SHARED" ] || return 0
  mkdir "$SHARED" 2>/dev/null; mkdir "$SHARED/logs" 2>/dev/null; mkdir "$SHARED/logs/$NAME" 2>/dev/null
  cp "$LOGS"/*.log "$SHARED/logs/$NAME/" 2>/dev/null; return 0
}
stop_early() { drop_sni; drop_native; drop_proton; early_logs; notify "$@"; early_logs; exit 2; }
# An emulator or game that ends on a signal (a crash, or Android stopping it for memory) leaves a message that
# cleanup shows once everything is shut down and the saves are copied out, instead of a black screen.
# SIGINT and SIGTERM (130, 143) are someone stopping it on purpose, the session closing or the companion's Quit.
emu_ended() {  # emu_ended <what> <exit code> <its log file>
  local rc=$2 why="it crashed"
  [ "$rc" -ge 128 ] || return 0
  case $rc in 130|143) return 0 ;; esac
  [ "$rc" = 137 ] && why="it was stopped, most likely because the handheld ran out of memory"
  echo "== $1 ended on signal $((rc - 128)): $why"
  CRASH_MSG="$1 stopped unexpectedly: $why (exit code $rc).

Your saves are kept in Droidipelago/saves/$NAME. Start the game again to carry on: the room keeps the items you have already sent and received.

If it happens again, see Droidipelago/logs/$NAME/$3 and launcher.log next to it, and include them when you ask for help."
}
# A yes/no question on screen (msgbox.py --ask): true for yes. No display, or no answer in time, is no.
ask_player() {
  drop_start_box
  if [ -n "${AP_SELFTEST:-}" ]; then "$PY" "$APP/msgbox.py" --ask --seconds 2 --png "$LOGS/question.png" "$*" 2>&1 | grep '^msgbox'; return 1; fi
  "$PY" "$APP/msgbox.py" --ask --seconds 180 "$*" > "$LOGS/msgbox.log" 2>&1
  local rc=$?; grep '^msgbox: answer' "$LOGS/msgbox.log"; return $rc
}
# The folder a PS2_FOLDER, GC_FOLDER, N3DS_FOLDER or AZAHAR_FOLDER setting names, as this session sees it, if it exists and can be written to. Players
# copy the place a file manager shows: a path from the top of internal storage ("ROMs/ps2", with or without
# "Internal storage/" in front) or a full path ("/storage/XXXX-XXXX/ROMs/ps2" on an SD card).
disc_folder() {
  local want=${1#Internal storage/} rest d
  want=${want%/}
  case "$want" in
    /storage/emulated/0/*|/sdcard/*) rest=${want#/storage/emulated/0/}; rest=${rest#/sdcard/}
      set -- "$want" "/root/Storage/$rest" "/sdcard/$rest" "/storage/emulated/0/$rest" ;;
    /*) set -- "$want" ;;
    *) set -- "/storage/emulated/0/$want" "/root/Storage/$want" "/sdcard/$want" "$HOME/Storage/$want" ;;
  esac
  for d in "$@"; do [ -d "$d" ] && [ -w "$d" ] && { echo "$d"; return 0; }; done
  return 1
}

# ---- what Droidipelago.sh's start-up check found (programs left over from an earlier start, already stopped;
# other large programs; free memory and storage; DroidDeck's FEX build). It goes into this log, and when memory
# or storage is short the player is asked whether to start anyway: a game that runs out of memory is slow, or
# Android closes DroidDeck with it. Nothing the player runs is stopped.
SC_FEX=
for v in ${!FEX_@}; do                       # (not the folders droiddeck-fex points FEX at)
  case "$v=${!v}" in FEX_SILENTLOG=*|*=/*) ;; *) SC_FEX="$SC_FEX $v=${!v}" ;; esac
done
# The FEX preset DroidDeck applies (its settings, Game environment): known by the values it sets.
SC_PRESET=
case "${FEX_TSOENABLED-}/${FEX_VECTORTSOENABLED-}/${FEX_MEMCPYSETTSOENABLED-}/${FEX_HALFBARRIERTSOENABLED-}/${FEX_X87REDUCEDPRECISION-}/${FEX_MULTIBLOCK-}/${FEX_SMCCHECKS-}/${FEX_SMALLTSCSCALE-}" in
  ///////) SC_PRESET="FEX defaults" ;;
  1/1/1/1/0/0//) SC_PRESET=STABILITY ;;
  1/1/1/1/0/1//) SC_PRESET=COMPATIBILITY ;;
  1/0/0/1/1/1//) SC_PRESET=INTERMEDIATE ;;
  0/0/0/0/1/1//) SC_PRESET=PERFORMANCE ;;
  1/0/0/0/1/1//) SC_PRESET=PERFORMANCE_TSO ;;
  0/0/0/0/1/1/none/) SC_PRESET=EXTREME ;;
  1/0/0/0/1/1/none/) SC_PRESET=EXTREME_TSO ;;
  0/0/0/0/1/1//1) SC_PRESET=EXTREME_GN ;;
  0/0/0/0/1/1/full/) SC_PRESET=DENUVO ;;
  *) SC_PRESET="none of DroidDeck's presets" ;;
esac
[ -n "$SC_FEX" ] && echo "== FEX settings (preset: $SC_PRESET):$SC_FEX"
if [ -n "${AP_STARTCHECK:-}" ] && [ -f "$AP_STARTCHECK" ]; then
  grep -v '^@' "$AP_STARTCHECK"
  SC_MEM=; SC_RT=; SC_HERE=; SC_OTHERS=
  while IFS='=' read -r k v; do
    case "$k" in @MEM_FREE_MB) SC_MEM=$v ;; @RT_FREE_MB) SC_RT=$v ;; @HERE_FREE_MB) SC_HERE=$v ;; @OTHERS) SC_OTHERS=$v ;; esac
  done < "$AP_STARTCHECK"
  rm -f "$AP_STARTCHECK"
  # Free memory a game needs at the start, in MB (MIN_FREE_MEMORY_MB in settings.conf replaces it). Droidipelago's
  # own programs take about 0.3 GB, 0.45 GB with the tracker open (docs/PC-GAMES.md); an emulator or a small PC
  # game about 0.5 GB more. Hollow Knight takes about 2.4 GB with its graphics memory; Stardew Valley is assumed
  # to be close to that (not measured).
  case "$PCGAME" in
    hollowknight|hk|stardew|stardewvalley|sdv) SC_NEED=2800 ;;
    *) SC_NEED=1000 ;;
  esac
  SC_NEED=${MIN_FREE_MEMORY_MB:-$SC_NEED}
  gb() { local t=$(( ($1 * 10 + 512) / 1024 )); echo "$((t / 10)).$((t % 10))"; }   # MB to GB, one decimal
  SC_ASK=
  if [ -n "$SC_MEM" ] && [ "$SC_MEM" -lt "$SC_NEED" ]; then
    SC_ASK="This handheld is short of free memory: $(gb "$SC_MEM") GB is free, and this game needs about $(gb "$SC_NEED") GB. It may run slowly, or Android may close DroidDeck while you play."
    if [ -n "$SC_OTHERS" ]; then
      SC_ASK="$SC_ASK

Still running: $SC_OTHERS."
      case "$SC_OTHERS" in *Steam*) SC_ASK="$SC_ASK
- Steam: close it in DroidDeck (end the Steam session) before starting Droidipelago." ;; esac
      case "$SC_OTHERS" in *"DroidDeck session"*) SC_ASK="$SC_ASK
- Another DroidDeck session: end it in DroidDeck." ;; esac
      case "$SC_OTHERS" in *Windows*) SC_ASK="$SC_ASK
- A Windows game: quit it, or end its DroidDeck session." ;; esac
    fi
    SC_ASK="$SC_ASK

Closing other apps on the handheld (swipe them away in Android's recent apps) also frees memory."
  fi
  SC_LOW=
  [ -n "$SC_RT" ] && [ "$SC_RT" -lt 200 ] && SC_LOW="$SC_RT MB on internal storage, where Droidipelago keeps the games' saves"
  [ -n "$SC_HERE" ] && [ "$SC_HERE" -lt 50 ] && SC_LOW="${SC_LOW:+$SC_LOW, and }$SC_HERE MB where the Droidipelago folder is"
  [ -n "$SC_LOW" ] && SC_ASK="${SC_ASK:+$SC_ASK

}This handheld is almost out of storage space: $SC_LOW. Saves and logs may not be written. Delete files or apps you no longer need."
  if [ -n "$SC_ASK" ]; then
    SC_ASK="$SC_ASK

Start the game anyway?"
    echo "!! $SC_ASK"
    if ask_player "$SC_ASK"; then
      echo "== start-up check: the player chose to start anyway"
    else
      echo "== start-up check: not started (the player said no, or did not answer)"
      # Exit code 0: the player chose this, so DroidDeck goes back quietly instead of "stopped unexpectedly".
      drop_sni; drop_native; early_logs; exit 0
    fi
  fi
else
  echo "== start-up check: not run (Droidipelago.sh is from an older version, or did not start this)"
fi

show_start

# ---- community (non-core) games need their world file, from Droidipelago/apworlds
for w in "$SHARED"/apworlds/*.apworld; do
  [ -f "$w" ] || continue
  mkdir -p "$AP/custom_worlds"
  cmp -s "$w" "$AP/custom_worlds/$(basename "$w")" && continue
  "$PY" -c 'import sys, zipfile; sys.exit(0 if zipfile.is_zipfile(sys.argv[1]) else 1)' "$w" 2>/dev/null || {
    rm -f "$AP/custom_worlds/$(basename "$w")"
    stop_early "$(basename "$w")

This .apworld file in Droidipelago/apworlds is damaged or incomplete. Get it again from whoever generated the multiworld (or the game's own download page) and replace it."; }
  cp -f "$w" "$AP/custom_worlds/" && echo "== installed $(basename "$w")"
done

# ---- the game: either a ready-patched ROM, or an Archipelago patch file to apply to the player's own ROM,
# or a PC game from the runtime
ROM=; PCPROG=          # PCPROG: a PC game's program in the runtime, looked for once its part is there (parts, below)
if [ -n "$PCGAME" ]; then
  case "$PCGAME" in
    meritous) PCPROG=meritous/meritous ;;
    doom|doom2|heretic)
      PCPROG=apdoom/crispy-doom
      # The game's own data file (the IWAD) from the player's copy of the game: the name in ROM=, or the
      # usual one. Any upper or lower case.
      case "$PCGAME" in doom) IWADNAME=DOOM.WAD; GTITLE="The Ultimate DOOM" ;; doom2) IWADNAME=DOOM2.WAD; GTITLE="DOOM II" ;; heretic) IWADNAME=HERETIC.WAD; GTITLE="Heretic" ;; esac
      WANT=$(gf ROM); [ -n "$WANT" ] || WANT=$IWADNAME
      for d in "$SHARED/roms" "$SHARED"; do
        f=$(ls "$d" 2>/dev/null | grep -ixF "$WANT" | head -1)
        [ -n "$f" ] && [ -f "$d/$f" ] && { IWAD=$d/$f; break; }
      done
      [ -n "${IWAD:-}" ] || stop_early "$(basename "$GAMEFILE")

$GTITLE needs its game data file, $WANT, from your own copy of the game (Steam, GOG or the original disks). Copy it into the Droidipelago/roms folder.$([ "$PCGAME" = doom ] && echo " It must be The Ultimate DOOM: the version with a fourth episode.")" ;;
    vvvvvv|v6)
      PCGAME=vvvvvv
      PCPROG=v6ap/VVVVVV
      # The game's graphics and music, data.zip, from the player's copy: the name in ROM=, or data.zip in
      # roms/VVVVVV or in roms. Any upper or lower case.
      WANT=$(gf ROM)
      for d in "$SHARED/roms/$(ls "$SHARED/roms" 2>/dev/null | grep -ixF vvvvvv | head -1)" "$SHARED/roms" "$SHARED"; do
        f=$(ls "$d" 2>/dev/null | grep -ixF "${WANT:-data.zip}" | head -1)
        [ -n "$f" ] && [ -f "$d/$f" ] && { IWAD=$d/$f; break; }
      done
      [ -n "${IWAD:-}" ] || stop_early "$(basename "$GAMEFILE")

VVVVVV needs its data file, ${WANT:-data.zip}, from your own copy of the game (Steam, GOG or itch.io: it is in the game's folder). Copy it into the Droidipelago/roms folder, or into a folder named VVVVVV inside it." ;;
    aquaria)
      PCPROG=aquaria/aquaria_randomizer
      # The game's own folder from the player's copy (with data, gfx, mus, sfx and so on inside): the folder
      # named in ROM=, or one named Aquaria, in roms. Any upper or lower case.
      WANT=$(gf ROM); WANT=${WANT:-Aquaria}
      for d in "$SHARED/roms" "$SHARED"; do
        f=$(ls "$d" 2>/dev/null | grep -ixF "$WANT" | head -1)
        [ -n "$f" ] && [ -d "$d/$f" ] && ls "$d/$f" | grep -qix data && ls "$d/$f" | grep -qix gfx && { IWAD=$d/$f; break; }
      done
      [ -n "${IWAD:-}" ] || stop_early "$(basename "$GAMEFILE")

Aquaria needs the game's own files from your copy of the game (Steam, GOG or Humble). Copy the whole game folder, the one with the data, gfx, mus and sfx folders in it, into the Droidipelago/roms folder and name it $WANT." ;;
    hollowknight|hk|stardew|stardewvalley|sdv)
      # Steam games: the player's own copy, installed by Steam in DroidDeck on this device, run under
      # DroidDeck's FEX (droiddeck-fex being there is the sign this runs inside DroidDeck). steam_mods.py downloads the pinned mods (steam_mods.lock) and builds a modded copy
      # of the game beside Steam's install, which stays untouched; its last line is the program to start.
      case "$PCGAME" in hollowknight|hk) PCGAME=hollowknight; GTITLE="Hollow Knight" ;; *) PCGAME=stardew; GTITLE="Stardew Valley" ;; esac
      FEXRUN=$(command -v droiddeck-fex 2>/dev/null || ls /usr/local/bin/droiddeck-fex 2>/dev/null)
      [ -n "$FEXRUN" ] || stop_early "$(basename "$GAMEFILE")

$GTITLE is a Steam game: Droidipelago starts it inside DroidDeck, from your own copy installed by Steam there. Start Droidipelago from DroidDeck to play it."
      STEAMWORK=${XDG_DATA_HOME:-$HOME/.local/share}/archipelago-android/steam
      echo "== preparing the modded copy of $GTITLE in $STEAMWORK"
      OUT=$("$PY" "$APP/steam_mods.py" prepare "$PCGAME" "$STEAMWORK" 2> "$LOGS/steam_mods.log")
      cat "$LOGS/steam_mods.log"
      # Not installed, or Hollow Knight on the wrong version: offer to set Steam up so that it downloads the
      # right build by itself next time it opens (steam_mods.py steam-setup; these are the player's own Steam
      # settings, so only when they say yes). STEAM_SETUP=0 in settings.conf turns the offer off.
      case "$OUT" in
        "ERROR not-installed"*|"ERROR wrong-branch"*)
          if [ "${STEAM_SETUP:-1}" != 0 ]; then
            case "$OUT" in
              "ERROR not-installed"*) Q="$GTITLE is not installed in DroidDeck's Steam on this device.

Droidipelago can set Steam up to install it for you: on internal storage, as the Linux version (\"Linux x86 (FEX)\")$([ "$PCGAME" = hollowknight ] && echo ", on the 1.5.78.11833 version the mods need"). Steam then downloads it the next time you open Steam. You need to own $GTITLE on Steam.

This changes $GTITLE's settings in your Steam (a copy of the old ones is kept). Set it up?" ;;
              *) Q="Hollow Knight's Archipelago mods need the game's 1.5.78.11833 version, which Steam offers as a beta.

Droidipelago can switch Hollow Knight to that version for you (and to \"Linux x86 (FEX)\"). Steam then downloads it the next time you open Steam.

This changes Hollow Knight's settings in your Steam (a copy of the old ones is kept). Switch it?" ;;
            esac
            if ask_player "$Q"; then
              SOUT=$("$PY" "$APP/steam_mods.py" steam-setup "$PCGAME" "$STEAMWORK" 2>> "$LOGS/steam_mods.log")
              echo "$SOUT"
              case "$SOUT" in
                OK*) MSG_TITLE="Steam is set up" stop_early "$(basename "$GAMEFILE")

Done: Steam is set up for $GTITLE. Now open Steam in DroidDeck and leave it open until $GTITLE has finished downloading (it starts by itself; you can watch it under Downloads). Then close Steam and start this game file again." ;;
                "ERROR steam-running"*) stop_early "$(basename "$GAMEFILE")

Steam is open, so its settings could not be changed (Steam writes them back when it closes). Close Steam in DroidDeck, then start this game file again." ;;
                "ERROR no-steam"*) stop_early "$(basename "$GAMEFILE")

DroidDeck's Steam has not been set up on this device yet. Open Steam in DroidDeck and sign in once, close it, then start this game file again." ;;
                *) echo "== Steam set-up did not work ($SOUT); falling back to the manual steps" ;;
              esac
            fi
          fi ;;
      esac
      case "$OUT" in
        "ERROR not-installed"*) stop_early "$(basename "$GAMEFILE")

$GTITLE is not installed in DroidDeck's Steam on this device. In DroidDeck, open Steam, install $GTITLE from your library (on internal storage) and set it to run with \"Linux x86 (FEX)\" (Properties, Compatibility). Then start this game file again." ;;
        "ERROR wrong-branch"*) stop_early "$(basename "$GAMEFILE")

Hollow Knight's Archipelago mods need the game's 1.5.78.11833 version, which Steam offers as a beta. In DroidDeck's Steam: Hollow Knight, Properties, Betas, choose \"1.5.78.11833 - Previous version\" and let Steam download it. Then start this game file again." ;;
        "ERROR download"*) stop_early "$(basename "$GAMEFILE")

The $GTITLE mods could not be downloaded. They come from their projects' own pages on GitHub the first time, so the device needs the internet once. Check the connection and start the game file again.

${OUT#ERROR download }" ;;
        "ERROR checksum"*) stop_early "$(basename "$GAMEFILE")

A downloaded $GTITLE mod was not the file Droidipelago expects, so it was not used. Start the game file again; if this keeps happening, download a newer Droidipelago.

${OUT#ERROR checksum }" ;;
        ERROR*|"") stop_early "$(basename "$GAMEFILE")

The modded copy of $GTITLE could not be made. See Droidipelago/logs/$NAME/steam_mods.log.

$OUT" ;;
      esac
      IWAD=$(printf '%s\n' "$OUT" | tail -1)
      [ -x "$IWAD" ] || stop_early "$(basename "$GAMEFILE")

The modded copy of $GTITLE has no program at $IWAD. See Droidipelago/logs/$NAME/steam_mods.log." ;;
    undertale)
      # A Windows game from the player's Steam library, run under DroidDeck's Proton without Steam's client
      # (docs/STEAM-WINDOWS.md). steam_mods.py builds a copy of Steam's install with data.win patched by
      # Archipelago's Undertale world; Droidipelago.sh starts it (droiddeck-proton-run is native, and this
      # script runs under translation) in Steam's own prefix for Undertale, so the saves are where Steam's
      # copy keeps them. Archipelago's Undertale Client is the client, with its folder in that prefix.
      GTITLE=Undertale
      [ -n "${AP_PROTON_PID:-}" ] && [ -d "${AP_PROTON_REQ:-}" ] || stop_early "$(basename "$GAMEFILE")

Undertale is a Steam game for Windows: Droidipelago starts it inside DroidDeck, from your own copy installed by Steam there. Start Droidipelago from DroidDeck to play it. (If you did, your DroidDeck is too old for this: update it.)"
      STEAMWORK=${XDG_DATA_HOME:-$HOME/.local/share}/archipelago-android/steam
      echo "== preparing the patched copy of Undertale in $STEAMWORK"
      OUT=$("$PY" "$APP/steam_mods.py" prepare undertale "$STEAMWORK" "$AP" 2> "$LOGS/steam_mods.log")
      cat "$LOGS/steam_mods.log"
      case "$OUT" in
        "ERROR not-installed"*) stop_early "$(basename "$GAMEFILE")

Undertale is not installed in DroidDeck's Steam on this device. In DroidDeck, open Steam, install Undertale from your library (on internal storage), start it once from Steam to its first screen, then close it and Steam. Then start this game file again." ;;
        "ERROR wrong-build"*) stop_early "$(basename "$GAMEFILE")

Archipelago's Undertale patch needs the Windows version of Undertale (1.08), and this is not it. In DroidDeck's Steam: Undertale, Properties, Compatibility: leave it on DroidDeck's Proton (not \"Linux x86 (FEX)\"), and let Steam download that version. Then start this game file again.

${OUT#ERROR wrong-build }" ;;
        ERROR*|"") stop_early "$(basename "$GAMEFILE")

The patched copy of Undertale could not be made. See Droidipelago/logs/$NAME/steam_mods.log.

$OUT" ;;
      esac
      IWAD=$(printf '%s
' "$OUT" | tail -1)
      [ -f "$IWAD" ] || stop_early "$(basename "$GAMEFILE")

The patched copy of Undertale has no program at $IWAD. See Droidipelago/logs/$NAME/steam_mods.log."
      # Steam's prefix for Undertale (droiddeck-proton-run --prefix 391540 uses this folder); Proton's user is
      # always steamuser.
      PROTON_APPID=391540
      PROTON_PFX=${STEAM_COMPAT_CLIENT_INSTALL_PATH:-$HOME/.local/share/Steam}/steamapps/compatdata/$PROTON_APPID
      ;;
    wargroove)
      # A Windows game from the player's Steam library that starts only from Steam's own client (its program
      # carries Steam's DRM wrapper), so Droidipelago does not start it: Steam does, through the launch option
      # steam_wrap.sh, which starts Archipelago's Wargroove Client beside the game when this launcher has left
      # it a request (docs/STEAM-WINDOWS.md, "Route 1"). Here: check the install and its prefix, set the launch
      # option (asking first), then, below, write the request and hand over to Steam.
      GTITLE=Wargroove
      STEAMLAUNCH=$(command -v droiddeck-steam-launch 2>/dev/null || ls /usr/local/bin/droiddeck-steam-launch 2>/dev/null)
      [ -n "$STEAMLAUNCH" ] && [ -n "${DD_LAUNCH_DIR:-}" ] || stop_early "$(basename "$GAMEFILE")

Wargroove is a Steam game for Windows: Droidipelago starts it through DroidDeck's Steam, from your own copy installed there. Start Droidipelago from DroidDeck to play it. (If you did, your DroidDeck is too old for this: update it.)"
      STEAMWORK=${XDG_DATA_HOME:-$HOME/.local/share}/archipelago-android/steam
      mkdir -p "$STEAMWORK"
      OUT=$("$PY" "$APP/steam_mods.py" prepare wargroove 2> "$LOGS/steam_mods.log")
      cat "$LOGS/steam_mods.log"
      case "$OUT" in
        "ERROR not-installed"*) stop_early "$(basename "$GAMEFILE")

Wargroove is not installed in DroidDeck's Steam on this device. In DroidDeck, open Steam, install Wargroove from your library (on internal storage), start it once from Steam to its title screen, then close it and Steam. Then start this game file again." ;;
        "ERROR wrong-build"*) stop_early "$(basename "$GAMEFILE")

Archipelago's Wargroove client needs the Windows version of Wargroove, and this is not it. In DroidDeck's Steam: Wargroove, Properties, Compatibility: leave it on DroidDeck's Proton (not \"Linux x86 (FEX)\"), and let Steam download that version. Then start this game file again." ;;
        "ERROR not-started"*) stop_early "$(basename "$GAMEFILE")

Wargroove has not been started on this device yet. In DroidDeck, open Steam and start Wargroove once, to its title screen, then close it and Steam. Then start this game file again." ;;
        ERROR*|"") stop_early "$(basename "$GAMEFILE")

Droidipelago could not find Wargroove's files. See Droidipelago/logs/$NAME/steam_mods.log.

$OUT" ;;
      esac
      WG_USER=$(printf '%s\n' "$OUT" | sed -n 1p); WG_DIR=$(printf '%s\n' "$OUT" | sed -n 2p)
      # Steam starts the game through this; it does nothing more unless this launcher asked for it.
      WG_OPTION="$APP/steam_wrap.sh wargroove %command%"
      [ -x "$APP/steam_wrap.sh" ] || stop_early "$(basename "$GAMEFILE")

This copy of Droidipelago's runtime has no steam_wrap.sh. Download Droidipelago again (a newer version)."
      SOUT=$("$PY" "$APP/steam_mods.py" launch-option wargroove "$STEAMWORK" "$WG_OPTION" check 2>> "$LOGS/steam_mods.log")
      echo "== Steam's launch option for Wargroove: $SOUT"
      case "$SOUT" in
        "ERROR player-option"*) stop_early "$(basename "$GAMEFILE")

Wargroove has a launch option of your own in Steam (Properties, General, Launch options):

${SOUT#ERROR player-option }

Droidipelago needs to put its own there, so that Steam starts Archipelago's client beside the game. Clear that box in Steam, close Steam, then start this game file again." ;;
        NEEDED)
          ask_player "To play Wargroove with Archipelago, Droidipelago needs to add a launch option to Wargroove in your Steam (Properties, General, Launch options). Steam then starts Archipelago's client beside the game, but only when you start it from here; started from Steam, Wargroove stays the normal game.

This changes Wargroove's settings in your Steam (a copy of the old ones is kept). Add it?" || stop_early "$(basename "$GAMEFILE")

Wargroove needs Droidipelago's launch option in Steam to play with Archipelago. Start this game file again and choose Yes to add it."
          SOUT=$("$PY" "$APP/steam_mods.py" launch-option wargroove "$STEAMWORK" "$WG_OPTION" 2>> "$LOGS/steam_mods.log")
          echo "$SOUT"
          case "$SOUT" in
            OK*) ;;
            "ERROR steam-running"*) stop_early "$(basename "$GAMEFILE")

Steam is open, so its settings could not be changed (Steam writes them back when it closes). Close Steam in DroidDeck, then start this game file again." ;;
            "ERROR no-steam"*) stop_early "$(basename "$GAMEFILE")

DroidDeck's Steam has not been set up on this device yet. Open Steam in DroidDeck and sign in once, close it, then start this game file again." ;;
            *) stop_early "$(basename "$GAMEFILE")

Droidipelago could not add its launch option to Wargroove in Steam. See Droidipelago/logs/$NAME/steam_mods.log.

$SOUT" ;;
          esac ;;
        OK*) ;;
        "ERROR no-steam"*) stop_early "$(basename "$GAMEFILE")

DroidDeck's Steam has not been set up on this device yet. Open Steam in DroidDeck and sign in once, close it, then start this game file again." ;;
        *) stop_early "$(basename "$GAMEFILE")

Droidipelago could not read Wargroove's settings in Steam. See Droidipelago/logs/$NAME/steam_mods.log.

$SOUT" ;;
      esac ;;
    apquest)
      # APQuest is a game inside Archipelago itself (worlds/apquest); nothing to add.
      [ -d "$AP/worlds/apquest/client" ] || stop_early "$(basename "$GAMEFILE")

APQuest is not in this copy of Droidipelago's runtime. Download Droidipelago again (a newer version) and replace the whole Droidipelago folder, keeping your own patches and roms folders." ;;
    *) stop_early "$(basename "$GAMEFILE")

GAME=$(gf GAME) is not a game Droidipelago can start this way. The games that use a GAME= line are: Meritous (GAME=meritous), DOOM (GAME=doom), DOOM II (GAME=doom2), Heretic (GAME=heretic), VVVVVV (GAME=vvvvvv), Aquaria (GAME=aquaria), APQuest (GAME=apquest), Mario & Luigi: Dream Team from a mod made on a computer (GAME=dreamteam), and from your own Steam copy in DroidDeck Hollow Knight (GAME=hollowknight), Stardew Valley (GAME=stardew), Undertale (GAME=undertale) and Wargroove (GAME=wargroove)." ;;
  esac
  [ -n "$SLOT" ] || stop_early "$(basename "$GAMEFILE")

This game file needs a line  SLOT=<your name>  with your name in the room (the slot name from your settings file)."
  echo "== game file $(basename "$GAMEFILE"): slot=$SLOT game=$PCGAME${IWAD:+ data=$(basename "$IWAD")}"
elif [ -n "$MODGAME" ]; then
  # The mod made on a computer: ROM is its folder (or .zip) in Droidipelago/mods/3ds; the Azahar block below installs it.
  mkdir "$SHARED/mods" 2>/dev/null; mkdir "$SHARED/mods/3ds" 2>/dev/null      # (a folder from before it was in the download)
  ( cd "$AP" && "$PY" "$APP/azahar.py" find "$MODGAME" "$SHARED/mods/3ds" ) > "$LOGS/azahar-find.log" 2>&1 ||
    stop_early "$(basename "$GAMEFILE")

$(grep '^!!' "$LOGS/azahar-find.log" | tail -1 | sed 's/^!! //' | grep . || echo "The randomized game could not be looked for in Droidipelago/mods/3ds. See Droidipelago/logs/$NAME/azahar-find.log.")"
  ROM=$(sed -n 's/^mod: //p' "$LOGS/azahar-find.log"); MODCLIENT=$(sed -n 's/^client: //p' "$LOGS/azahar-find.log")
  [ -n "$SLOT" ] || stop_early "$(basename "$GAMEFILE")

This game file needs a line  SLOT=<your name>  with your name in the room (the slot name from your settings file)."
  echo "== game file $(basename "$GAMEFILE"): slot=$SLOT game=$MODGAME mod=$(basename "$ROM")"
elif [ -n "$GAMEFILE" ]; then
  # No patching: the ROM named in the game file is played as it is.
  WANT=$(gf ROM)
  ROM=$(ls -d "$SHARED/roms/$WANT" "$SHARED/$WANT" 2>/dev/null | head -1)
  [ -n "$WANT" ] && [ -f "$ROM" ] || stop_early "$(basename "$GAMEFILE")

This game file needs a line  ROM=<file name>  naming a file that is in the Droidipelago/roms folder.${WANT:+
'$WANT' was not found there.}"
  echo "== game file $(basename "$GAMEFILE"): slot=$SLOT rom=$WANT"
elif [ -n "$PATCH" ]; then
  mkdir -p "$DATA/rom"
  STAMP=$(cksum < "$PATCH")
  ROM=$(cat "$DATA/rom/.rom" 2>/dev/null)
  # MADEDISC: the game disc Droidipelago made at an earlier start, for ARMSX2 (PS2) or Dolphin (GameCube). A disc
  # the player made on a computer (.own) is not one: it stays where the player put it, and is never deleted.
  # It is made again when PS2_FOLDER (GC_FOLDER) now names another folder than the one it is in (or one that is
  # missing, so that the message about it is shown).
  REDO=0; MADEDISC=; DISC_SET=
  case "$(cat "$DATA/rom/.emulator" 2>/dev/null)" in
    armsx2) DISC_SET=PS2_FOLDER; WANTDIR=$SHARED/patched_games/ps2 ;;
    dolphin) DISC_SET=GC_FOLDER; WANTDIR=$SHARED/patched_games/gamecube ;;
  esac
  if [ -n "$DISC_SET" ] && [ -f "$ROM" ] && [ "$(cat "$DATA/rom/.own" 2>/dev/null)" != 1 ]; then
    MADEDISC=$ROM
    [ -n "${!DISC_SET:-}" ] && WANTDIR=$(disc_folder "${!DISC_SET}")
    if [ -z "$WANTDIR" ] || [ "$(cd "$(dirname "$ROM")" && pwd -P)" != "$(cd "$WANTDIR" 2>/dev/null && pwd -P)" ]; then
      echo "== the game disc is not in the folder $DISC_SET names now; making it again"; REDO=1
    fi
  fi
  if [ ! -f "$ROM" ] || [ "$(cat "$DATA/rom/.patch" 2>/dev/null)" != "$STAMP" ] || [ "$REDO" = 1 ]; then
    echo "== patching $(basename "$PATCH") with the player's own ROM"
    # The disc made before (MADEDISC: for an earlier patch file, or in the folder named then) is removed once the
    # folder for the new one is known to be good (below): each is 1.4 to 4 GB.
    ROMDIRS="$SHARED/roms:$SHARED"
    # 3DS games are played in Azahar from the player's own file, which is 1 to 4 GB and which Azahar may list in another
    # folder already: N3DS_FOLDER names that folder, so no second copy is needed (azahar.py).
    N3DSDIR=$([ -n "${N3DS_FOLDER:-}" ] && disc_folder "$N3DS_FOLDER") && ROMDIRS="$ROMDIRS:$N3DSDIR"
    # A patch file that makes a disc image (.iso: PS2 games) is played in ARMSX2, an Android app, which can
    # only open the disc in shared storage: it goes to the folder PS2_FOLDER names (one ARMSX2 already lists,
    # say), or else Droidipelago/patched_games/ps2. Copying a disc takes minutes, so the player is told what is happening.
    # (The patch file's manifest says what it makes; patch_any.py decides whether the game's client can reach
    # ARMSX2.) A GameCube game, one whose client talks to Dolphin, is played in Dolphin for Android, and its disc
    # goes to the folder GC_FOLDER names, or else Droidipelago/patched_games/gamecube (gamecube.py).
    OUTDIR=$DATA/rom; DISC_NOTE=; DISC_SET=
    MAKES=$("$PY" -c 'import json, sys, zipfile; print(json.loads(zipfile.ZipFile(sys.argv[1]).read("archipelago.json")).get("result_file_ending") or "")' "$PATCH" 2>/dev/null | grep '^\.' | tail -1)
    [ "$(echo "$MAKES" | tr 'A-Z' 'a-z')" = .iso ] && { DISC_SET=PS2_FOLDER; DISC_DIR=ps2; }
    if ( cd "$AP" && "$PY" "$APP/gamecube.py" "$PATCH" ) > /dev/null 2>&1; then DISC_SET=GC_FOLDER; DISC_DIR=gamecube; fi
    if [ -n "$DISC_SET" ]; then
      [ -n "$SHARED" ] || stop_early "$(basename "$PATCH")

Games played from a disc need the Droidipelago folder from the download, with its patches and roms folders."
      DISC_WANT=${!DISC_SET:-}
      if [ -n "$DISC_WANT" ]; then
        OUTDIR=$(disc_folder "$DISC_WANT")
        [ -n "$OUTDIR" ] || stop_early "$DISC_SET=$DISC_WANT

This folder (from settings.conf, or this game's .conf file) was not found, or Droidipelago cannot write to it. Write it as the folder's place from the top of the handheld's internal storage, such as  $DISC_SET=ROMs/$DISC_DIR , or as a full path, such as  $DISC_SET=/storage/XXXX-XXXX/ROMs/$DISC_DIR  for a folder on an SD card. Or remove the line, and the disc goes to the Droidipelago/patched_games/$DISC_DIR folder."
        DISC_WHERE=$DISC_WANT
      else
        mkdir "$SHARED/patched_games" 2>/dev/null; mkdir "$SHARED/patched_games/$DISC_DIR" 2>/dev/null
        OUTDIR=$SHARED/patched_games/$DISC_DIR; DISC_WHERE=Droidipelago/patched_games/$DISC_DIR
      fi
    fi
    rm -f "$DATA"/rom/* "$DATA"/rom/.rom "$DATA"/rom/.own 2>/dev/null      # (.rom with .own: MADEDISC goes by both)
    if [ -n "$MADEDISC" ]; then
      rm -f "$MADEDISC" && echo "== removed the disc made before: $MADEDISC"
    fi
    if [ -n "$DISC_SET" ]; then
      echo "$DISC_WHERE" > "$DATA/rom/.where"
      if [ -z "${AP_SELFTEST:-}" ]; then
        "$PY" "$APP/msgbox.py" --seconds 0 --title "Preparing your game disc" "Droidipelago is making your own copy of the game disc with this room's changes, in the $DISC_WHERE folder. This takes a few minutes and happens once for each patch file. Please wait." > /dev/null 2>&1 &
        DISC_NOTE=$!
      fi
    fi
    ( cd "$AP" && SKIP_REQUIREMENTS_UPDATE=1 AP_HEADLESS=1 PYTHONPATH="$APP/dme_shim${PYTHONPATH:+:$PYTHONPATH}" "$PY" "$APP/patch_any.py" "$PATCH" "$ROMDIRS" "$OUTDIR" ) > "$LOGS/patch.log" 2>&1
    [ -n "$DISC_NOTE" ] && kill "$DISC_NOTE" 2>/dev/null
    ROM=$(tail -1 "$LOGS/patch.log")
    grep -E '^(patch:|base rom:|!!)' "$LOGS/patch.log"
    if [ ! -f "$ROM" ]; then
      WHY=$(grep '^!!' "$LOGS/patch.log" | tail -1 | sed 's/^!! //')
      case "$WHY" in
        *"ROM not found"*) WHY="$WHY

Put your own copy of that game in the Droidipelago/roms folder (the file name does not matter and a zip is fine), then start this again." ;;
        "3DS game not found"*) [ -z "${N3DS_FOLDER:-}" ] || [ -n "$N3DSDIR" ] || WHY="$WHY

The folder in the line N3DS_FOLDER=$N3DS_FOLDER was not found." ;;
        "") WHY="The patch file could not be applied. See Droidipelago/logs/$NAME/patch.log." ;;
      esac
      stop_early "$(basename "$PATCH")

$WHY"
    fi
    echo "$ROM" > "$DATA/rom/.rom"; echo "$STAMP" > "$DATA/rom/.patch"
    sed -n 's/^patch: .*  server: \([^ ]*\)$/\1/p' "$LOGS/patch.log" | grep -v '^-$' > "$DATA/rom/.server"
    # Disc games: which emulator, and the game's name for the screens (patch_any.py); for GameCube games also the
    # disc's game id, the Dolphin settings the game needs, and whether the disc was there already (made on a
    # computer, say: gamecube.py).
    sed -n 's/^game id: //p' "$LOGS/patch.log" | tail -1 > "$DATA/rom/.gameid"
    sed -n 's/^dolphin core: //p' "$LOGS/patch.log" > "$DATA/rom/.dolphincore"
    sed -n 's/^own: //p' "$LOGS/patch.log" | tail -1 > "$DATA/rom/.own"
    sed -n 's/^emulator: //p' "$LOGS/patch.log" | tail -1 > "$DATA/rom/.emulator"
    sed -n 's/^patch: .*  game: \(.*\)  player: .*/\1/p' "$LOGS/patch.log" | head -1 > "$DATA/rom/.game"
  fi
  # Patch files downloaded from a room page know the room's address.
  if [ -z "$SERVER" ] || [ "$SERVER" = auto ]; then SERVER=$(cat "$DATA/rom/.server" 2>/dev/null); fi
else
  ROM=
fi
if [ -z "$PCGAME" ] && { [ -z "$ROM" ] || [ ! -e "$ROM" ]; }; then
  stop_early "No Archipelago patch file was found.

Download your patch file from the room page (the Download Patch File link next to your name) and put it in the Droidipelago/patches folder, then start this again."
fi
[ -n "$SERVER" ] && [ "$SERVER" != auto ] || stop_early "No room address is set for this game. ${GAMEFILE:+Add a line  SERVER=host:port  to $(basename "$GAMEFILE"). Or: }Create the text file Droidipelago/settings.conf containing SERVER=host:port (the address shown on the room page)."
case "$(echo "$ROM" | tr 'A-Z' 'a-z')" in
  *.pce|*.32x|*.gdi|*.cso)
    stop_early "$(basename "$ROM"): this system is not supported yet. Working today: Game Boy, Game Boy Color, Game Boy Advance, NES, SNES, Nintendo 64, PlayStation, Atari 2600 and Master System; Game Gear should work; Genesis and DS are experimental." ;;
esac
# Systems BizHawk cannot run on Android (its cores for them need the "waterbox" sandbox) are played in
# RetroArch, with a bridge program standing in for BizHawk towards the Archipelago client (bridge/).
BRIDGE_CORE=
case "$(echo "$ROM" | tr 'A-Z' 'a-z')" in
  *.cue|*.chd|*.iso|*.pbp|*.m3u) BRIDGE_CORE=pcsx_rearmed ;;
  *.md|*.gen|*.smd) BRIDGE_CORE=genesis_plus_gx ;;
  *.nds) BRIDGE_CORE=melondsds ;;
  *.z64|*.n64|*.v64) BRIDGE_CORE=mupen64plus_next ;;
esac
# Two games have their own Archipelago client that reads and writes RetroArch's memory itself, with no bridge:
# Zillion (Master System, in Genesis Plus GX) and Gauntlet Legends (N64, in Mupen64Plus-Next).
case "$(echo "${PATCH:-}" | tr 'A-Z' 'a-z')" in
  *.apzl) [ -n "$CLIENT" ] || CLIENT=zillion; BRIDGE_CORE=genesis_plus_gx ;;
  *.apgl) [ -n "$CLIENT" ] || CLIENT=gl ;;
esac
# Disc games (PS2): the game runs in ARMSX2 for Android, outside DroidDeck, and the game's own client (the one
# its world registers for the patch file) reaches it over PINE (launch-armsx2.sh). patch_any.py chose this
# route when it made the disc; the .iso must not send the game to the PlayStation bridge.
if [ -n "$PATCH" ] && [ "$(cat "$DATA/rom/.emulator" 2>/dev/null)" = armsx2 ]; then
  CLIENT=component; BRIDGE_CORE=; EMU=armsx2; GTITLE=$(cat "$DATA/rom/.game" 2>/dev/null)
fi
# GameCube games are the same, in Dolphin for Android, which the client reaches through Dolphin's GDB stub
# (launch-dolphin.sh).
if [ -n "$PATCH" ] && [ "$(cat "$DATA/rom/.emulator" 2>/dev/null)" = dolphin ]; then
  CLIENT=component; BRIDGE_CORE=; EMU=dolphin; GTITLE=$(cat "$DATA/rom/.game" 2>/dev/null)
fi
# 3DS games are played in Azahar for Android (launch-azahar.sh), from the player's own file. What patch_any.py made is
# a mod that Azahar lays over it: it goes into Azahar's user folder, at every start, because that has room for one mod
# per game and another room's may be there (azahar.py install).
# A mod made on a computer (MODGAME) goes in the same way.
if { [ -n "$PATCH" ] && [ "$(cat "$DATA/rom/.emulator" 2>/dev/null)" = azahar ]; } || [ -n "$MODGAME" ]; then
  CLIENT=component; BRIDGE_CORE=; EMU=azahar; GTITLE=$(cat "$DATA/rom/.game" 2>/dev/null)
  [ -n "$MODGAME" ] && GTITLE=$(sed -n 's/^game: //p' "$LOGS/azahar-find.log")
  AZ_FOLDER=
  if [ -n "${AZAHAR_FOLDER:-}" ]; then
    AZ_FOLDER=$(disc_folder "$AZAHAR_FOLDER")
    [ -n "$AZ_FOLDER" ] || stop_early "AZAHAR_FOLDER=$AZAHAR_FOLDER

This folder (from settings.conf, or this game's .conf file) was not found, or Droidipelago cannot write to it. It should be Azahar's user folder, the one you chose when you first opened Azahar, written as its place from the top of the handheld's internal storage, such as  AZAHAR_FOLDER=azahar , or as a full path, such as  AZAHAR_FOLDER=/storage/XXXX-XXXX/azahar  on an SD card. Or remove the line to let Droidipelago look for the folder."
  fi
  # A mod made on a computer is the size of the game (Pi'illomizer copies all of it): the player is told while it is copied.
  "$PY" "$APP/azahar.py" install "$ROM" "$SHARED" "$AZ_FOLDER" "${MODGAME:+$SLOT ${ROOM:-$SERVER}}" > "$LOGS/azahar-install.log" 2>&1 &
  AZ_PID=$!; AZ_NOTE=
  while kill -0 "$AZ_PID" 2>/dev/null; do
    if [ -z "$AZ_NOTE" ] && [ -z "${AP_SELFTEST:-}" ] && grep -q '^copying:' "$LOGS/azahar-install.log"; then
      "$PY" "$APP/msgbox.py" --seconds 0 --title "Copying your randomized game" "Droidipelago is copying the randomized game for this room ($(sed -n 's/^copying: //p' "$LOGS/azahar-install.log") MB) into Azahar's folder. This takes a minute or two, and happens again only when the game in Droidipelago/mods/3ds changes. Please wait." > /dev/null 2>&1 &
      AZ_NOTE=$!
    fi
    sleep 1
  done
  wait "$AZ_PID"; AZ_RC=$?
  [ -n "$AZ_NOTE" ] && kill "$AZ_NOTE" 2>/dev/null
  [ "$AZ_RC" = 0 ] ||
    stop_early "$(basename "${PATCH:-$GAMEFILE}")

$(grep '^!!' "$LOGS/azahar-install.log" | tail -1 | sed 's/^!! //' | grep . || echo "The randomized game could not be put in Azahar's folder. See Droidipelago/logs/$NAME/azahar-install.log.")"
  grep -E '^(folder|rpc|mod|kept|copying|other room):' "$LOGS/azahar-install.log" | sed 's/^/azahar /'
  AZ_OTHER=$(sed -n 's/^other room: //p' "$LOGS/azahar-install.log")
  AZ_FOLDER=$(sed -n 's/^folder: //p' "$LOGS/azahar-install.log"); AZ_RPC=$(sed -n 's/^rpc: //p' "$LOGS/azahar-install.log")
  AZ_MOD=$(sed -n 's/^mod: //p' "$LOGS/azahar-install.log")
fi
# A PC game joins the room itself; Archipelago's text client joins the same slot beside it, for the companion
# page (messages, hints, chat) and the room-connection loop below.
[ -n "$PCGAME" ] && { CLIENT=text; EMU=pcgame; }
# Undertale is the exception: it talks to the room only through Archipelago's Undertale Client.
[ "$PCGAME" = undertale ] && CLIENT=undertale
# Only Undertale uses the Proton starter Droidipelago.sh keeps waiting.
[ "$PCGAME" = undertale ] || drop_proton
# Wargroove: Steam starts the game and steam_wrap.sh its client, so this launcher only leaves the wrapper a
# request (one start, within ten minutes; key=value lines, read as data) and asks DroidDeck to open Steam on the
# game. DroidDeck ends this session then, so everything after that is the wrapper's: it starts the client under
# FEX with its commands from logs/client.in, logs to this game's logs folder and copies the logs to
# Droidipelago/logs, and stops the client when the game ends.
if [ "$PCGAME" = wargroove ]; then
  [ "$SERVER" != local ] || stop_early "$(basename "$GAMEFILE")

SERVER=local (a room on this device) does not work for Wargroove: the room would stop when Steam opens. Use a room on archipelago.gg or another computer."
  {
    echo "SERVER=$SERVER"; echo "SLOT=$SLOT"; echo "PASSWORD=${PASSWORD:-}"; echo "LOGS=$LOGS"
    echo "PFXUSER=$WG_USER"; echo "GAMEDIR=$WG_DIR"; echo "COPYTO=${SHARED:+$SHARED/logs/$NAME}"; echo "MADE=$(date +%s)"
  } > "$STEAMWORK/wargroove.request.new" && mv -f "$STEAMWORK/wargroove.request.new" "$STEAMWORK/wargroove.request"
  rm -f "$STEAMWORK/wargroove.request.used"
  echo "== request for steam_wrap.sh written; handing over to Steam ($STEAMLAUNCH bigpicture 607050)"
  MSG_TITLE="Steam opens next" notify "Wargroove starts from DroidDeck's Steam, with Archipelago's client beside it for $SLOT.

If Steam asks which way to start Wargroove, choose \"Play Wargroove\" (and \"Don't ask again\" if you like). In the game, start the Archipelago campaign.

When you quit Wargroove, Steam closes too. If DroidDeck's \"Starting Steam\" screen stays over the game, update DroidDeck."
  early_logs
  "$STEAMLAUNCH" bigpicture 607050
  echo "== droiddeck-steam-launch returned $?"
  early_logs
  exit 0
fi
# Which Archipelago client the game uses: SNES games go through SNI, everything else here is BizHawk Client.
if [ -z "$CLIENT" ]; then
  case "$(echo "$ROM" | tr 'A-Z' 'a-z')" in *.sfc|*.smc) CLIENT=sni ;; *) CLIENT=bizhawk ;; esac
fi
# Which emulator: SNES games use RetroArch (BizHawk's SNES cores cannot run on Android); the rest use BizHawk.
# Kirby's Dream Land 3 and Yoshi's Island do not work in RetroArch and use snes9x-nwa instead. Any other SNES
# game can be moved to it with SNES_EMULATOR=snes9x in settings.conf or the game's own .conf file.
# A few more run faster in snes9x-nwa on the handhelds (docs/CONSOLES-TUNING.md, part 4) and use it unless
# SNES_EMULATOR=retroarch sends them back.
NEEDS_SNES9X=0
case "$(echo "${PATCH:-}" | tr 'A-Z' 'a-z')" in
  *.apkdl3|*.apyi) NEEDS_SNES9X=1 ;;
  *.apl2ac|*.aplttp|*.apeb|*.apsmz3) NEEDS_SNES9X=2 ;;
esac
if [ -z "$EMU" ]; then
  EMU=bizhawk
  if [ "$CLIENT" = sni ]; then
    case "${SNES_EMULATOR:-}" in
      snes9x) EMU=snes9x ;;
      retroarch) EMU=retroarch ;;
      *) if [ "$NEEDS_SNES9X" != 0 ]; then EMU=snes9x; else EMU=retroarch; fi ;;
    esac
  fi
  [ "$CLIENT" = bizhawk ] && [ -n "$BRIDGE_CORE" ] && EMU=retroarch
  case "$CLIENT" in zillion|gl) EMU=retroarch ;; esac
fi
[ "$EMU" = retroarch ] && [ "$NEEDS_SNES9X" = 1 ] && echo "!! $(basename "$PATCH"): this game's guide says it does not work in RetroArch (SNES_EMULATOR=retroarch is set)"
BRIDGE=0; [ "$CLIENT" = bizhawk ] && [ "$EMU" = retroarch ] && BRIDGE=1
# RETROARCH=android (settings.conf or the game's .conf): games that run in RetroArch use the RetroArch app
# installed on the handheld instead of the one in the runtime (launch-retroarch-android.sh).
RA_ANDROID=0
[ "$EMU" = retroarch ] && case "${RETROARCH:-}" in android|Android|ANDROID|app) RA_ANDROID=1 ;; esac
# The RetroArch app route's request and state files (launch-retroarch-android.sh) are for this session only:
# left from an earlier one (the handheld went off mid-game), the companion would offer that game again.
RA_PLAY_FILES=(); [ -n "$SHARED" ] && RA_PLAY_FILES=("$SHARED/play/retroarch-start.txt" "$SHARED/play/retroarch-state.txt")
[ "$RA_ANDROID" = 1 ] || rm -f "${RA_PLAY_FILES[@]}"
echo "== ${PCGAME:+game=$PCGAME }rom=$([ -n "$ROM" ] && basename "$ROM") client=$CLIENT emulator=$EMU$([ "$RA_ANDROID" = 1 ] && echo ' (the RetroArch app)')${BRIDGE_CORE:+ core=$BRIDGE_CORE bridge=$BRIDGE}"

# ---- optional parts of the runtime: the emulator or PC game this game needs, if this handheld does not have it yet
# (the smaller downloads leave them out, and the companion app can remove them; build/layers.py, game_routes.py).
# It is downloaded here, with its progress and a Cancel button on screen (fetch_part.py). The player's ROM, patch
# file and room have been checked by now, so nothing is downloaded for a game that could not start anyway.
PARTS=
case "$EMU" in
  bizhawk) PARTS=bizhawk ;;
  snes9x) PARTS=snes9x ;;
  retroarch) [ "$RA_ANDROID" = 1 ] || PARTS=retroarch ;;
  pcgame)
    case "$PCGAME" in
      meritous) PARTS="pcgames meritous" ;;
      doom|doom2|heretic) PARTS="pcgames apdoom" ;;
      vvvvvv) PARTS="pcgames v6ap" ;;
      aquaria) PARTS="pcgames aquaria" ;;
    esac ;;
esac
case "$(echo "${PATCH:-}" | tr 'A-Z' 'a-z')" in *.apsoe) PARTS="$PARTS soeclient" ;; esac
GET_PARTS=
for p in $PARTS; do       # (no .layers: a runtime from one archive, which has everything or nothing)
  [ -f "$APP/.layers/$p" ] || { [ ! -d "$APP/.layers" ] && [ -d "$APP/$p" ]; } || GET_PARTS="$GET_PARTS $p"
done
if [ -n "$GET_PARTS" ]; then
  echo "== this game needs parts that are not here yet:$GET_PARTS"
  drop_start_box
  [ -n "${AP_SNI_GO:-}" ] && touch "$AP_SNI_GO.hold"
  PARTS_MSG=$(AP_PARTS_PNG=${AP_SELFTEST:+$LOGS/parts.png} "$PY" "$APP/fetch_part.py" "$APP" "${AP_RUNTIME_SRC:-$SHARED/runtime}" $GET_PARTS 2> "$LOGS/parts.log")
  rc=$?
  [ -n "${AP_SNI_GO:-}" ] && rm -f "$AP_SNI_GO.hold"
  grep '^parts: ' "$LOGS/parts.log" | sed 's/^/== /'
  if [ "$rc" = 3 ]; then
    echo "== not started: the player cancelled the download"
    drop_sni; drop_native; drop_proton; early_logs; exit 0       # (0: DroidDeck goes back quietly)
  fi
  [ "$rc" = 0 ] || stop_early "${PARTS_MSG:-This game needs a part that is not here yet, and it could not be downloaded. Start this again; if it happens again, see Droidipelago/logs/$NAME/parts.log.}"
fi
[ -z "$PCPROG" ] || [ -x "$APP/$PCPROG" ] || stop_early "$(basename "$GAMEFILE")

This game is not in this copy of Droidipelago's runtime. Download Droidipelago.zip again and unzip it over your Droidipelago folder (your ROMs, patch files and settings stay)."

# x86-64 libraries shipped in the payload come first; the system's C library and GPU drivers are used as-is.
export LD_LIBRARY_PATH="$BIZ/dll:$BIZ:$APP/runtime/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export MONO_CFG_DIR="$APP/runtime/mono/etc"
export MONO_GAC_PREFIX="$APP/runtime/mono"
export MONO_CRASH_NOFILE=1 MONO_WINFORMS_XIM_STYLE=disabled
export SKIP_REQUIREMENTS_UPDATE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 KIVY_NO_ARGS=1

# The session is usually killed outright when the player quits, so logs are mirrored to shared storage
# while running (a file manager on the device can read them there) rather than copied at exit.
# (On DroidDeck, "mkdir -p" from an x86 program silently does nothing on Android's shared storage, so each
# level is created with a plain mkdir.)
sync_logs() {
  [ -n "$SHARED" ] || return 0
  mkdir "$SHARED" 2>/dev/null; mkdir "$SHARED/logs" 2>/dev/null; mkdir "$SHARED/logs/$NAME" 2>/dev/null
  [ -n "${AP_SNI_LOG:-}" ] && cp "$AP_SNI_LOG" "$LOGS/sni.log" 2>/dev/null
  [ -d "$SHARED/logs/$NAME" ] && cp "$LOGS"/*.log "$LOGS"/*.png "$SHARED/logs/$NAME/" 2>/dev/null
  return 0
}

PIDS=()
# Background loops wait in one-second steps and stop as soon as the ".stop" file appears. DroidDeck keeps
# the session (a black screen) until every process started from the game folder has gone, so a loop asleep
# for ten seconds would hold the exit for that long.
nap() { local n=$1; while [ "$n" -gt 0 ] && [ ! -f "$LOGS/.stop" ]; do sleep 1; n=$((n - 1)); done; }
cleanup() {
  touch "$LOGS/.stop"
  drop_start_box
  for p in "${PIDS[@]}"; do pkill -P "$p" 2>/dev/null; kill "$p" 2>/dev/null; done
  # The client runs under a restart loop; stop the loop first, then the client itself, so nothing is left
  # behind to hold the session open or to grab the next game's connector.
  kill "$(cat "$LOGS/client.pid" 2>/dev/null)" 2>/dev/null; rm -f "$LOGS/client.pid"
  rm -f "$LOGS/client.in" "$LOGS/server.in" "$LOGS/tracker.start" "$LOGS/tracker.ask" "$LOGS/tracker.go"
  [ -n "${SAVES_READY:-}" ] && saves_out "$DATA" "$NAME"
  rm -f "${RA_PLAY_FILES[@]}"
  sync_logs
  if [ -n "${CRASH_MSG:-}" ]; then MSG_TITLE="The game stopped unexpectedly" notify "$CRASH_MSG"; sync_logs; fi
}
trap cleanup EXIT
( while [ ! -f "$LOGS/.stop" ]; do nap 10; sync_logs; done ) &
PIDS+=($!)

# ---- the player's copy of their saves: Droidipelago/saves/<game>/ (battery saves) and its states/ folder
# (save states). The emulators keep working on the copy in $DATA, which only DroidDeck can reach; this
# keeps the two in step, so a file manager can back a save up, move it to another handheld or bring one in.
# Running the emulators from shared storage instead was not tried: under x86 translation it has known traps
# (see sync_logs) and an emulator holding its save open on a FUSE mount is untested.
# - Before the emulator starts, a save in the player's folder is brought in when the player has changed it
#   since the last copy between the two (a record of what was copied is kept per player folder), or, with no
#   record, when it is the newer file. The internal file it replaces is kept beside it as .replaced.
# - While playing (every 10 seconds, as DroidDeck may end the session at any time) and after the emulator
#   exits, saves the emulator wrote are copied out. A player's file that changed while the game was open is
#   left alone (it is brought in at the next start); one with no record that would be replaced is kept as .bak.
# Nothing in the player's folder is deleted. Copies go through a temporary name, so a session ended mid-copy
# leaves the previous save whole.
SAVES=; [ -n "$SHARED" ] && SAVES=$SHARED/saves
DATAROOT=$(dirname "$DATA")
. "$APP/savesync.sh"
# This game's folders. BizHawk keeps each system's saves in its own folder (linked to $DATA/bizhawk below).
BATTERY=; STATES=
case "$EMU" in
  retroarch) [ "$RA_ANDROID" = 1 ] || { BATTERY=$DATA/retroarch/saves; STATES=$DATA/retroarch/states; } ;;   # (the app keeps its own)
  snes9x) BATTERY=$DATA/snes9x/saves; STATES=$DATA/snes9x/states ;;
  *) BIZSYS=
     case "$(echo "$ROM" | tr 'A-Z' 'a-z')" in
       *.gba) BIZSYS=GBA ;; *.gb|*.gbc) BIZSYS=Gameboy ;; *.nes) BIZSYS=NES ;; *.sms) BIZSYS=SMS ;; *.a26) BIZSYS=A26 ;;
     esac
     [ -n "$BIZSYS" ] && { BATTERY=$DATA/bizhawk/$BIZSYS/SaveRAM; STATES=$DATA/bizhawk/$BIZSYS/State; } ;;
esac
if [ -n "$SAVES" ]; then
  saves_in "$DATA" "$NAME" "$BATTERY" "$STATES"
  saves_out "$DATA" "$NAME" all
  SAVES_READY=1
  ( while [ ! -f "$LOGS/.stop" ]; do nap 10; [ -f "$LOGS/.stop" ] || saves_out "$DATA" "$NAME"; done ) &
  PIDS+=($!)
  # Once per player folder: copy out the saves of every other game played on this handheld before there was a
  # saves folder, so they appear in it without the player starting each game.
  if [ ! -f "$DATAROOT/.saves-copied-$(echo "$SAVES" | cksum | cut -d' ' -f1)" ]; then
    ( for g in "$DATAROOT"/*/; do
        g=${g%/}; n=$(basename "$g")
        [ "$n" = runtime ] || [ "$n" = "$NAME" ] || [ -f "$LOGS/.stop" ] && continue
        saves_out "$g" "$n" all
      done
      [ -f "$LOGS/.stop" ] || touch "$DATAROOT/.saves-copied-$(echo "$SAVES" | cksum | cut -d' ' -f1)" ) &
    PIDS+=($!)
  fi
fi

# ---- solo/offline mode: host the bundled multiworld inside the container
# The room page is only looked for when the room is somewhere else (WAKE_ROOM=0 in settings.conf: never).
ROOM_WAKE=${WAKE_ROOM:-1}
if [ "$SERVER" = local ]; then
  ROOM_WAKE=0
  MW=$(ls "$SHARED"/patches/*.archipelago 2>/dev/null | head -1)      # (a multiworld generated for testing)
  [ -n "$MW" ] || stop_early "SERVER=local is set, which plays a multiworld hosted on this handheld, but there is no .archipelago file for it. To play in a room on a website such as archipelago.gg, change the line SERVER=local in ${GAMEFILE:+$(basename "$GAMEFILE"), }settings.conf or $NAME.conf to the room's address (SERVER=host:port, as on the room page)."
  # The server keeps its save next to the multiworld file, so run it from a copy in the data folder.
  cp -n "$MW" "$DATA/save/" 2>/dev/null; MW=$DATA/save/$(basename "$MW")
  # Server console commands can be written to this pipe:  echo '/send Test Double' > .../logs/server.in
  rm -f "$LOGS/server.in"; mkfifo "$LOGS/server.in"; exec 4<>"$LOGS/server.in"
  ( cd "$AP" && exec "$PY" MultiServer.py --host localhost --port 38281 "$MW" ) <&4 > "$LOGS/server.log" 2>&1 &
  PIDS+=($!)
  SERVER=localhost:38281
  sleep 3
fi

# ---- SNES games: SNI sits between the Archipelago client and BizHawk
CLIENT_CMD=(BizHawkClient.py); CLIENT_NAME=
[ "$CLIENT" = sni ] && CLIENT_CMD=(SNIClient.py)
# Secret of Evermore has no client in Archipelago: its own, ap-soeclient (built by 04d-soeclient.sh), talks to
# SNI like SNIClient does. It is a program rather than a Python script, and takes the room address as a
# "/connect" command on its input instead of an option.
CLIENT_EXE=
case "$(echo "${PATCH:-}" | tr 'A-Z' 'a-z')" in
  *.apsoe) [ "$CLIENT" = sni ] && { CLIENT_EXE=$APP/soeclient/soeclient; CLIENT_NAME="Secret of Evermore client (ap-soeclient)"; } ;;
esac
[ "$CLIENT" = zillion ] && CLIENT_CMD=(ZillionClient.py)
[ "$CLIENT" = text ] && { CLIENT_CMD=(CommonClient.py); CLIENT_NAME="Text Client (the game joins the room itself)"; }
# Undertale Client, pointed at the save folder in the game's Wine prefix (proton_client.py).
[ "$CLIENT" = undertale ] && { CLIENT_CMD=("$APP/proton_client.py" undertale "$PROTON_PFX/pfx/drive_c/users/steamuser"); CLIENT_NAME="Undertale Client"; }
# The Gauntlet Legends client's status check is changed to one RetroArch survives (patch_ap.py, patch 8).
if [ "$CLIENT" = gl ]; then
  # (Run this way it has no log of its own until one is set up, as the Archipelago launcher would.)
  CLIENT_CMD=(-c 'import sys, Utils; Utils.init_logging("GauntletLegendsClient", exception_logger="Client")
from worlds.gl.GauntletLegendsClient import launch; launch(*sys.argv[1:])')
  CLIENT_NAME="Gauntlet Legends client"
fi
# Disc games: the client the game's world registers for its patch files (run_client.py). A PS2 game's talks to
# the emulator over PINE, which ARMSX2 serves on loopback TCP. The PS2 worlds' PINE code uses TCP only on Windows;
# the runtime's sitecustomize.py (pine_tcp/) makes it take that branch here, without changing the .apworld. A
# GameCube game's client uses the dolphin_memory_engine module; the one in dme_shim/ reaches Dolphin for Android
# through its GDB stub, on loopback TCP too. The 3DS client reaches Azahar by itself (its RPC server, UDP).
if [ "$CLIENT" = component ]; then
  CLIENT_CMD=("$APP/run_client.py" "$PATCH")
  [ -n "$MODGAME" ] && CLIENT_CMD=("$APP/run_client.py" --component "$MODCLIENT")   # (no patch file: by its name)
  if [ "$EMU" = dolphin ]; then
    CLIENT_NAME="${GTITLE:-disc game} client (Dolphin's GDB stub)"
    rm -f "$LOGS/dolphin.state"; export DROIDIPELAGO_DOLPHIN_STATE="$LOGS/dolphin.state" PYTHONPATH="$APP/dme_shim${PYTHONPATH:+:$PYTHONPATH}"
  elif [ "$EMU" = azahar ]; then
    CLIENT_NAME="${GTITLE:-3DS game} client (Azahar)"
    export DROIDIPELAGO_AZAHAR=1            # (run_client.py: read_game_again)
  else
    CLIENT_NAME="${GTITLE:-disc game} client (ARMSX2 over PINE)"
    rm -f "$LOGS/pine.state"; export DROIDIPELAGO_PINE_TCP=1 DROIDIPELAGO_PINE_STATE="$LOGS/pine.state" PYTHONPATH="$APP/pine_tcp${PYTHONPATH:+:$PYTHONPATH}"
  fi
fi
# A few games played in BizHawk have an Archipelago client of their own rather than BizHawk Client, and talk
# to it through their own connector script (loaded into BizHawk below). The patch file says which game it is.
# (The Link's Awakening client's --no-magpie switch is not used: in Archipelago 0.6.8 it makes the client's
# game loop fail as soon as the game is found, so no item is ever given.)
CONNECTOR_LUA=
if [ "$CLIENT" = bizhawk ] && [ "$EMU" = bizhawk ]; then
  case "$(echo "${PATCH:-}" | tr 'A-Z' 'a-z')" in
    *.aptloz) CLIENT_CMD=(Zelda1Client.py); CONNECTOR_LUA=connector_tloz.lua ;;
    *.apbn3) CLIENT_CMD=(MMBN3Client.py); CONNECTOR_LUA=connector_mmbn3.lua ;;
    # Adventure's client reads what it needs from the patch file; AP_PATCHED_ROM stops it building a ROM of
    # its own and starting an emulator (patch_ap.py, patch 7).
    *.apadvn) CLIENT_CMD=(AdventureClient.py "$PATCH"); CONNECTOR_LUA=connector_adventure.lua; export AP_PATCHED_ROM="$ROM" ;;
    *.apladx) CLIENT_CMD=(-c 'import sys; from worlds.ladx.LinksAwakeningClient import launch; launch(*sys.argv[1:])')
              CONNECTOR_LUA=connector_ladx_bizhawk.lua; CLIENT_NAME="Links Awakening DX client" ;;
  esac
fi
echo "== client: ${CLIENT_NAME:-${CLIENT_CMD[0]}}${CONNECTOR_LUA:+ with $CONNECTOR_LUA}"
[ "$CLIENT" = sni ] || drop_sni
if [ "$CLIENT" = sni ] && [ -n "${AP_SNI_PID:-}" ]; then
  # Droidipelago.sh already started the native (ARM) SNI; just make sure it is stopped with everything else.
  PIDS+=("$AP_SNI_PID")
  echo "== using native SNI (pid $AP_SNI_PID)"
elif [ "$CLIENT" = sni ]; then
  ( cd "$APP/sni" && unset DBUS_SESSION_BUS_ADDRESS && SNI_USB2SNES_LISTEN_ADDRS=127.0.0.1:23074 SNI_GRPC_LISTEN_HOST=127.0.0.1       exec ./sni ) > "$LOGS/sni.log" 2>&1 &
  PIDS+=($!)
fi

# A Link Between Worlds' .apworld unpacks 75 MB into the temporary folder whenever Archipelago is loaded, for any game,
# and a client that is stopped leaves it there: remove what earlier starts left.
rm -rf "${TMPDIR:-/tmp}"/albwrandomizer* 2>/dev/null

# ---- Archipelago client (restarted if it dies while the emulator is still open)
# It reads commands from this pipe, which must never hit EOF:  echo '!hint Roc Wing' > .../logs/client.in
rm -f "$LOGS/client.in"; mkfifo "$LOGS/client.in"; exec 3<>"$LOGS/client.in"
CLIENT_ARGS=(--connect "$SERVER")
[ -n "$PASSWORD" ] && CLIENT_ARGS+=(--password "$PASSWORD")
# Games whose ROM is not patched cannot tell the client who they are, so the slot name is passed in
# (read by the bundled client through AP_SLOT, see patch_ap.py).
# The Gauntlet Legends client and the disc games' clients ask for the slot name; the patch file has it.
if [ -z "$SLOT" ] && { [ "$CLIENT" = gl ] || [ "$CLIENT" = component ]; } && [ -n "${PATCH:-}" ]; then
  SLOT=$("$PY" -c 'import json, sys, zipfile; print(json.loads(zipfile.ZipFile(sys.argv[1]).read("archipelago.json"))["player_name"])' "$PATCH" 2>/dev/null)
fi
[ -n "$SLOT" ] && export AP_SLOT="$SLOT"
[ "$GUI" = 1 ] || CLIENT_ARGS+=(--nogui)
# No window may appear over the game: file choosers in the bundled client are disabled (see patch_ap.py).
[ "$GUI" = 1 ] || export AP_HEADLESS=1
# Clients that talk to RetroArch themselves start once it has loaded the game: RetroArch can crash if its
# command port is used while it is still loading (launch-retroarch.sh creates ra.ready).
rm -f "$LOGS/ra.ready"
RA_WAIT=0; case "$CLIENT" in zillion|gl) RA_WAIT=1 ;; esac
# ap-soeclient keeps its id for the room ("uuid") and reads the certificates for secure rooms from the folder it
# runs in; those certificates are the ones the bundled Python uses.
if [ -n "$CLIENT_EXE" ]; then
  mkdir -p "$DATA/soeclient"
  ln -sf "$APP/runtime/python/lib/python3.12/site-packages/certifi/cacert.pem" "$DATA/soeclient/cacert.pem"
fi
(
  cd "$AP" || exit
  CPID=
  trap 'kill "$CPID" 2>/dev/null; exit 0' TERM INT
  # Undertale's client makes its save folder inside the game's Wine prefix. On the first start Proton makes
  # that prefix itself (when the game starts, a moment later), and a half-made folder there could stop it: so
  # the client waits until the prefix is there.
  if [ "$CLIENT" = undertale ]; then
    until [ -f "$PROTON_PFX/pfx/user.reg" ] || [ -f "$LOGS/.stop" ]; do sleep 1; done
  fi
  while [ ! -f "$LOGS/.stop" ]; do
    if [ "$RA_WAIT" = 1 ]; then
      until [ -f "$LOGS/ra.ready" ] || [ -f "$LOGS/.stop" ]; do sleep 1; done
      [ -f "$LOGS/.stop" ] && break
    fi
    if [ -n "$CLIENT_EXE" ]; then
      # (Line by line: written to a file, its output would otherwise reach the log only in large blocks. The
      # helper is coreutils' stdbuf library, which comes with snes9x-nwa.)
      ( cd "$DATA/soeclient" && LD_PRELOAD=$APP/runtime/lib/libstdbuf.so _STDBUF_O=L exec "$CLIENT_EXE" ) <&3 >> "$LOGS/client.log" 2>&1 &
      CPID=$!
      echo "/connect $SERVER" >&3
      # It asks for the room password, when there is one, after connecting; it reads it as the next line.
      if [ -n "$PASSWORD" ]; then
        ( asked=$(grep -c '^Enter Password' "$LOGS/client.log")
          while kill -0 "$CPID" 2>/dev/null; do
            sleep 2; n=$(grep -c '^Enter Password' "$LOGS/client.log")
            [ "$n" -gt "$asked" ] && { asked=$n; echo "$PASSWORD" >&3; }
          done ) &
      fi
    else
      "$PY" "${CLIENT_CMD[@]}" "${CLIENT_ARGS[@]}" <&3 >> "$LOGS/client.log" 2>&1 &
      CPID=$!
    fi
    echo "$CPID" > "$LOGS/client.pid"
    # The RetroArch app (RETROARCH=android) can quit and start again under a running session. Zillion's and
    # Gauntlet Legends' clients keep a socket to it that stays closed after that, so when ra_wait.py sees
    # RetroArch go (it removes ra.ready) the client is stopped, and started again once the next game is up.
    if [ "$RA_WAIT" = 1 ] && [ "$RA_ANDROID" = 1 ]; then
      ( while kill -0 "$CPID" 2>/dev/null; do
          [ -f "$LOGS/ra.ready" ] || { echo "== RetroArch went away: the client starts again with the next game" >> "$LOGS/client.log"; kill "$CPID"; break; }
          sleep 2
        done ) &
    fi
    wait "$CPID"; rc=$?
    # run_client.py exits 3 when no installed world has a client for the patch file: starting it again
    # would not change that.
    if [ "$CLIENT" = component ] && [ "$rc" = 3 ]; then
      echo "== no Archipelago client claims this $([ -n "$MODGAME" ] && echo game || echo "patch file"); check that its game's .apworld is in Droidipelago/apworlds" >> "$LOGS/client.log"
      break
    fi
    [ -f "$LOGS/.stop" ] || { echo "== client exited, restarting" >> "$LOGS/client.log"; sleep 2; }
  done
) &
PIDS+=($!)

# ---- keep the room connection up without the player doing anything
# Two things break it. archipelago.gg pauses a room after two hours without activity: the connection is then
# refused, and the client gives up and waits for a command. And DroidDeck stops every program of the session
# while the screen is off or the player has switched away: the room drops the silent client after about 40
# seconds, and when the handheld wakes the client may not notice that its connection is dead.
# This loop handles both: it opens the room's web page (which wakes a paused room, see wake_room.py) and
# tells the client to connect again.
wake_room() {
  [ "$ROOM_WAKE" = 1 ] || return 0
  local out addr
  # (Only the helper's own two lines are read: under x86 translation other notes get mixed into the output.)
  out=$("$PY" "$APP/wake_room.py" "$SERVER" "$(basename "${PATCH:-none}")" "${ROOM:-}" 2>/dev/null)
  echo "== $(echo "$out" | grep '^room page: ' | head -1)" | tee -a "$LOGS/client.log"
  addr=$(echo "$out" | grep -E '^[A-Za-z0-9.-]+:[0-9]+$' | tail -1)
  case "$out" in *"not known"*) ROOM_WAKE=0 ;; esac          # nothing to ask again later
  case "$addr" in
    "$SERVER"|"") ;;
    *:*) echo "== the room's address is now $addr (was $SERVER)" | tee -a "$LOGS/client.log"; SERVER=$addr ;;
  esac
  return 0
}
reconnect() {
  echo "== asking the client to connect to $SERVER ($1)" | tee -a "$LOGS/client.log"
  echo "/connect $SERVER" > "$LOGS/client.in"
}
(
  wake_room                                    # a head start for a paused room; harmless for a running one
  SLEPT_AT=0; LAST=$(date +%s)
  SAY_AFTER=0                                  # say once in launcher.log when a connection appears after this line
  while [ ! -f "$LOGS/.stop" ]; do
    nap 10
    [ -f "$LOGS/.stop" ] && break
    NOW=$(date +%s); GAP=$((NOW - LAST - 10)); LAST=$NOW
    if [ "$GAP" -ge 60 ]; then
      # Far more time went by than this loop waited: everything was stopped for that long.
      echo "== the handheld was asleep for about $((GAP / 60)) min $((GAP % 60)) s; checking the room connection" | tee -a "$LOGS/client.log"
      SLEPT_AT=$(wc -l < "$LOGS/client.log")
      continue                                 # one more round, so the client can notice and reconnect itself
    fi
    OK=$(grep -n '^Connected$\|has joined' "$LOGS/client.log" 2>/dev/null | tail -1 | cut -d: -f1)
    BAD=$(grep -n 'Connection refused by the server\|no active multiworld server connection\|Connect call failed' "$LOGS/client.log" 2>/dev/null | tail -1 | cut -d: -f1)
    if [ -n "$BAD" ] && [ "$BAD" -gt "${OK:-0}" ]; then
      wake_room; nap 5
      # Usually a room archipelago.gg paused and is still starting: not an error yet.
      reconnect "the room did not answer yet; a paused room takes up to a minute to start"
      SAY_AFTER=$(wc -l < "$LOGS/client.log"); nap 15
    elif [ "$SLEPT_AT" -gt 0 ] && [ "${OK:-0}" -le "$SLEPT_AT" ]; then
      reconnect "no sign of a new connection since waking"
      SAY_AFTER=$(wc -l < "$LOGS/client.log")
    elif [ "$SAY_AFTER" -ge 0 ] && [ "${OK:-0}" -gt "$SAY_AFTER" ]; then
      echo "== connected to the room ($SERVER)" | tee -a "$LOGS/client.log"
      SAY_AFTER=-1
    fi
    SLEPT_AT=0
  done
) &
PIDS+=($!)

# ---- room connection status for the player, who has no client window on a handheld: kept in status.txt
# for BizHawk's in-game menu, and shown on the game screen as notifications in RetroArch (ap_status.py)
STATUS_ARGS=(); [ "$EMU" = retroarch ] && STATUS_ARGS=(--retroarch)
# On a handheld, Droidipelago.sh keeps a loop waiting to run this and the companion page on the device's own
# ARM Python (docs/NATIVE-ARM-HELPERS.md). The tracker stays x86: with the page there, the launcher starts
# it when the page asks (below). If the loop does not answer within
# 10 seconds, both run on the runtime's Python here, as before. (NATIVE_HELPERS=0 in settings.conf: never.)
TRACKER_ON=0
[ "${AP_PANEL:-1}" != 0 ] && [ "${TRACKER:-1}" != 0 ] && [ -x "$APP/poptracker/poptracker" ] && TRACKER_ON=1
PANEL_NATIVE=0
if [ -n "${AP_NATIVE_PID:-}" ] && [ "${NATIVE_HELPERS:-1}" != 0 ] && [ -d "${AP_NATIVE_REQ:-}" ]; then
  pn=0; [ "${AP_PANEL:-1}" != 0 ] && pn=1
  printf 'LOGS=%s\nSERVER=%s\nSLOT=%s\nNOTIFY=%s\nRA=%s\nPANEL=%s\n' "$LOGS" "$SERVER" "${AP_SLOT:-}" \
    "${NOTIFY_ITEMS:-1}" "$([ "$EMU" = retroarch ] && echo 1 || echo 0)" "$pn" > "$AP_NATIVE_REQ/go.tmp" &&
    mv "$AP_NATIVE_REQ/go.tmp" "$AP_NATIVE_REQ/go"
  for _ in $(seq 40); do [ -s "$AP_NATIVE_REQ/ack" ] && break; sleep 0.25; done
  if [ -s "$AP_NATIVE_REQ/ack" ]; then
    echo "== helpers on the device's own Python: $(cat "$AP_NATIVE_REQ/ack")$([ "$pn" = 1 ] && echo ', status and page' || echo ', status only')"
    PIDS+=("$AP_NATIVE_PID"); PANEL_NATIVE=$pn
  else
    echo "== the device's own Python did not answer; helpers run on the runtime's Python"; drop_native
  fi
else
  drop_native
fi
if [ -z "${AP_NATIVE_PID:-}" ]; then
  # (NOTIFY_ITEMS=0 in settings.conf turns off the RetroArch notifications for items sent and received.)
  AP_SERVER=$SERVER NOTIFY_ITEMS=${NOTIFY_ITEMS:-1} "$PY" "$APP/ap_status.py" "$LOGS" "${STATUS_ARGS[@]}" > "$LOGS/status.log" 2>&1 &
  PIDS+=($!)
fi

# ---- optional, off unless UPDATE_CHECK=1 in settings.conf: is there a newer Droidipelago release? One line in
# the client's messages (on the companion page) and, for games in RetroArch, one notification (ap_status.py).
# check_update.py asks GitHub's public release list and sends nothing about the player or the game.
if [ "${UPDATE_CHECK:-0}" = 1 ]; then
  ( out=$("$PY" "$APP/check_update.py" "$APP" 2>/dev/null | grep '^update: ' | tail -1)
    echo "== $out"
    case "$out" in *" is available "*) echo "== ${out#update: }" >> "$LOGS/client.log" ;; esac ) &
  PIDS+=($!)
fi

# ---- a web page with the client's messages and a box for hints and chat, on 127.0.0.1 only, for a second
# screen or a browser beside the game (ap_panel.py, docs/SECOND-SCREEN.md; AP_PANEL=0 in settings.conf: off)
if [ "${AP_PANEL:-1}" != 0 ]; then
  [ "$PANEL_NATIVE" = 1 ] || { "$PY" "$APP/ap_panel.py" "$LOGS" $$ > "$LOGS/panel.log" 2>&1 & PIDS+=($!); }
  ( for _ in $(seq 30); do                    # (Python starts slowly under x86 translation)
      [ -s "$LOGS/panel.url" ] && { echo "== game page for the Droidipelago app: $(head -1 "$LOGS/panel.url")" >> "$LOGS/client.log"; break; }
      nap 1
    done ) &
  PIDS+=($!)
fi

# ---- PopTracker for the page's Tracker tab, when the player has put the game's pack in Droidipelago/trackers
# (ap_tracker.py, docs/TRACKERS.md; TRACKER=0 in settings.conf: off). It joins the same room and slot.
# Without a pack the tab says where to put one. It starts only when someone first opens the Tracker tab:
# the page (ap_panel.py) runs the command written here, so a player who never looks at the tracker never
# pays its memory (ap_tracker.py, Xvfb and PopTracker, all under x86 translation). Starting late loses
# nothing: PopTracker reads the slot's checks and items from the room when it joins.
# TRACKER_LAZY=0 in settings.conf: start it with the game, as before.
rm -f "$LOGS/tracker.start" "$LOGS/tracker.json" "$LOGS/tracker.ask" "$LOGS/tracker.go"
if [ "$TRACKER_ON" = 1 ]; then
  TRACKER_ARGS=(--server "$SERVER" --packs "$SHARED/trackers")
  [ -n "$SLOT" ] && TRACKER_ARGS+=(--slot "$SLOT")
  [ -n "$PASSWORD" ] && TRACKER_ARGS+=(--password "$PASSWORD")
  [ -n "$PATCH" ] && TRACKER_ARGS+=(--patch "$PATCH")
  TRACKER_CMD=(env TRACKER_SIZE="${TRACKER_SIZE:-}" TRACKER_VARIANT="${TRACKER_VARIANT:-}" TRACKER_IDLE="${TRACKER_IDLE:-}"
    TRACKER_PACK="${TRACKER_PACK:-}" TRACKER_DOWNLOAD="${TRACKER_DOWNLOAD:-1}"
    "$PY" "$APP/ap_tracker.py" "$LOGS" $$ "${TRACKER_ARGS[@]}")
  if [ "${TRACKER_LAZY:-1}" = 0 ]; then
    "${TRACKER_CMD[@]}" > "$LOGS/tracker.log" 2>&1 &
    PIDS+=($!)
  else
    # One line of shell for the page to run. It may carry the room's password, so only its owner can read it,
    # the page deletes it once read, cleanup deletes it at the end, and sync_logs copies only *.log and *.png.
    # ap_tracker.py is then the page's child: cleanup's pkill -P stops it, and it stops its own Xvfb and
    # PopTracker on SIGTERM or when the launcher ($$) has gone, as before.
    if [ "$PANEL_NATIVE" = 1 ]; then
      # A page on the device's own Python cannot start this x86 command itself: it leaves tracker.go (named
      # by tracker.ask), and this loop, under translation, starts the tracker. ap_tracker.py takes its place,
      # so cleanup stops it as before.
      : > "$LOGS/tracker.ask"
      ( until [ -f "$LOGS/tracker.go" ] || [ -f "$LOGS/.stop" ]; do sleep 1; done
        [ -f "$LOGS/.stop" ] || exec "${TRACKER_CMD[@]}" > "$LOGS/tracker.log" 2>&1 ) &
      PIDS+=($!)
    else
      ( umask 077; { printf 'exec'; printf ' %q' "${TRACKER_CMD[@]}"; printf ' > %q 2>&1\n' "$LOGS/tracker.log"; } > "$LOGS/tracker.start" )
    fi
    echo "== tracker: starts when the Tracker tab in the Droidipelago app is first opened"
  fi
fi

# Whether the X display takes connections yet (right after a restart it may not).
x_ready() {
  "$PY" - <<'PYEOF' 2>/dev/null
import ctypes, ctypes.util, sys
x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
x.XOpenDisplay.restype = ctypes.c_void_p
x.XOpenDisplay.argtypes = [ctypes.c_char_p]
sys.exit(0 if x.XOpenDisplay(None) else 1)
PYEOF
}

# RetroArch and snes9x-nwa open a control port on every network, and DroidDeck's session shares Android's: the
# launchers preload build/loopback.c into them, which keeps that port on this device. ld.so splits LD_PRELOAD at
# spaces and colons, so a runtime path with one goes without, and the log says so.
LOOPBACK=
if [ "$EMU" = retroarch ] || [ "$EMU" = snes9x ]; then
  LOOPBACK=$APP/preload/droidipelago-loopback.so
  case "$LOOPBACK" in *[[:space:]:]*) echo "== the emulator's control port stays open on every network: the runtime's path has a space or colon"; LOOPBACK= ;; esac
  [ -n "$LOOPBACK" ] && [ ! -f "$LOOPBACK" ] && LOOPBACK=
fi
# port_where <udp|tcp> <port> <name>: says in the log which address an emulator's control port is on, from
# /proc/net (an address of all zeros is every network). Android may not let the session read /proc/net, and
# then the log says that instead.
port_where() {
  local hex t found
  hex=$(printf '%04X' "$2")
  t=$(cat "/proc/net/$1" "/proc/net/${1}6" 2>/dev/null)
  [ -n "$t" ] || { echo "== $3's port $2: /proc/net cannot be read here"; return; }
  found=$(echo "$t" | awk -v p=":$hex" -v tcp="$1" '$2 ~ p"$" && (tcp != "tcp" || $4 == "0A") {print $2}')
  if [ -z "$found" ]; then echo "== $3's port $2: not found in /proc/net"
  elif echo "$found" | grep -qE '^0+:'; then echo "== WARNING: $3's port $2 is open on every network (the loopback preload did not take)"
  else echo "== $3's port $2: this device only ($(echo $found))"; fi
}

if [ "$EMU" = retroarch ]; then . "$APP/launch-retroarch.sh"; fi
if [ "$EMU" = snes9x ]; then . "$APP/launch-snes9x.sh"; fi
if [ "$EMU" = pcgame ]; then . "$APP/launch-pcgame.sh"; fi
if [ "$EMU" = armsx2 ]; then . "$APP/launch-armsx2.sh"; fi
if [ "$EMU" = dolphin ]; then . "$APP/launch-dolphin.sh"; fi
if [ "$EMU" = azahar ]; then . "$APP/launch-azahar.sh"; fi

# ---- BizHawk settings: created once, then BizHawk keeps them (controller remaps etc. persist)
CFG=$DATA/bizhawk/config.ini
if [ ! -f "$CFG" ]; then
  FS=false; [ "$FULLSCREEN" = 1 ] && FS=true
  cat > "$CFG" <<EOF
{
  "LastWrittenFrom": "$(cat "$BIZ/.version" 2>/dev/null)",
  "SkipSuperuserPrivsCheck": true,
  "StartFullscreen": $FS,
  "SuppressAskSave": true,
  "AutosaveSaveRAM": true,
  "FlushSaveRamFrames": 300,
  "BackupSaveram": true,
  "UpdateAutoCheckEnabled": false,
  "RunInBackground": true,
  "AcceptBackgroundInput": true,
  "AcceptBackgroundInputControllerOnly": true,
  "PreferredCores": { "SNES": "BSNESv115+", "A26": "Atari2600Hawk" }
}
EOF
fi
# Settings the launcher needs on every start, also in a config BizHawk has since rewritten.
# The right stick click (R3) opens the launcher's own in-game menu (apmenu.lua). BizHawk's menu bar is not
# bound to the controller: on the handheld its menus only open once per launch and need a pointer. To get
# it anyway, set BIZ_MENU_KEYS in the game's .conf file (for example BIZ_MENU_KEYS="X1 RightTrigger").
BIZ_MENU_KEYS=${BIZ_MENU_KEYS:-} "$PY" - "$CFG" <<'PYEOF'
import json, os, sys
path = sys.argv[1]
cfg = json.load(open(path, encoding="utf-8-sig"))
keys = cfg.setdefault("HotkeyBindings", {})
if isinstance(keys, dict):
    keys["Toggle Menu"] = os.environ["BIZ_MENU_KEYS"]
    # While BizHawk is paused its menus do not open on the handheld, so pausing must not depend on the
    # menu: the left stick click (L3) pauses and unpauses.
    keys["Pause"] = os.environ.get("BIZ_PAUSE_KEYS", "Pause, X1 LeftThumb")
# A double tap on the game picture would otherwise switch BizHawk between full-screen and windowed.
cfg["DispChromeAllowDoubleClickFullscreen"] = False
cfg["SkipSuperuserPrivsCheck"] = True
# BizHawk's default Atari 2600 core, Stella, runs in the "waterbox" sandbox, which cannot load on these
# handhelds (see docs/DEVELOPMENT.md); its own Atari2600Hawk core can. Adventure is played on it.
cores = cfg.setdefault("PreferredCores", {})
if isinstance(cores, dict):
    cores["A26"] = "Atari2600Hawk"
json.dump(cfg, open(path, "w", encoding="utf-8"), indent=2)
PYEOF

# BizHawk writes battery saves and savestates under its own folder; point those at the data folder.
for sys in GBA Gameboy NES SNES N64 PSX NDS Genesis SMS A26; do
  mkdir -p "$DATA/bizhawk/$sys"
  # The runtime is shared between games, so the links are re-pointed at this game's data on every start.
  if [ ! -L "$BIZ/$sys" ] && [ -d "$BIZ/$sys" ]; then
    cp -an "$BIZ/$sys/." "$DATA/bizhawk/$sys/" 2>/dev/null; rm -rf "$BIZ/$sys"
  fi
  ln -sfn "$DATA/bizhawk/$sys" "$BIZ/$sys"
done

# BizHawk loads a "session" of scripts: the Archipelago connector, and the controller-driven in-game menu.
CONNECTOR=$AP/data/lua/connector_bizhawk_generic.lua
[ "$CLIENT" = sni ] && CONNECTOR=$APP/sni/lua/Connector.lua
[ -n "$CONNECTOR_LUA" ] && CONNECTOR=$AP/data/lua/$CONNECTOR_LUA
LUA=$DATA/bizhawk/archipelago.luases
{
  echo "1 $CONNECTOR"
  [ "${AP_MENU:-1}" = 1 ] && echo "1 $APP/apmenu.lua"
} > "$LUA"
export AP_LOGS="$LOGS"
if [ -n "${AP_SELFTEST:-}" ]; then
  # Self-test: run N frames, save a screenshot to the logs folder, then quit.
  cat > "$DATA/bizhawk/selftest.lua" <<EOF
local n = 0
while true do
  n = n + 1
  if n == $AP_SELFTEST then client.screenshot("$LOGS/selftest.png") end
  if n == $AP_SELFTEST + 60 then client.exit() end
  emu.frameadvance()
end
EOF
  echo "1 $DATA/bizhawk/selftest.lua" >> "$LUA"
fi

# ---- keep BizHawk's Lua Console (which must stay open) from covering the game in game mode
if [ "${HIDE_LUA_CONSOLE:-1}" = 1 ]; then
  "$PY" "$APP/hidewin.py" 0 "Lua Console" >> "$LOGS/hidewin.log" 2>&1 &
  PIDS+=($!)
fi

# ---- BizHawk, restarted automatically if it stalls or fails before the connector script loads
# Two start-up failures happen now and then on the handheld: BizHawk hangs before opening its window, or it
# starts while the display is not accepting programs yet ("x11 not available") and shows an error box instead
# of the game. Both are cured by starting it again, so that is done here without the player doing anything.
cd "$BIZ" || exit 1
ATTEMPT=0; MAX_ATTEMPTS=${START_ATTEMPTS:-5}
while :; do
  ATTEMPT=$((ATTEMPT + 1))
  # Wait (15 seconds at most) until the display takes connections; right after a restart it may not.
  n=0; until x_ready || [ "$n" -ge 15 ]; do sleep 1; n=$((n + 1)); done
  [ "$n" -gt 0 ] && echo "== waited ${n}s for the display"
  # DroidDeck's game mode normally shows only the game's graphics surface, which hides BizHawk's menu bar.
  # With its direct-present layer off, the whole window is shown, so the menu is visible when toggled.
  ENABLE_GAMESCOPE_WSI=${BIZ_GAMESCOPE_WSI:-0} "$MONO" EmuHawk.exe --config="$CFG" --lua="$LUA" "$ROM" > "$LOGS/emuhawk.log" 2>&1 &
  EMU_PID=$!
  WAITED=0; STALLED=
  while kill -0 "$EMU_PID" 2>/dev/null; do
    sleep 5; WAITED=$((WAITED + 5))
    grep -q "loaded script" "$LOGS/emuhawk.log" 2>/dev/null && break
    if [ "$ATTEMPT" -ge "$MAX_ATTEMPTS" ]; then
      # The last attempt gets longer, then stops with a message instead of a black screen that never ends.
      [ "$WAITED" -ge "${START_LAST_TIMEOUT:-300}" ] && { STALLED=last; break; }
      continue
    fi
    if grep -q "x11 not available\|Could not init SDL video" "$LOGS/emuhawk.log" 2>/dev/null; then STALLED="could not reach the display"; break; fi
    if [ "$WAITED" -ge "${START_TIMEOUT:-45}" ]; then STALLED="did not finish starting in ${START_TIMEOUT:-45}s"; break; fi
  done
  if [ "$STALLED" = last ]; then
    echo "== BizHawk did not finish starting in ${WAITED}s (attempt $ATTEMPT, the last)"
    kill -QUIT "$EMU_PID" 2>/dev/null; sleep 2
    kill "$EMU_PID" 2>/dev/null; sleep 2; kill -9 "$EMU_PID" 2>/dev/null; wait "$EMU_PID" 2>/dev/null
    stop_early "$(basename "$ROM")

BizHawk, the emulator for this game, did not start after $ATTEMPT tries. Restart the handheld (hold the power button, then Restart) and start this again. If it happens again, see Droidipelago/logs/$NAME/emuhawk.log and include it when you ask for help."
  fi
  if [ -n "$STALLED" ]; then
    echo "== BizHawk $STALLED (attempt $ATTEMPT); restarting it"
    # Ask Mono for a dump of what every thread is doing, for whoever looks into the cause later.
    kill -QUIT "$EMU_PID" 2>/dev/null; sleep 2
    cp "$LOGS/emuhawk.log" "$LOGS/emuhawk-stalled-$ATTEMPT.log" 2>/dev/null
    kill "$EMU_PID" 2>/dev/null; sleep 2; kill -9 "$EMU_PID" 2>/dev/null; wait "$EMU_PID" 2>/dev/null
    sleep 2
    continue
  fi
  echo "== BizHawk up after ${WAITED}s (attempt $ATTEMPT)"
  wait "$EMU_PID"; RC=$?
  echo "== BizHawk exited ($RC)"
  emu_ended BizHawk "$RC" emuhawk.log
  break
done
