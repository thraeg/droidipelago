package org.droidipelago.companion;

import java.text.Normalizer;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * What Droidipelago knows about a game by its Archipelago name: whether it comes with Archipelago (a "core" game,
 * no .apworld needed), and whether Droidipelago has played it (docs/CATALOG.md, docs/COMPATIBILITY.md). Also how
 * the launcher matches names (ap_tracker.py) and how an .apworld file names its game. No Android classes here
 * (unit tests).
 */
final class Catalog {
    private Catalog() {}

    /** The games whose worlds ship with Archipelago 0.6.8, the version Droidipelago includes (docs/CATALOG.md). */
    private static final String[] CORE_NAMES = {
        "Adventure", "A Hat in Time", "A Link to the Past", "APQuest", "Aquaria", "Blasphemous", "Bomb Rush Cyberfunk",
        "Bumper Stickers", "Choo-Choo Charles", "Celeste 64", "Celeste (Open World)", "ChecksFinder", "Civilization VI",
        "Castlevania 64", "Castlevania - Circle of the Moon", "Dark Souls III", "DLCQuest", "DOOM 1993", "DOOM II",
        "EarthBound", "Factorio", "Faxanadu", "Final Fantasy", "Final Fantasy Mystic Quest", "Gauntlet Legends",
        "Heretic", "Hollow Knight", "Hylics 2", "Inscryption", "Jak and Daxter: The Precursor Legacy",
        "Kirby's Dream Land 3", "Kingdom Hearts", "Kingdom Hearts 2", "Links Awakening DX",
        "Landstalker - The Treasures of King Nole", "Lingo", "Lufia II Ancient Cave", "Super Mario Land 2", "Meritous",
        "The Messenger", "Mario & Luigi Superstar Saga", "Mega Man 2", "Mega Man 3", "MegaMan Battle Network 3",
        "Muse Dash", "Noita", "Ocarina of Time", "Old School Runescape", "Overcooked! 2", "Paint", "Pokemon Emerald",
        "Pokemon Red and Blue", "Raft", "Risk of Rain 2", "Sonic Adventure 2 Battle", "Satisfactory", "Saving Princess",
        "Starcraft 2", "shapez", "Shivers", "A Short Hike", "Super Metroid", "Super Mario 64", "Super Mario World", "SMZ3",
        "Secret of Evermore", "Stardew Valley", "Subnautica", "Terraria", "Timespinner", "The Legend of Zelda", "TUNIC",
        "The Wind Waker", "Undertale", "VVVVVV", "Wargroove", "The Witness", "Yacht Dice", "Yoshi's Island",
        "Yu-Gi-Oh! 2006", "Zillion",
    };

    /** Core games played with a patch file (or a game file) that passed the handheld tests (docs/COMPATIBILITY.md). */
    private static final String[] WORKS_NAMES = {
        "Adventure", "A Link to the Past", "Castlevania 64", "Castlevania - Circle of the Moon", "EarthBound",
        "Final Fantasy", "Final Fantasy Mystic Quest", "Gauntlet Legends", "Kirby's Dream Land 3", "Links Awakening DX",
        "Lufia II Ancient Cave", "Super Mario Land 2", "Mario & Luigi Superstar Saga", "Mega Man 2", "Mega Man 3",
        "MegaMan Battle Network 3", "Pokemon Emerald", "Pokemon Red and Blue", "Super Metroid", "Super Mario World",
        "SMZ3", "Secret of Evermore", "The Legend of Zelda", "Yoshi's Island", "Yu-Gi-Oh! 2006", "Zillion",
    };

    /** Community games played in Azahar, the 3DS emulator app (azahar.py, GAMES; tools/test-game-routes.py checks). */
    private static final String[] AZAHAR_NAMES = {"A Link Between Worlds", "Mario and Luigi Dream Team"};

    /** Why a core game cannot be played with Droidipelago, for the ones a player may well try. */
    private static final Map<String, String> NOT_HERE = new HashMap<>();
    private static final Set<String> CORE = new HashSet<>(), WORKS = new HashSet<>(), AZAHAR = new HashSet<>();

    static {
        for (String n : CORE_NAMES) CORE.add(key(n));
        for (String n : WORKS_NAMES) WORKS.add(key(n));
        for (String n : AZAHAR_NAMES) AZAHAR.add(key(n));
        WORKS.addAll(AZAHAR);
        NOT_HERE.put(key("Ocarina of Time"), "Ocarina of Time does not run with Droidipelago yet: the emulator it needs"
            + " cannot run Nintendo 64 games on these handhelds.");
        NOT_HERE.put(key("The Wind Waker"), "The Wind Waker has not been tried with Droidipelago. Its disc is made on a computer by its own"
            + " randomizer; such a disc may play in the Dolphin app (see \"GameCube games\" in the player guide, README.txt).");
        NOT_HERE.put(key("Landstalker - The Treasures of King Nole"), "Landstalker's Archipelago client only runs on Windows.");
        NOT_HERE.put(key("Shivers"), "Shivers' Archipelago client only runs on Windows.");
    }

    /** Lower-case letters and digits only, accents dropped: "Yu-Gi-Oh! 2006" -> "yugioh2006". */
    static String key(String name) {
        String s = Normalizer.normalize(name == null ? "" : name, Normalizer.Form.NFKD).replaceAll("\\p{M}", "");
        return s.toLowerCase(java.util.Locale.ROOT).replaceAll("[^a-z0-9]", "");
    }

    static boolean isCore(String game) {
        return CORE.contains(key(game));
    }

    /** Whether the game is played in Azahar: from the player's own 3DS game, and with the saves Azahar keeps. */
    static boolean inAzahar(String game) {
        return AZAHAR.contains(key(game));
    }

    /** What to tell the player about a game played from a patch file. */
    enum Fit { WORKS, NOT_HERE, CORE_UNTRIED, COMMUNITY, UNKNOWN }

    static Fit fit(String game) {
        String k = key(game);
        if (k.isEmpty()) return Fit.UNKNOWN;
        if (WORKS.contains(k)) return Fit.WORKS;
        if (NOT_HERE.containsKey(k)) return Fit.NOT_HERE;
        if (CORE.contains(k)) return Fit.CORE_UNTRIED;
        return Fit.COMMUNITY;
    }

    static String whyNot(String game) {
        return NOT_HERE.get(key(game));
    }

    // ---------------------------------------------------------------- names, as ap_tracker.py matches them

    private static final Pattern EXTRA_WORDS = Pattern.compile(
        "\\b(the|randomi[sz]er|rando|archipelago|ap|auto|map|items?|tracker|pack|poptracker)\\b");

    /** ap_tracker.game_key: a game's name without the words pack authors add ("Minish Cap Randomizer"). */
    static String gameKey(String name) {
        String s = Normalizer.normalize(name == null ? "" : name, Normalizer.Form.NFKD).replaceAll("\\p{M}", "")
            .toLowerCase(java.util.Locale.ROOT);
        return EXTRA_WORDS.matcher(s).replaceAll(" ").replaceAll("[^a-z0-9]", "");
    }

    /** Whether a PopTracker pack's game_name is this game (either name contains the other, as ap_tracker.py). */
    static boolean sameGame(String packGame, String game) {
        String n = gameKey(packGame), g = gameKey(game);
        return !n.isEmpty() && !g.isEmpty() && (n.contains(g) || g.contains(n));
    }

    // ---------------------------------------------------------------- .apworld files

    private static final Pattern WORLD_GAME = Pattern.compile(
        "(?m)^[ \\t]+game[ \\t]*(?::[ \\t]*[\\w\\[\\]. ]+?)?[ \\t]*=[ \\t]*[\"']([^\"'\\n]+)[\"']");
    private static final Pattern MANIFEST_GAME = Pattern.compile("\"game\"\\s*:\\s*\"((?:[^\"\\\\]|\\\\.)*)\"");

    /**
     * The game an .apworld is for: from its archipelago.json manifest (newer worlds), else the first class-level
     * {@code game = "..."} in its __init__.py (a World subclass names its game that way). Null if neither says.
     */
    static String worldGame(String manifest, String initPy) {
        if (manifest != null) {
            Matcher m = MANIFEST_GAME.matcher(manifest);
            if (m.find()) return m.group(1).replace("\\\"", "\"").replace("\\\\", "\\");
        }
        if (initPy != null) {
            Matcher m = WORLD_GAME.matcher(initPy);
            if (m.find()) return m.group(1);
        }
        return null;
    }

    /** Is this zip member an .apworld's top-level manifest or __init__.py ("pokemon_crystal/__init__.py")? */
    static boolean worldTopFile(String member, String file) {
        String[] p = member.split("/");
        return p.length == 2 && p[1].equals(file) || p.length == 1 && p[0].equals(file);
    }

    static final Set<String> SAVE_SKIP = new HashSet<>(Arrays.asList(".bak", ".part", ".tmp", ".replaced"));

    /**
     * The save to replace among a game's files in Droidipelago/saves/<game>/ (states/ not included): the one the
     * player guide says (BizHawk's <name>.SaveRAM rather than its .AutoSaveRAM.SaveRAM copy), else the only file.
     */
    static String batterySave(java.util.List<String> names) {
        java.util.List<String> saves = new java.util.ArrayList<>();
        for (String n : names) {
            boolean skip = n.startsWith(".");
            for (String s : SAVE_SKIP) if (n.endsWith(s)) skip = true;
            if (!skip) saves.add(n);
        }
        for (String n : saves) if (n.endsWith(".SaveRAM") && !n.endsWith(".AutoSaveRAM.SaveRAM")) return n;
        for (String n : saves) if (n.endsWith(".AutoSaveRAM.SaveRAM")) return n;
        if (saves.size() == 1) return saves.get(0);
        for (String n : saves) if (n.endsWith(".srm")) return n;
        return null;
    }
}
