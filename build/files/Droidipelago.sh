#!/bin/bash
# Entry point. Add THIS file in DroidDeck (Desktop tab > + > Script).
#
# It sits at the top of the Droidipelago folder, which the player may put anywhere DroidDeck can see (the top
# of internal storage is suggested; Download or an SD card work too). DroidDeck runs it in place, from that
# folder, so updating this file updates the tile. The game comes from the newest Archipelago patch file in the
# folder's patches/, applied to the player's own ROM from its roms/. The emulators and Archipelago client come
# from its runtime/, unpacked on first use.
#
# On an ARM handheld DroidDeck runs this script natively when the folder holds no x86-only programs (the
# Droidipelago folder holds none outside the layer archives). It starts the one helper that must be native (SNI, for SNES games) and then runs the real
# launcher under x86 translation.
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
cd "$HERE" || exit 1
# Archipelago runs optimized, like its official release (also set in launch.sh; here too so that a newer
# Droidipelago.sh fixes an older unpacked runtime): otherwise Utils.deprecate() raises and some community
# .apworlds fail to patch.
export PYTHONOPTIMIZE=1
RT=${XDG_DATA_HOME:-$HOME/.local/share}/archipelago-android/runtime
ARCH=$(uname -m)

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
# Waiting in the native loops below. DroidDeck 0.8.0 starts every program a native script runs in an Android
# process of its own (com.droiddeck.launcher:gNN, "GuestWorker"), which Android then tears down again, so a
# `sleep 2` in a loop that lasts the whole game meant a new Android process every 2 seconds. nap waits with
# bash's own read instead, on a pipe this script holds open and never writes to: no program is started.
# Without the pipe (no mkfifo) it falls back to sleep.
NAP_FIFO=/tmp/ap-nap-$$
NAP_FD=
if rm -f "$NAP_FIFO" && mkfifo "$NAP_FIFO" 2>/dev/null && [ -p "$NAP_FIFO" ]; then
  exec {NAP_FD}<>"$NAP_FIFO" || NAP_FD=
  rm -f "$NAP_FIFO"
fi
nap() {  # nap <seconds>
  if [ -n "$NAP_FD" ]; then read -r -t "$1" -u "$NAP_FD" _; else sleep "$1"; fi
  return 0
}
note() {
  echo "== $*"
  mkdir "$HERE/logs" 2>/dev/null; echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$HERE/logs/runtime-updates.txt" 2>/dev/null
  return 0
}
untar() {  # untar <archive> <folder>
  tar xzf "$1" -C "$2" 2>/dev/null
}

# ---- start-up check, before anything is unpacked or started (docs/DEVELOPMENT.md, "Start-up check")
# 1. What an earlier Droidipelago start left running (a session DroidDeck suspended, a test stopped partway) is
#    stopped: it holds memory, and ports the new game needs (a second SNI refuses to start). A process is ours
#    only when it carries the AP_DROIDIPELAGO_START mark exported here (every program a start runs inherits it),
#    or runs a program or script from the unpacked runtime; never by its name alone. DroidDeck's own programs,
#    Steam, Wine and the like are never stopped, even when an earlier start left them.
# 2. Other large programs (Steam, Wine or Proton, another DroidDeck session, any program over 300 MB) are noted.
# 3. Free memory, swap and storage, and 4. DroidDeck's FEX build, refresh rate and device are noted.
# It reads /proc with shell builtins, so it costs a few hundredths of a second. The findings go into
# $AP_STARTCHECK: "== " lines that launch.sh copies into launcher.log, and "@KEY=value" lines it reads to ask the
# player whether to go on when memory or storage is short. START_CHECK=0 in settings.conf turns it off.
export AP_DROIDIPELAGO_START=$$
export AP_STARTCHECK=/tmp/ap-startcheck-$$
SC_FREE_KB=                                  # free space where the runtime unpacks, for the unpack below
sc_rt() {  # sc_rt <path>: whether it lies in the unpacked runtime
  case "$1" in "$RT"/*) return 0 ;; esac
  [ -n "$SC_RTP" ] && case "$1" in "$SC_RTP"/*) return 0 ;; esac
  return 1
}
sc_mb() { echo "$(( ($1 + 512) / 1024 ))"; }   # kB to MB
sc_alive() {  # sc_alive <pid>: still running. A zombie is not: under DroidDeck nothing may reap it soon.
  local s
  s=$(< "/proc/$1/stat") 2>/dev/null || return 1
  s=${s##*) }; [ "${s%% *}" != Z ]
}
start_check() {
  local t0=${EPOCHREALTIME:-$SECONDS} d p k v name state ppid rss prog what i q n grp ours never fs blk used avail
  local -A PP=() ST=() RS=() WH=() OURS=() NEVER=() ANC=() MARK=() GRSS=() GN=()
  local -a A=() STOP=()
  SC_RTP=$(cd "$RT" 2>/dev/null && pwd -P)
  for p in $(grep -lsaF 'AP_DROIDIPELAGO_START=' /proc/[0-9]*/environ); do p=${p#/proc/}; MARK[${p%/environ}]=1; done
  # This script and the programs that started it (DroidDeck's session, a terminal) are not looked at.
  q=$$; n=0
  while [ -n "$q" ] && [ "$q" -gt 0 ] && [ "$n" -lt 64 ]; do
    ANC[$q]=1; p=$q; q=
    while read -r k v _; do [ "$k" = PPid: ] && { q=$v; break; }; done < "/proc/$p/status"
    n=$((n + 1))
  done
  for d in /proc/[0-9]*; do
    p=${d#/proc/}
    [ -n "${ANC[$p]:-}" ] && continue
    A=(); mapfile -d '' -n 4 A < "$d/cmdline" || continue
    [ "${#A[@]}" -gt 0 ] || continue                      # kernel threads
    name=; state=; ppid=; rss=0
    while read -r k v _; do
      case "$k" in State:) state=$v ;; PPid:) ppid=$v ;; VmRSS:) rss=$v; break ;; esac
    done < "$d/status" || continue
    # Under x86 translation the program is FEX's, with the x86 program as its first argument.
    i=0; case "${A[0]##*/}" in FEXInterpreter|FEX|FEXLoader|ld-linux*) i=1 ;; esac
    prog=${A[$i]##*/}; what=$prog
    case "$prog" in bash|sh|python3*|mono|env) [ -n "${A[$((i + 1))]:-}" ] && what="$prog ${A[$((i + 1))]##*/}" ;; esac
    ours=; [ -n "${MARK[$p]:-}" ] && ours=1
    sc_rt "${A[$i]}" && ours=1
    case "$prog" in
      bash|sh|python3*|mono|env) sc_rt "${A[$((i + 1))]:-}" && ours=1
                                 [ "${A[$((i + 1))]##*/}" = Droidipelago.sh ] && ours=1 ;;
      sni|sni-arm64) sc_rt "$(readlink "$d/exe")" && ours=1 ;;
    esac
    never=
    case "$prog" in
      FEXServer|gamescope*|Xwayland|steam*|*webhelper*|wine*|*.exe|proton|pressure-vessel*|srt-*|reaper|droiddeck*|pipewire*|wireplumber|pulseaudio|dbus*|adbd|sshd|login|systemd*|init)
        never=1 ;;
    esac
    PP[$p]=$ppid; ST[$p]=$state; RS[$p]=$rss; WH[$p]=$what; [ -n "$ours" ] && OURS[$p]=1; [ -n "$never" ] && NEVER[$p]=1
  done
  # This start's own processes are left alone: those under this script (none yet, but to be sure).
  for p in "${!OURS[@]}"; do
    q=${PP[$p]}; n=0; while [ -n "$q" ] && [ "$q" -gt 1 ] && [ "$n" -lt 64 ]; do
      [ "$q" = $$ ] && { unset "OURS[$p]"; break; }; q=${PP[$q]:-}; n=$((n + 1))
    done
  done
  for p in "${!OURS[@]}"; do [ -z "${NEVER[$p]:-}" ] && STOP+=("$p"); done
  if [ "${#STOP[@]}" -gt 0 ]; then
    what=
    for p in "${STOP[@]}"; do
      what="$what, ${WH[$p]} (pid $p, $(sc_mb "${RS[$p]}") MB$(case "${ST[$p]}" in T*|t*) echo ', suspended' ;; esac))"
    done
    # TERM lets an earlier launcher copy its saves out; CONT wakes what DroidDeck had suspended so it can act on it.
    kill -TERM "${STOP[@]}" 2>/dev/null; kill -CONT "${STOP[@]}" 2>/dev/null
    n=0; while [ "$n" -lt 30 ]; do
      q=; for p in "${STOP[@]}"; do sc_alive "$p" && q="$q $p"; done
      [ -z "$q" ] && break; sleep 0.1; n=$((n + 1))
    done
    [ -n "$q" ] && { kill -KILL $q 2>/dev/null; sleep 0.2; }
    q=; for p in "${STOP[@]}"; do sc_alive "$p" && q="$q $p"; done
    echo "== start-up check: stopped ${#STOP[@]} programs an earlier Droidipelago start left running: ${what#, }"
    [ -n "$q" ] && echo "!! start-up check: these did not stop:$q"
    echo "@LEFTOVERS=${#STOP[@]}"
  fi
  # Other large programs: noted, never stopped. RSS counts shared memory once per process, so sums run high.
  for p in "${!WH[@]}"; do
    [ -n "${OURS[$p]:-}" ] && [ -z "${NEVER[$p]:-}" ] && continue
    prog=${WH[$p]%% *}; grp=; rss=${RS[$p]}
    case "$prog" in
      steam|steam.sh|steamwebhelper|steam-runtime*|steamerrorreporter*|pressure-vessel*|srt-bwrap|reaper) grp=Steam ;;
      wineserver|wine|wine64|wine*-preloader|*.exe|proton) grp="Windows programs (Wine or Proton)" ;;
      droiddeck-session) grp="another DroidDeck session" ;;
      dotnet|mono) [ "$rss" -ge 153600 ] && grp="a .NET program ($prog)" ;;
      *) [ "$rss" -ge 307200 ] && grp=${WH[$p]} ;;
    esac
    [ -n "$grp" ] || continue
    GRSS[$grp]=$(( ${GRSS[$grp]:-0} + rss )); GN[$grp]=$(( ${GN[$grp]:-0} + 1 ))
  done
  what=
  for grp in "${!GRSS[@]}"; do
    n=$(( (GRSS[$grp] + 51200) / 102400 ))         # tenths of a GB
    what="$what, $grp ($((n / 10)).$((n % 10)) GB$([ "${GN[$grp]}" -gt 1 ] && echo " in ${GN[$grp]} processes"))"
  done
  what=${what#, }
  if [ -n "$what" ]; then echo "== start-up check: also running: $what"; echo "@OTHERS=$what"; fi
  # Memory and storage.
  local mt=0 ma=0 st=0 sf=0
  while read -r k v _; do
    case "$k" in MemTotal:) mt=$v ;; MemAvailable:) ma=$v ;; SwapTotal:) st=$v ;; SwapFree:) sf=$v ;; esac
  done < /proc/meminfo
  [ -n "${AP_TEST_MEMAVAIL_MB:-}" ] && ma=$((AP_TEST_MEMAVAIL_MB * 1024))
  local base=${XDG_DATA_HOME:-$HOME/.local/share} rtfree= herefree=
  while [ ! -d "$base" ] && [ -n "$base" ]; do base=${base%/*}; done
  { read -r _; read -r fs blk used rtfree _; read -r fs blk used herefree _; } < <(df -Pk "${base:-/}" "$HERE" 2>/dev/null)
  [ -n "${AP_TEST_FREE_MB:-}" ] && { rtfree=$((AP_TEST_FREE_MB * 1024)); herefree=$rtfree; }
  SC_FREE_KB=$rtfree
  echo "== start-up check: memory $(sc_mb "$ma") MB free of $(sc_mb "$mt") MB, swap $(sc_mb "$sf") MB free of $(sc_mb "$st") MB; storage free: $( [ -n "$rtfree" ] && echo "$(sc_mb "$rtfree") MB" || echo unknown) for the runtime and saves (${base:-/}), $( [ -n "$herefree" ] && echo "$(sc_mb "$herefree") MB" || echo unknown) in the Droidipelago folder"
  echo "@MEM_FREE_MB=$(sc_mb "$ma")"; echo "@MEM_TOTAL_MB=$(sc_mb "$mt")"
  [ -n "$rtfree" ] && echo "@RT_FREE_MB=$(sc_mb "$rtfree")"
  [ -n "$herefree" ] && echo "@HERE_FREE_MB=$(sc_mb "$herefree")"
  # DroidDeck's setup: its own FEX build (the tag changes with every FEX update DroidDeck installs), the screen.
  # The FEX settings and preset reach only programs run through droiddeck-fex, so launch.sh notes those.
  local tagf=/usr/local/share/fex-emu/.droiddeck-tag tag= facts=
  if [ -f "$tagf" ]; then read -r tag < "$tagf"; facts="FEX build ${tag:-unknown} (installed $(date -r "$tagf" '+%Y-%m-%d %H:%M' 2>/dev/null))"
  elif [ "$ARCH" = aarch64 ]; then facts="FEX build: DroidDeck's own not installed"; fi
  [ -n "${DD_FEX_TAG:-}" ] && [ "${DD_FEX_TAG}" != "$tag" ] && facts="$facts, DroidDeck asks for $DD_FEX_TAG"
  [ -f /usr/local/bin/droiddeck-session ] && facts="$facts; DroidDeck's Linux scripts dated $(date -r /usr/local/bin/droiddeck-session '+%Y-%m-%d %H:%M' 2>/dev/null)"
  [ -n "${DD_DEVICE_NAME:-}" ] && facts="$facts; device $DD_DEVICE_NAME${DD_SOC_NAME:+ ($DD_SOC_NAME)}"
  [ -n "${DD_REFRESH:-}" ] && facts="$facts; screen ${DD_WIDTH:-?}x${DD_HEIGHT:-?} at $DD_REFRESH Hz"
  [ -n "$facts" ] && echo "== start-up check: ${facts#; }"
  if [ -n "${EPOCHREALTIME:-}" ]; then
    t0=${t0/[.,]/}; q=${EPOCHREALTIME/[.,]/}; echo "== start-up check took $(( (q - t0) / 1000 )) ms"
  else echo "== start-up check took $((SECONDS - t0)) s"; fi
  return 0
}
rm -f /tmp/ap-startcheck-[0-9]*
if grep -qs '^START_CHECK=0' "$HERE/settings.conf"; then
  echo "== start-up check: off (START_CHECK=0 in settings.conf)" > "$AP_STARTCHECK"
else
  start_check > "$AP_STARTCHECK" 2>/dev/null
fi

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
# Removes what a layer put in $RT, given the lists (.roots) that name it. A folder that another layer's list names
# as well stays: when a release moves a folder from one layer to another, the new layer may be unpacked before the
# old one is cleared away.
drop_roots() {  # drop_roots <layer name> <roots file>...
  local own=$1 r f; shift
  for r in $(cat "$@" 2>/dev/null | sort -u); do
    for f in "$L"/*.roots; do
      [ -f "$f" ] && [ "$f" != "$L/$own.roots" ] && grep -qxF "$r" "$f" && continue 2
    done
    rm -rf "${RT:?}/$r"
  done
}
unpack_layer() {  # unpack_layer <name> <id> <archive>
  local name=$1 id=$2 file=$3 new=$RT/.new r t0=$SECONDS
  rm -f "$L/$name"; rm -rf "$new"; mkdir -p "$new" || return 1
  # The id is the start of the archive's sha256 (build/layers.py), so a copy that was cut short or damaged on
  # the way (an unzip app, a card) is caught here, before anything is replaced. Without sha256sum: not checked.
  if command -v sha256sum >/dev/null 2>&1; then
    local sum; sum=$(sha256sum "$SRC/$file" 2>/dev/null | cut -c1-${#id})
    [ "$sum" = "$id" ] || { note "$file is damaged: its checksum starts ${sum:-(unreadable)}, not $id"; rm -rf "$new"; return 2; }
  fi
  untar "$SRC/$file" "$new" || { rm -rf "$new"; return 1; }
  # What this layer holds at the top of $RT; runtime/ is shared by several layers, so its subfolders count.
  ( cd "$new" && for e in $(ls -A); do
      if [ "$e" = runtime ]; then for r in $(ls -A runtime); do echo "runtime/$r"; done; else echo "$e"; fi
    done ) > "$new.roots"
  drop_roots "$name" "$L/$name.roots"
  for r in $(cat "$new.roots"); do rm -rf "${RT:?}/$r"; done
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
  NEED=; MISSING=; GONE_PARTS=; CLEAN=; WANTED=; NEED_BYTES=0
  while read -r name id file size kind _; do
    case "$name" in ""|\#*) continue ;; esac
    # An optional part (an emulator, a PC game: build/layers.py). Without its archive the folder is complete all
    # the same: launch.sh fetches it when a game needs it (fetch_part.py). A copy unpacked earlier goes when its
    # archive has gone: the player removed the part, or it belongs to the version before this one.
    if [ -n "$kind" ] && [ ! -f "$SRC/$file" ]; then
      GONE_PARTS="$GONE_PARTS $name"
      continue
    fi
    WANTED="$WANTED $name"
    [ "$(cat "$L/$name" 2>/dev/null)" = "$id" ] && continue
    NEED="$NEED $name:$id:$file"
    case "$size" in ""|*[!0-9]*) ;; *) NEED_BYTES=$((NEED_BYTES + size)) ;; esac
    [ -f "$SRC/$file" ] || MISSING="$MISSING $name"
  done < "$SRC/layers.txt"
  if [ -n "$MISSING" ]; then
    BASE=$(cat "$SRC/update-base.txt" 2>/dev/null)
    say "Droidipelago could not finish updating: part of the update is missing (${MISSING# }).${BASE:+ This small update only works on top of Droidipelago $BASE, and that is not the version that was here.} Download the full Droidipelago.zip from the releases page and unzip it over this Droidipelago folder (your ROMs, patch files and settings stay), then start this again."
    exit 3
  fi
  # Unpacked, a layer takes about 3 times its archive's size (the whole runtime: 200 MB of archives, 560 MB
  # unpacked), and the new copy goes in before the old one is removed. Too little space stops here, with a
  # clear message, rather than halfway through unpacking.
  NEED_MB=$(( (NEED_BYTES * 3) / 1048576 + 50 ))
  if [ -n "$NEED" ] && [ -n "$SC_FREE_KB" ] && [ $((SC_FREE_KB / 1024)) -lt "$NEED_MB" ]; then
    say "This handheld does not have enough free storage space for Droidipelago to unpack its programs: about $NEED_MB MB is needed on internal storage, and $((SC_FREE_KB / 1024)) MB is free. Free some space (delete files or apps you no longer need), then start this again."
    exit 3
  fi
  for n in $NEED; do
    IFS=: read -r name id file <<< "$n"
    unpack_layer "$name" "$id" "$file"; rc=$?
    # An optional part whose archive is damaged stops nothing: it is fetched again when a game needs it.
    if [ "$rc" = 2 ] && grep -qE "^$name [^ ]+ [^ ]+ [0-9]+ [a-z]+ " "$SRC/layers.txt"; then
      rm -f "$SRC/$file"; GONE_PARTS="$GONE_PARTS $name"; continue
    fi
    [ "$rc" = 2 ] && {
      say "Part of Droidipelago's download is damaged ($file in Droidipelago/runtime): it is not the file this version was built with. It was probably cut short while unzipping or copying. Unzip Droidipelago.zip again over this Droidipelago folder (your ROMs, patch files and settings stay), then start this again."
      exit 3
    }
    [ "$rc" = 0 ] || {
      rm -rf "$RT/.new" "$RT/.new.roots"
      say "Droidipelago could not unpack part of its runtime ($SRC/$file). The file may be incomplete, or the device may be out of storage space (about 600 MB is needed). Unzip Droidipelago.zip again over this Droidipelago folder, then start this again."
      exit 3
    }
  done
  for name in $GONE_PARTS; do
    [ -f "$L/$name.roots" ] || continue
    drop_roots "$name" "$L/$name.roots"; rm -f "$L/$name.roots" "$L/$name"
    note "removed the $name part: its archive is not in this folder"; CLEAN=1
  done
  # A layer a newer runtime no longer has is removed, and so are archives that layers.txt does not name:
  # those an update replaced, and the single archive of a runtime from before the layers.
  for f in "$L"/*.roots; do
    [ -f "$f" ] || continue
    name=$(basename "$f" .roots)
    case " $WANTED " in *" $name "*) continue ;; esac
    drop_roots "$name" "$f"; rm -f "$f" "$L/$name"
    note "removed the $name layer, which this version no longer has"
  done
  # (Only when something changed: an update the companion app has not finished leaves archives that layers.txt does
  # not name yet, and it carries on from them.)
  if [ -n "$NEED$CLEAN" ]; then
    for f in "$SRC"/*.tar.gz "$SRC"/*.tar.gz.part; do     # (.part: a download that stopped)
      [ -f "$f" ] || continue
      grep -q " $(basename "${f%.part}") " "$SRC/layers.txt" || { note "removed $(basename "$f"), which this version no longer uses"; rm -f "$f"; }
    done
    rm -f "$SRC/payload.id"
    note "runtime up to date${SRC:+ ($(cat "$SRC/release.txt" 2>/dev/null || echo "no release name"))}: $(grep -v '^#' "$SRC/layers.txt" | while read -r n i f _; do [ -f "$SRC/$f" ] && printf '%s ' "$n=$i"; done)"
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

# Where launch.sh finds the list of optional parts and puts one it fetches.
export AP_RUNTIME_SRC=$SRC
# "ap" in a terminal (DroidDeck's bottom-screen Terminal, for one) opens a console for the running game.
ln -sf "$RT/ap-console.sh" /usr/local/bin/ap 2>/dev/null

if [ "$ARCH" != aarch64 ]; then
  exec bash "$RT/launch.sh" "$HERE"          # x86 Linux PC: everything runs directly
fi

# ---- ARM handheld
FEXRUN=/usr/local/bin/droiddeck-fex
[ -x "$FEXRUN" ] || {
  say "DroidDeck's part for running PC programs (its x86 translation, FEX) is not installed yet, so Droidipelago cannot start. In DroidDeck, press Play and sign in to Steam once, wait until its downloads have finished, then exit back to DroidDeck and start this again. (droiddeck-fex was not found.)"
  exit 3
}

# SNES games talk to the emulator through SNI. Its x86 build crashes under translation, so the ARM build
# is started here, natively, and the launcher is told not to start its own.
# The game is known only in the launcher, which stops SNI if it is not needed.
SNES=1
if [ "$SNES" = 1 ]; then
  if [ -x "$RT/sni/sni-arm64" ]; then
    rm -f /tmp/ap-sni-[0-9]*.log                # (earlier sessions'; DroidDeck keeps its /tmp)
    export AP_SNI_LOG=/tmp/ap-sni-$$.log
    # SNI must not probe the emulator while it is still loading the game (that can crash RetroArch), so it
    # waits here until the launcher creates the "go" file, or two minutes at most. It finds RetroArch on its
    # command port and snes9x-nwa on its network-access port by itself. While the launcher downloads a part the
    # game needs, which can take longer than that, it keeps the "hold" file there and the two minutes do not run.
    export AP_SNI_GO=/tmp/ap-sni-go-$$; rm -f "$AP_SNI_GO" "$AP_SNI_GO.hold"
    # The Archipelago client starts the SNI it finds in archipelago/SNI when none answers yet. That is the
    # x86 build: under translation it works for a few minutes and then dies, and while it runs this one
    # refuses to start ("another instance is already running"). An empty folder in place of the link gives
    # it nothing to start, so it keeps waiting for this one. (No folder at all is worse: the client then
    # asks for one, cannot ask without a window, and stops trying to connect.)
    rm -f "$RT/archipelago/SNI"; mkdir -p "$RT/archipelago/SNI"
    PLAY_PID=$$                 # becomes the launcher's PID through exec below
    ( cd "$RT/sni" && unset DBUS_SESSION_BUS_ADDRESS
      n=0; until [ -f "$AP_SNI_GO" ] || [ "$n" -ge 120 ] || ! kill -0 "$PLAY_PID" 2>/dev/null; do
        nap 1; n=$((n + 1)); [ -f "$AP_SNI_GO.hold" ] && n=0
      done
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
    until [ -f "$AP_NATIVE_REQ/go" ]; do kill -0 "$HELPERS_PID" 2>/dev/null || exit 0; nap 1; done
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
    while [ -n "$(jobs -pr)" ] && kill -0 "$HELPERS_PID" 2>/dev/null; do nap 2; done
    kill $(jobs -pr) 2>/dev/null; wait; rm -rf "$AP_NATIVE_REQ" ) > "/tmp/ap-native-$$.log" 2>&1 &
  export AP_NATIVE_PID=$!
  echo "== native helpers waiting to start (pid $AP_NATIVE_PID)"
fi
# Windows games (Undertale from the player's Steam library, or one a recipe names) run under DroidDeck's Proton, which is started by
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
    until [ -f "$AP_PROTON_REQ/go" ]; do kill -0 "$PROTON_FOR" 2>/dev/null || exit 0; nap 1; done
    PREFIX=; EXE=; LOG=; ARGS=()
    while IFS='=' read -r k v; do
      case "$k" in PREFIX) PREFIX=$v ;; EXE) EXE=$v ;; LOG) LOG=$v ;; ARG) ARGS+=("$v") ;; esac
    done < "$AP_PROTON_REQ/go"
    case "$PREFIX" in ""|*[!0-9]*) echo "bad prefix '$PREFIX'"; echo 2 > "$AP_PROTON_REQ/rc"; exit 0 ;; esac
    [ -f "$EXE" ] || { echo "no program '$EXE'"; echo 2 > "$AP_PROTON_REQ/rc"; exit 0; }
    [ -n "$LOG" ] && [ -d "$(dirname "$LOG")" ] || LOG=/tmp/ap-proton-game-$$.log
    # In a session of its own, so that stopping it reaches Wine's processes too. The shell inside that session says
    # which process it is and how the game ended: setsid itself sometimes forks and returns at once (it did on DroidDeck
    # 0.8.0), and its exit then looked like the game's.
    rm -f "$AP_PROTON_REQ/game" "$AP_PROTON_REQ/ended"
    setsid /bin/bash -c 'r=$1; shift; echo "$$" > "$r/game.tmp"; mv "$r/game.tmp" "$r/game"
      "$@"; echo "$?" > "$r/ended.tmp"; mv "$r/ended.tmp" "$r/ended"' game "$AP_PROTON_REQ" \
      "$PROTONRUN" --prefix "$PREFIX" "$EXE" "${ARGS[@]}" > "$LOG" 2>&1 &
    n=0; until [ -f "$AP_PROTON_REQ/game" ] || [ "$n" -ge 15 ]; do nap 1; n=$((n + 1)); done
    GAME=$(cat "$AP_PROTON_REQ/game" 2>/dev/null)
    [ -n "$GAME" ] || { echo "the game's own session did not start"; echo 70 > "$AP_PROTON_REQ/rc"; exit 0; }
    echo "$GAME" > "$AP_PROTON_REQ/pid"
    while kill -0 "$GAME" 2>/dev/null; do
      if [ -f "$AP_PROTON_REQ/stop" ] || ! kill -0 "$PROTON_FOR" 2>/dev/null; then
        kill -TERM -- -"$GAME" 2>/dev/null; sleep 5; kill -KILL -- -"$GAME" 2>/dev/null; break
      fi
      nap 1
    done
    cat "$AP_PROTON_REQ/ended" > "$AP_PROTON_REQ/rc.tmp" 2>/dev/null || echo 143 > "$AP_PROTON_REQ/rc.tmp"; mv "$AP_PROTON_REQ/rc.tmp" "$AP_PROTON_REQ/rc"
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
# DroidDeck's FEX builds since FEX-2612 stop write-protecting a code page once it has taken 32 self-modifying-code
# faults, and check every instruction translated from it instead (the SMCHotPageFaults option). Mono's JIT
# rewrites its code pages all the time, so BizHawk's cores ran at 20-50 fps instead of 60 (Mega Man 2 on an
# Odin 2 Portal). 0 keeps FEX's earlier behaviour, the one every emulator here was tested with. A value already
# set is kept. See docs/DEVELOPMENT.md.
export FEX_SMCHOTPAGEFAULTS=${FEX_SMCHOTPAGEFAULTS:-0}
[ -n "$NAP_FD" ] && exec {NAP_FD}>&-   # the loops above keep their own copies
exec "$FEXRUN" run --mode on -- /bin/bash "$RT/launch.sh" "$HERE"
