# Sourced by launch.sh (and tools/test-savesync.sh): keeps the player's copy of their saves,
# $SAVES/<game>/ (Droidipelago/saves), in step with the copy the emulators use inside DroidDeck. launch.sh
# explains when each part runs. Needs bash 4 (an associative array) and sets nothing until called; SAVES
# must be set first (empty: do nothing).
sum_of() { cksum < "$1" 2>/dev/null | tr ' ' '-'; }
copy_file() { cp "$1" "$2.part" 2>/dev/null && mv -f "$2.part" "$2" 2>/dev/null || { rm -f "$2.part" 2>/dev/null; return 1; }; }
skip_save() { case "$1" in *.bak|*.part|*.tmp|*.replaced) return 0 ;; esac; return 1; }
# The record, per player folder: one "<checksum> <file>" line per save, as it was when last copied.
rec_file() { echo "$1/savesync/$(echo "$SAVES" | cksum | cut -d' ' -f1)"; }
declare -A REC
rec_load() {
  REC=(); local s r f; f=$(rec_file "$1"); [ -f "$f" ] || return 0
  while read -r s r; do [ -n "$r" ] && REC[$r]=$s; done < "$f"; return 0
}
rec_save() {
  local f r; f=$(rec_file "$1"); mkdir -p "$(dirname "$f")"
  for r in "${!REC[@]}"; do echo "${REC[$r]} $r"; done > "$f.new" && mv -f "$f.new" "$f"
}
# Plain mkdir, one level at a time (see sync_logs).
saves_mkdir() { mkdir "$SAVES" 2>/dev/null; mkdir "$SAVES/$1" 2>/dev/null; [ -z "${2:-}" ] || mkdir "$SAVES/$1/$2" 2>/dev/null; [ -d "$SAVES/$1${2:+/$2}" ]; }
# Every folder an emulator keeps a game's saves in: "<folder>|<subfolder in the player's copy>".
save_dirs() {
  local d=$1 s
  echo "$d/retroarch/saves|"; echo "$d/retroarch/states|states"
  echo "$d/snes9x/saves|"; echo "$d/snes9x/states|states"
  for s in "$d"/bizhawk/*/; do [ -d "$s" ] && { echo "${s%/}/SaveRAM|"; echo "${s%/}/State|states"; }; done
  return 0
}
saves_out() {  # saves_out <data folder> <game name> [all]: copy what the emulator wrote out to the player's folder
  [ -n "$SAVES" ] || return 0
  local d=$1 n=$2 all=${3:-} stamp=$1/savesync/.stamp pair dir sub i b rel p si sp keep changed=0
  mkdir -p "$d/savesync"; touch "$stamp.next"
  [ -f "$stamp" ] || all=all
  rec_load "$d"
  while IFS= read -r pair; do
    dir=${pair%%|*}; sub=${pair#*|}
    [ -d "$dir" ] || continue
    while IFS= read -r i; do
      b=$(basename "$i"); skip_save "$b" && continue
      rel=${sub:+$sub/}$b; p=$SAVES/$n/$rel
      si=$(sum_of "$i"); [ -n "$si" ] || continue
      if [ -f "$p" ]; then
        sp=$(sum_of "$p")
        [ "$sp" = "$si" ] && { [ "${REC[$rel]:-}" = "$si" ] || { REC[$rel]=$si; changed=1; }; continue; }
        if [ -n "${REC[$rel]:-}" ] && [ "${REC[$rel]}" != "$sp" ]; then
          case " ${SAVES_WARNED:-} " in *" $n/$rel "*) ;; *)
            echo "== save: Droidipelago/saves/$n/$rel was changed while the game was open; it is left as it is and brought in at the next start"
            SAVES_WARNED="${SAVES_WARNED:-} $n/$rel" ;;
          esac
          continue
        fi
        if [ -z "${REC[$rel]:-}" ]; then
          keep=$p.bak; [ -e "$keep" ] && keep=$p.$(date +%Y%m%d-%H%M%S).bak
          cp "$p" "$keep" 2>/dev/null && echo "== save: kept the older Droidipelago/saves/$n/$rel as $(basename "$keep")"
        fi
      fi
      saves_mkdir "$n" "$sub" || { echo "!! save: could not create Droidipelago/saves/$n${sub:+/$sub}"; return 0; }
      copy_file "$i" "$p" && { REC[$rel]=$si; changed=1; }
    done < <(find "$dir" -maxdepth 1 -type f $([ -n "$all" ] || echo "-newer $stamp") 2>/dev/null)
  done < <(save_dirs "$d")
  [ "$changed" = 1 ] && rec_save "$d"
  mv -f "$stamp.next" "$stamp"
  return 0
}
saves_in() {  # saves_in <data folder> <game name> <battery save folder> <save state folder>: bring in the player's saves
  [ -n "$SAVES" ] && saves_mkdir "$2" || return 0
  local d=$1 n=$2 pair dir sub f b rel i s a src changed=0 got="|"
  rec_load "$d"
  for pair in "$3|" "$4|states"; do
    dir=${pair%%|*}; sub=${pair#*|}
    [ -n "$dir" ] || continue
    for f in "$SAVES/$n${sub:+/$sub}"/*; do
      [ -f "$f" ] || continue
      b=$(basename "$f"); skip_save "$b" && continue
      rel=${sub:+$sub/}$b; i=$dir/$b; s=$(sum_of "$f")
      if [ -f "$i" ]; then
        [ "$(sum_of "$i")" = "$s" ] && { [ "${REC[$rel]:-}" = "$s" ] || { REC[$rel]=$s; changed=1; }; continue; }
        if [ -n "${REC[$rel]:-}" ]; then [ "${REC[$rel]}" != "$s" ] || continue
        else [ "$f" -nt "$i" ] || continue; fi
        # (Not .bak: BizHawk keeps its own <save>.bak and would overwrite it.)
        cp -f "$i" "$i.replaced"
      fi
      mkdir -p "$dir"
      if copy_file "$f" "$i"; then REC[$rel]=$s; changed=1; got="$got$b|"; echo "== save: brought in Droidipelago/saves/$n/$rel"
      else echo "!! save: could not bring in Droidipelago/saves/$n/$rel"; fi
    done
  done
  # BizHawk also writes <name>.AutoSaveRAM.SaveRAM every few seconds. When that file is newer than
  # <name>.SaveRAM at start, BizHawk stops and asks which one to load, a question no one can answer on a
  # handheld. So after either is brought in, both hold the brought-in save (when both were brought in, the
  # newer of the two) with the same date, and BizHawk starts from it without asking. The replaced one is kept
  # as .replaced; the next copy out updates the player's copy of the other.
  [ -n "$3" ] && for f in "$3"/*.SaveRAM; do
    b=$(basename "$f"); case "$b" in *.AutoSaveRAM.SaveRAM) continue ;; esac
    a=${b%.SaveRAM}.AutoSaveRAM.SaveRAM; src=
    case "$got" in *"|$b|"*) src=$b ;; esac
    case "$got" in *"|$a|"*)
      if [ -z "$src" ] || [ "$SAVES/$n/$a" -nt "$SAVES/$n/$b" ]; then src=$a; fi ;;
    esac
    [ -n "$src" ] && [ -f "$3/$a" ] || continue
    if [ "$src" = "$a" ]; then
      cmp -s "$3/$a" "$f" || { cp -f "$f" "$f.replaced"; copy_file "$3/$a" "$f"; }
    else
      cmp -s "$f" "$3/$a" || { cp -f "$3/$a" "$3/$a.replaced"; copy_file "$f" "$3/$a"; }
    fi
    touch -r "$f" "$3/$a"
  done
  [ "$changed" = 1 ] && rec_save "$d"
  return 0
}
