"""Keep BizHawk's tool windows from covering the game.

DroidDeck's game mode (gamescope) shows one window full screen and tends to pick the newest one, which is
BizHawk's "Lua Console". The console has to stay open for the Archipelago connector to run, but it does
not have to be visible, so this withdraws it from the screen whenever it appears.

usage: hidewin.py [seconds to keep watching, default: until the X display goes away] [window title ...]
"""
import ctypes
import ctypes.util
import sys
import time

TITLES = [t.encode() for t in (sys.argv[2:] or ["Lua Console"])]
LIMIT = float(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] != "0" else None

x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
x.XOpenDisplay.restype = ctypes.c_void_p
x.XOpenDisplay.argtypes = [ctypes.c_char_p]
x.XDefaultRootWindow.restype = ctypes.c_ulong
x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x.XQueryTree.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
                         ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)), ctypes.POINTER(ctypes.c_uint)]
x.XFetchName.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_char_p)]
x.XFree.argtypes = [ctypes.c_void_p]
x.XWithdrawWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int]
x.XDefaultScreen.argtypes = [ctypes.c_void_p]
x.XFlush.argtypes = [ctypes.c_void_p]


class Attr(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int), ("width", ctypes.c_int), ("height", ctypes.c_int),
                ("border_width", ctypes.c_int), ("depth", ctypes.c_int), ("visual", ctypes.c_void_p),
                ("root", ctypes.c_ulong), ("klass", ctypes.c_int), ("bit_gravity", ctypes.c_int),
                ("win_gravity", ctypes.c_int), ("backing_store", ctypes.c_int), ("backing_planes", ctypes.c_ulong),
                ("backing_pixel", ctypes.c_ulong), ("save_under", ctypes.c_int), ("colormap", ctypes.c_ulong),
                ("map_installed", ctypes.c_int), ("map_state", ctypes.c_int), ("pad", ctypes.c_char * 64)]


x.XGetWindowAttributes.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(Attr)]
# Errors (a window closing mid-query) must not kill the process.
HANDLER = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
_ignore = HANDLER(lambda d, e: 0)
x.XSetErrorHandler(_ignore)

dpy = None
for _ in range(60):
    dpy = x.XOpenDisplay(None)
    if dpy:
        break
    time.sleep(1)
if not dpy:
    sys.exit("hidewin: no X display")
root = x.XDefaultRootWindow(dpy)
screen = x.XDefaultScreen(dpy)


def children(w):
    r, p, kids, n = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint()
    if not x.XQueryTree(dpy, w, ctypes.byref(r), ctypes.byref(p), ctypes.byref(kids), ctypes.byref(n)):
        return []
    out = [kids[i] for i in range(n.value)]
    if kids:
        x.XFree(kids)
    return out


def name(w):
    s = ctypes.c_char_p()
    if x.XFetchName(dpy, w, ctypes.byref(s)) and s.value is not None:
        v = s.value
        x.XFree(s)
        return v
    return b""


start = time.time()
hidden = 0
while LIMIT is None or time.time() - start < LIMIT:
    kids = children(root)
    if not kids and hidden:
        break
    # Window managers that reparent put the real window one or two levels below the root.
    level2 = [c for w in kids for c in children(w)]
    for w in kids + level2 + [c for w in level2 for c in children(w)]:
        a = Attr()
        if not x.XGetWindowAttributes(dpy, w, ctypes.byref(a)) or a.map_state != 2:   # 2 = IsViewable
            continue
        if name(w) in TITLES:
            x.XWithdrawWindow(dpy, w, screen)
            x.XFlush(dpy)
            hidden += 1
            print("hidewin: hid %r (0x%x)" % (name(w), w), flush=True)
    time.sleep(1.5)
