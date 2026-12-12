package org.droidipelago.companion;

import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageInstaller;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * New versions, asked for by the player only (nothing is checked in the background): this app's own APK, and the
 * Droidipelago folder. Both come from the project's GitHub releases, which are pre-releases, so the release list
 * is read rather than GitHub's "latest". Nothing about the player, the game or the handheld is sent.
 *
 * The folder is brought up to date from Droidipelago.zip itself, read in pieces (RemoteZip): only the layer
 * archives the folder lacks are downloaded, so an update costs what changed, a download that stopped carries on
 * where it was, and the same code puts a whole new Droidipelago folder on a handheld that has none. The emulators and
 * PC games are optional parts (Parts): an update brings the ones the folder has, a new folder the ones the player
 * chooses, and each can be fetched or removed on its own.
 */
final class Updates {
    static final String REPO = "thraeg/droidipelago";
    static final String RELEASES = "https://api.github.com/repos/" + REPO + "/releases?per_page=15";
    static final String RELEASES_PAGE = "https://github.com/" + REPO + "/releases";
    static final String APK = "DroidipelagoCompanion.apk", ZIP = "Droidipelago.zip", LAYERS = "layers.txt";
    static final String INSTALLED = "org.droidipelago.companion.INSTALLED";
    /** Space the runtime takes once unpacked, on internal storage, at the first start (Droidipelago.sh). */
    static final long UNPACKED = 600L << 20;
    /**
     * The public half of the project's release key (base64 of its DER form; tools/sign-release.sh --new-key prints
     * it), or empty. When set, the folder download takes only releases whose file list the key signed
     * (Signed), and only files with the checksum that list gives: a release changed by anyone without the key is
     * refused. Empty: as before, each file is checked against the zip it came from.
     */
    static final String RELEASE_KEY = "";

    static final class Rel {
        String tag = "";
        final Map<String, String> assets = new HashMap<>();
        final Map<String, Long> sizes = new HashMap<>();
    }

    private final MainActivity a;
    private final Screens s;
    /**
     * The folder download. It belongs to the app's process, not to this screen: Android re-creates the screen when
     * the player leaves and comes back, turns the handheld or changes its theme, and the download carries on through
     * that. The screen showing it now is the one told when it ends ({@link Job#listener}).
     */
    private static volatile Job job;

    Updates(MainActivity a, Screens s) {
        this.a = a; this.s = s;
        Job.listener = () -> {
            if (!a.isFinishing() && !a.isDestroyed()) showJob();
        };
    }

    /** The screen is going away: it is no longer the one told when the download ends. */
    void detach() {
        Job.listener = null;
    }

    // ---------------------------------------------------------------- the release list

    static List<Rel> releases() throws IOException {
        List<Rel> out = new ArrayList<>();
        try {
            JSONArray list = new JSONArray(Net.get(RELEASES, "application/vnd.github+json", 4 << 20));
            for (int i = 0; i < list.length(); i++) {
                JSONObject r = list.getJSONObject(i);
                if (r.optBoolean("draft")) continue;
                Rel rel = new Rel();
                rel.tag = r.optString("tag_name", "");
                JSONArray as = r.optJSONArray("assets");
                for (int k = 0; as != null && k < as.length(); k++) {
                    JSONObject x = as.getJSONObject(k);
                    rel.assets.put(x.optString("name"), x.optString("browser_download_url"));
                    rel.sizes.put(x.optString("name"), x.optLong("size"));
                }
                // only downloads from the project's own release pages
                for (String u : rel.assets.values()) {
                    if (!u.startsWith("https://github.com/" + REPO + "/releases/download/")) throw new IOException("unexpected download address");
                }
                out.add(rel);
            }
        } catch (org.json.JSONException e) {
            throw new IOException("GitHub's answer could not be read");
        }
        return out;
    }

    /** The newest release that has all these files (GitHub lists the newest first). */
    static Rel newest(List<Rel> rels, String... names) {
        for (Rel r : rels) {
            boolean all = true;
            for (String n : names) all &= r.assets.containsKey(n);
            if (all) return r;
        }
        return null;
    }

    // ---------------------------------------------------------------- the check screen

    static final class Check {
        String error;
        Rel folderRel, apkRel;
        List<String> changed = new ArrayList<>();
        Set<String> parts = new HashSet<>();   // the optional parts the update brings along
        long changedBytes;
        String folderNow;                  // runtime/release.txt, or null
        boolean noLayers;                  // a folder from before the layers (v0.2-test and earlier)
        int apkCode = -1;                  // the release's app version, -1 not known
        String apkName = "";
        boolean otherPackage;              // a test build: the release is another app
    }

    void show() {
        LinearLayout c = s.column();
        s.heading(c, "New versions");
        s.note(c, "This app: version " + versionName() + (isTestBuild() ? " (test build)" : "") + ".");
        Folder f = a.folder;
        s.note(c, f == null ? "No Droidipelago folder chosen yet." : "Droidipelago folder: " + f.describe() + ".");
        if (job != null && job.running) {
            showJob();
            return;
        }
        s.note(c, "Checking asks GitHub, where Droidipelago is published, for its list of releases. Nothing about you, your"
            + " games or this handheld is sent, and nothing is downloaded until you say so.");
        s.button(c, "Check for new versions", v -> check());
        a.setScreen(s.scroll(c));
    }

    private void check() {
        LinearLayout c = s.column();
        s.heading(c, "New versions");
        s.note(c, "Asking GitHub...");
        a.setScreen(s.scroll(c));
        Folder f = a.folder;
        new Thread(() -> {
            Check k = new Check();
            try {
                List<Rel> rels = releases();
                k.folderRel = newest(rels, ZIP, LAYERS);
                k.apkRel = newest(rels, APK);
                if (f != null && k.folderRel != null) {
                    String rt = f.dir("runtime");
                    String have = rt == null ? null : f.readText(rt, "layers.txt");
                    k.noLayers = have == null;
                    k.folderNow = rt == null ? null : f.readText(rt, "release.txt");
                    if (k.folderNow != null) k.folderNow = k.folderNow.trim();
                    String text = Net.get(k.folderRel.assets.get(LAYERS), null, 1 << 16);
                    Map<String, String[]> want = Release.layers(text);
                    k.changed = Release.changed(Release.layers(have), want);
                    k.changedBytes = Release.size(want, k.changed);
                    // and the emulators and PC games this folder has, where the release has another version of them
                    Map<String, Parts.Part> opt = Parts.optional(text);
                    Set<String> files = names(f, rt);
                    k.parts = partsToKeep(f, have, opt, files);
                    for (String n : k.parts) {
                        if (files.contains(opt.get(n).file)) continue;
                        k.changed.add(n);
                        k.changedBytes += opt.get(n).size;
                    }
                }
                if (k.apkRel != null) readApk(k);
            } catch (IOException | RuntimeException e) {
                k.error = e.getMessage();
            }
            a.runOnUiThread(() -> showCheck(k));
        }).start();
    }

    /** Downloads the release's APK (small) into the app's cache and reads its version. */
    private void readApk(Check k) throws IOException {
        File apk = new File(a.getCacheDir(), "update.apk");
        try (OutputStream out = new FileOutputStream(apk)) {
            Net.download(k.apkRel.assets.get(APK), out, 64L << 20);
        }
        PackageInfo p = a.getPackageManager().getPackageArchiveInfo(apk.getPath(), 0);
        if (p == null) throw new IOException("the app in the release could not be read");
        k.apkCode = p.versionCode;
        k.apkName = p.versionName == null ? "" : p.versionName;
        k.otherPackage = !"org.droidipelago.companion".equals(p.packageName) || isTestBuild();
    }

    private void showCheck(Check k) {
        if (a.isFinishing()) return;
        LinearLayout c = s.column();
        s.heading(c, "New versions");
        if (k.error != null) {
            s.text(c, "Could not ask GitHub: " + k.error + ". Is the handheld online?", 15, Screens.BAD, false);
            s.button(c, "Try again", v -> check());
            a.setScreen(s.scroll(c));
            return;
        }
        // ---- the app
        s.heading(c, "This app");
        if (k.apkRel == null || k.apkCode < 0) {
            s.note(c, "No release has the app yet.");
        } else if (k.otherPackage) {
            s.note(c, "This is a test build, which is updated by hand. The released app is version " + k.apkName
                + " (" + k.apkRel.tag + ").");
        } else if (k.apkCode > versionCode()) {
            s.text(c, "Version " + k.apkName + " is out (" + k.apkRel.tag + "); you have " + versionName() + ".", 16, Screens.TEXT, false);
            s.button(c, "Update the app", v -> installApk());
            s.note(c, "Android asks you to confirm. The first time, it also asks you to allow this app to install apps:"
                + " turn on \"Allow from this source\", come back, and press the button again.");
        } else {
            s.note(c, "You have the newest version (" + versionName() + ").");
        }
        // ---- the folder
        s.heading(c, "Droidipelago folder");
        Folder f = a.folder;
        if (k.folderRel == null) {
            s.note(c, "No release has a Droidipelago download yet.");
        } else if (f == null) {
            s.note(c, "The newest is " + k.folderRel.tag + ". Choose your Droidipelago folder under Settings, or download it"
                + " from the first screen.");
        } else if (k.changed.isEmpty()) {
            s.note(c, "You have the newest version (" + k.folderRel.tag + ").");
        } else {
            String now = k.folderNow != null ? k.folderNow : k.noLayers ? "an older version" : "a version from before " + k.folderRel.tag;
            s.text(c, "Droidipelago " + k.folderRel.tag + " is out; this folder has " + now + ".", 16, Screens.TEXT, false);
            s.note(c, "About " + Release.mb(k.changedBytes) + " to download (the parts that changed: " + String.join(", ", k.changed)
                + "). Your ROMs, patch files, settings and saves stay as they are.");
            if (a.gameRunning()) {
                s.text(c, "A game is running. Close it in DroidDeck first, then update.", 15, Screens.BAD, false);
            } else {
                s.button(c, "Update the Droidipelago folder", v -> startJob(new Job(a, f, k.folderRel, false, k.parts)));
            }
            s.note(c, "A Wi-Fi connection is best. If the download stops, press the button again: it carries on.");
        }
        s.button(c, "Open the releases page", v -> a.openOutside(Uri.parse(RELEASES_PAGE)));
        a.setScreen(s.scroll(c));
    }

    // ---------------------------------------------------------------- the app's own update

    private void installApk() {
        if (Build.VERSION.SDK_INT >= 26 && !a.getPackageManager().canRequestPackageInstalls()) {
            try {
                a.startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + a.getPackageName())));
            } catch (RuntimeException e) {
                s.toast("Allow this app to install apps in Android's settings first.");
            }
            return;
        }
        File apk = new File(a.getCacheDir(), "update.apk");
        try {
            PackageInstaller pi = a.getPackageManager().getPackageInstaller();
            PackageInstaller.SessionParams params = new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL);
            params.setAppPackageName(a.getPackageName());
            int id = pi.createSession(params);
            try (PackageInstaller.Session session = pi.openSession(id)) {
                try (InputStream in = new FileInputStream(apk); OutputStream out = session.openWrite("app.apk", 0, apk.length())) {
                    byte[] buf = new byte[65536];
                    int n;
                    while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
                    session.fsync(out);
                }
                // To InstallStatus by its class name: a receiver no other app can reach (not exported), on every
                // Android version.
                Intent done = new Intent(INSTALLED).setClass(a, InstallStatus.class);
                int flags = PendingIntent.FLAG_UPDATE_CURRENT | (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0);
                session.commit(PendingIntent.getBroadcast(a, id, done, flags).getIntentSender());
                installSession = id;
            }
        } catch (IOException | RuntimeException e) {
            s.toast("Could not start the update: " + e.getMessage());
        }
    }

    /** The install session this app started last, or -1: a report about any other is not acted on. */
    static volatile int installSession = -1;

    /**
     * Android's installer reports back (through InstallStatus): it needs the player's yes, or it is done. Only the
     * installer's own confirmation screen is ever opened from here.
     */
    static void onInstallStatus(Context ctx, Intent i) {
        int id = i.getIntExtra(PackageInstaller.EXTRA_SESSION_ID, -1);
        if (id < 0 || id != installSession) return;
        int status = i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            Intent confirm = i.getParcelableExtra(Intent.EXTRA_INTENT);
            if (confirm != null && isSystemActivity(ctx, confirm)) {
                ctx.startActivity(confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            }
            return;
        }
        installSession = -1;
        if (status != PackageInstaller.STATUS_SUCCESS) {
            String msg = i.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE);
            android.widget.Toast.makeText(ctx, status == PackageInstaller.STATUS_FAILURE_ABORTED ? "The update was cancelled."
                : status == PackageInstaller.STATUS_FAILURE_CONFLICT || status == PackageInstaller.STATUS_FAILURE_INCOMPATIBLE
                    ? "Android refused the update: the new version is signed differently. Install it from the releases page."
                    : "The update did not install" + (msg != null ? ": " + msg : "."), android.widget.Toast.LENGTH_LONG).show();
        }
    }

    /** Whether an intent opens a screen of a system app (Android's package installer), and nothing else. */
    static boolean isSystemActivity(Context ctx, Intent intent) {
        try {
            android.content.pm.ResolveInfo r = ctx.getPackageManager().resolveActivity(intent, 0);
            return r != null && r.activityInfo != null
                && (r.activityInfo.applicationInfo.flags & android.content.pm.ApplicationInfo.FLAG_SYSTEM) != 0;
        } catch (RuntimeException e) {
            return false;
        }
    }

    int versionCode() {
        try {
            return a.getPackageManager().getPackageInfo(a.getPackageName(), 0).versionCode;
        } catch (PackageManager.NameNotFoundException e) {
            return 0;
        }
    }

    String versionName() {
        try {
            String n = a.getPackageManager().getPackageInfo(a.getPackageName(), 0).versionName;
            return n == null ? "?" : n;
        } catch (PackageManager.NameNotFoundException e) {
            return "?";
        }
    }

    boolean isTestBuild() {
        return a.getPackageName().endsWith(".debug");
    }

    // ---------------------------------------------------------------- first start: no folder yet

    void showFirstRun() {
        LinearLayout c = s.column();
        s.heading(c, "Download Droidipelago");
        s.note(c, "The app can download Droidipelago from its releases page and set up the Droidipelago folder for you.");
        s.note(c, "It is a large download (about " + Release.mb(180L << 20) + ", or less without the emulators: you choose"
            + " after picking the folder). Use Wi-Fi if you can. The folder needs that much free space, and the first game"
            + " you start needs about " + Release.mb(UNPACKED) + " more on internal storage.");
        s.note(c, "Press the button, then in Android's folder picker open Internal storage (or your SD card), make a new folder"
            + " named Droidipelago with the folder button at the top, open it, and press \"Use this folder\", then \"Allow\".");
        s.button(c, "Choose where to put it", v -> a.pickPlace());
        s.button(c, "Back", v -> a.showTab(MainActivity.SETTINGS));
        a.setScreen(s.scroll(c));
    }

    /** The player picked where Droidipelago goes: that folder if it is empty or named Droidipelago, else a new one in it. */
    void placePicked(Uri uri) {
        LinearLayout c = s.column();
        s.heading(c, "Download Droidipelago");
        TextView st = s.note(c, "Looking at the folder and asking GitHub...");
        a.setScreen(s.scroll(c));
        new Thread(() -> {
            String err = null;
            Folder dest = null;
            Rel rel = null;
            long need = 0, free = -1;
            Map<String, Parts.Part> opt = new HashMap<>();
            Set<String> here = new HashSet<>();
            boolean already = false;
            try {
                Folder picked = Folder.take(a, uri, true);
                if (picked.looksRight()) {
                    already = true;
                    dest = picked;
                } else if (picked.name().equalsIgnoreCase("Droidipelago") || picked.list(picked.rootId).isEmpty()) {
                    dest = picked;
                } else {
                    Folder.Entry e = picked.child(picked.rootId, "Droidipelago");
                    if (e != null && !e.isDir()) throw new IOException("there is a file named Droidipelago in that folder");
                    String id = picked.mkdir(picked.rootId, "Droidipelago");
                    dest = new Folder(a, picked.tree, id);
                    if (dest.looksRight()) already = true;
                }
                rel = newest(releases(), ZIP);
                if (rel == null) throw new IOException("no release has Droidipelago.zip yet");
                Long z = rel.sizes.get(ZIP);
                need = z == null ? 0 : z;
                free = dest.freeBytes();
                if (rel.assets.containsKey(LAYERS)) opt = Parts.optional(Net.get(rel.assets.get(LAYERS), null, 1 << 16));
                if (already) {
                    String rt = dest.dir("runtime");
                    here = partsToKeep(dest, rt == null ? null : dest.readText(rt, "layers.txt"), opt, names(dest, rt));
                }
            } catch (IOException | RuntimeException e) {
                err = e.getMessage();
            }
            String m = err;
            Map<String, Parts.Part> parts = opt;
            Set<String> keep = here;
            Folder d = dest;
            Rel r = rel;
            long nd = need, fr = free;
            boolean al = already;
            a.runOnUiThread(() -> {
                if (m != null) {
                    st.setText("Could not set up the folder: " + m);
                    st.setTextColor(Screens.BAD);
                    s.button(c, "Choose another place", v -> a.pickPlace());
                    return;
                }
                c.removeAllViews();
                s.heading(c, "Download Droidipelago " + r.tag);
                s.note(c, "Into: " + d.describe());
                if (al) s.note(c, "There is a Droidipelago folder here already: only what it lacks is downloaded, and your"
                    + " ROMs, patch files and settings stay.");
                long least = nd - Parts.size(parts, parts.keySet());
                if (parts.isEmpty()) s.note(c, "Download: up to " + Release.mb(nd) + ".");
                if (fr >= 0) s.note(c, "Free there: " + Release.mb(fr) + ".");
                if (fr >= 0 && fr < least + (20L << 20)) {
                    s.text(c, "There is not enough free space there. Make room (or choose an SD card), then try again.", 15, Screens.BAD, false);
                    s.button(c, "Choose another place", v -> a.pickPlace());
                    return;
                }
                if (a.gameRunning()) {
                    s.text(c, "A game is running. Close it in DroidDeck first, then come back here.", 15, Screens.BAD, false);
                    s.button(c, "Try again", v -> placePicked(uri));
                    return;
                }
                if (parts.isEmpty()) {
                    s.button(c, "Download", v -> startJob(new Job(a, d, r, true, null)));
                } else {
                    choice(c, d, r, fr, nd, parts, keep, "Download", "With the emulators for console games. The usual choice.",
                        Parts.EMULATOR);
                    choice(c, d, r, fr, nd, parts, keep, "Download without the emulators", "The smallest. The emulator a game"
                        + " needs is downloaded the first time you start it.");
                    choice(c, d, r, fr, nd, parts, keep, "Download everything", "With Meritous, VVVVVV and what DOOM and"
                        + " Aquaria need too, for playing with no internet later on.", Parts.EMULATOR, Parts.GAME);
                    s.note(c, "Whatever you leave out can be added later: under Settings, or by itself when a game needs it.");
                }
                s.button(c, "Cancel", v -> a.showTab(MainActivity.SETTINGS));
            });
        }).start();
    }

    /** One way to download, with its size; greyed out when the place has no room for it. */
    private void choice(LinearLayout c, Folder d, Rel r, long free, long all, Map<String, Parts.Part> parts, Set<String> keep,
                        String label, String what, String... kinds) {
        Set<String> with = Parts.ofKinds(parts, kinds);
        with.addAll(keep);
        Set<String> without = new HashSet<>(parts.keySet());
        without.removeAll(with);
        long size = all - Parts.size(parts, without);
        boolean room = free < 0 || free >= size + (20L << 20);
        s.button(c, label + " (" + Release.mb(size) + ")", v -> startJob(new Job(a, d, r, true, with))).setEnabled(room);
        s.note(c, room ? what : what + " There is not enough free space there for it.");
    }

    // ---------------------------------------------------------------- the optional parts (emulators, PC games)

    /** The names of the files in a folder of the Droidipelago folder ({@code id} may be null). */
    private static Set<String> names(Folder f, String id) {
        Set<String> out = new HashSet<>();
        if (id != null) for (Folder.Entry e : f.list(id)) if (!e.isDir()) out.add(e.name);
        return out;
    }

    /** PC games a folder from before the parts may have a game file for (it has no parts.txt): GAME= name, part. */
    private static final String[][] OLD_PC_GAMES = {{"meritous", "meritous"}, {"doom", "apdoom"}, {"doom2", "apdoom"},
        {"heretic", "apdoom"}, {"vvvvvv", "v6ap"}, {"v6", "v6ap"}, {"aquaria", "aquaria"}};

    /**
     * The optional parts an update brings: those the folder has. A folder from before the parts (v0.6 and earlier) had
     * everything; it gets the emulators, and the PC games it has a game file for.
     */
    private static Set<String> partsToKeep(Folder f, String layers, Map<String, Parts.Part> opt, Set<String> files) {
        Set<String> out = new LinkedHashSet<>();
        if (Parts.before(layers)) {
            out.addAll(Parts.ofKinds(opt, Parts.EMULATOR));
            for (Game g : Game.scan(f)) {
                for (String[] p : OLD_PC_GAMES) {
                    if (!p[0].equals(g.pcGame)) continue;
                    out.add(p[1]);
                    out.add(Parts.SHARED);
                }
            }
        } else {
            out.addAll(Parts.inFolder(files));
        }
        out.retainAll(opt.keySet());
        return out;
    }

    /** What the folder has and lacks, read off the main thread. */
    static final class PartsHere {
        String tag = "";                                       // the release the folder is from ("" for a test build)
        Map<String, Parts.Part> all = new HashMap<>();
        Parts.Needs needs = new Parts.Needs(null);
        final Set<String> here = new LinkedHashSet<>();        // parts whose archive is there, in the right version

        long size(Collection<String> names) {
            return Parts.size(all, names);
        }

        List<String> missing(Collection<String> names) {
            List<String> out = new ArrayList<>();
            for (String n : names) if (all.containsKey(n) && !here.contains(n)) out.add(n);
            return out;
        }
    }

    static PartsHere partsHere(Folder f) throws IOException {
        PartsHere p = new PartsHere();
        String rt = f.dir("runtime");
        if (rt == null) return p;
        String tag = f.readText(rt, "release.txt");
        p.tag = tag == null ? "" : tag.trim().split("\\s")[0];
        p.all = Parts.optional(f.readText(rt, "layers.txt"));
        p.needs = new Parts.Needs(f.readText(rt, "parts.txt"));
        Map<String, Long> sizes = new HashMap<>();
        for (Folder.Entry e : f.list(rt)) sizes.put(e.name, e.size);
        for (Parts.Part x : p.all.values()) {
            Long n = sizes.get(x.file);
            if (n != null && n == x.size) p.here.add(x.name);
        }
        return p;
    }

    /** Settings: every emulator and PC game, with its size and a button to download or remove it. */
    void showParts() {
        if (busy()) {
            showJob();
            return;
        }
        LinearLayout w = s.column();
        s.heading(w, "Emulators and PC games");
        s.note(w, "Looking in the Droidipelago folder...");
        a.setScreen(s.scroll(w));
        Folder f = a.folder;
        new Thread(() -> {
            PartsHere p = null;
            String err = null;
            try {
                p = partsHere(f);
            } catch (IOException | RuntimeException e) {
                err = e.getMessage();
            }
            PartsHere x = p;
            String m = err;
            a.runOnUiThread(() -> {
                if (w.isAttachedToWindow()) buildParts(f, x, m);      // (else the player has gone elsewhere)
            });
        }).start();
    }

    private void buildParts(Folder f, PartsHere p, String err) {
        if (a.isFinishing()) return;
        LinearLayout c = s.column();
        s.heading(c, "Emulators and PC games");
        if (p == null) {
            s.text(c, "Could not read the Droidipelago folder: " + err + ".", 15, Screens.BAD, false);
        } else if (p.all.isEmpty()) {
            s.note(c, "The Droidipelago in this folder always has all of them. After an update to a newer version, they can"
                + " be downloaded and removed one by one here.");
        } else {
            s.note(c, "A game only needs its own. One that is missing is downloaded when you start a game that needs it, or"
                + " here. Removing one keeps your saves; the space is freed the next time you start Droidipelago.");
            for (Parts.Part x : p.all.values()) {
                if (x.name.equals(Parts.SHARED)) continue;
                String title = p.needs.title(x.name);
                boolean here = p.here.contains(x.name);
                s.text(c, title.substring(0, 1).toUpperCase(java.util.Locale.ROOT) + title.substring(1) + " (" + Release.mb(x.size) + ")"
                    + (here ? ": on this handheld" : ": not downloaded"), 17, Screens.TEXT, false).setPadding(0, s.dp(14), 0, 0);
                if (!p.needs.what(x.name).isEmpty()) s.note(c, "For " + p.needs.what(x.name) + ".");
                if (here) {
                    s.button(c, "Remove", v -> removePart(f, p, x.name));
                } else {
                    List<String> want = new ArrayList<>();
                    if (x.kind.equals(Parts.GAME)) want.add(Parts.SHARED);
                    want.add(x.name);
                    s.button(c, "Download", v -> fetchParts(f, p, want, this::showParts));
                }
            }
        }
        s.button(c, "Back", v -> a.showTab(MainActivity.SETTINGS));
        a.setScreen(s.scroll(c));
    }

    private void removePart(Folder f, PartsHere p, String name) {
        if (a.gameRunning()) {
            s.toast("A game is running. Close it in DroidDeck first.");
            return;
        }
        new android.app.AlertDialog.Builder(a)
            .setTitle("Remove " + p.needs.title(name) + "?")
            .setMessage("Your games and saves stay. It is downloaded again when a game needs it.")
            .setPositiveButton("Remove", (dlg, w) -> new Thread(() -> {
                String err = null;
                try {
                    String rt = f.dir("runtime");
                    for (String n : Parts.removeWith(name, p.all, p.here)) {
                        Folder.Entry e = rt == null ? null : f.child(rt, p.all.get(n).file);
                        if (e != null) f.delete(e);
                    }
                } catch (IOException | RuntimeException e) {
                    err = e.getMessage();
                }
                String m = err;
                a.runOnUiThread(() -> {
                    if (m != null) s.toast("Could not remove it: " + m);
                    if (!a.isFinishing()) showParts();
                });
            }).start())
            .setNegativeButton("Keep", null)
            .show();
    }

    /** The screen to go back to once a part has been downloaded. */
    private Runnable afterParts;

    /** Downloads parts for the version the folder has; {@code then} is the screen to go back to. */
    void fetchParts(Folder f, PartsHere p, Collection<String> names, Runnable then) {
        if (!p.tag.matches("[\\w.-]+")) {
            // (a dialog: Android cuts a toast to two lines)
            new android.app.AlertDialog.Builder(a)
                .setTitle("It cannot be downloaded here")
                .setMessage("This Droidipelago is a test build that is not on the releases page. Use the full Droidipelago.zip.")
                .setPositiveButton("OK", null)
                .show();
            return;
        }
        Rel r = new Rel();
        r.tag = p.tag;
        for (String n : new String[] {ZIP, Signed.FILES, Signed.FILES + Signed.SIG}) {
            r.assets.put(n, RELEASES_PAGE + "/download/" + p.tag + "/" + n);
        }
        Job j = new Job(a, f, r, false, null);
        j.only = new LinkedHashSet<>();
        for (String n : p.missing(names)) j.only.add(p.all.get(n).file);
        j.what = Parts.names(p.needs, p.missing(names));
        afterParts = then;
        startJob(j);
    }

    // ---------------------------------------------------------------- the download into the folder

    static final class Job implements Runnable {
        /** Told (on the main thread) when the download ends: the screen showing the app now, or null. */
        static volatile Runnable listener;
        final Context app;
        final Folder dest;
        final Rel rel;
        final boolean fresh;
        /** The optional parts to bring along, or null for all; the rest of them stay out. */
        final Set<String> parts;
        /** Not null: only these archives of runtime/, nothing else (a part for the version the folder has). */
        Set<String> only;
        String what = "";
        volatile boolean running = true, stop;
        /** The release has no such part: trying again cannot help. */
        volatile boolean absent;
        volatile long done, total;
        volatile String now = "Reading the release's file list...", error;

        /** {@code dest} is opened again through the application, which outlives any one screen. */
        Job(Context ctx, Folder dest, Rel rel, boolean fresh, Set<String> parts) {
            this.app = ctx.getApplicationContext();
            this.dest = new Folder(app, dest.tree, dest.rootId);
            this.rel = rel; this.fresh = fresh; this.parts = parts;
        }

        @Override
        public void run() {
            try {
                work();
                // A new folder becomes the app's folder as soon as it is whole, even if no screen is open to see it.
                if (fresh) {
                    Folder.adoptDownloaded(app, dest);
                    Folder.setPending(app, null);
                }
            } catch (java.net.UnknownHostException e) {
                error = "The handheld is not online. Turn on Wi-Fi first.";
            } catch (IOException | RuntimeException e) {
                error = e.getMessage() == null ? e.toString() : e.getMessage();
            } finally {
                running = false;
                new android.os.Handler(android.os.Looper.getMainLooper()).post(() -> {
                    Runnable l = listener;
                    if (l != null) l.run();
                });
            }
        }

        private void work() throws IOException {
            Signed.Manifest signed = signedFiles(rel);
            RemoteZip z = RemoteZip.read(new RemoteZip.Http(rel.assets.get(ZIP)));
            if (signed != null) {
                // every file of the zip must be in the signed list, with the size it gives
                for (RemoteZip.Entry e : z.entries) {
                    if (e.name.endsWith("/")) continue;
                    Long sz = signed.size.get(e.name);
                    if (sz == null || sz != e.size) throw new IOException(e.name + " is not in the release's signed file list");
                }
            }
            Map<String, String> dirs = new HashMap<>();
            Map<String, Map<String, Folder.Entry>> listing = new HashMap<>();
            dirs.put("", dest.rootId);
            List<RemoteZip.Entry> from = z.entries;
            if (only != null) {
                from = new ArrayList<>();
                for (RemoteZip.Entry e : z.entries) {
                    String r = Release.rel(e.name);
                    if (r.startsWith("runtime/") && only.contains(r.substring("runtime/".length()))) from.add(e);
                }
                if (from.size() != only.size()) {
                    absent = true;
                    throw new IOException(what + " is not in the release this Droidipelago is from (" + rel.tag + "). Update Droidipelago,"
                        + " then try again.");
                }
            }
            List<RemoteZip.Entry> plan = Release.plan(from, path -> {
                Folder.Entry e = lookup(listing, dirs, path);
                return e == null || e.isDir() ? -1 : e.size;
            }, only != null ? new HashSet<>() : without(z));
            total = Release.bytes(plan);
            long free = dest.freeBytes();
            if (free >= 0 && free < total + (20L << 20)) {
                throw new IOException("not enough free space: " + Release.mb(total) + " needed, " + Release.mb(free) + " free");
            }
            byte[] buf = new byte[1 << 16];
            for (RemoteZip.Entry e : plan) {
                if (stop) throw new IOException("stopped");
                String rel = Release.rel(e.name);
                int slash = rel.lastIndexOf('/');
                String dir = dirOf(dirs, slash < 0 ? "" : rel.substring(0, slash));
                String name = rel.substring(slash + 1);
                now = name;
                String id = Release.layerId(name);
                String want = signed == null ? null : signed.sha.get(e.name);
                MessageDigest sha = id != null || want != null ? sha256() : null;
                long before = done;
                // a big stored file that stopped half way carries on from its last byte: its .part is read back
                // for the checksums, then only the rest is fetched
                boolean big = Release.big(rel, e.size);
                Folder.Entry part = big && e.method == 0 ? dest.child(dir, name + ".part") : null;
                long have = part != null && part.size > 0 && part.size < e.size ? part.size : 0;
                java.util.zip.CRC32 crc = null;
                if (have > 0) {
                    now = name + " (carrying on)";
                    crc = new java.util.zip.CRC32();
                    long got = 0;
                    try (InputStream old = dest.open(part)) {
                        int r;
                        while (got < have && (r = old.read(buf, 0, (int) Math.min(buf.length, have - got))) > 0) {
                            crc.update(buf, 0, r);
                            if (sha != null) sha.update(buf, 0, r);
                            got += r;
                        }
                    }
                    if (got != have) { have = 0; crc = null; if (sha != null) sha.reset(); }
                    done += have;
                    before = done - have;
                    now = name;
                }
                try (InputStream raw = have > 0 ? z.open(e, have, crc) : z.open(e)) {
                    InputStream in = sha == null ? raw : new java.security.DigestInputStream(raw, sha);
                    InputStream counted = new java.io.FilterInputStream(in) {
                        @Override public int read(byte[] b, int off, int len) throws IOException {
                            if (stop) throw new IOException("stopped");
                            int r = super.read(b, off, len);
                            if (r > 0) done += r;
                            return r;
                        }
                    };
                    if (Release.big(rel, e.size) || want != null) {
                        // written under another name and renamed when whole and checked: a big file always, and
                        // every file of a signed release (one that does not match never takes the real name)
                        dest.write(dir, name + ".part", counted, buf, null, have > 0);
                        String got = sha == null ? null : RomMatch.hex(sha.digest());
                        if (id != null && !got.startsWith(id)) {
                            throw new IOException(name + ": the downloaded copy is damaged (checksum)");
                        }
                        if (want != null && !got.equals(want)) {
                            throw new IOException(name + ": the downloaded copy is damaged, or is not the file the release's"
                                + " signed list names (checksum)");
                        }
                        dest.replace(dir, name + ".part", name);
                    } else {
                        dest.write(dir, name, counted, buf, null);
                    }
                } catch (IOException ex) {
                    done = before;
                    // a damaged piece is not carried on next time: start that file again
                    if ((big || want != null) && ex.getMessage() != null && ex.getMessage().contains("damaged")) {
                        Folder.Entry bad = dest.child(dir, name + ".part");
                        if (bad != null) dest.delete(bad);
                    }
                    throw ex;
                }
                done = before + e.size;
            }
            // pieces of downloads that stopped and were not carried on (Droidipelago.sh removes only old .tar.gz files)
            // (the launcher's own downloads use the same names: kept when only a part was asked for)
            String rt = dirs.get("runtime");
            if (rt != null && only == null) {
                for (Folder.Entry e : dest.list(rt)) if (e.name.endsWith(".part")) dest.delete(e);
            }
            now = null;
        }

        /** The archives of the optional parts this download leaves out, by the release's own layers.txt. */
        private Set<String> without(RemoteZip z) throws IOException {
            Set<String> out = new HashSet<>();
            if (parts == null) return out;
            for (RemoteZip.Entry e : z.entries) {
                if (!Release.rel(e.name).equals("runtime/layers.txt")) continue;
                try (InputStream in = z.open(e)) {
                    String text = new String(RemoteZip.readAll(in, 1 << 16), java.nio.charset.StandardCharsets.UTF_8);
                    for (Parts.Part p : Parts.optional(text).values()) if (!parts.contains(p.name)) out.add(p.file);
                }
            }
            return out;
        }

        /** The folder's id for a path (made if missing), remembering ones already found. */
        private String dirOf(Map<String, String> dirs, String path) throws IOException {
            String id = dirs.get(path);
            if (id != null) return id;
            int slash = path.lastIndexOf('/');
            String parent = dirOf(dirs, slash < 0 ? "" : path.substring(0, slash));
            id = dest.mkdir(parent, path.substring(slash + 1));
            dirs.put(path, id);
            return id;
        }

        private Folder.Entry lookup(Map<String, Map<String, Folder.Entry>> listing, Map<String, String> dirs, String path) {
            int slash = path.lastIndexOf('/');
            String dirPath = slash < 0 ? "" : path.substring(0, slash);
            Map<String, Folder.Entry> m = listing.get(dirPath);
            if (m == null) {
                m = new HashMap<>();
                String id = dirs.get(dirPath);
                if (id == null) {
                    Folder.Entry d = dirPath.isEmpty() ? null : dest.find(dirPath);
                    if (d != null && d.isDir()) {
                        id = d.id;
                        dirs.put(dirPath, id);
                    }
                }
                if (id != null) for (Folder.Entry e : dest.list(id)) m.put(e.name, e);
                listing.put(dirPath, m);
            }
            return m.get(path.substring(slash + 1));
        }
    }

    /**
     * With RELEASE_KEY set: the release's file list, after checking that the key signed it and that it is this
     * release's; a release without one is refused. Without a key: null (nothing to check against).
     */
    static Signed.Manifest signedFiles(Rel rel) throws IOException {
        if (RELEASE_KEY.isEmpty()) return null;
        String list = rel.assets.get(Signed.FILES), sig = rel.assets.get(Signed.FILES + Signed.SIG);
        if (list == null || sig == null) {
            throw new IOException("release " + rel.tag + " is not signed yet. Try again later, or download it from the releases page");
        }
        java.io.ByteArrayOutputStream a = new java.io.ByteArrayOutputStream(), b = new java.io.ByteArrayOutputStream();
        Net.download(list, a, 4L << 20);
        Net.download(sig, b, 4096);
        if (!Signed.verify(a.toByteArray(), b.toByteArray(), RELEASE_KEY)) {
            throw new IOException("release " + rel.tag + " is not signed with Droidipelago's release key, so it was not used");
        }
        Signed.Manifest m = Signed.parse(a.toByteArray());
        if (!m.tag.equals(rel.tag)) throw new IOException("release " + rel.tag + " carries the signed file list of " + m.tag);
        return m;
    }

    private static MessageDigest sha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private void startJob(Job next) {
        Job j = job;
        if (j != null && j.running) {
            showJob();
            return;
        }
        if (a.gameRunning()) {
            s.toast("A game is running. Close it in DroidDeck first.");
            return;
        }
        // Remembered until the new folder is whole: if Android ends the app meanwhile, the next start offers to
        // carry on into it (Screens.showSetup) instead of asking for a folder again.
        if (next.fresh) {
            Folder.setPending(a, next.dest);
            a.getSharedPreferences("download", Context.MODE_PRIVATE).edit()
                .putString("parts", next.parts == null ? null : String.join(" ", next.parts)).apply();
        }
        job = next;
        new Thread(job, "droidipelago-download").start();
        showJob();
    }

    /** A first download that stopped (the app was closed): carries on into the same folder, from the newest release. */
    void resume(Folder dest) {
        LinearLayout c = s.column();
        s.heading(c, "Download Droidipelago");
        TextView st = s.note(c, "Asking GitHub...");
        a.setScreen(s.scroll(c));
        new Thread(() -> {
            String err = null;
            Rel rel = null;
            try {
                rel = newest(releases(), ZIP);
                if (rel == null) throw new IOException("no release has Droidipelago.zip yet");
            } catch (IOException | RuntimeException e) {
                err = e.getMessage();
            }
            String m = err;
            Rel r = rel;
            a.runOnUiThread(() -> {
                if (a.isFinishing()) return;
                if (m != null) {
                    st.setText("Could not ask GitHub: " + m + ". Is the handheld online?");
                    st.setTextColor(Screens.BAD);
                    s.button(c, "Try again", v -> resume(dest));
                    s.button(c, "Back", v -> s.showSetup(null));
                    return;
                }
                String with = a.getSharedPreferences("download", Context.MODE_PRIVATE).getString("parts", null);
                startJob(new Job(a, dest, r, true, with == null ? null : new HashSet<>(java.util.Arrays.asList(with.split(" ")))));
            });
        }).start();
    }

    static boolean busy() {
        Job j = job;
        return j != null && j.running;
    }

    /** The download's progress, updated twice a second while it is shown. */
    void showJob() {
        Job j = job;
        if (j == null || a.isFinishing()) return;
        LinearLayout c = s.column();
        if (j.running) {
            a.getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            s.heading(c, j.only != null ? "Downloading " + j.what
                : (j.fresh ? "Downloading Droidipelago " : "Updating to Droidipelago ") + j.rel.tag);
            ProgressBar bar = new ProgressBar(a, null, android.R.attr.progressBarStyleHorizontal);
            bar.setMax(1000);
            c.addView(bar, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, s.dp(24)));
            TextView t = s.note(c, "");
            s.note(c, "It carries on if you switch to another app. If Android closes this app, open it again: it offers to"
                + " carry on where it stopped.");
            s.button(c, "Stop", v -> j.stop = true);
            Runnable tick = new Runnable() {
                @Override public void run() {
                    if (job != j || !j.running || !c.isAttachedToWindow()) return;
                    bar.setProgress(j.total > 0 ? (int) (1000 * j.done / j.total) : 0);
                    t.setText((j.total > 0 ? Release.mb(j.done) + " of " + Release.mb(j.total) : "")
                        + (j.now != null ? "\n" + j.now : ""));
                    c.postDelayed(this, 500);
                }
            };
            a.setScreen(s.scroll(c));
            c.post(tick);
            return;
        }
        a.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (j.error != null && j.absent) {
            if (job == j) job = null;
            s.heading(c, "It cannot be downloaded here");
            s.text(c, j.error, 15, Screens.BAD, false);
            s.button(c, "Back", v -> a.showTab(MainActivity.SETTINGS));
            a.setScreen(s.scroll(c));
            return;
        }
        if (j.error != null) {
            s.heading(c, j.error.equals("stopped") ? "Download stopped" : "The download did not finish");
            if (!j.error.equals("stopped")) s.text(c, j.error, 15, Screens.BAD, false);
            s.note(c, "What was downloaded is kept. Press the button to carry on" + (j.fresh ? "." : "; the folder still works as it was."));
            s.button(c, "Carry on", v -> {
                Job n = new Job(a, j.dest, j.rel, j.fresh, j.parts);
                n.only = j.only;
                n.what = j.what;
                startJob(n);
            });
            s.button(c, "Back", v -> a.showTab(MainActivity.SETTINGS));
            a.setScreen(s.scroll(c));
            return;
        }
        if (job == j) job = null;
        if (j.only != null) {
            Runnable then = afterParts;
            afterParts = null;
            s.toast(j.what + ": downloaded");
            if (then != null) then.run();
            else showParts();
            return;
        }
        if (j.fresh) {
            a.folder = Folder.adoptDownloaded(a, j.dest);
            a.updateBar();
            s.heading(c, "Droidipelago is ready");
            s.note(c, "It is in " + a.folder.describe() + ". Two more steps:");
            s.text(c, "1. Add it to DroidDeck: on DroidDeck's Desktop tab press \"+\", keep \"Script\" selected, press"
                + " \"Choose file\", open this Droidipelago folder, pick Droidipelago.sh and press \"Add\".", 16, Screens.TEXT, false);
            s.text(c, "2. Add your game: press ⊕ at the top and choose the patch file from your room page. The app"
                + " then goes through the rest with you: the room, the ROM and the tracker.", 16, Screens.TEXT, false);
            s.note(c, "The first start unpacks the emulators and takes a minute or two on a black screen.");
            s.button(c, "⊕  Add a game", v -> a.showTab(MainActivity.ADD));
        } else {
            s.heading(c, "Droidipelago is now " + j.rel.tag);
            s.note(c, "The next time you start it, it unpacks the new parts first (a minute or two on a black screen), and"
                + " removes the old ones.");
            s.button(c, "Done", v -> a.showTab(MainActivity.SETTINGS));
        }
        a.setScreen(s.scroll(c));
    }
}
