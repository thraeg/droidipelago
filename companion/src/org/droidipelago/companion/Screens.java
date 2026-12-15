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
import android.widget.FrameLayout;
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
    private final Worker io = new Worker();
    private int token;                        // a screen still loading is not shown once another was asked for

    Screens(MainActivity a) {
        this.a = a;
    }

    void shutdown() {
        io.close();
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

    /** The text with each ⊕ drawn as the add tab's icon, sized to the text. */
    CharSequence withIcons(String s, float sp, int color) {
        if (s.indexOf('⊕') < 0) return s;
        android.text.SpannableString t = new android.text.SpannableString(s);
        float px = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, sp, a.getResources().getDisplayMetrics());
        for (int i = s.indexOf('⊕'); i >= 0; i = s.indexOf('⊕', i + 1)) {
            int size = Math.round(px * 1.25f);
            AddIcon icon = new AddIcon(size);
            icon.setColor(color);
            icon.setBounds(0, 0, size, size);
            t.setSpan(new android.text.style.ImageSpan(icon, android.text.style.DynamicDrawableSpan.ALIGN_BOTTOM),
                i, i + 1, android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        }
        return t;
    }

    TextView text(LinearLayout parent, String s, float sp, int color, boolean bold) {
        TextView t = new TextView(a);
        t.setText(withIcons(s, sp, color));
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
        b.setText(withIcons(label, 16, TEXT));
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

    /** Safe from any thread: a toast made off the main thread would throw instead of showing. */
    void toast(String s) {
        a.runOnUiThread(() -> Toast.makeText(a, s, Toast.LENGTH_SHORT).show());
    }

    private void runningNote(LinearLayout p) {
        if (a.gameRunning()) note(p, "A game is running now. Changes here are used the next time you start Droidipelago.");
    }

    /** A screen still loading is not shown after all (the player, or a game starting, moved to the Running tab). */
    void cancel() {
        token++;
    }

    /** Loads off the main thread, then builds the screen, unless another screen was asked for meanwhile. */
    private <T> void load(java.util.concurrent.Callable<T> work, java.util.function.Consumer<T> show) {
        int mine = ++token;
        LinearLayout c = column();
        note(c, "Reading the Droidipelago folder...");
        a.setScreen(scroll(c));
        io.run(() -> {
            T data;
            try {
                data = work.call();
            } catch (Exception e) {
                data = null;
            }
            T d = data;
            a.runOnUiThread(() -> {
                if (mine != token || a.gone()) return;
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

    private Conf settings(Folder f) throws IOException {
        return new Conf(f.readText(f.rootId, SETTINGS), false);
    }

    /**
     * Runs folder work off the main thread (a folder on an SD card can take seconds to answer), one piece at a time
     * and in the order asked, so two quick changes to the same file never overwrite each other.
     */
    void background(Runnable work) {
        io.run(work);
    }

    /** Changes one line of settings.conf, re-reading it first so a hand edit made meanwhile is kept. */
    static void writeSetting(Folder f, String key, String value) throws IOException {
        Conf c = new Conf(f.readText(f.rootId, SETTINGS), false);
        c.set(key, value);
        f.writeText(f.rootId, SETTINGS, c.text());
    }

    /** writeSetting off the main thread; {@code saved} (may be null) runs on the main thread once it is written. */
    void saveSetting(String key, String value, Runnable saved) {
        Folder f = a.folder;
        if (f == null) return;
        background(() -> {
            try {
                writeSetting(f, key, value);
                if (saved != null) a.ui(saved);
            } catch (IOException | RuntimeException e) {
                toast("Could not save settings.conf: " + e.getMessage());
            }
        });
    }

    // ---------------------------------------------------------------- no folder yet

    void showSetup(String problem) {
        token++;
        a.updateBar();
        LinearLayout c = column();
        c.setPadding(dp(24), dp(16), dp(24), dp(16));
        text(c, "Welcome to Droidipelago", 22, TEXT, true);
        if (problem != null) text(c, problem, 17, BAD, false);
        text(c, "Droidipelago plays Archipelago multiworld games on this handheld, inside DroidDeck. It keeps the emulators,"
            + " your patch files, ROMs and saves in one folder, the Droidipelago folder. This app sets it up and adds your"
            + " games; on a two-screen handheld it also shows your room's messages and hints while you play.", 17, TEXT, false)
            .setPadding(0, dp(10), 0, dp(4));
        Folder pending = Updates.busy() ? null : Folder.pending(a);
        List<Button> buttons = new ArrayList<>();
        if (pending != null) {
            text(c, "The download into " + pending.describe() + " did not finish. What it got is kept.", 17, TEXT, false);
            buttons.add(button(c, "Carry on with the download", v -> a.updates.resume(pending)));
        }
        text(c, "New to Droidipelago? Let the app download it:", 16, TEXT, false).setPadding(0, dp(12), 0, 0);
        buttons.add(button(c, "Download Droidipelago", v -> a.updates.showFirstRun()));
        text(c, "Already unzipped it on this handheld?", 16, TEXT, false).setPadding(0, dp(16), 0, 0);
        buttons.add(button(c, "Choose my Droidipelago folder", v -> a.pickFolder()));
        for (Button b : buttons) {
            b.setTextSize(17);
            LinearLayout.LayoutParams lp = (LinearLayout.LayoutParams) b.getLayoutParams();
            lp.width = ViewGroup.LayoutParams.MATCH_PARENT;
            lp.height = ViewGroup.LayoutParams.WRAP_CONTENT;
            b.setMinHeight(dp(52));
            b.setPadding(dp(16), dp(10), dp(16), dp(10));
        }
        heading(c, "What else you need");
        checklist(c, false);
        a.setScreen(scroll(c));
    }

    /**
     * Getting started, in order: DroidDeck (checked: the app can see whether it is installed), Steam once, Android 14's
     * developer option, the tile, a game. Each with a button that opens the right place. Shown on the first screen,
     * after a download and in Help. {@code haveFolder}: the steps that need the folder are shown as doable.
     */
    void checklist(LinearLayout c, boolean haveFolder) {
        boolean droidDeck;
        try {
            a.getPackageManager().getPackageInfo(AppLinks.DROIDDECK.pkg, 0);
            droidDeck = true;
        } catch (android.content.pm.PackageManager.NameNotFoundException e) {
            droidDeck = false;
        }
        int n = 1;
        if (droidDeck) {
            text(c, "\u2713  DroidDeck is installed.", 16, TEXT, false);
        } else {
            text(c, (n++) + ". Install DroidDeck, open it and let it finish its own setup. It runs Droidipelago's PC programs.", 16, TEXT, false);
            button(c, "DroidDeck's page", v -> a.openOutside(Uri.parse("https://github.com/Droid-Deck/DroidDeck")));
        }
        text(c, (n++) + ". Once only: in DroidDeck press Play, sign in to Steam, wait for its downloads to finish, then exit"
            + " back to DroidDeck. That gets the part that runs PC programs. (After that, Steam is needed only for the"
            + " Steam games.)", 16, TEXT, false);
        if (droidDeck) button(c, "Open DroidDeck's Steam tab", v -> AppLinks.open(a, AppLinks.DROIDDECK, AppLinks.droidDeckPage("steam")));
        if (android.os.Build.VERSION.SDK_INT >= 34) {
            text(c, (n++) + ". This handheld runs Android 14 or newer: in Android's Settings > System > Developer options,"
                + " turn on \"Disable child process restrictions\". (If Developer options is missing, tap Build number"
                + " seven times under Settings > About first.)", 16, TEXT, false);
            button(c, "Open Developer options", v -> {
                try {
                    a.startActivity(new android.content.Intent(android.provider.Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS)
                        .addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK));
                } catch (RuntimeException e) {
                    toast("Open Android's Settings, then System, then Developer options.");
                }
            });
        }
        text(c, (n++) + ". Once only: add the Droidipelago tile. On DroidDeck's Desktop tab press \"+\", keep \"Script\""
            + " selected, press \"Choose file\", open the Droidipelago folder, pick Droidipelago.sh and press \"Add\"."
            + (haveFolder ? "" : " (Once you have the folder.)"), 16, TEXT, false);
        if (droidDeck && haveFolder) button(c, "Open DroidDeck's Desktop tab", v -> AppLinks.open(a, AppLinks.DROIDDECK, AppLinks.droidDeckPage("desktop")));
        text(c, (n++) + ". Add your game with \u2295 at the top: the patch file from your room's page, or your slot name and"
            + " the room address. Then start it from the Droidipelago tile.", 16, TEXT, false);
        if (haveFolder) button(c, "\u2295  Add a game", v -> a.showTab(MainActivity.ADD));
    }

    // ---------------------------------------------------------------- Games (the game to play next)

    static final class PlayData {
        List<Game> games;
        String chosen;
        java.util.Map<String, String> retroarch;   // play/retroarch-start.txt: the game waits for the RetroArch app
        java.util.Map<String, String> raState;     // play/retroarch-state.txt: whether Droidipelago reaches it
    }

    /**
     * What stands between the launcher and the game in the RetroArch app, in words for the player, or null:
     * RetroArch missing or too old (it has no network commands before the March 2026 builds), or, from
     * ra_wait.py's state, nothing answering or no game running for a few minutes (Network Commands off, or the
     * core missing so that the game never loaded).
     */
    String retroArchProblem(java.util.Map<String, String> req, java.util.Map<String, String> st) {
        android.content.pm.PackageManager pm = a.getPackageManager();
        String pkg = RetroArchStart.installed(pm);
        if (pkg == null) return "RetroArch is not installed on this handheld. Install it, or play without RETROARCH=android"
            + " (Settings, \"RetroArch Environment\").";
        if (RetroArchStart.support(pm, pkg) == RetroArchStart.Support.NO) return "This RetroArch is too old: Droidipelago can"
            + " reach only RetroArch builds from 25 March 2026 on (nightlies, which may still say 1.22.2, or a release after 1.22.2), which have network commands. The guide"
            + " (README.txt, \"Play in the RetroArch app instead\") says where to get one.";
        if (st == null) return null;
        long since;
        try {
            since = Long.parseLong(nz(st.get("SINCE")));
        } catch (NumberFormatException e) {
            return null;
        }
        long minutes = (System.currentTimeMillis() / 1000 - since) / 60;
        String core = req.containsKey("CORE_NAME") ? req.get("CORE_NAME") : req.get("CORE");
        switch (nz(st.get("STATE"))) {
            case "running":
                return null;
            case "answering":
                return minutes < 2 ? null : "RetroArch answers, but no game has been running in it for " + minutes
                    + (minutes == 1 ? " minute" : " minutes") + ". If RetroArch showed an error or stayed in its menu, the core " + core + " is probably"
                    + " missing: in RetroArch, Main Menu > Online Updater > Core Downloader, get it, then start the game again.";
            default:
                return minutes < 3 ? null : "Droidipelago has not reached RetroArch for " + minutes + (minutes == 1 ? " minute" : " minutes") + ". If the game"
                    + " is running in RetroArch, turn on Settings > Network > Network Commands there (once), then restart the game.";
        }
    }

    void showPlay() {
        Folder f = a.folder;
        load(() -> {
            PlayData d = new PlayData();
            d.games = Game.scan(f);
            d.chosen = settings(f).get("GAME");
            d.retroarch = RetroArchStart.read(f);
            d.raState = d.retroarch == null ? null : RetroArchStart.state(f);
            return d;
        }, this::buildPlay);
    }

    private void buildPlay(PlayData d) {
        LinearLayout c = column();
        heading(c, "Your games");
        note(c, "Droidipelago starts the game chosen here when you open its tile in DroidDeck.");
        runningNote(c);
        if (a.gameRunning() && d.retroarch != null) {
            // RETROARCH=android: the launcher waits for the game in the RetroArch app (docs/RETROARCH-ANDROID.md).
            final java.util.Map<String, String> req = d.retroarch;
            text(c, "Playing in the RetroArch app", 16, TEXT, true).setPadding(0, dp(10), 0, 0);
            String warn = retroArchProblem(req, d.raState);
            if (warn != null) text(c, warn, 15, BAD, false);
            else if (d.raState != null && "running".equals(d.raState.get("STATE")))
                text(c, "Droidipelago is connected to the game in RetroArch.", 15, ACCENT, false);
            note(c, "Start it with \u25B6 RetroArch at the top of the Running tab: it opens "
                + req.get("ROM").replaceFirst("^/storage/emulated/0/", "") + " in RetroArch with the core "
                + (req.containsKey("CORE_NAME") ? req.get("CORE_NAME") : req.get("CORE")) + ". If RetroArch is already"
                + " open with another game, close that game first (Quick Menu > Close Content): RetroArch quits without"
                + " saving when it is sent a different game. If it only closes, press it again.");
        }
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
            List<RadioButton> radios = new ArrayList<>();
            radios.add(gameRow(c, "The newest file (automatic)",
                "Now: " + d.games.get(0).title() + ". A patch file you add later is played next by itself.", null, null, null));
            for (Game g : d.games) {
                String when = DateFormat.getMediumDateFormat(a).format(new Date(g.file.modified)) + " "
                    + DateFormat.getTimeFormat(a).format(new Date(g.file.modified));
                final boolean newest = g == d.games.get(0);
                radios.add(gameRow(c, g.title(), g.file.name + "\n" + when + (g.gameFile ? ", game file" : ""),
                    v -> play(g, newest, radios), v -> a.newGame.showSteps(g.file.name), v -> confirmDelete(g, d.chosen)));
            }
            int sel = chosen == null ? 0 : 1 + d.games.indexOf(chosen);
            radios.get(sel).setChecked(true);
            for (int i = 0; i < radios.size(); i++) {
                final Game g = i == 0 ? null : d.games.get(i - 1);
                final RadioButton me = radios.get(i);
                me.setTag(g);
                me.setOnCheckedChangeListener((CompoundButton b, boolean on) -> {
                    if (!on) return;
                    for (RadioButton r : radios) if (r != me) r.setChecked(false);
                    saveSetting("GAME", g == null ? null : g.file.name,
                        () -> toast(g == null ? "The newest file plays next" : g.title() + " plays next"));
                });
            }
        }
        button(c, "⊕  Add a game", v -> a.showTab(MainActivity.ADD));
        a.setScreen(scroll(c));
    }

    /**
     * The play button: makes the game the one that plays next (the newest one stays "automatic" if it was), then opens
     * DroidDeck's Desktop tab, where the player opens the Droidipelago tile. (The tile's own page would need its id,
     * which the app cannot know: docs/DROIDDECK-LINKS.md.)
     */
    private void play(Game g, boolean newest, List<RadioButton> radios) {
        RadioButton mine = null, auto = radios.get(0);
        for (int i = 1; i < radios.size(); i++) if (radios.get(i).getTag() == g) mine = radios.get(i);
        if (!(newest && auto.isChecked()) && mine != null && !mine.isChecked()) mine.setChecked(true);   // saves GAME=
        AppLinks.open(a, AppLinks.DROIDDECK, AppLinks.droidDeckPage("desktop"));
    }

    /** One game in the list: a choice (title, then smaller lines), with play, edit and delete buttons if given. */
    private RadioButton gameRow(LinearLayout c, String title, String sub, View.OnClickListener play,
                                View.OnClickListener edit, View.OnClickListener delete) {
        LinearLayout row = new LinearLayout(a);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(android.view.Gravity.CENTER_VERTICAL);
        RadioButton r = new RadioButton(a);
        android.text.SpannableStringBuilder t = new android.text.SpannableStringBuilder(title);
        int from = t.length();
        t.append("\n").append(sub);
        t.setSpan(new android.text.style.ForegroundColorSpan(DIM), from, t.length(), 0);
        t.setSpan(new android.text.style.RelativeSizeSpan(0.85f), from, t.length(), 0);
        r.setText(t);
        r.setTextColor(TEXT);
        r.setTextSize(16);
        r.setPadding(dp(8), dp(10), 0, dp(10));
        row.addView(r, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        if (play != null) iconButton(row, android.R.drawable.ic_media_play, "Play in DroidDeck", play);
        if (edit != null) iconButton(row, android.R.drawable.ic_menu_edit, "Edit", edit);
        if (delete != null) iconButton(row, android.R.drawable.ic_menu_delete, "Delete", delete);
        c.addView(row, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        return r;
    }

    private void iconButton(LinearLayout row, int icon, String what, View.OnClickListener click) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(46), dp(46));
        lp.leftMargin = dp(8);
        row.addView(iconButton(icon, what, click), lp);
    }

    /** A square button with one of the standard icons (play, edit, delete, back), drawn in the text colour. */
    android.widget.ImageButton iconButton(int icon, String what, View.OnClickListener click) {
        android.widget.ImageButton b = new android.widget.ImageButton(a);
        b.setImageResource(icon);
        b.setColorFilter(TEXT);
        b.setContentDescription(what);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(BUTTON);
        bg.setCornerRadius(dp(6));
        bg.setStroke(dp(1), Color.rgb(0x44, 0x4c, 0x56));
        b.setBackground(bg);
        b.setOnClickListener(click);
        return b;
    }

    /** Asks first, then removes a game's patch file (or game file) and its own settings file. */
    private void confirmDelete(Game g, String chosen) {
        String what = g.gameFile ? "game file" : "patch file";
        new android.app.AlertDialog.Builder(a)
            .setTitle("Delete " + g.title() + "?")
            .setMessage("This removes its " + what + " (" + g.file.name + ")" + (g.gameFile ? "" : " and its"
                + " settings") + " from the Droidipelago folder. Its ROM, saves and tracker stay. To play it again,"
                + " add it again.")
            .setPositiveButton("Delete", (dlg, w) -> {
                Folder f = a.folder;
                io.run(() -> {
                    String err = null;
                    try {
                        f.delete(g.file);
                        if (!g.gameFile) {
                            Folder.Entry conf = f.child(f.rootId, g.confName());
                            if (conf != null) f.delete(conf);
                        }
                    } catch (IOException | RuntimeException e) {
                        err = e.getMessage();
                    }
                    if (err == null && g.file.name.equals(chosen)) {
                        try {
                            writeSetting(f, "GAME", null);
                        } catch (IOException | RuntimeException e) {
                            toast("Could not save settings.conf: " + e.getMessage());
                        }
                    }
                    String e = err;
                    a.runOnUiThread(() -> {
                        if (e != null) {
                            toast("Could not delete it: " + e);
                            return;
                        }
                        toast("Deleted " + g.title());
                        if (a.folder == f && !a.gone()) showPlay();
                    });
                });
            })
            .setNegativeButton("Cancel", null)
            .show();
    }

    RadioButton radio(RadioGroup rg, String title, String sub) {
        RadioButton r = new RadioButton(a);
        r.setId(View.generateViewId());
        r.setText(sub.isEmpty() ? title : title + "\n" + sub);
        r.setTextColor(TEXT);
        r.setTextSize(16);
        r.setPadding(dp(8), dp(10), 0, dp(10));
        rg.addView(r);
        return r;
    }

    // ---------------------------------------------------------------- a game without a patch file

    /**
     * The games played from a game file instead of a patch file (launch.sh, "PC games"): GAME= value, name, what
     * the player adds in Droidipelago/roms ("" nothing; a name ending in / is a folder), a note, the game's name in
     * Archipelago, and the group the add form lists it under (GROUPS). Every shipped recipe (build/files/recipes) has a
     * row: tools/test-recipes.py checks.
     */
    static final String[][] PC_GAMES = {
        {"meritous", "Meritous", "", "Comes with Droidipelago.", "Meritous", "built-in"},
        {"apquest", "APQuest", "", "A small game that is part of Archipelago.", "APQuest", "built-in"},
        {"doom", "DOOM (The Ultimate DOOM)", "DOOM.WAD", "From your own copy: the version with four episodes.", "DOOM 1993", "files"},
        {"doom2", "DOOM II", "DOOM2.WAD", "From your own copy.", "DOOM II", "files"},
        {"heretic", "Heretic", "HERETIC.WAD", "From your own copy.", "Heretic", "files"},
        {"vvvvvv", "VVVVVV", "data.zip", "From your own copy (in roms, or roms/VVVVVV).", "VVVVVV", "files"},
        {"aquaria", "Aquaria", "Aquaria/", "The game's folders (data, gfx, mus, sfx...) from your own copy, in roms/Aquaria.", "Aquaria", "files"},
        {"hollowknight", "Hollow Knight (Steam)", "", "From your own copy in DroidDeck's Steam; Droidipelago helps set it up.", "Hollow Knight", "steam"},
        {"stardew", "Stardew Valley (Steam)", "", "From your own copy in DroidDeck's Steam; Droidipelago helps set it up.", "Stardew Valley", "steam"},
        {"undertale", "Undertale (Steam)", "", "The Windows version, from your own copy in DroidDeck's Steam.", "Undertale", "steam"},
        {"wargroove", "Wargroove (Steam)", "", "The Windows version, from your own copy in DroidDeck's Steam, which starts it.", "Wargroove", "steam"},
        {"onestepfromeden", "One Step From Eden (Steam)", "", "The Windows version, from your own copy in DroidDeck's Steam, with its own saves. Needs the world's .apworld.", "One Step From Eden", "steam"},
        {"cavesofqud", "Caves of Qud (Steam)", "", "The Windows version, from your own copy in DroidDeck's Steam, with its own saves. Needs the world's .apworld.", "Caves of Qud", "steam"},
        {"openttd", "OpenTTD", "", "Free: downloaded the first time you play it. Needs the world's .apworld.", "OpenTTD", "other"},
        {"dreamteam", "Mario & Luigi: Dream Team (3DS, in Azahar)", "", "Its randomized game is made on a computer with Pi'illomizer: copy that folder into Droidipelago/mods/3ds, and put mldt.apworld in apworlds. See Nintendo 3DS in the player guide.", "Mario and Luigi Dream Team", "other"},
    };

    /** The add form's groups, in order: key, heading. */
    static final String[][] GROUPS = {
        {"built-in", "Comes with Droidipelago"},
        {"files", "With your own copy of the game's files"},
        {"steam", "From your Steam library in DroidDeck"},
        {"other", "Others"},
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
        heading(c, "A game without a patch file");

        // Which game first: a PC game the launcher knows (launch-pcgame.sh), grouped, or last, a ROM played as it is
        // (any game whose Archipelago client talks to the emulator).
        text(c, "Which game?", 16, TEXT, true).setPadding(0, dp(10), 0, 0);
        RadioGroup how = new RadioGroup(a);
        java.util.Map<Integer, Integer> pcOf = new java.util.HashMap<>();     // radio id -> row of PC_GAMES
        for (String[] grp : GROUPS) {
            TextView h = text(c, grp[1], 14, DIM, false);
            c.removeView(h);
            h.setPadding(0, dp(10), 0, 0);
            how.addView(h);
            for (int i = 0; i < PC_GAMES.length; i++) {
                if (!PC_GAMES[i][5].equals(grp[0])) continue;
                pcOf.put(radio(how, PC_GAMES[i][1], "").getId(), i);
            }
        }
        TextView romHead = text(c, "Not listed", 14, DIM, false);
        c.removeView(romHead);
        romHead.setPadding(0, dp(10), 0, 0);
        how.addView(romHead);
        RadioButton romGame = radio(how, "A ROM game not listed here", "Played in an emulator from a ROM as it is, when its room page offers no patch file");
        c.addView(how);
        TextView need = note(c, "");
        need.setVisibility(View.GONE);

        LinearLayout romBox = new LinearLayout(a);
        romBox.setOrientation(LinearLayout.VERTICAL);
        text(romBox, "Which ROM (in Droidipelago/roms)", 15, TEXT, false).setPadding(0, dp(10), 0, 0);
        RadioGroup rg = new RadioGroup(a);
        if (d.roms.isEmpty()) note(romBox, "Droidipelago/roms is empty: put the ROM there first.");
        for (String r : d.roms) radio(rg, r, "");
        romBox.addView(rg);
        romBox.setVisibility(View.GONE);
        c.addView(romBox);
        how.setOnCheckedChangeListener((grp, id) -> {
            romBox.setVisibility(id == romGame.getId() ? View.VISIBLE : View.GONE);
            Integer i = pcOf.get(id);
            if (i == null) {
                need.setVisibility(View.GONE);
                return;
            }
            String[] g = PC_GAMES[i];
            if (g[2].isEmpty()) {
                need.setText(g[3]);
            } else {
                boolean there = d.have.contains(g[2].toLowerCase(Locale.ROOT));
                String file = g[2].replaceAll("/$", " folder");
                need.setText(there ? file + " is in roms. " + g[3] : "Needs " + file + " in roms (the next screen helps). " + g[3]);
            }
            need.setVisibility(View.VISIBLE);
        });

        text(c, "Your room", 16, TEXT, true).setPadding(0, dp(18), 0, 0);
        EditText slot = field(c, "Your slot name (your player name in the room)", "", "YourName", InputType.TYPE_CLASS_TEXT);
        EditText server = field(c, "Room address", "", "archipelago.gg:12345", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        EditText pass = field(c, "Room password (if it has one)", "", "", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        EditText room = field(c, "Room page (optional)", "", "https://archipelago.gg/room/xxxxxxxx", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        note(c, "The room page is the room's web address. With it, Droidipelago can wake a paused room and show your items and hints.");

        TextView err = text(c, "", 15, BAD, false);
        button(c, "Add the game", v -> {
            String s = slot.getText().toString().trim(), sv = server.getText().toString().trim();
            int checked = how.getCheckedRadioButtonId();
            boolean isRom = checked == romGame.getId();
            Integer pcRow = pcOf.get(checked);
            int pc = pcRow == null ? -1 : pcRow;
            RadioButton picked = rg.getCheckedRadioButtonId() == -1 ? null : rg.findViewById(rg.getCheckedRadioButtonId());
            if (!isRom && pc < 0) {
                err.setText("Choose the game.");
                return;
            }
            if (s.isEmpty() || sv.isEmpty()) {
                err.setText("Fill in your slot name and the room address.");
                return;
            }
            if (isRom && picked == null) {
                err.setText("Choose the ROM.");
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
            String text = conf.text();
            v.setEnabled(false);
            background(() -> {
                String problem = null;
                try {
                    String dir = f.mkdir(f.rootId, "patches");
                    if (f.child(dir, name) != null) {
                        problem = "There is already a game file named " + name + ".";
                    } else {
                        f.writeText(dir, name, text);
                        Game.arrived(f, name);
                        writeSetting(f, "GAME", name);
                    }
                } catch (IOException | RuntimeException e) {
                    problem = "Could not write the game file: " + e.getMessage();
                }
                String p = problem;
                a.runOnUiThread(() -> {
                    v.setEnabled(true);
                    if (a.gone() || !v.isAttachedToWindow()) return;
                    if (p != null) {
                        err.setText(p);
                        return;
                    }
                    toast("Made " + name + "; it plays next");
                    done.accept(name);
                });
            });
        });
        button(c, "Back", v -> a.newGame.showStart());
        a.setScreen(scroll(c));
    }

    // ---------------------------------------------------------------- the room

    /**
     * The room fields for a game: slot (a game file's own), address, password and room page. A game file keeps them
     * in itself; a patch file's go in its <game>.conf. {@code saved} runs after each save.
     */
    static final String RA_DROIDDECK = "RetroArch (DroidDeck)", RA_ANDROID = "RetroArch (Android \u2013 manual setup required)",
        SNES9X = "Snes9x (DroidDeck)";

    /** The name an emulator from {@link Parts.Needs#emulator} goes by in the app, or null. */
    static String emulatorName(String emu) {
        if (emu == null) return null;
        switch (emu) {
            case "retroarch": return RA_DROIDDECK;
            case "retroarch-app": return RA_ANDROID;
            case "snes9x": return SNES9X;
            default: return null;
        }
    }

    /**
     * The emulator for one game, in its <game>.conf (read after settings.conf): RETROARCH= (Droidipelago's RetroArch
     * or the RetroArch app) and, for SNES games, SNES_EMULATOR= (RetroArch or Snes9x); "Follow global setting"
     * removes both. {@code sni}: the game's SNES kind from {@link Parts.Needs#sni} ("snes", "prefer-snes9x" or
     * "snes9x"), null for other systems; {@code globalEmu}: what settings.conf alone gives it.
     */
    void emulatorForm(LinearLayout c, Game g, String sni, String globalEmu, Conf own) {
        String ra = nz(own.get("RETROARCH")).toLowerCase(Locale.ROOT), sn = nz(own.get("SNES_EMULATOR")).toLowerCase(Locale.ROOT);
        boolean snes = sni != null, needs9x = "snes9x".equals(sni);
        String now = emulatorName(globalEmu);
        RadioGroup rg = new RadioGroup(a);
        RadioButton same = radio(rg, "Follow global setting", now != null ? "Now: " + now : "As chosen in Settings");
        RadioButton inside = null, app = null, s9 = null;
        if (!needs9x) {
            inside = radio(rg, RA_DROIDDECK, "A preconfigured installation of Linux RetroArch. Runs out of the box in the"
                + " DroidDeck container.");
            app = radio(rg, RA_ANDROID, "Uses your existing RetroArch installation on this device (including your customized"
                + " controls, hotkeys, shaders, etc.). See Help for version and setting requirements.");
        }
        if (snes) s9 = radio(rg, SNES9X, needs9x
            ? "A preconfigured Snes9x made for Archipelago (snes9x-nwa). Runs out of the box in the DroidDeck container. This"
                + " game needs it: it does not work in RetroArch."
            : "A preconfigured Snes9x made for Archipelago (snes9x-nwa). Runs out of the box in the DroidDeck container. Some"
                + " SNES games run faster in it. Its saves are kept apart from RetroArch's.");
        c.addView(rg);
        RadioButton checked = s9 != null && sn.equals("snes9x") ? s9
            : app != null && (ra.equals("android") || ra.equals("app")) ? app
            : inside != null && (ra.equals("droidipelago") || sn.equals("retroarch")) ? inside : same;
        checked.setChecked(true);
        final RadioButton fInside = inside, fApp = app, fS9 = s9;
        rg.setOnCheckedChangeListener((group, id) -> {
            boolean toApp = fApp != null && id == fApp.getId(), toInside = fInside != null && id == fInside.getId();
            boolean toS9 = fS9 != null && id == fS9.getId();
            String raValue = toApp ? "android" : toInside ? "droidipelago" : null;
            String snesValue = !snes ? null : toS9 ? "snes9x" : toApp || toInside ? "retroarch" : null;
            Folder f = a.folder;
            background(() -> {  // folder access stays off the main thread
                try {
                    Conf conf = new Conf(f.readText(f.rootId, g.confName()), false);
                    conf.set("RETROARCH", raValue);
                    conf.set("SNES_EMULATOR", snesValue);
                    f.writeText(f.rootId, g.confName(), conf.text());
                    toast("Saved in " + g.confName());
                } catch (IOException | RuntimeException e) {
                    toast("Could not save: " + e.getMessage());
                }
            });
        });
    }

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
            // The fields are read here, on the main thread; the files are read and written in the background.
            String sl = slotField == null ? null : slotField.getText().toString().trim();
            String sv = srv.getText().toString().trim(), pwd = pw.getText().toString(), rp = rm.getText().toString().trim();
            if (g.gameFile && (sl.isEmpty() || sv.isEmpty())) {
                err.setText("A game file needs the slot name and the room address.");
                return;
            }
            v.setEnabled(false);
            background(() -> {
                String problem = null;
                try {
                    if (g.gameFile) {
                        // A game file holds its own room; the launcher reads its lines as they are.
                        Conf conf = new Conf(f.readText(g.dirId, g.file.name), true);
                        conf.set("SLOT", sl);
                        conf.set("SERVER", sv);
                        conf.set("PASSWORD", pwd);
                        conf.set("ROOM", rp);
                        f.writeText(g.dirId, g.file.name, conf.text());
                    } else {
                        // A patch file's settings go in <game>.conf next to settings.conf, read after it.
                        Conf conf = new Conf(f.readText(f.rootId, g.confName()), false);
                        conf.set("SERVER", sv);
                        conf.set("PASSWORD", pwd);
                        conf.set("ROOM", rp);
                        f.writeText(f.rootId, g.confName(), conf.text());
                    }
                } catch (IOException | RuntimeException e) {
                    problem = "Could not save: " + e.getMessage();
                }
                String p = problem;
                a.runOnUiThread(() -> {
                    v.setEnabled(true);
                    if (a.gone() || !v.isAttachedToWindow()) {
                        if (p != null) toast(p);
                        return;
                    }
                    err.setText(p == null ? "" : p);
                    if (p != null) return;
                    toast("Saved");
                    if (saved != null) saved.run();
                });
            });
        });
        note(c, g.gameFile ? "Saved in " + g.file.name + "." : "Saved in " + g.confName() + " in the Droidipelago folder, for this game only.");

        // ---- the room's own tracker: what this slot has received, and its hints; works with no game running.
        // Read from the fields when pressed, so a room page just typed in works before saving.
        // Folded away at first: it is not part of setting a game up.
        TextView fold = text(c, "\u25B8  Items and hints", 16, TEXT, true);
        fold.setPadding(0, dp(14), 0, dp(6));
        LinearLayout more = new LinearLayout(a);
        more.setOrientation(LinearLayout.VERTICAL);
        more.setVisibility(View.GONE);
        c.addView(more, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        fold.setOnClickListener(v -> {
            boolean open = more.getVisibility() != View.VISIBLE;
            more.setVisibility(open ? View.VISIBLE : View.GONE);
            fold.setText((open ? "\u25BE" : "\u25B8") + "  Items and hints");
        });
        note(more, "What you have received and your hints, from the room page. Needs internet; works with no game running.");
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        java.util.function.Supplier<String[]> where = () -> {
            String sv = srv.getText().toString().trim();
            String r = rm.getText().toString().trim(), page = !r.isEmpty() ? r : nz(settings.get("ROOM"));
            // The site: from the room page when it is a full address, else from the room address.
            String host = page.contains("://") ? Game.host(nz(Uri.parse(page).getHost()))
                : Game.host(!sv.isEmpty() ? sv : !nz(globalServer).isEmpty() ? globalServer : fromPatch);
            String id = Game.roomId(page, g.file.name);
            if (host.isEmpty() || id.isEmpty()) {
                box.removeAllViews();
                text(box, "Fill in \"Room page\" above first: your room's page, such as"
                    + " https://archipelago.gg/room/xxxxxxxx.", 15, BAD, false);
                return null;
            }
            return new String[] {host, id};
        };
        button(more, "Show items and hints", v -> {
            String[] w = where.get();
            if (w != null) loadTracker(box, w[0], w[1], g);
        });
        button(more, "Open the room page in the browser", v -> {
            String[] w = where.get();
            if (w != null) a.openOutside(Uri.parse("https://" + w[0] + "/room/" + w[1]));
        });
        more.addView(box, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
    }

    /** Asks the room's public API for the tracker's id and the slot's number, then shows the slot's tracker page. */
    private void loadTracker(LinearLayout box, String host, String roomId, Game g) {
        box.removeAllViews();
        TextView status = note(box, "Asking " + host + " ...");
        io.run(() -> {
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
            a.ui(() -> {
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
        sw("START_SCREEN", "1", "Say which game is starting",
            "For a few seconds at each start, a screen names the game, your slot, the file and the Droidipelago folder it"
                + " is in. Off: straight to the black screen while the game loads."),
        sw("WAKE_ROOM", "1", "Wake a paused room",
            "archipelago.gg pauses a room nobody has used for two hours. Droidipelago opens the room's page to start it again."),
        new Opt("SNES_EMULATOR", "", "Emulator for SNES games",
            "Automatic uses Snes9x for Kirby's Dream Land 3 and Yoshi's Island, which need it, and for Lufia II, A Link to the"
                + " Past, EarthBound and SMZ3, which run faster in it; RetroArch for the rest. The two keep separate saves.",
            new String[][] {{"", "Automatic"}, {"retroarch", "RetroArch"}, {"snes9x", SNES9X}}, false),
        new Opt("RETROARCH", "", "RetroArch Environment",
            "Where games that run in RetroArch play: SNES, Nintendo 64, PlayStation, Genesis, DS, Zillion and Gauntlet"
                + " Legends. " + RA_DROIDDECK + " is a preconfigured Linux RetroArch that runs out of the box in the DroidDeck"
                + " container. " + RA_ANDROID + " uses your existing RetroArch on this device, with your own controls, hotkeys"
                + " and shaders, and its saves stay in that app. Each game can also choose for itself on its own page.",
            new String[][] {{"", RA_DROIDDECK}, {"android", RA_ANDROID}}, false),
        new Opt("PS2_FOLDER", "", "Folder for PS2 game discs",
            "Where Droidipelago puts the PS2 game disc it makes, for ARMSX2 to open: a folder ARMSX2 already lists, such as"
                + " ROMs/ps2 (from the top of internal storage) or /storage/XXXX-XXXX/ROMs/ps2 on an SD card. Empty: the"
                + " Droidipelago/patched_games/ps2 folder.", TEXT_OPT, false),
        new Opt("GC_FOLDER", "", "Folder for GameCube game discs",
            "Where Droidipelago puts the GameCube game disc it makes, for Dolphin to open: a folder Dolphin already lists, such"
                + " as ROMs/gc (from the top of internal storage) or /storage/XXXX-XXXX/ROMs/gc on an SD card. Empty: the"
                + " Droidipelago/patched_games/gamecube folder.", TEXT_OPT, false),
        new Opt("N3DS_FOLDER", "", "Folder with your 3DS games",
            "Where your own 3DS games are, if not in Droidipelago/roms: the folder Azahar lists, such as ROMs/3ds (from the top"
                + " of internal storage) or /storage/XXXX-XXXX/ROMs/3ds on an SD card. Droidipelago only reads them.",
            TEXT_OPT, false),
        new Opt("AZAHAR_FOLDER", "", "Azahar's user folder",
            "The folder you chose when you first opened Azahar, the 3DS emulator. Droidipelago puts the room's changes to a 3DS"
                + " game there. Empty: Droidipelago looks for it. Set it if it is not found, such as azahar (from the top of"
                + " internal storage) or /storage/XXXX-XXXX/azahar on an SD card.", TEXT_OPT, false),
        sw("AP_PANEL", "1", "Game page for this app",
            "While a game runs, its messages, hints, chat and tracker appear in the Running tab. Off: nothing appears there."),
        sw("TRACKER", "1", "Map and item tracker (PopTracker)",
            "The Running tab's Tracker view, when there is a PopTracker pack for your game."),
        sw("TRACKER_DOWNLOAD", "1", "Download tracker packs",
            "The first time you play a game, fetch its PopTracker pack from its author's page: the version"
                + " Droidipelago's list has checked (TRACKER_DOWNLOAD=latest in settings.conf: the newest instead). Off: only"
                + " the packs you put in Droidipelago/trackers. The list of packs is gathered automatically from community"
                + " sources, on a best-effort basis: the packs have not been vetted, and you use them at your own risk."),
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
        sw("NATIVE_HELPERS", "1", "Run small helpers natively",
            "The status line and the Running tab's page run on the handheld's own Python instead of under x86 translation,"
                + " which uses less memory. Turn it off only if the Running tab or the room status stops working."),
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

    /**
     * The settings by what they are about, the everyday ones first; a setting no group names goes under Advanced, so a new
     * one is never left out. The keys and values in settings.conf are as before.
     */
    static final String[][] SETTING_GROUPS = {
        {"While you play", "NOTIFY_ITEMS", "WAKE_ROOM", "AP_PANEL"},
        {"Emulators", "SNES_EMULATOR"},
        {"Tracker", "TRACKER", "TRACKER_DOWNLOAD"},
        {"Android-native emulators", "RETROARCH", "PS2_FOLDER", "GC_FOLDER", "N3DS_FOLDER", "AZAHAR_FOLDER"},
        {"New versions", "UPDATE_CHECK"},
    };

    /**
     * Settings the tab does not show, not even under Advanced; settings.conf still takes them. START_SCREEN: rarely
     * wanted off. TRACKER_PACK, TRACKER_VARIANT and TRACKER_SIZE: they
     * belong to one game's pack, so they go in that game's .conf.
     */
    static final java.util.Set<String> NOT_SHOWN = new java.util.HashSet<>(java.util.Arrays.asList("START_SCREEN", "TRACKER_PACK",
        "TRACKER_VARIANT", "TRACKER_SIZE"));

    /** A few words under a group's heading, before its settings. */
    private void groupIntro(LinearLayout c, String group) {
        if (!group.equals("Android-native emulators")) return;
        note(c, "These games play in emulator apps of their own (the RetroArch app, ARMSX2, Dolphin, Azahar), which you"
            + " install and set up yourself. DroidDeck has to keep running in the background while you play: it"
            + " coordinates the emulator, the Archipelago server and this app. Help has the setup for each one.");
        button(c, "Setup in Help", v -> a.showTab(MainActivity.HELP));
    }

    private void buildSettings(SettingsData d) {
        LinearLayout c = column();
        heading(c, "Settings");
        runningNote(c);

        heading(c, "Droidipelago folder");
        note(c, a.folder.describe());
        button(c, "Choose another folder", v -> a.pickFolder());
        button(c, "Check for new versions", v -> a.updates.show());
        button(c, "Emulators and PC games", v -> a.updates.showParts());
        note(c, "New versions asks GitHub for a newer version of this app or of the files in your Droidipelago folder, and"
            + " updates them here. Emulators and PC games shows which ones this handheld has, downloads the ones you want or"
            + " removes one to free space.");

        java.util.Set<String> placed = new java.util.HashSet<>();
        for (String[] grp : SETTING_GROUPS) {
            heading(c, grp[0]);
            groupIntro(c, grp[0]);
            for (int k = 1; k < grp.length; k++) {
                for (Opt o : OPTS) if (o.key.equals(grp[k])) { addOpt(c, o, d); placed.add(o.key); }
            }
        }
        appIconSection(c);

        // Advanced: folded away; for looking into a problem.
        TextView fold = text(c, "\u25B8  Advanced", 19, TEXT, true);
        fold.setPadding(0, dp(16), 0, dp(2));
        LinearLayout adv = new LinearLayout(a);
        adv.setOrientation(LinearLayout.VERTICAL);
        adv.setVisibility(View.GONE);
        c.addView(adv, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        fold.setOnClickListener(v -> {
            boolean open = adv.getVisibility() != View.VISIBLE;
            adv.setVisibility(open ? View.VISIBLE : View.GONE);
            fold.setText((open ? "\u25BE" : "\u25B8") + "  Advanced");
        });
        note(adv, "Only needed when something is not working.");
        for (Opt o : OPTS) if (!placed.contains(o.key) && !NOT_SHOWN.contains(o.key)) addOpt(adv, o, d);
        a.setScreen(scroll(c));
    }

    /** One setting: a switch, a text field or a choice, saved in settings.conf as soon as it changes. */
    private void addOpt(LinearLayout c, Opt o, SettingsData d) {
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
                saveSetting(o.key, v.equals(o.def) ? null : v, () -> toast(o.label + (on ? ": on" : ": off")));
            });
            c.addView(s, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
            note(c, o.help);
        } else if (o.choices == TEXT_OPT) {
            EditText e = field(c, o.label, cur, "", InputType.TYPE_CLASS_TEXT);
            String[] last = {cur};
            Runnable save = () -> {
                String v = e.getText().toString().trim();
                if (v.equals(last[0])) return;
                // Counted as saved at once, so Done and the focus moving away do not both save it; put back
                // if the write fails.
                String before = last[0];
                last[0] = v;
                Folder f = a.folder;
                if (f == null) return;
                background(() -> {
                    try {
                        writeSetting(f, o.key, v.isEmpty() ? null : v);
                        toast(o.label + " saved");
                    } catch (IOException | RuntimeException ex) {
                        toast("Could not save settings.conf: " + ex.getMessage());
                        a.runOnUiThread(() -> { if (v.equals(last[0])) last[0] = before; });
                    }
                });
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
                    if (on) saveSetting(o.key, pair[0].isEmpty() ? null : pair[0], () -> toast(o.label + ": " + pair[1]));
                });
            }
            c.addView(rg);
            note(c, o.help);
        }
    }

    /** Which icon this app has in the launcher (kept by Android, not in settings.conf). */
    private void appIconSection(LinearLayout c) {
        heading(c, "App icon");
        RadioGroup rg = new RadioGroup(a);
        AppIcon now = AppIcon.current(a);
        for (AppIcon icon : AppIcon.values()) {
            RadioButton r = radio(rg, icon.label, "");
            android.graphics.drawable.Drawable d = a.getDrawable(icon.image);
            d.setBounds(0, 0, dp(48), dp(48));
            r.setCompoundDrawablesRelative(d, null, null, null);
            r.setCompoundDrawablePadding(dp(12));
            if (icon == now) r.setChecked(true);
            // A tap, not a change of the tick, so that putting the tick back after Cancel does not ask again.
            r.setOnClickListener(v -> {
                if (icon != now) confirmIcon(icon, () -> rg.check(rg.getChildAt(now.ordinal()).getId()));
            });
        }
        c.addView(rg);
        note(c, "How this app appears in your app list and in home apps that support alternate app icons.");
    }

    /** Asks first: Android closes an app whose launcher entry is switched off, and drops home screen shortcuts to it. */
    private void confirmIcon(AppIcon icon, Runnable cancelled) {
        new android.app.AlertDialog.Builder(a)
            .setTitle("Change the app icon?")
            .setMessage("This app will close. Open it again from your app list, where the new icon can take a few seconds"
                + " to appear. If you put this app on your home screen, you will need to add it there again.")
            .setPositiveButton("Change and close", (d, w) -> {
                icon.use(a);
                a.finishAndRemoveTask();
            })
            .setNegativeButton("Cancel", (d, w) -> cancelled.run())
            .setOnCancelListener(d -> cancelled.run())
            .show();
    }

    /**
     * Help: keeping DroidDeck running while a game plays in another app. DroidDeck's Background behavior setting decides
     * it; the Companion cannot change it (Android gives other apps no way to), so it opens the right tab and says what to
     * press. A Droidipelago session reads the Steam tab's value, not the Desktop tab's (docs/DROIDDECK-LINKS.md).
     */
    private void keepRunningHelp(LinearLayout c) {
        subheading(c, "Keep DroidDeck running behind other apps");
        text(c, "For games played in another app (the RetroArch app, ARMSX2, Dolphin, Azahar), DroidDeck still runs the"
            + " part that is connected to the room: it coordinates the emulator, the Archipelago server and this app."
            + " Normally DroidDeck pauses when another app comes to the front or the screen goes off, and while it is"
            + " paused no items arrive and your checks are not sent. There are two ways to keep it running:", 16, TEXT, false);
        text(c, "\u2022  Always, set once (easiest): set DroidDeck's Background behavior to Never. Press the button below,"
            + " then Options under Play Steam (or swipe up), choose Session, then Background behavior. Use the one on the"
            + " Steam tab, not the Desktop tab. If you don't see Options or Session there, start Droidipelago and change it"
            + " from DroidDeck's in-game menu, under Session. DroidDeck then keeps running behind any app and with the screen"
            + " off, which uses more battery, and it applies to Steam games too. Stop Droidipelago when you are done.\n"
            + "\u2022  The small window, each time: once Droidipelago's screen says what to do next, press Home. DroidDeck"
            + " shrinks to a small window on top of the other app. Drag it to a corner where it covers nothing you need and"
            + " leave it open; don't drop it on the X that appears while you drag, which closes it. After the handheld"
            + " sleeps, the window says Suspended: open DroidDeck, tap its play button, press Home and go back to your game.",
            15, DIM, false);
        button(c, "Open DroidDeck's Steam tab", v -> AppLinks.open(a, AppLinks.DROIDDECK, AppLinks.droidDeckPage("steam")));
        text(c, "If items stop arriving, DroidDeck is probably paused: open it once so it carries on, then go back to your"
            + " game. If it opens on its front page, pull down Android's notifications and tap DroidDeck's.", 16, TEXT, false);
    }

    /** Help: one emulator app's setup, as a heading, a line on what it is, and the steps done once. */
    private void emulatorHelp(LinearLayout c, String title, String what, String once) {
        subheading(c, title);
        text(c, what, 16, TEXT, false);
        text(c, once, 15, DIM, false);
    }

    // ---------------------------------------------------------------- Help

    /** The basics, always one tap away; README.txt in the folder has the rest. */
    void showHelp() {
        cancel();
        LinearLayout c = column();
        heading(c, "Getting started").setTag("h1");
        checklist(c, a.folder != null);

        heading(c, "Adding a game").setTag("h1");
        text(c, "Press ⊕. You need the patch file from your room page or, for games without one, your slot name and"
            + " the room address. The app then guides you through the rest: the ROM, any extra files and the tracker.", 16, TEXT, false);

        heading(c, "Starting a game").setTag("h1");
        text(c, "Open the Droidipelago tile on DroidDeck's Desktop tab, or press \u25B6 next to a game under Games. The tile"
            + " plays the game ticked under Games, or the newest one if none is ticked. The first start after an install or"
            + " update takes a minute or two on a black screen. After moving the Droidipelago folder, remove the tile and"
            + " add it again.", 16, TEXT, false);

        heading(c, "Android-native emulators").setTag("h1");
        text(c, "Some games play in an emulator app of its own instead of inside DroidDeck: PS2 games in ARMSX2, GameCube"
            + " games in Dolphin, 3DS games in Azahar, and, if you choose, RetroArch games in your own RetroArch app. You"
            + " install and set up these apps yourself, once, as below. Each time you play: start the Droidipelago tile,"
            + " keep DroidDeck running, then open the game in the emulator app.", 16, TEXT, false);
        keepRunningHelp(c);

        subheading(c, "Playing in your own RetroArch app");
        text(c, "Games that run in RetroArch (SNES, Nintendo 64, PlayStation, Genesis, DS, Zillion, Gauntlet Legends) can"
            + " use the RetroArch already installed on this handheld, with your own controls, hotkeys and shaders: choose "
            + RA_ANDROID + " in Settings, or on one game's page under Emulator. It needs:", 16, TEXT, false);
        text(c, "\u2022  RetroArch from 25 March 2026 or later: a nightly build (buildbot.libretro.com/nightly/android/,"
            + " RetroArch_aarch64.apk for most handhelds) or a release after 1.22.2. Older versions start the game, but"
            + " Droidipelago never connects to it.\n"
            + "\u2022  In RetroArch: Settings > Network > Network Commands on (port 55355).\n"
            + "\u2022  The game's core, from Load Core > Download a Core: bsnes-mercury Performance (SNES), Mupen64Plus-Next"
            + " (Nintendo 64), PCSX-ReARMed (PlayStation), Genesis Plus GX (Genesis, Zillion), melonDS DS (DS).\n"
            + "\u2022  Each time: start the Droidipelago tile, then open the game in RetroArch from Droidipelago/play (the"
            + " Running tab has a button for it). Saves stay in RetroArch.\n"
            + "More in the player guide, README.txt: \"Play in the RetroArch app instead\".", 15, DIM, false);

        emulatorHelp(c, "PS2 games in ARMSX2",
            "Install ARMSX2 and give it your PS2 BIOS, as its guide says. Droidipelago makes the game disc from your own"
                + " plain .iso in Droidipelago/roms.",
            "Once:\n"
                + "\u2022  In ARMSX2's settings, turn PINE on (port 28011).\n"
                + "\u2022  Turn RetroAchievements Hardcore mode off: it turns PINE off when a game starts.\n"
                + "\u2022  Add Droidipelago/patched_games/ps2 to ARMSX2's game folders, or set Folder for PS2 game discs in"
                + " Settings to a folder ARMSX2 already lists.\n"
                + "Each time: start the tile (the first start with a new room copies the disc, a few minutes), then start"
                + " the disc it names in ARMSX2. Saves are ARMSX2's memory cards.");
        emulatorHelp(c, "GameCube games in Dolphin",
            "Install Dolphin. Droidipelago makes the room's disc from your own plain .iso in Droidipelago/roms when the"
                + " game's .apworld can; otherwise make it on a computer and copy it into Droidipelago/patched_games/gamecube"
                + " with the patch file's name (.iso or .rvz).",
            "Once for each game:\n"
                + "\u2022  Start the tile with the patch file in place: it puts a small settings file (such as GM8E01.ini) in"
                + " Droidipelago/patched_games/gamecube and names it on screen.\n"
                + "\u2022  Open Dolphin once, then copy that file into Dolphin's GameSettings folder with the handheld's own"
                + " Files app (its menu lists Dolphin Emulator as a place).\n"
                + "\u2022  Add Droidipelago/patched_games/gamecube to Dolphin's game list, or set Folder for GameCube game"
                + " discs in Settings to a folder Dolphin already lists.\n"
                + "Each time: start the tile, then the game in Dolphin. Its screen stays black until Droidipelago connects,"
                + " up to a minute. Saves are Dolphin's memory cards.");
        emulatorHelp(c, "3DS games in Azahar",
            "Install Azahar, version 2126 or newer. Your own game must be a decrypted .3ds or .cci file, in"
                + " Droidipelago/roms or in a folder Azahar lists (then set Folder with your 3DS games in Settings).",
            "Once:\n"
                + "\u2022  Open Azahar and make a new user folder for it, named azahar, say. If Droidipelago cannot find it,"
                + " set Azahar's user folder in Settings.\n"
                + "\u2022  In Azahar: Settings > Debug > Enable RPC Server on.\n"
                + "\u2022  Settings > Gamepad > Auto-Map Controller, for the handheld's own buttons; system language English.\n"
                + "Each time: start the tile, then close Azahar completely if the room is new, and start the game in it."
                + " Start a new file for a new room. Saves are Azahar's.");
        text(c, "The player guide, README.txt, has the details for each, and the games played so far.", 15, DIM, false);

        heading(c, "While you play").setTag("h1");
        text(c, "Click the right stick (R3) for the game's menu, and the left stick (L3) to pause. The Running tab shows"
            + " your items, hints and chat; its ☰ button brings back these tabs. On a handheld with one screen, its ⧉"
            + " button floats a small window with the newest items and hints (or the tracker) over the game; Android's"
            + " split screen works too.", 16, TEXT, false);

        heading(c, "If a game does not start").setTag("h1");
        text(c, "A message on the game screen says what is missing and what to do. The details are in"
            + " Droidipelago/logs, in the game's launcher.log: that is the file to send to whoever is helping you.", 16, TEXT, false);

        heading(c, "The full guide").setTag("h1");
        text(c, "README.txt in the Droidipelago folder is the full guide: saves, trackers, the games played in other"
            + " emulator apps, controller profiles and every setting. It is also online.", 16, TEXT, false);
        button(c, "Open the guide online", v -> a.openOutside(Uri.parse(
            "https://github.com/thraeg/droidipelago/blob/main/build/files/README-runtime.txt")));

        heading(c, "About").setTag("h1");
        for (String line : new String[] {
            "Unofficial fan project; not affiliated with Archipelago or DroidDeck.",
            "Code is mostly AI-generated under human direction and testing.",
            "Use only your own legally acquired copyrighted material.",
            "Downloads are community-sourced but not vetted, and are at your own risk.",
            "All thanks and credit to all community developers whose work this is built on top of.",
        }) {
            // A full-size bullet, with wrapped lines lined up after it (BulletSpan's dot is tiny before Android 9).
            TextView v = text(c, "", 16, TEXT, false);
            String mark = "•  ";
            android.text.SpannableString t = new android.text.SpannableString(mark + line);
            t.setSpan(new android.text.style.LeadingMarginSpan.Standard(0, Math.round(v.getPaint().measureText(mark))),
                0, t.length(), android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            v.setText(t);
        }
        fold(c, "h1");
        a.setScreen(scroll(c));
    }

    /** A heading inside a Help section, folded on its own within it (fold). */
    private TextView subheading(LinearLayout c, String s) {
        TextView t = text(c, s, 17, TEXT, true);
        t.setPadding(0, dp(10), 0, dp(2));
        t.setTag("h2");
        return t;
    }

    /**
     * Help's sections, closed until tapped: everything after a heading (tag h1, or h2 for a heading inside a
     * section), up to the next one of the same level, goes into a body that the heading shows and hides. Anything
     * before the first heading stays as it is.
     */
    private void fold(LinearLayout c, String level) {
        List<View> all = new ArrayList<>();
        for (int i = 0; i < c.getChildCount(); i++) all.add(c.getChildAt(i));
        c.removeAllViews();
        LinearLayout body = null;
        for (View v : all) {
            if (level.equals(v.getTag()) && v instanceof TextView) {
                TextView h = (TextView) v;
                String title = h.getText().toString();
                h.setText("\u25B8  " + title);
                h.setContentDescription(title + ", collapsed");
                c.addView(h, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT));                 // the whole row is the tap target
                LinearLayout b = new LinearLayout(a);
                b.setOrientation(LinearLayout.VERTICAL);
                b.setVisibility(View.GONE);
                if (level.equals("h2")) b.setPadding(dp(16), 0, 0, 0);
                c.addView(b, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                    ViewGroup.LayoutParams.WRAP_CONTENT));
                h.setOnClickListener(x -> {
                    boolean open = b.getVisibility() != View.VISIBLE;
                    b.setVisibility(open ? View.VISIBLE : View.GONE);
                    h.setText((open ? "\u25BE  " : "\u25B8  ") + title);
                    h.setContentDescription(title + (open ? ", expanded" : ", collapsed"));
                });
                body = b;
            } else if (body != null) {
                body.addView(v);
            } else {
                c.addView(v);
            }
        }
        if (level.equals("h1")) {
            for (int i = 0; i < c.getChildCount(); i++) {
                View v = c.getChildAt(i);
                if (v instanceof LinearLayout && !(v.getTag() instanceof String)) fold((LinearLayout) v, "h2");
            }
        }
    }

    private static String nz(String s) {
        return s == null ? "" : s;
    }
}
