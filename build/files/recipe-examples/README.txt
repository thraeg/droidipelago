RECIPES: PC games that Droidipelago does not know yet
======================================================

Droidipelago starts a PC game from a recipe: a text file that says which game it is, what it needs and how to
start it. The games listed in the player guide have theirs built in. This folder is for yours.

USING A RECIPE SOMEONE GAVE YOU

1. Put the file (for example mygame.yaml) in this folder.
2. In Droidipelago/patches, make a text file for your room, as for the other PC games:

     SLOT=YourName
     SERVER=archipelago.gg:12345
     GAME=mygame
     CHECK=1

   GAME= is the recipe's file name without .yaml.
3. Start Droidipelago. The first time, it shows what the recipe does and asks whether to use it. Say yes only if
   you trust where it came from: a game or mod can do anything a program in DroidDeck can do.
4. Because of the CHECK=1 line, the game is made ready but not started, and the screen says what was found. When it
   says "Ready to try", take the CHECK=1 line out and start again.

For a Steam game, start the game once from Steam, to its first screen, before step 3, and close it and Steam again. Some
recipes also take a copy from another shop: the screen says so, and where to put it.

If something is wrong, the same text is in Droidipelago/logs/<your file's name>/recipe-check.txt, without your name,
your room or your password. Send it to whoever wrote the recipe.

WRITING ONE

The examples folder has commented examples (linux-game, windows-game, steam-linux-game, steam-windows-game,
steam-older-version, steam-needs-steam, steam-or-own-copy, archipelago-game) and checksfinder.yaml, a finished one. Copy the
one that fits into this folder, give it the game's name, and change it. The full guide, and a checker for your PC, are in docs/RECIPES.md at
https://github.com/thraeg/droidipelago

A file here with the same name as a built-in game replaces that game's recipe. Updates leave your files alone.
