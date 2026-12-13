"""Start the Archipelago client that a world registers for this patch file.

usage (run from the Archipelago folder): python run_client.py <patch file> [client options: --connect ... --nogui]
                                         python run_client.py --component <name in Archipelago's launcher> [options]

Worlds register their client with Archipelago's launcher as a Component whose file_identifier recognises
their patch files (a community world's .apworld does this too). This finds the client component that
claims the patch file, the way the launcher does when a patch file is opened, and starts it in this process
(patch_ap.py, patch 11), so it reads commands from this process's input like the other clients. The
options after the patch file are given to the client as its command line, and as arguments when its function
takes a list of them (*args): some clients (A Link Between Worlds, The Wind Waker) look only at those, and would
otherwise start without the room's address. Those that take one optional argument expect a room link there, so they
get none.

A game with no patch file names its client instead (--component), as Archipelago's launcher lists it; "A|B" takes the
first of the names that an installed world registers (Mario & Luigi: Dream Team's client comes in two .apworlds).

Clients of GameCube games also get stay_in_room(), those of 3DS games read_game_again() (both below).
"""
import contextvars
import inspect
import os
import sys

name = sys.argv[2] if sys.argv[1] == "--component" else ""
patch = "" if name else os.path.abspath(sys.argv[1])
sys.argv = ["client"] + sys.argv[3 if name else 2:]
os.environ["AP_CLIENT_INPROCESS"] = "1"
sys.path.insert(0, os.getcwd())

import ModuleUpdate  # noqa: E402,F401  (as Archipelago's own entry points do)
import Utils  # noqa: E402
import worlds  # noqa: E402,F401  (loads every world, the .apworld files in custom_worlds too)
from worlds.LauncherComponents import Type, components  # noqa: E402

# Archipelago's released app only warns when a world uses something outdated; run from source it stops the client.
Utils.deprecate = lambda message, *_a, **_k: print(f"run_client: outdated call: {message}", flush=True)



def stay_in_room():
    """Keeps a client for Dolphin in the room while its game is not running.

    Many of these clients (Paper Mario: The Thousand-Year Door, The Wind Waker, Battle for Bikini Bottom, ...) leave the
    room each time they do not find the game. Archipelago's disconnect() waits for the connection to end, and when it is
    called while that connection is still being made, nothing ends it: the client then never looks for the game again,
    and Dolphin stays at the black screen at which it waits for the client. On a computer the client starts the game
    itself, so this is rarely seen; here it starts well before the player opens Dolphin. Without the hang, the client
    would leave and join the room every few seconds, which the other players see.

    So disconnect() does nothing while the game cannot be reached, unless it is for a new connection or was asked for
    with /disconnect. It is replaced on the object, not in the class: some clients' own version also forgets the slot."""
    import CommonClient
    import dolphin_memory_engine
    meant = contextvars.ContextVar("meant", default=False)
    init, command = CommonClient.CommonContext.__init__, CommonClient.ClientCommandProcessor._cmd_disconnect

    def new_init(self, *args, **kwargs):
        init(self, *args, **kwargs)
        leave, connect = self.disconnect, self.connect

        async def new_disconnect(*a, **k):
            if meant.get() or dolphin_memory_engine.is_hooked():
                await leave(*a, **k)

        async def new_connect(*a, **k):
            token = meant.set(True)
            try:
                await connect(*a, **k)
            finally:
                meant.reset(token)
        self.disconnect, self.connect = new_disconnect, new_connect

    def new_command(self):
        # (The task it starts gets a copy of this context.)
        return contextvars.copy_context().run(lambda: (meant.set(True), command(self))[1])
    new_command.__doc__ = command.__doc__            # (the text /help shows)
    CommonClient.CommonContext.__init__ = new_init
    CommonClient.ClientCommandProcessor._cmd_disconnect = new_command
    CommonClient.ClientCommandProcessor.commands["disconnect"] = new_command


def read_game_again():
    """Lets a client for Azahar join its room again after the connection to the room was lost.

    The A Link Between Worlds client takes the player's name from the game, once, when it finds the game. Archipelago
    forgets the name whenever the connection to the room ends or cannot be made (reset_server_state()), and the client
    then waits for the name for good: a room that was still starting, or a handheld that slept, left the player in a
    game that neither sent nor received anything. So each time the room asks who is playing, the client is made to look
    for the game anew, and reads the name from it."""
    import CommonClient
    init = CommonClient.CommonContext.__init__

    def new_init(self, *args, **kwargs):
        init(self, *args, **kwargs)
        answer = self.server_auth

        async def new_server_auth(*a, **k):
            if not self.auth and getattr(self, "interface_connected", False):
                self.show_citra_connect_message = True           # (so that the log tells when the game is not there)
                self.interface_connected = False
            await answer(*a, **k)
        self.server_auth = new_server_auth
    CommonClient.CommonContext.__init__ = new_init


if name:
    # The name as the launcher shows it (a PC game's recipe names its client this way, client: component); "A|B" takes the
    # first of the names that Archipelago has (a world's nightly client and its released one, say).
    found = [c for n in name.split("|") for c in components if c.func and c.display_name.lower() == n.lower()][:1]
    if not found:
        known = ", ".join(sorted(c.display_name for c in components if c.type == Type.CLIENT))
        print(f"!! Archipelago has no component named {name}. Its clients are: {known}", flush=True)
        sys.exit(3)
else:
    found = [c for c in components if c.type == Type.CLIENT and c.func and c.handles_file(patch)]
    if not found:
        print(f"!! No Archipelago client is registered for {os.path.basename(patch)}.", flush=True)
        sys.exit(3)
print(f"run_client: {found[0].display_name}", flush=True)
# (As Archipelago's launcher does for the clients it starts: a client with no log of its own would print nothing.)
Utils.init_logging("".join(c for c in found[0].display_name if c.isalnum()), exception_logger="Client")
if os.environ.get("DROIDIPELAGO_DOLPHIN_STATE"):          # set by launch.sh for games played in Dolphin
    stay_in_room()
if os.environ.get("DROIDIPELAGO_AZAHAR"):                 # the same, for games played in Azahar
    read_game_again()
takes_list = any(p.kind is p.VAR_POSITIONAL for p in inspect.signature(found[0].func).parameters.values())
found[0].func(*(sys.argv[1:] if takes_list else ()))
