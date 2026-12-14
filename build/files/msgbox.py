"""Show a message full screen, for a handheld that has no terminal and no dialog program.

usage: msgbox.py [--seconds N] [--title TEXT] [--foot TEXT] [--png FILE] [--ask | --progress | --stop] <message text>

The text is drawn with Pillow (both are part of the runtime) and put on screen with plain Xlib, so nothing
has to be installed on the device. It closes on a key press, a click or tap, or after N seconds (default
90; 0: only a key press or a tap closes it). --title replaces the heading, which by default says the game
could not start, and --foot the line at the bottom. --png also saves the picture, which the tests use to check what was shown.
Exit code 0 when the message was shown, 1 when it could not be.

--ask puts a Yes and a No button under the text and waits for one: a click or tap on a button, or Enter / Y for
yes and Escape / N for no. DroidDeck's touchscreen works as a touchpad (a tap clicks wherever the pointer
already is), so a click counts only after the pointer has moved since the question came up, and the pointer
starts on the heading. Exit code 0 for yes, 3 for no or when the time runs out (1 when nothing could be
shown); the last line printed is "msgbox: answer yes" or "msgbox: answer no".

--progress shows a bar with a line under it and a Cancel button, and follows what comes in on standard input: each
line is "<0 to 1000> <text>". It closes when standard input ends (exit code 0) or when the player cancels, with the
button (as for --ask, only after the pointer has moved) or Escape (exit code 3). fetch_part.py uses it.

--stop is the screen that stays up while a game is played in an Android app (the RetroArch app, Dolphin, Azahar,
ARMSX2), whose end is the end of the session. It has one button, Stop playing, and stopping by accident is made
hard (aputil.StopScreen): no key does anything, so the controller cannot stop the game, a tap counts only on the
button after the pointer has moved, and it then asks again on a second screen whose default (any key, or no
answer) is to keep playing; only a tap on its Stop button, the pointer moved there first, stops. Exit code 0 when
the player stopped ("msgbox: stop" is printed), 3 when N seconds ran out (never while the second screen is up),
1 when nothing could be shown. --png also saves the second screen, as <name>-confirm.png.
"""
import ctypes
import ctypes.util
import glob
import os
import select
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import aputil  # noqa: E402

args = sys.argv[1:]
seconds, png, title, foot, ask, progress, stop = 90.0, None, None, None, False, False, False
while args and args[0].startswith("--"):
    if args[0] == "--ask":
        ask = True
        args = args[1:]
        continue
    if args[0] == "--stop":
        stop = True
        args = args[1:]
        continue
    if args[0] == "--progress":
        progress, seconds = True, 0
        args = args[1:]
        continue
    if args[0] == "--seconds":
        seconds = float(args[1])
    elif args[0] == "--title":
        title = args[1]
    elif args[0] == "--foot":
        foot = args[1]
    elif args[0] == "--png":
        png = args[1]
    args = args[2:]
if title is None:
    title = ("Droidipelago needs your answer" if ask else "Playing in another app" if stop
             else "Droidipelago could not start the game")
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


margin = int(W * 0.07)
title_f = font(max(18, H // 18))
foot_f = font(max(12, H // 36))
# Buttons above the footer: two side by side (Yes on the left), or one in the middle
bh, bw, gap = int(H * 0.13), int(W * 0.30), int(W * 0.06)
by = H - int(H * 0.30)
yes_box = (W // 2 - gap // 2 - bw, by, W // 2 - gap // 2, by + bh)
no_box = (W // 2 + gap // 2, by, W // 2 + gap // 2 + bw, by + bh)
mid_box = cancel_box = (W // 2 - bw // 2, by, W // 2 + bw // 2, by + bh)
GREEN, GREY, RED = (46, 125, 72), (70, 76, 88), (140, 52, 52)


def compose(title, text, buttons, foot, reserve, wrap_title=False):
    """One screen as a picture: the heading, the text (made smaller until it fits above what reserve keeps free at
    the bottom), the buttons ([(box, label, colour)]) and the footer. Gives the picture, its drawing and the
    text's font."""
    img = Image.new("RGB", (W, H), (18, 22, 30))
    d = ImageDraw.Draw(img)
    title_lines = wrap(d, title, title_f, W - 2 * margin) if wrap_title else [title]
    size = max(14, H // 22)
    while True:                               # shrink the text until the whole message fits
        body_f = font(size)
        lines = wrap(d, text, body_f, W - 2 * margin)
        step = int(size * 1.35)
        if len(lines) * step <= H - int(H * reserve) or size <= 12:
            break
        size -= 2
    y = int(H * 0.08)
    for ln in title_lines:
        d.text((margin, y), ln, font=title_f, fill=(255, 196, 86))
        y += int(title_f.size * 1.25)
    y += int(title_f.size * 0.65)
    for ln in lines:
        d.text((margin, y), ln, font=body_f, fill=(236, 238, 242))
        y += step
    for box, label, fill in buttons:
        d.rectangle(box, fill=fill, outline=(236, 238, 242), width=3)
        tw = d.textlength(label, font=title_f)
        d.text(((box[0] + box[2] - tw) / 2, box[1] + (bh - title_f.size) / 2 - 2), label, font=title_f, fill=(255, 255, 255))
    foot_lines = wrap(d, foot, foot_f, W - 2 * margin)
    fy = H - int(H * 0.09) - (len(foot_lines) - 1) * int(foot_f.size * 1.3)
    for ln in foot_lines:
        d.text((margin, fy), ln, font=foot_f, fill=(150, 158, 170))
        fy += int(foot_f.size * 1.3)
    return img, d, body_f


# DroidDeck's touchscreen works as a touchpad: a drag moves the pointer, a tap clicks where it is
if ask:
    img, d, body_f = compose(title, text, [(yes_box, "Yes", GREEN), (no_box, "No", GREY)],
                             "Drag a finger to move the pointer onto Yes or No, then tap. Enter is yes, Escape is no. "
                             "No answer in %d seconds counts as no." % seconds, 0.52)
elif progress:
    img, d, body_f = compose(title, text, [(cancel_box, "Cancel", GREY)],
                             "To cancel, drag a finger to move the pointer onto Cancel, then tap; or press Escape. The next "
                             "time, it carries on from where it was.", 0.60, wrap_title=True)
elif stop:
    img, d, body_f = compose(title, text, [(mid_box, "Stop playing", GREY)], foot or (
        "To stop playing: drag a finger to move the pointer onto Stop playing, tap, and say so once more. The "
        "controller's buttons and the keys do nothing here, so the game cannot be stopped by accident."), 0.52)
    # The second screen: Keep playing where the first screen's button was, Stop away from it
    confirm_img = compose("Stop playing?", "This ends Droidipelago's session: it leaves the room, and nothing more is "
                          "sent to the room or the game until you start the game again from DroidDeck. The game in the "
                          "app is not closed, and the room keeps everything sent so far.",
                          [(yes_box, "Keep playing", GREEN), (no_box, "Stop", RED)],
                          "Keep playing, a key or the d-pad goes back to the game, and so does no answer within %d seconds. "
                          "To stop, drag a finger to move the pointer onto Stop, then tap." % aputil.StopScreen.CONFIRM_SECONDS, 0.52)[0]
    screen = aputil.StopScreen(mid_box, yes_box, no_box)
else:
    img, d, body_f = compose(title, text, [], foot or ("Tap the screen or press a key to close."
                             + (" This closes by itself after %d seconds." % seconds if seconds else "")), 0.30)
bar_y = int(H * 0.46)


def draw_progress(permille, label):
    """The bar and the line under it, onto the picture."""
    top, bottom = bar_y, bar_y + int(H * 0.05)
    d.rectangle((0, top - 4, W, by - 4), fill=(18, 22, 30))
    d.rectangle((margin, top, W - margin, bottom), fill=(44, 50, 62), outline=(150, 158, 170), width=2)
    filled = int((W - 2 * margin - 8) * max(0, min(1000, permille)) / 1000)
    if filled > 0:
        d.rectangle((margin + 4, top + 4, margin + 4 + filled, bottom - 4), fill=(86, 156, 255))
    d.text((margin, bottom + int(H * 0.025)), label, font=body_f, fill=(236, 238, 242))


def save_png():
    if png:
        try:
            img.save(png)
            if stop:
                confirm_img.save(os.path.splitext(png)[0] + "-confirm.png")
        except OSError:
            pass


if progress:
    draw_progress(0, "")
save_png()
if not dpy:
    print("msgbox: no X display")
    sys.exit(1)


def answer(yes):
    print("msgbox: answer %s after %.1f s shown" % ("yes" if yes else "no", shown), flush=True)
    sys.exit(0 if yes else 3)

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
x.XLookupKeysym.restype = ctypes.c_ulong
x.XLookupKeysym.argtypes = [ctypes.c_void_p, ctypes.c_int]
x.XSetErrorHandler(ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)(lambda a, b: 0))

depth = x.XDefaultDepth(dpy, scr)
win = x.XCreateSimpleWindow(dpy, x.XDefaultRootWindow(dpy), 0, 0, W, H, 0, 0, 0)
x.XStoreName(dpy, win, b"Droidipelago")
x.XSelectInput(dpy, win, (1 << 15) | (1 << 0) | (1 << 2) | ((1 << 6) if ask or progress or stop else 0))   # exposure, key, button, motion
x.XMapRaised(dpy, win)
gc = x.XCreateGC(dpy, win, 0, None)


def ximage(picture):
    """The picture as an XImage, with the buffer it draws from (which must outlive it)."""
    buf = ctypes.create_string_buffer(picture.tobytes("raw", "BGRX"))
    return buf, x.XCreateImage(dpy, x.XDefaultVisual(dpy, scr), depth, 2, 0, ctypes.cast(buf, ctypes.c_char_p), W, H, 32, 0)


data, xi = ximage(img)
if stop:
    screens = {"main": (data, xi), "confirm": ximage(confirm_img)}


def paint():
    if xi:
        x.XPutImage(dpy, win, gc, xi, 0, 0, 0, 0, W, H)
    x.XFlush(dpy)


paint()
x.XWarpPointer.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_int, ctypes.c_int,
                           ctypes.c_uint, ctypes.c_uint, ctypes.c_int, ctypes.c_int]


def pointer_to_heading():
    # DroidDeck's touchscreen works as a touchpad: a tap clicks wherever the pointer already is, which after
    # an earlier question can be over Yes. So the pointer starts on the heading, away from the buttons, and
    # (because DroidDeck puts its pointer back where it was a moment later) a click only answers once the
    # pointer has moved since the question came up: a tap without moving the pointer first does nothing.
    x.XWarpPointer(dpy, 0, win, 0, 0, 0, 0, W // 2, int(H * 0.11))
    x.XFlush(dpy)


if ask or progress or stop:
    pointer_to_heading()
print("msgbox: shown %dx%d depth %d" % (W, H, depth), flush=True)
ev = ctypes.create_string_buffer(256)
# The time limit counts only time the message was on screen. DroidDeck stops every process while the screen is
# off, and the wall clock (time.monotonic too) keeps going meanwhile, so a player who sleeps the handheld while
# reading would otherwise wake to a message that has gone, or a question answered "no" for them. Each loop step
# adds the time since the last one, but never more than STEP_CAP: a jump means the session was frozen.
STEP_CAP = 0.5


def follow_stdin():
    """--progress: draws what came in since the last look. False once standard input has ended."""
    global pending
    latest = None
    while select.select([0], [], [], 0)[0]:
        block = os.read(0, 4096)
        if not block:
            return False
        pending += block
        *whole, pending = pending.split(b"\n")
        latest = whole[-1] if whole else latest
    if latest is not None:
        n, _, label = latest.decode("utf-8", "replace").partition(" ")
        draw_progress(int(n) if n.isdigit() else 0, label)
        save_png()
        raw = img.tobytes("raw", "BGRX")
        ctypes.memmove(data, raw, len(raw))
        paint()
    return True


pending = b""
shown = 0.0
last = time.time()
moved = False
while not seconds or shown < seconds or stop and screen.phase == "confirm":
    now = time.time()
    step = now - last
    last = now
    if step > STEP_CAP:
        print("msgbox: %.0f s while the session was stopped (not counted)" % step, flush=True)
    shown += min(max(step, 0.0), STEP_CAP)
    if progress and not follow_stdin():
        print("msgbox: closed, the download has ended", flush=True)
        sys.exit(0)
    while x.XPending(dpy):
        x.XNextEvent(dpy, ev)
        kind = ctypes.cast(ev, ctypes.POINTER(ctypes.c_int))[0]
        if kind == 12:
            paint()
        elif stop and kind in (2, 4, 6):
            if kind == 6:
                screen.motion(shown)
                continue
            if kind == 2:
                go = screen.key(shown)
                if not go:
                    print("msgbox: key 0x%x does nothing here" % x.XLookupKeysym(ev, 0), flush=True)
            else:
                px, py = ctypes.cast(ctypes.addressof(ev) + 64, ctypes.POINTER(ctypes.c_int))[0:2]
                go = screen.click(px, py, shown)
            if go == "stop":
                print("msgbox: stop after %.1f s shown" % shown, flush=True)
                sys.exit(0)
            if go:
                print("msgbox: " + ("asked whether to stop" if go == "confirm" else "kept playing"), flush=True)
                data, xi = screens[go]
                paint()
                pointer_to_heading()
        elif kind == 6 and shown > 0.5:                # motion, not the pointer being put back
            moved = True
        elif kind in (2, 4) and progress:
            # as for --ask: a tap where the pointer happens to be must not cancel
            px, py = ctypes.cast(ctypes.addressof(ev) + 64, ctypes.POINTER(ctypes.c_int))[0:2]
            on_button = cancel_box[0] <= px <= cancel_box[2] and cancel_box[1] <= py <= cancel_box[3]
            if shown > 1.5 and (x.XLookupKeysym(ev, 0) == 0xff1b if kind == 2 else moved and on_button):
                print("msgbox: cancelled after %.1f s shown" % shown, flush=True)
                sys.exit(3)
        elif kind in (2, 4) and shown > 1.5 and ask:
            # XKeyEvent and XButtonEvent (64-bit layout): x, y at bytes 64 and 68
            if kind == 2:
                sym = x.XLookupKeysym(ev, 0)
                if sym in (0xff0d, 0xff8d, 0x79, 0x59):              # Return, KP_Enter, y, Y
                    answer(True)
                if sym in (0xff1b, 0x6e, 0x4e):                      # Escape, n, N
                    answer(False)
            elif moved:
                px, py = ctypes.cast(ctypes.addressof(ev) + 64, ctypes.POINTER(ctypes.c_int))[0:2]
                for box, yes in ((yes_box, True), (no_box, False)):
                    if box[0] <= px <= box[2] and box[1] <= py <= box[3]:
                        answer(yes)
        elif kind in (2, 4) and shown > 1.5:           # not a press that was already under way
            print("msgbox: closed by %s after %.1f s shown" % ("key" if kind == 2 else "click", shown), flush=True)
            sys.exit(0)
    if stop and screen.tick(shown):
        print("msgbox: kept playing (no answer)", flush=True)
        data, xi = screens["main"]
        paint()
        pointer_to_heading()
    if int(shown * 5) % 10 == 0:
        paint()                                                      # compositors that never send an expose
    time.sleep(0.1)
if ask:
    answer(False)
print("msgbox: closed after %d s" % seconds, flush=True)
if stop:
    sys.exit(3)
