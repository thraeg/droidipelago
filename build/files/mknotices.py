"""Writes LICENSES.txt, the third-party notice shipped at the top of the Droidipelago folder.

usage: mknotices.py <out file> <cores.lock> <debian packages file> KEY=VALUE...
  KEY=VALUE: BIZHAWK, AP, RA, SNI, PYTHON versions; SNES9X, SOECLIENT and MERITOUS are "<tag> <commit>"; APDOOM, V6AP, AQUARIA are commits.
  debian packages file: lines "package version source-package source-version" (or the older "package version")
  for everything copied out of the Debian build root.
"""
import sys

out, lock, debs = sys.argv[1:4]
v = dict(a.split("=", 1) for a in sys.argv[4:])

cores = []
for line in open(lock, encoding="utf-8"):
    if line.strip() and not line.startswith("#"):
        z, sha, ver, lic, src = [p.strip() for p in line.split("|")]
        cores.append((z.replace("core-", "").replace(".zip", ""), ver, lic, src, sha))
deb = [l.split() for l in open(debs, encoding="utf-8") if l.strip()]

W = 98
t = []
add = t.append
add("Droidipelago: licences of the software in this folder")
add("=" * 53)
add("")
add("Droidipelago is an unofficial fan project. It is not affiliated with, or endorsed by, the")
add("Archipelago project, DroidDeck, or any of the projects listed below.")
add("")
add("This folder contains other people's software, passed on unchanged except where noted. Each part")
add("keeps its own licence. The full licence texts are in the \"licenses\" folder next to this file, and")
add("more are inside the runtime archives (runtime/*.tar.gz) next to the programs they belong to.")
add("")
add("THIS DOWNLOAD IS FREE AND MUST STAY FREE. Some parts (Genesis Plus GX, snes9x-nwa, V6AP, and several of")
add("the emulator cores inside BizHawk such as Snes9x) may only be passed on non-commercially. Do not sell this")
add("folder or include it in anything that is sold.")
add("")
add("No games, ROMs, BIOS files or community .apworld files are included.")
add("")
add("")
add("THE PARTS")
add("---------")
add("")


def part(name, ver, lic, src, note=""):
    add("  %s  %s" % (name, ver))
    add("      licence: %s" % lic)
    add("      source:  %s" % src)
    if note:
        for n in note.split("\n"):
            add("      " + n)
    add("")


part("Archipelago", v["AP"], "MIT; some games' files carry their own licence (kept in their folders)",
     "https://github.com/ArchipelagoMW/Archipelago/tree/%s" % v["AP"],
     "Changed: a few small patches so it runs unattended on a handheld (the changes are the\n"
     "build script build/files/patch_ap.py of the Droidipelago project).\n"
     "Its Python packages are listed in licenses/python-packages.txt (here without their debug\n"
     "symbols). Two of them carry copyleft licences: pyevermizer 0.50.1 (LGPL-3.0;\n"
     "https://github.com/black-sliver/pyevermizer, tag v0.50.1), the Secret of Evermore randomizer, and zilliandomizer (AGPL-3.0;\n"
     "https://github.com/beauxq/zilliandomizer at commit 96d9a20f8278cee64bb4db859fbd874e0f332d36),\n"
     "the Zillion randomizer. Both are unchanged; their licence texts are inside the payload with them.")
part("BizHawk", v["BIZHAWK"], "MIT for the BizHawk team's own work; each emulator core inside it has its own\n"
     "               licence (GPL, MPL, non-commercial and others). See licenses/BizHawk-LICENSE.txt,\n"
     "               in which the BizHawk team describes the mix themselves.",
     "https://github.com/TASEmulators/BizHawk/tree/%s" % v["BIZHAWK"],
     "The official Linux release, minus debug symbols and the emulator cores that cannot load on\n"
     "these handhelds (its \"waterbox\" cores and the PSP one). The rest is unchanged.")
part("RetroArch", v["RA"], "GPL-3.0 (licenses/RetroArch-COPYING.txt)",
     "https://github.com/libretro/RetroArch/tree/v%s" % v["RA"],
     "Unchanged official Linux build. The libraries packed with it have their notices in\n"
     "retroarch/usr/share/doc inside the payload.")
add("  RetroArch cores (unchanged builds from https://buildbot.libretro.com/nightly/linux/x86_64/latest/;")
add("  the source of each, at the commit it was built from, is in the release's source tar: see below)")
add("")
for name, ver, lic, src, sha in cores:
    add("    %s  %s" % (name, ver))
    add("        licence: %s (licenses/core-*.txt)" % lic)
    add("        source:  %s%s" % (src, "" if "no commit" in ver and "built from" not in ver else "  (the commit is the last part of the version)"))
    add("        sha256 of the downloaded zip: %s" % sha)
    add("")
part("SNI", v["SNI"], "MIT (sni/LICENSE inside the payload)", "https://github.com/alttpo/sni/tree/%s" % v["SNI"],
     "Unchanged official builds.")
s9x_tag, s9x_commit = v["SNES9X"].split()
part("snes9x-nwa (Snes9x with emulator network access)", s9x_tag,
     "Snes9x licence: free for non-commercial use only (licenses/Snes9x-LICENSE.txt). Parts\n"
     "               compiled into it under their own terms: JMA and the NTSC filter (LGPL), the xBRZ\n"
     "               filter (GPL-3.0, with permission for Snes9x), fmt and Dear ImGui (MIT); their texts\n"
     "               are licenses/Snes9x-*.txt.",
     "https://github.com/Skarsnik/snes9x-emunwa/tree/%s" % s9x_commit,
     "Built by Droidipelago from that commit (tag %s), unchanged, for x86-64 Linux, with its\n"
     "optional Vulkan, Wayland, XVideo, PortAudio, OSS and debugger parts switched off\n"
     "(build/04c-snes9x.sh). GTK 3 and the other libraries it needs are from Debian, listed below." % s9x_tag)
if v.get("SOECLIENT"):
    soe_tag, soe_commit = v["SOECLIENT"].split()
    part("ap-soeclient (Secret of Evermore's Archipelago client)", soe_tag,
         "MIT (licenses/ap-soeclient-LICENSE.txt). Compiled into it: apclientpp and wswrap (MIT),\n"
         "               nlohmann json (MIT), valijson (BSD-2-Clause), asio (Boost Software License),\n"
         "               websocketpp (BSD-3-Clause), whose texts are licenses/ap-soeclient-*.txt, and\n"
         "               OpenSSL and zlib from Debian (listed below).",
         "https://github.com/black-sliver/ap-soeclient/tree/%s" % soe_commit,
         "Built by Droidipelago from that commit (tag %s), unchanged, as the console program its\n"
         "build-native.sh makes, for x86-64 Linux (build/04d-soeclient.sh)." % soe_tag)
if v.get("MERITOUS"):
    mer_tag, mer_commit = v["MERITOUS"].split()
    part("Meritous, Archipelago edition (meritous-ap)", mer_tag,
         "GPL-3.0 (licenses/Meritous-LICENSE.txt). Compiled into it: apclientpp and wswrap (MIT),\n"
         "               nlohmann json (MIT), valijson (BSD-2-Clause), websocketpp (BSD-3-Clause), whose\n"
         "               texts are licenses/Meritous-*.txt, and Asio from Debian (listed below).",
         "https://github.com/FelicitusNeko/meritous-ap/tree/%s" % mer_commit,
         "Built by Droidipelago from that commit (tag %s) for x86-64 Linux, with two changes: a fix\n"
         "for Debian 11's compiler and gamepad support (the patches are build/patches/meritous-ap/ in\n"
         "Droidipelago's repository, https://github.com/thraeg/droidipelago, and are attached to each\n"
         "release with the source). The game's music is not included (build/04e-meritous.sh says why).\n"
         "SDL 2, SDL_image, SDL_mixer, OpenSSL and the other libraries it needs are from Debian." % mer_tag)
if v.get("APDOOM"):
    part("APDOOM (Crispy DOOM and Crispy Heretic with Archipelago)", v["APDOOM"][:12],
         "GPL-2.0 or later (licenses/APDOOM-COPYING.txt); with APCpp, Daivuk's fork, under GPL-3.0\n"
         "               (licenses/APDOOM-APCpp-LICENSE.txt), the combination is GPL-3.0. Compiled into it:\n"
         "               IXWebSocket (BSD-3-Clause) and JsonCpp (MIT), whose texts are\n"
         "               licenses/APDOOM-*.txt.",
         "https://github.com/Daivuk/apdoom/tree/%s  (APCpp: https://github.com/Daivuk/APCpp)" % v["APDOOM"],
         "Built by Droidipelago from that commit for x86-64 Linux, without its map-generator tool, and\n"
         "with one change: on a gamepad, A chooses and B goes back in the menus and the level select\n"
         "(build/patches/apdoom/ in Droidipelago's repository, attached to each release with the\n"
         "source). APDOOM.WAD and APHERETIC.WAD are APDOOM's own. No DOOM, DOOM II or Heretic game data\n"
         "is included; the player adds their own. SDL 2, SDL_mixer, SDL_net, libsamplerate, OpenSSL\n"
         "and the other libraries it needs are from Debian.")
if v.get("V6AP"):
    part("V6AP (VVVVVV with Archipelago)", v["V6AP"][:12],
         "VVVVVV Source Code License v1.0 (licenses/V6AP-LICENSE.txt): may be passed on, changed or not,\n"
         "               only non-commercially. VVVVVV is the copyright of Terry Cavanagh, and this is a changed\n"
         "               version based on the VVVVVV source code (N00byKing's Archipelago fork). Compiled into it\n"
         "               or packed with it: APCpp (LGPL-2.1), IXWebSocket (BSD-3-Clause), JsonCpp (MIT),\n"
         "               FAudio, PhysicsFS, TinyXML-2 and LodePNG (zlib), c-hashmap (BSD-3-Clause), SheenBidi\n"
         "               (Apache-2.0) and SDL 2 (zlib), whose texts are licenses/V6AP-*.txt.",
         "https://github.com/N00byKing/VVVVVV/tree/%s" % v["V6AP"],
         "Built by Droidipelago from that commit, unchanged, for x86-64 Linux, with SDL 2.30.9 built\n"
         "from its release tarball (build/04g-v6ap.sh). Its fonts and translations come from the same\n"
         "source. VVVVVV's graphics and music (data.zip) are not included; the player adds their own.\n"
         "OpenSSL and the X11 helper libraries it needs are from Debian.")
if v.get("AQUARIA"):
    part("Aquaria randomizer (tioui/Aquaria_Randomizer)", v["AQUARIA"][:12],
         "GPL-2.0 (licenses/Aquaria-COPYING.txt) for the engine and the randomizer; the game's own data\n"
         "               is not under it (licenses/Aquaria-CONTENT-LICENSE.txt) and is not included. Compiled\n"
         "               into it: apclientpp and wswrap (MIT), nlohmann json (MIT), valijson (BSD-2-Clause),\n"
         "               websocketpp (BSD-3-Clause) and Asio (Boost Software License), whose texts are\n"
         "               licenses/Aquaria-*.txt, and the engine's own helper libraries (ExternalLibs in the\n"
         "               source, each with its notice there).",
         "https://github.com/tioui/Aquaria_Randomizer/tree/%s" % v["AQUARIA"],
         "Built by Droidipelago from that commit for x86-64 Linux, unchanged, without its wxWidgets\n"
         "launcher window (build/04h-aquaria.sh). randomizer_files, usersettings.xml and cacert.pem\n"
         "come from the same source, as in the project's own releases. No Aquaria game data is\n"
         "included; the player adds their own. SDL 2, OpenAL, Lua 5.1, Ogg/Vorbis, FreeType, FTGL,\n"
         "libpng and OpenSSL are from Debian.")
if v.get("POPTRACKER"):
    part("PopTracker", v["POPTRACKER"], "GPL-3.0 (licenses/PopTracker-LICENSE.txt; fonts and images: PopTracker-assets.txt)",
         "https://github.com/black-sliver/PopTracker/releases/tag/v%s  (the full-source tarball)" % v["POPTRACKER"],
         "Built by Droidipelago from that source with three small changes, all made by the script\n"
         "build/04b-poptracker.sh in Droidipelago's repository (https://github.com/thraeg/droidipelago):\n"
         "a cast that Debian 11's compiler needs, a longer pause between input checks, and no\n"
         "check for pack updates.\n"
         "No PopTracker packs are included; the player adds their own.")
    part("SDL 2, SDL2_ttf, SDL2_image", v.get("SDL", ""), "zlib licence (licenses/SDL-LICENSE.txt)",
         "https://github.com/libsdl-org (SDL, SDL_ttf, SDL_image: release tarballs)",
         "Unchanged; built by Droidipelago for PopTracker.")
part("Python", v["PYTHON"], "PSF licence (runtime/python/lib/python3.12/LICENSE.txt inside the payload)",
     "https://github.com/astral-sh/python-build-standalone  and  https://www.python.org/downloads/source/",
     "Unchanged python-build-standalone build, with unused parts removed.")
add("  From Debian 11 \"bullseye\" (files copied out of these packages, unchanged except as noted below):")
add("")
for d in deb:
    p, ver = d[:2]
    src, sver = (d[2], d[3]) if len(d) >= 4 else (p, ver)
    add("    %-34s %-24s source package: %s %s" % (p, ver, src, sver))
add("")
add("      This includes Mono (MIT and others) and the helper libraries it and BizHawk need, several of them")
add("      under the LGPL or GPL. Each package's copyright and licence notice is in licenses/debian/.")
add("      source:  https://snapshot.debian.org/package/<source package>/<its version>/ (a colon in a")
add("               version is written %3A there), or \"apt-get source <source package>=<its version>\".")
add("      Changed: Xvfb (from xvfb) has its one built-in /usr/bin path replaced by \"bin\", so that it")
add("      finds the xkbcomp beside it, and xkbcomp (from x11-xkb-utils) is renamed xkbcomp.bin and started")
add("      by a three-line shell script that adds the keyboard-data folder; both are done by")
add("      build/04b-poptracker.sh in Droidipelago's repository. Nothing else is changed.")
add("")
add("")
add("GETTING THE SOURCE CODE")
add("-----------------------")
add("")
add("  Every program above is an unchanged build made by its own project (Archipelago, PopTracker,")
add("  snes9x-nwa, ap-soeclient, Meritous, APDOOM, V6AP and the Aquaria randomizer are the exceptions,")
add("  see above), so the matching source code is the upstream source at the version or commit listed.")
add("  Each Droidipelago release on https://github.com/thraeg/droidipelago/releases has, next to the")
add("  download, Droidipelago-sources-<version>.tar. It holds the source that was built for the PopTracker,")
add("  SDL, snes9x-nwa, Meritous, APDOOM, V6AP and Aquaria randomizer parts, with Droidipelago's patches,")
add("  and in upstream/ the source of RetroArch, of each GPL RetroArch core at the commit it was built")
add("  from (with the code its build fetches) and of pyevermizer. The Debian packages' source is in")
add("  Debian's archive at the versions listed above.")
add("")
add("  Written offer: for at least three years after the release this download came from, Droidipelago's")
add("  maintainer will give anyone who asks a complete copy of the corresponding source code of any GPL or")
add("  LGPL part of this download, the Debian packages included, as a download and at no charge. Ask by")
add("  opening an issue at https://github.com/thraeg/droidipelago/issues and naming the release.")
add("")
add("  Droidipelago's own launcher scripts and RetroArch bridge are in runtime/launcher-*.tar.gz as plain")
add("  text. They are under the MIT licence (licenses/Droidipelago-LICENSE.txt), copyright thraeg. That")
add("  licence covers Droidipelago's own files only, not the other projects' software listed above.")
add("")

open(out, "w", encoding="utf-8", newline="").write("\n".join(t) + "\n")
bad = [l for l in t if len(l) > W + 12]
print("LICENSES.txt: %d lines, %d cores, %d Debian packages%s" % (len(t), len(cores), len(deb),
      "" if not bad else ", %d long lines" % len(bad)))
