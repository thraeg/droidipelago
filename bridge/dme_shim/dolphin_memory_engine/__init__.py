"""Stand-in for the `dolphin_memory_engine` Python module that talks to Dolphin's GDB stub over TCP.

Unofficial; not affiliated with or endorsed by Archipelago, Dolphin or Dolphin Memory Engine.

The GameCube Archipelago clients read and write Dolphin's memory through `dolphin_memory_engine`, which opens
the emulator's process memory. That is impossible for another app on Android (and for a client in DroidDeck's
session talking to Dolphin for Android). Dolphin, including its Android build, compiles in a GDB remote stub
(Source/Core/Core/PowerPC/GDBStub.cpp) that is turned on with `GDBPort = <port>` under `[General]` in
Dolphin.ini. While the game runs, the stub looks at its socket every 100000 emulated CPU cycles, on the CPU
thread, and answers `m` (read) and `M` (write) packets there, so reads and writes land between two
instructions of the game, with the game still running.

Put the folder that holds this package first on PYTHONPATH and the clients import it instead of the real one;
nothing in the apworld changes. Address: DROIDIPELAGO_DOLPHIN_GDB (default 127.0.0.1:2345).

What the stub does that the clients do not expect, and what this module does about it:
- Dolphin waits at boot, before the first game instruction, until a debugger connects (the game's window
  stays black), and then holds the CPU until it is told to go on. hook() connects and sends `c` (continue).
- The stub takes one connection per boot. Once this module's connection closes, Dolphin stops listening
  until the game is booted again. So the connection is kept for the life of the process, and un_hook() only
  marks the module unhooked.
- It answers only while the game runs: with the emulation paused from Dolphin's menu, requests wait until
  it resumes (timeout below, then RuntimeError like a failed read in the real module). The answers still
  come after it resumes; they are counted and skipped, so they are not taken for answers to later requests.
- RetroAchievements Hardcore mode stops Dolphin from starting the stub.
- A read of more than 4998 bytes overruns the stub's reply buffer, so reads go in chunks of 2048.
- The stub checks an address with the game's own address translation at that moment. When its poll lands
  while the game runs an exception handler (translation off), even 0x80000000 is "not RAM" and the answer is
  E00. Reads and writes of valid addresses that get E00 are sent again a few times (RETRIES) before failing.
- The stub sends its `+` ack and its reply as two small writes, without TCP_NODELAY. With Nagle's algorithm
  the reply then waits for our ACK of the `+`, and a delayed ACK takes about 40 ms (seen on Android). So
  TCP_QUICKACK is set before every receive where the system has it (Linux, Android).
- Every `M` (write) makes the stub reset the emulated instruction cache, which throws away all of Dolphin's
  compiled code; recompiling it takes the CPU thread about half a second (a visible hitch, measured on an
  Android handheld). The clients write the same values back every cycle (Metroid Prime: three writes about
  once a second), so write_bytes() reads first and sends only the bytes that change; a write that changes
  nothing sends no `M`.
- Each request costs the CPU thread time, most of all in a Dolphin whose stub waits in select() (stock builds up
  to 2609b at least). The clients make many tiny reads in a row (Metroid Prime: about 800 per pass, half of them
  the same one-byte "is the game still there" check). So a small read fetches the whole 256-byte block around
  it, and the block answers further reads for CACHE_MS, about one game frame. Any write empties the cache, and
  the comparison before a write always reads afresh. DROIDIPELAGO_DOLPHIN_CACHE_MS=0 turns this off.
- DROIDIPELAGO_DOLPHIN_STATE=<file> is kept at "up" or "down", whether the connection is there (the launcher tells
  the player when it stays down).
- DROIDIPELAGO_DOLPHIN_GDB_LOG=<file> appends one line per exchange with the stub (for finding stalls):
  monotonic time, packets, bytes asked for, milliseconds, retries, the first packet's head.
"""
from __future__ import annotations

import enum
import os
import socket
import struct
import threading
import time

__all__ = [
    "MemWatch", "assert_hooked", "follow_pointers", "hook", "un_hook", "is_hooked", "get_status",
    "read_byte", "read_bytes", "read_double", "read_float", "read_word",
    "write_byte", "write_bytes", "write_double", "write_float", "write_word",
    "DolphinStatus",
]

READ_CHUNK = 2048       # bytes per `m` packet (the stub's reply buffer holds 4998)
WRITE_CHUNK = 2048      # bytes per `M` packet (its command buffer holds 10000 characters)
TIMEOUT = float(os.environ.get("DROIDIPELAGO_DOLPHIN_GDB_TIMEOUT", "2.0"))
RETRIES = 20            # E00 for a valid address: send again, 1 ms apart (the stub polls every ~0.2 ms)
BLOCK = 256             # small reads fetch the aligned block(s) of this size around them
CACHE_MS = float(os.environ.get("DROIDIPELAGO_DOLPHIN_CACHE_MS", "16"))  # how long a block may answer reads
_LOG = os.environ.get("DROIDIPELAGO_DOLPHIN_GDB_LOG")
_STATE = os.environ.get("DROIDIPELAGO_DOLPHIN_STATE")
_QUICKACK = getattr(socket, "TCP_QUICKACK", None)


class DolphinStatus(enum.IntEnum):
    # Same members and order as dolphin_memory_engine's DolphinStatus.
    hooked = 0
    notRunning = 1
    noEmu = 2
    unHooked = 3


def _address() -> tuple[str, int]:
    host, _, port = os.environ.get("DROIDIPELAGO_DOLPHIN_GDB", "127.0.0.1:2345").rpartition(":")
    return host or "127.0.0.1", int(port)


def _checksum(body: bytes) -> bytes:
    return b"%02x" % (sum(body) & 0xFF)


class GdbStubError(RuntimeError):
    pass


class _Unreadable(RuntimeError):
    """The stub answered, but not with the memory asked for (E00)."""


def _note(state: str, last: list[str] = [""]):
    if not _STATE or last[0] == state:
        return
    last[0] = state
    try:
        with open(_STATE, "w") as f:
            f.write(state + "\n")
    except OSError:
        pass


class _Stub:
    """One connection to Dolphin's GDB stub. Packets are `$body#cs`; the stub acks ours with `+`."""

    def __init__(self):
        self.sock: socket.socket | None = None
        self.buf = b""
        self.lock = threading.Lock()
        self.status = DolphinStatus.unHooked
        self.blocks: dict[int, tuple[float, bytes]] = {}    # address -> (when it was asked for, its bytes)
        self.owed = 0               # answers still to come for requests that timed out
        self.lost = False           # the connection broke: Dolphin will not take another until a new boot

    def connect(self):
        host, port = _address()
        s = socket.create_connection((host, port), timeout=TIMEOUT)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.settimeout(TIMEOUT)
        self.sock, self.buf, self.lost = s, b"", False
        self.blocks.clear()
        self.owed = 0
        # Dolphin is holding the CPU for the debugger that just attached. `c` lets the game run; the stub
        # sends no reply to it (it would send a stop packet only if the CPU stopped again).
        self._send(b"c")
        _note("up")

    def close(self):
        _note("down")
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
        self.sock = None

    def _send(self, body: bytes):
        assert self.sock is not None
        self.sock.sendall(b"$" + body + b"#" + _checksum(body))

    def _recv_packet(self) -> bytes:
        """Next `$...#cs` packet body, skipping acks. Stop replies (`T..`, `S..`) are returned like others."""
        assert self.sock is not None
        deadline = time.monotonic() + TIMEOUT
        while True:
            start = self.buf.find(b"$")
            if start >= 0:
                end = self.buf.find(b"#", start)
                if end >= 0 and len(self.buf) >= end + 3:
                    body = self.buf[start + 1:end]
                    cs = self.buf[end + 1:end + 3]
                    self.buf = self.buf[end + 3:]
                    if cs.lower() != _checksum(body):
                        raise GdbStubError("bad checksum from the GDB stub")
                    return body
            elif self.buf.strip(b"+"):
                if self.buf.startswith(b"-"):
                    raise GdbStubError("the GDB stub refused a packet (checksum)")
                self.buf = self.buf.lstrip(b"+")
            if time.monotonic() > deadline:
                raise TimeoutError("no answer from Dolphin's GDB stub (paused?)")
            if _QUICKACK is not None:
                try:
                    self.sock.setsockopt(socket.IPPROTO_TCP, _QUICKACK, 1)   # Linux resets it after use
                except OSError:
                    pass
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("Dolphin closed the GDB connection")
            self.buf += chunk

    def transact(self, bodies: list[bytes]) -> list[bytes]:
        """Send several packets at once (the stub handles everything waiting in one go), then read replies."""
        with self.lock:
            if self.sock is None:
                raise GdbStubError("not hooked")
            out: list[bytes] = []
            try:
                self.sock.sendall(b"".join(b"$" + b + b"#" + _checksum(b) for b in bodies))
                while len(out) < len(bodies):
                    body = self._recv_packet()
                    if body[:1] in (b"T", b"S") and len(body) >= 3 and body[1:3] != b"":
                        # A stop reply: something stopped the CPU (a breakpoint set in Dolphin's debugger).
                        # Let the game go on and keep waiting for the real answer.
                        if all(c in b"0123456789abcdefABCDEF:;" for c in body[1:]):
                            self._send(b"c")
                            continue
                    if self.owed:
                        self.owed -= 1      # the late answer to a request that timed out
                        continue
                    out.append(body)
                return out
            except (OSError, TimeoutError, GdbStubError) as e:
                if isinstance(e, TimeoutError):
                    self.owed += len(bodies) - len(out)
                else:
                    self.lost = True
                    self.status = DolphinStatus.unHooked
                    self.close()
                raise RuntimeError(f"Dolphin GDB stub: {e}") from e


_stub = _Stub()


def hook():
    """Connect to the stub if not connected. Like the real hook(), failure only shows in get_status()."""
    if _stub.sock is not None:
        _stub.status = DolphinStatus.hooked
        return
    try:
        _stub.connect()
        _stub.status = DolphinStatus.hooked
    except OSError:
        _stub.close()
        _stub.status = DolphinStatus.notRunning


def un_hook():
    # Keep the connection: the stub would not accept a new one until the game is booted again.
    _stub.status = DolphinStatus.unHooked


def is_hooked() -> bool:
    return _stub.sock is not None and _stub.status == DolphinStatus.hooked


def assert_hooked():
    if not is_hooked():
        raise RuntimeError("not hooked")


def get_status() -> DolphinStatus:
    return _stub.status if _stub.sock is not None else (
        DolphinStatus.unHooked if _stub.status == DolphinStatus.unHooked else DolphinStatus.notRunning)


def _exchange(packets: list[bytes], ok, addresses: list[int], size: int) -> list[bytes]:
    """Send the packets; send again the ones that got E00 for a valid address (see RETRIES).
    ok(i, reply) says whether packet i's reply is good. Returns the replies, in order."""
    start = time.monotonic()
    replies: list[bytes | None] = [None] * len(packets)
    todo = list(range(len(packets)))
    retries = 0
    while True:
        for i, r in zip(todo, _stub.transact([packets[i] for i in todo])):
            replies[i] = r
        todo = [i for i in todo if not ok(i, replies[i]) and replies[i] == b"E00" and _valid(addresses[i])]
        if not todo or retries >= RETRIES:
            break
        retries += 1
        time.sleep(0.001)
    if _LOG:
        try:
            with open(_LOG, "a") as f:
                f.write(f"{start:.4f} {len(packets)} {size} {1000 * (time.monotonic() - start):.2f} {retries} "
                        f"{packets[0][:12].decode('ascii', 'replace') if packets else '-'}\n")
        except OSError:
            pass
    return replies  # type: ignore[return-value]


def read_bytes(console_address: int, size: int) -> bytes:
    """Read memory; a small read may be answered from a block read up to CACHE_MS ago."""
    assert_hooked()
    if CACHE_MS <= 0 or not 0 < size <= BLOCK or not _valid(console_address) or not _valid(console_address + size - 1):
        return _read_fresh(console_address, size)
    first = console_address - console_address % BLOCK
    data = b""
    for block in range(first, console_address + size, BLOCK):
        now = time.monotonic()
        when, content = _stub.blocks.get(block, (0.0, b""))
        if not content or now - when > CACHE_MS / 1000:
            try:
                content = _read_fresh(block, BLOCK)
            except _Unreadable:
                return _read_fresh(console_address, size)   # perhaps only the rest of the block is unreadable
            _stub.blocks[block] = (now, content)
        data += content
    return data[console_address - first:console_address - first + size]


def _read_fresh(console_address: int, size: int) -> bytes:
    assert_hooked()
    spans = [(console_address + o, min(READ_CHUNK, size - o)) for o in range(0, size, READ_CHUNK)]
    # Errors are "E" and two digits; data is upper-case hex and may itself start with "E".
    replies = _exchange([b"m%x,%x" % (a, n) for a, n in spans], lambda i, r: len(r) == 2 * spans[i][1],
                        [a for a, _ in spans], size)
    out = bytearray()
    for (a, n), r in zip(spans, replies):
        if len(r) != 2 * n:
            raise _Unreadable(f"Could not read memory at {a}: GDB stub answered {r[:8]!r}")
        out += bytes.fromhex(r.decode("ascii"))
    return bytes(out)


def write_bytes(console_address: int, memory: bytes):
    assert_hooked()
    memory = bytes(memory)
    if not memory:
        return
    current = _read_fresh(console_address, len(memory))     # (if this fails, the write would fail too)
    diff = [i for i in range(len(memory)) if memory[i] != current[i]]
    if not diff:
        return                                   # already there: no `M`, no recompile in Dolphin
    console_address, memory = console_address + diff[0], memory[diff[0]:diff[-1] + 1]
    spans = [(console_address + o, memory[o:o + WRITE_CHUNK]) for o in range(0, len(memory), WRITE_CHUNK)]
    try:
        replies = _exchange([b"M%x,%x:%s" % (a, len(d), d.hex().encode()) for a, d in spans],
                            lambda i, r: r == b"OK", [a for a, _ in spans], len(memory))
    finally:
        _stub.blocks.clear()
    for (a, _), r in zip(spans, replies):
        if r != b"OK":
            raise RuntimeError(f"Could not write memory at {a}: GDB stub answered {r[:8]!r}")


# Typed reads and writes are big-endian, as the GameCube stores them (the real module byte-swaps them too).
def read_byte(console_address: int) -> int:
    return read_bytes(console_address, 1)[0]


def read_word(console_address: int) -> int:
    return struct.unpack(">I", read_bytes(console_address, 4))[0]


def read_float(console_address: int) -> float:
    return struct.unpack(">f", read_bytes(console_address, 4))[0]


def read_double(console_address: int) -> float:
    return struct.unpack(">d", read_bytes(console_address, 8))[0]


def write_byte(console_address: int, value: int):
    write_bytes(console_address, struct.pack(">B", value & 0xFF))


def write_word(console_address: int, value: int):
    write_bytes(console_address, struct.pack(">I", value & 0xFFFFFFFF))


def write_float(console_address: int, value: float):
    write_bytes(console_address, struct.pack(">f", value))


def write_double(console_address: int, value: float):
    write_bytes(console_address, struct.pack(">d", value))


def _valid(addr: int) -> bool:
    # MEM1 (24 MiB) and, for Wii games, MEM2 (64 MiB), cached or uncached, as the real module checks.
    return (0x80000000 <= addr < 0x81800000 or 0xC0000000 <= addr < 0xC1800000
            or 0x90000000 <= addr < 0x94000000 or 0xD0000000 <= addr < 0xD4000000)


def follow_pointers(console_address: int, pointer_offsets: list[int]) -> int:
    assert_hooked()
    addr = console_address
    for offset in pointer_offsets:
        addr = read_word(addr)
        if not _valid(addr):
            raise RuntimeError(f"Address {addr} is not valid")
        addr += offset
    return addr


class MemWatch:
    """The real module's word-sized watch entry, for clients that use it."""

    def __init__(self, label: str, console_address: int, is_pointer: bool):
        self.label, self.address, self.is_pointer = label, console_address, is_pointer
        self.offsets: list[int] = []
        self.value = 0

    def add_offset(self, offset: int):
        self.offsets.append(offset)

    def _target(self) -> int:
        return follow_pointers(self.address, self.offsets) if self.is_pointer else self.address

    def get_value(self):
        return self.value

    def read_memory_from_ram(self):
        try:
            self.value = read_word(self._target())
            return True
        except RuntimeError:
            return False

    def write_memory_from_string(self, value: str):
        try:
            write_word(self._target(), int(value, 0))
            return True
        except (RuntimeError, ValueError):
            return False
