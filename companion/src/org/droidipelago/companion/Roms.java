package org.droidipelago.companion;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.Uri;

import java.io.IOException;
import java.io.InputStream;
import java.util.LinkedHashSet;
import java.util.Locale;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * The ROM a patch file needs. A patch file names the md5 checksum of its base ROM (archipelago.json,
 * "base_checksum"); the ROMs in Droidipelago/roms, and a ROM file the player picks, are compared with it the way
 * the launcher does (rom_match.py: headers, zip files). Everything stays on the handheld: the app never sends a
 * ROM, a checksum or a file name anywhere.
 */
final class Roms {
    /** As patch_any.py: bigger files are not ROMs it would use. */
    static final long MAX = 160L << 20;
    private static final Set<String> NOT_ROMS = new LinkedHashSet<>(java.util.Arrays.asList(
        "txt", "md", "pdf", "png", "jpg", "jpeg", "gif", "bmp", "webp", "xml", "json", "ini", "cfg", "conf", "db",
        "dat", "nfo", "srm", "sav", "state", "auto", "mp3", "mp4", "ogg", "wav", "cue", "m3u", "sh", "lua", "py",
        "apsave", "apworld", "archipelago", "apk", "tar", "gz", "7z", "rar"));

    private final SharedPreferences cache;

    Roms(Context ctx) {
        cache = ctx.getSharedPreferences("md5", Context.MODE_PRIVATE);
    }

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
            out = digests(in, e.name);
        } catch (IOException | RuntimeException ex) {
            return out;                          // unreadable: not the ROM (and not cached, so it is tried again)
        }
        cache.edit().putString(key, String.join(",", out)).apply();
        return out;
    }

    /** The md5 forms of a file read from {@code in} (named {@code name}: a .zip is looked into). */
    static Set<String> digests(InputStream in, String name) throws IOException {
        Set<String> out = new LinkedHashSet<>();
        if (name.toLowerCase(Locale.ROOT).endsWith(".zip")) {
            ZipInputStream z = new ZipInputStream(in);
            ZipEntry m;
            while ((m = z.getNextEntry()) != null) {
                if (!m.isDirectory() && (m.getSize() < 0 || m.getSize() <= MAX)) out.addAll(RomMatch.digests(z));
            }
        } else {
            out.addAll(RomMatch.digests(in));
        }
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
    Folder.Entry find(Folder f, String dirId, Set<String> accepted, int depth) {
        for (Folder.Entry e : f.list(dirId)) {
            if (e.isDir()) {
                if (depth > 0) {
                    Folder.Entry hit = find(f, e.id, accepted, depth - 1);
                    if (hit != null) return hit;
                }
                continue;
            }
            if (maybeRom(e) && RomMatch.matches(digests(f, e), accepted)) return e;
        }
        return null;
    }

    /** The file in Droidipelago/roms (or straight in the Droidipelago folder, as the launcher allows) that this game needs, or null. */
    String inRoms(Folder f, Game g) {
        if (g.baseMd5.isEmpty()) return null;
        String roms = f.dir("roms");
        Folder.Entry hit = roms == null ? null : find(f, roms, g.baseMd5, 1);
        if (hit == null) hit = find(f, f.rootId, g.baseMd5, 0);
        return hit == null ? null : hit.name;
    }

    /** The 3DS games in Droidipelago/roms that azahar.py reads, whatever their size (they are over MAX). */
    java.util.List<String> n3ds(Folder f) {
        java.util.List<String> out = new java.util.ArrayList<>();
        String dir = f.dir("roms");
        if (dir == null) return out;
        for (Folder.Entry e : f.list(dir)) {
            String n = e.name.toLowerCase(Locale.ROOT);
            if (!e.isDir() && !n.startsWith(".") && (n.endsWith(".3ds") || n.endsWith(".cci"))) out.add(e.name);
        }
        return out;
    }

    /**
     * For a patch file that names no checksum: the files with the base ROM's ending that the launcher would
     * consider (patch_any.py: straight in Droidipelago/roms or the Droidipelago folder, and inside zips there, as
     * "file.zip:member"). With no checksum in the world either, the launcher uses the ROM only when it is the one
     * such file, or the one under the file name the world expects.
     */
    java.util.List<String> withEnding(Folder f, String ending) {
        java.util.List<String> out = new java.util.ArrayList<>();
        if (ending.isEmpty()) return out;
        java.util.List<String> dirs = new java.util.ArrayList<>();
        String roms = f.dir("roms");
        if (roms != null) dirs.add(roms);
        dirs.add(f.rootId);
        for (String dir : dirs) {
            for (Folder.Entry e : f.list(dir)) {
                if (!maybeRom(e)) continue;
                String n = e.name.toLowerCase(Locale.ROOT);
                if (n.endsWith(ending)) {
                    out.add(e.name);
                } else if (n.endsWith(".zip")) {
                    try (InputStream in = f.open(e)) {
                        for (String m : RomMatch.zipMembers(in)) if (m.toLowerCase(Locale.ROOT).endsWith(ending)) out.add(e.name + ":" + m);
                    } catch (IOException | RuntimeException ex) {
                        // unreadable: the launcher says so when the game starts
                    }
                }
            }
        }
        return out;
    }

    /** Copies a picked file into Droidipelago/roms, under {@code name} or, if that is taken, "name (2)" and so on. */
    static String copyIn(MainActivity a, Folder f, Uri uri, String name, boolean replace) throws IOException {
        String dir = f.mkdir(f.rootId, "roms");
        if (f.isSame(uri, dir, name)) return name;           // picked from roms itself: it is already there
        String n = name;
        int dot = name.lastIndexOf('.');
        for (int i = 2; !replace && f.child(dir, n) != null; i++) {
            n = dot < 0 ? name + " (" + i + ")" : name.substring(0, dot) + " (" + i + ")" + name.substring(dot);
        }
        f.copyIn(uri, dir, n);
        return n;
    }
}
