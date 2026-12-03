# Patches to meritous-ap

Applied to [FelicitusNeko/meritous-ap](https://github.com/FelicitusNeko/meritous-ap) tag `v1.4.2` with
`patch -p1` (or `git apply`), in order, before building for Debian 11. `build/04e-meritous.sh` does that for
the download. Meritous is GPL-3.0; these patches are under the same licence, and each release carries them
with the source tarballs ([docs/PC-GAMES.md](../../../docs/PC-GAMES.md)).

| Patch | What it does |
|---|---|
| `01-gcc10-labels.patch` | Debian 11's gcc 10 does not allow a declaration straight after a `case` label; adds `;` after three labels in `levelblit.c` |
| `02-gamecontroller.patch` | Gamepad support through SDL's GameController API (`src/gamecontroller.c`). An SDL event filter turns controller events into the keyboard events the game already reads, so every screen works with a pad |

Buttons (SDL's names, which go by position, Xbox-style):

| Pad | Key | In the game |
|---|---|---|
| D-pad, left stick | arrows | move, scroll the map, menus |
| A (bottom) | Space | attack (hold to charge), confirm |
| B (right) | Enter | activate (chests, shops, checkpoints), confirm |
| X (left) | C | use an artifact |
| Y (top) | Tab | map |
| Start | P | pause |
| Back / Select | Esc | quit prompt, close the map, leave the ending |
| Left shoulder | H | help |

The ending's "S for stats" has no button: S also moves down in play, so it stays keyboard-only.

Build by hand (`build/04e-meritous.sh` does the same from the pinned tarballs in `build/meritous.lock`):

```
git apply 01-gcc10-labels.patch 02-gamecontroller.patch
make meritous_linux AP_DEFINES="-DASIO_STANDALONE -std=gnu++17" \
  AP_INCLUDES="-Isrc/submodules/wswrap/include -Isrc/submodules/json/include -Isrc/submodules/websocketpp -Isrc/submodules/valijson/include -Isrc/submodules"
```

`02` could go upstream as it is; it does not depend on `01`.
