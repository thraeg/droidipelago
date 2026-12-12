# Patches to APDOOM

Applied to [Daivuk/apdoom](https://github.com/Daivuk/apdoom) at the commit pinned in `build/04f-apdoom.sh`
with `patch -p1`, before building for Debian 11. APDOOM is GPL (Crispy DOOM's GPL-2.0-or-later, with APCpp's
GPL-3.0); these patches are under the same licence, and each release carries them with the source tarballs.

| Patch | What it does |
|---|---|
| `01-menu-pad-buttons.patch` | In the DOOM and Heretic menus, a gamepad's A always chooses (and answers yes) and B always goes back (and answers no). A also enters a level from APDOOM's level-select screen. Crispy otherwise uses the fire and use buttons there, so with fire on the right trigger, A would go back. Play is unchanged. |

The pad settings Droidipelago starts the game with are in `build/files/recipes/doom.yaml` (and `doom2`, `heretic`).
