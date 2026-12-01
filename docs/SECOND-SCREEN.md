# Second screen

Roadmap workstream 5: use the bottom screen of a two-screen handheld (AYN Thor, Retroid Pocket Duo) for the
Archipelago client and a tracker while the game runs on top, and find a fallback for one-screen handhelds.

Researched 2026-12-01 against DroidDeck `main` at `9dfbc05`. Status of each claim is marked: **read** (from
source or docs), **tested on PC**, or **not yet tested on a handheld**. Nothing in this document has been
tried on a handheld yet; see [What is needed on the handheld](#what-is-needed-on-the-handheld).

## Recommendation

1. **A web page served from the game's session** (`build/files/ap_panel.py`, started by `launch.sh`). It shows
   the client's messages (items, hints, chat, the launcher's notes), the room status line, a link to the
   room's page (where the room's trackers are), and a box that sends `!hint`, chat and client commands. It
   listens on `127.0.0.1:38290`. Built and tested on PC; not yet on a handheld.
2. **Show it on the bottom screen with what the player already has**: a browser on the bottom screen
   (Android), or Firefox in DroidDeck's bottom-screen Desktop mode. No install needed for either.
3. **If the browser gets in the way** (takes the controller from the game, or its address bar wastes
   space), wrap the same page in a small Droidipelago Android app, the way QudLink does (below). This is
   our own code under MIT, a few dozen lines of Java around a WebView.

PopTracker is workstream 4. It is a desktop program, so on the bottom screen it can only run in Desktop mode
(or swapped in on one screen). The room's own web tracker works today from the page's "Room and trackers"
link, in any browser with internet access.

## What DroidDeck offers (read)

**Bottom-screen modes.** `input/SecondScreenMode.kt` lists: DroidDeck menu, keyboard + trackpad, Terminal,
Deck grips + trackpads, profile controls, dashboard, Guides, Mirror, Steam Quick Access, game art (Steam
sessions only) and Desktop. Every panel is DroidDeck's own code, drawn in an Android `Presentation`. There is
no plug-in point for another project to add a panel. DroidDeck's research document
(`docs/development/bottom-screen.md`, proposal 8) plans a "Companion API" that lets mods drive bottom-screen
pages over loopback, marked "not built". When it exists it may be the best home for this; it is worth
watching.

**Terminal mode.** A shell in the Linux runtime. The `ap` command (installed by `Play.sh`) runs there and
gives a text console for the running client. Works from the session's shell; not yet typed on the bottom
screen itself.

**Desktop mode.** KDE Plasma in a second guest process beside the game's session, with its own nested
Wayland compositor (`session/BottomDesktop.kt`, `tools/linuxfs/overlay/usr/local/bin/droiddeck-bottom-desktop`).
It uses the same Linux filesystem as the game, so `ap` works in its Konsole. Its package list includes
Firefox, which can open the served page. Its start script unsets the session's launch variables on purpose
("Launch requests would reach the top session's watcher"), and its Wayland socket lives in a separate
runtime folder (`.wayland-rt-bottom`) bound only into that guest. So a program started by our launcher has
no documented way to open a window on the bottom screen; the player opens things there themself. Whether
the game session can see that socket at all is a handheld test.

**Loopback is shared with Android.** The Linux runtime runs under proot, which gives it no network namespace
of its own (`docs/development/comet-integration-plan.md`), and DroidDeck's progress log notes that "any app
can reach 127.0.0.1:8080" in the guest from another Android app. A server our launcher starts on
`127.0.0.1` is therefore reachable from a browser or app on the same handheld, and from Desktop mode's
Firefox. This is what QudLink relies on.

**Other apps can take the bottom screen.** `input/BottomScreenGuests.kt`: on the AYN Thor and Retroid Pocket
Duo with Android 13 or later, when another app's window covers at least half of the bottom display,
DroidDeck yields that display to it and keeps the game on top.

## The QudLink example (read)

The Steam Workshop item Gareth found is "QudLink - Second Screen Companion" for Caves of Qud, tested by its
author on an AYN Thor with DroidDeck.

- **How it talks to the game:** a C# mod inside the game serves HTTP on `127.0.0.1:8765` (the page says it
  listens on 127.0.0.1 only). Requests carry an `X-QudLink` header.
- **The app:** `QudLink.apk`, sideloaded from the project's GitHub releases. `Main.java` is a single
  Activity holding a WebView that loads bundled HTML/JS; a JavaScript interface does the HTTP requests
  natively so the WebView's CORS rules don't apply. The window sets `FLAG_NOT_FOCUSABLE` ("keyboard/controller
  focus stays on Qud") and `FLAG_KEEP_SCREEN_ON`, hides the system bars, and ignores Back.
- **How it gets on the bottom screen:** the player opens it there, using the handheld's own way of starting
  an app on the second screen. Nothing DroidDeck-specific; DroidDeck yields the screen as above.
- **Also works in a PC browser** at the same address, i.e. the APK is only a nicer frame for a web page.
- **Licence:** the GitHub repository has no licence file, so its code is all rights reserved and we must not
  copy it. Nothing needs copying: loopback HTTP plus a WebView wrapper is a generic pattern, and our page
  and server are written from scratch.

## The routes compared

| Route | Works? | Build cost | Upkeep | Player installs | Risks |
|---|---|---|---|---|---|
| Terminal mode, `ap` | Yes from the session's shell; bottom screen not tried | done | none | nothing | text only, small type, typing needs the on-screen keyboard |
| Served page in an Android browser on the bottom screen | PC yes; handheld not tried | done (`ap_panel.py`) | low: stdlib Python, one file | nothing (Chrome or another browser is on the device) | the browser may take controller focus from the game; address bar and tabs use space; the player must open the URL once |
| Served page in Desktop mode's Firefox | not tried | done | none on our side | DroidDeck's desktop package (DroidDeck installs it on first use) | KDE + Firefox beside the game cost memory and CPU; frame rate needs measuring |
| Our own WebView app (QudLink pattern) | not built | small: one Activity, an icon, a signed APK | a release asset to sign and keep working across Android versions | a sideloaded APK ("install unknown apps") | sideloading puts players off; with `FLAG_NOT_FOCUSABLE` typing in the text box is not possible, so it needs a focus toggle |
| A launcher-opened window on the bottom screen (X/Wayland) | no documented way | high, depends on DroidDeck internals | breaks when DroidDeck changes | nothing | not supported by DroidDeck; their Companion API (proposal 8) may replace this |
| Archipelago's own GUI client (Kivy) in Desktop mode | not tried | medium: a second client instance, or moving the headless one | medium | nothing extra | two clients on one slot, or giving up the headless client the launcher relies on |
| DroidDeck Companion API panel | not built by DroidDeck yet | unknown | unknown | nothing | does not exist yet |

### One-screen handhelds

- The served page works in a browser on the same screen: switch with Android's recent-apps button, or use
  split screen. No new code; not tried.
- BizHawk games already have the in-game menu (`apmenu.lua`) with the room status, and RetroArch games show
  items and status as on-screen notifications (`ap_status.py`). Showing the last few messages in the BizHawk
  menu is a small follow-up.
- A dedicated swap key would need DroidDeck to bind a button to an app switch, or an emulator hotkey that
  hides the game window. Neither exists; recent apps does the job without new code.

## The prototype (tested on PC)

`build/files/ap_panel.py`, started by `launch.sh` after `ap_status.py` unless `AP_PANEL=0` is in
`settings.conf`. It writes its address to `logs/panel.url` and adds `== companion page: <url>` to
`client.log`, so `ap` and the shared logs show it.

- `GET /`: the page. `GET /api/log?from=<offset>`: new lines of `client.log` (ANSI codes and Python noise
  removed, same filter as `ap`), the status line from `status.txt`, and the room page URL from the
  launcher's `== room page:` note. The page polls once a second.
- `POST /api/send` with `{"text": ...}`: writes one line to the client's `client.in` pipe, opened
  non-blocking so a dead client gives an error instead of a hang.
- Safety: binds `127.0.0.1` only; refuses any `Host` other than `127.0.0.1`/`localhost` (DNS rebinding);
  sending needs the `X-Droidipelago: 1` header, which a page from another site cannot add without a CORS
  preflight the server never answers; `/connect`, `/disconnect` and `/exit` are refused; never talks to the
  emulator. Any other Android app on the device can still reach it, as with QudLink. That allows at worst
  hints and chat in the player's name.
- Port 38290, or the next free one up to 38299 (38281 is the local server's).
- Stops when the launcher's `.stop` file appears; the launcher also kills it with the other helpers.

Tested on PC (WSL, system Python), with a fake `client.log` and a reader on `client.in`:

- page served; log returned from the start and then incrementally; status and room link parsed;
- a send arrives in the pipe as one line (embedded newlines flattened);
- 403 without the header and with a foreign `Host`; `/connect` refused; a clear error once the client's pipe
  is gone;
- exits 0 within a second of `.stop`;
- in a browser at 640×480: lines coloured by kind, the Items/Hints filter, a typed chat line going round
  through the pipe and back into the log.

Not done yet: `05-runtime.sh` has not been rerun with it, it has not run under the bundled Python or x86
translation, and it has not been tried on a handheld. The player guide does not mention it yet; it gets a
section once the handheld test passes.

## What is needed on the handheld

On the AYN Thor, with Gareth:

1. Wireless debugging and DroidDeck's "Debugging tools" toggle on (for `tools/dd.sh`).
2. Permission to put the new `launch.sh` and `ap_panel.py` into one installed game folder (as
   `push_launcher` does), or a rebuilt `Droidipelago.zip` to install the usual way.
3. With a game running in a room:
   - Bottom screen, Android browser at `http://127.0.0.1:38290/`: does it load, does DroidDeck yield the screen,
     does the controller stay with the game, can a `!hint` be typed and sent, and does the game get the
     controller back afterwards?
   - Bottom screen, Desktop mode: Firefox at the same address, and `ap` in Konsole. Frame rate of the game
     with and without the desktop.
   - Bottom screen, Terminal mode: `ap`.
   - Sleep and wake: the page catches up by itself.
4. The results go here, and the winning route into the player guide.
