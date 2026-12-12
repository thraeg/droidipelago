package org.droidipelago.companion;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * A game the launcher could start: an Archipelago patch file, or a "game file" (a .txt in patches/ with SLOT=,
 * SERVER= and ROM= lines, for games that have no patch file). Mirrors how launch.sh finds and reads them.
 */
final class Game {
    private static final Pattern PATCH = Pattern.compile(".*\\.ap[a-z0-9]+$");
    private static final Pattern NOT_PATCH = Pattern.compile(".*\\.(apsave|apworld|apk)$");
    private static final Pattern ROOM_IN_NAME = Pattern.compile("^P\\d+_.*_([A-Za-z0-9_-]{22})$");
    private static final Pattern ROOM_ID = Pattern.compile("[A-Za-z0-9_-]{22}");

    final Folder.Entry file;
    final String dirId;           // the folder it is in (patches/, or the top of the Droidipelago folder)
    final boolean gameFile;
    String game = "", slot = "", server = "", rom = "", room = "", password = "";
    String pcGame = "";           // a game file's GAME= value ("doom"), for a PC game
    int player;                   // the slot's number in the room, when the patch file says
    java.util.Set<String> baseMd5 = new java.util.LinkedHashSet<>();   // the base ROM's md5, when the patch file says
    String romEnding = "";                   // the patched ROM's file ending (".nds"), which is the base ROM's too

    private Game(Folder.Entry file, String dirId, boolean gameFile) {
        this.file = file; this.dirId = dirId; this.gameFile = gameFile;
    }

    static boolean isPatch(String name) {
        String n = name.toLowerCase(Locale.ROOT);
        return PATCH.matcher(n).matches() && !NOT_PATCH.matcher(n).matches();
    }

    /** All games in the folder, newest first (the launcher's default is the first). Reads each file. */
    static List<Game> scan(Folder f) {
        List<Game> out = new ArrayList<>();
        String patches = f.dir("patches");
        if (patches != null) {
            for (Folder.Entry e : f.list(patches)) {
                if (e.isDir()) continue;
                if (isPatch(e.name)) out.add(new Game(e, patches, false));
                else if (e.name.toLowerCase(Locale.ROOT).endsWith(".txt")) {
                    Game g = new Game(e, patches, true);
                    Conf c = new Conf(f.readTextOrNull(patches, e.name), true);  // one unreadable file hides only itself
                    if (c.get("SLOT") == null) continue;              // not a game file
                    g.slot = nz(c.get("SLOT"));
                    g.server = nz(c.get("SERVER"));
                    g.rom = nz(c.get("ROM"));
                    g.pcGame = pcGameId(nz(c.get("GAME")));
                    g.game = pcGameName(nz(c.get("GAME")));
                    g.room = nz(c.get("ROOM"));
                    g.password = nz(c.get("PASSWORD"));
                    out.add(g);
                }
            }
        }
        // The launcher also takes a patch file put straight into the Droidipelago folder.
        for (Folder.Entry e : f.list(f.rootId)) {
            if (!e.isDir() && isPatch(e.name)) out.add(new Game(e, f.rootId, false));
        }
        Collections.sort(out, (a, b) -> Long.compare(b.file.modified, a.file.modified));
        // Then by when each arrived, as the launcher chooses (Arrival, patches/.arrived).
        java.util.Map<String, Game> byName = new java.util.LinkedHashMap<>();
        for (Game g : out) byName.put(g.recordName(patches), g);
        String record = patches == null ? null : f.readTextOrNull(patches, Arrival.RECORD);
        out.clear();
        for (String n : Arrival.order(new ArrayList<>(byName.keySet()), record)) out.add(byName.get(n));
        for (Game g : out) if (!g.gameFile) g.readPatch(f);
        return out;
    }

    /** Its name in patches/.arrived: from the top of the Droidipelago folder. */
    private String recordName(String patches) {
        return dirId.equals(patches) ? "patches/" + file.name : file.name;
    }

    /**
     * Notes in patches/.arrived that the app has just put {@code name} in patches/, so the launcher's "newest"
     * (and this app's) is that file, whatever its file time. A failure only leaves the order to file times.
     */
    static void arrived(Folder f, String name) {
        try {
            String patches = f.dir("patches");
            if (patches == null) return;
            List<Folder.Entry> files = new ArrayList<>();
            for (Folder.Entry e : f.list(patches)) if (!e.isDir()) files.add(e);
            List<String> byTime = new ArrayList<>();
            List<Folder.Entry> top = new ArrayList<>();
            for (Folder.Entry e : f.list(f.rootId)) if (!e.isDir() && isPatch(e.name)) top.add(e);
            // patches/ and the top together, newest file time first (game files are kept whatever they hold:
            // a name that is not a game is simply never chosen)
            List<Object[]> all = new ArrayList<>();
            for (Folder.Entry e : files) {
                if (isPatch(e.name) || e.name.toLowerCase(Locale.ROOT).endsWith(".txt")) all.add(new Object[] {"patches/" + e.name, e.modified});
            }
            for (Folder.Entry e : top) all.add(new Object[] {e.name, e.modified});
            Collections.sort(all, (a, b) -> Long.compare((Long) b[1], (Long) a[1]));
            for (Object[] o : all) byTime.add((String) o[0]);
            String rec = Arrival.record(byTime, f.readTextOrNull(patches, Arrival.RECORD), "patches/" + name);
            f.writeText(patches, Arrival.RECORD, rec);
        } catch (java.io.IOException | RuntimeException e) {
            // the launcher records it at the next start, by its file time
        }
    }

    /** A patch file is a zip with archipelago.json in it, which names the game, the slot and the room's address. */
    private void readPatch(Folder f) {
        try (InputStream raw = f.open(file); ZipInputStream z = new ZipInputStream(raw)) {
            ZipEntry e;
            while ((e = z.getNextEntry()) != null) {
                if (!"archipelago.json".equals(e.getName())) continue;
                ByteArrayOutputStream b = new ByteArrayOutputStream();
                byte[] buf = new byte[8192];
                int n;
                while ((n = z.read(buf)) > 0 && b.size() < 1 << 20) b.write(buf, 0, n);
                JSONObject j = new JSONObject(b.toString(StandardCharsets.UTF_8.name()));
                game = j.optString("game", "");
                slot = j.optString("player_name", "");
                server = j.optString("server", "");
                player = j.optInt("player", 0);
                baseMd5 = RomMatch.accepted(j.opt("base_checksum"));
                romEnding = RomMatch.ending(j.optString("result_file_ending", ""));
                break;
            }
        } catch (IOException | RuntimeException | org.json.JSONException e) {
            // damaged or not a zip: the launcher says so when it is started
        }
        if (player == 0) {
            Matcher m = Pattern.compile("^P(\\d+)_").matcher(file.name);
            if (m.find()) player = Integer.parseInt(m.group(1));
        }
    }

    /** The name the launcher gives this game (logs/<name>/, <name>.conf): the file name without its ending. */
    String confName() {
        String stem = file.name.replaceAll("\\.[^.]*$", "");
        StringBuilder b = new StringBuilder();
        for (char c : stem.toCharArray()) {
            b.append((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '.' || c == '_' || c == '-' ? c : '_');
        }
        return b + ".conf";
    }

    /** What to call it in a list. */
    String title() {
        if (gameFile) return (!game.isEmpty() ? game : rom.isEmpty() ? file.name : rom) + (slot.isEmpty() ? "" : " - " + slot);
        if (game.isEmpty()) return file.name;
        return game + (slot.isEmpty() ? "" : " - " + slot);
    }

    /** The room's page id: ROOM= (an address or an id), else from a patch file named P<n>_<slot>_<room id>. */
    static String roomId(String setting, String fileName) {
        String s = setting == null ? "" : setting.trim();
        if (!s.isEmpty()) {
            int at = s.indexOf("/room/");
            if (at >= 0) s = s.substring(at + 6).replaceAll("[/?#].*$", "");
            return ROOM_ID.matcher(s).matches() ? s : "";
        }
        String stem = fileName.replaceAll("\\.[A-Za-z0-9]+$", "").replaceAll("[ _]?\\(\\d+\\)$", "");
        Matcher m = ROOM_IN_NAME.matcher(stem);
        return m.matches() ? m.group(1) : "";
    }

    /** The web host a room address belongs to ("archipelago.gg" for "archipelago.gg:12345"), or "". */
    static String host(String server) {
        String s = server == null ? "" : server.trim().replaceAll("^[a-z]+://", "");
        int colon = s.lastIndexOf(':');
        if (colon > 0) s = s.substring(0, colon);
        s = s.replace("[", "").replace("]", "");
        if (s.isEmpty() || s.equals("localhost") || s.equals("127.0.0.1") || s.equals("::1")) return "";
        return s;
    }

    /** A game file's GAME= value as people know the game ("doom" -> "DOOM (The Ultimate DOOM)"). */
    static String pcGameName(String v) {
        String[] g = pc(pcGameId(v));
        return g != null ? g[1] : v;
    }

    static String pcGameId(String v) {
        String k = v.toLowerCase(Locale.ROOT).replace(" ", "");
        return k.equals("hk") ? "hollowknight" : k;
    }

    /** The row of Screens.PC_GAMES for a GAME= value, or null. */
    static String[] pc(String id) {
        for (String[] g : Screens.PC_GAMES) if (g[0].equals(id)) return g;
        return null;
    }

    /** The game's name in Archipelago ("" when the file does not say: a ROM game file). */
    String apName() {
        if (!gameFile) return game;
        String[] g = pc(pcGame);
        return g != null ? g[4] : "";
    }

    /** The launcher's name for this game: its saves folder (saves/<name>/) and <name>.conf. */
    String saveName() {
        return confName().substring(0, confName().length() - ".conf".length());
    }

    private static String nz(String s) {
        return s == null ? "" : s.trim();
    }
}
