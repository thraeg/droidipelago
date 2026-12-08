package org.droidipelago.companion;

import android.app.Activity;
import android.app.ActivityOptions;
import android.content.ActivityNotFoundException;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.os.Build;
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

    /**
     * The first build with RetroArch's network commands on Android: libretro's builds number their version code
     * with the build time (seconds since 1970), and upstream commit c9f7eb0 (25 March 2026) switched the commands
     * on. The release 1.22.2 is 1763607214 (20 November 2025).
     */
    static final long FIRST_WITH_COMMANDS = 1774396800L;

    enum Support { YES, NO, UNKNOWN }

    /** The launcher's request for this game, or null when there is none. */
    static Map<String, String> read(Folder f) {
        Map<String, String> m = readPlay(f, "retroarch-start.txt");
        return m != null && m.containsKey("ROM") && m.containsKey("CORE") ? m : null;
    }

    /** ra_wait.py's STATE= (waiting, answering, running), SINCE= and VERSION=, or null. */
    static Map<String, String> state(Folder f) {
        Map<String, String> m = readPlay(f, "retroarch-state.txt");
        return m != null && m.containsKey("STATE") ? m : null;
    }

    /** Whether the installed RetroArch can be reached by Droidipelago (has network commands). */
    static Support support(PackageManager pm, String pkg) {
        PackageInfo pi;
        try {
            pi = pm.getPackageInfo(pkg, 0);
        } catch (PackageManager.NameNotFoundException e) {
            return Support.NO;
        }
        int[] v = version(pi.versionName == null ? "" : pi.versionName);
        if (v != null && (v[0] > 1 || (v[0] == 1 && (v[1] > 22 || (v[1] == 22 && v[2] > 2))))) return Support.YES;
        @SuppressWarnings("deprecation")
        long code = Build.VERSION.SDK_INT >= 28 ? pi.getLongVersionCode() : pi.versionCode;
        if (code >= 1_500_000_000L && code < 4_000_000_000L) return code >= FIRST_WITH_COMMANDS ? Support.YES : Support.NO;
        if (v != null) return Support.NO;              // 1.22.2 or older, numbered some other way
        return Support.UNKNOWN;
    }

    /** "1.22.2_GIT" gives {1, 22, 2}; null when it is not a version. */
    static int[] version(String name) {
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("^(\\d+)\\.(\\d+)(?:\\.(\\d+))?").matcher(name);
        if (!m.find()) return null;
        return new int[] {Integer.parseInt(m.group(1)), Integer.parseInt(m.group(2)),
            m.group(3) == null ? 0 : Integer.parseInt(m.group(3))};
    }

    private static Map<String, String> readPlay(Folder f, String name) {
        Folder.Entry play = f.child(f.rootId, "play");
        if (play == null || !play.isDir()) return null;
        String text = f.readTextOrNull(play.id, name);
        if (text == null) return null;
        Map<String, String> m = new HashMap<>();
        for (String line : text.split("\n")) {
            int eq = line.indexOf('=');
            if (eq > 0) m.put(line.substring(0, eq).trim(), line.substring(eq + 1).trim());
        }
        return m;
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
