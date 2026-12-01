# Second screen

Roadmap workstream 5: use the bottom screen of a two-screen handheld (AYN Thor, Retroid Pocket Duo) for the
Archipelago client and a tracker while the game runs on top, and find a fallback for one-screen handhelds.

Researched 2026-12-01 against DroidDeck `main` at `9dfbc05`. Each claim says whether it was **read** (from
source or docs), **tested on PC**, or **tested on the AYN Thor** (DroidDeck 0.7.11, Android 13; see
[Tested on the AYN Thor](#tested-on-the-ayn-thor)).

## Recommendation

1. **A web page served from the game's session** (`build/files/ap_panel.py`, started by `launch.sh`). It shows
   the client's messages (items, hints, chat, the launcher's notes), the room status line, a link to the
   room's page (where the room's trackers are), and a box that sends `!hint`, chat and client commands. It
   listens on `127.0.0.1:38290`. Tested on PC, and on the Thor in Chrome on the bottom screen while a game
   ran on top: `!status` sent from the page reached the room and the answer showed up.
2. **Show it on the bottom screen with what the player already has**: Chrome on the bottom screen (works on
   the Thor once DroidDeck's own bottom panel is closed, see below), or Firefox in DroidDeck's bottom-screen
   Desktop mode (not tried). No install needed for either.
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
gives a text console for the running client. Tested on the Thor's bottom screen during a game: `ap` opens
the running game's console and shows the client's messages.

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
DroidDeck yields that display to it and keeps the game on top. DroidDeck learns about other apps' windows
through its optional accessibility service for "Home button shortcuts" (Setup > Steam integration; package
`com.droiddeck.shortcuts`). **On the Thor without that service, DroidDeck did not yield:** Chrome opened on the
bottom display but stayed under DroidDeck's panel. Closing the panel (its X button; from Terminal or another
mode that takes two taps: back to the menu, then X again) uncovers the app underneath. Turning the service on
was not tried; it is the player's setting to change, and some banking apps refuse to run while any
accessibility service of that kind is on (DroidDeck 0.6.9 release notes).

## The QudLink example (read)

The Steam Workshop item that started this is "QudLink - Second Screen Companion" for Caves of Qud, tested by its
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
| Terminal mode, `ap` | Yes, on the Thor's bottom screen | done | none | nothing | text only; typing needs the on-screen keyboard |
| Served page in an Android browser on the bottom screen | Yes, on the Thor, in Chrome | done (`ap_panel.py`) | low: stdlib Python, one file | nothing (Chrome is on the device) | DroidDeck's panel covers the browser until the player closes it; after a tap on the page Android's focus is on the bottom screen, so the controller may stop reaching the game (not checked by hand yet); address bar uses space; the player opens the URL once and Chrome keeps the tab |
| Served page in Desktop mode's Firefox | not tried | done | none on our side | DroidDeck's desktop package (DroidDeck installs it on first use) | KDE + Firefox beside the game cost memory and CPU; frame rate needs measuring |
| Our own WebView app (QudLink pattern) | not built | small: one Activity, an icon, a signed APK | a release asset to sign and keep working across Android versions | a sideloaded APK ("install unknown apps") | sideloading puts players off; with `FLAG_NOT_FOCUSABLE` typing in the text box is not possible, so it needs a focus toggle |
| A launcher-opened window on the bottom screen (X/Wayland) | no documented way | high, depends on DroidDeck internals | breaks when DroidDeck changes | nothing | not supported by DroidDeck; their Companion API (proposal 8) may replace this |
| Archipelago's own GUI client (Kivy) in Desktop mode | not tried | medium: a second client instance, or moving the headless one | medium | nothing extra | two clients on one slot, or giving up the headless client the launcher relies on |
| DroidDeck Companion API panel | not built by DroidDeck yet | unknown | unknown | nothing | does not exist yet |

### One-screen handhelds

- The served page works in a browser on the same screen: switch with Android's recent-apps button, or use
  split screen. No new code; not tried on a one-screen handheld.
- BizHawk games already have the in-game menu (`apmenu.lua`) with the room status, and RetroArch games show
  items and status as on-screen notifications (`ap_status.py`). Showing the last few messages in the BizHawk
  menu is a small follow-up.
- A dedicated swap key would need DroidDeck to bind a button to an app switch, or an emulator hotkey that
  hides the game window. Neither exists; recent apps does the job without new code.

## The prototype (tested on PC and on the Thor)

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

`05-runtime.sh` has not been rerun with it. The player guide does not mention it yet; it gets a section
once the controller question below is settled.

## Tested on the AYN Thor

2026-12-01, AYN Thor (Android 13, DroidDeck 0.7.11), Metal Gear Solid (RetroArch through the bridge) joined
to a test room. The Thor's runtime was the first release's (commit `40afbd3`), so only the panel block was
added to its `launch.sh`, and `ap_panel.py` was copied beside it. That runtime has no `ap_status.py`, so the
page's status line stayed at "Starting...".

- `ap_panel.py` runs under the bundled Python (3.12) and x86 translation. It writes `panel.url`, and the
  launcher's `== companion page:` note reaches `client.log`.
- Android reaches it: a request from `adb shell` (the shell user, outside DroidDeck) to `127.0.0.1:38290`
  got the log back.
- Chrome started on the bottom display (`am start --display 4`) loaded the page, but stayed under
  DroidDeck's panel until that was closed with X (see "Other apps can take the bottom screen"). Then the page
  showed the client's messages and the room link, with the game running on top.
- The page's `!status` button: the line reached the client, and the room's answer appeared in the page.
- After the tap, Android's focused display was the bottom screen (Chrome). Whether the physical controller
  still drives the game then, and how the player gets it back (a tap on the top screen should do it), needs
  someone holding the device.
- Sleep: screen off for 75 seconds, then on. DroidDeck showed its resume button on the top screen and the
  session stayed suspended (the page's server too) until it was tapped. Then the page caught up by itself
  with the client's reconnect, with no reload.
- Fixed from what the Thor showed: x86-translation notes (`E Failed to remap ...`, `D Hiding directory
  entry ...`) and `.apworld` manifest warnings now stay out of the page. The page now keeps following new
  lines after the browser has been frozen during sleep, unless the player has scrolled up.
- Terminal mode, `ap`: works on the bottom screen.
- Desktop mode was not offered in the bottom-screen picker: DroidDeck's desktop package is not installed on
  this Thor. Not tried.
- Unrelated to this work, seen in both runs: the bridge logged "RetroArch stopped answering ... dropping the
  client" about a minute after the game started, and the client printed `RequestFailedError: Connection
  closed` before reconnecting. That belongs to workstream 2 (bridge in real play).

Still open:

- Controller focus with the page open on the bottom screen (by hand on the Thor).
- Whether to suggest turning on DroidDeck's Home-button-shortcuts service so it yields the screen to the
  browser, or just tell players to close DroidDeck's panel.
- Desktop mode with Firefox, and the game's frame rate beside it.
- A rebuilt `Droidipelago.zip` with this in it, then the player guide.
