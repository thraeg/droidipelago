# Running Droidipelago's Python helpers as native ARM, not under FEX

Status: prototype on branch `native-arm-helpers`. Started on 4 Dec 2026 as a proposal from the Steam-games
work; the memory figures in "Why" come from that work's `docs/PC-GAMES.md`. Tested from a build on an AYN
Odin 2 Portal, including a session with a room and a sleep and wake, and helper by helper on an AYN Thor.

## Why

Every helper Droidipelago starts runs under DroidDeck's x86 translation (FEX), but none of them needs x86:
- `Droidipelago.sh` is the only native ARM part. It hands over almost at once, with
  `exec droiddeck-fex run --mode on -- /bin/bash launch.sh`, and everything `launch.sh` starts inherits FEX.
- The download ships one Python, an x86-64 build in the runtime's `python` layer (python-build-standalone,
  CPython 3.12), made for Archipelago's text client. The helpers simply reuse it.
- SNI is the precedent: x86 Go crashes under FEX, so `Droidipelago.sh` already starts a native ARM build of
  it before the hand-over.

Memory on the AYN Thor, from a build, with Hollow Knight at its title screen (PSS in MB, from
`docs/PC-GAMES.md` on the steam-poc branch):

| Process (all under FEX) | PSS |
|---|---|
| Text client (`CommonClient.py --nogui`) | 218 |
| Companion page (`ap_panel.py`) | 36 |
| Status (`ap_status.py`) | 23 |
| Tracker, once opened: `ap_tracker.py` / PopTracker / Xvfb | 52 / 84 / 32 |

## Results

**From a build, on the Odin 2 Portal** (DroidDeck 0.7.11), 4 Dec 2026:
- Game: Meritous, from a game file pointed at a local port where no room was listening, with `TRACKER=0`.
  The helpers run the same with or without a room.
- Runs alternated: the prototype (native), then `NATIVE_HELPERS=0` (everything under FEX), twice each.
- Memory was read 150 s after the tile was started, with the game running.
- The two runs of each kind agreed to within 0.1 MB.

| PSS, MB | Native (DroidDeck's Python 3.14.4) | Under FEX (runtime's Python 3.12) |
|---|---|---|
| `ap_status.py` | 7.4 | 28.6 |
| `ap_panel.py` | 20.4 | 38.3 |
| **Both helpers** | **27.8** | **66.9** |
| Text client, for comparison | 220 | 216 |
| Tile to `panel.url` written | 17.5 s and 17.5 s | 17.3 s and 17.5 s |

- **Memory:** native saves **39 MB** of PSS (RSS 41 against 92 MB).
- **Start time:** no gain the player would see. The launcher reaches the helpers about 16 s after the tile,
  and the page is up about a second later either way. On the Portal's faster CPU, Python under FEX starts
  quickly enough that the loop's 1-second polling cancels the difference.

**Helpers on their own, on the Thor** (DroidDeck 0.7.11), idle, with no session. Both helpers were started
on a scratch logs folder through `droiddeckctl native`. Two runs of each, agreeing to within 0.2 MB:

| | Native (Python 3.14.4) | Under FEX (runtime's Python 3.12) |
|---|---|---|
| `ap_status.py` PSS / RSS | 10.1 / 14.0 MB | 27.8 / 36.1 MB |
| `ap_panel.py` PSS / RSS | 22.9 / 26.8 MB | 43.6 / 52.0 MB |
| `panel.url` written after start | 1.2 s | 2.5 to 3.6 s |
| First `/api/hello` answer | 11 ms | 58 to 60 ms |

On the slower Thor, starting Python under FEX costs 1.3 to 2.4 s more. In a real start that is still
small next to the launcher's own time.

## The three open questions

### 1. Which ARM Python: DroidDeck's own, for stdlib-only helpers

- On both handhelds, DroidDeck's Linux system is Ubuntu 26.04.1 LTS, aarch64. `/usr/bin/python3` is
  Python 3.14.4.
- Its standard library has everything the helpers use: `http.server`, `socket`, `json`, `zlib`,
  `threading`, `ctypes`, `mmap`, `ssl`, `unicodedata`, `zipfile`.
- `ap_status.py`, `ap_panel.py` and `ap_tracker.py` import and run on it unchanged.
- **The extra packages differ between devices.** The Thor has `python3-certifi` and `python3-websockets`
  (15.0.1); the Portal has neither. So only the standard library can be counted on. `ap_status.py` and
  `ap_panel.py` need nothing else. `ap_tracker.py` would need its optional imports to stay optional.
- **X libraries:** both have an ARM `libX11.so.6`. The Portal also has an ARM `libXtst.so.6` (not checked on
  the Thor). Neither has `Xvfb`.
- **A catch for the page with a tracker:** `ap_tracker._open()` loads the runtime's own
  `xvfb/lib/libXtst.so.6`, which is x86 and cannot load in an ARM process. So the prototype runs the page
  natively only when no tracker can run.
- Since the lazy tracker (merged from main), a tracker can run whenever PopTracker is in the runtime: the
  page starts it when its Tracker tab is first opened. So **with default settings only `ap_status.py` goes
  native (about 21 MB saved), and the page also goes native only with `TRACKER=0` (39 MB in all).** The
  Portal tests above all used `TRACKER=0`.

Recommendation: use DroidDeck's Python for the stdlib-only helpers, and always keep the FEX fallback.
- It costs nothing to ship.
- Its version and packages are DroidDeck's, and they already differ between two devices. For code that uses
  only the standard library that risk is small, and the fallback covers a Python that is missing or broken.
- An ARM Python of our own is worth it only if the text client moves too (below).

### 2. Where to start them: only from `Droidipelago.sh`

Tested on the Portal, with lines added to the test runtime's `launch.sh` (not committed):
- Inside FEX, `/usr/bin` is FEX's own x86 root file system (Steam Runtime 3 "sniper"), not DroidDeck's.
  `uname -m` says `x86_64`. `/usr/bin/python3` there is an x86 Python 3.9, and `/usr/bin/python3.14` does
  not exist.
- Starting the runtime's own ARM program, `sni/sni-arm64`, failed with "No such file or directory". Its
  interpreter, `/lib/ld-linux-aarch64.so.1`, is not in FEX's root file system.
- So a process under FEX cannot start a native ARM program, at least not by any path it can see.

This makes the `Droidipelago.sh` route the only one. The helpers are started from a loop that
`Droidipelago.sh` starts before the hand-over, as SNI is.

### 3. Lifetime: works, with one fix made

Tested on the Portal:
- The launcher's PID is `Droidipelago.sh`'s own PID, kept through `exec`. It is a FEX process, and the
  native loop is its child.
- `kill -9` of the launcher: the native `ap_panel.py` saw the PID go and stopped by itself.
- `ap_status.py` watches only `.stop`, which it has always done. It outlived the killed launcher, and the
  loop kept waiting on it.
- Fixed: the loop now stops its helpers within 2 s of the launcher going. Tested on PC, both after a
  `kill -9` of the launcher and on a normal `.stop`.
- A normal end (`ctl stop`) left nothing running on the Portal.

## The prototype (branch `native-arm-helpers`)

**`Droidipelago.sh`, on ARM only:**
- It checks that `/usr/bin/python3` runs, is 3.8 or newer and imports `http.server` and `socket`.
- If so, before the hand-over it starts a background loop and exports `AP_NATIVE_PID` and `AP_NATIVE_REQ`
  (a folder in `/tmp`).
- The loop waits for `$AP_NATIVE_REQ/go`, and exits if the launcher's PID goes first.
- It reads `go` as `key=value` data, never as code.
- It starts `ap_status.py`, and `ap_panel.py` when asked, on the native Python, then writes `ack`.
- It stops them if the launcher goes, then removes its folder.

**`launch.sh`:**
- It first works out whether the tracker will run (`TRACKER_ON`).
- With the loop present, and `NATIVE_HELPERS=0` not set, it writes the request: logs folder, server, slot,
  `NOTIFY_ITEMS`, whether the game is in RetroArch, and whether the page should go native (only when no
  tracker runs).
- It waits up to 10 s for `ack`.
- Without an answer, or without a loop, it stops the loop (`drop_native`) and starts both helpers on the
  runtime's Python as before. `stop_early` also stops the loop.

**Fallback:**
- On an x86 PC and in the no-ROM tests there is no loop, because `Droidipelago.sh` execs `launch.sh` before
  its ARM part. Everything runs as before.
- `NATIVE_HELPERS=0` in `settings.conf` turns the native route off.

**Not changed:**
- The tracker, the text client, `msgbox.py`, `patch_any.py` and the other one-shot helpers.
- `NATIVE_HELPERS=0` is in the player guide's settings list and in the companion app's Settings tab.
  The app's `versionCode` is not raised yet; that happens when it is next released.
- `Droidipelago.sh` removes an earlier session's `/tmp/ap-native-*` folder and log when it starts. Ending a
  session in DroidDeck stops the loop before it can tidy up.

**Tested:**
- **On PC, in WSL (Ubuntu, its own Python 3.12):**
  - The loop and the launcher's request together: both helpers started on the system Python, and both
    stopped on `.stop`.
  - The loop stopped the helpers after a `kill -9` of the launcher.
  - With no loop, the fallback was taken.
- **`bash build/build.sh --chroot`:** built, and check-zip and check-private passed. 41 save-copying checks
  and 20 no-ROM failure cases passed. These all take the fallback path, since the chroot is x86.
- **On the Portal, from the first build (before the lifetime fix, which has been tested on PC only):** as
  above. `launcher.log` said
  `== helpers on the device's own Python: Python 3.14.4 (/usr/bin/python3), status and page`.
  The companion page answered, and `NATIVE_HELPERS=0` gave the old behaviour.
- **On the Portal, from the second build (with the lifetime fix), with a room:**
  - Setup: a solo Meritous multiworld, generated with the runtime's Archipelago and hosted on the PC, reached
    through `adb reverse`. `TRACKER=0`.
  - The text client joined, and `status.txt` and the page said "connected".
  - Two items sent from the room's console showed on the page.
  - `!status` typed into the page's send box (`/api/send`) reached the room, and its answer came back.
  - The helpers' memory was the same as without a room: 20.6 and 7.3 MB.
  - Sleep and wake: the handheld slept for 3 minutes, after which the session was resumed (`droiddeckctl
    resume`, which a player does by going back to the game). DroidDeck froze the native helpers with the rest
    of the session (state `T`) and let them go on afterwards.
  - After waking, the launcher noted the sleep, `ap_status.py` went from "retrying" to "connected" 10 s
    later, the client rejoined, the page answered in 9 ms, and an item sent after waking showed on the page.
  - A normal end left no process behind. It did leave the loop's `/tmp` folder and log, which led to the
    clean-up above. That clean-up has been tested on PC only, in the third build.

## Recommendations for the rest

**Text client: keep it under FEX.**
- It is the one helper with a large memory cost: 216 to 223 MB under FEX on both handhelds.
- Moving it would mean shipping Archipelago's compiled dependencies as ARM builds, on a Python we control,
  in a second `python` layer of about 80 MB. That is the kind of change to upstream dependencies the project
  has decided against.
- It also joins the room, so a broken native Python would cost the game, not just the page.
- For scale: native saved 21 MB for `ap_status.py` and 18 MB for `ap_panel.py`, which is the FEX and
  interpreter baseline plus some. For the client it might be 40 MB or more, but that is an estimate.

**PopTracker and Xvfb on ARM: not now.**
- With a lazy tracker (steam-poc's ddc5825), they cost nothing until the Tracker tab is opened.
- DroidDeck ships no ARM `Xvfb`, so Xvfb would need its own ARM build: a second toolchain in `build/` and a
  second copy of its libraries.
- A cheaper next step: let `ap_tracker._open()` fall back to the system's `libXtst` when the runtime's
  cannot load. The Portal has an ARM one. Then the page could run natively with the tracker on, talking to
  the x86 Xvfb over its socket. Check `libXtst` on the Thor first. PopTracker and Xvfb would stay x86.

**Ship the prototype: yes.**
- It saves about 21 MB per session with default settings (`ap_status.py`), and 39 MB with `TRACKER=0` (the
  page as well). The fallback covers a missing or broken Python, and `NATIVE_HELPERS=0` turns it off.
- The next step for the default case is the native page with the tracker on. The page would start the x86
  `ap_tracker.py` from a native process, and `ap_tracker._open()` would need to fall back to the system's
  ARM `libXtst`. Both are untested.
- It has been tested with a room and through a sleep and wake on the Portal.
- The Thor has had only the idle helper-by-helper test. Its DroidDeck system is the same (Ubuntu 26.04,
  Python 3.14.4), so one start there from a build is enough to confirm it.

## How it was measured

PSS, RSS and swap come from `/proc/<pid>/smaps_rollup`, run as root through `droiddeckctl native` while a
session was running:

```sh
printf '%7s %7s %7s  %s\n' PSS RSS SWAP CMD
for d in /proc/[0-9]*; do
  c=$(tr '\0' ' ' < $d/cmdline 2>/dev/null); [ -n "$c" ] || continue
  case "$c" in
    *python3*) c="python: $(printf '%s' "$c" | sed 's#.*python3[.0-9]* ##' | cut -c1-90)" ;;
    *meritous*|*Xvfb*|*poptracker*|*gamescope*) c=$(printf '%s' "$c" | cut -c1-90) ;;
    *) continue ;;
  esac
  awk -v c="$c" '/^Pss:/{p=$2}/^Rss:/{r=$2}/^Swap:/{s=$2}END{printf "%7d %7d %7d  %s\n",p/1024,r/1024,s/1024,c}' $d/smaps_rollup 2>/dev/null
done | sort -rn
grep -E 'MemAvailable|SwapFree' /proc/meminfo
```

**Timing:**
- "Tile to `panel.url`" is that file's mtime minus a timestamp taken on the device just before
  `droiddeckctl run` started the session.
- The idle comparison on the Thor timed `panel.url` from the helpers' own start.

**Pitfalls when driving it with `droiddeckctl native`:**
- `\0` in the command does not survive the trip. Use `xargs -0` to read `/proc/<pid>/cmdline`.
- Under FEX, a process's `cmdline` may end in a run of NULs, so take the last non-empty argument.
- Output is lost when background processes outlive the command. Write it to a file and read that in a
  second call.
- Under FEX, a translated program's `cmdline` starts with `/usr/local/bin/FEX`, which the script above
  matches by the program's name.

## Ideas weighed and set aside

- **Slim the text client:** stop `CommonClient.py` from importing every world in its text-only path. Set
  aside: it means changing Archipelago's own code, which the project has decided against.
- **Merge the helpers into one process:** not recommended. Reasons: crash isolation, memory returned when
  the tracker stops, contention in one interpreter, and patching Archipelago's code further.
