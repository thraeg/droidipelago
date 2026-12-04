# Running Droidipelago's Python helpers as native ARM, not under FEX

Status: prototype. Started 4 Dec 2026 as a proposal from the Steam-games work (memory figures from its
`docs/PC-GAMES.md`). The findings below say what has been measured, and where. The prototype is on
branch `native-arm-helpers`. It has been tested on PC only, not yet from a build on a handheld.

## Why

Every helper Droidipelago starts runs under DroidDeck's x86 translation (FEX), but none of them needs x86:
- `Droidipelago.sh` is the only native ARM part. It hands over almost at once, with
  `exec droiddeck-fex run --mode on -- /bin/bash launch.sh`, and everything `launch.sh` starts inherits FEX.
- The download ships one Python, an x86-64 build in the runtime's `python` layer (python-build-standalone,
  CPython 3.12), made for Archipelago's text client. The helpers simply reuse it.
- SNI is the precedent: x86 Go crashes under FEX, so `Droidipelago.sh` already starts a native ARM build of
  it before the hand-over.

Memory on the AYN Thor, from a build, with Hollow Knight at its title screen (PSS in MB, `docs/PC-GAMES.md`
on the steam-poc branch):

| Process (all under FEX) | PSS |
|---|---|
| Text client (`CommonClient.py --nogui`) | 218 |
| Companion page (`ap_panel.py`) | 36 |
| Status (`ap_status.py`) | 23 |
| Tracker, once opened: `ap_tracker.py` / PopTracker / Xvfb | 52 / 84 / 32 |

## Findings

### 1. Which ARM Python: DroidDeck's own will do for the helpers

Looked at on the Thor (DroidDeck 0.7.11), 4 Dec 2026:
- DroidDeck's Linux system is Ubuntu 26.04.1 LTS, aarch64. `/usr/bin/python3` is Python 3.14.4.
- Its standard library is complete enough for the helpers: `http.server`, `socket`, `json`, `zlib`,
  `threading`, `ctypes`, `mmap`, `ssl`, `unicodedata` and `zipfile` all import.
- The Debian packages `python3-certifi` and `python3-websockets` (15.0.1) are installed, so even
  `ap_tracker.py`'s optional imports resolve. An ARM `libX11.so.6` is in `/usr/lib/aarch64-linux-gnu`.
- `ap_status.py`, `ap_panel.py` and `ap_tracker.py` all import and run on it unchanged.
- One catch, found by reading the code: with a tracker running, `ap_tracker._open()` loads the runtime's own
  `xvfb/lib/libXtst.so.6`, which is x86 and cannot load in an ARM process. So the page can run natively only
  when no tracker runs, until that lookup also tries the system's library. Whether an ARM `libXtst` is on the
  device has not been checked yet.

Recommendation: use DroidDeck's Python for the stdlib-only helpers, with the FEX fallback always in place.
It costs nothing to ship. Its version is DroidDeck's and can change under us. That risk is small for code
that uses only the standard library, and the fallback covers a Python that is missing or broken. An own ARM
Python layer is worth it only if the text client moves too (below).

### Measurements: helpers on their own, native against FEX

The two helpers were started on a scratch logs folder, with no game and no session. The test script ran
through `droiddeckctl native` and is reproduced in "How it was measured". Each mode ran twice, and the
figures agreed to within 0.2 MB.

| | Native (Python 3.14.4) | Under FEX (runtime's Python 3.12) |
|---|---|---|
| `ap_status.py` PSS / RSS | 10.1 / 14.0 MB | 27.8 / 36.1 MB |
| `ap_panel.py` PSS / RSS | 22.9 / 26.8 MB | 43.6 / 52.0 MB |
| Both, PSS | **33 MB** | **71 MB** |
| `panel.url` written after start | 1.2 s | 2.5 to 3.6 s |
| First `/api/hello` answer | 11 ms | 58 to 60 ms (a first, cold run: 1147 ms) |

Both stopped within 3 s of `.stop` in either mode. The FEX figures match the in-game figures above (23 and
36 MB) within the extra few MB a fresh process has before its pages are shared or swapped.

Still to measure from a build, the same way as above, with the same game before and after: PSS of each
helper and the time from the tile to `== companion page:` in `client.log`. That run was paused because
another session was testing on the Thor.

### 2. Where to start them: from `Droidipelago.sh`, as SNI is

- **Known to work:** starting a native program from `Droidipelago.sh` before the hand-over (SNI). The
  prototype does the same: a loop started there waits for the launcher to name what to run.
- **Not yet tested:** starting a native ARM program from `launch.sh`, inside FEX. The steam-poc failure
  (`droiddeck-fex` not found from inside FEX) was a path lookup and proves nothing either way. The test is
  small: from `launch.sh`, run `/usr/bin/python3 -c 'import platform; print(platform.machine())'`. If it
  prints `aarch64`, an ARM program can be started directly. If it fails, or prints `x86_64` (FEX's binfmt
  passing it through some other way), the `Droidipelago.sh` route stays. This was paused with the on-device
  run.
- The prototype does not depend on the answer. If the direct route works, it is a simplification for later
  (no loop and no request file), not a requirement.

### 3. Lifetime: no gap found so far

- The native helpers stop on `.stop`, as before. `ap_panel.py` also watches the launcher's PID.
- The launcher's PID is `Droidipelago.sh`'s own PID, kept through `exec`, and the native loop watches that
  same number. `launch.sh` puts the loop in `PIDS`, so `cleanup()` stops it and its children with
  `pkill -P` and `kill`, as it does for SNI. SNI shows that a FEX process can signal a native one.
- On the idle Thor a native process watched a native PID. A native process watching the FEX launcher's PID
  still has to be seen in the on-device run. Both share one `/proc`, so it is expected to work.

## The prototype (branch `native-arm-helpers`)

- **`Droidipelago.sh`, on ARM only.** When `/usr/bin/python3` runs, is 3.8 or newer and imports
  `http.server` and `socket`, it starts a background loop before the hand-over and exports `AP_NATIVE_PID`
  and `AP_NATIVE_REQ` (a folder in `/tmp`). The loop waits for `$AP_NATIVE_REQ/go` and exits when the
  launcher's PID is gone. It reads `go` as `key=value` data, never as code. It starts `ap_status.py`, and
  `ap_panel.py` when asked, on the native Python, writes `ack`, then waits for them.
- **`launch.sh`.** It works out first whether the tracker will run (`TRACKER_ON`). With the loop present and
  `NATIVE_HELPERS=0` not set, it writes the request: logs folder, server, slot, `NOTIFY_ITEMS`, whether the
  game is in RetroArch, and whether the page should go native (only when no tracker runs). It then waits up
  to 10 s for `ack`. Without an answer, or without a loop, it stops the loop (`drop_native`) and starts both
  helpers on the runtime's Python as before. `stop_early` also stops the loop.
- **Fallback.** On an x86 PC and in the no-ROM tests there is no loop, because `Droidipelago.sh` execs
  `launch.sh` before the ARM part. Everything then runs as before.
- **Not changed:** the tracker, the text client, `msgbox.py`, `patch_any.py` and the other one-shot helpers.
  The player guide does not mention `NATIVE_HELPERS=0` yet. Add it if this goes further.

Tested on PC, in WSL (Ubuntu, its own Python 3.12):
- The loop from `Droidipelago.sh` and the request block from `launch.sh` were run together. Both helpers
  started on the system Python, `status.txt` and `panel.url` appeared, both stopped on `.stop`, the loop
  exited and removed its folder.
- With no loop, the same launcher block chose the fallback.
- `bash build/build.sh --chroot`: built, check-zip and check-private passed, 41 save-copying checks and
  20 no-ROM failure cases passed. These all take the fallback path, since the chroot is x86.

## Recommendations for the rest

- **Text client: not yet, and not on DroidDeck's Python.** It would need Archipelago's compiled dependencies
  as ARM wheels, and a Python we control (python-build-standalone has an aarch64 build), so a second
  `python` layer of roughly the same size, about 80 MB more in the download. It is also what joins the room,
  so a broken native Python would cost the game, not just the page. Do the separate idea at the end first:
  it attacks the same 218 MB without a second toolchain. Afterwards, measure again and decide with the
  numbers above in hand. Per process, native saved about 18 to 20 MB of FEX and interpreter baseline plus
  a share of the rest. For the client that could be 40 MB or more, but that is an estimate.
- **PopTracker and Xvfb on ARM: not now.** With a lazy tracker (steam-poc's ddc5825), they cost nothing
  until the Tracker tab is opened. Building them for ARM needs a second toolchain in `build/` and a second
  copy of their libraries. A cheaper thing to check first: DroidDeck's Ubuntu may already have an ARM
  `Xvfb` (`/usr/bin/Xvfb`) and `libXtst`. If so, Xvfb could be the system's, and `ap_tracker.py`,
  `ap_panel.py` with a tracker could go native once the `libXtst` lookup falls back to the system's.
  PopTracker itself would stay x86.
- **Next small steps, in order:**
  1. The paused on-device run: from a build, through the "Droidipelago sd" tile. Measure in-game PSS and the
     page's start time with the same game before and after. Run the launch.sh question 2 test.
  2. Check for `Xvfb` and `libXtst` on the device. If present, let `_open()` fall back to the system's
     `libXtst`, and try the page natively with the tracker on.

## How it was measured

PSS, RSS and swap come from `/proc/<pid>/smaps_rollup`, run as root through `droiddeckctl native` (memory
of the python3, Xvfb, poptracker, game and gamescope processes in a session):

```sh
printf '%7s %7s %7s  %s\n' PSS RSS SWAP CMD
for d in /proc/[0-9]*; do
  c=$(tr '\0' ' ' < $d/cmdline 2>/dev/null); [ -n "$c" ] || continue
  case "$c" in
    *python3*) c="python: $(printf '%s' "$c" | sed 's#.*python3 ##' | cut -c1-90)" ;;
    *Xvfb*|*poptracker*|*gamescope*) c=$(printf '%s' "$c" | cut -c1-90) ;;
    *) continue ;;
  esac
  awk -v c="$c" '/^Pss:/{p=$2}/^Rss:/{r=$2}/^Swap:/{s=$2}END{printf "%7d %7d %7d  %s\n",p/1024,r/1024,s/1024,c}' $d/smaps_rollup 2>/dev/null
done | sort -rn
grep -E 'MemAvailable|SwapFree' /proc/meminfo
```

The idle comparison started both helpers with the runtime unpacked in the guest
(`RT=/root/.local/share/archipelago-android/runtime`). `RUN` was `/usr/bin/python3` or
`droiddeck-fex run --mode on -- $RT/runtime/python/bin/python3`. It timed `panel.url` and `status.txt`, asked
`/api/hello`, read `smaps_rollup` after 20 s, then touched `.stop`. Output went to a file and was read in a
second call: `droiddeckctl native` returned an empty stdout when background processes outlived the command.

## Related, separate idea (not started)

Slim the text client: stop `CommonClient.py` from importing every world in the text-only path
(`patch_ap.py` already patches Archipelago at build time). This is perhaps 150 MB or more, an estimate.
It is independent of native ARM, and possibly the larger win per hour of work. Merging the helpers into one
process was weighed and not recommended. Reasons: crash isolation, memory returned when the tracker stops,
contention in one interpreter, and patching Archipelago's code further.
