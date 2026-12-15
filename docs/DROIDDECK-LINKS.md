# What the Companion can ask of DroidDeck

Notes from 7 Dec 2026, read from DroidDeck's source (github.com/Droid-Deck/DroidDeck at d6f2dcc, 7 Dec 2026;
0.7.11 was installed on the test handhelds). Paths are under `app/src/main/java/com/droiddeck/launcher/`. The
starting point was the PS2 route: a game played in a separate emulator app (ARMSX2) needs the Droidipelago
session to keep running while that app is in front, and DroidDeck pauses it unless its "Background behavior"
is Never (or the session is in picture-in-picture). See also "What another app can ask of DroidDeck" in
[CONSOLES-TUNING.md](CONSOLES-TUNING.md).

## What an ordinary app can do

| Way in | What it does | Use for Droidipelago |
|---|---|---|
| Extra `droiddeck.nav` (string) on `com.droiddeck.launcher/.FrontEndActivity` | Selects a tab or page. Read in `FrontEndActivity.readGameIntent`, also from `onNewIntent`, so it works when DroidDeck is already open, but only with `FLAG_ACTIVITY_SINGLE_TOP` as well as `NEW_TASK`: DroidDeck's open window was started through the launcher alias `.MainActivity`, and a plain `NEW_TASK` start of `.FrontEndActivity` only brings that window forward without passing the extra on (found on the Thor, 14 Dec 2026). `CLEAR_TOP` would also pass it on, but it closes a running game's `SessionActivity`, which shares the task. Values: any tab key (`steam`, `desktop`, `games`, `downloads`, `setup`, `updates`, `stores`, ..., `ui/NavTabs.kt`), `settings:<section>`, `setup:launcher`, `setup:integration`, `app:<id>` (a library game's page), and `user:script:<id>` (a Desktop-tab script's own page, with its Open button; `ui/FrontEndContent.kt`). Not documented by DroidDeck; DroidDeck uses it internally (`StoreDownloadService.EXTRA_NAV`). | **Used.** Opens the Steam tab (Background behavior) and the Desktop tab (the tile). |
| `droiddeck://settings/<section>` (VIEW) | Opens Settings at a section: `overview`, `performance`, `controller`, `glasses`, `launcher`, `developer` (`ui/SettingsIndex.kt`, `SettingsSection`), plus `storage`, `sync`, `downloads`, `decky`, `boot-movies`. An unknown section opens Overview. No values are passed. | None of these pages holds Background behavior (below). |
| `com.droiddeck.launcher.LAUNCH_GAME` (extras `app_id`, `game_source`), `droiddeck://game/<id>`, `.pcgame` files | Starts a library game. | No: the Droidipelago tile is a Desktop-tab script, not a library game. |
| VIEW on an `.exe` / `.bat` file | Runs it under Proton. | No: `.sh` is not accepted. |
| `com.droiddeck.shortcuts.RELAY` service (exported, `input/ShortcutsRelay.kt`) | Key events, a "home button released" call and window lists for the bottom screen. It answers only callers whose uid holds the package `com.droiddeck.shortcuts` (DroidDeck's own helper app, `Relay.PACKAGE`), and only while DroidDeck's Steam integration shortcuts are on. | **No.** Nothing in it starts a session, and it refuses other apps. |
| `AgentBridgeProvider`, `AgentCallReceiver` (what `droiddeckctl` uses) | Everything: script sessions, prefs get/set, state, stop, resume. | No: both require `android.permission.DUMP` (adb shell or system apps only). |

### Where Background behavior is

It is not on a Settings page. `SettingsIndex` lists it in two places only: the in-game menu (`SettingsPlace.DRAWER`,
group Session) and the "Steam or Desktop options (swipe up)" sheet (`SettingsPlace.SHEET`, tab Session).

Which value a Droidipelago session uses matters: a Desktop-tab script runs in DroidDeck's `run` mode, and
`SessionPrefs.prefMode("run")` is `steam`, so the session reads `suspendPolicy.steam` (values `auto`, `manual`,
`never`; `native` is Steam-only). The Desktop tab's swipe-up sheet edits the Desktop mode (`lxqt`), which does
**not** apply to it. So the player sets it either:

- on DroidDeck's **Steam** tab: Options under Play Steam (or swipe up), Session, Background behavior, Never (this
  also applies to Steam games); or
- while Droidipelago is running: DroidDeck's in-game menu, Session, Background behavior (the overlay edits the
  running session's mode, which maps to the same key).

No link opens the sheet itself; `droiddeck.nav=steam` gets the player to the tab, one press away. Not yet
checked: that the Steam tab's sheet shows its Session tab when Steam is not signed in (the test handheld was
signed in), and what a hidden Steam tab does with `nav=steam`.

### The tile's id

`user:script:<id>` needs the folder DroidDeck made for the tile under `/opt/droiddeck-apps/` (`runtime/UserApps.kt`
`addScript`, id from `AppImageManager.idFor`: the name given when adding it, lower-case, runs of other characters
turned into `-`, with `-2`, `-3` for repeats; "Droidipelago" gives `droidipelago`). An id DroidDeck does not have
shows its "app is gone" note, so the Companion does not guess it: it opens the Desktop tab instead. The id is
fixed when the tile is added and does not follow a later rename: on the test handheld `droidipelago` opened
the tile now called "Droidipelago sd", not the one called "Droidipelago". The launcher
could learn the id (DroidDeck runs `droiddeck-script-run /opt/droiddeck-apps/<id>`, so it is in an ancestor
process's command line) and write it where the Companion can read it; not done.

## What the Companion does now (branch `droiddeck-links`)

- `companion/src/org/droidipelago/companion/AppLinks.java`: one helper for opening other apps. An `App` (package
  and the name used in messages) plus an Intent from `droidDeckPage(nav)`, `droidDeckSettings(section)`,
  `droidDeckTile(id)`, `launch(app)` (an app's start screen) or `view(app, uri, type)` (a file or link handed to
  one app, with read permission for `content:` URIs); `open()` starts it and shows a toast when the app is
  missing or refuses. ARMSX2, Dolphin and other emulator apps are meant to be added as further `App`s using
  `launch` / `view`.
- Settings tab: a "Keep the game running behind other apps" section that explains the setting and has "Open
  DroidDeck's Steam tab".
- Help tab: "Open DroidDeck's Desktop tab" under "Starting a game".
- Built with `tools/build-companion.sh` (debug key) and `tools/test-companion.sh` passes (48; it does not cover
  `AppLinks`, which needs Android).

### Tested on a handheld (7 Dec 2026, AYN Thor, Android 13, DroidDeck 0.7.11, Steam signed in)

The debug build, opened on the top screen with DroidDeck in the background and no session running:

- "Open DroidDeck's Steam tab" brought DroidDeck to the front on the Steam tab. Its Options button (under Play
  Steam) opened the sheet; its Session tab shows Background behavior (it read Native) and Keep downloads
  running, with Picture in picture below. Nothing was changed.
- "Open DroidDeck's Desktop tab" opened the Desktop tab with the script tiles in view.
- From adb, `droiddeck.nav=user:script:droidipelago` opened that tile's page (Open, Edit, Remove), and a made-up
  id opened "That app is gone. Pick it again from Desktop."

Not tested: with a Droidipelago session running (whether DroidDeck's front end comes up over it or returns to
the session), Steam signed out, a hidden Steam tab, the Odin 2 Portal.

No `<queries>` entry was added: starting another app's activity is not limited by Android's package visibility.
Checking whether an app is installed before showing a button would need one per package.

## Draft feature request for DroidDeck (not filed)

DroidDeck has no CONTRIBUTING file; its `Build validation` workflow (`.github/workflows/authorship.yml`) checks
pull requests, so read it before offering code. Ask before filing or pushing anything.

> **Title:** Let other apps start a Desktop-tab app and ask for a session to keep running in the background
>
> I make a script app that is added on the Desktop tab (Add an app, Script). It runs a game's multiworld client
> next to an emulator, and some games are played in a separate Android emulator app, so the script's session
> has to keep running while that app is in front. A companion Android app helps players set it up. Today it can
> open DroidDeck at a tab (`droiddeck.nav`) or a settings section (`droiddeck://settings/...`), but not:
>
> 1. **Start a Desktop-tab app.** `LAUNCH_GAME` and `droiddeck://game/<id>` cover library games only. Something
>    like `droiddeck://app/script/<id>` (or `LAUNCH_GAME` with `game_source=user` and `app_id=script:<id>`) that
>    does what the tile's Open button does, with the same "another session is running, stop it?" confirmation,
>    would let a companion app offer "Play" itself. Optional string arguments passed to the script would be a
>    bonus (we pass choices through a config file today, so this is not required).
> 2. **Keep a session running behind other apps, with the player's confirmation.** Either a per-app setting on
>    a Desktop-tab app's page ("Keep running in the background": overrides Background behavior for that app's
>    sessions only), or an intent that opens a confirmation dialog ("Droidipelago Companion asks to set
>    Background behavior to Never for Steam and script sessions. Allow / Cancel"). The per-app setting is
>    better for us: today script sessions share `suspendPolicy.steam`, so the player has to change it for Steam
>    games too.
> 3. **Document `droiddeck.nav`** (or a `droiddeck://open/<tab>` link) as supported, and add a link that opens
>    the Steam / Desktop options sheet at a tab, or a Settings search for a setting by name.
>
> None of these needs other apps to read or change DroidDeck's settings silently; each ends in something the
> player sees and confirms in DroidDeck.

## Next

- Try the buttons with a session running and with Steam signed out (ask the orchestrator for a handheld first).
- Emulator apps: add `App` entries with their package names, read from the installed app (`pm list packages`),
  not guessed; see whether each accepts a disc / game file through VIEW (`AppLinks.view`).
- Optional: the launcher writes the tile id, so the Companion can open the tile's page directly.
