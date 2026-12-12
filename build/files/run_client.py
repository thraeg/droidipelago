"""Start the Archipelago client that a world registers for this patch file.

usage (run from the Archipelago folder): python run_client.py <patch file> [client options: --connect ... --nogui]
                                         python run_client.py --component <name in Archipelago's launcher> [options]

Worlds register their client with Archipelago's launcher as a Component whose file_identifier recognises
their patch files (a community world's .apworld does this too). This finds the client component that
claims the patch file, the way the launcher does when a patch file is opened, and starts it in this process
(patch_ap.py, patch 11), so it reads commands from this process's input like the other clients. The
options after the patch file are given to the client as its command line.
"""
import os
import sys

name = sys.argv[2] if sys.argv[1] == "--component" else ""
patch = "" if name else os.path.abspath(sys.argv[1])
sys.argv = ["client"] + sys.argv[3 if name else 2:]
os.environ["AP_CLIENT_INPROCESS"] = "1"
sys.path.insert(0, os.getcwd())

import ModuleUpdate  # noqa: E402,F401  (as Archipelago's own entry points do)
import Utils  # noqa: E402,F401
import worlds  # noqa: E402,F401  (loads every world, the .apworld files in custom_worlds too)
from worlds.LauncherComponents import Type, components  # noqa: E402

if name:
    # The name as the launcher shows it. The options go to the component as its arguments, as the launcher passes them, and
    # stay on the command line for one that reads them there.
    named = [c for c in components if c.func and c.display_name.lower() == name.lower()]
    if not named:
        known = ", ".join(sorted(c.display_name for c in components if c.type == Type.CLIENT))
        print(f"!! Archipelago has no component named {name}. Its clients are: {known}", flush=True)
        sys.exit(3)
    print(f"run_client: {named[0].display_name}", flush=True)
    import inspect
    takes = inspect.signature(named[0].func).parameters.values()
    if any(p.kind is p.VAR_POSITIONAL for p in takes):
        named[0].func(*sys.argv[1:])
    else:
        named[0].func()
    sys.exit(0)

found = [c for c in components if c.type == Type.CLIENT and c.func and c.handles_file(patch)]
if not found:
    print(f"!! No Archipelago client is registered for {os.path.basename(patch)}.", flush=True)
    sys.exit(3)
print(f"run_client: {found[0].display_name}", flush=True)
found[0].func()
