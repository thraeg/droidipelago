#!/bin/bash
# Writes the release notes for a tag to stdout: what the two assets are, the payload id and the commit, the
# unofficial-project disclaimer and the AI disclosure (AGENTS.md, Releasing). If docs/release-notes/<tag>.md
# exists, its text (what changed, what was tested and on what) goes in after the first line.
# usage: release-notes.sh <tag> <payload id> <commit>
set -euo pipefail
TAG=${1:?tag}; ID=${2:?payload id}; COMMIT=${3:?commit}
H=$(cd "$(dirname "$0")/.." && pwd)
echo "Droidipelago $TAG (payload $ID), built from commit ${COMMIT:0:7} by the repository's build workflow (\`build/build.sh\`)."
echo
if [ -f "$H/docs/release-notes/$TAG.md" ]; then cat "$H/docs/release-notes/$TAG.md"; echo
else echo "What has been tested, on PC and on handhelds, is recorded in docs/DEVELOPMENT.md."; echo; fi
cat <<'EOF'
Unofficial fan project. Not affiliated with, or endorsed by, the Archipelago project or DroidDeck.

Most of its code and documentation was written by an AI coding assistant, under the direction of a human who decided what to build and tested it on real handhelds.

- **Droidipelago.zip**: the download for players. Unzip it on the handheld (anywhere: internal storage, Download or an SD card) and follow README.txt inside. LICENSES.txt lists every part it passes on.
- **pinned-retroarch-cores.tar.gz**: the exact RetroArch core builds pinned in build/cores.lock, kept here because the libretro buildbot does not keep old builds.

Droidipelago's own scripts are MIT licensed. The download as a whole is free and must stay free: some parts it passes on may only be shared non-commercially.
EOF
