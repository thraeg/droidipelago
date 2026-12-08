package org.droidipelago.companion;

import android.content.ActivityNotFoundException;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.util.Log;
import android.widget.Toast;

/**
 * Opening other apps on the handheld: DroidDeck's pages and tiles today, emulator apps (ARMSX2, Dolphin and so on)
 * next. Every way in is an {@link App} (who to ask, and what to call it when it is missing) plus an Intent built
 * by one of the methods below, and {@link #open} starts it. Nothing here changes another app's settings: Android
 * gives an ordinary app no way to, and the player always makes the change themselves.
 *
 * What DroidDeck accepts from outside, read from its source (docs/DROIDDECK-LINKS.md has the details):
 * - an extra {@code droiddeck.nav} on its front end: a tab key ("steam", "desktop", "games", "setup", ...),
 *   {@code settings:<section>}, or {@code user:script:<id>} for a Desktop-tab script's own page;
 * - {@code droiddeck://settings/<section>} links (overview, performance, controller, glasses, launcher, developer);
 * - {@code com.droiddeck.launcher.LAUNCH_GAME} for library games only (not a Desktop-tab script such as ours).
 */
final class AppLinks {
    private AppLinks() {}

    /** An app on the handheld that the Companion can open. */
    static final class App {
        final String pkg, name;
        App(String pkg, String name) { this.pkg = pkg; this.name = name; }
    }

    static final App DROIDDECK = new App("com.droiddeck.launcher", "DroidDeck");
    /** DroidDeck's front end: the activity that reads {@code droiddeck.nav} and its links, also when already open. */
    static final String DROIDDECK_FRONT = "com.droiddeck.launcher.FrontEndActivity";
    static final String NAV = "droiddeck.nav";

    /** DroidDeck at one of its tabs or pages (see the class comment for the values it understands). */
    static Intent droidDeckPage(String nav) {
        return new Intent(Intent.ACTION_MAIN)
            .setComponent(new ComponentName(DROIDDECK.pkg, DROIDDECK_FRONT))
            .putExtra(NAV, nav)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
    }

    /** DroidDeck's Settings at one section: overview, performance, controller, glasses, launcher or developer. */
    static Intent droidDeckSettings(String section) {
        return view(DROIDDECK, Uri.parse("droiddeck://settings/" + section), null);
    }

    /**
     * A Desktop-tab script's own page in DroidDeck (with its Open button). The id is the folder DroidDeck made for
     * the tile under /opt/droiddeck-apps, from the name given when it was added ("Droidipelago" -> "droidipelago").
     * An id DroidDeck does not have shows its "app is gone" note, so use this only with an id that is known.
     */
    static Intent droidDeckTile(String scriptId) {
        return droidDeckPage("user:script:" + scriptId);
    }

    /** An app's own start screen, as its icon would open it. */
    static Intent launch(App app) {
        return new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER).setPackage(app.pkg)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
    }

    /** A link or a file handed to one app (a disc image to an emulator, say); type may be null. */
    static Intent view(App app, Uri uri, String type) {
        Intent i = new Intent(Intent.ACTION_VIEW).setPackage(app.pkg).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        if (type == null) i.setData(uri); else i.setDataAndType(uri, type);
        if ("content".equals(uri.getScheme())) i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        return i;
    }

    /** Starts it; when the app is missing or refuses, says so in a toast and returns false. */
    static boolean open(Context c, App app, Intent i) {
        try {
            c.startActivity(i);
            return true;
        } catch (ActivityNotFoundException e) {
            Toast.makeText(c, app.name + " is not installed, or this version of it cannot be opened this way.",
                Toast.LENGTH_LONG).show();
        } catch (RuntimeException e) {          // SecurityException: the activity needs a permission we lack
            Log.w(MainActivity.TAG, "could not open " + app.pkg, e);
            Toast.makeText(c, app.name + " did not let this app open it.", Toast.LENGTH_LONG).show();
        }
        return false;
    }
}
