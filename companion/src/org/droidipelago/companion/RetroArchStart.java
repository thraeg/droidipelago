package org.droidipelago.companion;

import android.app.Activity;
import android.app.ActivityOptions;
import android.content.ActivityNotFoundException;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.os.Environment;
import android.provider.Settings;
import android.view.Display;

import java.util.HashMap;
import java.util.Map;

/**
 * Starts a game in the RetroArch app installed on the handheld (the RETROARCH=android route,
 * docs/RETROARCH-ANDROID.md). The launcher, running in DroidDeck, cannot start another Android app; it writes
 * Droidipelago/play/retroarch-start.txt (GAME=, ROM=, CORE=, CORE_NAME=) and this sends RetroArch the same
 * intent its own menu sends (MainMenuActivity.startRetroActivity in RetroArch's source), with the game and core.
 */
final class RetroArchStart {
    /** The 64-bit build from retroarch.com, the Play Store build, the 32-bit build. */
    static final String[] PACKAGES = {"com.retroarch.aarch64", "com.retroarch", "com.retroarch.ra32"};
    static final String ACTIVITY = "com.retroarch.browser.retroactivity.RetroActivityFuture";

    private RetroArchStart() {}

    /** The launcher's request for this game, or null when there is none. */
    static Map<String, String> read(Folder f) {
        Folder.Entry play = f.child(f.rootId, "play");
        if (play == null || !play.isDir()) return null;
        String text = f.readText(play.id, "retroarch-start.txt");
        if (text == null) return null;
        Map<String, String> m = new HashMap<>();
        for (String line : text.split("\n")) {
            int eq = line.indexOf('=');
            if (eq > 0) m.put(line.substring(0, eq).trim(), line.substring(eq + 1).trim());
        }
        return m.containsKey("ROM") && m.containsKey("CORE") ? m : null;
    }

    /** The installed RetroArch package, or null. */
    static String installed(PackageManager pm) {
        for (String p : PACKAGES) {
            try {
                pm.getApplicationInfo(p, 0);
                return p;
            } catch (PackageManager.NameNotFoundException e) {
                // next
            }
        }
        return null;
    }

    /** Starts the game; returns null, or what went wrong in words for the player. */
    static String start(Activity a, Map<String, String> req) {
        PackageManager pm = a.getPackageManager();
        String pkg = installed(pm);
        if (pkg == null) return "RetroArch is not installed on this handheld.";
        ApplicationInfo ai;
        try {
            ai = pm.getApplicationInfo(pkg, 0);
        } catch (PackageManager.NameNotFoundException e) {
            return "RetroArch is not installed on this handheld.";
        }
        String external = Environment.getExternalStorageDirectory().getAbsolutePath() + "/Android/data/" + pkg + "/files";
        Intent i = new Intent(Intent.ACTION_MAIN);
        i.setComponent(new ComponentName(pkg, ACTIVITY));
        i.putExtra("ROM", req.get("ROM"));
        i.putExtra("LIBRETRO", ai.dataDir + "/cores/" + req.get("CORE"));
        // RetroArch's own default: the config in its external files folder (UserPreferences.getDefaultConfigPath).
        i.putExtra("CONFIGFILE", external + "/retroarch.cfg");
        i.putExtra("IME", Settings.Secure.getString(a.getContentResolver(), Settings.Secure.DEFAULT_INPUT_METHOD));
        i.putExtra("DATADIR", ai.dataDir);
        i.putExtra("APK", ai.sourceDir);
        i.putExtra("SDCARD", "com.retroarch".equals(pkg) ? external : Environment.getExternalStorageDirectory().getAbsolutePath());
        i.putExtra("EXTERNAL", external);
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        // On a handheld with a second screen the companion is usually there; the game belongs on the main one.
        ActivityOptions o = ActivityOptions.makeBasic();
        o.setLaunchDisplayId(Display.DEFAULT_DISPLAY);
        try {
            a.startActivity(i, o.toBundle());
            return null;
        } catch (ActivityNotFoundException | SecurityException e) {
            return "RetroArch did not start: " + e.getMessage();
        }
    }
}
