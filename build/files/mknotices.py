"""Writes LICENSES.txt, the third-party notice shipped at the top of the Droidipelago folder.

usage: mknotices.py <out file> <cores.lock> <debian packages file> KEY=VALUE...
  KEY=VALUE: BIZHAWK, AP, RA, SNI, PYTHON versions.
  debian packages file: lines "package version" for everything copied out of the Debian build root.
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
add("more are inside runtime/payload.tar.gz next to the programs they belong to.")
add("")
add("THIS DOWNLOAD IS FREE AND MUST STAY FREE. Some parts (Genesis Plus GX, and several of the emulator")
add("cores inside BizHawk such as Snes9x) may only be passed on non-commercially. Do not sell this")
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
     "Its Python packages are listed in licenses/python-packages.txt.")
part("BizHawk", v["BIZHAWK"], "MIT for the BizHawk team's own work; each emulator core inside it has its own\n"
     "               licence (GPL, MPL, non-commercial and others). See licenses/BizHawk-LICENSE.txt,\n"
     "               in which the BizHawk team describes the mix themselves.",
     "https://github.com/TASEmulators/BizHawk/tree/%s" % v["BIZHAWK"],
     "Unchanged official Linux release, minus debug symbols.")
part("RetroArch", v["RA"], "GPL-3.0 (licenses/RetroArch-COPYING.txt)",
     "https://github.com/libretro/RetroArch/tree/v%s" % v["RA"],
     "Unchanged official Linux build. The libraries packed with it have their notices in\n"
     "retroarch/usr/share/doc inside the payload.")
add("  RetroArch cores (unchanged builds from https://buildbot.libretro.com/nightly/linux/x86_64/latest/)")
add("")
for name, ver, lic, src, sha in cores:
    add("    %s  %s" % (name, ver))
    add("        licence: %s (licenses/core-*.txt)" % lic)
    add("        source:  %s%s" % (src, "" if "no commit" in ver else "  (the commit is the last part of the version)"))
    add("        sha256 of the downloaded zip: %s" % sha)
    add("")
part("SNI", v["SNI"], "MIT (sni/LICENSE inside the payload)", "https://github.com/alttpo/sni/tree/%s" % v["SNI"],
     "Unchanged official builds.")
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
add("  From Debian 11 \"bullseye\" (unchanged files copied out of these packages):")
add("")
for p, ver in deb:
    add("    %-34s %s" % (p, ver))
add("")
add("      This includes Mono (MIT and others) and the helper libraries it and BizHawk need, several of them")
add("      under the LGPL or GPL. Each package's copyright and licence notice is in licenses/debian/.")
add("      source:  https://sources.debian.org/src/<package>/<version>/  or  \"apt-get source <package>\"")
add("               on Debian 11; old versions stay available at https://snapshot.debian.org")
add("")
add("")
add("GETTING THE SOURCE CODE")
add("-----------------------")
add("")
add("  Every program above is an unchanged build made by its own project (Archipelago and PopTracker are")
add("  the exceptions, see above), so the matching source code is the upstream source at the version or")
add("  commit listed. The PopTracker and SDL source tarballs that were built are also attached to each")
add("  Droidipelago release, next to the download.")
add("  If one of those addresses stops working and you need the source for a GPL or LGPL part of this")
add("  download, ask whoever gave you this download; they are required to help you get it.")
add("")
add("  Droidipelago's own launcher scripts and RetroArch bridge are in runtime/payload.tar.gz as plain")
add("  text. They are under the MIT licence (licenses/Droidipelago-LICENSE.txt), copyright thraeg. That")
add("  licence covers Droidipelago's own files only, not the other projects' software listed above.")
add("")

open(out, "w", encoding="utf-8", newline="").write("\r\n".join(t))
bad = [l for l in t if len(l) > W + 12]
print("LICENSES.txt: %d lines, %d cores, %d Debian packages%s" % (len(t), len(cores), len(deb),
      "" if not bad else ", %d long lines" % len(bad)))
