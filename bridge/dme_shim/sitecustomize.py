"""Send every import of a `dolphin_memory_engine*` module to the shim next to this file.

Unofficial; not affiliated with or endorsed by Archipelago, Dolphin or Dolphin Memory Engine.

Python imports `sitecustomize` at startup from the first folder on sys.path that has one, so putting this
folder on PYTHONPATH is enough. Most GameCube clients `import dolphin_memory_engine` and find the shim through
PYTHONPATH alone, but some bring their own build of the module:
- Paper Mario TTYD imports it as `dolphin_memory_engine_ttyd`.
- Pikmin 2 unpacks its own copy (1.3.2) to the temp folder, puts that folder first on sys.path, deletes
  `dolphin_memory_engine` from sys.modules and imports it again.

A finder placed first on sys.meta_path answers for any top-level name that starts with
`dolphin_memory_engine`, before sys.path is searched, and always hands back one and the same module object.
That matters: Dolphin's GDB stub takes one connection per boot, so the shim must not run a second time and
open another.
"""
import importlib.abc
import importlib.util
import os
import sys

_PREFIX = "dolphin_memory_engine"
_HERE = os.path.dirname(os.path.abspath(__file__))


class _ShimFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    module = None

    def find_spec(self, name, path=None, target=None):
        if "." in name or not name.startswith(_PREFIX):
            return None
        return importlib.util.spec_from_loader(name, self, is_package=True)

    def create_module(self, spec):
        if _ShimFinder.module is None:
            real = importlib.util.spec_from_file_location(
                _PREFIX, os.path.join(_HERE, _PREFIX, "__init__.py"),
                submodule_search_locations=[os.path.join(_HERE, _PREFIX)])
            module = importlib.util.module_from_spec(real)
            real.loader.exec_module(module)
            _ShimFinder.module = module
        return _ShimFinder.module

    def exec_module(self, module):
        pass                                     # already run once, in create_module


if not any(isinstance(f, _ShimFinder) for f in sys.meta_path):
    sys.meta_path.insert(0, _ShimFinder())
