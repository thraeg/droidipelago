Archipelago game folder for DroidDeck
====================================

What this is
  One small folder that starts a game in Archipelago mode on an Android handheld through DroidDeck:
  your patch file for this multiworld and a launcher. The emulators and Archipelago client come from
  the shared Archipelago runtime (Archipelago-Runtime.zip), installed once per device. The game
  itself comes from your own ROM, which the launcher patches the first time you start.

One-time setup on the handheld
  1. Install DroidDeck and let it install its Linux runtime.
  2. Press Play once and sign in to Steam. DroidDeck gets its x86 Linux runtime through Steam,
     and this needs that runtime.
  3. Android 14 or newer: Developer options > turn on "Disable child process restrictions".
  4. Copy the "Droidipelago" folder from Droidipelago.zip to the top of internal storage.
  5. Put your own copy of each game you will play in  Droidipelago/roms  on internal storage.
     File names do not matter and zip files are fine; the right one is found automatically.
     (Skip this if your game folder already contains a ready-made ROM.)

Add a game (each new game or seed)
  1. Unzip the game folder somewhere on internal storage (for example Download).
  2. In DroidDeck open "Emulators & apps", choose Add, choose Script, and pick Droidipelago.sh in the folder.
  3. Start it from the library. The very first game on a device takes a minute or two to unpack
     the runtime; after that games start in about 30 seconds.

Playing
  - The game opens full screen with the Archipelago connector already running.
  - SNES games open in RetroArch; other games open in BizHawk.
  - Closing the emulator stops everything. Saves are kept between runs and survive removing the app.
  - If something is missing (your ROM, the room address), a message box says what to do.
  - If the room was asleep when you started, the game reconnects by itself within a minute once the
    room is awake (opening the room's web page wakes it).

Changing the room address without rebuilding
  Create a text file  Droidipelago/<game name>.conf  on internal storage containing, for example:
      SERVER=archipelago.gg:12345
      PASSWORD=
  It overrides the ap.conf in this folder.

If something goes wrong
  Logs are written to  Droidipelago/logs/<game name>/  on internal storage while the game runs:
  launcher.log, emuhawk.log, client.log (and server.log in solo mode).
  If BizHawk stalls while starting, the launcher restarts it once or twice by itself.
