"""BizHawk memory domains mapped onto RetroArch core memory, per system and per libretro core.

BizHawkClient worlds address memory as (domain name, offset inside the domain). RetroArch's
READ_CORE_MEMORY / WRITE_CORE_MEMORY take one flat address that is looked up in the memory map the core
registered (RETRO_ENVIRONMENT_SET_MEMORY_MAPS). Each entry below says where a BizHawk domain lives in that
flat space.

Domain entry keys:
  size   bytes BizHawk reports for the domain (MEMORY_SIZE). For a "rom" entry the ROM file's size wins.
  base   RetroArch address of offset 0, for a contiguous domain.
  parts  [(domain offset, length, RetroArch address), ...] for a domain stitched from several areas.
  swap   2 or 4: the core keeps this memory as host-order 16/32-bit words while BizHawk presents it in the
         console's big-endian byte order, so byte N lives at (N ^ (swap - 1)).
  rom    True: served from the ROM file given with --rom when the core does not map it (or has no base).
  ram    True: addresses are in RetroArch's READ_CORE_RAM space (its achievements view of the core's
         system RAM, starting at 0) instead of the core's memory map. Needed for cores with no memory map.
  bus    True: offsets are RetroArch addresses already ("System Bus" on systems where the core's map uses
         the console's own bus addresses).

"cores" holds per-core differences, merged over "domains" (a value of None removes a domain).
"ready" is a (space, address, length) read ("mem" or "ram") that only succeeds once the game is loaded and the map exists.

Status column in bridge/README.md says which of these were checked against a running core.
"""

SYSTEMS = {
    # ---- Game Boy Advance. mGBA's libretro map uses the GBA bus addresses directly. Verified.
    "GBA": {
        "ext": (".gba",),
        "default_core": "mgba",
        "ready": ("mem", 0x02000000, 4),
        "domains": {
            "BIOS": {"size": 0x4000, "base": 0x00000000},
            "EWRAM": {"size": 0x40000, "base": 0x02000000},
            "IWRAM": {"size": 0x8000, "base": 0x03000000},
            "PALRAM": {"size": 0x400, "base": 0x05000000},
            "VRAM": {"size": 0x18000, "base": 0x06000000},
            "OAM": {"size": 0x400, "base": 0x07000000},
            "ROM": {"size": 0x2000000, "base": 0x08000000, "rom": True},
            "SRAM": {"size": 0x10000, "base": 0x0E000000},
            # BizHawk's mGBA core: IWRAM first, then EWRAM.
            "Combined WRAM": {"size": 0x48000, "parts": [(0, 0x8000, 0x03000000), (0x8000, 0x40000, 0x02000000)]},
            "System Bus": {"size": 0x10000000, "bus": True},
        },
    },
    # ---- PlayStation. BizHawk (Nymashock/Octoshock) calls main memory "MainRAM" (2 MiB).
    "PSX": {
        "ext": (".cue", ".chd", ".iso", ".pbp", ".m3u", ".bin", ".img", ".ccd"),
        "default_core": "pcsx_rearmed",
        "ready": ("mem", 0x00000000, 4),
        "domains": {
            # PCSX-ReARMed and Beetle PSX both map main memory at 0 (KUSEG), not at 0x80000000.
            "MainRAM": {"size": 0x200000, "base": 0x00000000},
            "DCache": {"size": 0x400, "base": 0x1F800000},       # the 1 KiB scratchpad
        },
        "cores": {},
    },
    # ---- Genesis / Mega Drive. BizHawk (Genplus-gx) domains; 68K RAM is presented big-endian.
    "GEN": {
        "ext": (".md", ".gen", ".smd", ".bin"),
        "default_core": "genesis_plus_gx",
        "ready": ("ram", 0, 4),
        "domains": {
            # Neither Genesis Plus GX nor PicoDrive registers a memory map, so this goes through the "ram"
            # space, where work RAM is 0x0000-0xFFFF. Both keep it as host-order 16-bit words.
            "68K RAM": {"size": 0x10000, "base": 0, "ram": True, "swap": 2},
            "MD CART": {"size": 0x400000, "rom": True},
        },
        "cores": {},
    },
    # ---- Nintendo DS. BizHawk (melonDS) calls main memory "Main RAM" (4 MiB).
    "NDS": {
        "ext": (".nds",),
        "default_core": "melondsds",
        "ready": ("ram", 0, 4),
        "domains": {
            # Main RAM is 0-0x3FFFFF in the "ram" space on DeSmuME, melonDS and melonDS DS alike. (melonDS DS
            # also registers a memory map with main RAM at 0x02000000; the other two register none.)
            "Main RAM": {"size": 0x400000, "base": 0, "ram": True},
            "ARM9 System Bus": {"size": 0x10000000, "ram": True, "parts": [(0x02000000, 0x400000, 0)]},
            "ROM": {"size": 0, "rom": True},
        },
        "cores": {},
    },
    # ---- Nintendo 64. BizHawk presents RDRAM big-endian; libretro cores keep host-order 32-bit words.
    "N64": {
        "ext": (".z64", ".n64", ".v64"),
        "default_core": "mupen64plus_next",
        "ready": ("mem", 0x80000000, 4),
        "domains": {
            # Both Mupen64Plus-Next and ParaLLEl N64 map RDRAM (8 MiB) at 0x80000000, word-swapped.
            # ROM comes from the file, which must be in .z64 (big-endian) order to match BizHawk.
            "RDRAM": {"size": 0x800000, "base": 0x80000000, "swap": 4},
            "ROM": {"size": 0, "rom": True},
        },
        "cores": {},
    },
}

# What BizHawk's own config would report (PREFERRED_CORES). Only informational for clients.
PREFERRED_CORES = {
    "NES": "QuickNes", "SNES": "BSNESv115+", "N64": "Mupen64Plus", "GB": "Gambatte", "GBC": "Gambatte",
    "SGB": "Gambatte", "PCE": "TurboNyma", "PCECD": "TurboNyma", "SGX": "TurboNyma", "PSX": "Nymashock",
}


def system_for_rom(path: str) -> str | None:
    low = path.lower()
    for name, spec in SYSTEMS.items():
        if low.endswith(spec["ext"]):
            return name
    return None


def domains_for(system: str, core: str | None) -> dict:
    spec = SYSTEMS[system]
    doms = {k: dict(v) for k, v in spec["domains"].items()}
    for k, v in spec.get("cores", {}).get(core or spec["default_core"], {}).items():
        if k == "_ready":
            continue
        if v is None:
            doms.pop(k, None)
        else:
            doms[k] = dict(v)
    return doms


def ready_probe(system: str, core: str | None) -> tuple[int, int]:
    spec = SYSTEMS[system]
    return spec.get("cores", {}).get(core or spec["default_core"], {}).get("_ready", spec["ready"])
