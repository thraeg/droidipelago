package org.droidipelago.companion;

import android.app.Activity;
import android.app.PendingIntent;
import android.app.PictureInPictureParams;
import android.app.RemoteAction;
import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.drawable.Icon;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.DocumentsContract;
import android.util.Log;
import android.util.Rational;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.view.inputmethod.InputMethodManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * The Droidipelago app (the Companion in this repository), meant for the bottom screen of a two-screen handheld. Its Running tab shows the page
 * that the running Droidipelago game serves on this device (ap_panel.py, http://127.0.0.1:38290/). Its other
 * tabs (Screens) work with no game running: which game to play next, the room for it, and the settings, all
 * kept in the player's Droidipelago folder (Folder), which the player picks once.
 *
 * Once the player has gone back to the game on the other screen, the window stops taking focus, so touching
 * the page's buttons leaves the controller with the game. It takes focus again only to type in the page's
 * text box: the page tells the app (DroidipelagoCompanion.typing) when the box is touched and when the line
 * has been sent.
 *
 * The window is never unfocusable while it has focus: Android then still sends this screen's key presses to
 * the app, finds no window to take them and reports the app as not responding.
 *
 * On a handheld with one screen it can float over the game instead, in Android's small picture-in-picture window
 * (the page's "Float over the game" button, pip()), or sit beside it in split screen. The page keeps updating in
 * both: it pauses only when the app cannot be seen at all (onStop).
 */
public class MainActivity extends Activity {
    static final String TAG = "DroidipelagoCompanion";
    // ap_panel.py serves on 38290, or on the next free port up to 38299 when that one is taken. Each is asked
    // for /api/hello, and the first that answers as Droidipelago's page is shown, so another program on 38290
    // is never mistaken for it.
    static final int FIRST_PORT = 38290, LAST_PORT = 38299;
    static final String MARKER = "\"droidipelago\": \"companion-page\"";
    static final int RETRY_MS = 3000;

    static final String WAITING = "<!doctype html><html><head><meta name='viewport' content='width=device-width,"
        + " initial-scale=1'><style>html,body{height:100%;margin:0;background:#101418;color:#e6e9ec;"
        + "font:18px/1.4 system-ui,sans-serif;display:flex;align-items:center;justify-content:center;"
        + "text-align:center}div{max-width:30em;padding:16px}b{font-size:22px}button{background:#2d333b;color:inherit;"
        + "border:1px solid #444c56;border-radius:6px;padding:10px 18px;font:inherit;cursor:pointer}"
        // In the small floating window (or any window this short), the title alone.
        + "@media (max-height:260px){p{display:none}}</style></head><body><div>"
        + "<b>No game is running</b><p>Start a game from the Droidipelago tile in DroidDeck. This screen shows the"
        + " game's items, hints and chat as soon as it is running.</p>"
        + "<p><button onclick='DroidipelagoCompanion.openDroidDeck()'>\u25B6&nbsp; Open DroidDeck</button></p>"
        + "<p>Games chooses the game, Settings has the rest, and Help explains how it all fits together.</p>"
        + "</div></body></html>";

    /**
     * Added to the game's page (next to Messages / Tracker) when it has loaded: a button that shows the tabs. Done
     * from the app rather than in the page, so it works with every version of the launcher's page.
     */
    static final String MENU_BUTTON = "(function(){if(document.getElementById('ddmenu'))return;"
        + "var h=document.querySelector('header');if(!h||!window.DroidipelagoCompanion)return;"
        + "var b=document.createElement('button');b.id='ddmenu';b.title='Games, Settings and Help';"
        + "b.textContent='\u2630';b.style.cssText='background:#2d333b;color:inherit;border:1px solid #444c56;"
        + "border-radius:6px;padding:6px 12px;font:inherit;flex:none;cursor:pointer';"
        + "b.onclick=function(){DroidipelagoCompanion.menu()};"
        + "h.insertBefore(b,document.getElementById('views'));})();";

    /**
     * While the game waits for the RetroArch app (RETROARCH=android: play/retroarch-start.txt), a button the app adds
     * to the page's bar, beside ☰, that starts it there; removed again when there is no such request.
     */
    static final String RA_BUTTON_ON = "(function(){var h=document.querySelector('header');"
        + "if(!h||!window.DroidipelagoCompanion||document.getElementById('ddra'))return;"
        + "var b=document.createElement('button');b.id='ddra';b.title='Start the game in the RetroArch app';"
        + "b.textContent='\u25B6 RetroArch';b.style.cssText='background:#2d333b;color:inherit;border:1px solid #444c56;"
        + "border-radius:6px;padding:6px 12px;font:inherit;flex:none;cursor:pointer;margin-right:6px';"
        + "b.onclick=function(){DroidipelagoCompanion.startRetroArch()};"
        + "h.insertBefore(b,document.getElementById('ddmenu')||document.getElementById('views'));})();";
    static final String RA_BUTTON_OFF = "(function(){var b=document.getElementById('ddra');if(b)b.remove();})();";

    /**
     * On a handheld that has Android's picture-in-picture window, a button beside ☰ that floats the page over the
     * game (Bridge.floatWindow). Only for a page that has the small view (ap_panel.py's ddPip).
     */
    static final String PIP_BUTTON = "(function(){if(document.getElementById('ddpip'))return;"
        + "var h=document.querySelector('header');if(!h||!window.DroidipelagoCompanion||!window.ddPip)return;"
        + "var b=document.createElement('button');b.id='ddpip';b.title='Float over the game';"
        + "b.setAttribute('aria-label','Float over the game');"
        + "b.textContent='\u29C9';b.style.cssText='background:#2d333b;color:inherit;border:1px solid #444c56;"
        + "border-radius:6px;padding:6px 10px;font:inherit;flex:none;cursor:pointer';"
        + "b.onclick=function(){DroidipelagoCompanion.floatWindow()};"
        + "h.insertBefore(b,document.getElementById('ddmenu')||document.getElementById('views'));})();";

    /** The floating window's buttons (pipActions) reach the app through PipAction, with PIP_DO saying which. */
    static final String PIP_DO = "do";
    static final String PIP_MESSAGES = "msg", PIP_TRACKER = "tracker", PIP_OPEN = "open";

    static final int GAME = 0, PLAY = 1, SETTINGS = 2, HELP = 3, ADD = 4;
    static final int PICK_FOLDER = 1, PICK_PLACE = 2, PICK_FILE = 3;
    static final String[] TABS = {"Running", "Games", "Settings", "Help", "⊕"};

    Folder folder;
    Updates updates;
    Roms roms;
    NewGame newGame;
    /** What to do with the file the player picks (static: kept if Android re-creates the app while the picker is open). */
    private static java.util.function.BiConsumer<NewGame, Uri> picked;
    private Screens screens;
    private FrameLayout content;
    private final TextView[] tabs = new TextView[TABS.length];
    private int tab = -1;
    private boolean running;                  // a game's page answers
    private LinearLayout bar;                 // the tabs; hidden on the Running tab while a game runs
    private boolean menuOpen;                 // ... unless the player opened them with the page's menu button
    private AddIcon addIcon;
    /**
     * Under the tabs: the last game started from another Droidipelago folder than this app's, so what is changed here
     * does not reach it. (ap_panel.py's /api/hello says the game's folder; it is kept until another game says otherwise.)
     */
    private TextView elsewhere;
    static final String WHERE_PREFS = "where", RAN_FROM = "ran_from";

    private WebView web;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private boolean waiting;
    private boolean typing;
    private boolean top = true;
    private volatile boolean focusable = true;
    private final Runnable retry = this::find;
    /** In the floating window (picture-in-picture), and what it shows there: PIP_MESSAGES or PIP_TRACKER. */
    private boolean pip;
    private String pipView = PIP_MESSAGES;
    /** Whether the game shown has a tracker (the page says, ddPip); the floating window's Tracker button is off without. */
    private boolean pipTracker = true;
    /** The app's screen while it exists, for PipAction (main thread only). */
    private static java.lang.ref.WeakReference<MainActivity> current = new java.lang.ref.WeakReference<>(null);

    static MainActivity current() {
        MainActivity a = current.get();
        return a == null || a.gone() ? null : a;
    }

    /** One of the floating window's buttons (PipAction). */
    void pipAction(String what) {
        if (PIP_OPEN.equals(what)) {
            // Back to full size: bringing the app's own screen to the front takes it out of the small window.
            startActivity(new Intent(this, MainActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP));
        } else if (PIP_MESSAGES.equals(what) || PIP_TRACKER.equals(what)) {
            pipView = what;
            applyPip();
        }
    }
    private final Worker probe = new Worker();

    /** Called from the page. Only switches the window between "can type" and "leaves the controller alone". */
    public class Bridge {
        /** Returns whether the window could already take the keyboard (if not, the page asks for another tap). */
        @JavascriptInterface
        public boolean typing(boolean on) {
            boolean could = focusable;
            ui(() -> setTyping(on));
            return could;
        }

        /** The page has stopped answering (the game ended, or a new one is on another port): look again. */
        @JavascriptInterface
        public void lost() {
            ui(MainActivity.this::find);
        }

        /** The "No game is running" screen's button: DroidDeck's Desktop tab, where the Droidipelago tile is. */
        @JavascriptInterface
        public void openDroidDeck() {
            ui(() -> AppLinks.open(MainActivity.this, AppLinks.DROIDDECK, AppLinks.droidDeckPage("desktop")));
        }

        /** The page's "▶ RetroArch" button (RA_BUTTON_ON): the game in the RetroArch app, as the launcher asked. */
        @JavascriptInterface
        public void startRetroArch() {
            Folder f = folder;
            if (f == null) return;
            probe.run(() -> {
                java.util.Map<String, String> req = RetroArchStart.read(f);
                ui(() -> {
                    String err = req == null ? "No game is waiting for the RetroArch app." : RetroArchStart.start(MainActivity.this, req);
                    if (err != null) android.widget.Toast.makeText(MainActivity.this, err, android.widget.Toast.LENGTH_LONG).show();
                });
            });
        }

        /** The page's "Float over the game" button (PIP_BUTTON). */
        @JavascriptInterface
        public void floatWindow() {
            ui(MainActivity.this::pip);
        }

        /** In the floating window, the page has learnt whether the game has a tracker: the Tracker button follows. */
        @JavascriptInterface
        public void pipHasTracker(boolean has) {
            ui(() -> setPipTracker(has));
        }

        /** The menu button the app adds to the page: shows or hides the tabs. */
        @JavascriptInterface
        public void menu() {
            ui(() -> {
                menuOpen = !menuOpen;
                updateBar();
            });
        }
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        folder = Folder.load(this);
        screens = new Screens(this);
        updates = new Updates(this, screens);
        roms = new Roms(this);
        newGame = new NewGame(this, screens, roms);
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(0x10, 0x14, 0x18));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setSupportMultipleWindows(false);
        web.addJavascriptInterface(new Bridge(), "DroidipelagoCompanion");
        // Android's own long press (text selection, from about half a second) would cancel the touch before the
        // page's tracker turns a long press into a right click.
        web.setLongClickable(false);
        web.setHapticFeedbackEnabled(false);
        web.setOnLongClickListener(v -> true);
        // Back from the floating window, the WebView keeps a larger zoom than the page asks for (seen on Android 14),
        // which cuts off the right and the bottom of the page: once it has its new width, put the zoom back.
        web.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> {
            if (!pip && r - l != or - ol) handler.postDelayed(this::fixZoom, 400);
        });
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (isGamePage(uri)) return false;
                // Anything else (the room's page and trackers) opens in the player's browser.
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, uri).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                } catch (ActivityNotFoundException e) {
                    // no browser: stay on the page
                }
                return true;
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) showWaiting();
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                if (isGamePage(Uri.parse(url))) {
                    waiting = false;
                    view.evaluateJavascript(MENU_BUTTON, null);
                    if (canPip()) view.evaluateJavascript(PIP_BUTTON, null);
                    checkRetroArch();
                    if (pip) applyPip();
                }
            }
        });
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Screens.BG);
        bar = new LinearLayout(this);
        bar.setBackgroundColor(Screens.PANEL);
        for (int i = 0; i < TABS.length; i++) {
            TextView t = new TextView(this);
            t.setGravity(Gravity.CENTER);
            t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
            final int which = i;
            t.setOnClickListener(v -> showTab(which));
            if (i == ADD) {
                t.setContentDescription("Add a game");
                addIcon = new AddIcon(screens.dp(28));
                t.setForeground(addIcon);
            }
            bar.addView(t, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, i == ADD ? 0.45f : 1));
            tabs[i] = t;
        }
        root.addView(bar, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, screens.dp(44)));
        elsewhere = new TextView(this);
        elsewhere.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        elsewhere.setTextColor(0xff000000);
        elsewhere.setBackgroundColor(Screens.BAD);
        elsewhere.setPadding(screens.dp(12), screens.dp(8), screens.dp(12), screens.dp(8));
        elsewhere.setVisibility(View.GONE);
        elsewhere.setOnClickListener(v -> {
            String id = Places.docId(ranFrom());
            pickFolder(id != null ? id : "primary:Droidipelago");
        });
        root.addView(elsewhere, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        content = new FrameLayout(this);
        root.addView(content, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        setContentView(root);
        // With no game running, start where there is something to do.
        showTab(folder == null ? SETTINGS : PLAY);
        // A download started before Android re-created this screen is still running: show it again.
        if (Updates.busy()) updates.showJob();
        current = new java.lang.ref.WeakReference<>(this);
        find();
    }

    /**
     * This screen is closing or closed. isFinishing() alone is not enough: it stays false when Android destroys the
     * screen itself (to free memory, or to re-create it). Android sets both on the main thread, so a check there
     * holds until the code that made it returns; on another thread it may be out of date at once.
     */
    boolean gone() {
        return isFinishing() || isDestroyed();
    }

    /** Runs {@code r} on the main thread, unless this screen is gone by then. For the results of background work. */
    void ui(Runnable r) {
        runOnUiThread(() -> {
            if (!gone()) r.run();
        });
    }

    boolean gameRunning() {
        return running;
    }

    /**
     * While a game runs, its page gets the whole screen: the tabs show only when the player opens them with the
     * menu button, or is on one of the other tabs. With no folder chosen there are no tabs, only the screen that
     * asks for one.
     */
    void updateBar() {
        boolean shown = !pip && folder != null && (!running || tab != GAME || menuOpen);
        bar.setVisibility(shown ? View.VISIBLE : View.GONE);
        // The game's folder is not this app's folder: settings, the emulator choice and the next game, all saved here,
        // do not reach it.
        String from = ranFrom();
        boolean other = shown && Boolean.FALSE.equals(folder.isPath(from));
        if (other) {
            String there = Places.describe(Places.docId(from));
            elsewhere.setText((running ? "The game running now" : "The last game") + " was started from " + there
                + ", but this app is set to " + folder.describe() + ". What you change here (settings, the emulator, the"
                + " next game) does not reach a game started from " + there + ". Tap here to choose " + there
                + " instead, or start the tile for " + folder.describe() + " in DroidDeck.");
        }
        elsewhere.setVisibility(other ? View.VISIBLE : View.GONE);
    }

    /** The Droidipelago folder the last game was started from, as the launcher named it, or null. */
    String ranFrom() {
        return getSharedPreferences(WHERE_PREFS, Context.MODE_PRIVATE).getString(RAN_FROM, null);
    }

    /** Puts a screen of the app's own in place of whatever the content area showed. */
    void setScreen(View v) {
        content.removeAllViews();
        content.addView(v, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    void showTab(int which) {
        tab = which;
        menuOpen = false;
        updateBar();
        for (int i = 0; i < tabs.length; i++) {
            tabs[i].setText(i == ADD ? "" : i == GAME && running ? "Running \u25CF" : TABS[i]);
            tabs[i].setTextColor(i == which ? 0xff000000 : Screens.TEXT);
            tabs[i].setBackgroundColor(i == which ? Screens.ACCENT : Screens.PANEL);
        }
        addIcon.setColor(which == ADD ? 0xff000000 : Screens.TEXT);
        if (folder == null) {
            canFocus();
            screens.showSetup(null);
            return;
        }
        if (which == GAME) {
            screens.cancel();
            setScreen(web);
            // Back to the game page: touches on it leave the controller with the game again.
            if (!top && !typing) leaveFocus();
            return;
        }
        // The app's own screens have text fields: the window must be able to take the keyboard. Android gives it
        // focus at the next touch here; the player taps the game screen to give the controller back.
        canFocus();
        if (which == PLAY) screens.showPlay();
        else if (which == HELP) screens.showHelp();
        else if (which == ADD) newGame.showStart();
        else screens.showSettings();
    }

    /** Android's folder picker, opened where the folder usually is. */
    void pickFolder() {
        pickFolder("primary:Droidipelago");
    }

    /** Android's folder picker, opened at the folder {@code docId} ("primary:Droidipelago"). */
    void pickFolder(String docId) {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION
            | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        i.putExtra(DocumentsContract.EXTRA_INITIAL_URI,
            DocumentsContract.buildDocumentUri("com.android.externalstorage.documents", docId));
        try {
            startActivityForResult(i, PICK_FOLDER);
        } catch (ActivityNotFoundException e) {
            screens.showSetup("This handheld has no folder picker.");
        }
    }

    /** The folder picker, to choose where to download Droidipelago. */
    void pickPlace() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION
            | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        try {
            startActivityForResult(i, PICK_PLACE);
        } catch (ActivityNotFoundException e) {
            screens.showSetup("This handheld has no folder picker.");
        }
    }

    /**
     * Android's file picker, opened at Download, for any type of file (patch files, .apworld files and ROMs have no
     * type Android knows). The app reads only the file picked, once.
     */
    void pickFile(java.util.function.BiConsumer<NewGame, Uri> then) {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType("*/*");
        i.putExtra(DocumentsContract.EXTRA_INITIAL_URI,
            DocumentsContract.buildDocumentUri("com.android.externalstorage.documents", "primary:Download"));
        picked = then;
        try {
            startActivityForResult(i, PICK_FILE);
        } catch (ActivityNotFoundException e) {
            picked = null;
            screens.toast("This handheld has no file picker.");
        }
    }

    @Override
    protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (result != RESULT_OK || data == null || data.getData() == null) return;
        if (request == PICK_PLACE) {
            updates.placePicked(data.getData());
            return;
        }
        if (request == PICK_FILE) {
            java.util.function.BiConsumer<NewGame, Uri> then = picked;
            picked = null;
            if (then != null && folder != null) then.accept(newGame, data.getData());
            return;
        }
        if (request != PICK_FOLDER) return;
        Folder f;
        try {
            f = Folder.adopt(this, data.getData());
        } catch (RuntimeException e) {
            f = null;
        }
        if (f == null) {
            screens.showSetup("That folder has no Droidipelago.sh in it. Choose the Droidipelago folder, the one that"
                + " holds Droidipelago.sh and the patches and roms folders, or let the app download Droidipelago.");
            return;
        }
        folder = f;
        showTab(PLAY);
    }

    void openOutside(Uri uri) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, uri).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        } catch (ActivityNotFoundException e) {
            // no browser: stay here
        }
    }

    /** Looks for the page on its ports (off the main thread), then shows it, or the waiting screen. */
    private void find() {
        handler.removeCallbacks(retry);
        probe.run(() -> {
            String found = null, hello = null;
            for (int port = FIRST_PORT; port <= LAST_PORT && found == null; port++) {
                hello = hello(port);
                if (hello != null) found = "http://127.0.0.1:" + port + "/";
            }
            String url = found, from = found != null ? folderOf(hello) : null;
            ui(() -> {
                if (from != null) getSharedPreferences(WHERE_PREFS, Context.MODE_PRIVATE).edit().putString(RAN_FROM, from).apply();
                if (url != null) {
                    Log.i(TAG, "page at " + url);
                    web.loadUrl(url);
                    boolean started = !running;
                    running = true;
                    updateBar();
                    // A game has just started: show its page, unless the player is typing in one of the app's
                    // own fields.
                    View f = getCurrentFocus();
                    if (started && folder != null && tab != GAME && !(f instanceof android.widget.EditText)) showTab(GAME);
                    else if (started) tabs[GAME].setText("Running \u25CF");
                } else {
                    showWaiting();
                }
            });
        });
    }

    /** What the page on {@code port} answers to /api/hello, if it is Droidipelago's page; else null. */
    static String hello(int port) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL("http://127.0.0.1:" + port + "/api/hello").openConnection();
            c.setConnectTimeout(400);
            c.setReadTimeout(1500);
            if (c.getResponseCode() != 200) return null;
            try (InputStream in = c.getInputStream()) {
                byte[] b = new byte[4096];
                int n = 0, r;
                while (n < b.length && (r = in.read(b, n, b.length - n)) > 0) n += r;
                String s = new String(b, 0, n, StandardCharsets.UTF_8);
                return s.contains(MARKER) ? s : null;
            }
        } catch (IOException e) {
            return null;
        } finally {
            if (c != null) c.disconnect();
        }
    }

    /** The game's Droidipelago folder from /api/hello's answer, or null (an older launcher does not say). */
    static String folderOf(String hello) {
        try {
            String f = new JSONObject(hello).optString("folder", "");
            return f.isEmpty() ? null : f;
        } catch (JSONException | RuntimeException e) {
            return null;
        }
    }

    static boolean isGamePage(Uri uri) {
        String host = uri.getHost();
        return "http".equals(uri.getScheme()) && ("127.0.0.1".equals(host) || "localhost".equals(host));
    }

    /** No game is running (nothing answers on the port): say so, and try again every few seconds. */
    private void showWaiting() {
        waiting = true;
        if (running) {
            running = false;
            tabs[GAME].setText(TABS[GAME]);
            updateBar();
        }
        web.loadDataWithBaseURL("about:blank", WAITING, "text/html", "utf-8", null);
        handler.removeCallbacks(retry);
        handler.postDelayed(retry, RETRY_MS);
    }

    private void setTyping(boolean on) {
        typing = on;
        Log.i(TAG, "typing " + on + ", top " + top + ", focusable " + focusable);
        if (on) {
            // The window can now take the keyboard; Android gives it focus at the player's next touch (the page
            // asks for one), since an app cannot move focus between screens by itself.
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
            focusable = true;
            web.requestFocus();
        } else {
            InputMethodManager ime = getSystemService(InputMethodManager.class);
            if (ime != null) ime.hideSoftInputFromWindow(web.getWindowToken(), 0);
            // Stays focusable until the player goes back to the game (onWindowFocusChanged).
            if (!top) leaveFocus();
        }
    }

    // When the player touches the game's screen, Android makes that screen the focused one. On a two-screen
    // handheld each screen keeps its own focused window, so this window is not told it lost focus; it is told
    // that it is no longer the top activity.
    @Override
    public void onTopResumedActivityChanged(boolean top) {
        super.onTopResumedActivityChanged(top);
        this.top = top;
        Log.i(TAG, "top activity " + top + ", typing " + typing);
        if (!top && !typing && tab == GAME) leaveFocus();
        // This screen became the focused one some other way (a system window or gesture here): be able to take
        // its key presses, or Android reports the app as not responding.
        if (top && !focusable) canFocus();
    }

    private void canFocus() {
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
        focusable = true;
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        Log.i(TAG, "window focus " + hasFocus + ", typing " + typing);
        if (!hasFocus && !typing && tab == GAME && Build.VERSION.SDK_INT < 29) leaveFocus();   // older Android: one focus
    }

    /** The player is back in the game: touches here no longer take the controller from it. */
    private void leaveFocus() {
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
        focusable = false;
    }

    /** The launcher asks for the RetroArch app a little after the page is up: look again every few seconds. */
    private final Runnable raTick = new Runnable() {
        @Override
        public void run() {
            checkRetroArch();
            handler.postDelayed(this, 5000);
        }
    };

    /** Adds the page's "▶ RetroArch" button while the launcher waits for the RetroArch app, and removes it after. */
    void checkRetroArch() {
        Folder f = folder;
        if (f == null || waiting) return;
        probe.run(() -> {
            boolean on = RetroArchStart.read(f) != null;
            ui(() -> { if (!waiting) web.evaluateJavascript(on ? RA_BUTTON_ON : RA_BUTTON_OFF, null); });
        });
    }

    // The page is paused only once the app cannot be seen (onStop), not when it loses focus (onPause): in split screen
    // beside the game, or floating over it, it keeps showing new items and hints.
    @Override
    protected void onStart() {
        super.onStart();
        web.onResume();
        handler.removeCallbacks(raTick);
        handler.post(raTick);
    }

    @Override
    protected void onStop() {
        handler.removeCallbacks(raTick);
        web.onPause();
        super.onStop();
    }

    @Override
    protected void onResume() {
        super.onResume();
        hideBars();
        // The game may have started or ended while this was in the background, and the folder may have changed.
        if (waiting) {
            find();
        }
        if (tab != GAME && tab >= 0 && folder != null && Folder.load(this) == null) {
            folder = null;
            screens.showSetup("The app can no longer reach the Droidipelago folder. Choose it again.");
        }
    }

    @Override
    protected void onDestroy() {
        handler.removeCallbacksAndMessages(null);
        if (current.get() == this) current.clear();
        probe.close();
        screens.shutdown();
        web.destroy();
        updates.detach();
        super.onDestroy();
    }

    /** Whether this handheld has Android's floating picture-in-picture window (some leave it out). */
    boolean canPip() {
        return getPackageManager().hasSystemFeature(PackageManager.FEATURE_PICTURE_IN_PICTURE);
    }

    /** The game's page in Android's small floating window, over the game, showing only what is new (applyPip). */
    void pip() {
        if (!canPip() || isInPictureInPictureMode()) return;
        if (tab != GAME) showTab(GAME);
        try {
            if (!enterPictureInPictureMode(pipParams())) screens.toast("Android did not let the app float over the game.");
        } catch (IllegalStateException | IllegalArgumentException e) {
            Log.w(TAG, "picture-in-picture", e);
            screens.toast("Android did not let the app float over the game.");
        }
    }

    /** The floating window: 4:3, wide enough for a few lines of items and hints, with its three buttons. */
    private PictureInPictureParams pipParams() {
        return new PictureInPictureParams.Builder().setAspectRatio(new Rational(4, 3)).setActions(pipActions()).build();
    }

    private List<RemoteAction> pipActions() {
        List<RemoteAction> a = new ArrayList<>();
        a.add(pipAction(PIP_MESSAGES, R.drawable.ic_pip_messages, "Items and hints", 1));
        RemoteAction t = pipAction(PIP_TRACKER, R.drawable.ic_pip_tracker, "Tracker", 2);
        t.setEnabled(pipTracker);
        a.add(t);
        a.add(pipAction(PIP_OPEN, R.drawable.ic_pip_open, "Open the app", 3));
        return a;
    }

    private RemoteAction pipAction(String what, int icon, String title, int code) {
        Intent i = new Intent(this, PipAction.class).putExtra(PIP_DO, what);
        PendingIntent p = PendingIntent.getBroadcast(this, code, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        return new RemoteAction(Icon.createWithResource(this, icon), title, title, p);
    }

    /** Tells the page whether it is in the floating window, and what to show there (ap_panel.py's ddPip). */
    private void applyPip() {
        if (waiting) return;
        web.evaluateJavascript("window.ddPip?ddPip(" + pip + ",'" + pipView + "'):null", has -> {
            if (!gone()) setPipTracker(!"false".equals(has));
        });
    }

    private void setPipTracker(boolean has) {
        if (!pip || has == pipTracker) return;
        pipTracker = has;
        try {
            setPictureInPictureParams(pipParams());
        } catch (IllegalStateException | IllegalArgumentException e) {
            Log.w(TAG, "picture-in-picture", e);
        }
    }

    /** The page at its own zoom (one CSS pixel to one dp), as it was before the floating window. */
    @SuppressWarnings("deprecation")
    private void fixZoom() {
        float want = getResources().getDisplayMetrics().density, have = web.getScale();
        if (pip || have <= 0 || Math.abs(have - want) < 0.01f) return;
        Log.i(TAG, "zoom " + have + " -> " + want);
        web.zoomBy(want / have);
    }

    @Override
    public void onPictureInPictureModeChanged(boolean in, Configuration config) {
        super.onPictureInPictureModeChanged(in, config);
        pip = in;
        Log.i(TAG, "picture-in-picture " + in);
        updateBar();
        applyPip();
    }

    private void hideBars() {
        WindowInsetsController c = Build.VERSION.SDK_INT >= 30 ? getWindow().getInsetsController() : null;
        if (c != null) {
            c.hide(WindowInsets.Type.statusBars() | WindowInsets.Type.navigationBars());
            c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
        } else {
            web.setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
        }
    }
}
