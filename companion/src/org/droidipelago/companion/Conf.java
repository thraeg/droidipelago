package org.droidipelago.companion;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * A KEY=value file as the launcher reads it: settings.conf and a game's .conf file (read by readconf.sh, whose
 * quoting rules are those of unquote below), or a game file in patches/ (read line by line with sed, so values
 * are taken as they are: "raw"). Changing a value keeps every other line, comments included, so a player's own edits survive.
 */
final class Conf {
    private static final Pattern LINE = Pattern.compile("^\\s*(?:export\\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$");
    private static final Pattern PLAIN = Pattern.compile("[A-Za-z0-9._:/@%+,=-]*");

    private final List<String> lines;
    private final boolean raw;

    Conf(String text, boolean raw) {
        this.raw = raw;
        lines = new ArrayList<>();
        if (text != null && !text.isEmpty()) {
            lines.addAll(Arrays.asList(text.replace("\r", "").split("\n", -1)));
            if (lines.get(lines.size() - 1).isEmpty()) lines.remove(lines.size() - 1);
        }
    }

    /** The value the launcher ends up with (the last line that sets it; raw files: the first, as `head -1`). */
    String get(String key) {
        String found = null;
        for (String l : lines) {
            Matcher m = LINE.matcher(l);
            if (m.matches() && m.group(1).equals(key)) {
                found = raw ? m.group(2) : unquote(m.group(2));
                if (raw) break;
            }
        }
        return found;
    }

    /** Sets a value in place of the existing line, or at the end; null or "" removes it. */
    void set(String key, String value) {
        boolean keep = value != null && !value.isEmpty();
        String line = keep ? key + "=" + (raw ? oneLine(value) : quote(oneLine(value))) : null;
        // The new value goes on the line the launcher uses (the last one; in a raw file the first), so the
        // file keeps its order; any other line that sets it goes.
        List<Integer> at = new ArrayList<>();
        for (int i = 0; i < lines.size(); i++) {
            Matcher m = LINE.matcher(lines.get(i));
            if (m.matches() && m.group(1).equals(key)) at.add(i);
        }
        int target = !keep || at.isEmpty() ? -1 : raw ? at.get(0) : at.get(at.size() - 1);
        for (int k = at.size() - 1; k >= 0; k--) {
            int i = at.get(k);
            if (i == target) lines.set(i, line);
            else lines.remove(i);
        }
        if (keep && target < 0) lines.add(line);
    }

    String text() {
        StringBuilder b = new StringBuilder();
        for (String l : lines) b.append(l).append('\n');
        return b.toString();
    }

    private static String oneLine(String v) {
        return v.replace("\r", " ").replace("\n", " ");
    }

    static String quote(String v) {
        if (PLAIN.matcher(v).matches()) return v;
        return "'" + v.replace("'", "'\\''") + "'";
    }

    /** Enough of shell quoting for what people write in these files: 'a b', "a b", a\ b and a trailing comment. */
    static String unquote(String v) {
        StringBuilder out = new StringBuilder();
        int i = 0, n = v.length();
        while (i < n) {
            char c = v.charAt(i);
            if (c == '\'') {
                int j = v.indexOf('\'', i + 1);
                if (j < 0) j = n;
                out.append(v, i + 1, j);
                i = j + 1;
            } else if (c == '"') {
                i++;
                while (i < n && v.charAt(i) != '"') {
                    // As in bash: inside "...", a backslash escapes only $ ` " and \ (it is kept before anything else).
                    if (v.charAt(i) == '\\' && i + 1 < n && "$`\"\\".indexOf(v.charAt(i + 1)) >= 0) i++;
                    out.append(v.charAt(i++));
                }
                i++;
            } else if (c == '\\' && i + 1 < n) {
                out.append(v.charAt(i + 1));
                i += 2;
            } else if (Character.isWhitespace(c)) {
                break;                                   // the rest is a comment or another command
            } else {
                out.append(c);
                i++;
            }
        }
        return out.toString();
    }
}
