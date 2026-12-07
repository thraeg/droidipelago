"""Show a message full screen, for a handheld that has no terminal and no dialog program.

usage: msgbox.py [--seconds N] [--title TEXT] [--foot TEXT] [--png FILE] <message text>

The text is drawn with Pillow (both are part of the runtime) and put on screen with plain Xlib, so nothing
has to be installed on the device. It closes on a key press, a click or tap, or after N seconds (default
90; 0: only a key press or a tap closes it). --title replaces the heading, which by default says the game
could not start, and --foot the line at the bottom. --png also saves the picture, which the tests use to check what was shown.
Exit code 0 when the message was shown, 1 when it could not be.
"""
import ctypes
import ctypes.util
import glob
import os
import sys
import time

args = sys.argv[1:]
seconds, png, title, foot = 90.0, None, "Droidipelago could not start the game", None
while args and args[0].startswith("--"):
    if args[0] == "--seconds":
        seconds = float(args[1])
    elif args[0] == "--title":
        title = args[1]
    elif args[0] == "--foot":
        foot = args[1]
    elif args[0] == "--png":
        png = args[1]
    args = args[2:]
text = " ".join(args).strip() or "(no message)"

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

x = None
dpy = None
W, H = 1280, 720
try:
    x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
    x.XOpenDisplay.restype = ctypes.c_void_p
    x.XOpenDisplay.argtypes = [ctypes.c_char_p]
    for _ in range(40):                       # the session's display can take a while to come up
        dpy = x.XOpenDisplay(None)
        if dpy or not os.environ.get("DISPLAY"):
            break
        time.sleep(0.5)
except OSError as exc:
    print("msgbox: %s" % exc)
print("msgbox: DISPLAY=%s WAYLAND_DISPLAY=%s display %s" % (os.environ.get("DISPLAY"), os.environ.get("WAYLAND_DISPLAY"), "open" if dpy else "not available"), flush=True)
if dpy:
    for f in (x.XDefaultScreen, x.XDisplayWidth, x.XDisplayHeight, x.XDefaultDepth, x.XPending, x.XFlush):
        f.argtypes = [ctypes.c_void_p] + ([ctypes.c_int] if f in (x.XDisplayWidth, x.XDisplayHeight, x.XDefaultDepth) else [])
    scr = x.XDefaultScreen(dpy)
    W, H = x.XDisplayWidth(dpy, scr), x.XDisplayHeight(dpy, scr)


def font(size):
    here = os.path.dirname(os.path.abspath(__file__))
    for pat in ("runtime/python/lib/python3*/site-packages/kivy/data/fonts/Roboto-Regular.ttf",
                "runtime/python/lib/python3*/site-packages/kivy/data/fonts/DejaVuSans.ttf"):
        for p in glob.glob(os.path.join(here, pat)):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                pass
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def wrap(draw, s, fnt, width):
    lines = []
    for para in s.split("\n"):
        cur = ""
        for word in para.split(" "):
            # a single over-long word (a file name without spaces) is cut to fit
            while draw.textlength(word, font=fnt) > width and len(word) > 8:
                cut = len(word)
                while cut > 8 and draw.textlength(word[:cut], font=fnt) > width:
                    cut -= 1
                if cur:
                    lines.append(cur)
                    cur = ""
                lines.append(word[:cut])
                word = word[cut:]
            t = (cur + " " + word).strip() if cur else word
            if draw.textlength(t, font=fnt) <= width:
                cur = t
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines


img = Image.new("RGB", (W, H), (18, 22, 30))
d = ImageDraw.Draw(img)
margin = int(W * 0.07)
title_f = font(max(18, H // 18))
foot_f = font(max(12, H // 36))
size = max(14, H // 22)
while True:                                   # shrink the text until the whole message fits
    body_f = font(size)
    lines = wrap(d, text, body_f, W - 2 * margin)
    step = int(size * 1.35)
    if len(lines) * step <= H - int(H * 0.30) or size <= 12:
        break
    size -= 2
y = int(H * 0.08)
d.text((margin, y), title, font=title_f, fill=(255, 196, 86))
y += int(title_f.size * 1.9)
for ln in lines:
    d.text((margin, y), ln, font=body_f, fill=(236, 238, 242))
    y += step
d.text((margin, H - int(H * 0.09)),
       foot or "Tap the screen or press a key to close." + (" This closes by itself after %d seconds." % seconds if seconds else ""),
       font=foot_f, fill=(150, 158, 170))
if png:
    try:
        img.save(png)
    except OSError:
        pass
if not dpy:
    print("msgbox: no X display")
    sys.exit(1)

x.XDefaultRootWindow.restype = ctypes.c_ulong
x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x.XCreateSimpleWindow.restype = ctypes.c_ulong
x.XCreateSimpleWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
                                  ctypes.c_uint, ctypes.c_uint, ctypes.c_ulong, ctypes.c_ulong]
x.XStoreName.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_char_p]
x.XSelectInput.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_long]
x.XMapRaised.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
x.XCreateGC.restype = ctypes.c_void_p
x.XCreateGC.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p]
x.XDefaultVisual.restype = ctypes.c_void_p
x.XDefaultVisual.argtypes = [ctypes.c_void_p, ctypes.c_int]
x.XCreateImage.restype = ctypes.c_void_p
x.XCreateImage.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int,
                           ctypes.c_char_p, ctypes.c_uint, ctypes.c_uint, ctypes.c_int, ctypes.c_int]
x.XPutImage.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
                        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint, ctypes.c_uint]
x.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
x.XSetErrorHandler(ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(lambda a, b: 0))

depth = x.XDefaultDepth(dpy, scr)
win = x.XCreateSimpleWindow(dpy, x.XDefaultRootWindow(dpy), 0, 0, W, H, 0, 0, 0)
x.XStoreName(dpy, win, b"Droidipelago")
x.XSelectInput(dpy, win, (1 << 15) | (1 << 0) | (1 << 2))          # exposure, key press, button press
x.XMapRaised(dpy, win)
gc = x.XCreateGC(dpy, win, 0, None)
data = ctypes.create_string_buffer(img.tobytes("raw", "BGRX"))       # must outlive the XImage
xi = x.XCreateImage(dpy, x.XDefaultVisual(dpy, scr), depth, 2, 0, ctypes.cast(data, ctypes.c_char_p), W, H, 32, 0)


def paint():
    if xi:
        x.XPutImage(dpy, win, gc, xi, 0, 0, 0, 0, W, H)
    x.XFlush(dpy)


paint()
print("msgbox: shown %dx%d depth %d" % (W, H, depth), flush=True)
ev = ctypes.create_string_buffer(256)
start = time.time()
while not seconds or time.time() - start < seconds:
    while x.XPending(dpy):
        x.XNextEvent(dpy, ev)
        kind = ctypes.cast(ev, ctypes.POINTER(ctypes.c_int))[0]
        if kind == 12:
            paint()
        elif kind in (2, 4) and time.time() - start > 1.5:           # not a press that was already under way
            print("msgbox: closed by %s after %.1f s" % ("key" if kind == 2 else "click", time.time() - start), flush=True)
            sys.exit(0)
    if int((time.time() - start) * 5) % 10 == 0:
        paint()                                                      # compositors that never send an expose
    time.sleep(0.1)
print("msgbox: closed after %d s" % seconds, flush=True)
