#!/bin/bash
# Run as root. Builds a Debian 11 (bullseye) x86-64 chroot with Mono 6.12 and BizHawk's runtime libraries.
# Debian 11 is the base of Steam Linux Runtime "sniper", which DroidDeck uses for x86 Linux programs,
# so libraries harvested from here match the oldest C library the bundle will meet.
set -euo pipefail
C=/opt/apchroot/bullseye
command -v debootstrap >/dev/null || { apt-get update -qq; apt-get install -y -qq debootstrap; }
if [ ! -x "$C/bin/bash" ]; then
  mkdir -p "$C"
  debootstrap --variant=minbase bullseye "$C" http://deb.debian.org/debian
fi
cat > "$C/root/setup.sh" <<'EOF'
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends ca-certificates gnupg curl dirmngr
if [ ! -f /etc/apt/sources.list.d/mono.list ]; then
  if curl -fsSL https://download.mono-project.com/repo/xamarin.gpg -o /usr/share/keyrings/mono.gpg; then
    echo "deb [signed-by=/usr/share/keyrings/mono.gpg] https://download.mono-project.com/repo/debian stable-buster main" > /etc/apt/sources.list.d/mono.list
  fi
  apt-get update -qq || rm -f /etc/apt/sources.list.d/mono.list
fi
apt-get install -y -qq --no-install-recommends mono-complete libgdiplus liblua5.4-0 lsb-release procps \
  libgl1 libegl1 libx11-6 libxrandr2 libxi6 libxcursor1 libxinerama1 libopenal1 libasound2 libpulse0 \
  fontconfig fonts-dejavu-core libgtk2.0-0 libjack-jackd2-0 busybox-static
mono --version | head -1
EOF
chroot "$C" /bin/bash /root/setup.sh 2>&1 | tail -6
