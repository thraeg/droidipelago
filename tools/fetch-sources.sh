#!/bin/bash
# Downloads the source archives build/sources.lock lists (the GPL and LGPL programs Droidipelago ships but does
# not build: RetroArch, the GPL cores with everything their builds fetch, pyevermizer) into one folder, and
# checks each against its sha256. The release workflow puts them in Droidipelago-sources-<tag>.tar with the
# source of the programs Droidipelago builds itself.
#
# usage: bash tools/fetch-sources.sh <folder>           exit code 1 if any archive is missing or differs
#        bash tools/fetch-sources.sh <folder> --print   also print each line with the sha256 it got (for a new
#                                                       line written with "-" as its checksum)
set -uo pipefail
H=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
OUT=${1:?folder}; PRINT=${2:-}
mkdir -p "$OUT"
BAD=0; N=0
while read -r name url sha; do
  case $name in ''|'#'*) continue ;; esac
  N=$((N + 1))
  file=$OUT/$name.tar.gz
  if [ ! -s "$file" ]; then
    curl -fsSL --retry 3 -A "Droidipelago" -o "$file.part" "$url" && mv "$file.part" "$file" \
      || { echo "FAIL $name: could not download $url"; rm -f "$file.part"; BAD=$((BAD + 1)); continue; }
  fi
  got=$(sha256sum "$file" | cut -d' ' -f1)
  [ -n "$PRINT" ] && printf '%s %s %s\n' "$name" "$url" "$got"
  if [ "$got" != "$sha" ]; then
    echo "FAIL $name: sha256 $got, sources.lock says $sha"; BAD=$((BAD + 1))
    [ "$sha" = "-" ] || rm -f "$file"
  fi
done < "$H/build/sources.lock"
echo "sources: $((N - BAD)) of $N archives in $OUT"
[ "$BAD" = 0 ]
