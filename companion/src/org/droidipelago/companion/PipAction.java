package org.droidipelago.companion;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/**
 * Where the floating window's buttons (MainActivity.pipActions: items and hints, tracker, open the app) arrive.
 * Declared in the manifest as not exported and reached by its class name, like InstallStatus, so on every Android
 * version only this app can send to it. Passes the button on to the app's screen, if it is still there.
 */
public final class PipAction extends BroadcastReceiver {
    @Override
    public void onReceive(Context ctx, Intent i) {
        MainActivity a = MainActivity.current();
        if (a != null) a.pipAction(i.getStringExtra(MainActivity.PIP_DO));
    }
}
