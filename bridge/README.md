# Droidipelago bridge: BizHawk Client games in RetroArch

Unofficial. Not affiliated with, or endorsed by, Archipelago, BizHawk, RetroArch or DroidDeck.

Archipelago's `BizHawkClient.py` expects BizHawk running `connector_bizhawk_generic.lua`. BizHawk cannot run
Genesis, DS, N64 or PS1 on Android (its cores for those need "waterbox"). `ra_bridge.py` takes the Lua
connector's place: it listens on the same ports, speaks the same protocol, and turns memory requests into
RetroArch network commands. The Archipelago client is unchanged and does not know the difference.

```
BizHawkClient.py  --TCP 43055-43059, JSON lines-->  ra_bridge.py  --UDP 55355-->  RetroArch + libretro core
```

**Status (2 Dec 2026):**

- N64 on the AYN Thor: Castlevania 64 (core world `cv64`, US 1.0 ROM patched by the launcher) in RetroArch +
  Mupen64Plus-Next joined a multiworld room through the bridge, a new game was started, and an item sent by
  another slot (Roast beef) arrived in the game's inventory: read, guarded write and the game's own
  "received" counter all went through the bridge. An item picked up in the game (Roast chicken, at the Forest
  of Silence practice pillars) went out to the room as a location check: items went both ways. 55-60 frames a second on screen (below).
- PS1 on the Thor: Metal Gear Solid (community world `mgsalad`, unpatched disc) joins and stays connected;
  the drop "about a minute in" is explained and fixed (see "When RetroArch is slow or a reply goes missing").
  No item sent or received in MGS yet.
- PC (WSL): GBA (Yu-Gi-Oh! 2006, mGBA) and the two games above joined rooms; Genesis and DS memory reads,
  writes and guards checked against running cores with `selftest.py`, no world run.

| File | What it is |
|---|---|
| `ra_bridge.py` | the bridge (Python 3.12 standard library only) |
| `systems.py` | per-system, per-core tables: BizHawk memory domain -> RetroArch address |
| `ra_probe.py` | finds which addresses a running core answers for; also sends raw commands (`--ask`) |
| `ra_wait.py` | waits for a RetroArch whose log cannot be read (RetroArch for Android); stands in for its "NetCMD" line |
| `selftest.py` | drives a running bridge like the client does, without Archipelago |
| `../tools/test-bridge.py` | the bridge against a fake RetroArch (a UDP responder): pairing, resends, timeouts, guards; run by `build.sh` |
| `dme_shim/`, `dolphin_probe.py` | GameCube: stand-in for `dolphin_memory_engine` over Dolphin's GDB stub, for Dolphin for Android ([../docs/NATIVE-EMULATORS.md](../docs/NATIVE-EMULATORS.md)) |
| `azahar_probe.py` | 3DS: checks Azahar's scripting RPC (UDP 45987) the way the 3DS clients use it |
| `test_native_probes.py` | offline tests of the two above against stand-in servers |
| `../tools/bridge-test-pc.sh` | PC test: RetroArch + bridge + client (or self-test, or probe) on private ports |

## Protocol mapping

The client connects, sends `VERSION` (answered `1`), then one JSON list of requests per line.

| Request | Answer |
|---|---|
| `PING` | `PONG` |
| `SYSTEM` | BizHawk's system id (`GBA`, `PSX`, `GEN`, `NDS`, `N64`), from `--system` or the ROM's extension. The client uses it to pick which worlds to ask. |
| `HASH` | SHA-1 of the ROM file, upper case, as BizHawk gives for cartridges. Files over 64 MiB (discs) get the SHA-1 of their size plus first MiB, to avoid hashing 400 MB at every start. BizHawk's own disc hash is a different value. The client only watches for the value changing; no world in Archipelago 0.6.8 compares it. |
| `MEMORY_SIZE` | the domain's size from `systems.py`; for ROM domains, the file's size |
| `PREFERRED_CORES` | a fixed table of BizHawk's defaults. No world in 0.6.8 reads it. |
| `READ`, `GUARD` | `READ_CORE_MEMORY` or `READ_CORE_RAM`, see below. A run of guards and reads in one list is sent to RetroArch in one burst. RetroArch drains its command socket once per frame, so they see the same frame. |
| `WRITE` | `WRITE_CORE_MEMORY` (reply checked) or `WRITE_CORE_RAM` (no reply, so read back and compared) |
| `DISPLAY_MESSAGE` | `SHOW_MSG <text>`, RetroArch's own on-screen notification. Sent; not yet seen on screen (screenshots leave notifications out). |
| `SET_MESSAGE_INTERVAL` | spacing between queued `SHOW_MSG` commands |
| `LOCK`, `UNLOCK` | acknowledged, nothing done (see "Not solved") |
| anything else, unknown domain, address outside a domain | `ERROR` for that request only, like the Lua script |

Behaviour copied from the Lua connector: the port is only open while a game is running and readable (before
that the client gets "connection refused" and keeps trying quietly); one client at a time; after a failed
`GUARD` every later request in the list gets that guard's response. If RetroArch does not answer a request
within 4 seconds, the bridge closes the client's connection without replying, which the client reports as
"Lost connection to BizHawk" and retries, the same as BizHawk closing; the port stays open for its next try.

### When RetroArch is slow or a reply goes missing

On the Thor, Metal Gear Solid used to lose the client about a minute in (and once after 3.5 minutes). Logs of
those runs (bridge timing added for this):

- The bridge had sent a burst of 32 reads; RetroArch answered the first few (3 and 10 of 32) and then nothing,
  until the bridge gave up (1.5 s, the old limit; then 4 s). In the second case RetroArch answered the very
  next command at once. Before that, every burst had been answered within half a second.
- Android's UDP counters (`/proc/net/snmp`) did not move: no datagram was dropped for lack of buffer space,
  and RetroArch's own socket showed no drops. RetroArch 1.22.2 reads every waiting datagram each frame and
  answers each one (`command_network_poll`), and its log showed no command errors.
- Afterwards, 20 minutes of MGS on the same Thor (with the bridge sending to a connected and to an unconnected
  socket) never once took longer than half a second. On PC, five minutes of the same game never did either.

So the cause is an occasional pause of 1.5 to 4 seconds in which RetroArch does not get to its command port,
most likely the handheld itself (it was short of memory and 1.3 GB into swap during these runs; the second-
screen tests, which saw the same drop "in every run", also had little memory left). It could not be caught
in the act again, so this is the best explanation the logs allow, not a certainty. What made a pause fatal
was on our side, and is fixed:

1. The bridge gave RetroArch 1.5 s per reply. It now has 4 s for a whole request (`--ra-timeout`), just under
   the client's own 5 s, so a pause up to about 4 s costs nothing.
2. One missing reply used to make the bridge throw away every reply after it (replies were matched strictly
   in order). Each reply is now paired with its own command, and reads still unanswered after a second
   without any reply are sent again (twice at most; writes are never repeated, since a second write can undo
   what the game did in between). After a timeout the bridge uses a fresh socket, so late replies cannot be
   taken for answers to later commands.
3. The Archipelago client then stopped for good: `_game_watcher` (0.6.8) calls the game's own watcher outside
   its error handling, and `mgsalad` does not catch `RequestFailedError` itself, so "Connection closed" ended
   the watcher task and the client never contacted the emulator again ("Awaiting connection to BizHawk").
   `patch_ap.py` (patch 4) catches it there, so the client reconnects, as it does everywhere else. This also
   protects any other world that does not catch the error.
4. The bridge no longer closes its port when a request times out; it does so only when RetroArch's command
   port is closed (RetroArch exited: the bridge's socket is connected, so this shows at once) or it has been
   silent for 10 seconds. After RetroArch exited, the bridge waits for the launcher to start it again (the
   log is emptied) before looking for "NetCMD", so it never probes a RetroArch that is still loading.

Tested: on PC, RetroArch stopped with `SIGSTOP` for 3 s (one slow reply, client stayed connected) and for 8 s
(client dropped at 4 s, logged "Lost connection", reconnected within the same second, carried on); a fake
RetroArch that drops one reply in seven, or sends stray replies (all reads came back right); RetroArch
exiting and starting again. On the Thor: 20 minutes of MGS and the Castlevania 64 session with no drop.

### RetroArch facts this relies on (checked in the 1.22.2 source, `command.c`)

- `READ_CORE_MEMORY <hex addr> <n>` and `WRITE_CORE_MEMORY <hex addr> <hex bytes...>` look the address up in
  the memory map the core registered. A read stops at the end of a map entry (the bridge asks again for the
  rest). Errors come back as `-1 <reason>` (`no memory map defined`, `no descriptor for address`, ...).
- `READ_CORE_RAM` / `WRITE_CORE_RAM` use RetroArch's achievements address space, built from the core's plain
  system-RAM block. **They work with achievements off and nobody logged in**, and they are the only way into
  cores that register no memory map (Genesis Plus GX, PicoDrive, DeSmuME, melonDS). RetroArch does not check
  lengths here, so the bridge refuses anything outside the domain. `WRITE_CORE_RAM` sends no reply.
- A command must fit in 2047 bytes (so at most about 670 bytes per write; the bridge uses 600), and replies
  are one UDP datagram (reads are done 2048 bytes at a time).
- All datagrams waiting on the socket are handled in the same frame.
- `GET_STATUS` crashes 1.22.2 and is never sent. With `--wait-log` the bridge sends nothing at all until
  RetroArch's log contains `NetCMD`, plus a settle time, because probing during load has crashed it.

## Memory findings per system and core

Linux x86-64 cores from the libretro buildbot (nightly, 27 Nov 2026), RetroArch 1.22.2. "map" is
`READ_CORE_MEMORY`, "ram" is `READ_CORE_RAM`. Found with `ra_probe.py`; byte order checked against known
values in a running game.

| System (BizHawk id) | Core, size | What the core exposes | BizHawk domains mapped | Checked |
|---|---|---|---|---|
| GBA (`GBA`) | mgba, 3.3 MB | map at GBA bus addresses: BIOS 0, EWRAM 0x02000000, IWRAM 0x03000000, palette 0x05000000, VRAM 0x06000000, OAM 0x07000000, ROM 0x08000000, SRAM 0x0E000000 | `EWRAM`, `IWRAM`, `ROM`, `Combined WRAM` (IWRAM then EWRAM), `System Bus`, `BIOS`, `PALRAM`, `VRAM`, `OAM`, `SRAM` | self-test 13/13; real room join |
| PS1 (`PSX`) | pcsx_rearmed, 2.3 MB | map: main RAM at 0 (mirror at 0x20000000), scratchpad at 0x1F800000. **Not** at 0x80000000. Runs without a BIOS file. | `MainRAM` (2 MiB), `DCache` | self-test; real room join (MGS) |
| | mednafen_psx (Beetle), 15.6 MB | same layout: main RAM at 0, scratchpad at 0x1F800000 | same table | map seen only; it needs a real BIOS file to run a game |
| | swanstation, 4.9 MB | no map without a BIOS (the game never loads) | - | not usable without BIOS; untested with one |
| Genesis (`GEN`) | genesis_plus_gx, 12.8 MB | no map. ram: 68K work RAM at 0-0xFFFF, stored as host-order 16-bit words (bytes swapped in pairs) | `68K RAM` (un-swapped by the bridge), `MD CART` (from the ROM file) | self-test all passed |
| | picodrive, 2.0 MB | same as Genesis Plus GX | same table | reads and writes passed; guard checks differed between two runs because the game was rewriting the test bytes |
| DS (`NDS`) | melondsds, 5.4 MB | ram: main RAM at 0-0x3FFFFF. Also a map with main RAM at 0x02000000 (mirrored up to 0x02FFFFFF). Built-in FreeBIOS. | `Main RAM`, `ARM9 System Bus` (main RAM part only), `ROM` (file) | self-test all passed |
| | desmume, 5.0 MB; melonds, 2.8 MB | no map. ram: main RAM at 0-0x3FFFFF | same table | self-test all passed (desmume); melonds read only |
| N64 (`N64`) | mupen64plus_next, 7.6 MB | map: RDRAM 8 MiB at 0x80000000 (mirrors at 0, 0x40000000, 0xA0000000), stored as host-order 32-bit words; ROM at 0xB0000000 (also word-swapped) | `RDRAM` (un-swapped by the bridge), `ROM` (file, must be `.z64` order) | self-test all passed |
| | parallel_n64, 9.6 MB | same RDRAM layout | same table | self-test all passed |

Domains a world asks for that are not in the table get an `ERROR` naming the known ones; add them to
`systems.py`. Likely gaps: PS1 `GPURAM`/`BiosROM`, Genesis `Z80 RAM`/`VRAM`/`SRAM`/`M68K BUS`, DS `ARM7`
domains and save RAM, N64 `SRAM`/`EEPROM`/`System Bus`, and save RAM ("SRAM"/"CartRAM") everywhere except GBA.

## Which systems look feasible

- **PS1: yes.** Proven end to end on PC with the real world and slot. PCSX-ReARMed is small and needs no BIOS.
  Unknown: speed under x86 translation on the handheld (the x86-64 build has no ARM recompiler to lean on),
  and how well the built-in BIOS copes with each game; Beetle PSX with a real BIOS is the fallback.
- **Genesis: yes** for worlds that only use `68K RAM` and the ROM. Light cores, so speed should not be a
  problem. No Archipelago 0.6.8 core world is a Genesis BizHawk Client game; a community world is needed to
  prove it.
- **DS: probably.** Main RAM works on all three cores. melonDS DS or DeSmuME in software rendering under
  translation may be slow on the handheld. Worlds that read DS save data or ARM7 memory need more table work.
- **N64: memory side yes, running it on the handheld unknown.** Both cores need OpenGL/Vulkan through the
  translation layer and are heavy. Archipelago has a core N64 BizHawk Client world to test with
  (`worlds/cv64`, Castlevania 64, uses `RDRAM` and `ROM`).
- Not looked at: Saturn, PSP, PC Engine, 32X.

## Not solved

- **Guarded writes are not atomic.** BizHawk checks a guard and writes in the same frame. Here the guard is
  read in one frame and the write lands in a later one (the next, or a few later on a handheld). It cannot be
  made atomic over RetroArch's command port: a write cannot be made to depend on a read, and pausing
  RetroArch around it needs a way to ask whether it is paused (`GET_STATUS` crashes). Known limit. For
  Castlevania 64 it is harmless: its item handover is guarded on "no item waiting, received count unchanged,
  no text box open", and the game only changes the count after taking an item, which the guard has just
  seen is not there; at worst the item's text box opens a frame late.
- **`LOCK`/`UNLOCK` do nothing.** RetroArch has `PAUSE_TOGGLE` but no safe way to ask whether it is paused
  (`GET_STATUS` crashes). No world in 0.6.8 (Castlevania 64 included) or `mgsalad` uses lock. Known limit.
- **No "frame advanced" tie-in.** The Lua connector only answers while frames advance, so a paused BizHawk
  looks disconnected. RetroArch answers while paused or in its menu, so the client stays connected. Probably
  better, but different.
- Disc games: the hash is not BizHawk's, and multi-disc games (MGS has two) need an `.m3u` and RetroArch's
  disc control; not tried. The world's notes about Psycho Mantis and controller port 2 apply to RetroArch too.
- N64 ROMs in `.n64`/`.v64` byte order are served as they are in the file; BizHawk shows `.z64` order.
- The address tables hold only what was probed. Each new world may need a domain added. Castlevania 64 needs
  only `RDRAM` and `ROM`, both mapped.
- Item messages: RetroArch's notifications showed on the Thor ("connected to the room", "got Roast beef from
  ..."), sent by the launcher's `ap_status.py`. Castlevania 64 shows its own text box for a received item.

## Speed on the AYN Thor

Frames that reached the screen, from DroidDeck's `droiddeckctl pacing` (15-30 s each, game full screen, no
desktop running, 2 Dec 2026). The panel runs at 120 Hz; RetroArch presents at the game's 60 Hz.

| Game, core | Where | Frames a second | Off the usual timing |
|---|---|---|---|
| Metal Gear Solid, PCSX-ReARMed | title screen and intro | 59.9 | 2.1 - 2.2 % |
| Castlevania 64, Mupen64Plus-Next (GL) | intro | 55.5 | 2.0 % |
| Castlevania 64, Mupen64Plus-Next (GL) | Forest of Silence, playing | 59.9 | 2.1 % |

Genesis Plus GX and melonDS DS have not been run on a handheld.

## Running the PC test

As root in WSL. Uses its own copies under `~/apbuild/bridge-test` (RetroArch and Archipelago copied from
`~/apbuild/payload/tree` on first run), its own ports (RetroArch 55455, bridge 43155) and its own HOME, so it
does not collide with a launcher test running at the same time. Cores go in `~/apbuild/bridge-test/cores/`
(unzipped from `https://buildbot.libretro.com/nightly/linux/x86_64/latest/<core>_libretro.so.zip`).

```
T=~/apbuild/bridge-test
# GBA through the bridge into a room (slot comes from the patched ROM)
bash tools/bridge-test-pc.sh mgba ~/apbuild/roomrun/out/<patched rom>.gba archipelago.gg:<port> "" 45

# PS1: unpatched disc, community world, slot name given
APWORLDS=~/apbuild/stage/archipelago/custom_worlds/mgsalad.apworld \
  bash tools/bridge-test-pc.sh pcsx_rearmed $T/roms/mgs1.chd archipelago.gg:<port> <slot name> 80

# Protocol self-test without Archipelago (GBA: full set; others: name the RAM domain, | separates arguments)
SELFTEST=1 bash tools/bridge-test-pc.sh mgba <rom.gba> none
SELFTEST=1 SELFTEST_ARGS="--ram|68K RAM|--expect|68K RAM:0xFFFC:696e6974" \
  bash tools/bridge-test-pc.sh genesis_plus_gx $T/roms/sonic1.md none

# What does a core expose?  (map scan, or raw commands)
PROBE=1 bash tools/bridge-test-pc.sh mupen64plus_next $T/roms/mk64.z64 none
PROBE=1 ASK="READ_CORE_RAM 0 16;READ_CORE_MEMORY 2000000 16" bash tools/bridge-test-pc.sh desmume $T/roms/dos.nds none
```

The room's current port is on its page; `python3 wake_room.py archipelago.gg:1 <patch file name>` (in the
payload) prints it. Logs land in `~/apbuild/bridge-test/run-<core>/logs` (`bridge.log`, `client.log`,
`retroarch.log`). A join shows as `Running handler for <game>` then `<slot> ... has joined` in `client.log`.

To make the game under test receive an item without a second player, check a location of a slot nobody plays
(in a test room of your own; it cannot be undone): from `~/apbuild/bridge-test/archipelago`,
`../python/bin/python3 <repo>/tools/send-check.py archipelago.gg:<port> <sender slot> "<sender game>" <your slot>`.

By hand, with RetroArch already running a game with `network_cmd_enable = "true"`:

```
python3 bridge/ra_bridge.py --rom GAME --core pcsx_rearmed [--system PSX] [--wait-log retroarch.log] [--debug]
```

### RetroArch for Android (no log to watch)

RetroArch for Android runs in another app and keeps its log to itself. `ra_wait.py` waits on the command port
instead (VERSION only until it has answered steadily, then one small memory read) and can write the "NetCMD"
line into a log of the launcher's own, so `--wait-log` works unchanged; the launcher does this for
`RETROARCH=android`. By hand, the bridge can do the same wait itself:

```
python3 bridge/ra_bridge.py --rom GAME --core mupen64plus_next_gles3 --wait-version [--settle 6] [--wait-file FILE]
python3 bridge/ra_wait.py --system N64 --once          # exits 0 once a game answers memory reads
```

`--wait-file` sends nothing until the file exists (a "the game is running" confirmation). `--core` takes
Android core names too (`*_libretro_android.so`). Details and the source findings behind this:
`docs/RETROARCH-ANDROID.md`.

## Changes that were needed elsewhere to ship this (since made: the cores are in `build/cores.lock`)

`build/01-download.sh`
- Download the extra cores next to bsnes-mercury, same URL pattern:
  `https://buildbot.libretro.com/nightly/linux/x86_64/latest/<core>_libretro.so.zip` for `pcsx_rearmed`
  (0.75 MB zipped / 2.3 MB), `genesis_plus_gx` (1.3 / 12.8), `melondsds` (2.0 / 5.4) or `desmume` (1.4 / 5.0),
  `mupen64plus_next` (2.7 / 7.6). `mgba` (0.5 / 3.3) only if GBA should be able to use RetroArch too.
  All four target cores together: about 6.8 MB zipped, 28 MB unpacked, on top of the 221 MB runtime.

`build/02-stage.sh`
- Unzip those into `stage/retroarch/cores/` (line 28 does this for bsnes-mercury only, and only when
  RetroArch is first unpacked; it needs to run for each missing core).

`build/05-runtime.sh`
- Copy `bridge/ra_bridge.py` and `bridge/systems.py` into the payload (for example `$OUT/bridge/`).
- Check each new core's library needs against the bundled ones (the existing `ldd` loop covers RetroArch
  only); mupen64plus_next and melondsds need GL at run time.
- New payload size and id; `dist/Droidipelago.zip` and `README-runtime.txt` grow accordingly.

`build/files/launch.sh` (line numbers as of 27 Nov 2026; the file was being edited by another session)
- Lines 110-113: stop rejecting `.md .gen .nds .z64 .n64 .v64 .cue .chd .iso` (keep `.pce .32x`), and update
  the "Working today" text.
- Lines 114-120: three-way choice instead of two. `CLIENT` stays `bizhawk` for these; add
  `EMU=retroarch` when the extension is one of the above (and the core file exists), and a new variable, say
  `BRIDGE=1`, when `CLIENT=bizhawk` and `EMU=retroarch`.
- Before line 269 (`. launch-retroarch.sh`), when `BRIDGE=1`, start the bridge in the background and add it to
  `PIDS`:
  `"$PY" "$APP/bridge/ra_bridge.py" --rom "$ROM" --core "$CORE" --wait-log "$LOGS/retroarch.log" > "$LOGS/bridge.log" 2>&1 &`
  It retries by itself across RetroArch restarts, so one start is enough. `CORE` must therefore be chosen
  before this point (move the core `case` out of `launch-retroarch.sh`, or start the bridge from there).
- Line 324 and the BizHawk-only parts after it (connector `.luases`, 75-second stall watchdog, `hidewin.py`)
  must be skipped when `EMU=retroarch`; today that is implied by `launch-retroarch.sh` ending in `exit 0`.
- The log mirror list should include `bridge.log`.
- Unpatched games (MGS): the existing `SLOT=` / `AP_SLOT` path is what names the slot; the generic folder
  needs a way to say which ROM to start when there is no patch file (today the newest patch decides).

`build/files/launch-retroarch.sh`
- Lines 8-11: add cores per extension: `.cue .chd .iso .pbp .m3u` -> `pcsx_rearmed`, `.md .gen .smd` ->
  `genesis_plus_gx`, `.nds` -> `melondsds`, `.z64 .n64 .v64` -> `mupen64plus_next`. (`.bin` is ambiguous
  between Genesis and PS1; leave it out.)
- Lines 96-102: the `AP_SNI_GO` hold-back is SNI-only and harmless here; the bridge does its own waiting
  through `--wait-log`.
- PS1 BIOS: nothing needed for PCSX-ReARMed. If Beetle PSX is used instead, the player's BIOS file must be
  copied into `$RDATA/system`.

`build/files/README-runtime.txt`, `README.md`
- Systems table, the "cannot work" rows, and the controls table (these games use RetroArch's menu, not
  `apmenu.lua`).
