# Reads settings.conf, <game>.conf and ap.conf as data: KEY=value lines, never run as shell. Sourced by launch.sh.
#
# A value may be quoted the way the companion app writes it ('a b', "a b", a\ b); the rules are those of
# Conf.unquote in the companion, so the app and the launcher agree on every value. Unquoted, a value ends at the
# first space: what follows is a comment, or a mistake that is noted in the log (without the value, which may
# be a password). An `export KEY=value` line also exports it. Nothing in a value is expanded or run: $, `, ;,
# & and ( are just characters.
#
# read_conf <file> [only KEY]: sets the variables; with a KEY, only that one. Lines it could not use are added
# to CONF_NOTES (one per line) for launch.sh to log once the log is open.

CONF_NOTES=
# Names a settings file must not change: the shell's own, and the launcher's idea of where things are.
CONF_REFUSED=" PATH HOME IFS SHELL SHELLOPTS BASHOPTS BASH_ENV ENV PS4 CDPATH GLOBIGNORE PKG APP SHARED NAME PATCH GAMEFILE FROM_SHARED PICKED START_BOX DATA LOGS PY "

# conf_unquote <text after the = sign>: prints the value; returns 1 if text was left over after it.
conf_unquote() {
  local v=$1 out= i=0 n=${#1} c j
  while [ "$i" -lt "$n" ]; do
    c=${v:i:1}
    if [ "$c" = "'" ]; then
      j=$((i + 1))
      while [ "$j" -lt "$n" ] && [ "${v:j:1}" != "'" ]; do j=$((j + 1)); done
      out+=${v:i+1:j-i-1}; i=$((j + 1))
    elif [ "$c" = '"' ]; then
      i=$((i + 1))
      while [ "$i" -lt "$n" ] && [ "${v:i:1}" != '"' ]; do
        # As in bash: inside "...", a backslash escapes only $ ` " and \ (it is kept before anything else).
        if [ "${v:i:1}" = '\' ] && [ $((i + 1)) -lt "$n" ]; then
          case ${v:i+1:1} in '$'|'`'|'"'|'\') i=$((i + 1)) ;; esac
        fi
        out+=${v:i:1}; i=$((i + 1))
      done
      i=$((i + 1))
    elif [ "$c" = '\' ] && [ $((i + 1)) -lt "$n" ]; then
      out+=${v:i+1:1}; i=$((i + 2))
    elif [[ $c == [[:space:]] ]]; then
      printf '%s' "$out"
      local rest=${v:i}; rest=${rest#"${rest%%[![:space:]]*}"}
      case $rest in ''|'#'*) return 0 ;; *) return 1 ;; esac
    else
      out+=$c; i=$((i + 1))
    fi
  done
  printf '%s' "$out"
}

read_conf() {
  local file=$1 only=${2:-} line no=0 key val exp where
  where=$(basename "$file")
  while IFS= read -r line || [ -n "$line" ]; do
    no=$((no + 1))
    line=${line%$'\r'}
    line=${line#"${line%%[![:space:]]*}"}
    case $line in ''|'#'*) continue ;; esac
    exp=0
    if [[ $line =~ ^export[[:space:]]+(.*)$ ]]; then exp=1; line=${BASH_REMATCH[1]}; fi
    if ! [[ $line =~ ^([A-Za-z_][A-Za-z0-9_]*)=(.*)$ ]]; then
      [ -z "$only" ] && CONF_NOTES+="$where line $no is not KEY=value, so it was skipped: ${line:0:60}"$'\n'
      continue
    fi
    key=${BASH_REMATCH[1]}
    [ -n "$only" ] && [ "$key" != "$only" ] && continue
    case $CONF_REFUSED in *" $key "*)
      CONF_NOTES+="$where line $no sets $key, which a settings file cannot change, so it was skipped"$'\n'
      continue ;;
    esac
    if ! val=$(conf_unquote "${BASH_REMATCH[2]}"); then
      CONF_NOTES+="$where line $no: $key has a space in its value, so only the part before the space was used."
      CONF_NOTES+=" If the space belongs in it, put the value in quotes: $key='like this'"$'\n'
    fi
    printf -v "$key" '%s' "$val"
    [ "$exp" = 1 ] && export "$key"
  done < "$file"
  return 0
}
