package org.droidipelago.companion;

import java.util.Locale;

/**
 * Folders on the handheld, as the launcher names them and as the app holds them. The launcher, in DroidDeck, sees a
 * Droidipelago folder by its path (/root/Storage/Droidipelago, /storage/B036-384B/Droidipelago); the app holds its
 * folder by Android's document id for it ("primary:Droidipelago", "B036-384B:Droidipelago"). With two Droidipelago
 * folders on a handheld, a setting saved in the app's folder does not reach a game started from the other one: the
 * app compares the two to say so. No Android classes, so that the unit tests run on a PC.
 */
final class Places {
    private Places() {}

    /** Paths that are the top of internal storage, in DroidDeck and in Android. */
    private static final String[] INTERNAL = {"/root/Storage", "/sdcard", "/storage/emulated/0", "/storage/self/primary", "/mnt/sdcard"};

    /** The document id ("primary:Droidipelago") of the folder at {@code path}, or null when the path is not one on the handheld's storage. */
    static String docId(String path) {
        if (path == null) return null;
        String p = path.trim();
        while (p.length() > 1 && p.endsWith("/")) p = p.substring(0, p.length() - 1);
        if (p.isEmpty()) return null;
        for (String top : INTERNAL) {
            if (p.equals(top)) return "primary:";
            if (p.startsWith(top + "/")) return "primary:" + p.substring(top.length() + 1);
        }
        if (!p.startsWith("/storage/")) return null;
        String rest = p.substring("/storage/".length());
        int slash = rest.indexOf('/');
        String volume = slash < 0 ? rest : rest.substring(0, slash);
        if (volume.isEmpty() || volume.equals("emulated") || volume.equals("self")) return null;
        return volume + ":" + (slash < 0 ? "" : rest.substring(slash + 1));
    }

    /**
     * Whether the launcher's folder {@code path} is the app's folder {@code rootId}: TRUE, FALSE, or null when it cannot
     * tell (a path from elsewhere, or no path). Letter case does not count: Android's shared storage ignores it.
     */
    static Boolean same(String rootId, String path) {
        String id = docId(path);
        if (id == null || rootId == null || !rootId.contains(":")) return null;
        return norm(id).equals(norm(rootId));
    }

    private static String norm(String id) {
        String s = id.toLowerCase(Locale.ROOT);
        while (s.endsWith("/")) s = s.substring(0, s.length() - 1);
        return s;
    }

    /** A folder's document id for people: "Internal storage / Droidipelago", "SD card / Dpgtest". */
    static String describe(String id) {
        int colon = id.indexOf(':');
        String volume = colon < 0 ? id : id.substring(0, colon);
        String path = colon < 0 ? "" : id.substring(colon + 1);
        String where = "primary".equals(volume) ? "Internal storage" : "SD card";
        return path.isEmpty() ? where : where + " / " + path.replace("/", " / ");
    }
}
