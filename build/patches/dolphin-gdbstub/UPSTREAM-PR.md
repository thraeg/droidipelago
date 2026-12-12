# Upstream pull request for dolphin-emu/dolphin

Submitted by the maintainer on 11 Dec 2026 as
[dolphin-emu/dolphin#15106](https://github.com/dolphin-emu/dolphin/pull/15106). What follows is the draft it
started from, brought up to date with the review.

The change in `upstream-master.patch` is made against Dolphin master (d15875a, 7 Dec 2026). It replaces
`0001-GDBStub-poll-without-sleeping.patch` for upstream use:

- **The old patch** set the timeout to zero everywhere. That also made the wait loop spin while the debugger
  holds the CPU. It is still the patch built into the test APK.
- **The new change** does not wait when the stub is polled during emulation. While the CPU is held it waits 1 ms
  at a time. After review (11 Dec 2026) it uses `poll()` instead of `select()`. Built and measured on Linux; the
  Windows branch (`WSAPoll`) has not been compiled. While held with a client connected, Dolphin used 8 % of a
  core before (`select`, 20 us), 4 % with the 1 ms wait, and 101 % with no wait at all. Running speed was the
  same as with the `select()` version: 306-326 VI/s against 298-327, stub off 319-335.

**Dolphin's rules for this:**

- **Their `AGENTS.md`:** "We accept contributions from humans, not from AI agents", and pull requests that AI
  agents submit are closed. AI agents must put 🤖 in every pull request title and commit message.
- **Their `Contributing.md`:** whoever submits must understand the code and take responsibility for it. AI-generated
  parts must be disclosed. LLMs may not be used for changes to how the emulated console behaves. This change does
  not touch that: it only changes how Dolphin polls a host socket for debugger packets.
- **So:** Claude prepared this and must not submit it. If the maintainer submits it under their own name, the
  commit and the title keep the 🤖 marker, and the description says so.

**To submit:** fork dolphin-emu/dolphin on GitHub and apply the patch on master (`git am upstream-master.patch`,
then `git commit --amend --reset-author --no-edit` to make it yours).
Push a branch and open the pull request with the title and description below.

---

**Title:** GDBStub: Don't wait for packets while the game is running 🤖

**Description:**

While a GDB client is connected and the game is running, `ProcessCommands(false)` runs on the CPU thread every
`GDB_UPDATE_CYCLES` to check for incoming packets. `IsDataAvailable()` passes a 20 µs timeout to `select()`,
so each poll can block the CPU thread even when nothing is waiting. It happens about 4,900 times per emulated
second, and the real cost of each call is far above 20 µs: about 90 µs on Linux and about 1 ms on Windows.

This change returns at once in that case. The loop that runs while the CPU is held for the debugger
(`ProcessCommands(true)`) keeps a short wait (now 1 ms), so it does not use a full core. It also replaces
`select()` with `poll()` (`WSAPoll()` on Windows).

The use case is a tool that reads and writes game memory over the GDB stub while the game is played. Example:
Archipelago randomizer clients on Android, where `dolphin_memory_engine` cannot attach to another app.

**Measurements.** Metroid Prime (USA, Rev 2) ran unthrottled. A script stayed connected and read memory ten
times a second. Speed is in VIs per second; full speed is 59.94.
The master rows are three interleaved 60 s rounds on a shared PC whose load varied, so compare within a round:
stock dropped to 34-45 % of its stub-off speed every time; patched stayed within 15 % of its own (above it in two rounds).

| Build | Stub off | Stub connected |
|---|---|---|
| master d15875a, Linux (x86-64, headless, Null backend) | 190-270 | 76-92 |
| master d15875a + this change | 190-306 | 216-275 |
| 2609b, Windows (official build) | ~346 | ~9 |
| 2609b, Linux | 329 | 93-96 |
| 2609b + an earlier form of the fix (zero timeout in both loops), Linux | 331 | 316-327 |

On an Android handheld (AYN Thor, Vulkan), throttled, in Tallon Overworld's landing site:

- Stock build 2609b with the stub connected: 93-95 % speed.
- 2609b with that earlier form of the fix: 100 %, the same headroom as with the stub off.

Tested:

- Memory reads and writes through the stub while the game runs.
- Connecting at boot and continuing.
- The Android build (the earlier form of the fix on 2609b), on the handheld above.

Not tested: breakpoints and stepping from a real `gdb`. That code path is unchanged, but a quick check by someone
who uses it would help.

*Disclosure: this change, its description and the measurements were prepared with an AI assistant (Claude),
under my direction. I have reviewed the change and take responsibility for it.*
