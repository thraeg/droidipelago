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
   listens on `127.0.0.1:38290`. A full-screen button hides the browser's own bars. Tested on PC and on the
   Thor, in all three routes below, with a game running on top.
2. **The Droidipelago Companion app** (`companion/`, a release asset next to the zip): an Android app that
   shows only that page, full screen, on the bottom screen. It waits for a game and connects by itself,
   leaves the controller with the game while the player taps the page's buttons, and takes the keyboard
   only while the player types. Chosen over a browser so players do not deal with their browser's tabs,
   settings and bars. It is a sideloaded APK.
3. **Firefox in DroidDeck's bottom-screen Desktop mode** works, and the controller stays with the game, but
   KDE and Firefox beside the game cost memory and frames (measured below). On the Thor, opening Firefox
   beside a GBA game in BizHawk ran Android out of memory and it killed DroidDeck, ending the game (below).
   Not a route to offer players on an 8 GB handheld, so Droidipelago does not set it up (a desktop icon for
   it was tried and removed).
4. **Chrome on the bottom screen** works with nothing to install, but DroidDeck's panel covers it until the
   player closes that panel, and Chrome takes the controller after each touch on the page until the top
   screen is tapped.

PopTracker is workstream 4 ([TRACKERS.md](TRACKERS.md)): it runs in a screen of its own inside the game's
session and the page shows it in a Tracker tab, so it needs neither Desktop mode nor a window on the bottom
screen. The room's own web tracker works from the page's "Room page" link, in any browser with
internet access.

## What DroidDeck offers (read)

**Bottom-screen modes.** `input/SecondScreenMode.kt` lists: DroidDeck menu, keyboard + trackpad, Terminal,
Deck grips + trackpads, profile controls, dashboard, Guides, Mirror, Steam Quick Access, game art (Steam
sessions only) and Desktop. Every panel is DroidDeck's own code, drawn in an Android `Presentation`. There is
no plug-in point for another project to add a panel. DroidDeck's research document
(`docs/development/bottom-screen.md`, proposal 8) plans a "Companion API" that lets mods drive bottom-screen
pages over loopback, marked "not built". When it exists it may be the best home for this; it is worth
watching.

**Terminal mode.** A shell in the Linux runtime. The `ap` command (installed by `Droidipelago.sh`) runs there and
gives a text console for the running client. Tested on the Thor's bottom screen during a game: `ap` opens
the running game's console and shows the client's messages.

**Desktop mode.** KDE Plasma in a second guest process beside the game's session, with its own nested
Wayland compositor (`session/BottomDesktop.kt`, `tools/linuxfs/overlay/usr/local/bin/droiddeck-bottom-desktop`).
It uses the same Linux filesystem as the game, so `ap` works in its Konsole (tested on the Thor). Its package
list includes Firefox, which opens the served page (tested on the Thor). Its start script unsets the session's launch variables on purpose
("Launch requests would reach the top session's watcher"), and its Wayland socket lives in a separate
runtime folder (`.wayland-rt-bottom`) bound only into that guest. So a program started by our launcher has
no documented way to open a window on the bottom screen; the player opens things there themself. (The
desktop's folder is visible from DroidDeck's other Linux processes, so a window could probably be forced
there, but that would lean on DroidDeck internals.) Choosing another bottom-screen mode does not stop the
desktop: KDE and Firefox keep running behind the panel until the game ends.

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
| Served page in an Android browser on the bottom screen | Yes, on the Thor, in Chrome | done (`ap_panel.py`) | low: stdlib Python, one file | nothing (Chrome is on the device) | DroidDeck's panel covers the browser until the player closes it; after a touch on the page the controller drives Chrome until the player taps the top screen (the Thor can lock its controls to one screen); the player opens the URL once and Chrome keeps the tab |
| Served page in Desktop mode's Firefox | Yes, on the Thor; the controller stays with the game | done | none on our side | DroidDeck's desktop package, installed once from DroidDeck | KDE + Firefox leave little memory free and cost a few frames (below); Firefox's first run asks the player to accept Mozilla's terms; typing the address once on the on-screen keyboard |
| Our own WebView app, Droidipelago Companion (`companion/`) | Yes, on the Thor; buttons leave the controller with the game | done: one Activity, built without Gradle | a release asset, signed with the same key every time; keep it working across Android versions | a sideloaded APK ("install unknown apps") | sideloading puts some players off; DroidDeck's panel covers it until closed; typing needs two taps, then a tap on the game gives it the controller back |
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
  launcher's `== room page:` note, and whether the client is connected to the room and to the emulator
  (from the client's log; `status.txt` gives the room part when `ap_status.py` runs). The page polls once a
  second. A button asks the browser for full screen
  (browsers only allow that from a tap); Back or Esc leaves it. Inside the companion app the button is
  hidden, and the text box tells the app (`DroidipelagoCompanion.typing`) when the player starts and stops
  typing.
- `POST /api/send` with `{"text": ...}`: writes one line to the client's `client.in` pipe, opened
  non-blocking so a dead client gives an error instead of a hang.
- Safety: binds `127.0.0.1` only; refuses any `Host` other than `127.0.0.1`/`localhost` (DNS rebinding);
  sending needs the `X-Droidipelago: 1` header, which a page from another site cannot add without a CORS
  preflight the server never answers; `/connect`, `/disconnect` and `/exit` are refused; never talks to the
  emulator. Any other Android app on the device can still reach it, as with QudLink. That allows at worst
  hints and chat in the player's name.
- Port 38290. If that is taken (another app, or a previous game's server still stopping) it waits up to
  5 s for it, then takes the next free port up to 38299 (38281 is the local server's). The address is in
  `logs/panel.url` while it runs, and `GET /api/hello` answers `{"droidipelago": "companion-page", ...}`,
  so the companion app tries 38290-38299 and shows the first port that answers as Droidipelago (another
  program on 38290 is never shown). In the app, after 5 failed polls the page asks the app to look again, so it
  follows a new game to another port. The answer's `folder` is the Droidipelago folder the game was started from
  (`logs/folder.txt`, written by the launcher).
- Stops when the launcher's `.stop` file appears, or when the launcher process (its pid is passed in) is
  gone, so a launcher that was killed does not leave it holding the port; removes `panel.url` on exit.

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
- After a touch on the page the physical controller drove Chrome, not the game, until the top screen was
  tapped (checked by hand). The Thor's own setting that locks its controls to one screen avoids this.
- Sleep: screen off for 75 seconds, then on. DroidDeck showed its resume button on the top screen and the
  session stayed suspended (the page's server too) until it was tapped. Then the page caught up by itself
  with the client's reconnect, with no reload.
- Fixed from what the Thor showed: x86-translation notes (`E Failed to remap ...`, `D Hiding directory
  entry ...`) and `.apworld` manifest warnings now stay out of the page. The page now keeps following new
  lines after the browser has been frozen during sleep, unless the player has scrolled up.
- Terminal mode, `ap`: works on the bottom screen.
- Desktop mode, after installing DroidDeck's desktop package from DroidDeck and starting the game again
  (DroidDeck checks for the desktop when a session starts; it then appears in the bottom-screen picker,
  it does not start by itself):
  - `ap` in Konsole opens the running game's console.
  - Firefox's first start asks the player to accept Mozilla's terms. Then `http://127.0.0.1:38290/` opens the
    page; `/missing` and `/received` sent from it reached the client and the answers showed. Firefox shows a
    "security sandbox is disabled" bar (it runs under proot), and its window first opened partly behind
    KDE's taskbar. The page's full-screen button hides Firefox's bars and the taskbar, leaving only
    DroidDeck's own bar (newer DroidDeck builds can hide that too; 0.7.11 cannot).
  - The controller stays with the game while the page is used (checked by hand): the bottom screen is
    DroidDeck's own panel, not another app.
  - Text typed in over adb reached Firefox as one key held down, then not at all; typing on the device
    works. This only affects testing.
- Frame rate on the top screen, from `droiddeckctl pacing` (frames that reached the panel, 20 s each), with
  the game in its intro and menus, so the scenes were similar but not identical:

  | Bottom screen | Frames a second | Off the usual timing | Memory available |
  |---|---|---|---|
  | DroidDeck menu, no desktop started (3 runs) | 59.8 - 59.9 | 2.2 - 2.3 % | 3.2 GB |
  | Desktop, nothing open | 59.9 | 3.5 % | |
  | Desktop, Firefox on its first-run pages | 50.2 | 3.9 % | 2.7 GB |
  | Desktop, Firefox with the page (2 runs) | 56.6 - 56.7 | 7.6 - 8.7 % | 85 MB free, 1.1 GB in swap |
  | Desktop, Firefox with the page full screen | 53.4 | 6.8 % | |
  | Menu shown, desktop and Firefox still running behind it (2 runs) | 56.9 - 59.9 | 7.1 - 8.4 % | 2.2 GB |

  So the desktop with the page open costs a few frames a second and roughly doubles the share of uneven
  frames in this game, and leaves little memory. A heavier game may feel it more.
- Unrelated to this work, seen in every run: the bridge logged "RetroArch stopped answering ... dropping the
  client" about a minute after the game started, and the client printed `RequestFailedError: Connection
  closed`. In one run the client then never connected to the bridge again ("Awaiting connection to
  BizHawk before authenticating" for over an hour although the bridge was listening), so it was not
  logged in to the room and `!status`/`!help` got no answer while `/missing` (answered by the client
  itself) worked. That belongs to workstream 2 (bridge in real play). Explained and fixed there (2 Dec 2026):
  `bridge/README.md`, "When RetroArch is slow or a reply goes missing".
- From that run, the page now says what is going on: its status line is worked out from the client's log
  when `ap_status.py` is not there (the Thor's runtime predates it, so the line had stayed at
  "Starting..."), and adds "waiting for the game to connect" while the client is not connected to the
  emulator. A `!` command with no answer within 6 seconds shows "No answer from the room ...". Checked on
  the Thor in the companion app.
- Then with The Minish Cap (GBA in BizHawk, no bridge) on the same Thor and in the same room: the client
  joined, the app showed "Connected to the room", and its `!status` button got the room's answer. By hand:
  the buttons (`!help` included) and typing a line with the two-tap keyboard all worked, and the controller
  stayed with the game while the app's buttons were used. Also by hand: with the app opened first and the
  game started from DroidDeck afterwards, the app showed the waiting screen and then connected by itself.

### The Droidipelago Companion app

`companion/` (see its README), built by `tools/build-companion.sh` into `dist/Droidipelago.apk`
(17 KB). Installed with adb on the Thor (signed with the debug key) and started on the bottom display:

- Before the game: "Waiting for a Droidipelago game". Once the game was running it showed the page by
  itself, full screen with no system or browser bars. As with Chrome, DroidDeck's panel covered it until
  closed with X.
- The page's `!status` button: sent, answer shown, and Android's focused display stayed the top screen, so
  the controller stays with the game.
- Typing: the first touch on the box makes the window able to take the keyboard and the box says "Tap again
  to type"; the second touch brings up the on-screen keyboard on the bottom screen (Android moves the
  keyboard only on a touch, and an app cannot move focus between screens itself). Without a second touch
  the window gives focus back after 5 seconds. `/received` typed and sent reached the client and its answer
  showed.
- The first version made the window unfocusable again right after Send, while Android still had the bottom
  screen focused. The next key press for that screen then found no window, and Android reported the app as
  not responding (an ANR, seen by hand: the keyboard also stopped coming up). Now the window stays
  focusable until the player taps the game, which Android reports to the app as "no longer the top
  activity" (on the Thor each screen keeps its own focused window, so the app is not told it lost focus).
  If the bottom screen becomes the focused one in some other way, the window becomes focusable again. In
  this sequence there was no ANR: start, tap the game, button, one tap and wait, button, two taps and type,
  Send, a key sent to the bottom screen, tap the game.
- Known limit: a key sent to the bottom screen while the game has focus and the window is unfocusable
  still makes Android report the app as not responding. A controller sends its keys to the focused screen,
  so this needs the handheld itself to route buttons to the bottom screen. Only seen with keys injected
  over adb.
- `Play.sh` (in a version since removed) wrote a "Droidipelago Companion" icon into the desktop folder and
  the application menu when the game started; it ran a script that opened the running game's `panel.url`
  in Firefox.
- Port and lifetime, tested on the Thor with The Minish Cap: with 38290 held by a listener that never
  answers (started from `adb shell`), the page server took 38291 and the app skipped 38290 and showed
  38291; after `kill -9` of the launcher the page server exited within about 3 s and removed `panel.url`;
  with 38290 free again, the next game start took 38290 and the app moved there by itself. The same cases
  were tested on PC first.
- The desktop icon, by hand on the Thor with The Minish Cap in BizHawk and the bottom-screen desktop open:
  Firefox started, then the game session ended. Android's log: memory available was about 2.3 GB of 7.2 GB
  (0.8 GB in swap) just before; as Firefox started, the low-memory killer reported "critical pressure and
  device is low on memory", killed about 15 background apps (Chrome and the keyboard among them), then
  `com.droiddeck.launcher` and its bottom-desktop process with the same reason, which ended the game.
  DroidDeck showed a short note that Android had closed it for lack of memory. The icon was removed from
  `Droidipelago.sh` after this, so players are not led into it.

Still open:

- A release signing key for the app (kept outside the repo; the same key for every release).
- Whether to mention DroidDeck's Home-button-shortcuts service, which would let DroidDeck step aside for the
  app by itself, or just tell players to close DroidDeck's panel.
- Frame rate of Desktop mode with lighter systems.
- A rebuilt `Droidipelago.zip` with this in it, and the APK on the release page. The player guide section
  ("TWO-SCREEN HANDHELDS: THE DROIDIPELAGO COMPANION APP" in `README-runtime.txt`) and a short section in
  `README.md` are written.

### Without a game: Play next, Room and Settings (workstream 10)

Since app version 0.2 (`versionCode` 2) the app has a tab bar: **Game** (the page above, unchanged, with a dot
while a game runs) and three native screens that work with no game running, on one-screen handhelds too.
While a game runs and the Game tab is shown, the tab bar is hidden so the page keeps the whole screen; the app
adds a menu button (three lines) to the page's top line, next to Messages / Tracker, that shows it, and choosing
Game hides it again. The button is put in by the app when the page has loaded (`MENU_BUTTON` in
`MainActivity.java`, calling the page bridge's `menu()`), not by `ap_panel.py`, so it works with the page of any
launcher version.

**How the app reaches the Droidipelago folder.** The folder can be anywhere (internal storage, Download, an SD
card), so the app cannot assume a path. The options were:

| Option | Permission | Verdict |
|---|---|---|
| Storage Access Framework: the player picks the folder once (`ACTION_OPEN_DOCUMENT_TREE`), the app keeps a persisted grant | none in the manifest; Android's picker asks once, for that folder only | **chosen** |
| `MANAGE_EXTERNAL_STORAGE` ("All files access") | a settings page with a warning about access to all files | too broad for three text files, and the scariest prompt Android has |
| A small helper served by the launcher | none | only works while a game runs, which is exactly when these screens are not needed |

SAF works on SD cards and in Download: Android refuses only the top of a volume and of Download as the picked
folder, and `Droidipelago` is one level below. The picker opens at `primary:Droidipelago`, where the guide
suggests unzipping. The app refuses a folder without `Droidipelago.sh` (or `patches` and `roms`) and lets go of
its grant. Files are written with mode `"wt"` (plain `"w"` does not truncate on some Android versions), and a
new `.conf` file is created as `application/octet-stream`, or Android's storage provider would append `.txt`.
The only manifest permission is still `INTERNET`.

**How the launcher picks up the choices.** Only plain files it already reads, so a player without the app can
do the same by hand:

- *Which game plays next:* `GAME=<file name>` in `settings.conf` (new). `launch.sh` reads it, by sourcing
  `settings.conf` in a subshell, before it looks for the newest file; it must be a patch file or game file in
  `patches/` (or a patch file at the top of the folder). If that file is gone, the newest one starts and
  `launcher.log` says so. The app's "The newest file (automatic)" removes the line. The trade-off: a chosen file
  keeps winning after the player adds a newer patch file; the app and the guide say so, and the choice is one
  tap to undo. No-ROM cases `settings-game-picks-older` and `settings-game-file-gone` test both paths.
- *The room:* for a patch file, `SERVER=`, `PASSWORD=` and `ROOM=` in `<game>.conf` at the top of the folder,
  which `launch.sh` already sourced after `settings.conf` (`<game>` is the patch file's name without its
  ending, with the launcher's character rules). An empty field removes the line, so the patch file's own
  address applies again. The slot is part of the patch file and is shown, not edited. For a game file (a `.txt`
  in `patches/`) the same lines are edited in the file itself, which the launcher reads with `sed`, so values are
  written unquoted there. Saving a game file changes its date, which makes it the newest file.
- *Settings:* the options in the player guide (`NOTIFY_ITEMS`, `WAKE_ROOM`, `SNES_EMULATOR`, `AP_PANEL`,
  `TRACKER`, `TRACKER_DOWNLOAD`, `TRACKER_PACK`, `TRACKER_VARIANT`, `TRACKER_SIZE`, `UPDATE_CHECK`, `FEX_LOG`),
  each with a plain label and a line of help. A value equal to the launcher's default removes its line.

The app edits these files line by line (`Conf.java`): other lines and comments stay, a key's new value goes on
the line bash would use (the last one; in a game file the first, as `head -1` does), and a value with spaces or
quotes is written in single quotes. Every save re-reads the file first, so a hand edit made meanwhile is kept.
Changes are used at the next game start; a running game is not touched.

**Hints and items with no game running.** Two ways were weighed:

- *Join the room as a text client.* The Archipelago protocol over a WebSocket, with the `TextOnly` tag: hints
  come from the data storage key `_read_hints_<team>_<slot>`, items from `ReceivedItems`, and names from the
  data package. It would also allow hint requests and chat with no game running. Android's framework has no
  WebSocket client (a hidden WebView's JavaScript `WebSocket` would do), and it needs the room's password and
  a data package per game. Not done; a good next step if players want `!hint` without starting the game.
- *Read the room's own tracker* (done). `https://<host>/api/room_status/<room id>` (public, no login) gives the
  tracker's id and the slot list; the Room tab then shows
  `https://<host>/generic_tracker/<tracker>/0/<slot>` in a WebView: items received in order, and hints for the
  slot. The room id comes from `ROOM=` or the patch file's name (as `wake_room.py` finds it); the slot number
  from the patch file's `archipelago.json`, or by name from the room's slot list. It works while the room is
  paused, and does not wake it. The API also gives the room's current port, which the tab shows.

**Right click on the tracker.** Packs switch items and checks off with a right click. The page's long press
did that, but in the app the WebView's own long press (text selection, about 500 ms) cancelled the touch
before the page's 600 ms timer. The app now turns off the WebView's long press, the page fires at 450 ms, and
the tracker's line has a "Right click" toggle: while it is on, every tap is a right click. Tested on PC in a
browser (taps and long presses with and without the toggle, through the page's refresh).

**Tested on the AYN Thor** (3 Dec 2026, debug build `org.droidipelago.companion.debug` on the bottom screen,
Droidipelago in a folder on the SD card, started from DroidDeck's tile):

- Choosing the folder: Android's picker, with the SD card's `Droidipelago` folder; no permission prompt beyond it.
- Play next: picking an older patch file (Circle of the Moon) wrote `GAME=` to `settings.conf`, and starting the
  tile played that game, with "chosen with GAME= in settings.conf" in `launcher.log`, although a newer patch
  file was in `patches/`. When the game started, the app switched to the Game tab by itself.
- Room: the address saved to `<game>.conf` (`SERVER=localhost:38281`, no `.txt` added to the name); clearing
  the field and saving removed the line. "Show the room tracker" showed the slot's received items and its
  locations from archipelago.gg, with the room's current port.
- Settings: switching "Wake a paused room" off and choosing RetroArch for SNES games wrote `WAKE_ROOM=0` and
  `SNES_EMULATOR=retroarch`; putting them back removed both lines. The tracker pack list showed the packs in
  `trackers/`.
- Tracker right click, in the Game tab's PopTracker view of a running game: a tap switched an item on, a tap
  with "Right click" on switched it off, and with the toggle off a long press switched it off as well.
- Found on the way: an Android accessibility service that covers the screen (NeoStation's, when switched on)
  takes every touch on the bottom screen, the app's included; it has to be switched off in Android's
  accessibility settings. A password field's hint was drawn in monospace; the app now keeps the normal font.

**The tracker's bar.** The line under Messages / Tracker in the Tracker view keeps its left part free, for buttons
that move around in PopTracker. On the right: a dot for PopTracker's connection to the room (green, red),
"Fit" when zoomed in, icon buttons for right click (a mouse) and restarting PopTracker (a round arrow), each
with a tooltip and an accessible name, and the choice of tracker as "Pop" and "Room", side by side right under
the Tracker button and half its width each (`lineUp()` in the page measures the button), so they read as its
two kinds. Without a PopTracker pack, Pop stays in its place, disabled, black with a dashed outline, and the
note saying why has an X that closes it until it says something else. Room does the same when no room page is
known (a room not on a WebHost, with no `ROOM=`), with the reason in its tooltip; it used to be hidden, which
left the player guessing. The "two fingers: zoom" reminder is
gone; the player guide says it.

The room's tracker page (archipelago.gg's WebHost) has its logo header fixed at the top: 110 px tall, and 220
px on a screen up to 768 px wide (its `base.css`), which is the Thor's bottom screen; it cannot be scrolled
away. The page cannot restyle a page from another site, so the frame sits in a box that cuts off that many
pixels at its top (`--cut`). If the site changes its header, this needs changing too. In the app's Room tab,
where the app owns the WebView, the header is simply hidden with a style the app adds. Tested on PC with the page in
headless Edge at the Thor's bottom-screen size.

**More commands.** The page's command buttons end with "More", a list that opens upwards over the messages:
the room's `!players`, `!remaining`, `!checked`, `!hint_location`, `!alias`, `!countdown`, `!release` and
`!collect`, and the client's `/items`, `/locations`, `/item_groups`, `/location_groups` and `/help` (the commands
of Archipelago 0.6.8, minus `!admin`, `!getitem` and the client's `/connect`, `/disconnect`, `/exit` and `/ready`,
which the launcher looks after or the page refuses). A command that needs a name, and `!countdown`, `!release` and
`!collect`, go into the text box rather than being sent, so a stray tap cannot release a world. `!release` and
`!collect` then need Send twice (the first only asks), and `ap_panel.py` refuses them from any request that does
not say they were confirmed. It is in
`ap_panel.py`, so it reaches players with the runtime, not with the app. Tested on PC in a browser (choices sent
or put in the box as listed, closed by a tap outside it).

**Focus.** The native screens have text fields, so on those tabs the window stays focusable; the player taps
the game screen to give the controller back, as after typing on the page. Back on the Game tab, the window
becomes unfocusable again once the game is the top activity, as before.
