#!/bin/bash
# "ap": a text console for the Archipelago client of the game that is running.
# Meant for DroidDeck's bottom-screen Terminal on dual-screen handhelds: it shows what the client prints
# (items sent and received, hints, chat) and sends what you type to it, for example
#     !hint Morph Ball      !status      !help      or plain chat text
# Leave with Ctrl+C. Closing it does not affect the game.
D=${XDG_DATA_HOME:-$HOME/.local/share}/archipelago-android
L=
for d in $(ls -dt "$D"/*/logs 2>/dev/null); do
  [ -p "$d/client.in" ] && { L=$d; break; }
done
[ -n "$L" ] || { echo "No Archipelago game is running right now. Start one, then run 'ap' again."; exit 1; }
echo "Archipelago console: $(basename "$(dirname "$L")")"
echo "Type !hint <item>, !status, !help, or a chat message, then Enter. Ctrl+C leaves."
echo "------------------------------------------------------------------"
clean() {
  sed -u -e 's/\x1b\[[0-9;]*m//g' |
    grep --line-buffered -v -e '^Traceback' -e '^  File ' -e '^    ' -e 'ModuleNotFoundError' -e 'UserWarning' \
         -e 'warnings.warn' -e '^ *\^*$' -e 'Could not load world' -e '_speedups' -e 'logging initialized' \
         -e '^During handling' -e '^The above exception'
}
# --pid makes the follower stop when this console does, however it ends.
tail --pid=$$ -n 12 -F "$L/client.log" 2>/dev/null | clean &
while IFS= read -r line; do
  [ -n "$line" ] && printf '%s\n' "$line" > "$L/client.in"
done
