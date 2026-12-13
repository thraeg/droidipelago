# Community snapshots

Droidipelago leans on files that community projects publish and change on their own schedule: PopTracker packs
and the mods that make Hollow Knight and Stardew Valley Archipelago games. Until v0.5.1-test the addresses of
those files sat among the launcher's own files (`build/files/`) and moved only with a full release. This note
inventories everything community-sourced, compares ways to version it apart from Droidipelago, and describes
the design now on branch `community-snapshots` and the procedure for updating it.

Status (2026-12-06): designed and prototyped on PC. Edited and checked with `--check` and live upstream runs.
Not built (no `build.sh` run), not tested on a handheld.

## Inventory

"Community-sourced" here means made by people outside both Archipelago's own release and Droidipelago, and
pinned somewhere in this repository.

### In the snapshot (data: addresses and checksums only)

| Item | Pinned in | How it reaches the player | Upstream cadence | Licence | When it is stale |
|---|---|---|---|---|---|
| PopTracker pack list: 242 packs for 232 games, 61 of them core games | `community/tracker_packs.json` (was `build/files/`). Now: tag, file and sha256 per pack | The list is in the `community` runtime layer. A pack is downloaded on the handheld by `ap_tracker.py` from its author's GitHub release, the first time a game has none (`TRACKER_DOWNLOAD=0` turns that off). The Companion app has its own copy of the list (an APK asset) and its own download code | See "How often packs change" below: most packs release a few times a year, and some every week | 123 MIT, 7 GPL-3.0, 1 NOASSERTION, 111 none stated. Not a problem: no pack is redistributed; the list only says where each is published | The tracker misses or misplaces checks when the pack is older than the game's world. A repository that is gone means no auto-download, and the player is told to add a pack by hand |
| Hollow Knight mods: Modding API 77 (Linux), Archipelago 0.12.0, ItemChanger, MenuChanger, Benchwarp, QoL, Vasi | `community/steam_mods.lock` (was `build/files/`): version, sha256 and address | Downloaded on the handheld by `steam_mods.py` from each project's release page, checked against the sha256, and unpacked into a copy of the player's own game | Slow. The API and ItemChanger last released in Dec 2025 and Jan 2026, the Archipelago mod in Apr 2026, QoL on 19 Nov 2026, Vasi in 2021. The game is held on Steam's 1.5.78 branch, so nothing forces a change | MIT (API, Archipelago), LGPL-2.1 (ItemChanger, MenuChanger, Benchwarp), GPL-3.0 (QoL), MPL-2.0 (Vasi) | The Archipelago mod must match the Hollow Knight world in the bundled Archipelago (0.6.8). A newer mod can expect a newer world |
| Stardew Valley mods: SMAPI 4.5.2, StardewArchipelago 7.4.28 | same lock | same | SMAPI every 2 to 6 months, often right after a game patch. StardewArchipelago publishes 8.x pre-releases about weekly; 7.x is the line for Archipelago 0.6.8's world (7.4.25) | LGPL-3.0 (SMAPI). StardewArchipelago: GitHub says NOASSERTION; PC-GAMES.md reads BSD-3-Clause with a note asking to be contacted before modifying | **SMAPI is the urgent one.** The modded copy is built from the player's Steam install, which Steam updates, and a Stardew patch can need a new SMAPI. StardewArchipelago 8.x needs the 8.x world, so it moves only with an Archipelago bump |
| One Step From Eden and Caves of Qud mods: Archipelago 0.1.0 and 0.7.0 (snapshot 2026.12.12) | same lock (`ghmod`: the newest file of the project's GitHub release) | same | One Step From Eden's is a new alpha (Nov 2026); Caves of Qud's repository is archived (last release Jun 2025) | WTFPL, GPL-3.0 | Each must match its world, which the player adds as an `.apworld` (neither is in Archipelago 0.6.8). A newer mod can expect a newer world |

### Not in the snapshot

| Item | Where | Why it stays out |
|---|---|---|
| Community `.apworld` files | Not pinned anywhere. The player puts them in `Droidipelago/apworlds`, and `patch_any.py` reads the version each declares | The rule is that none is redistributed. A room needs the exact `.apworld` it was generated with, so a pin would be wrong more often than right. A future snapshot could list *where* each is published, as it does for packs, but never the files |
| PopTracker itself, snes9x-nwa, ap-soeclient (community programs built from source) | `build/poptracker.lock`, `snes9x.lock`, `soeclient.lock`; a layer each | They are compiled programs: a rebuild in the Debian chroot, GPL source tarballs attached to the release, entries in `mknotices.py`, and the no-ROM tests. That is the full release process. `tools/upstream-versions.py` already watches them |
| Meritous, APDOOM, V6AP, the Aquaria randomizer | `build/*.lock`; a layer each | Same as above, and V6AP's licence allows only non-commercial redistribution |
| pyevermizer, zilliandomizer | `build/01-download.sh` | They follow the versions Archipelago's own worlds ask for, so they move with `AP_VER` |
| OpenTTD Archipelago (a whole game, GPL v2) | `build/files/recipes/openttd.yaml`: address and sha256 of the release file | A program, not a mod for a game the player owns. `tools/check-community-updates.py` does not look for newer releases of it yet |
| Undertale and Wargroove (Steam, under Proton; added on main after the first snapshot) | `build/files/recipes/` | Nothing community-made is downloaded. Undertale's copy is patched with the bsdiff in Archipelago's own Undertale world, checked against a pinned sha256 of Steam's `data.win` (`UNDERTALE_DATA`), so it moves with `AP_VER`. Wargroove is started from Steam as it is |
| ARMSX2 and RetroArch for Android (the PS2 route and `RETROARCH=android`) | Not pinned | The player installs these Android apps; Droidipelago only talks to them (PINE, network commands). docs/RETROARCH-ANDROID.md records which builds were tested |
| RetroArch cores | `build/cores.lock` | libretro's buildbot keeps no old builds, so the pinned zips go on a release. Each core change needs its games tested |

So the snapshot is the two **data** files whose contents are fetched on the player's device. Programs that
Droidipelago builds and ships stay on the release train.

### How often packs change

From the latest GitHub release of every listed pack on 2026-12-06 (`check-community-updates.py --packs`):
- 231 of the 242 entries had a reachable latest release. Of those, the release was at most 30 days old for 37,
  at most 90 days for 80, at most 180 days for 124, and at most a year for 168. The median age was 159 days.
- Packs for core games move more slowly: 14 of 60 released within 90 days, and the median age was 424 days.
- Most weeks something in the list moves, but any one pack moves a few times a year. A monthly snapshot would
  catch most changes. Weekly is the cadence for the check, not for releases.
- 56 packs publish no zip, only GitHub's source archive of the tag.
- 10 repositories (or their releases) are gone.

## Options

### Where the versioned data lives

| Option | For | Against |
|---|---|---|
| **A. A folder in this repository with its own version** (`community/` with `snapshot.json`) | One review flow, one CI, `check-private.sh` and the licence rules apply as they do now. The build can check the snapshot against `AP_VER` in the same commit. History sits next to the code that reads it | Bumps show up in the main history (small, one folder) |
| B. A separate repository | Separate history and permissions, so others could maintain the lists | Two repositories to keep in step. Compatibility is checked across repositories. The `PRIVATE_PATTERNS` check and CI must be set up twice. More process than the two files justify today |
| C. Release assets only (`community-<date>.json` on a release) | Nothing changes in git for a bump | No review diff and no history. Nothing ties a snapshot to the launcher that reads it. The asset is mutable unless every one gets a new release |

### How a handheld gets a new snapshot

| Option | For | Against |
|---|---|---|
| **1. Its own runtime layer** (`community`) | Already built: `layers.py` gives it an id that changes only when the snapshot does, and `Droidipelago.sh` unpacks only changed layers. A snapshot-only release's update zip holds the launcher files and about 30 KB of snapshot, not 300 MB. The snapshot always ships with a launcher it was built and tested with. Works offline | It still takes a tag, a CI build and the player unzipping an update |
| 2. Download at start time | No player action | Every start would depend on the network. It would ship a combination of launcher and snapshot that nobody built together. It is a new trust path (the mod lock names code that runs inside the game) and needs its own integrity check. It also adds a network request the player did not ask for, which goes against the "nothing sent unless the player turns it on" stance of `UPDATE_CHECK` |
| 3. Through the Companion app's (or `check_update.py`'s) update check | The player opted in (`UPDATE_CHECK=1`). `check_update.py` already compares layer ids per release | The Companion is optional and has its own copy of the list. Fetching the layer itself (not only reporting it) adds the same issues as option 2 |

## Recommendation

**A + 1 now. 3 (opt-in fetch of the community layer only) later, if bumps turn out frequent.**

- `community/` holds `snapshot.json` (version and compatibility), `tracker_packs.json`, `steam_mods.lock` and
  `CHANGES.md`. Only addresses and checksums go there; `--check` fails on any other file.
- It ships as the `community` layer (`build/layers.py`; `05-runtime.sh` copies it to `community/` in the
  runtime; `ap_tracker.py` and `steam_mods.py` read it from there).
- A snapshot bump that needs no code change goes out as an ordinary patch release (for example
  `v0.5.2-test`). Its release notes name the snapshot, and its `Droidipelago-update-from-<previous>.zip` carries
  only the launcher files and the changed `community` layer. "Without a full Droidipelago release" then means
  no rebuild of anything heavy and a tiny download. It is not a new kind of release with its own trust path.
- Later option (not built): when `UPDATE_CHECK=1` finds a newer release whose only changed layer is
  `community`, `check_update.py` could fetch that one archive into `runtime/` and add it to `layers.txt`. For
  that, `layers.txt` would need a full sha256 column (the 16-hex id is too short to check a download
  against), and the launcher must check `needs` (below) before using it.

### Version scheme and compatibility

`community/snapshot.json`:

```json
{
 "snapshot": "2026.12.06",
 "format": 1,
 "needs": { "droidipelago": "0.5.1", "archipelago": ["0.6.8"] },
 "files": ["tracker_packs.json", "steam_mods.lock"]
}
```

- `snapshot`: a calendar version, `YYYY.MM.DD`, with `.N` for a second one the same day. The date says how stale
  it is at a glance, which a counter would not.
- `format`: the layout of the files. It is raised only together with the code that reads them (`ap_tracker.py`,
  `steam_mods.py`), and that change goes out as a launcher release.
- `needs.droidipelago`: the oldest launcher that reads this format.
- `needs.archipelago`: the Archipelago versions whose worlds the pinned mods and packs match.
  `check-community-updates.py --check` (run by `05-runtime.sh`) **stops the build** when the bundled `AP_VER`
  is not in the list. So bumping Archipelago means reviewing the mods (especially StardewArchipelago's major
  version) and adding the version here, in the same change.
- On a mismatch at run time: with option 1 none can happen, because the snapshot always comes with its
  launcher, and an update zip put over the wrong release is already caught (`update-base.txt`). With the later
  option 3, a handheld would keep the snapshot it has and log why, never use the newer one.

## Updating a snapshot

### The script

`tools/check-community-updates.py` (standard library only; set `GITHUB_TOKEN` for `--packs`, which makes one
request per pack):

```
python3 tools/check-community-updates.py --check            # offline: well formed, AP_VER listed, nothing but data
python3 tools/check-community-updates.py                    # report: current / NEWER / GONE / ? per item
python3 tools/check-community-updates.py --sums             # also download what is newer and give its sha256
python3 tools/check-community-updates.py --write            # write the bumps into community/, move the snapshot date
```

- Hollow Knight mods are checked against hk-modding/modlinks (`ModLinks.xml`, `ApiLinks.xml`). Those files give a
  sha256 for each file, so a download that differs is reported (`STOP`) and the pinned files are compared with
  them (`MISMATCH`). Stardew mods are checked against their GitHub latest release, which skips pre-releases.
- It never writes a bump of the Modding API (tied to the game's Steam branch) or one across a major version
  (Archipelago world compatibility). It prints these as `[held: …]` for a person to decide.
- For packs, it takes the release file `ap_tracker.py` would take. When a pack publishes only source, it pins
  the archive of the commit the tag names, as the build's own `.lock` files do. Each download is opened, and one
  without a `manifest.json` and `package_uid` is reported `NOT A PACK` and not written. A changed `package_uid`
  is flagged.

### Step by step

1. **Find.** The `community-check` workflow (`.github/workflows/community-check.yml`) runs every Monday, and by
   hand. It runs `--write` and, if anything moved, force-pushes branch `community/next`, opens or updates one
   pull request with the report, and starts the build workflow on it. Without CI, run the same `--write` locally.
2. **Read the report.** In the pull request body, `held`, `GONE`, `NOT A PACK`, `MISMATCH` and uid lines need
   a person. Hand-edit the lock for a held mod once it is judged safe. Drop or replace a `GONE` pack in
   `tracker_packs.json`.
3. **Read what moved.** For each mod, read its release notes for the world version it expects and for changes
   to file layout (a Stardew mod's folder name, SMAPI's `install.dat`). For packs, a skim of the diff is enough.
   A pack only affects its own game, and only when the player has no pack of their own.
4. **Automatic checks** (CI, on the pull request):
   - `--check`;
   - the full build, in which `05-runtime.sh` runs `--check`, `layers.py` packs the `community` layer and
     `check-zip.py` requires it;
   - `check-private.sh`;
   - the no-ROM tests.
   The downloads and sha256 were already checked by `--write`.
5. **PC checks** (no handheld, no ROM):
   - A changed pack: `CHECKS=40 sudo bash tools/test-tracker.sh <the downloaded zip>` loads it in the real
     PopTracker, under Xvfb, against a local room.
   - A changed mod: `pcgame.py prepare` against a made-up Steam library checks download, sum and unpacked layout
     (`tools/test-recipes.py` shows the folders and variables it needs, with made-up mods). Playing the modded game on a PC's Steam checks that it
     loads and joins a room.
6. **Handheld check:** needed for SMAPI, StardewArchipelago, the Hollow Knight Archipelago mod and the Modding
   API: start the game from Droidipelago and join a room. Not needed for a pack-list-only bump.
7. **Approve:** the repository owner merges. A bump touching `steam_mods.lock` (code that runs inside the
   player's game) needs its "tested on" line filled in. A pack-only bump may merge on green CI.
8. **Release notes:** add the snapshot's entry to `community/CHANGES.md` in the pull request (what moved, what
   was tested and on what). `tools/release-notes.sh` names the snapshot in every release's notes. For a
   snapshot-only release, copy the entry into `docs/release-notes/<tag>.md`.
9. **Ship:** tag a patch release as usual (AGENTS.md, "Releasing"). The update zip carries only the launcher
   files and the community layer.

## Keeping the rules

- **No community files redistributed.** `community/` holds addresses and checksums only, and `--check` fails on
  any other file there. Packs and mods are downloaded by the player's own device from their authors' release
  pages, exactly the files a player would fetch by hand. So `mknotices.py` and `LICENSES.txt` need nothing for
  them (PC-GAMES.md, "Licences"). No `.apworld` is pinned or shipped.
- **Nothing about the player is sent.**
  - The handheld makes plain HTTPS GETs to github.com with no query string and a fixed User-Agent.
  - A pinned pack now skips the GitHub API call too: it is fetched from its fixed release address.
  - The weekly check runs in GitHub's CI and asks only about public releases.
- **Pinned by checksum.** Every mod was already pinned. Every pack with a reachable release is now pinned too
  (tag, file, sha256; source-only packs also by commit), and `ap_tracker.py` refuses a download whose sha256
  differs.
  - The entries `--packs` reports as `GONE` or `?`, listed below, have no pin and are not downloaded, unless the
    player sets `TRACKER_DOWNLOAD=latest`.

State of snapshot 2026.12.11: 229 of 242 packs pinned. Not pinned:

| Entries | Why |
|---|---|
| Adventure, Animal Crossing: Wild World, Ape Escape 3, Control, Digimon World, DUSK, Metal Gear Solid Delta, Resident Evil 2 Remake, Sly Cooper and the Thievius Raccoonus, Spirit Tracks | Repository or its releases gone (`GONE`) |
| ARK Survival Evolved, Hammerwatch, Hunie Pop | The release file the list names is the game's mod or installer, not a PopTracker pack (`NOT A PACK`). These entries were already failing on a handheld: `ap_tracker.py` refuses a download with no pack manifest |

Every pinned entry names its pack's `package_uid`, and a download with another one is refused. So `--write` holds
back a bump whose `package_uid` changed.

## Follow-ups

- **The Companion's copy of the list** (`tools/build-companion.sh` copies `community/tracker_packs.json` into
  the APK) moves with the app's releases. `NewGame.java` follows the same pins and checks as `ap_tracker.py`, but
  from that copy. It could read
  `community/tracker_packs.json` from the player's runtime, so it follows the snapshot.
- **Unpinned packs:** decide whether entries that cannot be pinned (repository gone) are dropped from the list.
- **Optional fetch of the community layer** (option 3 above): only if bumps turn out to be frequent enough that
  a patch release each time is a burden.
- **Snapshot version on the handheld:** the log already records the `community` layer id when it is unpacked.
  The Companion's About screen could show `snapshot` from `snapshot.json`.
