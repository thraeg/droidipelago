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
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * New versions, asked for by the player only (nothing is checked in the background): this app's own APK, and the
 * Droidipelago folder. Both come from the project's GitHub releases, which are pre-releases, so the release list
 * is read rather than GitHub's "latest". Nothing about the player, the game or the handheld is sent.
 *
 * The folder is brought up to date from Droidipelago.zip itself, read in pieces (RemoteZip): only the layer
 * archives the folder lacks are downloaded, so an update costs what changed, a download that stopped carries on
 * where it was, and the same code puts a whole new Droidipelago folder on a handheld that has none.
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
                    Map<String, String[]> want = Release.layers(Net.get(k.folderRel.assets.get(LAYERS), null, 1 << 16));
                    k.changed = Release.changed(Release.layers(have), want);
                    k.changedBytes = Release.size(want, k.changed);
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
                s.button(c, "Update the Droidipelago folder", v -> startJob(f, k.folderRel, false));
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
        s.note(c, "It is a large download (about " + Release.mb(270L << 20) + "): use Wi-Fi if you can. The folder needs that"
            + " much free space, and the first game you start needs about " + Release.mb(UNPACKED) + " more on internal storage.");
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
            } catch (IOException | RuntimeException e) {
                err = e.getMessage();
            }
            String m = err;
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
                s.note(c, "Download: up to " + Release.mb(nd) + (fr >= 0 ? ". Free there: " + Release.mb(fr) + "." : "."));
                if (fr >= 0 && fr < nd + (20L << 20)) {
                    s.text(c, "There is not enough free space there. Make room (or choose an SD card), then try again.", 15, Screens.BAD, false);
                    s.button(c, "Choose another place", v -> a.pickPlace());
                    return;
                }
                if (a.gameRunning()) {
                    s.text(c, "A game is running. Close it in DroidDeck first, then come back here.", 15, Screens.BAD, false);
                    s.button(c, "Try again", v -> placePicked(uri));
                    return;
                }
                s.button(c, "Download", v -> startJob(d, r, true));
                s.button(c, "Cancel", v -> a.showTab(MainActivity.SETTINGS));
            });
        }).start();
    }

    // ---------------------------------------------------------------- the download into the folder

    static final class Job implements Runnable {
        /** Told (on the main thread) when the download ends: the screen showing the app now, or null. */
        static volatile Runnable listener;
        final Context app;
        final Folder dest;
        final Rel rel;
        final boolean fresh;
        volatile boolean running = true, stop;
        volatile long done, total;
        volatile String now = "Reading the release's file list...", error;

        /** {@code dest} is opened again through the application, which outlives any one screen. */
        Job(Context ctx, Folder dest, Rel rel, boolean fresh) {
            this.app = ctx.getApplicationContext();
            this.dest = new Folder(app, dest.tree, dest.rootId);
            this.rel = rel; this.fresh = fresh;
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
            List<RemoteZip.Entry> plan = Release.plan(z.entries, path -> {
                Folder.Entry e = lookup(listing, dirs, path);
                return e == null || e.isDir() ? -1 : e.size;
            });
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
            String rt = dirs.get("runtime");
            if (rt != null) {
                for (Folder.Entry e : dest.list(rt)) if (e.name.endsWith(".part")) dest.delete(e);
            }
            now = null;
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

    private void startJob(Folder dest, Rel rel, boolean fresh) {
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
        if (fresh) Folder.setPending(a, dest);
        job = new Job(a, dest, rel, fresh);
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
                startJob(dest, r, true);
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
            s.heading(c, (j.fresh ? "Downloading Droidipelago " : "Updating to Droidipelago ") + j.rel.tag);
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
        if (j.error != null) {
            s.heading(c, j.error.equals("stopped") ? "Download stopped" : "The download did not finish");
            if (!j.error.equals("stopped")) s.text(c, j.error, 15, Screens.BAD, false);
            s.note(c, "What was downloaded is kept. Press the button to carry on" + (j.fresh ? "." : "; the folder still works as it was."));
            s.button(c, "Carry on", v -> startJob(j.dest, j.rel, j.fresh));
            s.button(c, "Back", v -> a.showTab(MainActivity.SETTINGS));
            a.setScreen(s.scroll(c));
            return;
        }
        if (job == j) job = null;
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
