# Sourced by the build and tool scripts. Sets where things are on this machine; anything personal (build
# folder, device address, the test room and its patch files) comes from tools/local.env, which is not in
# git. Copy tools/local.env.example to tools/local.env and fill it in.
_ENVDIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
H=$(dirname "$_ENVDIR")                                   # the project folder
_ENV_APBUILD=${APBUILD:-}                                 # a value from the environment wins over local.env
# local.env may run commands that fail (looking for a ROM on a drive that is not mounted), so it is read
# without the caller's strict mode, which is put back afterwards.
if [ -f "$_ENVDIR/local.env" ]; then
  _ENVOPTS=$-; _ENVPF=$(shopt -po pipefail); set +euo pipefail    # ($(set +o) would lose -e: a subshell)
  . "$_ENVDIR/local.env"
  case $_ENVOPTS in *e*) set -e ;; esac; case $_ENVOPTS in *u*) set -u ;; esac; eval "$_ENVPF"
  unset _ENVOPTS _ENVPF
fi
[ -n "$_ENV_APBUILD" ] && APBUILD=$_ENV_APBUILD
# The build folder (downloads, staging, payload). Most scripts run as root, so the user's home is taken from
# sudo when it is not set in local.env or the environment.
if [ -z "${APBUILD:-}" ]; then
  if [ -n "${SUDO_USER:-}" ]; then APBUILD=/home/$SUDO_USER/apbuild; else APBUILD=$HOME/apbuild; fi
fi
BUILD_USER=${BUILD_USER:-$(stat -c %U "$APBUILD" 2>/dev/null || echo root)}   # who owns the build folder
# An owner with no name on this system (a CI cache restored with the runner's uid inside a container) shows as
# UNKNOWN; chown takes the number instead. The group is taken from the folder too, as a number, since
# "user:" (the user's login group) needs a named user.
[ "$BUILD_USER" = UNKNOWN ] && BUILD_USER=$(stat -c %u "$APBUILD")
BUILD_GROUP=${BUILD_GROUP:-$(stat -c %g "$APBUILD" 2>/dev/null || echo 0)}
# Where the Debian 11 chroots live (WSL / Linux path: build/04-chroot.sh makes them).
APCHROOT=${APCHROOT:-/opt/apchroot}
# The Debian 11 system the bundled libraries and Mono are copied from. Set to an empty string when the build
# itself runs inside a Debian 11 system that has those packages (the container from build/Dockerfile).
DONOR=${DONOR-$APCHROOT/bullseye}
export APBUILD BUILD_USER BUILD_GROUP H APCHROOT DONOR
