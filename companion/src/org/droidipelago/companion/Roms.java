package org.droidipelago.companion;

import android.content.Context;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashSet;
import java.util.Locale;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * Adding a patch file, and finding the ROM it needs. A patch file names the md5 checksum of its base ROM
 * (archipelago.json, "base_checksum"); the ROMs in Droidipelago/roms, and in a ROM folder of the player's own
 * that they chose once, are compared with it the way the launcher does (rom_match.py: headers, zip files).
 * A match in the player's ROM folder is copied into Droidipelago/roms. Everything stays on the handheld: the
 * app never sends a ROM, a checksum or a file name anywhere.
 */
final class Roms {
    /** As patch_any.py: bigger files are not ROMs it would use. */
    static final long MAX = 160L << 20;
    private static final Set<String> NOT_ROMS = new LinkedHashSet<>(java.util.Arrays.asList(
        "txt", "md", "pdf", "png", "jpg", "jpeg", "gif", "bmp", "webp", "xml", "json", "ini", "cfg", "conf", "db",
        "dat", "nfo", "srm", "sav", "state", "auto", "mp3", "mp4", "ogg", "wav", "cue", "m3u", "sh", "lua", "py",
        "apsave", "apworld", "archipelago", "apk", "tar", "gz", "7z", "rar"));

    private final MainActivity a;
    private final Screens s;
    private final SharedPreferences cache;

    Roms(MainActivity a, Screens s) {
        this.a = a; this.s = s;
        cache = a.getSharedPreferences("md5", Context.MODE_PRIVATE);
    }

    // ---------------------------------------------------------------- checksums

    /** A file's md5 forms (and, for a zip, every member's), cached by the file's id, size and time. */
    Set<String> digests(Folder f, Folder.Entry e) {
        String key = e.id + "|" + e.size + "|" + e.modified;
        String hit = cache.getString(key, null);
        Set<String> out = new LinkedHashSet<>();
        if (hit != null) {
            for (String d : hit.split(",")) if (!d.isEmpty()) out.add(d);
            return out;
        }
        try (InputStream in = f.open(e)) {
            if (e.name.toLowerCase(Locale.ROOT).endsWith(".zip")) {
                ZipInputStream z = new ZipInputStream(in);
                ZipEntry m;
                while ((m = z.getNextEntry()) != null) {
                    if (!m.isDirectory() && (m.getSize() < 0 || m.getSize() <= MAX)) out.addAll(RomMatch.digests(z));
                }
            } else {
                out.addAll(RomMatch.digests(in));
            }
        } catch (IOException | RuntimeException ex) {
            return out;                          // unreadable: not the ROM (and not cached, so it is tried again)
        }
        cache.edit().putString(key, String.join(",", out)).apply();
        return out;
    }

    static boolean maybeRom(Folder.Entry e) {
        if (e.isDir() || e.size <= 0 || e.size > MAX || e.name.startsWith(".")) return false;
        String n = e.name.toLowerCase(Locale.ROOT);
        int dot = n.lastIndexOf('.');
        String ext = dot < 0 ? "" : n.substring(dot + 1);
        return !NOT_ROMS.contains(ext) && !ext.startsWith("ap") && !ext.startsWith("state");
    }

    /** The first file in {@code dirId} (and its sub-folders, {@code depth} deep) that matches. */
    Folder.Entry find(Folder f, String dirId, Set<String> accepted, int depth, TextView progress) {
        for (Folder.Entry e : f.list(dirId)) {
            if (e.isDir()) {
                if (depth > 0) {
                    Folder.Entry hit = find(f, e.id, accepted, depth - 1, progress);
                    if (hit != null) return hit;
                }
                continue;
            }
            if (!maybeRom(e)) continue;
            if (progress != null) a.runOnUiThread(() -> progress.setText("Looking at " + e.name + "..."));
            if (RomMatch.matches(digests(f, e), accepted)) return e;
        }
        return null;
    }

    /** What a game needs and whether Droidipelago/roms has it. */
    static final class Status {
        Set<String> accepted = new LinkedHashSet<>();
        String inRoms;                     // the matching file in Droidipelago/roms
        Folder.Entry inMine;               // ... else the match in the player's own ROM folder
        boolean looked;                    // the player's ROM folder was looked through
    }

    Status status(Folder f, Game g, boolean lookInMine, TextView progress) {
        Status st = new Status();
        st.accepted = g.baseMd5;
        if (st.accepted.isEmpty()) return st;
        String roms = f.dir("roms");
        Folder.Entry hit = roms == null ? null : find(f, roms, st.accepted, 1, progress);
        // the launcher also takes a ROM put straight into the Droidipelago folder
        if (hit == null) hit = find(f, f.rootId, st.accepted, 0, progress);
        if (hit != null) {
            st.inRoms = hit.name;
            return st;
        }
        Folder mine = Folder.load(a, Folder.ROMS);
        if (lookInMine && mine != null) {
            st.looked = true;
            st.inMine = find(mine, mine.rootId, st.accepted, 3, progress);
        }
        return st;
    }

    /** Copies the player's ROM into Droidipelago/roms, under a name not taken yet. */
    String copyIn(Folder f, Folder.Entry rom) throws IOException {
        Folder mine = Folder.load(a, Folder.ROMS);
        if (mine == null) throw new IOException("the ROM folder can no longer be read; choose it again");
        String dir = f.mkdir(f.rootId, "roms");
        String name = rom.name;
        int dot = name.lastIndexOf('.');
        for (int i = 2; f.child(dir, name) != null; i++) {
            name = dot < 0 ? rom.name + " (" + i + ")" : rom.name.substring(0, dot) + " (" + i + ")" + rom.name.substring(dot);
        }
        try (InputStream in = mine.open(rom)) {
            f.write(dir, name, in, new byte[1 << 16], null);
        }
        return name;
    }

    // ---------------------------------------------------------------- the ROM part of a screen

    /** Fills {@code box} with whether the game's ROM is there, and a way to fetch it from the player's ROM folder. */
    void showStatus(LinearLayout box, Game g, boolean lookInMine) {
        box.removeAllViews();
        if (g == null || g.gameFile) return;
        s.heading(box, "ROM for " + g.title());
        if (g.baseMd5.isEmpty()) {
            s.note(box, "This patch file does not say which ROM it needs; Droidipelago finds it in Droidipelago/roms when the"
                + " game starts.");
            return;
        }
        TextView t = s.note(box, "Checking Droidipelago/roms...");
        Folder f = a.folder;
        new Thread(() -> {
            Status st = status(f, g, lookInMine, t);
            a.runOnUiThread(() -> {
                if (!box.isAttachedToWindow()) return;
                box.removeAllViews();
                s.heading(box, "ROM for " + g.title());
                Folder mine = Folder.load(a, Folder.ROMS);
                if (st.inRoms != null) {
                    s.text(box, "Ready: " + st.inRoms + " is the right ROM.", 16, Screens.TEXT, false);
                    return;
                }
                if (st.inMine != null) {
                    s.text(box, "Found it in your ROM folder: " + st.inMine.name + ".", 16, Screens.TEXT, false);
                    s.button(box, "Copy it into Droidipelago/roms", v -> copy(box, g, st.inMine));
                    return;
                }
                s.text(box, "Droidipelago/roms does not have it yet.", 16, Screens.BAD, false);
                if (st.looked) s.note(box, "Your ROM folder (" + mine.describe() + ") does not have it either. It has to be the"
                    + " exact version named in the game's setup guide on archipelago.gg.");
                if (mine != null && !st.looked) {
                    s.button(box, "Look in my ROM folder", v -> showStatus(box, g, true));
                    s.note(box, mine.describe());
                }
                s.button(box, mine == null ? "Choose my ROM folder" : "Choose another ROM folder", v -> a.pickRoms());
                s.note(box, "If your ROMs are somewhere else on this handheld (for an emulator, say), choose that folder once."
                    + " The app finds the ROM a patch file needs by its checksum, whatever it is called, and copies it into"
                    + " Droidipelago/roms. It only reads that folder, and nothing leaves the handheld.");
            });
        }).start();
    }

    private void copy(LinearLayout box, Game g, Folder.Entry rom) {
        box.removeAllViews();
        s.heading(box, "ROM for " + g.title());
        TextView t = s.note(box, "Copying " + rom.name + "...");
        Folder f = a.folder;
        new Thread(() -> {
            String msg;
            try {
                msg = "Copied: Droidipelago/roms/" + copyIn(f, rom) + ".";
            } catch (IOException | RuntimeException e) {
                msg = "Could not copy it: " + e.getMessage();
            }
            String m = msg;
            a.runOnUiThread(() -> t.setText(m));
        }).start();
    }

    // ---------------------------------------------------------------- adding a patch file

    /** The player picked a file to add: checks it is a patch file, copies it into patches/, offers to play it next. */
    void addPatch(Uri uri) {
        LinearLayout c = s.column();
        s.heading(c, "Add a patch file");
        TextView t = s.note(c, "Reading the file...");
        a.setScreen(s.scroll(c));
        Folder f = a.folder;
        new Thread(() -> {
            String err = null, name = null;
            Game added = null;
            try {
                name = displayName(uri);
                if (name == null || !Game.isPatch(name)) {
                    throw new IOException("that is not a patch file. A patch file's name ends in .ap and a few letters"
                        + " (.apsm, .apz5, .apmc...): on your room page, it is the \"Download Patch File\" link next to your name");
                }
                if (!hasManifest(uri)) throw new IOException(name + " is damaged or not a patch file (no archipelago.json in it)");
                String dir = f.mkdir(f.rootId, "patches");
                try (InputStream in = a.getContentResolver().openInputStream(uri)) {
                    if (in == null) throw new IOException("the file could not be opened");
                    f.write(dir, name, in, new byte[1 << 16], null);
                }
                for (Game g : Game.scan(f)) if (g.file.name.equals(name) && g.dirId.equals(dir)) added = g;
                if (added == null) throw new IOException("the copy is not in the patches folder");
            } catch (IOException | RuntimeException e) {
                err = e.getMessage();
            }
            String m = err;
            Game g = added;
            a.runOnUiThread(() -> {
                if (m != null) {
                    t.setText("Could not add it: " + m + ".");
                    t.setTextColor(Screens.BAD);
                    s.button(c, "Choose another file", v -> a.pickPatch());
                    s.button(c, "Back", v -> a.showTab(MainActivity.PLAY));
                    return;
                }
                c.removeAllViews();
                s.heading(c, "Added " + g.title());
                s.note(c, "Copied into Droidipelago/patches as " + g.file.name + ". As the newest patch file it plays next,"
                    + " unless you chose another game under Play next.");
                s.button(c, "Play it next", v -> {
                    if (s.saveSetting("GAME", g.file.name)) s.toast(g.title() + " plays next");
                    a.showTab(MainActivity.PLAY);
                });
                s.button(c, "Back to Play next", v -> a.showTab(MainActivity.PLAY));
                LinearLayout box = new LinearLayout(a);
                box.setOrientation(LinearLayout.VERTICAL);
                c.addView(box);
                showStatus(box, g, true);
            });
        }).start();
    }

    private String displayName(Uri uri) {
        try (Cursor c = a.getContentResolver().query(uri, new String[] {OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst() && !c.isNull(0)) return c.getString(0).replaceAll("[\\\\/:*?\"<>|]", "_");
        } catch (RuntimeException e) {
            // fall through
        }
        String last = uri.getLastPathSegment();
        return last == null ? null : last.replaceAll(".*[/:]", "");
    }

    private boolean hasManifest(Uri uri) {
        try (InputStream in = a.getContentResolver().openInputStream(uri); ZipInputStream z = new ZipInputStream(in)) {
            ZipEntry e;
            while ((e = z.getNextEntry()) != null) {
                if (!"archipelago.json".equals(e.getName())) continue;
                ByteArrayOutputStream b = new ByteArrayOutputStream();
                byte[] buf = new byte[8192];
                int n;
                while ((n = z.read(buf)) > 0 && b.size() < 1 << 20) b.write(buf, 0, n);
                new JSONObject(b.toString(StandardCharsets.UTF_8.name()));
                return true;
            }
        } catch (IOException | RuntimeException | org.json.JSONException e) {
            return false;
        }
        return false;
    }
}
