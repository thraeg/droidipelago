#!/bin/bash
# Signs a published release with the project's release key, on the maintainer's own computer: the key never goes
# to GitHub, so a release changed there (or by a workflow someone else pushed) is not signed by it. The companion
# app carries the key's public half (Updates.RELEASE_KEY) and, once that is set, installs into the player's folder
# only the files of a release whose list is signed (companion/.../Signed.java).
#
# usage: bash tools/sign-release.sh <tag> <private key .pem>     sign the release and upload the signatures
#        bash tools/sign-release.sh --new-key <private key .pem>  make the key (once), print the public half
#
# What it does for a release: downloads Droidipelago.zip, Droidipelago-files.txt and SHA256SUMS from it, checks that
# the list matches the zip and that SHA256SUMS matches the zip, signs both (openssl, ECDSA P-256, SHA-256), and
# uploads Droidipelago-files.txt.sig and SHA256SUMS.sig to the release. Needs gh (signed in), openssl and python3.
#
# Keep the private key off GitHub and out of this repository, with a backup somewhere safe: with it lost, the app
# would need a new version carrying a new key before it could update the folder again.
set -euo pipefail
H=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
PY=$(command -v python3 || command -v python)

if [ "${1:-}" = --new-key ]; then
  KEY=${2:?private key file to make}
  [ -e "$KEY" ] && { echo "sign-release: $KEY exists already; not replacing it"; exit 1; }
  case "$(cd "$(dirname "$KEY")" && pwd)/" in "$H"/*) echo "sign-release: keep the key outside the repository"; exit 1 ;; esac
  (umask 077; openssl ecparam -name prime256v1 -genkey -noout -out "$KEY")
  echo "sign-release: made $KEY (keep it safe, with a backup; never commit it)."
  echo "The public half, for RELEASE_KEY in companion/src/org/droidipelago/companion/Updates.java:"
  openssl ec -in "$KEY" -pubout -outform DER 2>/dev/null | base64 | tr -d '\n'; echo
  exit 0
fi

TAG=${1:?tag}; KEY=${2:?private key .pem}
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
gh release download "$TAG" --dir "$W" --pattern Droidipelago.zip --pattern Droidipelago-files.txt --pattern SHA256SUMS
"$PY" "$H/tools/release-files.py" --check "$W/Droidipelago.zip" "$W/Droidipelago-files.txt"
grep -q " Droidipelago.zip$" "$W/SHA256SUMS" || { echo "sign-release: SHA256SUMS does not list Droidipelago.zip"; exit 1; }
(cd "$W" && grep " Droidipelago.zip$" SHA256SUMS | sha256sum -c -)
grep -q "^# tag $TAG\$" "$W/Droidipelago-files.txt" || { echo "sign-release: the list is for another tag"; exit 1; }
for f in Droidipelago-files.txt SHA256SUMS; do
  openssl dgst -sha256 -sign "$KEY" -out "$W/$f.sig" "$W/$f"
  openssl ec -in "$KEY" -pubout 2>/dev/null > "$W/pub.pem"
  openssl dgst -sha256 -verify "$W/pub.pem" -signature "$W/$f.sig" "$W/$f"
done
gh release upload "$TAG" "$W/Droidipelago-files.txt.sig" "$W/SHA256SUMS.sig"
echo "sign-release: $TAG signed (Droidipelago-files.txt.sig, SHA256SUMS.sig)"
