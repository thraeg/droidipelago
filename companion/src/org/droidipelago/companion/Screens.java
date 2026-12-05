package org.droidipelago.companion;

import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.text.InputType;
import android.text.format.DateFormat;
import android.util.TypedValue;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.EditorInfo;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * The app's own screens, which work with no game running: which game to play next, the room for it, and
 * the settings in settings.conf. Everything is read from and written to the player's Droidipelago folder,
 * in the same plain files a player can edit by hand.
 */
final class Screens {
    static final int BG = Color.rgb(0x10, 0x14, 0x18), PANEL = Color.rgb(0x1a, 0x20, 0x26),
        TEXT = Color.rgb(0xe6, 0xe9, 0xec), DIM = Color.rgb(0x8b, 0x94, 0x9e), ACCENT = Color.rgb(0x58, 0xa6, 0xff),
        BAD = Color.rgb(0xff, 0x7b, 0x72), FIELD = Color.rgb(0x0d, 0x11, 0x17), BUTTON = Color.rgb(0x2d, 0x33, 0x3b);
    static final String SETTINGS = "settings.conf";

    private final MainActivity a;
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private int token;                        // a screen still loading is not shown once another was asked for

    Screens(MainActivity a) {
        this.a = a;
    }

    void shutdown() {
        io.shutdownNow();
    }

    // ---------------------------------------------------------------- building blocks

    int dp(float v) {
        return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, a.getResources().getDisplayMetrics());
    }

    LinearLayout column() {
        LinearLayout l = new LinearLayout(a);
        l.setOrientation(LinearLayout.VERTICAL);
        l.setPadding(dp(14), dp(10), dp(14), dp(24));
        return l;
    }

    ScrollView scroll(View inner) {
        ScrollView s = new ScrollView(a);
        s.setBackgroundColor(BG);
        s.setFillViewport(true);
        s.addView(inner);
        return s;
    }

    TextView text(LinearLayout parent, String s, float sp, int color, boolean bold) {
        TextView t = new TextView(a);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setPadding(0, dp(4), 0, dp(4));
        parent.addView(t);
        return t;
    }

    TextView heading(LinearLayout p, String s) {
        TextView t = text(p, s, 19, TEXT, true);
        t.setPadding(0, dp(12), 0, dp(2));
        return t;
    }

    TextView note(LinearLayout p, String s) {
        return text(p, s, 14, DIM, false);
    }

    Button button(LinearLayout p, String label, View.OnClickListener click) {
        Button b = new Button(a);
        b.setText(label);
        b.setAllCaps(false);
        b.setTextColor(TEXT);
        b.setTextSize(16);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(BUTTON);
        bg.setCornerRadius(dp(6));
        bg.setStroke(dp(1), Color.rgb(0x44, 0x4c, 0x56));
        b.setBackground(bg);
        b.setOnClickListener(click);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(46));
        lp.topMargin = dp(8);
        b.setPadding(dp(16), 0, dp(16), 0);
        p.addView(b, lp);
        return b;
    }

    EditText field(LinearLayout p, String label, String value, String hint, int type) {
        text(p, label, 15, TEXT, false).setPadding(0, dp(10), 0, 0);
        EditText e = new EditText(a);
        e.setText(value);
        e.setHint(hint);
        e.setHintTextColor(DIM);
        e.setTextColor(TEXT);
        e.setTextSize(16);
        e.setSingleLine(true);
        e.setInputType(type);
        e.setTypeface(Typeface.DEFAULT);             // a password field would otherwise switch to monospace
        e.setImeOptions(EditorInfo.IME_ACTION_DONE);
        e.setBackgroundColor(FIELD);
        e.setPadding(dp(10), dp(8), dp(10), dp(8));
        p.addView(e, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        return e;
    }

    void toast(String s) {
        Toast.makeText(a, s, Toast.LENGTH_SHORT).show();
    }

    private void runningNote(LinearLayout p) {
        if (a.gameRunning()) note(p, "A game is running now. Changes here are used the next time you start Droidipelago.");
    }

    /** A screen still loading is not shown after all (the player, or a game starting, moved to the Game tab). */
    void cancel() {
        token++;
    }

    /** Loads off the main thread, then builds the screen, unless another screen was asked for meanwhile. */
    private <T> void load(java.util.concurrent.Callable<T> work, java.util.function.Consumer<T> show) {
        int mine = ++token;
        LinearLayout c = column();
        note(c, "Reading the Droidipelago folder...");
        a.setScreen(scroll(c));
        io.execute(() -> {
            T data;
            try {
                data = work.call();
            } catch (Exception e) {
                data = null;
            }
            T d = data;
            a.runOnUiThread(() -> {
                if (mine != token || a.isFinishing()) return;
                if (d == null) {
                    LinearLayout err = column();
                    heading(err, "The Droidipelago folder could not be read");
                    note(err, "It may have been moved, renamed or deleted, or its SD card taken out. Choose it again under Settings.");
                    a.setScreen(scroll(err));
                } else {
                    show.accept(d);
                }
            });
        });
    }

    private Conf settings(Folder f) {
        return new Conf(f.readText(f.rootId, SETTINGS), false);
    }

    /** Changes one line of settings.conf, re-reading it first so a hand edit made meanwhile is kept. */
    boolean saveSetting(String key, String value) {
        Folder f = a.folder;
        if (f == null) return false;
        try {
            Conf c = settings(f);
            c.set(key, value);
            f.writeText(f.rootId, SETTINGS, c.text());
            return true;
        } catch (IOException | RuntimeException e) {
            toast("Could not save settings.conf: " + e.getMessage());
            return false;
        }
    }

    // ---------------------------------------------------------------- no folder yet

    void showSetup(String problem) {
        token++;
        LinearLayout c = column();
        heading(c, "Choose your Droidipelago folder");
        if (problem != null) text(c, problem, 15, BAD, false);
        note(c, "To choose the game, the room and the settings here, the app needs to reach the Droidipelago folder"
            + " you unzipped (the one with Droidipelago.sh, patches and roms in it).");
        note(c, "Press the button, open that folder in Android's folder picker (it may be at the top of internal storage,"
            + " in Download, or on an SD card), and press \"Use this folder\", then \"Allow\". The app can then read and"
            + " change that folder only, nothing else on the handheld.");
        button(c, "Choose the Droidipelago folder", v -> a.pickFolder());
        heading(c, "No Droidipelago folder yet?");
        note(c, "The app can download Droidipelago and set up the folder for you.");
        button(c, "Download Droidipelago", v -> a.updates.showFirstRun());
        note(c, "Not needed for the Game tab: the game's page appears there by itself while a game runs.");
        a.setScreen(scroll(c));
    }

    // ---------------------------------------------------------------- Play next

    static final class PlayData {
        List<Game> games;
        String chosen;
    }

    void showPlay() {
        Folder f = a.folder;
        load(() -> {
            PlayData d = new PlayData();
            d.games = Game.scan(f);
            d.chosen = settings(f).get("GAME");
            return d;
        }, this::buildPlay);
    }

    private void buildPlay(PlayData d) {
        LinearLayout c = column();
        heading(c, "Which game to play next");
        note(c, "Droidipelago starts the game chosen here when you open its tile in DroidDeck.");
        runningNote(c);
        Game chosen = null;
        if (d.chosen != null && !d.chosen.isEmpty()) {
            for (Game g : d.games) if (g.file.name.equals(d.chosen)) chosen = g;
            if (chosen == null) {
                text(c, "The game chosen before (" + d.chosen + ") is no longer in the patches folder, so the newest one starts.", 15, BAD, false);
            }
        }
        if (d.games.isEmpty()) {
            text(c, "There are no games yet.", 16, TEXT, false);
            note(c, "Press ⊕ at the top (or the button below) to add one: the patch file from your room's page, or the"
                + " details of a game that has no patch file.");
        } else {
            RadioGroup rg = new RadioGroup(a);
            rg.setOrientation(RadioGroup.VERTICAL);
            List<RadioButton> buttons = new ArrayList<>();
            RadioButton auto = radio(rg, "The newest file (automatic)",
                "Now: " + d.games.get(0).title() + ". A patch file you add later is played next by itself.");
            buttons.add(auto);
            for (Game g : d.games) {
                String when = DateFormat.getMediumDateFormat(a).format(new Date(g.file.modified)) + " "
                    + DateFormat.getTimeFormat(a).format(new Date(g.file.modified));
                buttons.add(radio(rg, g.title(), g.file.name + "  (" + when + (g.gameFile ? ", game file" : "") + ")"));
            }
            int sel = chosen == null ? 0 : 1 + d.games.indexOf(chosen);
            buttons.get(sel).setChecked(true);
            c.addView(rg);
            note(c, "A file chosen here keeps being played until you choose another one, even after you add new patch"
                + " files. Choose \"The newest file\" to go back to that.");
            Game[] next = {chosen != null ? chosen : d.games.get(0)};
            Button check = button(c, "Check or change " + next[0].title(), v -> a.newGame.showSteps(next[0].file.name));
            for (int i = 0; i < buttons.size(); i++) {
                final Game g = i == 0 ? null : d.games.get(i - 1);
                buttons.get(i).setOnCheckedChangeListener((CompoundButton b, boolean on) -> {
                    if (!on) return;
                    if (saveSetting("GAME", g == null ? null : g.file.name)) {
                        toast(g == null ? "The newest file plays next" : g.title() + " plays next");
                        next[0] = g != null ? g : d.games.get(0);
                        check.setText("Check or change " + next[0].title());
                    }
                });
            }
            note(c, "Its room, .apworld, ROM, tracker and save, in one place.");
        }
        button(c, "⊕  Add a game", v -> a.showTab(MainActivity.ADD));
        a.setScreen(scroll(c));
    }

    RadioButton radio(RadioGroup rg, String title, String sub) {
        RadioButton r = new RadioButton(a);
        r.setId(View.generateViewId());
        r.setText(title + "\n" + sub);
        r.setTextColor(TEXT);
        r.setTextSize(16);
        r.setPadding(dp(8), dp(10), 0, dp(10));
        rg.addView(r);
        return r;
    }

    // ---------------------------------------------------------------- a game without a patch file

    /**
     * The games played from a game file instead of a patch file (launch.sh, "PC games"): GAME= value, name, what
     * the player adds in Droidipelago/roms ("" nothing; a name ending in / is a folder), a note, and the game's
     * name in Archipelago.
     */
    static final String[][] PC_GAMES = {
        {"meritous", "Meritous", "", "Comes with Droidipelago.", "Meritous"},
        {"doom", "DOOM (The Ultimate DOOM)", "DOOM.WAD", "From your own copy: the version with four episodes.", "DOOM 1993"},
        {"doom2", "DOOM II", "DOOM2.WAD", "From your own copy.", "DOOM II"},
        {"heretic", "Heretic", "HERETIC.WAD", "From your own copy.", "Heretic"},
        {"vvvvvv", "VVVVVV", "data.zip", "From your own copy (in roms, or roms/VVVVVV).", "VVVVVV"},
        {"aquaria", "Aquaria", "Aquaria/", "The game's folders (data, gfx, mus, sfx...) from your own copy, in roms/Aquaria.", "Aquaria"},
        {"apquest", "APQuest", "", "A small game that is part of Archipelago.", "APQuest"},
        {"hollowknight", "Hollow Knight (Steam)", "", "From your own copy in DroidDeck's Steam; Droidipelago helps set it up.", "Hollow Knight"},
        {"stardew", "Stardew Valley (Steam)", "", "From your own copy in DroidDeck's Steam; Droidipelago helps set it up.", "Stardew Valley"},
    };

    static final class AddData {
        List<String> roms = new ArrayList<>();
        java.util.Set<String> have = new java.util.HashSet<>();     // lower-case names in roms/ (folders end in /)
    }

    /** The game file form; {@code done} gets the new file's name. */
    void showAddGame(java.util.function.Consumer<String> done) {
        Folder f = a.folder;
        load(() -> {
            AddData d = new AddData();
            String dir = f.dir("roms");
            if (dir != null) {
                for (Folder.Entry e : f.list(dir)) {
                    if (!e.isDir()) d.roms.add(e.name);
                    d.have.add(e.name.toLowerCase(Locale.ROOT) + (e.isDir() ? "/" : ""));
                    if (e.isDir() && e.name.equalsIgnoreCase("VVVVVV")) {
                        for (Folder.Entry x : f.list(e.id)) if (x.name.equalsIgnoreCase("data.zip")) d.have.add("data.zip");
                    }
                }
            }
            java.util.Collections.sort(d.roms, String.CASE_INSENSITIVE_ORDER);
            return d;
        }, d -> buildAddGame(d, done));
    }

    private void buildAddGame(AddData d, java.util.function.Consumer<String> done) {
        LinearLayout c = column();
        heading(c, "A game that has no patch file");
        note(c, "Some games have no patch file on their room page. This makes a small game file in Droidipelago/patches"
            + " that plays your slot in them.");
        text(c, "Which game", 15, TEXT, false).setPadding(0, dp(10), 0, 0);
        RadioGroup which = new RadioGroup(a);
        RadioButton romGame = radio(which, "A game played from its ROM",
            "Final Fantasy, Final Fantasy Mystic Quest: the ROM you made on the game's own website");
        List<RadioButton> pcButtons = new ArrayList<>();
        for (String[] g : PC_GAMES) {
            boolean there = d.have.contains(g[2].toLowerCase(Locale.ROOT));
            String need = g[2].isEmpty() ? g[3]
                : "Needs " + g[2].replaceAll("/$", " folder") + " in roms: " + (there ? "there." : "not there yet. " + g[3]);
            pcButtons.add(radio(which, g[1], need));
        }
        c.addView(which);
        EditText slot = field(c, "Your slot name in the room", "", "YourName", InputType.TYPE_CLASS_TEXT);
        EditText server = field(c, "Room address (shown on the room page)", "", "archipelago.gg:12345", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        LinearLayout romBox = new LinearLayout(a);
        romBox.setOrientation(LinearLayout.VERTICAL);
        text(romBox, "The game's ROM (in Droidipelago/roms)", 15, TEXT, false).setPadding(0, dp(10), 0, 0);
        RadioGroup rg = new RadioGroup(a);
        if (d.roms.isEmpty()) note(romBox, "Droidipelago/roms is empty: put the game there first.");
        for (String r : d.roms) radio(rg, r, "").setText(r);
        romBox.addView(rg);
        romBox.setVisibility(View.GONE);
        c.addView(romBox);
        which.setOnCheckedChangeListener((grp, id) -> romBox.setVisibility(id == romGame.getId() ? View.VISIBLE : View.GONE));
        EditText room = field(c, "Room page (optional; lets a paused room be woken)", "", "https://archipelago.gg/room/xxxxxxxx", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        EditText pass = field(c, "Room password (only if the room has one)", "", "", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        TextView err = text(c, "", 15, BAD, false);
        button(c, "Make the game file", v -> {
            String s = slot.getText().toString().trim(), sv = server.getText().toString().trim();
            int pc = pcButtons.indexOf(which.findViewById(which.getCheckedRadioButtonId()));
            boolean isRom = which.getCheckedRadioButtonId() == romGame.getId();
            RadioButton picked = rg.getCheckedRadioButtonId() == -1 ? null : rg.findViewById(rg.getCheckedRadioButtonId());
            if (!isRom && pc < 0) {
                err.setText("Choose the game.");
                return;
            }
            if (s.isEmpty() || sv.isEmpty() || (isRom && picked == null)) {
                err.setText(isRom ? "Fill in the slot name and the room address, and choose the ROM."
                    : "Fill in the slot name and the room address.");
                return;
            }
            Conf conf = new Conf("", true);
            String what;
            if (isRom) {
                what = picked.getText().toString();
                conf.set("SLOT", s);
                conf.set("SERVER", sv);
                conf.set("ROM", what);
                what = what.replaceAll("\\.[^.]*$", "");
            } else {
                conf.set("GAME", PC_GAMES[pc][0]);
                conf.set("SLOT", s);
                conf.set("SERVER", sv);
                what = PC_GAMES[pc][1].replaceAll(" \\(.*\\)$", "");
            }
            conf.set("ROOM", room.getText().toString().trim());
            conf.set("PASSWORD", pass.getText().toString());
            String name = (s + " - " + what).replaceAll("[\\\\/:*?\"<>|]", "_") + ".txt";
            Folder f = a.folder;
            try {
                String dir = f.mkdir(f.rootId, "patches");
                if (f.child(dir, name) != null) {
                    err.setText("There is already a game file named " + name + ".");
                    return;
                }
                f.writeText(dir, name, conf.text());
                saveSetting("GAME", name);
                toast("Made " + name + "; it plays next");
                done.accept(name);
            } catch (IOException | RuntimeException e) {
                err.setText("Could not write the game file: " + e.getMessage());
            }
        });
        button(c, "Back", v -> a.newGame.showStart());
        a.setScreen(scroll(c));
    }

    // ---------------------------------------------------------------- Room

    static final class RoomData {
        Game game;
        Conf settings, own;           // settings.conf, and the game's own .conf (for a patch file)
    }

    void showRoom() {
        Folder f = a.folder;
        load(() -> {
            RoomData d = new RoomData();
            List<Game> games = Game.scan(f);
            d.settings = settings(f);
            String chosen = d.settings.get("GAME");
            for (Game g : games) if (g.file.name.equals(chosen)) d.game = g;
            if (d.game == null && !games.isEmpty()) d.game = games.get(0);
            if (d.game != null && !d.game.gameFile) d.own = new Conf(f.readText(f.rootId, d.game.confName()), false);
            return d;
        }, this::buildRoom);
    }

    private void buildRoom(RoomData d) {
        LinearLayout c = column();
        if (d.game == null) {
            heading(c, "No game yet");
            note(c, "Put a patch file in Droidipelago/patches first (see Play next).");
            a.setScreen(scroll(c));
            return;
        }
        Game g = d.game;
        heading(c, "Room for " + g.title());
        note(c, "The game that plays next (" + g.file.name + "). To set up another one, choose it under Play next first.");
        runningNote(c);

        roomForm(c, g, d.settings, d.own, null);
        String globalServer = d.settings.get("SERVER");
        String server = g.gameFile ? g.server : nz(d.own.get("SERVER")), room = g.gameFile ? g.room : nz(d.own.get("ROOM"));
        String fromPatch = g.gameFile ? "" : g.server;

        // ---- the room's own tracker: what this slot has received, and its hints; works with no game running
        heading(c, "Items and hints");
        String host = Game.host(!server.isEmpty() ? server : !nz(globalServer).isEmpty() ? globalServer : fromPatch);
        String roomId = Game.roomId(!room.isEmpty() ? room : nz(d.settings.get("ROOM")), g.file.name);
        if (host.isEmpty() || roomId.isEmpty()) {
            note(c, "To show them here, the app needs the room page: fill in \"Room page\" above (the address of your"
                + " room's page on archipelago.gg) and save.");
        } else {
            note(c, "From the room's tracker on " + host + ": the items you have received, newest last, and the hints"
                + " for your slot. Needs internet; works with no game running.");
            LinearLayout box = new LinearLayout(a);
            box.setOrientation(LinearLayout.VERTICAL);
            button(c, "Show the room tracker", v -> loadTracker(box, host, roomId, g));
            button(c, "Open the room page in the browser", v -> a.openOutside(Uri.parse("https://" + host + "/room/" + roomId)));
            c.addView(box);
        }
        a.setScreen(scroll(c));
    }

    /**
     * The room fields for a game: slot (a game file's own), address, password and room page. A game file keeps them
     * in itself; a patch file's go in its <game>.conf. {@code saved} runs after each save.
     */
    void roomForm(LinearLayout c, Game g, Conf settings, Conf own, Runnable saved) {
        String globalServer = settings.get("SERVER"), globalPass = settings.get("PASSWORD");
        String server, pass, room;
        EditText slot = null;
        if (g.gameFile) {
            server = g.server; pass = g.password; room = g.room;
            slot = field(c, "Your slot name", g.slot, "YourName", InputType.TYPE_CLASS_TEXT);
        } else {
            server = nz(own.get("SERVER")); pass = nz(own.get("PASSWORD")); room = nz(own.get("ROOM"));
            text(c, "Your slot: " + (g.slot.isEmpty() ? "(not readable from the patch file)" : g.slot), 16, TEXT, false).setPadding(0, dp(10), 0, 0);
            note(c, "The slot is part of the patch file. To play another slot, download that slot's patch file.");
        }
        String fromPatch = g.gameFile ? "" : g.server;
        String hintServer = !nz(globalServer).isEmpty() ? globalServer + " (from settings.conf)"
            : !fromPatch.isEmpty() ? fromPatch + " (from the patch file)" : "archipelago.gg:12345";
        EditText srv = field(c, "Room address", server, hintServer, InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        if (!g.gameFile) note(c, "Leave it empty to use the address in the patch file. When archipelago.gg restarts a room on"
            + " another port, Droidipelago finds the new one by itself if it knows the room page.");
        EditText pw = field(c, "Room password", pass, !nz(globalPass).isEmpty() ? "(set in settings.conf)" : "only if the room has one",
            InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        CheckBox show = new CheckBox(a);
        show.setText("Show the password");
        show.setTextColor(DIM);
        show.setOnCheckedChangeListener((b, on) -> {
            pw.setInputType(InputType.TYPE_CLASS_TEXT | (on ? InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD : InputType.TYPE_TEXT_VARIATION_PASSWORD));
            pw.setTypeface(Typeface.DEFAULT);
            pw.setSelection(pw.getText().length());
        });
        c.addView(show);
        String autoRoom = Game.roomId("", g.file.name);
        EditText rm = field(c, "Room page", room,
            !autoRoom.isEmpty() ? "known from the patch file name" : "https://archipelago.gg/room/xxxxxxxx",
            InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        TextView err = text(c, "", 15, BAD, false);
        final EditText slotField = slot;
        button(c, "Save", v -> {
            Folder f = a.folder;
            try {
                if (g.gameFile) {
                    // A game file holds its own room; the launcher reads its lines as they are.
                    Conf conf = new Conf(f.readText(g.dirId, g.file.name), true);
                    String s = slotField.getText().toString().trim();
                    if (s.isEmpty() || srv.getText().toString().trim().isEmpty()) {
                        err.setText("A game file needs the slot name and the room address.");
                        return;
                    }
                    conf.set("SLOT", s);
                    conf.set("SERVER", srv.getText().toString().trim());
                    conf.set("PASSWORD", pw.getText().toString());
                    conf.set("ROOM", rm.getText().toString().trim());
                    f.writeText(g.dirId, g.file.name, conf.text());
                } else {
                    // A patch file's settings go in <game>.conf next to settings.conf, read after it.
                    Conf conf = new Conf(f.readText(f.rootId, g.confName()), false);
                    conf.set("SERVER", srv.getText().toString().trim());
                    conf.set("PASSWORD", pw.getText().toString());
                    conf.set("ROOM", rm.getText().toString().trim());
                    f.writeText(f.rootId, g.confName(), conf.text());
                }
                err.setText("");
                toast("Saved");
                if (saved != null) saved.run();
            } catch (IOException | RuntimeException e) {
                err.setText("Could not save: " + e.getMessage());
            }
        });
        note(c, g.gameFile ? "Saved in " + g.file.name + "." : "Saved in " + g.confName() + " in the Droidipelago folder, for this game only.");
    }

    /** Asks the room's public API for the tracker's id and the slot's number, then shows the slot's tracker page. */
    private void loadTracker(LinearLayout box, String host, String roomId, Game g) {
        box.removeAllViews();
        TextView status = note(box, "Asking " + host + " ...");
        io.execute(() -> {
            String msg = null, url = null, port = null;
            try {
                JSONObject j = new JSONObject(get("https://" + host + "/api/room_status/" + roomId));
                String tracker = j.optString("tracker", "");
                JSONArray players = j.optJSONArray("players");
                int slot = g.player;
                if (players != null && !g.slot.isEmpty()) {
                    for (int i = 0; i < players.length(); i++) {
                        JSONArray p = players.optJSONArray(i);
                        if (p != null && g.slot.equals(p.optString(0))) slot = i + 1;
                    }
                }
                int last = j.optInt("last_port", 0);
                if (last > 0) port = host + ":" + last;
                if (tracker.isEmpty()) msg = "The room did not say where its tracker is.";
                else if (slot <= 0) msg = "Your slot (" + g.slot + ") is not in this room.";
                else url = "https://" + host + "/generic_tracker/" + tracker + "/0/" + slot;
            } catch (IOException e) {
                msg = "Could not reach " + host + " (" + e.getMessage() + "). Is the handheld online, and is the room page right?";
            } catch (Exception e) {
                msg = "The room's answer could not be read.";
            }
            String m = msg, u = url, p = port;
            a.runOnUiThread(() -> {
                if (m != null) {
                    status.setText(m);
                    status.setTextColor(BAD);
                    return;
                }
                status.setText(p != null ? "The room page gives the address " + p + "." : "");
                WebView w = new WebView(a);
                WebSettings s = w.getSettings();
                s.setJavaScriptEnabled(true);
                s.setAllowFileAccess(false);
                s.setAllowContentAccess(false);
                s.setBuiltInZoomControls(true);
                s.setDisplayZoomControls(false);
                s.setLoadWithOverviewMode(true);
                s.setUseWideViewPort(true);
                w.setWebViewClient(new WebViewClient() {
                    @Override
                    public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest r) {
                        if (host.equals(r.getUrl().getHost())) return false;
                        a.openOutside(r.getUrl());
                        return true;
                    }

                    // The site's logo header is fixed at the top and takes a third of this view on a small
                    // screen: hide it (and the room it leaves at the top of the page).
                    @Override
                    public void onPageCommitVisible(WebView view, String url) {
                        view.evaluateJavascript(HIDE_SITE_HEADER, null);
                    }

                    @Override
                    public void onPageFinished(WebView view, String url) {
                        view.evaluateJavascript(HIDE_SITE_HEADER, null);
                    }
                });
                w.loadUrl(u);
                box.addView(w, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(560)));
                button(box, "Reload", v -> w.reload());
            });
        });
    }

    static final String HIDE_SITE_HEADER = "(function(){if(document.getElementById('dd-noheader'))return;"
        + "var s=document.createElement('style');s.id='dd-noheader';s.textContent='#base-header{display:none!important}"
        + "html{padding-top:8px!important;scroll-padding-top:0!important}';"
        + "(document.head||document.documentElement).appendChild(s);})();";

    static String get(String url) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        try {
            c.setConnectTimeout(8000);
            c.setReadTimeout(10000);
            c.setRequestProperty("Accept", "application/json");
            int code = c.getResponseCode();
            if (code == 404) throw new IOException("the room was not found");
            if (code != 200) throw new IOException("HTTP " + code);
            try (InputStream in = c.getInputStream()) {
                java.io.ByteArrayOutputStream b = new java.io.ByteArrayOutputStream();
                byte[] buf = new byte[8192];
                int n;
                while ((n = in.read(buf)) > 0 && b.size() < 1 << 20) b.write(buf, 0, n);
                return b.toString(StandardCharsets.UTF_8.name());
            }
        } finally {
            c.disconnect();
        }
    }

    // ---------------------------------------------------------------- Settings

    /** One settings.conf option, with the launcher's default (a line equal to it is removed). */
    static final class Opt {
        final String key, def, label, help;
        final String[][] choices;            // null: on/off ("1"/"0"); empty: free text; else value/label pairs
        final boolean packs;                 // choices are the packs in Droidipelago/trackers

        Opt(String key, String def, String label, String help, String[][] choices, boolean packs) {
            this.key = key; this.def = def; this.label = label; this.help = help; this.choices = choices; this.packs = packs;
        }
    }

    static Opt sw(String k, String def, String label, String help) {
        return new Opt(k, def, label, help, null, false);
    }

    static final String[][] TEXT_OPT = {};

    static final Opt[] OPTS = {
        sw("NOTIFY_ITEMS", "1", "Item messages on the game screen",
            "Games that run in RetroArch show a short message for every item you send, find or receive."),
        sw("WAKE_ROOM", "1", "Wake a paused room",
            "archipelago.gg pauses a room nobody has used for two hours. Droidipelago opens the room's page to start it again."),
        new Opt("SNES_EMULATOR", "", "Emulator for SNES games",
            "Automatic uses RetroArch, and Snes9x for Kirby's Dream Land 3 and Yoshi's Island, which need it. Change it only"
                + " if a game does not work.",
            new String[][] {{"", "Automatic"}, {"retroarch", "RetroArch"}, {"snes9x", "Snes9x"}}, false),
        sw("AP_PANEL", "1", "Game page for this app",
            "While a game runs, its messages, hints, chat and tracker appear in the Game tab. Off: nothing appears there."),
        sw("TRACKER", "1", "Map and item tracker (PopTracker)",
            "The Game tab's Tracker view, when there is a PopTracker pack for your game."),
        sw("TRACKER_DOWNLOAD", "1", "Download tracker packs",
            "The first time you play a game, fetch its PopTracker pack from its author's page. Off: only the packs you put in"
                + " Droidipelago/trackers."),
        new Opt("TRACKER_PACK", "", "Tracker pack",
            "Automatic uses the pack made for your game (the newest, if there are several).", null, true),
        new Opt("TRACKER_VARIANT", "", "Tracker variant",
            "One of the pack's variants, by name (they are listed in the pack's manifest.json). Empty: the one that follows"
                + " the room by itself.", TEXT_OPT, false),
        new Opt("TRACKER_SIZE", "", "Tracker window size",
            "Width x height, such as 1280x760, for a pack that looks cramped or cut off. Empty: chosen for the pack.",
            TEXT_OPT, false),
        sw("UPDATE_CHECK", "0", "Tell me about new versions",
            "When a game starts, ask GitHub for Droidipelago's newest release and say so if yours is older. Nothing about you"
                + " or your game is sent, and nothing is downloaded."),
        sw("FEX_LOG", "0", "Detailed translation logs",
            "Keeps the x86 translation's own notes in the logs. Only for looking into a crash: it makes the logs much longer."),
    };

    static final class SettingsData {
        Conf conf;
        List<String> packs = new ArrayList<>();
    }

    void showSettings() {
        Folder f = a.folder;
        load(() -> {
            SettingsData d = new SettingsData();
            d.conf = settings(f);
            String dir = f.dir("trackers");
            if (dir != null) {
                for (Folder.Entry e : f.list(dir)) {
                    if (!e.isDir() && e.name.toLowerCase(Locale.ROOT).endsWith(".zip")) d.packs.add(e.name);
                }
            }
            java.util.Collections.sort(d.packs, String.CASE_INSENSITIVE_ORDER);
            return d;
        }, this::buildSettings);
    }

    private void buildSettings(SettingsData d) {
        LinearLayout c = column();
        heading(c, "Settings");
        note(c, "Saved in settings.conf in the Droidipelago folder, where you can also change them by hand.");
        runningNote(c);
        for (Opt o : OPTS) {
            String cur = d.conf.get(o.key);
            if (cur == null) cur = o.def;
            if (o.choices == null && !o.packs) {
                Switch s = new Switch(a);
                s.setText(o.label);
                s.setTextColor(TEXT);
                s.setTextSize(17);
                s.setPadding(0, dp(14), 0, 0);
                s.setChecked("1".equals(cur));
                s.setOnCheckedChangeListener((b, on) -> {
                    String v = on ? "1" : "0";
                    if (saveSetting(o.key, v.equals(o.def) ? null : v)) toast(o.label + (on ? ": on" : ": off"));
                });
                c.addView(s, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
                note(c, o.help);
            } else if (o.choices == TEXT_OPT) {
                EditText e = field(c, o.label, cur, "", InputType.TYPE_CLASS_TEXT);
                String[] last = {cur};
                Runnable save = () -> {
                    String v = e.getText().toString().trim();
                    if (v.equals(last[0])) return;
                    if (saveSetting(o.key, v.isEmpty() ? null : v)) {
                        last[0] = v;
                        toast(o.label + " saved");
                    }
                };
                e.setOnEditorActionListener((tv, id, ev) -> { save.run(); return false; });
                e.setOnFocusChangeListener((v, has) -> { if (!has) save.run(); });
                note(c, o.help);
            } else {
                String[][] ch = o.choices;
                if (o.packs) {
                    ch = new String[d.packs.size() + 1][];
                    ch[0] = new String[] {"", "Automatic"};
                    for (int i = 0; i < d.packs.size(); i++) ch[i + 1] = new String[] {d.packs.get(i), d.packs.get(i)};
                    if (!cur.isEmpty() && !d.packs.contains(cur)) {
                        text(c, o.key + "=" + cur + " names a pack that is not in Droidipelago/trackers.", 14, BAD, false);
                    }
                }
                text(c, o.label, 17, TEXT, false).setPadding(0, dp(14), 0, 0);
                RadioGroup rg = new RadioGroup(a);
                for (String[] pair : ch) {
                    RadioButton r = new RadioButton(a);
                    r.setId(View.generateViewId());
                    r.setText(pair[1]);
                    r.setTextColor(TEXT);
                    r.setTextSize(16);
                    rg.addView(r);
                    if (pair[0].equals(cur)) r.setChecked(true);
                    r.setOnCheckedChangeListener((b, on) -> {
                        if (on && saveSetting(o.key, pair[0].isEmpty() ? null : pair[0])) toast(o.label + ": " + pair[1]);
                    });
                }
                c.addView(rg);
                note(c, o.help);
            }
        }
        heading(c, "Droidipelago folder");
        note(c, a.folder.describe());
        button(c, "Choose another folder", v -> a.pickFolder());
        heading(c, "New versions");
        note(c, "Ask GitHub whether there is a newer Droidipelago or a newer version of this app, and update them here.");
        button(c, "Check for new versions", v -> a.updates.show());
        note(c, "Room addresses and passwords for each game are under Room; the game to play next under Play next.");
        a.setScreen(scroll(c));
    }

    private static String nz(String s) {
        return s == null ? "" : s;
    }
}
