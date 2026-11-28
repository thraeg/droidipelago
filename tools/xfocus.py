"""Diagnostic: print which X window has input focus and the top-level windows. Optional arg: 'set <id>'."""
import ctypes
import ctypes.util
import sys

x = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
x.XOpenDisplay.restype = ctypes.c_void_p
x.XOpenDisplay.argtypes = [ctypes.c_char_p]
x.XDefaultRootWindow.restype = ctypes.c_ulong
x.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
x.XGetInputFocus.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_int)]
x.XQueryTree.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
                         ctypes.POINTER(ctypes.POINTER(ctypes.c_ulong)), ctypes.POINTER(ctypes.c_uint)]
x.XFetchName.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_char_p)]
x.XSetInputFocus.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
x.XFlush.argtypes = [ctypes.c_void_p]
x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
d = x.XOpenDisplay(None)
root = x.XDefaultRootWindow(d)
f, r = ctypes.c_ulong(), ctypes.c_int()
x.XGetInputFocus(d, ctypes.byref(f), ctypes.byref(r))
print("root 0x%x  focus 0x%x (%d)  revert %d" % (root, f.value, f.value, r.value))
rr, p, kids, n = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_uint()
x.XQueryTree(d, root, ctypes.byref(rr), ctypes.byref(p), ctypes.byref(kids), ctypes.byref(n))
for i in range(n.value):
    s = ctypes.c_char_p()
    x.XFetchName(d, kids[i], ctypes.byref(s))
    if s.value:
        print("  top 0x%x (%d) %r" % (kids[i], kids[i], s.value[:50]))
if len(sys.argv) > 2 and sys.argv[1] == "set":
    x.XSetInputFocus(d, int(sys.argv[2], 0), 2, 0)   # RevertToParent, CurrentTime
    x.XSync(d, 0)
    x.XGetInputFocus(d, ctypes.byref(f), ctypes.byref(r))
    print("focus now 0x%x" % f.value)
