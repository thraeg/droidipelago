"""Archipelago's own client for a Windows game that runs under Proton (DroidDeck's "Start without Steam"),
started from Droidipelago's x86-64 Linux side.

Undertale and Wargroove have no mod that talks to the room: the game reads and writes small files, and
Archipelago's client for the game passes them to and from the room. On Windows the clients find those files
through %LOCALAPPDATA% and %APPDATA%; on Linux they have to be told where the game's Wine prefix keeps them.

usage (from Archipelago's folder):
  proton_client.py undertale <prefix user folder> [--connect host:port] [--password pw] [--nogui]
  proton_client.py wargroove <prefix user folder> <game folder> [--connect host:port] [--password pw] [--nogui]

<prefix user folder> is <compatdata>/<appid>/pfx/drive_c/users/steamuser (Proton's user is always steamuser).
"""
import os
import sys


def undertale(user, args):
    import UndertaleClient
    from CommonClient import get_base_parser
    opts = get_base_parser().parse_args(args)
    save = os.path.join(user, "AppData", "Local", "UNDERTALE")
    os.makedirs(save, exist_ok=True)
    init = UndertaleClient.UndertaleContext.__init__

    # Its main() makes the context with no room and the Windows-only save path ("%localappdata%" is not
    # expanded on Linux); give it the prefix's folder and the room from the command line.
    def patched_init(self, server_address, password):
        init(self, opts.connect or server_address, opts.password or password)
        self.save_game_folder = save
        # (The slot, so that it is not asked for; Droidipelago's patched CommonClient also reads AP_SLOT.)
        self.username = os.environ.get("AP_SLOT") or None

    UndertaleClient.UndertaleContext.__init__ = patched_init
    UndertaleClient.Utils.init_logging("UndertaleClient", exception_logger="Client")
    UndertaleClient.main()


def wargroove(user, game, args):
    # The client looks for %APPDATA% as the environment variable "appdata" (it has no other name on Linux),
    # and for wargroove64.exe under its root_directory setting, where it also keeps its exchange folder (AP).
    os.environ["appdata"] = os.path.join(user, "AppData", "Roaming")
    os.makedirs(os.path.join(os.environ["appdata"], "Chucklefish", "Wargroove", "save"), exist_ok=True)
    from worlds.wargroove import WargrooveWorld
    WargrooveWorld.settings.root_directory = game
    from worlds.wargroove import Client
    init = Client.WargrooveContext.__init__

    def patched_init(self, server_address, password):
        init(self, server_address, password)
        self.username = os.environ.get("AP_SLOT") or None

    # Without its window (--nogui) the client fails on joining the room, at self.ui.update_tracker() in
    # on_package (Archipelago 0.6.8): stand in a window that does nothing.
    class NoWindow:
        # (Any other call the client or CommonClient makes on its window does nothing too.)
        def __getattr__(self, name):
            return lambda *a, **k: None

    def patched_run_cli(self):
        if self.ui is None:
            self.ui = NoWindow()
        return Client.CommonContext.run_cli(self)

    Client.WargrooveContext.__init__ = patched_init
    if "--nogui" in args:
        Client.WargrooveContext.run_cli = patched_run_cli
    from worlds.wargroove.Client import launch
    import Utils
    Utils.init_logging("WargrooveClient", exception_logger="Client")
    launch(*args)


if __name__ == "__main__":
    sys.path.insert(0, os.getcwd())
    game, user = sys.argv[1], sys.argv[2]
    if game == "undertale":
        undertale(user, sys.argv[3:])
    elif game == "wargroove":
        wargroove(user, sys.argv[3], sys.argv[4:])
    else:
        sys.exit(f"proton_client.py: no client for {game}")
