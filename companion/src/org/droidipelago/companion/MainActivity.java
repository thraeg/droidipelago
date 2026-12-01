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

/**
 * Droidipelago Companion: shows the page that the running Droidipelago game serves on this device
 * (ap_panel.py, http://127.0.0.1:38290/) full screen, meant for the bottom screen of a two-screen handheld.
 *
 * The window does not take the controller or keyboard from the game on the other screen, except while the
 * player is typing in the page's text box: the page tells the app (DroidipelagoCompanion.typing) when the
 * box is touched and when the line has been sent.
 */
public class MainActivity extends Activity {
    static final String PAGE = "http://127.0.0.1:38290/";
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
    private final Runnable retry = () -> web.loadUrl(PAGE);

    /** Called from the page. Only switches the window between "can type" and "leaves the controller alone". */
    public class Bridge {
        @JavascriptInterface
        public void typing(boolean on) {
            handler.post(() -> setTyping(on));
        }
    }

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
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
        web.loadUrl(PAGE);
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
        if (on) {
            // The window can now take the keyboard; Android gives it focus at the player's next touch (the page
            // asks for one), since an app cannot move focus between screens by itself.
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
            web.requestFocus();
        } else {
            InputMethodManager ime = getSystemService(InputMethodManager.class);
            if (ime != null) ime.hideSoftInputFromWindow(web.getWindowToken(), 0);
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        hideBars();
        web.onResume();
        // The game may have started or ended while this was in the background.
        if (waiting) {
            handler.removeCallbacks(retry);
            web.loadUrl(PAGE);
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
