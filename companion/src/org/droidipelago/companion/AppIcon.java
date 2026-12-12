package org.droidipelago.companion;

import android.content.ComponentName;
import android.content.Context;
import android.content.pm.PackageManager;

/**
 * The app's icon in the launcher, one of two. Android takes it from the app's launcher entry, so there is one entry
 * (an activity-alias in the manifest) per icon, of which one is enabled; Android remembers which, updates included.
 */
enum AppIcon {
    ISLANDS("Islands", "MainActivity", R.mipmap.icon_islands),
    SUNSET("Sunset", "SunsetIcon", R.mipmap.icon_sunset);

    final String label;
    final int image;
    private final String entry;

    AppIcon(String label, String entry, int image) {
        this.label = label; this.entry = "org.droidipelago.companion." + entry; this.image = image;
    }

    /** The package name is asked for, since a test build has another one than its classes. */
    private ComponentName component(Context c) {
        return new ComponentName(c.getPackageName(), entry);
    }

    static AppIcon current(Context c) {
        return c.getPackageManager().getComponentEnabledSetting(SUNSET.component(c))
            == PackageManager.COMPONENT_ENABLED_STATE_ENABLED ? SUNSET : ISLANDS;
    }

    /** The chosen entry goes on before the other goes off, so the app is never without one. */
    void use(Context c) {
        PackageManager pm = c.getPackageManager();
        pm.setComponentEnabledSetting(component(c), PackageManager.COMPONENT_ENABLED_STATE_ENABLED,
            PackageManager.DONT_KILL_APP);
        for (AppIcon other : values()) {
            if (other != this) pm.setComponentEnabledSetting(other.component(c),
                PackageManager.COMPONENT_ENABLED_STATE_DISABLED, PackageManager.DONT_KILL_APP);
        }
    }
}
