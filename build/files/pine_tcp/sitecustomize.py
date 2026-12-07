"""Droidipelago: lets the PS2 worlds' PINE client reach ARMSX2 for Android.

The PS2 worlds carry a copy of pcsx2_interface/pine.py, which connects over TCP 127.0.0.1:<slot> only when
platform.system() is "Windows" and over a Unix socket otherwise. ARMSX2 on Android serves PINE on loopback TCP
(slot 28011), so inside DroidDeck the client must take the Windows branch. With DROIDIPELAGO_PINE_TCP=1 set,
this replaces the `system` name inside every module whose name ends in "pcsx2_interface.pine", as it is
imported, in this process and in any it spawns (they read sitecustomize too). Nothing else changes.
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

        def __getattr__(self, name):
            return getattr(self._real, name)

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
