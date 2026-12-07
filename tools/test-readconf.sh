#!/bin/bash
# The launcher's settings reader (build/files/readconf.sh) on made-up settings files: quoting as the companion app
# writes it (Conf.quote), as people write it by hand, and lines that must never run as commands.
# usage: test-readconf.sh <readconf.sh>     exit code: number of failed checks
set -u
. "${1:?readconf.sh}"
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
FAIL=0; PASS=0
is() {  # is <description> <expected> <actual>
  if [ "$2" = "$3" ]; then PASS=$((PASS + 1)); else FAIL=$((FAIL + 1)); echo "FAIL $1: expected [$2], got [$3]"; fi
}

# What Conf.quote writes for each value (plain values as they are, the rest in single quotes) reads back the same.
i=0
while IFS= read -r -d '' v && IFS= read -r -d '' q; do
  i=$((i + 1)); printf 'PASSWORD=%s\n' "$q" > "$W/c"; PASSWORD=; read_conf "$W/c"
  is "companion quoting $i" "$v" "$PASSWORD"
done < <(printf '%s\0' plain plain 'a b' "'a b'" "it's" "'it'\\''s'" 'pa$$word' "'pa\$\$word'" 'back\slash' "'back\\slash'" \
  'x;y&z' "'x;y&z'" '`cmd`' "'\`cmd\`'" '"q"' "'\"q\"'" 'trail ' "'trail '" '#hash' "'#hash'")

is "double quotes keep a backslash before a letter" 'a\b' "$(conf_unquote '"a\b"')"
is "double quotes: \\\" and \\\$ are escapes" 'a"b$' "$(conf_unquote '"a\"b\$"')"
is "a backslash outside quotes" 'ab' "$(conf_unquote 'a\b')"
is "a trailing comment" 'x' "$(conf_unquote 'x # comment')"
conf_unquote 'x # comment' > /dev/null; is "a comment is not left over" 0 $?
conf_unquote 'my pass' > /dev/null; is "text after a space is left over" 1 $?
is "unquoted: up to the space" 'my' "$(conf_unquote 'my pass')"
is "an empty value" '' "$(conf_unquote '')"

# A whole file: CR line ends, comments, export, the last line wins, and nothing is run.
rm -f "$W/ran"
printf '%s\r\n' '# my settings' 'SERVER=a:1' '  SERVER="b:2"' 'export NOTIFY_ITEMS=0' \
  "PASSWORD=\$(touch $W/ran)\`touch $W/ran\`;touch $W/ran" 'SLOT=my name' 'this is not a setting' \
  'PATH=/nowhere' 'ROOM=r # the room' > "$W/settings.conf"
printf 'TRACKER=0' >> "$W/settings.conf"      # no newline at the end
SERVER=; NOTIFY_ITEMS=; PASSWORD=; SLOT=; ROOM=; TRACKER=; CONF_NOTES=; P0=$PATH
read_conf "$W/settings.conf"
is "the last line wins" 'b:2' "$SERVER"
is "export line" '0' "$NOTIFY_ITEMS"
is "export line is exported" '0' "$(bash -c 'printf %s "$NOTIFY_ITEMS"')"
is "nothing was run" no "$([ -e "$W/ran" ] && echo yes || echo no)"
is "a command is kept as text" "\$(touch" "$PASSWORD"
is "a space in an unquoted value" 'my' "$SLOT"
is "PATH cannot be changed" "$P0" "$PATH"
is "a trailing comment" 'r' "$ROOM"
is "last line without a newline" '0' "$TRACKER"
is "notes" 4 "$(printf '%s' "$CONF_NOTES" | grep -c .)"
printf '%s' "$CONF_NOTES" | grep -q 'line 5: PASSWORD has a space' && is "password note" 1 1 || is "password note" found missing
printf '%s' "$CONF_NOTES" | grep -q 'touch' && is "the note does not show the value" hidden shown || is "the note does not show the value" 1 1
printf '%s' "$CONF_NOTES" | grep -q 'line 7 is not KEY=value' && is "bad line note" 1 1 || is "bad line note" found missing

# Only one key (as launch.sh reads GAME= before anything else): the others stay as they were, and no notes.
SERVER=keep; GAME=; CONF_NOTES=; printf 'SERVER=x\nGAME=\x27P1 Player.apsm\x27\nnonsense\n' > "$W/g.conf"
read_conf "$W/g.conf" GAME
is "only GAME" 'P1 Player.apsm' "$GAME"
is "SERVER untouched" keep "$SERVER"
is "no notes when reading one key" '' "$CONF_NOTES"

echo "readconf: $PASS passed, $FAIL failed"
exit "$FAIL"
