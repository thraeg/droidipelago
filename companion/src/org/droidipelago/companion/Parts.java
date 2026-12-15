package org.droidipelago.companion;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/**
 * The parts of Droidipelago a folder can do without until a game needs them: the emulators and the PC games. Each is
 * a layer archive in runtime/, marked in layers.txt with its kind ("emulator" or "game") and its full checksum; the
 * smaller downloads leave some or all of them out. Which game needs which is in runtime/parts.txt, which
 * build/files/game_routes.py writes. The launcher fetches what is missing when a game starts (fetch_part.py); the
 * app can do it before. No Android classes here (unit tests).
 */
final class Parts {
    static final String EMULATOR = "emulator", GAME = "game";
    /** The libraries the PC games share: never shown, it comes and goes with them. */
    static final String SHARED = "pcgames";

    static final class Part {
        final String name, id, file, kind;
        final long size;

        Part(String name, String id, String file, long size, String kind) {
            this.name = name; this.id = id; this.file = file; this.size = size; this.kind = kind;
        }
    }

    private Parts() {}

    /** The optional layers of a layers.txt: "name id file bytes kind sha256". (The others have four fields.) */
    static Map<String, Part> optional(String layers) {
        Map<String, Part> out = new LinkedHashMap<>();
        if (layers == null) return out;
        for (String line : layers.split("\n")) {
            String[] p = line.trim().split("\\s+");
            if (line.startsWith("#") || p.length != 6 || !(p[4].equals(EMULATOR) || p[4].equals(GAME))) continue;
            try {
                out.put(p[0], new Part(p[0], p[1], p[2], Long.parseLong(p[3]), p[4]));
            } catch (NumberFormatException e) {
                // not a line this version understands
            }
        }
        return out;
    }

    static Set<String> ofKinds(Map<String, Part> parts, String... kinds) {
        Set<String> out = new LinkedHashSet<>();
        for (Part p : parts.values()) if (Arrays.asList(kinds).contains(p.kind)) out.add(p.name);
        return out;
    }

    static long size(Map<String, Part> parts, Collection<String> names) {
        long n = 0;
        for (String k : names) if (parts.containsKey(k)) n += parts.get(k).size;
        return n;
    }

    /** The layers that archives in a runtime folder belong to, whatever their version: "bizhawk-0123....tar.gz". */
    static Set<String> inFolder(Collection<String> files) {
        Set<String> out = new LinkedHashSet<>();
        for (String f : files) if (Release.layerId(f) != null) out.add(f.substring(0, f.indexOf('-')));
        return out;
    }

    /** Whether a layers.txt is from before the optional parts (v0.6 and earlier): everything came in one download. */
    static boolean before(String layers) {
        return layers != null && optional(layers).isEmpty();
    }

    /** runtime/parts.txt. */
    static final class Needs {
        private final Map<String, String[]> titles = new LinkedHashMap<>();
        private final Map<String, Map<String, List<String>>> rows = new HashMap<>();

        Needs(String text) {
            if (text == null) return;
            for (String line : text.split("\n")) {
                line = line.trim();
                if (line.isEmpty() || line.startsWith("#")) continue;
                String[] p = line.split("\\s+", 3);
                if (p.length < 2) continue;
                if (p[0].equals("part")) {
                    String[] t = (p.length > 2 ? p[2] : "").split("\\|", 2);
                    titles.put(p[1], new String[] {t[0].trim(), t.length > 1 ? t[1].trim() : ""});
                } else {
                    Map<String, List<String>> m = rows.get(p[0]);
                    if (m == null) rows.put(p[0], m = new HashMap<>());
                    m.put(p[1], p.length > 2 ? Arrays.asList(p[2].split("\\s+")) : Collections.<String>emptyList());
                }
            }
        }

        String title(String part) {
            String[] t = titles.get(part);
            return t == null || t[0].isEmpty() ? part : t[0];
        }

        String what(String part) {
            String[] t = titles.get(part);
            return t == null ? "" : t[1];
        }

        private List<String> row(String kind, String key) {
            Map<String, List<String>> m = rows.get(kind);
            return m == null ? null : m.get(key);
        }

        /**
         * The parts a game needs, as launch.sh decides it, or null when its files do not say which emulator it uses.
         *
         * @param pcGame     a game file's GAME= value, or ""
         * @param patch      the patch file's ending (".apsm"), or ""
         * @param rom        the ending of the ROM it makes, or of the game file's ROM
         * @param snes       SNES_EMULATOR=, or ""
         * @param retroArch  RETROARCH=, or ""
         */
        /**
         * Which emulator plays a game, as launch.sh decides it: "pcgame" (a PC or Steam game), "bizhawk", "retroarch",
         * "snes9x", "retroarch-app" (RETROARCH=android), "armsx2" (an emulator app), or null when the files do not say.
         */
        String emulator(String pcGame, String patch, String rom, String snes, String retroArch) {
            if (!pcGame.isEmpty()) return "pcgame";
            List<String> r = row("patch", patch);
            if (r == null && !patch.isEmpty()) r = row("result", rom);
            if (r == null) r = row("rom", rom);
            if (r == null || r.isEmpty()) return null;
            String emu = r.get(0);
            boolean viaSni = emu.equals("snes") || emu.equals("snes9x") || emu.equals("prefer-snes9x");
            if (viaSni) emu = snes.equals("snes9x") || snes.equals("retroarch") ? snes : emu.equals("snes") ? "retroarch" : "snes9x";
            String ra = retroArch.toLowerCase(Locale.ROOT);
            if (emu.equals("retroarch") && (ra.equals("android") || ra.equals("app"))) return "retroarch-app";
            return emu;
        }

        /**
         * How a game goes through SNI (SNES games): "snes" (RetroArch unless SNES_EMULATOR says otherwise),
         * "prefer-snes9x" (Snes9x unless it says otherwise) or "snes9x" (Snes9x only); null for other games.
         */
        String sni(String patch, String rom) {
            List<String> r = row("patch", patch);
            if (r == null && !patch.isEmpty()) r = row("result", rom);
            if (r == null) r = row("rom", rom);
            if (r == null || r.isEmpty()) return null;
            String emu = r.get(0);
            return emu.equals("snes") || emu.equals("snes9x") || emu.equals("prefer-snes9x") ? emu : null;
        }

        List<String> of(String pcGame, String patch, String rom, String snes, String retroArch) {
            if (!pcGame.isEmpty()) return row("game", pcGame);
            List<String> r = row("patch", patch);
            if (r == null && !patch.isEmpty()) r = row("result", rom);
            if (r == null) r = row("rom", rom);
            if (r == null || r.isEmpty()) return null;
            String emu = r.get(0);
            boolean viaSni = emu.equals("snes") || emu.equals("snes9x") || emu.equals("prefer-snes9x");
            if (viaSni) emu = snes.equals("snes9x") || snes.equals("retroarch") ? snes : emu.equals("snes") ? "retroarch" : "snes9x";
            List<String> out = new ArrayList<>();
            String ra = retroArch.toLowerCase(Locale.ROOT);
            if (!(emu.equals("retroarch") && (ra.equals("android") || ra.equals("app")))) {
                List<String> e = row("emulator", emu);
                if (e == null) return null;
                out.addAll(e);
            }
            out.addAll(r.subList(1, r.size()));
            return out;
        }
    }

    /** What a player reads for some parts: "BizHawk", "RetroArch and the Secret of Evermore client". */
    static String names(Needs n, Collection<String> parts) {
        List<String> out = new ArrayList<>();
        for (String p : parts) if (!p.equals(SHARED)) out.add(n.title(p));
        if (out.isEmpty()) return parts.isEmpty() ? "" : n.title(SHARED);
        return String.join(" and ", out);
    }

    /** The file ending of a name, lower case with its dot, or "". */
    static String ending(String name) {
        int dot = name == null ? -1 : name.lastIndexOf('.');
        return dot < 0 ? "" : name.substring(dot).toLowerCase(Locale.ROOT);
    }

    /** Which parts go when one is removed: itself, and the shared libraries once no PC game is left. */
    static List<String> removeWith(String part, Map<String, Part> parts, Set<String> here) {
        Part p = parts.get(part);
        if (p == null) return Collections.emptyList();
        List<String> out = new ArrayList<>();
        out.add(part);
        if (p.kind.equals(GAME) && here.contains(SHARED)) {
            boolean other = false;
            for (String h : here) {
                Part x = parts.get(h);
                if (x != null && x.kind.equals(GAME) && !h.equals(part) && !h.equals(SHARED)) other = true;
            }
            if (!other) out.add(SHARED);
        }
        return out;
    }
}
