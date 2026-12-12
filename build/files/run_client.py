"""Start the Archipelago client that a world registers for this patch file.

usage (run from the Archipelago folder): python run_client.py <patch file> [client options: --connect ... --nogui]

Worlds register their client with Archipelago's launcher as a Component whose file_identifier recognises
their patch files (a community world's .apworld does this too). This finds the client component that
claims the patch file, the way the launcher does when a patch file is opened, and starts it in this process
(patch_ap.py, patch 11), so it reads commands from this process's input like the other clients. The
options after the patch file are given to the client as its command line, and as arguments when its function
takes a list of them (*args): some clients (A Link Between Worlds, The Wind Waker) look only at those, and would
otherwise start without the room's address. Those that take one optional argument expect a room link there, so they
get none.
"""
import inspect
import os
import sys

patch = os.path.abspath(sys.argv[1])
sys.argv = ["client"] + sys.argv[2:]
os.environ["AP_CLIENT_INPROCESS"] = "1"
sys.path.insert(0, os.getcwd())

import ModuleUpdate  # noqa: E402,F401  (as Archipelago's own entry points do)
import Utils  # noqa: E402
import worlds  # noqa: E402,F401  (loads every world, the .apworld files in custom_worlds too)
from worlds.LauncherComponents import Type, components  # noqa: E402

# Archipelago's released app only warns when a world uses something outdated; run from source it stops the client.
Utils.deprecate = lambda message, *_a, **_k: print(f"run_client: outdated call: {message}", flush=True)

found = [c for c in components if c.type == Type.CLIENT and c.func and c.handles_file(patch)]
if not found:
    print(f"!! No Archipelago client is registered for {os.path.basename(patch)}.", flush=True)
    sys.exit(3)
print(f"run_client: {found[0].display_name}", flush=True)
# (As Archipelago's launcher does for the clients it starts: a client with no log of its own would print nothing.)
Utils.init_logging("".join(c for c in found[0].display_name if c.isalnum()), exception_logger="Client")
takes_list = any(p.kind is p.VAR_POSITIONAL for p in inspect.signature(found[0].func).parameters.values())
found[0].func(*(sys.argv[1:] if takes_list else ()))
