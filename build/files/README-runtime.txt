Droidipelago: Archipelago on an Android handheld, through DroidDeck
===================================================================

Droidipelago is an unofficial fan project.
It is not affiliated with, or endorsed by, the Archipelago project or DroidDeck.

Most of its code and this guide were written by an AI coding assistant, under the direction of a
human who decided what to build and tested it on real handhelds.

It is free and must stay free: it passes on other projects' emulators and tools, each under its own
licence, and some of them may not be sold. LICENSES.txt next to this file lists every part, its
licence and where its source code is. If you pass this folder on, pass on all of it.


QUICK START
-----------

  With the Droidipelago app (one-screen and two-screen handhelds alike):
    1. Install DroidDeck, open it, and let it finish its setup. Press Play once and sign in to
       Steam, then exit back to DroidDeck. (Android 14 or newer: also see step 3 of "One-time
       setup" below.)
    2. Install the Droidipelago app (Droidipelago.apk, from the releases page) and open it. If you
       are reading this, you already have the Droidipelago folder: press "Choose my Droidipelago
       folder" and pick it.
    3. Add the Droidipelago tile to DroidDeck (step 6 of "One-time setup" below).
    4. In the app, press the add button (a + in a circle) and choose the patch file from your room
       page. The app walks you through the rest: the room, the ROM, any extra file and the tracker.
    5. Press the play button next to the game in the app's Games tab (or open DroidDeck yourself)
       and open the Droidipelago tile.
  Without the app, see "One-time setup" and "Where your files go" below.

  New to Archipelago? A multiworld is one shared session: each player picks a game and its options
  (a settings file called a YAML), and Archipelago shuffles everyone's items together. It is played
  in a room, a page on archipelago.gg with an address such as archipelago.gg:12345. Your slot is
  your player name in that room. For most games the room page has a "Download Patch File" link next
  to your name: that small file turns your own copy of the game into your randomized version.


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
                          multiworld on a handheld; DS may be slow). PlayStation 2: Ratchet & Clank 2,
                          played in the ARMSX2 app (see "PlayStation 2" below). GameCube: Metroid
                          Prime, played in the Dolphin app (see "GameCube games" below).
                          Nintendo 3DS: A Link Between Worlds, and Mario & Luigi: Dream Team from a
                          mod made on a computer, played in the Azahar app (see "Nintendo 3DS"
                          below).
  PC games:               Meritous, which comes with Droidipelago (no ROM needed; see "Meritous"
                          below), and APQuest, which is part of Archipelago itself; DOOM, DOOM II,
                          Heretic, VVVVVV and Aquaria, with your own game data (see below).
  Steam games (new):      Hollow Knight and Stardew Valley, from your own Steam library in
                          DroidDeck; Droidipelago adds the Archipelago mods (see below).
                          Undertale (experimental), the Windows version, the same way, and
                          Wargroove (experimental), started through Steam.
                          New, tried for a few minutes only: One Step From Eden and Caves of
                          Qud from your Steam library, and OpenTTD (free, downloaded).
  Not yet:        other systems.
  Each game played so far, and what it needs (a particular ROM version, say), is listed at
      https://github.com/thraeg/droidipelago/blob/main/docs/COMPATIBILITY.md


ONE-TIME SETUP (about 20 minutes, mostly waiting)
-------------------------------------------------

  1. Install DroidDeck on the handheld, open it, and let it finish its own setup.
  2. In DroidDeck press Play once and sign in to Steam, then exit back to DroidDeck. You never need
     Steam again; DroidDeck downloads the part that runs PC programs through it.
  3. Android 14 or newer only: in Android's Settings > System > Developer options, turn on
     "Disable child process restrictions".
  4. Unzip the download (Droidipelago-core.zip, or one of the two others: see "Which download"
     below), or let the Droidipelago app download it for you (see "The Droidipelago app"), so the whole "Droidipelago" folder sits on the handheld. The top of
     internal storage (next to Download, DCIM, Music ...) is the easiest place to find again, but
     anywhere works, Download or an SD card included, as long as the folder stays together.
     To unzip it on the handheld itself, use Android's own Files app:
       a. Open Files, go to Download and tap the zip. It opens like a folder, with one
          folder, "Droidipelago", inside.
       b. Press and hold that "Droidipelago" folder, open the three-dot menu (top right) and choose
          "Extract to...".
       c. It offers Downloads first; pressing "Extract" there is fine. For the top of internal
          storage, first open the menu at the top left and choose your handheld's name (for example
          "AYN Thor"). Files shows nothing when it is done; it takes under a minute.
  5. Put your patch file in Droidipelago/patches and the ROM it is for in Droidipelago/roms (see
     "Where your files go" below; plus the .apworld file in Droidipelago/apworlds if it is a community
     game). Or let the Droidipelago app do it: its add button copies each file to the right place.
  6. Add the launcher to DroidDeck:
       a. In DroidDeck go to the "Desktop" tab.
       b. Press the "+" button (bottom of the screen, to the right of "Open desktop").
          A window called "Add an app" opens, with "Script" already selected at the top.
       c. Press "Choose file", open the Droidipelago folder and pick  Droidipelago.sh
       d. Press "Add".
     A tile called "Droidipelago" now appears first under "Emulators & apps" on the Desktop tab.

  That is the last time you need the Add screen. For a new game or a new multiworld, just put the new
  patch file in Droidipelago/patches (and the ROM in Droidipelago/roms if it is a different game).

  Which download: all three play the same games.
      Droidipelago-core.zip     the usual choice: has the emulators for console games
      Droidipelago-minimal.zip  the smallest: no emulators
      Droidipelago.zip          everything, with the PC games too (Meritous, VVVVVV, and the programs
                                for DOOM, Heretic and Aquaria)
  What yours leaves out is downloaded once, by itself, the first time you start a game that needs it.
  A screen shows how far it is and has a Cancel button; if it stops half way, starting the game again
  carries on from there. If the handheld will be offline when you start a new game, take
  Droidipelago.zip, or download the part ahead of time in the Droidipelago app (Settings tab,
  "Emulators and PC games"; the same screen removes ones you no longer need, and your saves stay).


PLAYING
-------

  On DroidDeck's Desktop tab, select the "Droidipelago" tile and press "Open". The very first start
  unpacks the download and takes a minute or two on a black screen; after that a game starts in
  about 30 to 45 seconds. The game opens full screen, already connected to your room. Your save is
  kept between sessions, and a copy of it is kept in Droidipelago/saves (see "Your saves" below).

  If something is missing or damaged (no patch file, a patch file or .apworld that did not download
  completely, no matching ROM, the wrong version of the ROM, no .apworld), the game does not start
  and a full-screen message says what is wrong and what to add. It stays for 90 seconds or until you
  tap the screen (time with the screen off does not count); after it, DroidDeck shows its own "The
  session ended" screen, which is expected. The same text is kept in Droidipelago/logs/<game>/launcher.log.
  If the emulator or game crashes while you play, a message says so once your saves are copied to
  Droidipelago/saves; start the game again to carry on.

  The same two buttons work in every game:
      click the right stick (R3)   open or close the menu
      click the left stick (L3)    pause / unpause

  The menu (SNES, PlayStation, Genesis, DS and N64 games show RetroArch's own menu instead, which has
  the same things):
      Resume game, Pause emulation, Save state, Load state, Reboot core, Quit game, connection status.
      Move with the D-pad, choose with A, go back with B. On Save state and Load state, press left or
      right to pick one of nine slots.
  BizHawk's own menu bar (at the top of the window) is not on a button. To put it on one, add a line
  such as  BIZ_MENU_KEYS="X1 RightTrigger"  to the game's .conf file (Droidipelago/<patch name>.conf).

  Kirby's Dream Land 3 and Yoshi's Island run in a different emulator (Snes9x), and so do Lufia II,
  A Link to the Past, EarthBound and SMZ3, which run faster in it. Their menu is different: clicking the right stick (R3) leaves full screen and shows a menu bar at the top, which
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


WHERE YOUR FILES GO
-------------------

    Droidipelago/patches/     <- 1. THE PATCH FILE from your room page. This decides everything.
    Droidipelago/roms/        <- 2. YOUR OWN GAME ROM, the one that patch file is for
    Droidipelago/apworlds/    <- 3. only for community games: that game's .apworld file
    Droidipelago/trackers/    <- optional: a PopTracker pack for your game (see "A map and item
                                 tracker" below)
    Droidipelago/saves/       <- made by Droidipelago: a copy of your saves, one folder per game
                                 (see "Your saves" below)

  1. The patch file: the source of truth
    The newest patch file in Droidipelago/patches is the game that starts: the one put there last,
    whatever date the file itself carries (Droidipelago notes when each file first appears, in
    patches/.arrived; leave that file alone). For a few seconds at the start, a screen says which game,
    which player and which folder it is. The patch file says which
    game it is, which player you are and which room to join, and therefore which ROM (and, for a
    community game, which .apworld) has to be present. To play a different game or a new multiworld,
    put its patch file in the folder; older ones can stay.
    To play an older one again, choose it under "Games" in the Droidipelago app (see
    below), or put its file name in settings.conf, as in  GAME=P3_YourName_xxxxxxxx.aptmc . That file
    then starts every time, even after you add newer ones, until you choose another or remove the line.

    To get it: on your room page on archipelago.gg, find the row with your name and tap "Download
    Patch File". You get a small file named like  P3_YourName_xxxxxxxx.aptmc  (the ending differs per
    game: .apsm, .apemerald ...). Keep the name it came with: it tells Droidipelago which room page
    belongs to it. A file your group's host sent you (named like  AP_12345_P3_YourName.aptmc ) works
    too, but then a paused room cannot be woken automatically unless you add the room page's address
    (see ROOM= under "If something goes wrong").

  2. The ROM the patch file asks for
    The original, unmodified game from your own library. The file name usually does not matter and a
    .zip is fine. It must be the exact version the game's setup guide on archipelago.gg asks for (for example
    The Minish Cap needs the European version). You can keep ROMs for many games in the folder; the one
    matching the patch file is found by itself, and if none matches, a message on screen names the game
    and version that is missing. A few games give no checksum to recognise their ROM by: for those, the
    ROM is the one file of the game's kind (a .nds file, say) that looks like that game. If there are
    several, a message on screen gives the file name to rename yours to.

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
    file: the newest of all patch files and such text files (the one put there last) is what starts.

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

  Hollow Knight and Stardew Valley: Steam games from your own library
    Droidipelago starts these from your own copy, installed by Steam inside DroidDeck, and adds the
    Archipelago mods itself: it downloads them from their projects' pages the first time (so the
    device needs the internet once), and puts them in a copy of the game of its own. Steam's install
    stays as it was, so starting the game from Steam is still the normal game.
    You need DroidDeck's Steam signed in once, and the game in your Steam library. Create a text file
    in Droidipelago/patches, for example "Hollow Knight.txt", containing:
        GAME=hollowknight
        SLOT=YourName
        SERVER=archipelago.gg:12345
    or  GAME=stardew  for Stardew Valley (plus  PASSWORD=  and  ROOM=  as above). Steam need not be
    running. The first start takes a little longer while the mods are fetched.
    If the game is not installed yet (or Hollow Knight is not on the version the mods need),
    Droidipelago asks whether to set Steam up for it (drag a finger to move the pointer onto Yes,
    then tap: DroidDeck's screen works like a touchpad). Say Yes, then open Steam once and leave it open
    until the game has downloaded (it starts by itself), close Steam and start the game file again.
    Droidipelago keeps a copy of the Steam settings it changed in
    ~/.local/share/archipelago-android/steam/steam-backup. To do it by hand instead (or with
    STEAM_SETUP=0 in settings.conf, which turns the question off), in DroidDeck's Steam:
      - install the game on internal storage;
      - in its Properties, Compatibility, choose "Linux x86 (FEX)";
      - Hollow Knight only: in Properties, Betas, choose "1.5.78.11833 - Previous version" and let
        Steam download it (the mods do not work with the newest version yet).
    Hollow Knight: start a new save, choose Archipelago, and the connection page is already filled in
    from your game file: press Start. Stardew Valley: choose New and fill in the Server (for example
    archipelago.gg:12345), Slot and Password fields at the bottom of the new-farm page; the farm
    remembers them, so after that just load it.
    Your saves are the same ones Steam's copy uses, so pick a free save slot (Hollow Knight) and your
    normal saves stay as they are; Steam Cloud may upload the new save the next time you play from
    Steam.
    The messages and the Droidipelago app's Running tab work as usual. There is no PopTracker pack for these two
    games yet; the Tracker tab's "Room" view shows the room's own tracker page.

  Undertale (experimental): a Windows game from your own Steam library
    Undertale runs under DroidDeck's Proton (its Windows version), without Steam running. Install it
    in DroidDeck's Steam on internal storage and leave its Compatibility setting as it is. Then create a
    text file in Droidipelago/patches, for example "Undertale.txt", containing:
        GAME=undertale
        SLOT=YourName
        SERVER=archipelago.gg:12345
    (plus  PASSWORD=  and  ROOM=  as above). Droidipelago makes a copy of the game with Archipelago's
    changes in it; Steam's own install stays as it was. Nothing is downloaded.
    The game first asks "What save slot?": tap OK (or press A) to keep slot 1. Archipelago's guide
    says its save files are kept apart from your normal Undertale save.
    The first start takes a little longer while DroidDeck sets up Proton for the game.

  Wargroove (experimental): a Windows game from your own Steam library, started through Steam
    Wargroove only starts from Steam itself, so Droidipelago opens DroidDeck's Steam on it and
    Archipelago's client runs beside the game. Install Wargroove in DroidDeck's Steam on internal
    storage, leave its Compatibility setting as it is, start it once from Steam to its title screen,
    and close it and Steam. Then create a text file in Droidipelago/patches, for example
    "Wargroove.txt", containing:
        GAME=wargroove
        SLOT=YourName
        SERVER=archipelago.gg:12345
    (plus  PASSWORD=  as above; a room on this device, SERVER=local, does not work for Wargroove).
    The first time, Droidipelago asks to add a launch option to Wargroove in your Steam (Steam must
    be closed for that). It only does something when you start Wargroove from Droidipelago; started
    from Steam, Wargroove is the normal game. To remove it, clear Wargroove's Launch options box in
    Steam (Properties, General).
    Then Droidipelago shows a message and Steam opens. If Steam asks which way to start Wargroove,
    choose "Play Wargroove". In the game, start the Archipelago campaign (Archipelago's guide for
    Wargroove explains it). When you quit Wargroove, Steam closes too.
    The messages, the Droidipelago app's Running tab and the tracker do not run for Wargroove yet. Its logs are in
    Droidipelago/logs/Wargroove (named after your text file).

  OpenTTD, One Step From Eden and Caves of Qud (new, experimental)
    Each was tried on an AYN Thor for a few minutes, in a room on the handheld: it joined the room,
    an item arrived and a check was sent. Long play, sleep and rooms on archipelago.gg are untried.
    Their Archipelago parts are made by other people (links in the recipes, in the runtime's recipes
    folder) and downloaded from their projects' pages the first time. You also need each game's
    .apworld from the same page to make the room; on the handheld it is not needed.
    Create a text file in Droidipelago/patches, as for the games above, with  GAME=openttd ,
    GAME=onestepfromeden  or  GAME=cavesofqud , and  SLOT=  and  SERVER= .
    OpenTTD: a free version of OpenTTD with Archipelago built in, downloaded by Droidipelago (23 MB);
      nothing to install. Your room is filled in: in the main menu, choose Archipelago, then
      Connect. It is played with the touch screen; the buttons do nothing.
    One Step From Eden and Caves of Qud: the Windows versions, from your Steam library, as Undertale
      above (Steam need not be running). Droidipelago's copy keeps its own saves and settings, so
      your saves in Steam are not touched, and the game started from Steam stays the normal game.
      That also means the first start is a new game, and these saves are not in Steam Cloud. They
      are in ~/.local/share/Steam/steamapps/compatdata, in the folder with the long number that
      launcher.log names, which takes about 1 GB.
    One Step From Eden: in the game, choose Mods, then INSTALL MODS (every time you start it, unless
      you tick "Install mods on start" there); then Options, ARCHIPELAGO, type the room's address,
      your name and the password; then CONNECT in the main menu. The mod unlocks every character in
      the saves it is used with (these are Droidipelago's own).
    Caves of Qud: the game asks once whether to allow script mods: say yes, and it restarts. The
      mod asks for the room when you make a new character. Typing needs DroidDeck's on-screen
      keyboard.

  Other PC games: with a recipe (experimental)
    A recipe is a small text file that tells Droidipelago how to start a PC game it does not know. If
    someone gave you one, or you want to write one, read README.txt in the Droidipelago/recipes folder.
    Droidipelago shows what a recipe does and asks before it uses it. Say yes only if you trust where
    it came from: a game or mod can do anything a program in DroidDeck can do.


PLAYSTATION 2: RATCHET & CLANK 2 IN ARMSX2 (EXPERIMENTAL)
---------------------------------------------------------

  PS2 games are too heavy for DroidDeck, so they run in ARMSX2, the Android PS2 emulator (install it
  from its own download page and give it your PS2 BIOS, as its guide says). Droidipelago makes the
  game disc and runs the Archipelago client, which talks to ARMSX2 while you play. Ratchet & Clank 2
  is the one played so far; another PS2 game whose patch file makes a disc and whose client talks
  to PCSX2 should start the same way, with its own patch file, .apworld and disc.

  You need:
    - the patch file from the room (.aprac2) in Droidipelago/patches, as for any game;
    - the game's .apworld in Droidipelago/apworlds (Ratchet & Clank 2 is a community game);
    - your own disc of Ratchet & Clank: Going Commando, the US release, version 1.01 (SCUS-97268),
      as a plain .iso file in Droidipelago/roms. A .chd or other compressed file will not do, and
      neither will the Greatest Hits release (version 2.00).

  Once, before your first game:
    - In ARMSX2's settings, turn PINE on (port 28011). This is how the client talks to the game.
    - In ARMSX2's achievements settings, turn RetroAchievements Hardcore mode off (or sign out of
      RetroAchievements). Hardcore mode turns PINE off as soon as a game starts.
    - Choose where the game disc goes. Normally that is the Droidipelago/patched_games/ps2 folder,
      which you then add to ARMSX2's game folders. If ARMSX2 already lists a folder of yours
      (for your other PS2 games), you can have the disc put there instead: put a line in
      Droidipelago/settings.conf with that folder's place from the top of internal storage, for example
          PS2_FOLDER=ROMs/ps2
      or its full path for a folder on an SD card, for example  PS2_FOLDER=/storage/XXXX-XXXX/ROMs/ps2 .
      The Droidipelago app's Settings tab has this setting too. If you change it later, the next start
      makes the disc again in the new folder and deletes the old one (close the game in ARMSX2
      first, or the old disc keeps its space until you do).
    - Decide how DroidDeck keeps running behind ARMSX2: in a small window each time, or always
      (see "Keep DroidDeck running behind another app" below).

  Each time:
    1. Open the Droidipelago tile as usual. The first start with a new patch file copies the disc
       with your room's changes into that folder, which takes a few minutes. The copy Droidipelago
       made for an earlier patch file is deleted then, since each one takes about 4 GB (your own
       discs are never touched).
    2. A screen then tells you the disc's name. Press Home: DroidDeck shrinks to a small window and
       keeps running; leave it open. (With Background behavior set to Never, you can skip this step.)
    3. Open ARMSX2 and start that disc from its game list. Items and checks go through while you play.
    4. To stop, close the game in ARMSX2, go back to DroidDeck, tap Stop playing on
       the Droidipelago screen and then Stop. (The controller's buttons do nothing there, so the game
       cannot be stopped by accident.)

  If items stop arriving, DroidDeck is probably paused, as it is each time the handheld has been asleep:
  go back to it, tap its play button if it shows one, press Home so that it shrinks to its small window,
  and open ARMSX2 again. If DroidDeck closes by itself just after the game starts, Android was short of
  memory: open the Droidipelago tile again.

  Your saves are ARMSX2's memory cards, as with any PS2 game in ARMSX2; Droidipelago/saves does not
  hold them.


GAMECUBE GAMES IN DOLPHIN (EXPERIMENTAL)
----------------------------------------

  GameCube games run in Dolphin, the Android GameCube emulator. Install it from Google Play or from
  Dolphin's own download page. Droidipelago runs the Archipelago client, which talks to Dolphin while
  you play. Metroid Prime and Paper Mario: The Thousand-Year Door are the ones played so far.

  Any GameCube game whose Archipelago client talks to Dolphin can be started this way. You need its patch
  file in Droidipelago/patches and, if it is a community game, its .apworld in Droidipelago/apworlds.
  The game disc for your room goes in the Droidipelago/patched_games/gamecube folder. That folder is for
  patched discs only: an original, unchanged disc belongs in Droidipelago/roms. There are two ways to
  get the room's disc:

    - Droidipelago makes it, if the game's .apworld has its own disc patcher (Metroid Prime's does). Put
      your own copy of the original disc in Droidipelago/roms, as a plain .iso file. If yours is an .rvz
      or another compressed file, Dolphin can convert it: hold your finger on the game, tap Convert
      File, and choose the format ISO. If Droidipelago cannot make the disc for a game, it says so.
    - You make it on a computer, as the game's setup guide says, and copy it into
      Droidipelago/patched_games/gamecube (make the folder if it is not there yet). Give it the same
      name as the patch file: for  AP_12345_P1_YourName.apmp1  the disc must be called
      AP_12345_P1_YourName.iso (or .rvz, which is smaller). The original disc is not needed on the
      handheld then, but the patch file still is. Droidipelago never changes or deletes this disc. The
      Wind Waker can only be played this way: its discs are made by a separate computer program.

  Once for each game, before you first play it:
    - Start the Droidipelago tile with the patch file in place. It puts a small settings file in
      Droidipelago/patched_games/gamecube, GM8E01.ini for Metroid Prime, say. The screen that then
      opens tells you its name.
    - Open Dolphin at least once, then copy that file into Dolphin's GameSettings folder. Use the
      handheld's own Files app: open its menu, choose Dolphin Emulator from the list of places, and
      paste the file into GameSettings there. Most other file managers cannot open that folder.
      This file lets Droidipelago reach that one game, and turns RetroAchievements Hardcore mode off
      for it (Hardcore would block the connection). If the game's setup guide asks for special Dolphin
      settings, such as dual core off, they are in the file too. Your other games are not changed.
    - Add the Droidipelago/patched_games/gamecube folder to Dolphin's game list, with the Add Games button. If
      DroidDeck's small window covers the button, drag the window to another corner. If Dolphin
      already lists a folder of yours, you can keep the room's discs there instead: put a line in
      Droidipelago/settings.conf with that folder's place, for example
          GC_FOLDER=ROMs/gc
      or its full path for a folder on an SD card, for example  GC_FOLDER=/storage/XXXX-XXXX/ROMs/gc .
      The Droidipelago app's Settings tab has this setting too.
    - Decide how DroidDeck keeps running behind Dolphin: in a small window each time, or always
      (see "Keep DroidDeck running behind another app" below).

  Paper Mario: The Thousand-Year Door runs slower than normal while Droidipelago is connected: about
  four fifths of full speed on an AYN Thor. Walking about is much slower still if the room was made
  with the game's "multiplayer" option on, which shows other players in your game. If you can, set
      multiplayer: false
  in your YAML file before the room is made.

  Each time:
    1. Open the Droidipelago tile as usual. With a new patch file it makes the disc first, if
       it has to, which takes a minute or more and about 1.4 GB. Discs from earlier rooms stay in
       Droidipelago/patched_games/gamecube: delete them there once you are done with those rooms. Dolphin lists them
       all under the same title, so it is best to keep only the one you are playing.
    2. A screen then tells you the disc's name. Press Home: DroidDeck shrinks to a small window and
       keeps running; leave it open. (With Background behavior set to Never, you can skip this step.)
    3. Open Dolphin and start the game. Dolphin lists it by its title (Metroid Prime), not by the
       disc's file name. The screen stays black until Droidipelago connects, up to a minute. Then
       play: items and checks go through while you do. If Dolphin or DroidDeck closes by itself just
       after the game starts, Android was short of memory: start the game again, or open the
       Droidipelago tile again.
    4. To stop, close the game in Dolphin, go back to DroidDeck, tap Stop playing on
       the Droidipelago screen and then Stop. (The controller's buttons do nothing there, so the game
       cannot be stopped by accident.)

  If the screen stays black, DroidDeck is probably paused, as it is each time the handheld has been
  asleep: go back to it, tap its play button if it shows one, press Home so that it shrinks to its small
  window, and open Dolphin again. The game starts once Droidipelago connects.
  If items stop arriving, do the same. If that does not help, save in the game, close it in Dolphin and
  start it again: Droidipelago can connect only when the game starts.
  To play your own copy of the same game without Droidipelago, delete the settings file from Dolphin's
  GameSettings folder; with the file there, the game waits for Droidipelago at a black screen.

  Your saves are Dolphin's memory cards, as with any GameCube game in Dolphin; Droidipelago/saves does
  not hold them. All rooms' discs of one game use the same memory card, so saves from an earlier room
  show up in the game's menu too: start a new room in an empty slot, and do not continue an old one there.


NINTENDO 3DS: A LINK BETWEEN WORLDS IN AZAHAR (EXPERIMENTAL)
------------------------------------------------------------

  3DS games run in Azahar, the Android 3DS emulator. Install it from Google Play or from Azahar's own
  download page: version 2126 or newer. Droidipelago runs the Archipelago client, which talks to Azahar
  while you play. The 3DS games that work so far are The Legend of Zelda: A Link Between Worlds, below,
  and Mario & Luigi: Dream Team (see the next part).

  You need:
    - the patch file from the room (.apalbw) in Droidipelago/patches, and the game's .apworld in
      Droidipelago/apworlds (it is a community game). Use the .apworld the room was made with, 0.3.6 or
      newer if you can: older ones may not know how to talk to the newest Azahar.
    - your own copy of the game, the North American (USA) version, as a decrypted .3ds or .cci file. A
      .cia, an encrypted or a compressed (.zcci) copy does not work. The same file is used by Azahar and
      by Droidipelago, and it is never changed. If it is in a folder Azahar already lists, leave it there
      and name that folder in Droidipelago/settings.conf, for example
          N3DS_FOLDER=ROMs/3ds
      or its full path for a folder on an SD card, for example  N3DS_FOLDER=/storage/XXXX-XXXX/ROMs/3ds .
      Otherwise put it in Droidipelago/roms and choose that folder as Azahar's games folder.

  Once, before you first play:
    - Open Azahar. It asks you to choose a user folder: make a new folder for it in internal storage,
      named azahar, say. Droidipelago finds it by itself and puts the room's changes to the game there. If
      it says it cannot find the folder, name it in Droidipelago/settings.conf:  AZAHAR_FOLDER=azahar
    - In Azahar, open Settings, then Debug, and turn on Enable RPC Server. This is how the client talks
      to the game. Droidipelago's screen reminds you when it is off.
    - To play with the handheld's own buttons, open Settings, then Gamepad, in Azahar, tap Auto-Map
      Controller and press the button it asks for. That sets all of them.
    - Set the language to English in Azahar's system settings: this randomizer must be played in English.
    - Decide how DroidDeck keeps running behind Azahar: in a small window each time, or always
      (see "Keep DroidDeck running behind another app" below).

  Each time:
    1. Open the Droidipelago tile as usual. With a new patch file it makes the room's changes first, which
       needs about 400 MB of free space while it works.
    2. A screen then tells you what to do. Press Home: DroidDeck shrinks to a small window and keeps
       running; leave it open. If it covers the game's buttons, drag it partly off the side of the
       screen; do not close it. (With Background behavior set to Never, you can skip this step.)
    3. Open Azahar and start your own copy of the game from its list. With a new room, close Azahar
       completely first (swipe it away in the list of recent apps): it notices the room's changes only
       when it is opened afresh. If Azahar or DroidDeck closes by itself just after the game starts,
       Android was short of memory: start the game again, or open the Droidipelago tile again.
    4. For a new room, start a new file in the game. A file from another room does not work.
    5. To stop, save and close the game in Azahar, go back to DroidDeck, tap Stop playing on
       the Droidipelago screen and then Stop. (The controller's buttons do nothing there, so the game
       cannot be stopped by accident.)

  You can close the game and start it again while Droidipelago runs: it connects again by itself, and
  items that came in the meantime arrive once you are back in your saved file. If items
  stop arriving, DroidDeck is probably paused, as it is each time the handheld has been asleep: go back
  to it, tap its play button if it shows one, press Home so that it shrinks to its small window, and
  open Azahar again.

  The room's changes are a folder, 00040000000EC300, in load/mods in Azahar's user folder. While it is
  there, your copy of the game starts as the room's game. To play it without Archipelago, delete that
  folder; Droidipelago puts it back the next time you start the room. If you had changes of your own there,
  Droidipelago keeps them beside it, in a folder whose name ends in .kept1 .

  Your saves are Azahar's, as with any 3DS game; Droidipelago/saves does not hold them. All rooms, and the
  game without Archipelago, share the same three save files in the game.


NINTENDO 3DS: MARIO & LUIGI: DREAM TEAM (EXPERIMENTAL)
------------------------------------------------------

  Dream Team has no patch file. Its randomized game is made on a computer by Pi'illomizer, the game's
  randomizer, from a .bin file that the room's multiworld holds for each Dream Team player. You copy what
  it makes to the handheld, and a game file tells Droidipelago which room to join. Azahar is set up as
  for A Link Between Worlds (see "Once, before you first play" above).

  On a computer, once for each room:
    1. Get Pi'illomizer and mldt.apworld from Pi'illomizer's download page (MnL-Modding/Piillomizer on
       GitHub). The room must be made with that .apworld.
    2. Get your .bin file: AP_..._P<number>_<your name>.bin, in the multiworld's .zip (whoever made the
       room has it).
    3. Dump your own game with GodMode9 on a 3DS, as Pi'illomizer's guide tells: a folder holding RomFS
       and ExeFS (with code.bin in it). The North American (USA) and European versions work.
    4. In Pi'illomizer, click Open Dump and choose that folder, then Generate AP, and choose the .bin.
       It makes a folder named 00040000000D5A00 (00040000000D9000 for the European version) beside your
       dump, about 860 MB. If it is named 00040000000D5A00-ap0x0, that is fine too.

  On the handheld:
    - Copy that folder into Droidipelago/mods/3ds. A .zip of the folder will do too. Keep one there: when
      there are several, Droidipelago takes the one named exactly after the game, then the newest.
    - Put mldt.apworld in Droidipelago/apworlds. (mldtclient.apworld, a newer copy of its client, may go
      there too; Droidipelago then uses that one.)
    - Make a game file in Droidipelago/patches, a text file named DreamTeam.txt, say, holding:
          GAME=dreamteam
          SLOT=YourName
          SERVER=archipelago.gg:12345
      and, for a room on archipelago.gg, its page:  ROOM=https://archipelago.gg/room/xxxxxxxx
      Or make it in the companion app: "A game without a patch file", then "As a PC game", then
      Mario & Luigi: Dream Team.
    - Your own copy of the game must be in Azahar's game list, as for any 3DS game. Droidipelago does not
      read it.

  Each time, as for A Link Between Worlds above (steps 2 to 5). At the first start with a new folder,
  Droidipelago copies it into Azahar's user folder, which takes a minute or two and needs about 900 MB
  free there; after that it is copied again only when the folder in mods/3ds changes. Close Azahar
  completely before starting the game, so that it sees the new changes.

  Each room needs its own folder, made from that room's .bin: a folder from another room starts, but
  sends and receives the wrong things. When the folder in mods/3ds is the same one you played with
  another room or name, Droidipelago's screen says so. Nothing else can tell, so replace the folder
  whenever you start a new room.


YOUR SAVES
----------

  Droidipelago keeps a copy of each game's saves in your own folder, where any file manager can reach
  them:

    Droidipelago/saves/<game>/           the in-game save (the "battery save")
    Droidipelago/saves/<game>/states/    save states, if you make any

  <game> is the patch file's name without its ending, for example  P3_YourName_xxxxxxxx . The copy is
  brought up to date every 10 seconds while you play and again when the game closes. Saves of games you
  played before this folder existed appear there after your next start of any game.

  The battery save is what the game itself saves (from its own save menu or save points). Save states
  are snapshots taken from the emulator's menu; they live in states/ and only work in the same emulator.

  Quit the game before you copy a save in or out. While a game is open its emulator writes the save
  every few seconds and when it closes; a file copied in while it runs is not used until the next start.

  To back up a save, copy the game's folder from Droidipelago/saves to your PC or anywhere else.

  To move a game to another handheld, quit the game on both, then copy the game's folder from
  Droidipelago/saves on the first handheld into Droidipelago/saves on the second (replace the files
  there). The patch file, ROM and any .apworld must be in that handheld's Droidipelago folder too, and
  the patch file must be the newest one there (put there last, or chosen under Games in the Droidipelago
  app). Start the game and you continue where you left off.

  To bring in a save from elsewhere (a PC emulator, say), quit the game, then put the file in the game's
  folder with the same name as the save file already there (start the game once first if the folder is
  empty, and save in-game once so the file exists). Games that run in RetroArch or Snes9x use the
  ending .srm. The others (Game Boy, Game Boy Advance, NES and so on) run in BizHawk. On a handheld its
  save is usually named <name>.AutoSaveRAM.SaveRAM (a copy it writes every few seconds); there may be a
  <name>.SaveRAM beside it. Replace the file that is there with yours, under the same name (if both are
  there, replace <name>.SaveRAM); Droidipelago then uses it for both. (When moving a whole folder to
  another handheld, copy all the files as they are.)

  When a save you brought in replaces the handheld's own, the old one is kept inside DroidDeck, and a
  file in your folder is never deleted: if Droidipelago has to replace a save in your folder that it did
  not write itself, it first keeps the old one beside it with ".bak" at the end of its name. To use a
  .bak file, quit the game and rename it back to the save's own name (for example
  P3_YourName_xxxxxxxx.srm ).

  Saves belong to the patch file's name, not to the Droidipelago folder: two folders on one handheld
  that play the same patch file share the handheld's save, and each folder keeps its own copy.


THE DROIDIPELAGO APP, AND TWO-SCREEN HANDHELDS
----------------------------------------------

  On a handheld with a second screen (AYN Thor, Retroid Pocket Duo) the Droidipelago app shows
  the Archipelago client on the bottom screen while you play on the top one: items sent and received,
  hints, chat, whether you are connected, and buttons for !hint, !status, /missing, /received and !help,
  plus a box for typing a hint request or a chat message. "More" opens a list of the other commands,
  each with a line saying what it does; one that needs a name (like !hint_location) or cannot be
  undone (!release, !collect) is put in the box instead, so you finish it or confirm it with Send.
  !release and !collect need Send twice: the first only asks. "Room page" opens your room's page in
  your browser. With a PopTracker pack for your game, it also shows that tracker (see below).
  On any handheld, two screens or one, it also adds games, chooses which one plays next and changes the
  settings. You still start the game from its tile in DroidDeck, not from the app.

  Install it once:
    1. On the handheld, download  Droidipelago.apk  from the same releases page as
       Droidipelago.zip.
       Chrome warns that the file "might be harmful", as it does for any app from outside the Play
       Store: press "Download anyway".
    2. Open the downloaded file. If Android asks, allow installing apps from your browser or file
       manager. Android then warns about unknown apps: press "Continue", then "Install".

  Using it:
    - Open "Droidipelago" on the bottom screen, the same way you open any app there. The
      first time, it asks for your Droidipelago folder: press "Choose my Droidipelago folder", open
      the Droidipelago folder (the one with Droidipelago.sh in it) in Android's folder picker, press "Use
      this folder", then "Allow". The app can then read and change that folder only. If you do not have
      the folder yet, press "Download Droidipelago" instead,
      and choose which of the three downloads you want.
    - You can open it before or after starting a game: once a game is running it switches to its
      "Running" tab and shows the game by itself (until then that tab says "No game is running"). You can leave it
      open between games.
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

  Without a game: the app's other tabs (they work on one-screen handhelds too)
    While a game runs, the game's page fills the screen and the tabs are hidden: press the button with
    three lines, next to Messages and Tracker, to show them, and "Running" (or the button again) to hide
    them.
    - Games: your patch files (and game files), and which one starts the next time you open the
      Droidipelago tile. "The newest file" is the usual way; picking another one keeps it until you
      pick again. The play button (a triangle) next to a game makes it the one that plays next
      and opens DroidDeck's Desktop tab, where you open the Droidipelago tile. The pencil button next to a game shows everything it needs (room, ROM, tracker...)
      and lets you change it, the room included: its address and password, your room's page, and
      "Show items and hints", which shows the items you have received and the hints for your slot from
      the room's page on archipelago.gg (needs internet; works without starting the game). Leave the
      address empty to use the one in the patch file. The bin button deletes the game's patch file,
      after asking. Its ROM and saves stay.
    - The add button (a + in a circle) adds a game step by step: the patch file from your room's
      page, or for a game without one your slot name and the room address (it writes the small text
      file described under "Games that have no patch file"); then the .apworld file if it needs one,
      the ROM and the tracker.
    - Settings: every setting from settings.conf described in this guide, with a switch or a choice
      each, grouped by what they are about; the ones for looking into a problem are under Advanced at
      the bottom. Its top part checks for new versions and downloads or removes emulators and PC games.
    - Help: the basics in short: adding a game, starting it, the DroidDeck tile, and where to look when
      a game does not start. This guide has the rest.
    Everything is saved in plain files in the Droidipelago folder (settings.conf, and a <game>.conf
    file for a game's own room settings), so you can still change them by hand. Changes are used the
    next time a game starts.

  On a handheld with one screen: the app beside the game, or floating over it
    The app's Running tab keeps showing new items and hints while you play, as long as it is on
    the screen somewhere. Two ways to put it there:
    - Floating over the game: press the button with two overlapping squares, next to the one with
      three lines. The app shrinks to a small window on top of whatever is in front, showing only
      the newest items and hints in larger text. Tap the small window for its buttons: lines (items
      and hints), a grid (the tracker picture, for a game with a tracker), and four corners (back to
      the full app). Drag the window to any corner; pinch it to make it bigger. Drag it to the X at the
      bottom of the screen, or tap it and press X, to close it.
    - Side by side: Android's split screen. Open the list of recent apps, tap the Droidipelago
      icon above its picture, choose "Split screen" (on some handhelds "Split left" or "Open in split
      screen view"), then pick the app to share the screen with. Drag the line between the two to change their sizes.
    Good to know:
    - Float the app once the game is running, not while DroidDeck is still starting it: starting a
      game needs a lot of memory, and Android may close the small window to free some (the app is
      gone; open it again).
    - The small window stays on top of DroidDeck's game screen and of the RetroArch, Dolphin and
      Azahar apps, and keeps showing new lines there. DroidDeck can share the screen in split screen
      too.
    - Android shows only one small window at a time. For games played in another app (RetroArch,
      Dolphin, Azahar, ARMSX2), DroidDeck's own small window (see "Keep DroidDeck running behind another
      app") would be closed by the app's, which pauses DroidDeck. There, set DroidDeck's Background
      behavior to Never, or put the app beside the game in split screen instead.
    On a handheld with two screens (AYN Thor) neither is needed: the second screen does it.

  Without the app: set DroidDeck's bottom screen to Terminal and type  ap  for the same messages as
  plain text, where you can type hints and chat too.

  The bottom screen can also show DroidDeck's full desktop with a web browser, but next to a game that
  can use up the handheld's memory, and Android then closes the game. Use the app instead.

  The page the app shows is served by Droidipelago itself while a game runs, only to apps on the same
  handheld. To turn it off, put the line  AP_PANEL=0  in  Droidipelago/settings.conf .


A MAP AND ITEM TRACKER (POPTRACKER PACKS)
-----------------------------------------

  Many setup guides on archipelago.gg recommend PopTracker with a "pack" for the game: a map and item
  tracker that follows your room by itself. Droidipelago includes PopTracker. The Droidipelago
  app (see above) gets a "Tracker" button that shows it, already connected to your room and slot. There
  is nothing to set up in PopTracker itself.

  Getting the pack:
    - Usually nothing to do: Droidipelago knows where the packs for about 230 games are published (from
      the setup guides, the Archipelago wiki and the community spreadsheet). When you start a game that has no pack yet, it
      downloads that game's pack from its author's GitHub page into  Droidipelago/trackers  (the
      handheld needs internet; some packs are large, so the first time takes a little longer before
      the tracker appears). Packs are made by their own authors and are not part of
      Droidipelago. It downloads the exact version that was checked when this Droidipelago was
      made, so a pack can be a little older than its newest release. To never download, put
      TRACKER_DOWNLOAD=0  in settings.conf; for each pack's newest release instead, put
      TRACKER_DOWNLOAD=latest .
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
    - Two views, chosen with the pair of buttons right under "Tracker": "Pop" (PopTracker: the pack's
      map and items) and "Room" (your room's own tracker page on archipelago.gg: items and checks for
      any game, no pack needed, needs internet). Without a pack you get the room tracker, "Pop" is
      shown in black with a dashed outline, and the note saying so can be closed with its X. "Room"
      looks the same when Droidipelago does not know your room's page (a room that is not on a
      website such as archipelago.gg; ROOM= in settings.conf tells it).
    - With PopTracker, the left of the tracker's line has a button for each part of the pack ("All",
      "Map", "Items" and so on): a part shown on its own fills the screen. A part with tabs of its own
      (a map per region, say) has a "..." after it with a list of them, and if the one you pick has
      tabs of its own, another "..." appears after it. The picture waits for the new
      part to be ready, a second or two.
    - Tap the tracker as you would click it on a PC: tabs, map spots, items. A tap leaves the pointer
      where you tapped, so the tracker shows what it shows when the mouse rests there (a map spot's list
      of checks, for example).
    - A right click (in many packs it switches an item or a check off again): press the button with the
      mouse on it in the tracker's line, and every tap is a right click until you press it again. Or hold a finger on
      the tracker for half a second for one right click.
    - Zoom with two fingers, like a photo; then move around with one finger. "Fit" shows all of it
      again (it is greyed out while you are not zoomed in). Not zoomed in, dragging up or down scrolls inside the tracker.
    - It starts about half a minute after the game, once the game is running.
    - It updates by itself as you play (the picture every 10 seconds, at once after a tap). It joins
      the room as a tracker, so the room's other players see "tracking" next to your name. The dot in
      the tracker's line says whether PopTracker is connected to the room: green when it is, red when not.
    - PopTracker's own menu bar (loading packs, saving state, its settings) is left out: Droidipelago
      does that part. If the tracker ever looks stuck or wrong, press the round-arrow button to start it afresh.

  Settings (each on its own line in  Droidipelago/settings.conf ):
      TRACKER=0               no tracker at all
      TRACKER_LAZY=0          start the tracker with the game; normally it starts the first time you
                              open the Tracker tab (it takes some seconds then), to leave the game
                              its memory until you want the tracker
      TRACKER_DOWNLOAD=0      never download packs; use only the ones you put in Droidipelago/trackers
      TRACKER_DOWNLOAD=latest download each pack's newest release, not the version that was checked
      TRACKER_PACK=file.zip   use this pack (a file name in Droidipelago/trackers)
      TRACKER_VARIANT=name    pick one of the pack's variants (the names are in the pack's
                              manifest.json); normally the one with Archipelago auto-tracking is used
      TRACKER_SIZE=1280x760   the tracker's own window size, if a pack looks cramped or cut off
      TRACKER_IDLE=300        pause the tracker after 300 seconds (or any number) without anyone
                              looking at it, to save battery; it joins the room again when you look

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


EXPERIMENTAL: PLAY IN THE RETROARCH APP INSTEAD
-----------------------------------------------

  Games that run in RetroArch (SNES, PlayStation, Nintendo 64, Genesis, DS, Zillion, Gauntlet Legends)
  can run in the RetroArch app installed on the handheld instead of the RetroArch inside Droidipelago.
  The app runs them without x86 translation, which can be faster for Nintendo 64, DS and PlayStation.
  Droidipelago still connects to the room; it reaches the app on the handheld itself. This is new:
  so far it has been tried with one game of each of these systems on one handheld. The usual way
  stays the default.

  It needs a RetroArch nightly build from 25 March 2026 or later, or a release after 1.22.2. The
  1.22.2 release (November 2025) and older cannot be reached by other apps on Android: the game
  starts, but Droidipelago never connects to it. The nightly builds from 25 March 2026 on can, even
  though their About screen may still say 1.22.2. The nightly build is
  at buildbot.libretro.com/nightly/android/ (RetroArch_aarch64.apk for most handhelds). It
  installs over the RetroArch from retroarch.com and keeps your settings and saves. Going back to an
  older version means uninstalling first, which deletes RetroArch's settings, so keep a copy of
  Android/data/com.retroarch.aarch64/files/retroarch.cfg, made before installing the new one: the
  first time the new RetroArch starts, it adds its new settings to that file and moves your saved
  passwords (RetroAchievements and others) into a separate keychain file next to it.

  Once:
    - Install RetroArch (see above for the version), open it once, and download the game's
      core in Load Core > Download a Core (Mupen64Plus-Next for Nintendo 64, PCSX-ReARMed for
      PlayStation, Genesis Plus GX for Genesis and Zillion, melonDS DS for DS, bsnes-mercury
      Performance for SNES).
    - In RetroArch: Settings > Network > Network Commands ON, port 55355.
    - Choose it in the Droidipelago app: Settings > "Emulator for RetroArch games" for all such games,
      or a game's Edit screen > Emulator for that game only. By hand: the line  RETROARCH=android  in
      Droidipelago/settings.conf, or in the game's own .conf file.
    - DS: melonDS DS uses the BIOS files in RetroArch's system/melonDS DS folder, as usual.
  Each time:
    1. Start Droidipelago's tile as usual. Its screen says what to do next.
    2. On a handheld with one screen, press Home: DroidDeck keeps running in a small window; leave it
       open. (Or set Background behavior to Never once, and skip this step: see "Keep DroidDeck
       running behind another app" below.)
    3. Open RetroArch, Load Content, and pick the game in  Droidipelago/play/  (a game from your roms
       folder is picked there instead). The Droidipelago app has a RetroArch button at the top of
       its Running tab that does this for you.
    4. Droidipelago connects by itself once the game runs; RetroArch shows "Archipelago: connected
       to the room". To stop, close the game in RetroArch, then tap Stop playing on Droidipelago's
       screen and then Stop. (The controller's buttons do nothing there, so the game cannot be
       stopped by accident.)
  If it does not connect, Droidipelago's screen (and the app's Games tab) says so after a few
  minutes: RetroArch never answering means Network Commands is off or RetroArch is too old;
  RetroArch answering with no game running usually means the core is missing (get it in RetroArch's
  Online Updater > Core Downloader). The app also warns when the installed RetroArch is too old.
  Good to know:
    - Android pauses RetroArch whenever it is not the app in front, so keep RetroArch in front while
      you play. (On the AYN Thor, the game kept running while the second screen had the focus.)
    - RetroAchievements Hardcore mode: RetroArch switches it off for that game the first time
      Archipelago writes into the game's memory (when it connects or an item arrives), since Hardcore
      does not allow that. Achievements still unlock, as softcore.
    - Your saves stay in RetroArch's own folders. Droidipelago/saves does not follow games played this
      way, and a game started the usual way does not see them.
    - Gauntlet Legends, once: in RetroArch's Quick Menu > Core Options, set Count Per Op to 1.
    - While Network Commands is on, RetroArch takes commands (quit, load a game, change the game's
      memory) from any device on the same Wi-Fi, not only from Droidipelago. Droidipelago cannot
      change that inside the RetroArch app. Play this way on a Wi-Fi you trust, and switch Network
      Commands off again (Settings > Network) when you are not using it. Games that run in
      Droidipelago's own RetroArch and snes9x-nwa are kept to the handheld by Droidipelago.
    - If RetroArch is already open with another game, close that game first (Quick Menu > Close
      Content): sent a different game, RetroArch quits without saving.
    - When the screen turns off, everything stops, and after the screen comes back on Droidipelago
      stays paused: open DroidDeck once (tap its small window, or open the app) and it connects to
      the room again by itself. Then go back to RetroArch.


KEEP DROIDDECK RUNNING BEHIND ANOTHER APP
-----------------------------------------

  For games played in another app (ARMSX2, Dolphin, Azahar or the RetroArch app), DroidDeck still runs the
  part that is connected to the room. Normally DroidDeck pauses when another app comes to the front. While it is
  paused, no items arrive and your checks are not sent. Use one of these two ways to keep it running:

    - The small window, each time: once Droidipelago's screen says what to do next, press Home.
      DroidDeck shrinks to a small window on top of the other app. Drag it to a corner where it does
      not cover anything you need, and leave it open until you stop playing. Take care not to drop it
      on the X that appears while you drag: that closes the window and pauses DroidDeck.
    - Always, set once: set DroidDeck's "Background behavior" to "Never". Use the one on DroidDeck's
      Steam tab, not the Desktop tab: press Options under Play Steam (or swipe up), choose Session,
      then Background behavior. DroidDeck then keeps running behind any app, with no small window. It
      also keeps running with the screen off, which uses battery, and the setting applies to Steam
      games too. Stop Droidipelago when you are done playing.

  With the small window, DroidDeck also pauses when the handheld sleeps, and it stays paused after you wake
  it: the small window then says "Suspended". Open DroidDeck, tap its play button, press Home and go back
  to your game. Items that came in the meantime arrive then.

  If items stop arriving, open DroidDeck once so it carries on, then go back to your game one of these
  two ways. If DroidDeck opens on its front page instead of Droidipelago's screen, pull down Android's
  notifications and tap DroidDeck's ("Steam is running", or "Session paused" after sleep).


IF SOMETHING GOES WRONG
-----------------------

  Logs appear in  Droidipelago/logs/<game name>/  while a game runs. launcher.log is the one to read
  first, or to send to whoever is helping you. The logs of the start before are kept in the
  "previous" folder inside it, so if a start went wrong and you tried again, they are still there.

  Gauntlet Legends: the sound crackles now and then. It does for many players on a PC too, and the
  game plays normally.

  To use a room address other than the one inside the patch file, create a text file
  Droidipelago/settings.conf  containing:   SERVER=archipelago.gg:12345
  (and PASSWORD=... if the room has one). That applies to every game. For one game only, put the same
  lines in a file named after its patch file, with .conf in place of the patch file's ending: for
  P3_YourName_xxxxxxxx.aptmc that is  Droidipelago/P3_YourName_xxxxxxxx.conf . The Droidipelago app writes
  that file for you when you change a game's room under Games.

  In settings.conf and these .conf files, a value with a space, a quote or a backslash in it goes in
  single quotes:   PASSWORD='my pass'   (a ' inside it is written  '\''  ; the Droidipelago app does
  this for you). Without quotes the value ends at the first space; launcher.log then says so.
  A line that is not  NAME=value  is skipped and noted in launcher.log too.

  More settings for settings.conf, each on its own line (the Droidipelago app's Settings tab has them all):
      START_SCREEN=0          no "Starting ..." screen (the game, your slot and the folder) at the start
      WAKE_ROOM=0             never open the room's page to wake a paused room
      SNES_EMULATOR=snes9x    play SNES games in Snes9x instead of RetroArch (Final Fantasy Mystic
                              Quest runs faster that way: put it in that game's own .conf file)
      SNES_EMULATOR=retroarch play the games that normally use Snes9x in RetroArch instead. The two
                              emulators keep separate saves: if you played Lufia II, A Link to the
                              Past, EarthBound or SMZ3 in RetroArch with an older Droidipelago, put
                              this in that game's .conf file to carry on from your save there
      NATIVE_HELPERS=0        run the status line and the app's game page under x86 translation like
                              the rest, instead of on the handheld's own Python; only if the Running tab
                              or the room status stops working
      FEX_LOG=1               keep the x86 translation's own notes in the logs, for looking into a
                              crash (the logs get much longer)
      PS2_FOLDER=ROMs/ps2     where to put the PS2 game disc Droidipelago makes (see "PlayStation 2")
      GC_FOLDER=ROMs/gc       where to put the GameCube game disc Droidipelago makes (see "GameCube games")
      N3DS_FOLDER=ROMs/3ds    where your own 3DS games are, if not in Droidipelago/roms (see "Nintendo 3DS")
      AZAHAR_FOLDER=azahar    Azahar's user folder, if Droidipelago does not find it (see "Nintendo 3DS")
      RETROARCH=android       play the games that run in RetroArch in the RetroArch app instead
                              (experimental; see "Play in the RetroArch app instead")

  If DroidDeck or a game keeps closing by itself, Android may be short of memory. Close other apps and
  open the Droidipelago tile again. On AYN handhelds, some players use AynRamScript
  (https://github.com/asa07-salihg/AynRamScript), which frees memory while you play. It is a separate
  project that we have not tested, and it runs with full (root) access to your device, so read its
  instructions first.

  Before each start, Droidipelago looks at what else is running on the handheld:
    - Its own programs left running by an earlier start (for example a game DroidDeck kept in the
      background) are closed, so they do not hold memory or get in the new game's way. Only
      Droidipelago's own programs are ever closed, never yours.
    - If memory or storage space is short, it says so on screen, with what else is running (Steam, for
      example) and what to close, and asks whether to start anyway. Tap Yes or No (or press Enter / Y
      for yes, Esc / N for no). With No, close what it names and start the tile again.
  Two settings for this (not in the Droidipelago app yet), each on its own line in settings.conf:
      MIN_FREE_MEMORY_MB=700  ask only when less memory than this is free (in MB; normally 1000, and
                              2800 for Hollow Knight and Stardew Valley)
      START_CHECK=0           turn the whole check off (nothing is closed and nothing is asked)
  What it found is written at the top of launcher.log, which helps whoever looks into a slow game.

  If your patch file did not come from the room page (or you renamed it), add the room page's address
  to the same file, so a paused room can be woken:   ROOM=https://archipelago.gg/room/xxxxxxxx

  To keep the game running with the screen off or behind another app (so it never disconnects, at the
  cost of battery), set "Background behavior" to "Never". Droidipelago uses the value on DroidDeck's
  Steam tab, not the Desktop tab: on the Steam tab press Options under Play Steam (or swipe up), choose
  Session, then Background behavior. This also applies to Steam games. While Droidipelago is running you
  can change the same setting from DroidDeck's in-game menu, under Session. The Droidipelago app's Settings
  tab has a button that opens the Steam tab.

  To update, unzip the new download over your Droidipelago folder and let it replace the files that
  are already there. Your roms, patches, settings and saves are not touched, and the tile uses the new
  files by itself. Each release page has the three whole downloads and small updates:
      Droidipelago-core.zip,                  the whole thing; always works. You can switch from one to
      -minimal.zip or Droidipelago.zip        another: an emulator or PC game of the new version that
                                              is not in yours is downloaded when you next need it.
      Droidipelago-update-from-<version>.zip  much smaller, but only for when you have exactly that
                                              version. There is one for each of the last few versions.
                                              Yours is written in Droidipelago/runtime/release.txt
                                              (from the version after v0.3-test on).
  If you put the small one on another version, Droidipelago says so on screen and changes nothing:
  then get one of the whole downloads. The first start after an update unpacks only the parts that
  changed (a few seconds) and deletes the old files it no longer needs. Coming from v0.3-test or older, the first
  update has to be the full Droidipelago.zip.
  To be told when there is a newer version, put the line  UPDATE_CHECK=1  in settings.conf: when a
  game starts, Droidipelago asks GitHub for its newest release and, if yours is older, says so on the
  Droidipelago app's Running tab (and on the game screen for games in RetroArch). Nothing about you
  or your game is sent, and nothing is downloaded. It is off unless you turn it on.
  A tile added from Play.sh (versions up to v0.2-test) needs adding again once: remove it from
  DroidDeck's Desktop tab, delete Play.sh, and add Droidipelago.sh as in step 6 of ONE-TIME SETUP.
  The tile points at the folder where it was added: after moving the Droidipelago folder, remove the
  tile and add it again the same way.
