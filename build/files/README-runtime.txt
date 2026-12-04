Droidipelago: Archipelago on an Android handheld, through DroidDeck
===================================================================

Droidipelago is an unofficial fan project.
It is not affiliated with, or endorsed by, the Archipelago project or DroidDeck.

Most of its code and this guide were written by an AI coding assistant, under the direction of a
human who decided what to build and tested it on real handhelds.

It is free and must stay free: it passes on other projects' emulators and tools, each under its own
licence, and some of them may not be sold. LICENSES.txt next to this file lists every part, its
licence and where its source code is. If you pass this folder on, pass on all of it.


WHAT THIS IS
------------

  Archipelago (archipelago.gg) is a multiworld randomizer: the items of several players' games are
  shuffled across all of them, so finding an item in your game may send it to someone else. For
  retro games that needs two programs running together: an emulator playing your game, and an
  Archipelago client that watches the emulator's memory and talks to your group's room.

  Those programs exist for PCs, not for Android. DroidDeck can run PC (Linux) programs on a
  handheld, so Droidipelago packs the PC emulators and the Archipelago client into one folder with a
  launcher that does the fiddly part for you: it reads your patch file, finds the matching ROM,
  builds the randomized game, starts the right emulator and client, connects them to each other and
  to your room, and keeps that connection up.

  It does not set up the multiworld itself. Choosing your game's options (your "YAML"), generating
  the multiworld and hosting the room are done on the Archipelago website as usual:
      https://archipelago.gg                 start here: setup guides, options pages, hosting
      https://archipelago.gg/games           each game's page, options and setup guide
  Follow your game's setup guide there up to the point where it says to open the patch file on a PC.
  From that point on, this folder takes over.

  Played on a handheld:   Game Boy, Game Boy Color, Game Boy Advance, NES, SNES, Nintendo 64
                          (Castlevania 64, Gauntlet Legends), PlayStation, Atari 2600
                          (Adventure), Master System (Zillion).
  Should work, untried:   Game Gear.
  Experimental:           Genesis / Mega Drive, Nintendo DS (wired up, not yet tried with a real
                          multiworld on a handheld; DS may be slow).
  PC games:               Meritous, which comes with Droidipelago (no ROM needed; see "Meritous"
                          below), and APQuest, which is part of Archipelago itself; DOOM, DOOM II,
                          Heretic, VVVVVV and Aquaria, with your own game data (see below).
  Not yet:        other systems.
  Each game played so far, and what it needs (a particular ROM version, say), is listed at
      https://github.com/thraeg/droidipelago/blob/main/docs/COMPATIBILITY.md


WHERE YOUR FILES GO
-------------------

    Droidipelago/patches/     <- 1. THE PATCH FILE from your room page. This decides everything.
    Droidipelago/roms/        <- 2. YOUR OWN GAME ROM, the one that patch file is for
    Droidipelago/apworlds/    <- 3. only for community games: that game's .apworld file
    Droidipelago/trackers/    <- optional: a PopTracker pack for your game (see "A map and item
                                 tracker" below)

  1. The patch file: the source of truth
    The newest patch file in Droidipelago/patches is the game that starts. Nothing else chooses the
    game: the patch file says which game it is, which player you are and which room to join, and
    therefore which ROM (and, for a community game, which .apworld) has to be present. To play a
    different game or a new multiworld, put its patch file in the folder; older ones can stay.

    To get it: on your room page on archipelago.gg, find the row with your name and tap "Download
    Patch File". You get a small file named like  P3_YourName_xxxxxxxx.aptmc  (the ending differs per
    game: .apsm, .apemerald ...). Keep the name it came with: it tells Droidipelago which room page
    belongs to it. A file your group's host sent you (named like  AP_12345_P3_YourName.aptmc ) works
    too, but then a paused room cannot be woken automatically unless you add the room page's address
    (see ROOM= under "If something goes wrong").

  2. The ROM the patch file asks for
    The original, unmodified game from your own library. The file name does not matter and a .zip is
    fine. It must be the exact version the game's setup guide on archipelago.gg asks for (for example
    The Minish Cap needs the European version). You can keep ROMs for many games in the folder; the one
    matching the patch file is found by itself, and if none matches, a message on screen names the game
    and version that is missing.

  3. Community games only: the .apworld file
    Games on archipelago.gg's supported list need nothing here. A community (unofficial) game needs
    its .apworld file, which whoever generated the multiworld has. If the patch file is for a game
    Droidipelago does not know, a message on screen tells you to add it.

  Games that have no patch file
    A few games (some PlayStation ones, for example) are played from the unmodified ROM and their room
    page offers no patch file. For those, create a small text file in Droidipelago/patches instead,
    with any name ending in .txt, containing these lines:
        SLOT=YourName
        SERVER=archipelago.gg:12345
        ROM=the exact file name of the game in Droidipelago/roms
        ROOM=https://archipelago.gg/room/xxxxxxxx
    SLOT is your player name in the room, SERVER the address shown on the room page, ROOM the room
    page itself (optional; it lets a paused room be woken). This file then plays the part of the patch
    file: the newest of all patch files and such text files is what starts.

  Meritous: a PC game that comes with Droidipelago
    Meritous needs no ROM: the game itself is part of Droidipelago. Its room page offers no patch
    file, so create a text file in Droidipelago/patches instead, for example "Meritous.txt",
    containing:
        GAME=meritous
        SLOT=YourName
        SERVER=archipelago.gg:12345
    (plus  PASSWORD=...  if the room has a password, and  ROOM=  as above if you like). The title
    screen says "AP Enabled"; start a new game and it joins the room by itself. Your save is kept
    under this text file's name, so for a new multiworld make a new text file with a new name.
    Buttons: D-pad or left stick to move, A to attack (hold it to charge), B to activate (chests,
    shops, checkpoints), X to use an artifact, Y for the map, Start to pause, Select for the quit
    question, L1 for help. The game's music is not included (where most of it came from, its terms
    are unclear), so the game plays without music.

  DOOM, DOOM II and Heretic: PC games that need your own game data
    Droidipelago brings the game program (APDOOM); you bring the game's data file from your own copy
    of the game (Steam, GOG or the original disks), and put it in Droidipelago/roms:
        The Ultimate DOOM:   DOOM.WAD   (the version with a fourth episode; the 1993 shareware or
                             registered three-episode DOOM.WAD is not enough)
        DOOM II:             DOOM2.WAD
        Heretic:             HERETIC.WAD
    In a Steam install they are in the game's folder (for DOOM and DOOM II also in its "base"
    folder). Then create a text file in Droidipelago/patches, for example "Doom.txt", containing:
        GAME=doom
        SLOT=YourName
        SERVER=archipelago.gg:12345
    with  GAME=doom2  or  GAME=heretic  for the other two (plus  PASSWORD=  and  ROOM=  as above).
    If your data file has another name, add a line  ROM=the file name . The game joins the room by
    itself; your progress is kept under this text file's name. Play starts on a map of the levels:
    the ones your items have unlocked can be entered with A. Each level also has a pick-up that
    takes you back to that map when you walk over it.
    Buttons: left stick to move and strike sideways, right stick to turn, right trigger (R2) to fire,
    A to use (open doors, press switches), L1 to run, X and Y for the previous and next weapon,
    Select for the map, Start for the menu (in it, A chooses and B goes back). In Heretic, B uses the selected
    item and the D-pad's left and right pick it. These buttons can be changed in the game's own menu.

  VVVVVV: a PC game that needs your own game data
    Droidipelago brings the game program (V6AP); you bring data.zip, the game's graphics and music,
    from your own copy of VVVVVV (Steam, GOG or itch.io: it is in the game's folder). Put it in
    Droidipelago/roms, or in a folder named VVVVVV inside it. Then create a text file in
    Droidipelago/patches, for example "VVVVVV.txt", containing:
        GAME=vvvvvv
        SLOT=YourName
        SERVER=archipelago.gg:12345
    (plus  PASSWORD=  and  ROOM=  as above). The game joins the room by itself; your progress is kept
    under this text file's name.
    Buttons: D-pad or left stick to move, A to flip, X to talk or use, Y for the map, R1 to restart
    from the last checkpoint, B for the pause menu (quit the game from there). Start does nothing.

  Aquaria: a PC game that needs your own game data
    Droidipelago brings the game program (the Aquaria randomizer); you bring the game's own files from
    your copy of Aquaria (Steam, GOG or Humble). Make a folder named Aquaria in Droidipelago/roms and
    copy into it the game's folders: data, gfx, mus, sfx, scripts, vox and any others (about 220 MB).
    Copy only folders, not the game's program files (on Linux "aquaria" and files ending in .so; on
    Windows files ending in .exe or .dll): they are not needed, and with a Linux program file inside
    the Droidipelago folder DroidDeck would copy the whole folder, games and all, every time it starts.
    Then create a text file in Droidipelago/patches, for example "Aquaria.txt", containing:
        GAME=aquaria
        SLOT=YourName
        SERVER=archipelago.gg:12345
    (plus  PASSWORD=  and  ROOM=  as above). If your folder has another name, add a line
    ROM=the folder name . The game joins the room by itself, and keeps a save for each room and slot.
    Buttons: left stick to aim, A to swim and to choose, B to sing or use, X to go back to Naija's
    normal form, Start for the world map, pressing the left stick in (L3) for the menu. In menus the
    stick moves a pointer slowly; touching the screen is quicker. Its "Quit Game" goes back to the
    title screen; choose Exit there to end the session. The menu's "?" shows the randomizer's own
    list of what you have found.

  APQuest: a small game that is part of Archipelago itself
    APQuest needs nothing added: it comes with Archipelago, and so with Droidipelago. Create a text
    file in Droidipelago/patches, for example "APQuest.txt", containing:
        GAME=apquest
        SLOT=YourName
        SERVER=archipelago.gg:12345
    (plus  PASSWORD=  and  ROOM=  as above). The game opens in its own window, already connected,
    with tabs along the top: "APQuest" is the game, the others are the room's messages and hints.
    Buttons: D-pad or left stick to move one square, A to act (open a chest, then A again to pick up
    what is in it; fight). Touching a square of the map walks there. Touching a tab at the top takes
    the buttons away from the game (it turns dim): touch the map to give them back. The game has no
    quit button and no button quits it: end it from DroidDeck's own menu.


ONE-TIME SETUP (about 20 minutes, mostly waiting)
-------------------------------------------------

  1. Install DroidDeck on the handheld, open it, and let it finish its own setup.
  2. In DroidDeck press Play once and sign in to Steam, then exit back to DroidDeck. You never need
     Steam again; DroidDeck downloads the part that runs PC programs through it.
  3. Android 14 or newer only: in Android's Settings > System > Developer options, turn on
     "Disable child process restrictions".
  4. Unzip Droidipelago.zip so the whole "Droidipelago" folder sits on the handheld. The top of
     internal storage (next to Download, DCIM, Music ...) is the easiest place to find again, but
     anywhere works, Download or an SD card included, as long as the folder stays together.
     To unzip it on the handheld itself, use Android's own Files app:
       a. Open Files, go to Download and tap Droidipelago.zip. It opens like a folder, with one
          folder, "Droidipelago", inside.
       b. Press and hold that "Droidipelago" folder, open the three-dot menu (top right) and choose
          "Extract to...".
       c. It offers Downloads first; pressing "Extract" there is fine. For the top of internal
          storage, first open the menu at the top left and choose your handheld's name (for example
          "AYN Thor"). Files shows nothing when it is done; it takes under a minute.
  5. Put your patch file in Droidipelago/patches and the ROM it is for in Droidipelago/roms (see
     above; plus the .apworld file in Droidipelago/apworlds if it is a community game).
  6. Add the launcher to DroidDeck:
       a. In DroidDeck go to the "Desktop" tab.
       b. Press the "+" button (bottom of the screen, to the right of "Open desktop").
          A window called "Add an app" opens, with "Script" already selected at the top.
       c. Press "Choose file", open the Droidipelago folder and pick  Droidipelago.sh
       d. Press "Add".
     A tile called "Droidipelago" now appears first under "Emulators & apps" on the Desktop tab.

  That is the last time you need the Add screen. For a new game or a new multiworld, just put the new
  patch file in Droidipelago/patches (and the ROM in Droidipelago/roms if it is a different game).


PLAYING
-------

  On DroidDeck's Desktop tab, select the "Droidipelago" tile and press "Open". The very first start
  unpacks the emulators and takes a minute or two on a black screen; after that a game starts in
  about 30 to 45 seconds. The game opens full screen, already connected to your room. Your save is
  kept between sessions.

  If something is missing or damaged (no patch file, a patch file or .apworld that did not download
  completely, no matching ROM, the wrong version of the ROM, no .apworld), the game does not start
  and a full-screen message says what is wrong and what to add. It stays for 90 seconds or until you
  tap the screen; after it, DroidDeck shows its own "The session ended" screen, which is expected.
  The same text is kept in Droidipelago/logs/<game>/launcher.log.

  The same two buttons work in every game:
      click the right stick (R3)   open or close the menu
      click the left stick (L3)    pause / unpause

  The menu (SNES, PlayStation, Genesis, DS and N64 games show RetroArch's own menu instead, which has
  the same things):
      Resume game, Pause emulation, Save state, Load state, Reboot core, Quit game, connection status.
      Move with the D-pad, choose with A, go back with B. On Save state and Load state, press left or
      right to pick one of nine slots.

  Kirby's Dream Land 3 and Yoshi's Island run in a different emulator (Snes9x), so their menu is
  different: clicking the right stick (R3) leaves full screen and shows a menu bar at the top, which
  you use by touching the screen. File has Save State, Load State (ten slots each) and Quit. Click
  the right stick again to go back to full screen. L3 pauses as usual.

  Meritous is not an emulated game and has none of this: Start pauses it, and Select asks whether to
  quit. It saves when you activate one of its save points (B). DOOM, DOOM II, Heretic, VVVVVV and
  Aquaria have no such menu either: they have their own menus (Start in DOOM and Heretic, B in VVVVVV,
  L3 in Aquaria), and quitting the game from its menu ends the session. APQuest has neither.

  The room connection looks after itself:
    - archipelago.gg pauses a room nobody has used for two hours. Droidipelago opens the room's web
      page for you, which wakes it, and connects once it is up (give it up to a minute). This needs a
      patch file downloaded from the room page, or the ROOM= setting below.
    - When the handheld's screen turns off, or you leave the game for another app, DroidDeck freezes the
      game and the room drops the connection. When you come back it reconnects within about half a
      minute, and anything sent to you in the meantime arrives then.
  The menu's status line shows whether you are connected, and to which room address. Games that run in
  RetroArch show it as a notification at the bottom of the screen instead: once the game is up, after
  the handheld wakes, every 30 seconds while the room is not connected (with how long it has been), and
  once it is connected again (with how many checks went through then). Checks you make while
  disconnected are not lost: the game keeps them and they are sent as soon as the room is back.
  RetroArch games also show a notification for every item you send, find or receive. To turn those off,
  put the line  NOTIFY_ITEMS=0  in  Droidipelago/settings.conf  (see "If something goes wrong").


TWO-SCREEN HANDHELDS: THE DROIDIPELAGO COMPANION APP
---------------------------------------------------

  On a handheld with a second screen (AYN Thor, Retroid Pocket Duo) the Droidipelago Companion app shows
  the Archipelago client on the bottom screen while you play on the top one: items sent and received,
  hints, chat, whether you are connected, and buttons for !hint, !status, /missing, /received and !help,
  plus a box for typing a hint request or a chat message. "Room page" opens your room's page in
  your browser. With a PopTracker pack for your game, it also shows that tracker (see below).

  Install it once:
    1. On the handheld, download  DroidipelagoCompanion.apk  from the same releases page as
       Droidipelago.zip.
       Chrome warns that the file "might be harmful", as it does for any app from outside the Play
       Store: press "Download anyway".
    2. Open the downloaded file. If Android asks, allow installing apps from your browser or file
       manager. Android then warns about unknown apps: press "Continue", then "Install".

  Using it:
    - Open "Droidipelago Companion" on the bottom screen, the same way you open any app there. You can
      open it before or after starting a game: until a game is running it says "Waiting for a
      Droidipelago game", then it connects by itself. You can leave it open between games.
    - During a game DroidDeck puts its own menu on the bottom screen, on top of the app. Close it with
      its X button (top left of the bottom screen) to see the app. If it shows another mode (Terminal,
      for example), press X twice.
    - Recommended on the AYN Thor: in the Thor's own control panel, lock the controls to the top screen.
      Then the controller always drives the game, whatever you tap on the bottom screen. (Without it,
      tapping the app's buttons still leaves the controller with the game, but closing DroidDeck's menu
      or typing can move it to the bottom screen; tap the game screen once to get it back.)
    - To type: tap the box once (it says "Tap again to type"), tap it again and the keyboard appears.
      Type, then press Send or Enter. Afterwards tap the game screen once to give it the controller back.
    - The top line says whether you are connected. Commands starting with ! (like !hint and !status) are
      answered by the room, so they only work while it says "Connected to the room". While it says
      "waiting for the game to connect", give it a moment. Commands starting with / are answered on the
      handheld and always work.

  Without the app: set DroidDeck's bottom screen to Terminal and type  ap  for the same messages as
  plain text, where you can type hints and chat too.

  The bottom screen can also show DroidDeck's full desktop with a web browser, but next to a game that
  can use up the handheld's memory, and Android then closes the game. Use the app instead.

  The page the app shows is served by Droidipelago itself while a game runs, only to apps on the same
  handheld. To turn it off, put the line  AP_PANEL=0  in  Droidipelago/settings.conf .


A MAP AND ITEM TRACKER (POPTRACKER PACKS)
-----------------------------------------

  Many setup guides on archipelago.gg recommend PopTracker with a "pack" for the game: a map and item
  tracker that follows your room by itself. Droidipelago includes PopTracker. The Droidipelago Companion
  app (see above) gets a "Tracker" button that shows it, already connected to your room and slot. There
  is nothing to set up in PopTracker itself.

  Getting the pack:
    - Usually nothing to do: Droidipelago knows where the packs for about 230 games are published (from
      the setup guides, the Archipelago wiki and the community spreadsheet). When you start a game that has no pack yet, it
      downloads that game's pack from its author's GitHub page into  Droidipelago/trackers  (the
      handheld needs internet; some packs are large, so the first start of a game takes a little
      longer before the tracker appears). Packs are made by their own authors and are not part of
      Droidipelago. To never download, put  TRACKER_DOWNLOAD=0  in settings.conf.
    - Or get it yourself: your game's setup guide links it (look for "PopTracker" or "tracker"). On the
      pack's download page take the .zip of the newest release; if the release offers no .zip of its
      own, take "Source code (zip)". Put the .zip in  Droidipelago/trackers  as it is; do not unpack it.
    - You can keep packs for many games there: the one made for the game you start is used. If several
      are for the same game, the newest file is used, or the one you name with  TRACKER_PACK=  (below).
      To update a pack, add the new .zip; you can delete the old one.

  Using it:
    - "Messages" and "Tracker" at the top of the app switch between the client's messages and the
      tracker. The line under them changes with what you are looking at (the message filters, or the
      tracker's buttons).
    - Two views: "PopTracker" (the pack's map and items) and "Room tracker" (your room's own tracker
      page on archipelago.gg: items and checks for any game, no pack needed, needs internet). Without a
      pack you get the room tracker.
    - Tap the tracker as you would click it on a PC: tabs, map spots, items. A tap leaves the pointer
      where you tapped, so the tracker shows what it shows when the mouse rests there (a map spot's list
      of checks, for example). Hold a finger on it for a moment for a right click.
    - Zoom with two fingers, like a photo; then move around with one finger. "Fit" shows all of it
      again. Not zoomed in, dragging up or down scrolls inside the tracker.
    - It starts about half a minute after the game, once the game is running.
    - It updates by itself as you play (the picture every 10 seconds, at once after a tap). It joins
      the room as a tracker, so the room's other players see "tracking" next to your name. The word at
      the right of the tracker's line says whether PopTracker is connected to the room ("tracking").
    - PopTracker's own menu bar (loading packs, saving state, its settings) is left out: Droidipelago
      does that part. If the tracker ever looks stuck or wrong, press "Restart" to start it afresh.

  Settings (each on its own line in  Droidipelago/settings.conf ):
      TRACKER=0               no tracker at all
      TRACKER_DOWNLOAD=0      never download packs; use only the ones you put in Droidipelago/trackers
      TRACKER_PACK=file.zip   use this pack (a file name in Droidipelago/trackers)
      TRACKER_VARIANT=name    pick one of the pack's variants (the names are in the pack's
                              manifest.json); normally the one with Archipelago auto-tracking is used
      TRACKER_SIZE=1280x760   the tracker's own window size, if a pack looks cramped or cut off

  The tracker runs on the handheld next to the game, which costs a little battery. Only games that run
  already in Droidipelago can use it: a pack does not make a game playable.


OPTIONAL: DROIDDECK CONTROLLER PROFILES
---------------------------------------

  You do not need these for the games Droidipelago runs today: their buttons are already set up, and
  the emulators keep their own button settings for each game.

  DroidDeck can turn controller buttons into keyboard keys (or a mouse, or its on-screen keyboard).
  That helps with a game that only understands a keyboard, or for typing.
    - To make one: DroidDeck's Setup > Controller, "+ New profile", then "Physical controller", and
      give each button the key it should press. Buttons you leave alone stay normal controller buttons.
    - To use it: during a game, swipe in from the right edge to open the session menu and choose it
      under "Profile".
    - It stays chosen for every game you start afterwards, Droidipelago or Steam, until you choose
      "Auto" there again. Set it back when you are done, or the next game may lose buttons.


OPTIONAL: YOUR OWN RETROARCH SETTINGS (GAMES THAT RUN IN RETROARCH)
-------------------------------------------------------------------

  If you already use RetroArch on Android, you can carry some of its look-and-feel over by copying its
  retroarch.cfg into  Droidipelago/retroarch/ . Nothing happens unless you put a file there. (In
  Android RetroArch, Settings > Directory shows where it keeps its config; often that is
  Internal storage/RetroArch/ .)

  Taken over: picture settings (smoothing, integer scaling, aspect ratio), volume, rewind, fast-forward
  and run-ahead settings, save state options, menu appearance and notifications.
  Not taken over: button mappings, shaders and overlays, folders, drivers and accounts. Android and
  this Linux RetroArch number controller buttons differently and keep files in different places, so
  those would break the game rather than help. Remap buttons once in the RetroArch menu instead
  (Quick Menu > Controls); that is remembered.


IF SOMETHING GOES WRONG
-----------------------

  Logs appear in  Droidipelago/logs/<game name>/  while a game runs. launcher.log is the one to read
  first, or to send to whoever is helping you.

  To use a room address other than the one inside the patch file, create a text file
  Droidipelago/settings.conf  containing:   SERVER=archipelago.gg:12345
  (and PASSWORD=... if the room has one).

  If your patch file did not come from the room page (or you renamed it), add the room page's address
  to the same file, so a paused room can be woken:   ROOM=https://archipelago.gg/room/xxxxxxxx

  To keep the game running with the screen off (so it never disconnects, at the cost of battery), set
  "Background behavior" to "Never" in DroidDeck's session settings.

  To update, replace Droidipelago.sh and the runtime folder in your Droidipelago folder with the ones
  from a newer download. Your roms, patches and saves are not touched, and the tile uses the new files
  by itself. A tile added from Play.sh (versions up to v0.2-test) needs adding again once: remove it
  from DroidDeck's Desktop tab, delete Play.sh, and add Droidipelago.sh as in step 6 of ONE-TIME SETUP.
  The tile points at the folder where it was added: after moving the Droidipelago folder, remove the
  tile and add it again the same way.
