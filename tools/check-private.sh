#!/bin/bash
# Searches for personal details that must not be published (AGENTS.md: no machine paths, user names, device
# addresses, room ids, real ports or players' names).
#
# usage: check-private.sh --tracked              the files git tracks (run in a checkout)
#        check-private.sh <folder> [folder ...]   built output, e.g. the payload tree and the zip folder
#
# Three kinds of check:
# - generic patterns, kept here: a home folder with a user name in it, an IPv4 address with a port, an
#   archipelago.gg port other than the placeholders. Text files only, and in built output only Droidipelago's
#   own files: upstream projects' files carry their authors' example paths and their own build machines'.
# - build paths, in built output: the build and chroot folders (.../apbuild/, .../apchroot/) anywhere,
#   binaries included. These would mean this machine's paths went into the download.
# - private strings, never committed: one per line, from tools/private-patterns.txt (git-ignored) and/or the
#   PRIVATE_PATTERNS environment variable (a repository secret in CI): your user name, room ids, device
#   address, players' names. Searched everywhere, binaries included, ignoring case. A match is reported by file
#   and pattern number only, so the pattern itself never reaches a log. A line starting with ! is a path
#   fragment to skip for these strings, for upstream files that happen to contain one ("!bizhawk/gamedb/").
# Exit code 1 when anything is found.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT

# Placeholders the docs use on purpose.
ALLOW='/home/(yourname|YourName|runner|user|you)/|/Users/(yourname|YourName|you)/|\b127\.0\.0\.1:|\b0\.0\.0\.0:|\b192\.168\.0\.10:12345\b|archipelago\.gg:(1|12345)$'
GENERIC='(/home|/Users)/[A-Za-z0-9._-]+/|[A-Za-z]:\\Users\\[A-Za-z0-9._ -]+\\|/mnt/[a-z]/Users/[A-Za-z0-9._ -]+/|\b([0-9]{1,3}\.){3}[0-9]{1,3}:[0-9]{2,5}\b|archipelago\.gg:[0-9]+'
# Upstream software inside the built output (relative to the payload tree or the zip folder).
UPSTREAM='/(runtime/python|runtime/mono|runtime/lib|archipelago|bizhawk|retroarch|sni|poptracker|licenses)/'
BUILDPATHS='/apbuild/|/apchroot/'

{ [ -f "$HERE/private-patterns.txt" ] && cat "$HERE/private-patterns.txt"; printf '%s\n' "${PRIVATE_PATTERNS:-}"; } |
  tr -d '\r' | grep -v '^\s*#' | grep -v '^\s*$' > "$W/lines" || true
grep -v '^!' "$W/lines" > "$W/private"; sed -n 's/^!//p' "$W/lines" > "$W/skip"
NPRIV=$(wc -l < "$W/private")

if [ "${1:-}" = --tracked ]; then
  cd "$(git -C "$HERE" rev-parse --show-toplevel)" || exit 2
  git ls-files | while IFS= read -r f; do [ -f "$f" ] && printf '%s\n' "$f"; done > "$W/files"
  cp "$W/files" "$W/own"
  WHAT="tracked files"
else
  [ $# -gt 0 ] || { echo "usage: check-private.sh --tracked | <folder> ..."; exit 2; }
  find "$@" -type f > "$W/files"
  grep -vE "$UPSTREAM" "$W/files" > "$W/own"
  WHAT="$*"
fi
echo "check-private: $(wc -l < "$W/files") files in $WHAT ($(wc -l < "$W/own") of them Droidipelago's own); $NPRIV private pattern(s)"
[ "$NPRIV" -gt 0 ] || echo "check-private: no private patterns given (tools/private-patterns.txt or PRIVATE_PATTERNS): generic checks only"

FOUND=0
# Generic patterns, own text files only (-I skips binaries).
tr '\n' '\0' < "$W/own" | xargs -0 grep -IHnoE "$GENERIC" 2>/dev/null | grep -vE "$ALLOW" | grep -v '^tools/check-private.sh:' > "$W/generic"
if [ -s "$W/generic" ]; then
  echo "check-private: machine paths or addresses found:"; sed 's/^/  /' "$W/generic" | head -50
  FOUND=1
fi
# Build folders, all built files.
if [ "${1:-}" != --tracked ]; then
  tr '\n' '\0' < "$W/files" | xargs -0 grep -alE "$BUILDPATHS" 2>/dev/null > "$W/buildpaths"
  if [ -s "$W/buildpaths" ]; then
    echo "check-private: build folder paths found in:"; sed 's/^/  /' "$W/buildpaths" | head -50
    FOUND=1
  fi
fi
# Private patterns, all files: first which files hold any of them, then which pattern.
if [ "$NPRIV" -gt 0 ]; then
  tr '\n' '\0' < "$W/files" | xargs -0 grep -aliF -f "$W/private" 2>/dev/null | { if [ -s "$W/skip" ]; then grep -vF -f "$W/skip"; else cat; fi; } > "$W/hitfiles"
  n=0
  [ -s "$W/hitfiles" ] && while IFS= read -r pat; do
    n=$((n + 1))
    hits=$(tr '\n' '\0' < "$W/hitfiles" | xargs -0 grep -aliF -- "$pat" 2>/dev/null | head -20)
    if [ -n "$hits" ]; then echo "check-private: private pattern #$n found in:"; echo "$hits" | sed 's/^/  /'; FOUND=1; fi
  done < "$W/private"
fi
echo "check-private: $([ $FOUND = 0 ] && echo ok || echo FAILED)"
exit $FOUND
