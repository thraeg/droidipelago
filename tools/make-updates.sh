#!/bin/bash
# The small update downloads for a release: one Droidipelago-update-from-<earlier tag>.zip for each of the newest
# earlier releases that have a layers.txt (up to MAX_UPDATES, default 3), so a player one, two or three releases
# behind can still skip the full download. Each holds the layers that changed since that release
# (build/layers.py update) and is checked with tools/check-zip.py --update. An update is kept only when it is
# under three quarters of the full zip; once one is not, the older ones would not be either, and the rest are
# skipped. Releases from before the layers have no layers.txt and get none.
#
# usage: make-updates.sh <tag> <full Droidipelago.zip> <output folder>
# Prints one line per update kept, newest release first: "<update zip> <earlier tag>" (the list
# tools/release-notes.sh and the release job read). Needs gh, signed in to the repository (GH_TOKEN in CI).
set -euo pipefail
TAG=${1:?tag}; FULL=${2:?full zip}; OUT=${3:?output folder}; MAX=${MAX_UPDATES:-3}
H=$(cd "$(dirname "$0")/.." && pwd)
PY=$(command -v python3 || command -v python)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
LIMIT=$(( $(stat -c %s "$FULL") * 3 / 4 ))
TRIED=0
# Newest first. A failure here stops the release job rather than quietly publishing no updates.
TAGS=$(gh release list --limit 30 --json tagName,createdAt \
         --jq "[.[] | select(.tagName != \"$TAG\")] | sort_by(.createdAt) | reverse | .[].tagName")
for PREV in $TAGS; do
  [ "$TRIED" -lt "$MAX" ] || break
  rm -rf "$W/prev"; mkdir "$W/prev"
  gh release download "$PREV" --pattern layers.txt --dir "$W/prev" 2>/dev/null || continue   # from before the layers
  TRIED=$((TRIED + 1))
  U=$OUT/Droidipelago-update-from-$PREV.zip
  "$PY" "$H/build/layers.py" update "$FULL" "$W/prev/layers.txt" "$PREV" "$U" >&2
  "$PY" "$H/tools/check-zip.py" --update "$U" >&2
  if [ "$(stat -c %s "$U")" -gt "$LIMIT" ]; then
    echo "make-updates: the update from $PREV is not much smaller than the full zip; none from it or older" >&2
    rm -f "$U"; break
  fi
  echo "$U $PREV"
done
