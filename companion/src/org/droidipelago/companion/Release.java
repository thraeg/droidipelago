package org.droidipelago.companion;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.ToLongFunction;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * What a release of the Droidipelago folder is made of, and what has to be fetched to bring a folder up to it.
 * The runtime is a few layer archives named after their contents' checksum (build/layers.py), listed in
 * runtime/layers.txt; everything else in Droidipelago.zip is small text. No Android classes here (unit tests).
 */
final class Release {
    /** Layer archives, and any file at least this big, are only fetched when the folder lacks them; others are always written. */
    static final long BIG = 1 << 20;
    private static final Pattern LAYER_FILE = Pattern.compile("(?:.*/)?[a-z0-9]+-([0-9a-f]{8,64})\\.tar\\.gz");

    private Release() {}

    /** layers.txt: name -> {id, archive, size}. */
    static Map<String, String[]> layers(String text) {
        Map<String, String[]> out = new LinkedHashMap<>();
        if (text == null) return out;
        for (String line : text.split("\n")) {
            if (line.startsWith("#")) continue;
            String[] p = line.trim().split("\\s+");
            if (p.length == 4) out.put(p[0], new String[] {p[1], p[2], p[3]});
        }
        return out;
    }

    /** Layers of {@code want} that {@code have} lacks or has in another version. */
    static List<String> changed(Map<String, String[]> have, Map<String, String[]> want) {
        List<String> out = new ArrayList<>();
        for (Map.Entry<String, String[]> e : want.entrySet()) {
            String[] h = have.get(e.getKey());
            if (h == null || !h[0].equals(e.getValue()[0])) out.add(e.getKey());
        }
        return out;
    }

    /** Bytes to download for those layers. */
    static long size(Map<String, String[]> want, List<String> names) {
        long n = 0;
        for (String k : names) {
            try {
                n += Long.parseLong(want.get(k)[2]);
            } catch (RuntimeException e) {
                // unknown size: not counted
            }
        }
        return n;
    }

    /** A path in the zip, relative to the Droidipelago folder ("Droidipelago/runtime/x" -> "runtime/x"). */
    static String rel(String zipName) {
        return zipName.startsWith("Droidipelago/") ? zipName.substring("Droidipelago/".length()) : zipName;
    }

    /** The checksum start that a layer archive's name carries, or null for any other file. */
    static String layerId(String path) {
        Matcher m = LAYER_FILE.matcher(path);
        return m.matches() ? m.group(1) : null;
    }

    /** Written last: the runtime counts as updated once layers.txt names the new archives, and not before. */
    static boolean commitsLast(String rel) {
        return rel.equals("runtime/layers.txt") || rel.equals("runtime/release.txt") || rel.equals("runtime/payload.id")
            || rel.equals("Droidipelago.sh");
    }

    /**
     * The zip's files to write into the folder, in order. {@code existing} gives a file's size in the folder, or -1.
     * A big file already there at its full size is skipped: the layer archives carry their checksum in their name,
     * so that is how an update skips the layers it has and how a download that stopped carries on. The big files
     * come first and the files that make the new version count come last, so a folder whose update stopped half way
     * still holds a whole working version.
     */
    static List<RemoteZip.Entry> plan(List<RemoteZip.Entry> entries, ToLongFunction<String> existing) {
        return plan(entries, existing, java.util.Collections.emptySet());
    }

    /** The same without some archives of runtime/ (file names): the optional parts this folder is to do without. */
    static List<RemoteZip.Entry> plan(List<RemoteZip.Entry> entries, ToLongFunction<String> existing, java.util.Set<String> without) {
        List<RemoteZip.Entry> big = new ArrayList<>(), small = new ArrayList<>(), last = new ArrayList<>();
        for (RemoteZip.Entry e : entries) {
            if (e.isDir()) continue;
            String r = rel(e.name);
            if (r.isEmpty() || r.contains("..") || r.startsWith("/")) continue;
            if (r.startsWith("runtime/") && without.contains(r.substring("runtime/".length()))) continue;
            if (big(r, e.size)) {
                if (existing.applyAsLong(r) != e.size) big.add(e);
            } else if (commitsLast(r)) {
                last.add(e);
            } else {
                small.add(e);
            }
        }
        List<RemoteZip.Entry> out = new ArrayList<>(big);
        out.addAll(small);
        out.addAll(last);
        return out;
    }

    /** Fetched only when missing, written as name.part and renamed when whole and checked. */
    static boolean big(String rel, long size) {
        return size >= BIG || layerId(rel) != null;
    }

    static long bytes(List<RemoteZip.Entry> entries) {
        long n = 0;
        for (RemoteZip.Entry e : entries) n += e.size;
        return n;
    }

    /** "12.3 MB" */
    static String mb(long bytes) {
        return bytes < 10L << 20 ? String.format(java.util.Locale.ROOT, "%.1f MB", bytes / 1048576.0)
            : (bytes >> 20) + " MB";
    }
}
