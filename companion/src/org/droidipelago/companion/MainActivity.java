package org.droidipelago.companion;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.view.View;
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

import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Droidipelago Companion: shows the page that the running Droidipelago game serves on this device
 * (ap_panel.py, http://127.0.0.1:38290/) full screen, meant for the bottom screen of a two-screen handheld.
 *
 * Once the player has gone back to the game on the other screen, the window stops taking focus, so touching
 * the page's buttons leaves the controller with the game. It takes focus again only to type in the page's
 * text box: the page tells the app (DroidipelagoCompanion.typing) when the box is touched and when the line
 * has been sent.
 *
 * The window is never unfocusable while it has focus: Android then still sends this screen's key presses to
 * the app, finds no window to take them and reports the app as not responding.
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
        + "text-align:center}div{max-width:30em;padding:16px}b{font-size:22px}</style></head><body><div>"
        + "<b>Waiting for a Droidipelago game</b><p>Start an Archipelago game with Droidipelago in DroidDeck."
        + " This screen shows its items, hints and chat as soon as the game is running.</p></div></body></html>";

    private WebView web;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private boolean waiting;
    private boolean typing;
    private boolean top = true;
    private volatile boolean focusable = true;
    private final Runnable retry = this::find;
    private final ExecutorService probe = Executors.newSingleThreadExecutor();

    /** Called from the page. Only switches the window between "can type" and "leaves the controller alone". */
    public class Bridge {
        /** Returns whether the window could already take the keyboard (if not, the page asks for another tap). */
        @JavascriptInterface
        public boolean typing(boolean on) {
            boolean could = focusable;
            handler.post(() -> setTyping(on));
            return could;
        }

        /** The page has stopped answering (the game ended, or a new one is on another port): look again. */
        @JavascriptInterface
        public void lost() {
            handler.post(MainActivity.this::find);
        }
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(0x10, 0x14, 0x18));
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setSupportMultipleWindows(false);
        web.addJavascriptInterface(new Bridge(), "DroidipelagoCompanion");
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
                if (isGamePage(Uri.parse(url))) waiting = false;
            }
        });
        setContentView(web);
        find();
    }

    /** Looks for the page on its ports (off the main thread), then shows it, or the waiting screen. */
    private void find() {
        handler.removeCallbacks(retry);
        probe.execute(() -> {
            String found = null;
            for (int port = FIRST_PORT; port <= LAST_PORT && found == null; port++) {
                if (answers(port)) found = "http://127.0.0.1:" + port + "/";
            }
            String url = found;
            handler.post(() -> {
                if (isFinishing()) return;
                if (url != null) {
                    Log.i(TAG, "page at " + url);
                    web.loadUrl(url);
                } else {
                    showWaiting();
                }
            });
        });
    }

    static boolean answers(int port) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL("http://127.0.0.1:" + port + "/api/hello").openConnection();
            c.setConnectTimeout(400);
            c.setReadTimeout(1500);
            if (c.getResponseCode() != 200) return false;
            try (InputStream in = c.getInputStream()) {
                byte[] b = new byte[512];
                int n = in.read(b);
                return n > 0 && new String(b, 0, n, StandardCharsets.UTF_8).contains(MARKER);
            }
        } catch (IOException e) {
            return false;
        } finally {
            if (c != null) c.disconnect();
        }
    }

    static boolean isGamePage(Uri uri) {
        String host = uri.getHost();
        return "http".equals(uri.getScheme()) && ("127.0.0.1".equals(host) || "localhost".equals(host));
    }

    /** No game is running (nothing answers on the port): say so, and try again every few seconds. */
    private void showWaiting() {
        waiting = true;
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
        if (!top && !typing) leaveFocus();
        // This screen became the focused one some other way (a system window or gesture here): be able to take
        // its key presses, or Android reports the app as not responding.
        if (top && !focusable) {
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
            focusable = true;
        }
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        Log.i(TAG, "window focus " + hasFocus + ", typing " + typing);
        if (!hasFocus && !typing && Build.VERSION.SDK_INT < 29) leaveFocus();   // older Android: one focus
    }

    /** The player is back in the game: touches here no longer take the controller from it. */
    private void leaveFocus() {
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
        focusable = false;
    }

    @Override
    protected void onResume() {
        super.onResume();
        hideBars();
        web.onResume();
        // The game may have started or ended while this was in the background.
        if (waiting) {
            find();
        }
    }

    @Override
    protected void onPause() {
        web.onPause();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        handler.removeCallbacksAndMessages(null);
        probe.shutdownNow();
        web.destroy();
        super.onDestroy();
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
