#!/bin/sh
# "Droidipelago Companion" icon on DroidDeck's KDE desktop (put there by Play.sh): opens the running game's
# companion page (ap_panel.py) in Firefox. The page's address is in that game's logs/panel.url while the
# game runs (usually http://127.0.0.1:38290/; another port if that one was taken).
D=${XDG_DATA_HOME:-$HOME/.local/share}/archipelago-android
URL=
for f in $(ls -t "$D"/*/logs/panel.url 2>/dev/null); do
  URL=$(head -1 "$f") && [ -n "$URL" ] && break
done
exec firefox --new-window "${URL:-http://127.0.0.1:38290/}"
