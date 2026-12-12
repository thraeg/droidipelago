# Contributing to Droidipelago

Droidipelago is an unofficial fan project. It is not affiliated with or endorsed by Archipelago or DroidDeck.

**Reporting a problem:** open an issue with the "Something went wrong" form. It asks for the handheld and
Android version, the first line of `Droidipelago/runtime/release.txt` and the game's `launcher.log`. Leave out
anything private: your room's address and id, passwords, and other players' names. Never attach ROMs, BIOS
files or patch files.

**Changing the code or docs:** read [AGENTS.md](AGENTS.md) first. It is the short guide for anyone working on
the project, human or coding agent: the layout, how to build and test (`bash build/build.sh`), and the rules.
The ones that catch people out most often:

- no personal details in the repo or the download (`tools/check-private.sh`);
- nothing copyrighted: no ROMs, BIOS files, patch files from real rooms, or community `.apworld` files;
- LF line endings in every text file;
- a failure the player can hit must end in a full-screen message that says what to do;
- say which of "edited", "rebuilt", "tested on PC" and "tested on a handheld" is true for a change.

`docs/DEVELOPMENT.md` has the long-form notes. Droidipelago's own files are under the MIT licence
([LICENSE](LICENSE)); the download also carries other projects' software under their own licences
(`LICENSES.txt`).
