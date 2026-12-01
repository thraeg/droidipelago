# Build and test environments for build/build.sh --docker. All three start from the same pinned Debian 11
# image: Debian 11 is the base of the Steam Linux Runtime that DroidDeck uses for x86 Linux programs.
#   build  the library donor (donor-setup.sh: Mono 6.8 and the libraries the download carries) plus the
#          tools the build scripts use. The build runs in here with DONOR= (this system is the donor).
#   clean  what a DroidDeck session offers a script and nothing more (clean-setup.sh); the tests run here.
#   xvfb   a virtual X display for the clean container to show its messages on, kept outside it so the
#          display server's libraries do not leak into the clean system.
ARG BASE=debian:bullseye-20260824@sha256:6f519a81440354a85eb592c5f32109ab80605f6b892455983a6f618bf87fabe9

# Debian 11's repositories from archive.debian.org. The image's own sources point at the live mirrors, whose
# bullseye-security index still names packages that are gone from its pool (404). Main alone is not enough
# either: the image already carries security updates that main's packages cannot be installed next to.
# The WSL chroots (debootstrap) use main only, so libraries copied from this image can be newer patch releases
# than in a chroot build.
FROM ${BASE} AS base
RUN rm -f /etc/apt/sources.list.d/* && printf '%s\n' \
      "deb http://archive.debian.org/debian bullseye main" \
      "deb http://archive.debian.org/debian bullseye-updates main" \
      "deb http://archive.debian.org/debian-security bullseye-security main" > /etc/apt/sources.list

FROM base AS build
COPY donor-setup.sh /tmp/donor-setup.sh
RUN bash /tmp/donor-setup.sh \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
      p7zip-full binutils file xz-utils python3 git unzip >/dev/null

FROM base AS clean
COPY clean-setup.sh /tmp/clean-setup.sh
RUN bash /tmp/clean-setup.sh

FROM base AS xvfb
RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends xvfb >/dev/null
CMD ["Xvfb", ":0", "-screen", "0", "1280x720x24", "-nolisten", "tcp"]
