"""Droidipelago: lets the PS2 worlds' PINE client reach ARMSX2 for Android.

The PS2 worlds carry a copy of pcsx2_interface/pine.py, which connects over TCP 127.0.0.1:<slot> only when
platform.system() is "Windows" and over a Unix socket otherwise. ARMSX2 on Android serves PINE on loopback TCP
(slot 28011), so inside DroidDeck the client must take the Windows branch. With DROIDIPELAGO_PINE_TCP=1 set,
this replaces the `system` name inside every module whose name ends in "pcsx2_interface.pine", as it is
imported, in this process and in any it spawns (they read sitecustomize too).

With DROIDIPELAGO_PINE_STATE set to a file name, it also writes "up" or "down" to that file whenever the
module's Pine connection changes state (after a connection attempt and after each request), so the launcher
can tell the player when ARMSX2 is not answering, whatever the game. Nothing else changes.
"""
import os
import sys

if os.environ.get("DROIDIPELAGO_PINE_TCP") == "1":
    import importlib.abc
    import importlib.machinery

    class _Loader(importlib.abc.Loader):
        """Wraps the real loader for this one module only (a zipped apworld shares one loader)."""
        def __init__(self, real):
            self._real = real

        def create_module(self, spec):
            return self._real.create_module(spec)

        def exec_module(self, module):
            self._real.exec_module(module)
            module.system = lambda: "Windows"
            _watch(module)

        def __getattr__(self, name):
            return getattr(self._real, name)

    _STATE = os.environ.get("DROIDIPELAGO_PINE_STATE")
    _last = [None]

    def _note(up):
        if not _STATE or _last[0] == up:
            return
        _last[0] = up
        try:
            with open(_STATE, "w") as f:
                f.write("up\n" if up else "down\n")
        except OSError:
            pass

    def _watch(module):
        pine = getattr(module, "Pine", None)
        if pine is None or not _STATE:
            return
        for name in ("_init_socket", "_send_request"):
            real = getattr(pine, name, None)
            if real is None:
                continue

            def wrapped(self, *args, _real=real, **kwargs):
                try:
                    return _real(self, *args, **kwargs)
                finally:
                    _note(bool(getattr(self, "_sock_state", False)))
            setattr(pine, name, wrapped)

    class _PineTcp(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path, target=None):
            if not name.endswith("pcsx2_interface.pine"):
                return None
            for finder in sys.meta_path:
                if finder is self or not hasattr(finder, "find_spec"):
                    continue
                spec = finder.find_spec(name, path, target)
                if spec is not None and spec.loader is not None:
                    spec.loader = _Loader(spec.loader)
                    return spec
            return None

    sys.meta_path.insert(0, _PineTcp())
