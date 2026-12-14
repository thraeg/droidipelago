# The Droidipelago app (Companion)

Players see this app as "Droidipelago" and download it as `Droidipelago.apk`; the runtime bundle (the zip they unpack
into the `Droidipelago` folder) is `Droidipelago.zip`. Up to version 0.4 the app was called Droidipelago Companion, and
this repository still says companion for it, as does its package name.

A small Android app for the bottom screen of a two-screen handheld. Its Running tab shows the page that a running
Droidipelago game serves on the same device (`build/files/ap_panel.py`, `http://127.0.0.1:38290/`): the
Archipelago client's items, hints and chat, the room status, a link to the room's trackers, and a box for
`!hint`, chat and client commands. Its other tabs work with no game running: Games (the patch files and game
files, which one starts, and edit and delete for each), ⊕ (adding a game step by step: patch file or game file, room, .apworld, ROM, tracker, save), Settings (the
options in `settings.conf`) and Help (the basics, short; `README.txt` has the rest). Background, design and test results: [docs/SECOND-SCREEN.md](../docs/SECOND-SCREEN.md).

Droidipelago is an unofficial fan project, not affiliated with or endorsed by Archipelago or DroidDeck. Most
of its code, this app included, was written by an AI coding assistant under the direction of a human who
decided what to build and tested it on real handhelds.

## What it does

- `MainActivity.java`: the tab bar (not shown until the player has chosen or downloaded their Droidipelago
  folder; hidden on the Running tab while a game runs, shown by the menu button it adds to the page; `AddIcon.java`
  draws its ⊕), the Running tab and the window's focus. `Screens.java`: the other tabs.
  `Folder.java`: the player's Droidipelago folder through the Storage Access Framework (picked once, a
  persisted grant for that folder only). `Conf.java`: line-by-line editing of `KEY=value` files, keeping the
  player's other lines. `Game.java`: the patch files and game files, read as `launch.sh` reads them.
- `Updates.java`: "Check for new versions" (Settings) and "Automatically Download Latest Droidipelago Release" (first screen): the release list
  from GitHub, this app's newer APK handed to Android's installer, and the Droidipelago folder brought up to a
  release, or made, from `Droidipelago.zip` read in pieces (`RemoteZip.java`, `Release.java`: only the layers the
  folder lacks, carrying on after a stop). `NewGame.java`: the ⊕ tab and a game's steps (also
  the edit button on Games), copying what the player picks into `patches`, `apworlds`, `roms`, `trackers` and
  `saves`. `Roms.java`: a patch's ROM by the checksum the patch names (`RomMatch.java`), or, when it names none, by its file ending (`result_file_ending`), as the launcher looks for it. `Catalog.java`: which games
  come with Archipelago and run here, and how names are matched. Design and test notes:
  [docs/COMPANION-UX.md](../docs/COMPANION-UX.md).
- `AppLinks.java`: opening other apps (DroidDeck at a tab, settings section or tile; an app's start screen; a file
  handed to one app). Settings has "Open DroidDeck's Steam tab" for Background behavior, Help "Open DroidDeck's
  Desktop tab". What DroidDeck accepts from other apps: [docs/DROIDDECK-LINKS.md](../docs/DROIDDECK-LINKS.md).
- `AppIcon.java`: the app's icon, Sunset or Islands, chosen in Settings. Android takes the icon from the launcher
  entry, so the manifest has one `activity-alias` per icon and the app switches one on and the other off. It closes
  itself afterwards: Android closes an app whose entry goes off. A home app that shows the app's own icon rather than its
  entry's (NeoStation) always shows Sunset, and still opens the app. The entries are
  `SunsetIcon` and `IslandsIcon`, both opening `MainActivity`.
  The drawings are `icons/*.svg` (`*-mono.svg`: the one-colour layer for themed icons); the layers in `res/drawable`
  hold the same paths, so change both. Important shapes stay within 33 units of the middle of the 108-unit square,
  which every launcher shows. The drawings are Droidipelago's own and use neither Archipelago's logo nor Android's robot.
- Games writes `GAME=<file name>` to `settings.conf`; a game's room form (on its edit screen) writes `SERVER=`,
  `PASSWORD=` and `ROOM=` to `<game>.conf` (or to the game file); Settings writes the other options. The launcher reads only these plain
  files.
- On the Games, Settings, Help and ⊕ tabs the window stays focusable (they have text fields); the rules below
  are for the Running tab.
- The Running tab: one WebView of the page, with no browser or system bars. It asks ports 38290-38299 for
  `/api/hello` and shows the first that answers as Droidipelago's page (the page server takes another port
  when 38290 is busy; another program on 38290 is never shown). With no game running it says "No game is
  running" and looks again every 3 seconds (on every tab); when a game appears, the app switches to the Running tab
  unless the player is typing in one of its fields; when an open page stops answering for 5 seconds the
  page asks the app to look again, so it follows the next game.
- The game's folder: `/api/hello` names the Droidipelago folder the game was started from, and the app keeps the
  last one it saw. When that is not the app's own folder (a handheld with two Droidipelago folders, each with its
  tile), a bar under the tabs says so, since settings saved in the app do not reach that game; tapping it opens the
  folder picker at the game's folder (`Places.java`).
- Once the player has gone back to the game (Android reports that as this app no longer being the top
  activity), the window stops taking focus (`FLAG_NOT_FOCUSABLE`), so the controller stays with the game
  while the player taps the page's buttons. When the player touches the text box, the page calls
  `DroidipelagoCompanion.typing(true)`, which says whether the window could already take the keyboard; if
  not, the window becomes focusable and the page asks for a second tap, since Android moves the keyboard to
  this screen only on a touch. After Send the page calls `typing(false)`; the window stays focusable until
  the player taps the game again. Without a second tap it gives focus back after 5 seconds.
- The window is never unfocusable while its screen is the focused one: Android would then send that screen's
  key presses to the app, find no window to take them, and report the app as not responding.
- Links that leave the device (the room's page and trackers) open in the player's browser.
- Plain HTTP is allowed to `127.0.0.1` and `localhost` only (`res/xml/network.xml`). The permissions are
  `INTERNET` and `REQUEST_INSTALL_PACKAGES` (only to hand a new version of the app to Android's installer, which
  still asks the player). The room tracker is fetched over HTTPS from the room's host (`/api/room_status/<room id>`,
  then `/generic_tracker/...`); new versions from GitHub, only when the player presses "Check for new versions".
  Nothing the app reads from the player's folders (ROMs, patch files, checksums, names) is sent anywhere.

## Build

```
bash tools/build-companion.sh
bash tools/test-companion.sh [--net]      # unit tests of the parts that need no Android, on a PC
```

Uses the Android SDK's command-line tools directly (aapt2, javac, d8, zipalign, apksigner); no Gradle. It
finds Android Studio's SDK and its bundled JDK by itself, or takes `ANDROID_SDK_ROOT` and `JAVA_HOME`. The
result is `dist/Droidipelago.apk`.

Signing: set `COMPANION_KEYSTORE`, `COMPANION_KS_PASS` and `COMPANION_KS_ALIAS` in `tools/local.env` for a
release. Every release must be signed with the same key, or Android refuses to install it over the
previous one. Without them the script signs with Android's standard debug key, for testing only. A debug-key build is a separate app,
`org.droidipelago.companion.debug` labelled "Droidipelago (test)", so it installs next to the released
app; it keeps its own chosen folder. Keystores
never go in the repo.

## Install on a handheld

Copy the APK to the handheld and open it (Android asks to allow installing apps from that source), or with
adb: `adb install -r dist/Droidipelago.apk`. Start it on the bottom screen with the handheld's own
way of opening an app there; with adb: `adb shell am start --display <id> -n org.droidipelago.companion/.MainActivity` (a test build:
`org.droidipelago.companion.debug/org.droidipelago.companion.MainActivity`).

DroidDeck draws its own bottom-screen panel over other apps unless its optional "Home button shortcuts"
accessibility service is on; close the panel with its X to see the app.

## Licence

MIT, like the rest of Droidipelago's own files (`LICENSE`). It uses only the Android framework.
