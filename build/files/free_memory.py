#!/usr/bin/env python3
"""Has memory ready before the player starts a game in another app (launch-dolphin.sh).

An emulator such as Dolphin takes most of a GB within two seconds. Just after Droidipelago's own start nearly all memory
that is not in use holds copies of files, and Android cannot give those up that fast: it closes apps instead, DroidDeck's
session among them (docs/NATIVE-EMULATORS.md, "Memory when the game starts"). Run as a program, this frees the memory
and prints what it did. Standard library only.
"""
import time


def memory():
    """(free, available) memory in MB; (0, 0) when it cannot be read."""
    try:
        with open("/proc/meminfo") as f:
            kb = {line.split(":")[0]: int(line.split()[1]) for line in f}
        return kb["MemFree"] >> 10, kb["MemAvailable"] >> 10
    except (OSError, KeyError, ValueError, IndexError):
        return 0, 0


def make_room(want=1300, keep=1800, step=8):
    """Have about `want` MB of memory free, not just available. It takes the memory in small steps, which leaves
    Android the time to drop its copies of files, and gives it back at once. `keep`: stop while this much is still
    available. Returns how much it took, in MB."""
    free, available = memory()
    print(f"memory: {free} MB free, {available} MB available", flush=True)
    held = []
    try:
        while memory()[0] + len(held) * step < want and memory()[1] > keep and len(held) * step < 2 * want:
            held.append(b"\1" * (step << 20))                 # (memory counts only once it is written to)
            time.sleep(0.02)
    except MemoryError:
        pass
    took = len(held) * step
    held.clear()
    print(f"memory: {memory()[0]} MB free now", flush=True)
    return took


if __name__ == "__main__":
    make_room()
