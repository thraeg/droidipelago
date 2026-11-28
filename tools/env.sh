# Sourced by the build and tool scripts. Sets where things are on this machine; anything personal (build
# folder, device address, the test room and its patch files) comes from tools/local.env, which is not in
# git. Copy tools/local.env.example to tools/local.env and fill it in.
_ENVDIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
H=$(dirname "$_ENVDIR")                                   # the project folder
[ -f "$_ENVDIR/local.env" ] && . "$_ENVDIR/local.env"
# The build folder made by build/01-download.sh (as a normal user, in ~/apbuild). Most later scripts run as
# root, so the user's home is taken from sudo when it is not set in local.env.
if [ -z "${APBUILD:-}" ]; then
  if [ -n "${SUDO_USER:-}" ]; then APBUILD=/home/$SUDO_USER/apbuild; else APBUILD=$HOME/apbuild; fi
fi
BUILD_USER=${BUILD_USER:-$(stat -c %U "$APBUILD" 2>/dev/null || echo root)}   # who owns the build folder
export APBUILD BUILD_USER H
