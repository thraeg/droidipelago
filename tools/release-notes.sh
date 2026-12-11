#!/bin/bash
# Writes the release notes for a tag to stdout: what the assets are, the runtime id and its layers, the commit,
# the unofficial-project disclaimer and the AI disclosure (AGENTS.md, Releasing). If docs/release-notes/<tag>.md
# exists, its text (what changed, what was tested and on what) goes in after the first line.
# usage: release-notes.sh <tag> <runtime id> <commit> [layers.txt] [updates list]
# The updates list is what tools/make-updates.sh prints: "<update zip> <the release it is from>" per line.
set -euo pipefail
TAG=${1:?tag}; ID=${2:?runtime id}; COMMIT=${3:?commit}; LAYERS=${4:-}; UPDATES=${5:-}
H=$(cd "$(dirname "$0")/.." && pwd)
size() { if [ "$1" -ge 1000000 ]; then echo "$(( ($1 + 500000) / 1000000 )) MB"; else echo "$(( ($1 + 500) / 1000 )) KB"; fi; }
echo "Droidipelago $TAG (runtime $ID), built from commit ${COMMIT:0:7} by the repository's build workflow (\`build/build.sh\`)."
echo
SNAP=$(sed -n 's/^ *"snapshot": *"\([^"]*\)".*/\1/p' "$H/community/snapshot.json" 2>/dev/null)
if [ -n "$SNAP" ]; then
  echo "Community snapshot $SNAP: the PopTracker packs it knows and the Steam games' mods, pinned by checksum (community/CHANGES.md says what each snapshot changed)."
  echo
fi
if [ -f "$H/docs/release-notes/$TAG.md" ]; then cat "$H/docs/release-notes/$TAG.md"; echo
else echo "What has been tested, on PC and on handhelds, is recorded in docs/DEVELOPMENT.md."; echo; fi
cat <<'EOF'
Unofficial fan project. Not affiliated with, or endorsed by, the Archipelago project or DroidDeck.

Most of its code and documentation was written by an AI coding assistant, under the direction of a human who decided what to build and tested it on real handhelds.

- **Droidipelago.zip**: the download for players. Unzip it on the handheld (anywhere: internal storage, Download or an SD card) and follow README.txt inside. LICENSES.txt lists every part it passes on.
EOF
if [ -n "$UPDATES" ] && [ -s "$UPDATES" ]; then
  while read -r UPDATE PREV; do
    [ -n "$UPDATE" ] || continue
    MB=$(size "$(stat -c %s "$UPDATE")")
    echo "- **$(basename "$UPDATE")** ($MB): only for players who already have Droidipelago $PREV. Unzip it over your Droidipelago folder, letting it replace files. It holds only the parts that changed since $PREV; on any other version, use the update for that version or Droidipelago.zip."
  done < "$UPDATES"
fi
if [ -n "$LAYERS" ]; then
  echo "- **layers.txt**: the parts (layers) of this release's runtime and their ids. A handheld unpacks again only the layers whose id changed."
fi
cat <<'EOF'
- **pinned-retroarch-cores.tar.gz**: the exact RetroArch core builds pinned in build/cores.lock, kept here because the libretro buildbot does not keep old builds.
- **Droidipelago-sources-(version).tar**: the source of the GPL and LGPL programs in this release, as their licences ask: the ones it builds (PopTracker, snes9x-nwa, Meritous, APDOOM, V6AP, the Aquaria randomizer and their libraries) and, in `upstream/`, RetroArch, the GPL RetroArch cores at the commits they were built from, and pyevermizer. Players don't need it.
- **SHA256SUMS**: the sha256 checksum of every file above, to check a download against.
- **Droidipelago-files.txt**: every file inside Droidipelago.zip with its sha256. Once the maintainer has signed the release on their own computer, **Droidipelago-files.txt.sig** and **SHA256SUMS.sig** appear too: the companion app checks them with the key it carries before it puts any file in your folder.
EOF
if [ -n "$LAYERS" ]; then
  echo
  echo "Runtime layers:"
  echo
  grep -v '^#' "$LAYERS" | while read -r name lid file size; do
    [ -n "$name" ] || continue
    echo "- $name \`$lid\` ($(size "$size"))"
  done
fi
cat <<'EOF'

Droidipelago's own scripts are MIT licensed. The download as a whole is free and must stay free: some parts it passes on may only be shared non-commercially.
EOF
