package org.droidipelago.companion;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/**
 * Where Android's installer reports on an update of this app (Updates.installApk). Declared in the manifest as not
 * exported and reached by its class name, so on every Android version only this app (through the installer's
 * PendingIntent) can send to it.
 */
public final class InstallStatus extends BroadcastReceiver {
    @Override
    public void onReceive(Context ctx, Intent i) {
        Updates.onInstallStatus(ctx, i);
    }
}
