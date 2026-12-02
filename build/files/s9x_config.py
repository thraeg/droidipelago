"""Prepares snes9x-nwa's settings file (snes9x.conf) before each start. Called by launch-snes9x.sh.

usage: s9x_config.py <snes9x.conf> <data folder> <fullscreen 0|1> <libSDL2 path> [audio driver]

Snes9x rewrites its settings file on exit, so the player's own changes (made in its menus) are kept; only what
the launcher depends on is set again every time: the network-access server SNI talks to, full screen, where
saves and states go, and saving the game's battery memory often (DroidDeck may end the session at any time).

Controller buttons are written when the file has none yet. Snes9x's GTK version reads controllers through
SDL's plain joystick interface, whose button numbers differ from controller to controller, so they are looked
up in SDL's own controller database through the same SDL library Snes9x uses: the buttons are placed where
they sit on a SNES pad (bottom = B, right = A, left = Y, top = X), the D-pad and the left stick both move,
L3 (left stick click) pauses and R3 (right stick click) leaves full screen to show Snes9x's menu bar.
"""
import ctypes
import os
import sys

conf, data, fullscreen, sdl_path = sys.argv[1:5]
audio = (sys.argv[5] if len(sys.argv) > 5 else "") or "pulse"


# ---- the file: "[Section]" headers and "Key = Value  # comment" lines
def load(path):
    lines = []
    if os.path.exists(path):
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    return lines


def find(lines, section, key):
    cur = None
    for i, l in enumerate(lines):
        s = l.strip()
        if s.startswith("[") and s.endswith("]"):
            cur = s[1:-1]
        elif cur == section and "=" in s and not s.startswith(("#", ";")):
            if s.split("=", 1)[0].strip() == key:
                return i
    return None


def get(lines, section, key):
    i = find(lines, section, key)
    if i is None:
        return None
    v = lines[i].split("=", 1)[1]
    return v.split(" #", 1)[0].strip()


def put(lines, section, key, value):
    i = find(lines, section, key)
    if i is not None:
        lines[i] = "%s = %s" % (key, value)
        return
    hdr = "[%s]" % section
    if hdr not in [l.strip() for l in lines]:
        lines += ["", hdr]
    at = [l.strip() for l in lines].index(hdr) + 1
    lines.insert(at, "%s = %s" % (key, value))


lines = load(conf)
first = not lines

put(lines, "Emulator Network Access", "EmulatorNetworkAccessEnabled", "true")
put(lines, "Display", "FullscreenOnOpen", "true" if fullscreen == "1" else "false")
put(lines, "Display", "ChangeDisplayResolution", "false")
for key, sub in (("SRAMDirectory", "saves"), ("SaveStateDirectory", "states"), ("CheatDirectory", "cheats"),
                 ("PatchDirectory", "patches"), ("ExportDirectory", "screenshots")):
    os.makedirs(os.path.join(data, sub), exist_ok=True)
    put(lines, "Files", key, os.path.join(data, sub))
put(lines, "Behavior", "PauseEmulationWhenFocusLost", "false")
# Esc (and R3) leaves full screen, which always brings the menu bar back. In Snes9x's "Esc toggles the menu
# bar" mode (0), going full screen with a game running hides the bar and leaving full screen does not show it.
put(lines, "Behavior", "DefaultESCKeyBehavior", "1")
put(lines, "Behavior", "PreventScreensaver", "true")
put(lines, "Emulation", "SaveSRAMEveryNSeconds", "10")
# Sound driver by position in this build's list (ALSA, PulseAudio, SDL: see 04c-snes9x.sh).
put(lines, "Sound", "Driver", str({"alsa": 0, "pulse": 1, "sdl": 2}.get(audio, 1)))
if first:
    put(lines, "Display", "HardwareAcceleration", "opengl")
    put(lines, "Display", "VSync", "true")
    put(lines, "Display", "MaintainAspectRatio", "true")
    put(lines, "Display", "ScaleToFit", "true")


# ---- controller
def has_controller_bindings():
    for pad in ("Joypad 0", "Joypad 5"):
        for k in ("A", "B", "Up"):
            if (get(lines, pad, k) or "").startswith("Joystick"):
                return True
    return False


# Layout of an Xbox-style controller on Linux, for a controller SDL has no profile for.
XPAD = {"a": ("button", 0, None), "b": ("button", 1, None), "x": ("button", 2, None), "y": ("button", 3, None),
        "leftshoulder": ("button", 4, None), "rightshoulder": ("button", 5, None), "back": ("button", 6, None),
        "start": ("button", 7, None), "leftstick": ("button", 9, None), "rightstick": ("button", 10, None),
        "dpup": ("hat", 0, 1), "dpright": ("hat", 0, 2), "dpdown": ("hat", 0, 4), "dpleft": ("hat", 0, 8),
        "leftx": ("axis", 0, None), "lefty": ("axis", 1, None)}

def probe():
    """(joystick number, axes, {SDL controller name: (kind, index, extra)}) of the first controller."""
    sdl = ctypes.CDLL(sdl_path)
    sdl.SDL_GameControllerMappingForDeviceIndex.restype = ctypes.c_void_p
    sdl.SDL_JoystickOpen.restype = ctypes.c_void_p
    sdl.SDL_JoystickNumAxes.argtypes = [ctypes.c_void_p]
    sdl.SDL_JoystickNameForIndex.restype = ctypes.c_char_p
    sdl.SDL_free.argtypes = [ctypes.c_void_p]
    if sdl.SDL_Init(0x200 | 0x2000) != 0:                    # joystick + game controller
        return None
    try:
        n = sdl.SDL_NumJoysticks()
        print("s9x_config: %d joystick(s)" % n)
        first_axes = None
        for idx in range(n):
            js = sdl.SDL_JoystickOpen(idx)
            axes = sdl.SDL_JoystickNumAxes(js) if js else 0
            name = (sdl.SDL_JoystickNameForIndex(idx) or b"?").decode("utf-8", "replace")
            if first_axes is None:
                first_axes = axes
            if not sdl.SDL_IsGameController(idx):
                print("s9x_config: joystick %d (%s) is not in SDL's controller list" % (idx + 1, name))
                continue
            p = sdl.SDL_GameControllerMappingForDeviceIndex(idx)
            mapping = ctypes.string_at(p).decode("utf-8", "replace") if p else ""
            if p:
                sdl.SDL_free(p)
            binds = {}
            for item in mapping.split(",")[2:]:
                if ":" not in item:
                    continue
                k, v = item.split(":", 1)
                k = k.lstrip("+-")
                if v.startswith("b") and v[1:].isdigit():
                    binds[k] = ("button", int(v[1:]), None)
                elif v.startswith("h") and "." in v:
                    h, bit = v[1:].split(".")
                    binds[k] = ("hat", int(h), int(bit))
                elif v.lstrip("+-~").startswith("a"):
                    binds[k] = ("axis", int(v.lstrip("+-~")[1:].rstrip("~")), v[0] if v[0] in "+-" else None)
            print("s9x_config: joystick %d (%s): %s" % (idx + 1, name, mapping.split(",", 2)[-1][:200]))
            return idx, axes, binds
        if first_axes is not None:
            print("s9x_config: no known controller; using the usual Linux layout of an Xbox-style controller")
            return 0, first_axes, XPAD
    finally:
        sdl.SDL_Quit()
    return None


def bindings(joy, axes, b):
    dev = joy + 1

    def btn(name):
        kind, i, extra = b.get(name, (None, None, None))
        if kind == "button":
            return "Joystick %d Button %d" % (dev, i)
        if kind == "hat":                                     # Snes9x numbers a hat as two axes after the real ones
            up_down = extra in (1, 4)
            axis = axes + i * 2 + (0 if up_down else 1)
            sign = "+" if extra in (1, 2) else "-"            # up and right are "+", down and left "-"
            return "Joystick %d Axis %d %s 50%%" % (dev, axis, sign)
        if kind == "axis":                                    # a trigger or a digital pad reported as an axis
            return "Joystick %d Axis %d %s 50%%" % (dev, i, extra or "+")
        return None

    def stick(axis_name, sign):
        kind, i, _ = b.get(axis_name, (None, None, None))
        return "Joystick %d Axis %d %s 50%%" % (dev, i, sign) if kind == "axis" else None

    # Keys are Snes9x's own names for each binding (gtk_control.cpp, b_links), not its dialog's widget names.
    pad = {"Up": btn("dpup"), "Down": btn("dpdown"), "Left": btn("dpleft"), "Right": btn("dpright"),
           "B": btn("a"), "A": btn("b"), "Y": btn("x"), "X": btn("y"),
           "L": btn("leftshoulder"), "R": btn("rightshoulder"), "Start": btn("start"), "Select": btn("back")}
    pad2 = {"Up": stick("lefty", "-"), "Down": stick("lefty", "+"),
            "Left": stick("leftx", "-"), "Right": stick("leftx", "+")}
    keys = {"GTK_pause": btn("leftstick"), "GTK_fullscreen": btn("rightstick")}
    return pad, pad2, keys


if os.environ.get("S9X_REMAP") == "1" or not has_controller_bindings():
    try:
        found = probe()
    except OSError as e:
        print("s9x_config: SDL not usable (%s)" % e)
        found = None
    if found:
        pad, pad2, keys = bindings(*found)
        for k, v in pad.items():
            if v:
                put(lines, "Joypad 0", k, v)
        for k, v in pad2.items():
            if v:
                put(lines, "Joypad 5", k, v)
        for k, v in keys.items():
            if v:
                put(lines, "Shortcuts", k, v)
        print("s9x_config: controller buttons written: " + ", ".join("%s=%s" % kv for kv in pad.items()))
    else:
        print("s9x_config: no controller found; Snes9x keeps its keyboard controls")

os.makedirs(os.path.dirname(conf), exist_ok=True)
with open(conf, "w", encoding="utf-8") as f:
    f.write("\n".join(lines).strip("\n") + "\n")
print("s9x_config: wrote %s" % conf)
