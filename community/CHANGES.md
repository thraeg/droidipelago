# Community snapshot changes

One entry per snapshot, newest first: what moved, what was checked and on what (docs/COMMUNITY-SNAPSHOTS.md,
"Updating a snapshot"). The release notes of the Droidipelago release that ships a snapshot name it.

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
