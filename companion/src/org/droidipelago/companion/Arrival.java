package org.droidipelago.companion;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

/**
 * Which game is the newest: the one that arrived last in the Droidipelago folder, not the one with the newest file
 * time (a patch file copied with its original date would lose to an older one). The launcher keeps the record in
 * patches/.arrived (arrival_order in launch.sh): one name per line, from the top of the Droidipelago folder
 * ("patches/x.apsm", or "x.apsm" for one at the top), oldest first. A file not yet in it is newer than every
 * recorded one, and among themselves those go by file time, so with no record the order is the file-time order.
 * This class is the same rule for the app, with no Android in it (tested by companion/test/UnitTests.java).
 */
final class Arrival {
    static final String RECORD = ".arrived";

    private Arrival() {}

    /** The recorded names that are still there, oldest first, each once. */
    private static List<String> kept(List<String> byTime, String record) {
        Set<String> here = new HashSet<>(byTime);
        Set<String> out = new LinkedHashSet<>();
        if (record != null) {
            for (String line : record.split("\n")) {
                String n = line.replace("\r", "");
                if (!n.isEmpty() && here.contains(n)) out.add(n);
            }
        }
        return new ArrayList<>(out);
    }

    /**
     * The games, the one that arrived last first. {@code byTime}: their names, newest file time first (as
     * {@code ls -t}); {@code record}: patches/.arrived, or null.
     */
    static List<String> order(List<String> byTime, String record) {
        List<String> kept = kept(byTime, record);
        Set<String> known = new HashSet<>(kept);
        List<String> out = new ArrayList<>();
        for (String n : byTime) if (!known.contains(n)) out.add(n);
        for (int i = kept.size() - 1; i >= 0; i--) out.add(kept.get(i));
        return out;
    }

    /**
     * The record after the app adds {@code added} (null: none): what is still there, oldest first, then the files
     * not yet recorded, oldest file time first, as the launcher would have recorded them at its next start, then
     * {@code added}, which arrived last of all. Same text as launch.sh writes.
     */
    static String record(List<String> byTime, String record, String added) {
        List<String> kept = kept(byTime, record);
        Set<String> known = new HashSet<>(kept);
        StringBuilder b = new StringBuilder();
        for (String n : kept) if (!n.equals(added)) b.append(n).append('\n');
        for (int i = byTime.size() - 1; i >= 0; i--) {
            String n = byTime.get(i);
            if (!known.contains(n) && !n.equals(added)) b.append(n).append('\n');
        }
        if (added != null) b.append(added).append('\n');
        return b.toString();
    }
}
