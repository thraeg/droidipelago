# Droidipelago Companion (Android app)

A small Android app for the bottom screen of a two-screen handheld. It shows the page that a running
Droidipelago game serves on the same device (`build/files/ap_panel.py`, `http://127.0.0.1:38290/`): the
Archipelago client's items, hints and chat, the room status, a link to the room's trackers, and a box for
`!hint`, chat and client commands. Background and test results: [docs/SECOND-SCREEN.md](../docs/SECOND-SCREEN.md).

Droidipelago is an unofficial fan project, not affiliated with or endorsed by Archipelago or DroidDeck. Most
of its code, this app included, was written by an AI coding assistant under the direction of a human who
decided what to build and tested it on real handhelds.

## What it does

- One full-screen WebView of the page, with no browser or system bars. It asks ports 38290-38299 for
  `/api/hello` and shows the first that answers as Droidipelago's page (the page server takes another port
  when 38290 is busy; another program on 38290 is never shown). With no game running it shows "Waiting for
  a Droidipelago game" and looks again every 3 seconds; when an open page stops answering for 5 seconds the
  page asks the app to look again, so it follows the next game.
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
- Plain HTTP is allowed to `127.0.0.1` and `localhost` only (`res/xml/network.xml`). The only permission
  is `INTERNET`.

## Build

```
bash tools/build-companion.sh
```

Uses the Android SDK's command-line tools directly (aapt2, javac, d8, zipalign, apksigner); no Gradle. It
finds Android Studio's SDK and its bundled JDK by itself, or takes `ANDROID_SDK_ROOT` and `JAVA_HOME`. The
result is `dist/DroidipelagoCompanion.apk`.

Signing: set `COMPANION_KEYSTORE`, `COMPANION_KS_PASS` and `COMPANION_KS_ALIAS` in `tools/local.env` for a
release. Every release must be signed with the same key, or Android refuses to install it over the
previous one. Without them the script signs with Android's standard debug key, for testing only. Keystores
never go in the repo.

## Install on a handheld

Copy the APK to the handheld and open it (Android asks to allow installing apps from that source), or with
adb: `adb install -r dist/DroidipelagoCompanion.apk`. Start it on the bottom screen with the handheld's own
way of opening an app there; with adb: `adb shell am start --display <id> -n org.droidipelago.companion/.MainActivity`.

DroidDeck draws its own bottom-screen panel over other apps unless its optional "Home button shortcuts"
accessibility service is on; close the panel with its X to see the app.

## Licence

MIT, like the rest of Droidipelago's own files (`LICENSE`). It uses only the Android framework.
