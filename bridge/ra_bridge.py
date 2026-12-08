#!/usr/bin/env python3
"""Droidipelago bridge: lets Archipelago's BizHawkClient.py play a game that runs in RetroArch.

It stands in for BizHawk's Lua connector (data/lua/connector_bizhawk_generic.lua): it listens on the same
TCP ports (43055-43059), speaks the same line protocol (one JSON list of requests per line, "VERSION" for
the script version), and turns memory requests into RetroArch network commands (UDP, default port 55355:
READ_CORE_MEMORY, WRITE_CORE_MEMORY, SHOW_MSG). See README.md in this folder.

Unofficial; not affiliated with or endorsed by Archipelago, BizHawk, RetroArch or DroidDeck.

usage: ra_bridge.py --rom GAME [--system GBA] [--core mgba] [--ra-port 55355] [--port 43055]
                    [--wait-log retroarch.log | --wait-version] [--wait-file FILE] [--debug]
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import systems  # noqa: E402

SCRIPT_VERSION = 1          # what connector_bizhawk_generic.lua reports; BizHawkClient insists on 1
PORT_FIRST, PORT_COUNT = 43055, 5
READ_CHUNK = 2048           # bytes per READ_CORE_MEMORY (reply is 3 characters per byte, one datagram)
WRITE_CHUNK = 600           # RetroArch reads a command into a 2048-byte buffer; 3 characters per byte
BURST = 32                  # datagrams sent before waiting for their replies
RESEND_AFTER = 1.0          # seconds without any reply before unanswered reads are sent again
SLOW_REPLY = 0.5            # log RetroArch replies slower than this (seconds)
RA_GONE = 10.0              # seconds of silence (with no client connected) before RetroArch counts as gone
CLIENT_IDLE = 10.0         # seconds without a request before the client is dropped (the Lua script uses 5)


def log(*a):
    print(time.strftime("%H:%M:%S"), "[bridge]", *a, file=sys.stderr, flush=True)


class RetroArchError(Exception):
    """RetroArch answered, but refused (no memory map, no descriptor for the address, read-only)."""


class RetroArchGone(Exception):
    """RetroArch did not answer."""


class RetroArch(asyncio.DatagramProtocol):
    """RetroArch's UDP command port. Commands sent in one burst are all handled in the same frame, because
    RetroArch drains its socket once per frame; replies come back in order, one datagram each."""

    def __init__(self, port: int, timeout: float):
        self.addr = ("127.0.0.1", port)
        self.timeout = timeout
        self.transport: asyncio.DatagramTransport | None = None
        self.replies: asyncio.Queue[bytes] = asyncio.Queue()
        self.lock = asyncio.Lock()
        self.stray = 0                            # replies that matched no command (late ones, mostly)
        self.deadline: float | None = None        # when the client's current request must be answered by
        self.closed_at: float | None = None       # when RetroArch's port last refused a command (it exited)

    async def open(self):
        loop = asyncio.get_running_loop()
        self.replies = asyncio.Queue()
        # Connected, so that a closed RetroArch port comes back at once as an error (ICMP port unreachable)
        # instead of looking like a slow frame.
        self.transport, _ = await loop.create_datagram_endpoint(lambda: self, remote_addr=self.addr)

    async def reopen(self):
        """New socket, new source port: replies RetroArch still owes to the old one (it answers each command
        to the port it came from) can then never be taken for answers to later commands."""
        if self.transport is not None:
            self.transport.close()
        await self.open()

    def datagram_received(self, data, addr):
        self.replies.put_nowait(data)

    def error_received(self, exc):  # ICMP port unreachable: RetroArch is not there (exited, or not up yet)
        self.closed_at = time.monotonic()
        self.replies.put_nowait(None)

    def send(self, cmd: str):
        self.transport.sendto(cmd.encode("latin-1", "replace"))

    @staticmethod
    def _key(cmd: str) -> str | None:
        """What a command's reply starts with: READ_CORE_MEMORY 1f800 4 -> "READ_CORE_MEMORY 1f800 " (the space
        keeps 1f80 from matching 1f800). None for VERSION, whose reply is just the version number."""
        return " ".join(cmd.split(" ", 2)[:2]) + " " if " " in cmd else None

    async def ask(self, cmds: list[str], timeout: float | None = None) -> list[str]:
        """Send commands that each produce one reply; return the replies in order. Without an explicit
        timeout, the wait ends at self.deadline (set per client request), or self.timeout per reply.

        Each reply is paired with the first unanswered command it belongs to, so one missing reply costs
        only its own command. Reads that are still unanswered after RESEND_AFTER seconds without any reply
        are sent again (at most twice): seen on the AYN Thor, where now and then part of a burst got no
        reply at all while RetroArch went on answering everything after it. Writes are never repeated: a
        write that lands twice can undo what the game did in between (an item handed over twice)."""
        out: list[str | None] = [None] * len(cmds)
        async with self.lock:
            while not self.replies.empty():       # anything left over from a request that timed out
                self.replies.get_nowait()
            for i in range(0, len(cmds), BURST):
                part = list(range(i, min(i + BURST, len(cmds))))
                t0 = last = time.monotonic()
                for k in part:
                    self.send(cmds[k])
                pending = part[:]
                resends = strays = 0
                while pending:
                    now = time.monotonic()
                    if timeout is not None:
                        end = last + timeout
                    elif self.deadline is not None:
                        end = self.deadline
                    else:
                        end = last + self.timeout
                    can_resend = resends < 2 and all(cmds[k].startswith(("READ", "VERSION")) for k in pending)
                    resend_at = last + RESEND_AFTER if can_resend else end
                    try:
                        r = await asyncio.wait_for(self.replies.get(), max(0.01, min(end, resend_at) - now))
                    except asyncio.TimeoutError:
                        now = time.monotonic()
                        if now < end - 0.01:
                            if can_resend and now >= resend_at - 0.01:
                                resends += 1
                                log(f"no reply to {len(pending)} of {len(part)} commands after {now - t0:.1f}s "
                                    f"({strays} stray replies); sending them again")
                                for k in pending:
                                    self.send(cmds[k])
                                last = now
                            continue
                        await self.reopen()
                        raise RetroArchGone(f"no reply to {cmds[pending[0]][:40]!r} after {now - t0:.1f}s "
                                            f"({len(part) - len(pending)} of {len(part)} in this burst answered, "
                                            f"{strays} stray replies, {resends} resends)") from None
                    if r is None:
                        raise RetroArchGone("RetroArch's command port is closed")
                    r = r.decode("latin-1")
                    last = time.monotonic()
                    for k in pending:
                        key = self._key(cmds[k])
                        if r.startswith(key) if key else r[:1].isdigit():
                            out[k] = r
                            pending.remove(k)
                            break
                    else:
                        strays += 1; self.stray += 1
                        if strays <= 2:
                            log(f"stray reply {r[:50]!r}")
                dt = time.monotonic() - t0
                if dt > SLOW_REPLY:
                    log(f"slow reply: {dt:.2f}s for {len(part)} commands" + (f", {resends} resends" if resends else ""))
        return out  # type: ignore[return-value]

    async def version(self) -> str | None:
        try:
            return (await self.ask(["VERSION"], 0.5))[0].strip()
        except RetroArchGone:
            return None

    # Two address spaces, chosen per span by "space":
    #   "mem"  READ_/WRITE_CORE_MEMORY: the memory map the core registered (console bus addresses).
    #   "ram"  READ_/WRITE_CORE_RAM: RetroArch's achievements address space, built from the core's plain
    #          "system RAM" block. It works with achievements switched off and nobody logged in, and it is
    #          the only way in for cores that register no memory map. RetroArch does not check lengths
    #          here, so callers must stay inside the domain (Memory does), and writes get no reply.
    READ = {"mem": "READ_CORE_MEMORY", "ram": "READ_CORE_RAM"}
    WRITE = {"mem": "WRITE_CORE_MEMORY", "ram": "WRITE_CORE_RAM"}

    async def read_many(self, spans: list[tuple[str, int, int]]) -> list[bytes]:
        """Read several (space, address, length) spans, all requested in one burst where they fit."""
        plan, cmds = [], []
        for idx, (space, addr, n) in enumerate(spans):
            for off in range(0, n, READ_CHUNK):
                ln = min(READ_CHUNK, n - off)
                plan.append((idx, space, addr + off, ln))
                cmds.append(f"{self.READ[space]} {addr + off:x} {ln}")
        replies = await self.ask(cmds)
        bufs = [bytearray() for _ in spans]
        for (idx, space, addr, ln), r in zip(plan, replies):
            data = self._parse_read(r)
            while len(data) < ln:                 # a read stops at the end of a core memory area
                more = self._parse_read((await self.ask([f"{self.READ[space]} {addr + len(data):x} {ln - len(data)}"]))[0])
                if not more:
                    raise RetroArchError(f"short read at {addr + len(data):x}")
                data += more
            bufs[idx] += data
        return [bytes(b) for b in bufs]

    @staticmethod
    def _parse_read(reply: str) -> bytes:
        tok = reply.split()
        if len(tok) >= 3 and tok[2] == "-1":
            raise RetroArchError(" ".join(tok[1:]))
        return bytes.fromhex("".join(tok[2:]))

    async def write_many(self, spans: list[tuple[str, int, bytes]]):
        cmds, want, silent, check = [], [], [], []
        for space, addr, data in spans:
            for off in range(0, len(data), WRITE_CHUNK):
                part = data[off:off + WRITE_CHUNK]
                cmd = f"{self.WRITE[space]} {addr + off:x} " + " ".join(f"{b:02X}" for b in part)
                if space == "ram":                # no reply: confirm by reading back in the same burst
                    silent.append(cmd); check.append((space, addr + off, part))
                else:
                    cmds.append(cmd); want.append(len(part))
        for r, n in zip(await self.ask(cmds), want):
            tok = r.split()
            if len(tok) < 3 or tok[2] == "-1":
                raise RetroArchError(" ".join(tok[1:]))
            if int(tok[2]) != n:
                raise RetroArchError(f"wrote {tok[2]} of {n} bytes at {tok[1]}")
        for i in range(0, len(silent), BURST // 2):
            for c in silent[i:i + BURST // 2]:
                self.send(c)
            part = check[i:i + BURST // 2]
            got = await self.read_many([(sp, ad, len(d)) for sp, ad, d in part])
            for (sp, ad, d), g in zip(part, got):
                if g != d:
                    raise RetroArchError(f"write at {ad:x} did not take")


class Memory:
    """BizHawk (domain, offset) -> RetroArch addresses, using the tables in systems.py."""

    def __init__(self, ra: RetroArch, system: str, core: str | None, rom: str | None):
        self.ra = ra
        self.domains = systems.domains_for(system, core)
        self.rom = rom
        self.rom_data: bytes | None = None
        self.rom_size = os.path.getsize(rom) if rom and os.path.isfile(rom) else 0

    def _dom(self, name: str) -> dict:
        try:
            return self.domains[name]
        except KeyError:
            raise RetroArchError(f"memory domain {name!r} is not mapped for this system/core "
                                 f"(known: {', '.join(self.domains)})") from None

    def size(self, name: str) -> int:
        d = self._dom(name)
        if d.get("rom") and self.rom_size:
            return self.rom_size
        return d["size"]

    def _from_file(self, d: dict) -> bool:
        return bool(d.get("rom")) and "base" not in d and "parts" not in d

    def _spans(self, d: dict, off: int, n: int) -> list[tuple[str, int, int]]:
        """RetroArch (space, address, length) pieces covering domain bytes off..off+n."""
        space = "ram" if d.get("ram") else "mem"
        if off < 0 or n < 0 or (d["size"] and off + n > d["size"]):
            raise RetroArchError(f"address {off:#x}+{n} is outside the domain ({d['size']:#x} bytes)")
        if d.get("bus"):
            return [(space, off, n)]
        if "parts" in d:
            out = []
            for p_off, p_len, p_addr in d["parts"]:
                lo, hi = max(off, p_off), min(off + n, p_off + p_len)
                if lo < hi:
                    out.append((space, p_addr + lo - p_off, hi - lo))
            if sum(x[2] for x in out) != n:
                raise RetroArchError(f"address {off:#x}+{n} is not backed by core memory in this domain")
            return out
        return [(space, d["base"] + off, n)]

    def _rom_bytes(self) -> bytes:
        if self.rom_data is None:
            with open(self.rom, "rb") as f:
                self.rom_data = f.read()
        return self.rom_data

    async def read(self, reqs: list[tuple[str, int, int]]) -> list[bytes]:
        """Read [(domain, offset, length)] with every core read in one burst (one emulated frame)."""
        spans, shape = [], []
        for name, off, n in reqs:
            d = self._dom(name)
            if self._from_file(d):
                shape.append(("file", off, n))
                continue
            m = d.get("swap", 1) - 1
            lo, hi = off & ~m, (off + n + m) & ~m
            mine = self._spans(d, lo, hi - lo)
            shape.append(("core", len(mine), m, off - lo, n))
            spans += mine
        raw = iter(await self.ra.read_many(spans) if spans else [])
        out = []
        for s in shape:
            if s[0] == "file":
                out.append(self._rom_bytes()[s[1]:s[1] + s[2]].ljust(s[2], b"\0"))
                continue
            _, count, m, skip, n = s
            buf = b"".join(next(raw) for _ in range(count))
            if m:
                buf = bytes(buf[i ^ m] for i in range(len(buf)))
            out.append(buf[skip:skip + n])
        return out

    async def write(self, reqs: list[tuple[str, int, bytes]]):
        spans = []
        for name, off, data in reqs:
            d = self._dom(name)
            if self._from_file(d):
                raise RetroArchError(f"domain {name!r} is read from the ROM file and cannot be written")
            m = d.get("swap", 1) - 1
            if not m:
                pos = 0
                for space, addr, ln in self._spans(d, off, len(data)):
                    spans.append((space, addr, data[pos:pos + ln])); pos += ln
                continue
            # Byte-swapped words: place each byte, then merge neighbours into runs.
            self._spans(d, off, len(data))        # bounds check
            placed = sorted(((off + i) ^ m, b) for i, b in enumerate(data))
            runs: list[tuple[int, bytearray]] = []
            for a, b in placed:
                if runs and a == runs[-1][0] + len(runs[-1][1]):
                    runs[-1][1].append(b)
                else:
                    runs.append((a, bytearray([b])))
            for start, run in runs:
                pos = 0
                for space, addr, ln in self._spans(d, start, len(run)):
                    spans.append((space, addr, bytes(run[pos:pos + ln]))); pos += ln
        if spans:
            await self.ra.write_many(spans)


class Bridge:
    def __init__(self, args):
        self.args = args
        self.ra = RetroArch(args.ra_port, args.ra_timeout)
        self.mem = Memory(self.ra, args.system, args.core, args.rom)
        self.rom_hash = self._hash(args.rom)
        self.messages: asyncio.Queue[str] = asyncio.Queue()
        self.message_interval = 0.0
        self.client: asyncio.StreamWriter | None = None
        self.ready = asyncio.Event()
        self.log_size: int | None = None

    @staticmethod
    def _hash(rom: str | None) -> str:
        """BizHawk reports the SHA-1 of a cartridge ROM. Disc images are too big to hash on every start and
        BizHawk uses its own disc hash anyway, so those get the SHA-1 of their size and first MiB: stable per
        file, which is all BizHawkClient needs (it only watches for the value changing)."""
        if not rom or not os.path.isfile(rom):
            return "0" * 40
        h, size = hashlib.sha1(), os.path.getsize(rom)
        with open(rom, "rb") as f:
            if size > 64 << 20:
                h.update(str(size).encode()); h.update(f.read(1 << 20))
            else:
                for block in iter(lambda: f.read(1 << 20), b""):
                    h.update(block)
        return h.hexdigest().upper()

    # ---- one request list = one line from BizHawkClient
    async def handle(self, reqs: list[dict]) -> list[dict]:
        res: list[dict | None] = [None] * len(reqs)
        failed_guard = None
        i = 0
        while i < len(reqs):
            if failed_guard is not None:
                res[i] = failed_guard; i += 1
                continue
            t = reqs[i].get("type")
            if t in ("GUARD", "READ"):
                # A run of guards and reads goes to RetroArch as one burst, so it sees one frame.
                j = i
                while j < len(reqs) and reqs[j].get("type") in ("GUARD", "READ"):
                    j += 1
                group = reqs[i:j]
                try:
                    wanted = [(r["domain"], r["address"],
                               len(base64.b64decode(r["expected_data"])) if r["type"] == "GUARD" else r["size"])
                              for r in group]
                    data = await self.mem.read(wanted)
                except (RetroArchError, KeyError, TypeError, ValueError):
                    data = await self._one_by_one(group, res, i)
                    if data is None:
                        i = j
                        continue
                for k, (r, d) in enumerate(zip(group, data)):
                    if failed_guard is not None:
                        res[i + k] = failed_guard
                    elif r["type"] == "GUARD":
                        ok = d == base64.b64decode(r["expected_data"])
                        res[i + k] = {"type": "GUARD_RESPONSE", "value": ok, "address": r["address"]}
                        if not ok:
                            failed_guard = res[i + k]
                    else:
                        res[i + k] = {"type": "READ_RESPONSE", "value": base64.b64encode(d).decode("ascii")}
                i = j
            elif t == "WRITE":
                j = i
                while j < len(reqs) and reqs[j].get("type") == "WRITE":
                    j += 1
                try:
                    await self.mem.write([(r["domain"], r["address"], base64.b64decode(r["value"])) for r in reqs[i:j]])
                    for k in range(i, j):
                        res[k] = {"type": "WRITE_RESPONSE"}
                except (RetroArchError, KeyError, TypeError, ValueError) as e:
                    for k in range(i, j):
                        res[k] = {"type": "ERROR", "err": str(e)}
                i = j
            else:
                res[i] = self.simple(reqs[i]); i += 1
        return res

    async def _one_by_one(self, group, res, start):
        """A grouped read failed (bad domain or address somewhere): redo singly so only the bad ones error."""
        data = []
        bad = False
        for k, r in enumerate(group):
            try:
                n = len(base64.b64decode(r["expected_data"])) if r["type"] == "GUARD" else r["size"]
                data.append((await self.mem.read([(r["domain"], r["address"], n)]))[0])
            except (RetroArchError, KeyError, TypeError, ValueError) as e:
                res[start + k] = {"type": "ERROR", "err": str(e)}
                data.append(None); bad = True
        if not bad:
            return data
        for k, (r, d) in enumerate(zip(group, data)):
            if d is None:
                continue
            if r["type"] == "GUARD":
                res[start + k] = {"type": "GUARD_RESPONSE", "value": d == base64.b64decode(r["expected_data"]),
                                  "address": r["address"]}
            else:
                res[start + k] = {"type": "READ_RESPONSE", "value": base64.b64encode(d).decode("ascii")}
        return None

    def simple(self, req: dict) -> dict:
        t = req.get("type")
        try:
            if t == "PING":
                return {"type": "PONG"}
            if t == "SYSTEM":
                return {"type": "SYSTEM_RESPONSE", "value": self.args.system}
            if t == "PREFERRED_CORES":
                return {"type": "PREFERRED_CORES_RESPONSE", "value": systems.PREFERRED_CORES}
            if t == "HASH":
                return {"type": "HASH_RESPONSE", "value": self.rom_hash}
            if t == "MEMORY_SIZE":
                return {"type": "MEMORY_SIZE_RESPONSE", "value": self.mem.size(req["domain"])}
            if t == "LOCK":       # not possible over RetroArch's command port; see README
                return {"type": "LOCKED"}
            if t == "UNLOCK":
                return {"type": "UNLOCKED"}
            if t == "DISPLAY_MESSAGE":
                self.messages.put_nowait(str(req["message"]))
                return {"type": "DISPLAY_MESSAGE_RESPONSE"}
            if t == "SET_MESSAGE_INTERVAL":
                self.message_interval = float(req["value"])
                return {"type": "SET_MESSAGE_INTERVAL_RESPONSE"}
        except (RetroArchError, KeyError, TypeError, ValueError) as e:
            return {"type": "ERROR", "err": str(e)}
        return {"type": "ERROR", "err": f"Unknown command: {t}"}

    async def message_pump(self):
        while True:
            msg = await self.messages.get()
            await self.ready.wait()
            self.ra.send("SHOW_MSG " + " ".join(msg.split())[:500])
            await asyncio.sleep(max(self.message_interval, 0.02))

    # ---- TCP side
    async def on_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        if self.client is not None or not self.ready.is_set():
            writer.close()
            return
        self.client = writer
        log("client connected")
        try:
            while True:
                line = await asyncio.wait_for(reader.readline(), CLIENT_IDLE)
                if not line:
                    break
                text = line.decode("utf-8").strip()
                if text == "VERSION":
                    writer.write(f"{SCRIPT_VERSION}\n".encode())
                else:
                    if self.args.debug:
                        log("<<", text[:300])
                    self.ra.deadline = time.monotonic() + self.args.ra_timeout
                    try:
                        out = json.dumps(await self.handle(json.loads(text)))
                    finally:
                        self.ra.deadline = None
                    if self.args.debug:
                        log(">>", out[:300])
                    writer.write(out.encode("utf-8") + b"\n")
                await writer.drain()
        except asyncio.TimeoutError:
            log("client timed out")
        except RetroArchGone as e:
            # Close without answering: BizHawkClient treats that as "lost connection" and reconnects,
            # exactly as when BizHawk itself goes away. The port stays open: RetroArch usually comes back
            # within seconds (a long emulated frame under x86 translation on a handheld; see README), and
            # the loop in run() closes it if RetroArch is really gone.
            log(f"RetroArch stopped answering ({e}); dropping the client")
            asyncio.create_task(self.time_stall(time.monotonic()))
        except (ConnectionError, json.JSONDecodeError, UnicodeDecodeError) as e:
            log("client error:", e)
        finally:
            self.client = None
            writer.close()
            log("client disconnected")

    async def time_stall(self, since: float):
        """Log how long RetroArch stayed silent after a request timed out (for diagnosis only)."""
        while time.monotonic() - since < 120:
            if self.ra.closed_at is not None or not self.ready.is_set():
                return                            # it exited: never probe one that may be loading again
            if await self.ra.version():
                log(f"RetroArch answering again {time.monotonic() - since:.1f}s after the timeout")
                return
        log("RetroArch still silent 120s after the timeout")

    async def wait_for_retroarch(self, after_exit: bool = False):
        """Hold back until the game is loaded. RetroArch can crash if probed while loading, so with
        --wait-log nothing is sent until its log shows the command port is up. GET_STATUS is never used
        (it crashes RetroArch 1.22.2). After RetroArch exited, the log still says "NetCMD" until the
        launcher starts it again (and empties the log), so first wait for the log to shrink, up to 30 s."""
        a = self.args
        if a.wait_log and after_exit and self.log_size:
            log("waiting for RetroArch to be started again")
            for _ in range(30):
                size = self._log_size()
                if size is not None and size < self.log_size:
                    break
                await asyncio.sleep(1)
        if a.wait_file and not os.path.exists(a.wait_file):
            log(f"waiting for {a.wait_file} (the player says the game is running)")
            while not os.path.exists(a.wait_file):
                await asyncio.sleep(1)
        if a.wait_version:
            # No log to read (RetroArch for Android, in another app): only VERSION, which answers a fixed string
            # and touches neither the core nor the achievements code, until it has answered without a miss for
            # the settle time. The memory reads below then wait out RetroArch's menu ("-1" replies). Same
            # sequence as ra_wait.py.
            log(f"waiting for RetroArch to answer VERSION on UDP {a.ra_port} for {a.settle:.0f}s")
            steady = None
            while True:
                if await self.ra.version():
                    steady = steady or time.monotonic()
                    if time.monotonic() - steady >= a.settle:
                        break
                else:
                    steady = None
                await asyncio.sleep(2)
        elif a.wait_log:
            log(f"waiting for 'NetCMD' in {a.wait_log}")
            while True:
                try:
                    with open(a.wait_log, "rb") as f:
                        if b"NetCMD" in f.read():
                            break
                except OSError:
                    pass
                await asyncio.sleep(1)
            await asyncio.sleep(a.settle)
        space, addr, n = systems.ready_probe(a.system, a.core)
        said = False
        while True:
            v = await self.ra.version()
            if v:
                try:
                    await self.ra.read_many([(space, addr, n)])
                    log(f"RetroArch {v} is answering memory reads")
                    return
                except RetroArchError as e:
                    if not said:
                        log(f"RetroArch {v} is up, memory not readable yet: {e}"); said = True
                except RetroArchGone:
                    pass
            await asyncio.sleep(2 if a.wait_version else 1)

    async def run(self):
        a = self.args
        await self.ra.open()
        asyncio.create_task(self.message_pump())
        log(f"system={a.system} core={a.core or systems.SYSTEMS[a.system]['default_core']} RetroArch on UDP {a.ra_port}")
        ports = [a.port] if a.port else range(PORT_FIRST, PORT_FIRST + PORT_COUNT)
        await self.wait_for_retroarch()
        while True:
            # Like the Lua connector, the port only exists while a game is running: until then
            # BizHawkClient gets "connection refused" and quietly keeps trying.
            server = None
            for p in ports:
                try:
                    server = await asyncio.start_server(self.on_client, "127.0.0.1", p)
                    log(f"listening on 127.0.0.1:{p}")
                    break
                except OSError:
                    continue
            if server is None:
                log("no free port in 43055-43059"); return 2
            self.ready.set()
            self.ra.closed_at = None
            exited = await self.watch_retroarch()
            self.ready.clear()
            server.close()
            if self.client is not None:
                self.client.close()
            await asyncio.sleep(2)
            await self.wait_for_retroarch(after_exit=exited)

    def _log_size(self) -> int | None:
        try:
            return os.path.getsize(self.args.wait_log) if self.args.wait_log else None
        except OSError:
            return None

    async def watch_retroarch(self) -> bool:
        """Return once RetroArch is gone: True when its command port closed (it exited), False when it was
        silent for RA_GONE seconds. A slow frame, even of several seconds, is not "gone"."""
        silent_since = None
        while True:
            await asyncio.sleep(2)
            if self.ra.closed_at is not None:
                log("RetroArch's command port closed (RetroArch exited)")
                return True
            self.log_size = self._log_size()
            if self.client is not None or await self.ra.version():
                silent_since = None
                continue
            if self.ra.closed_at is not None:
                continue
            silent_since = silent_since or time.monotonic()
            if time.monotonic() - silent_since >= RA_GONE:
                log(f"RetroArch has not answered for {RA_GONE:.0f}s")
                return False


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--rom", help="the game file RetroArch was started with (for HASH, ROM domains, system guess)")
    ap.add_argument("--system", help="BizHawk system id: " + ", ".join(systems.SYSTEMS))
    ap.add_argument("--core", help="libretro core name without _libretro.so (selects per-core address tables)")
    ap.add_argument("--ra-port", type=int, default=55355)
    ap.add_argument("--ra-timeout", type=float, default=4.0,
                    help="seconds RetroArch has to answer everything in one client request; keep it under the "
                         "client's own 5 s, so a slow frame is waited out instead of ending in a timeout there")
    ap.add_argument("--port", type=int, default=0, help="listen on this TCP port only (default: first free of 43055-43059)")
    ap.add_argument("--wait-log", help="RetroArch log file; send nothing until it contains 'NetCMD'")
    ap.add_argument("--wait-version", action="store_true",
                    help="no log to watch (RetroArch for Android): send only VERSION until it has answered for "
                         "--settle seconds, then wait for a memory read to succeed")
    ap.add_argument("--wait-file", help="send nothing until this file exists (the player says the game is running)")
    ap.add_argument("--settle", type=float, default=None,
                    help="seconds to wait after NetCMD appears (default 4), or of steady VERSION replies with "
                         "--wait-version (default 6)")
    ap.add_argument("--debug", action="store_true")
    a = ap.parse_args()
    if a.settle is None:
        a.settle = 6.0 if a.wait_version else 4.0
    if a.wait_version and a.wait_log:
        ap.error("--wait-version and --wait-log are alternatives")
    if a.core:
        # Linux cores are <name>_libretro.so, Android ones <name>_libretro_android.so; the N64 core for Android
        # is mupen64plus_next_gles3, with the same memory layout as mupen64plus_next.
        a.core = os.path.basename(a.core).removesuffix(".so").removesuffix("_android").removesuffix("_libretro")
        a.core = {"mupen64plus_next_gles3": "mupen64plus_next", "mupen64plus_next_gles2": "mupen64plus_next"}.get(a.core, a.core)
    if not a.system and a.rom:
        a.system = systems.system_for_rom(a.rom)
    if a.system not in systems.SYSTEMS:
        ap.error(f"unknown or missing --system (known: {', '.join(systems.SYSTEMS)})")
    try:
        sys.exit(asyncio.run(Bridge(a).run()))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
