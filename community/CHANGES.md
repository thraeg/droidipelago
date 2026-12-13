# Community snapshot changes

One entry per snapshot, newest first: what moved, what was checked and on what (docs/COMMUNITY-SNAPSHOTS.md,
"Updating a snapshot"). The release notes of the Droidipelago release that ships a snapshot name it.

## 2026.12.12

- Steam mods: the Archipelago mods for One Step From Eden (0.1.0) and Caves of Qud (0.7.0), for the two recipes added
  with this snapshot. Each is its project's newest release; the sha256 is the one GitHub lists for the file, and the
  download was checked against it on PC.
- Checked on PC: `tools/test-recipes.py`. The mods themselves were tried on an AYN Thor on 2026-12-12 with recipes that
  differ a little from the shipped ones (docs/RECIPES-DESIGN.md, "State").

## 2026.12.11

- PopTracker packs: Devil May Cry 3 0.4.0, Pokemon Crystal 12.2.0 and Toy Story 2 4.0.2 (each released on
  2026-12-06, after the first snapshot was taken). Slay The Princess V1.0.0 is pinned now that a pack may be up to
  600 MB. 229 of 242 packs are pinned.
- `package_uid`: filled in for the six entries that had none, and Content Warning's corrected to
  `content_warning_ap`. The handheld now refuses a download whose `package_uid` is not the listed one.
- A pack that is not pinned is no longer downloaded unchecked, only with `TRACKER_DOWNLOAD=latest`.
- Checked on PC: these pins were downloaded and opened; `tools/check-community-updates.py --check`. Not tested on
  a handheld.

## 2026.12.06

First snapshot, split out of `build/files/` (where `tracker_packs.json` and `steam_mods.lock` were) into
`community/`, with its own version and its own runtime layer.

- Steam mods: unchanged from v0.5.1-test. All nine current upstream; the seven Hollow Knight files match the
  sha256 that hk-modding/modlinks gives for them.
- PopTracker packs: the list is unchanged (242 entries); every pack that has a GitHub release is now pinned to
  that release's tag, file and sha256 (packs that publish only source, to the tag's commit), as found on
  2026-12-06. Before, a handheld took whatever the latest release was. Each pinned download was checked to be a
  PopTracker pack (a `manifest.json` with a `package_uid`).
- Not pinned: the entries whose repository or release is gone, listed in docs/COMMUNITY-SNAPSHOTS.md. They
  keep the old behaviour (latest release, unchecked) until someone decides whether to drop them.
- Checked: `tools/check-community-updates.py --check`; the downloads above on PC. Not built, not tested on a
  handheld.
