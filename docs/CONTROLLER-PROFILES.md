# DroidDeck controller profiles: buttons to keys

Can DroidDeck's own controller profiles make keyboard-only games playable on a handheld, and do they help
emulated games too? Started for Meritous, which reads only the keyboard ([PC-GAMES.md](PC-GAMES.md)).

Droidipelago is an unofficial fan project, not affiliated with or endorsed by Archipelago or DroidDeck.

Everything below was **read** from DroidDeck's source and docs at `main` `4ab9635` (2 Dec 2026). Profiles
arrived in 0.7.0; the Thor runs 0.7.11. **Nothing here has been tried on a handheld yet**; the test plan is at
the end.

## Short answer

- **They do what Meritous needs.** Any physical button can send keyboard keys, and a stick or D-pad can send
  four arrow keys. Buttons left alone stay ordinary controller buttons.
- **They are global, not per game.** One profile is active for every Game-mode session: Steam games, store
  games and script sessions such as Droidipelago's. DroidDeck lists "no per-game ... control layout" among
  its own gaps. The player switches profiles by hand in the session menu.
- **Droidipelago cannot install or pick one for the player.** Profiles live in DroidDeck's private
  settings. There is no import for physical bindings, and no command from inside the Linux session.
  Droidipelago can document a profile for the player to build once in DroidDeck's editor.
- **It can ship on-screen layouts, though.** DroidDeck imports `.icp` files (the Winlator-style format) as
  on-screen touch controls, for the main or the second screen. A Meritous layout of Enter, Tab, Space, C, P
  and H on the Thor's bottom screen could ship in the download and be imported once.
- **For emulated games, in-emulator settings stay the better tool.** Droidipelago already writes BizHawk's
  and RetroArch's button settings on every start, per game and automatically (R3 opens the menu, L3 pauses).
  A DroidDeck profile cannot follow the game. It fits only things that are the same in every game: spare
  buttons sending the keyboard hotkeys every emulator already has, or a button that opens DroidDeck's
  on-screen keyboard for typing into a client.

## How the profiles work (read)

Source: `app/src/main/java/com/droiddeck/launcher/input/` (`InputProfile.kt`, `InputLibraries.kt`,
`InputProfiles.kt`, `InputLayoutFile.kt`), `docs/development/unified-input-proposal.md`,
`unified-input-validation.md`, release notes 0.7.0 and 0.7.11.

- **A profile has three parts:** the physical controller, on-screen controls on the main screen, and on-screen
  controls on the second screen. Parts can be shared between profiles.
- **Actions per control** (`InputAction`): native (the button stays a controller button, optionally remapped
  to another button), disabled, up to 8 keyboard keys pressed together, a mouse button, four directions as keys
  (for a stick or D-pad, with optional diagonals), mouse pointer, scrolling, or a DroidDeck command (menu,
  on-screen keyboard, Steam, quick access, zoom). A key action is held as long as the button is held.
- **A button given a local action no longer reaches the game as a controller button** ("R3 assigned to
  Ctrl+F does not also press the guest's R3 button"). A game that reads both the pad and the keyboard
  therefore loses whichever buttons are mapped.
- **Controls:** A, B, X, Y, L1, R1, L2, R2, L3, R3, Select, Start, Guide, the D-pad, both sticks, the Deck's
  back buttons and trackpads (L4/R4/L5/R5 exist only on controllers that have them). Extra Android keys can be
  captured per device.
- **Which profile is active:** there are two modes, Game and Desktop. Each has a default profile chosen in
  Settings > Controller, and the session menu can override the profile or any of its parts. "Game and Desktop
  remember their choices separately." A script session is not Desktop mode, so it uses the Game choice
  (`SessionActivity`: `desktop = SessionState.mode == MODE_DESKTOP`).
- **Not per game.** DroidDeck's own per-game profiles (`SelectedGameProfile`) cover Proton, FEX, components,
  environment and texture settings, not controls. `docs/development/bottom-screen.md` lists "no per-game mode,
  tab or control layout" under Gaps.
- **Storage:** Android shared preferences `input-profiles`, key `library`, as versioned JSON (layouts,
  bindings, profiles, selections). It is private to the app. With DroidDeck's debugging tools on,
  `droiddeckctl prefs get/set input-profiles library` can read and write it. That is a developer route, not
  one for players.
- **Files:** the editor imports and exports a touch layout as `.icp` JSON: `elements` with `type` BUTTON,
  D_PAD or STICK, key names such as `KEY_ENTER` and `KEY_TAB`, position, size and shape. Import makes a
  saved layout plus its key bindings for the main or second screen. Physical controller bindings have no
  file import or export.

## What it means for Droidipelago

| Use | Fit | How |
|---|---|---|
| Keyboard-only ports (Meritous) | Good, by hand | The player builds one profile in DroidDeck's editor from a table in the player guide, then picks it in the session menu while playing |
| On-screen keys on the Thor's bottom screen | Good, can ship | A `.icp` per game in the download (e.g. `Droidipelago/controls/meritous.icp`), imported once in the editor for the second screen |
| PC games with console commands or connect fields (A Hat in Time, Raft, Choo-Choo Charles, Celeste's connect screen, Hollow Knight's) | Good | A button bound to DroidDeck's on-screen keyboard command; DroidDeck's Desktop default already puts it on Select |
| Mouse-heavy PC games (shapez, Factorio) | Possible | Stick as pointer, triggers as mouse buttons, as in DroidDeck's Desktop default profile |
| Emulated games: game buttons | Poor | Already right through BizHawk's and RetroArch's own settings, which Droidipelago writes per game. A global profile would steal those buttons from every other game |
| Emulated games: shared hotkeys (save/load state, fast-forward) on spare buttons | Possible | Bind a spare button to a key both emulators already use. Needs checking against the keyboard hotkeys in the configs `launch.sh` and `launch-retroarch.sh` write *(judgement: not checked)*. The Thor has few spare buttons, since L3 and R3 already pause and open the menu |

The fact that matters most: a profile picked for Meritous stays picked for the next Game-mode session, unless
the player switches back. Whether the session-menu override lasts beyond the session is the first thing to
check on the Thor.

## A Meritous profile (proposal)

Meritous's keys come from its readme: arrows move, Space (held) charges the attack, Enter activates and
confirms, Tab shows the map, C uses an artifact while held, P pauses, H shows help, Esc quits.

| Thor control | Action |
|---|---|
| D-pad, left stick | Directions: Up, Right, Down, Left (with diagonals for the stick) |
| A | Enter |
| B | Space (hold to charge) |
| X | C |
| Y | Tab |
| Start | P |
| Select | H |
| everything else | disabled (Meritous ignores the pad anyway) |

Esc is left off on purpose: it quits the game.

An alternative that needs no profile: patch Meritous's gamepad code, which v1.4.2 leaves commented out
(`//HandleGamepad (key_held);` in `levelblit.c`) and which only knows one old joystick layout. Rewriting it
for SDL's GameController API (A, B, X, Y, D-pad, Start) is a small change that could also go upstream. With
Droidipelago building Meritous anyway, that is the better long-term fix, and it is now done
(`build/patches/meritous-ap/02-gamecontroller.patch`, tested on PC and on the Thor through DroidDeck's virtual pad; [PC-GAMES.md](PC-GAMES.md)). The
profile is the no-build route for any other keyboard-only game.

## Test plan for the Thor (not yet done; waiting for the device)

1. In DroidDeck's Settings > Controller, make a profile "Meritous" with the table above (the player's route,
   to see how long it takes and what the editor asks).
2. Start Meritous from a script session, pick the profile in the session menu, and play: walk, charge and
   attack, open an item cache (a location check, still untested), open the map.
3. Stop the session, start a BizHawk game: does the Meritous profile still apply? This decides how the player
   guide words it.
4. Import a Meritous `.icp` for the second screen and check its keys reach the game while the controller
   stays with it.
5. Optional: one spare-button hotkey (save state) in a BizHawk game and a RetroArch game.
