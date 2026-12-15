package org.droidipelago.companion;

import android.content.Context;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.net.Uri;
import android.provider.OpenableColumns;
import android.view.View;
import android.view.ViewGroup;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/**
 * Adding a game (the ⊕ tab), and checking or changing one later (the Games tab's edit button): the patch file or game file, then
 * what else the game needs, each in the plain files the launcher reads. The room (Screens.roomForm), the .apworld
 * for a community game (Droidipelago/apworlds), the ROM (checked against the checksum the patch file names, then
 * copied into Droidipelago/roms), the tracker (TRACKER= and TRACKER_PACK= in the game's .conf; a known pack can be
 * downloaded into Droidipelago/trackers, as ap_tracker.py does), and a save brought in from elsewhere
 * (Droidipelago/saves, as savesync.sh reads it). Then a checklist.
 *
 * Files the player picks are read once through Android's file picker and copied into the Droidipelago folder; the
 * app sends nothing anywhere, except when the player asks it to download a tracker pack from GitHub.
 */
final class NewGame {
    private final MainActivity a;
    private final Screens s;
    private final Roms roms;
    private final SharedPreferences worlds;     // which game each .apworld is for, by file id, size and time
    private int token;                          // a screen still loading is not shown once another was asked for
    private String anchor;                      // the step the last action was in: the screen comes back to it
    private static List<JSONObject> known;      // tracker_packs.json, read once

    NewGame(MainActivity a, Screens s, Roms roms) {
        this.a = a; this.s = s; this.roms = roms;
        worlds = a.getSharedPreferences("apworlds", Context.MODE_PRIVATE);
    }

    void cancel() {
        token++;
    }

    // ---------------------------------------------------------------- the start

    void showStart() {
        token++;
        s.cancel();
        LinearLayout c = s.column();
        s.heading(c, "Add a game");
        s.text(c, "Most games have a patch file: on your room's page on archipelago.gg, it is the \"Download Patch File\""
            + " link next to your name. Download it on this handheld, then choose it here.", 16, Screens.TEXT, false);
        s.button(c, "Choose a patch file", v -> a.pickFile(NewGame::patchPicked));
        s.text(c, "No patch file for your game? PC games (DOOM, Meritous, OpenTTD...), Steam games and a few others are"
            + " played with just your slot name (your player name in the room) and the room's address, such as"
            + " archipelago.gg:12345.", 16, Screens.TEXT, false).setPadding(0, s.dp(18), 0, s.dp(4));
        s.button(c, "Use a slot name and room address", v -> s.showAddGame(this::showSteps));
        s.note(c, "Either way, the app then guides you through the rest: the room, the game's files and the tracker.");
        a.setScreen(s.scroll(c));
    }

    /** The player picked a patch file: checks it, copies it into patches/, then shows its steps. */
    void patchPicked(Uri uri) {
        busy("Adding the patch file", "Reading the file...");
        Folder f = a.folder;
        bg(() -> {
            String name = displayName(uri);
            if (name == null || !Game.isPatch(name)) {
                throw new IOException("that is not a patch file. A patch file's name ends in .ap and a few letters"
                    + " (.apsm, .apz5, .apmc...): on your room page, it is the \"Download Patch File\" link next to your name");
            }
            if (!hasManifest(uri)) throw new IOException(name + " is damaged or not a patch file (no archipelago.json in it)");
            String dir = f.mkdir(f.rootId, "patches");
            if (f.copyIn(uri, dir, name)) Game.arrived(f, name);
            return name;
        }, (name, err) -> {
            if (err != null) {
                LinearLayout c = s.column();
                s.heading(c, "Adding the patch file");
                s.text(c, "Could not add it: " + err + ".", 15, Screens.BAD, false);
                s.button(c, "Choose another file", v -> a.pickFile(NewGame::patchPicked));
                s.button(c, "Back", v -> showStart());
                a.setScreen(s.scroll(c));
                return;
            }
            showSteps(name, "Copied into Droidipelago/patches.", false);
        });
    }

    // ---------------------------------------------------------------- the steps

    private static final class Data {
        Game g;
        Conf settings, own;           // settings.conf, and the game's own <game>.conf
    }

    /** One line of the checklist at the end. */
    private static final class Line {
        final int mark; final String text;     // mark: 1 done, 0 to do, -1 just so you know
        Line(int mark, String text) { this.mark = mark; this.text = text; }
    }

    void showSteps(String fileName) {
        showSteps(fileName, null, false);
    }

    /** {@code flash}: what the last action did, shown at the top. */
    void showSteps(String fileName, String flash, boolean bad) {
        int mine = ++token;
        s.cancel();
        busy("", "Reading the game...");
        Folder f = a.folder;
        bg(() -> {
            Data d = new Data();
            for (Game g : Game.scan(f)) {
                if (g.file.name.equals(fileName) && (d.g == null || !g.dirId.equals(f.rootId))) d.g = g;
            }
            if (d.g == null) return d;
            d.settings = new Conf(f.readText(f.rootId, Screens.SETTINGS), false);
            d.own = new Conf(f.readText(f.rootId, d.g.confName()), false);
            return d;
        }, (d, err) -> {
            if (mine != token) return;
            if (d == null || d.g == null) {
                LinearLayout c = s.column();
                s.heading(c, "That game is gone");
                s.note(c, fileName + " is no longer in Droidipelago/patches" + (err != null ? " (" + err + ")" : "") + ".");
                s.button(c, "Back to Games", v -> a.showTab(MainActivity.PLAY));
                a.setScreen(s.scroll(c));
                return;
            }
            build(d, flash, bad);
        });
    }

    private void build(Data d, String flash, boolean bad) {
        Game g = d.g;
        LinearLayout c = s.column();
        Map<String, Line> sum = new LinkedHashMap<>();
        LinearLayout summary = new LinearLayout(a);
        summary.setOrientation(LinearLayout.VERTICAL);
        Runnable redraw = () -> drawSummary(summary, g, sum);
        Map<String, LinearLayout> boxes = new java.util.HashMap<>();
        boolean needsWorld = !g.gameFile || (!g.apName().isEmpty() && !Catalog.isCore(g.apName()));
        if (needsWorld) boxes.put("world", null);
        for (String k : new String[] {"rom", "tracker", "save"}) boxes.put(k, null);

        s.note(c, (g.dirId.equals(a.folder.rootId) ? "Droidipelago/" : "Droidipelago/patches/") + g.file.name);
        if (flash != null && (anchor == null || !boxes.containsKey(anchor))) s.text(c, flash, 15, bad ? Screens.BAD : Screens.ACCENT, false);
        if (a.gameRunning()) s.note(c, "A game is running now. Changes here are used the next time you start Droidipelago.");
        sum.put("file", new Line(1, (g.gameFile ? "Game file: " : "Patch file: ") + g.file.name));
        fit(c, g, sum);
        // The checklist keeps this order, whichever step finishes looking first.
        for (String k : new String[] {"room", "parts", "world", "rom", "tracker"}) sum.put(k, null);

        // ---- the room
        s.heading(c, "The room");
        roomLine(d, sum);
        s.roomForm(c, g, d.settings, d.own, () -> {
            Folder f = a.folder;
            bg(() -> {
                Data n = new Data();
                n.g = g;
                n.settings = new Conf(f.readText(f.rootId, Screens.SETTINGS), false);
                n.own = new Conf(f.readText(f.rootId, g.confName()), false);
                if (g.gameFile) g.server = nz(new Conf(f.readText(g.dirId, g.file.name), true).get("SERVER"));
                return n;
            }, (n, err) -> {
                if (n == null) return;
                roomLine(n, sum);
                redraw.run();
            });
        });

        boolean azahar = !g.gameFile && Catalog.inAzahar(g.game);
        // ---- which RetroArch (RETROARCH=, docs/RETROARCH-ANDROID.md); not for PC games
        if (azahar) {
            s.heading(c, "Emulator");
            s.note(c, g.game + " is played in Azahar, the 3DS emulator app. Install it first and switch on Enable RPC Server"
                + " in its settings (Settings > Debug). More in the player guide, README.txt: Nintendo 3DS.");
        } else if (!(g.gameFile && !g.pcGame.isEmpty())) {
            emulatorStep(section(c, boxes, "emulator"), d);
        }

        // ---- the emulator or PC game itself, when the folder does not have it (the smaller downloads)
        partsStep(section(c, boxes, "parts"), d, sum, redraw);

        // ---- the .apworld (patch files, and the game files of games that do not come with Archipelago)
        if (needsWorld) worldStep(section(c, boxes, "world"), g, sum, redraw);
        // ---- the ROM, or the PC game's own data
        if (azahar) n3dsStep(section(c, boxes, "rom"), d, sum, redraw);
        else romStep(section(c, boxes, "rom"), g, sum, redraw);
        // ---- the tracker
        trackerStep(section(c, boxes, "tracker"), g, d, sum, redraw);
        // ---- a save from elsewhere
        // (Azahar keeps a 3DS game's saves, Dream Team's included)
        if (!azahar && !Catalog.inAzahar(g.apName())) saveStep(section(c, boxes, "save"), d);

        s.heading(c, "Ready to play?");
        c.addView(summary);
        redraw.run();
        s.note(c, "To play, open the Droidipelago tile on DroidDeck's Desktop tab. It starts the game ticked under Games.");
        View.OnClickListener playNow = v -> s.saveSetting("GAME", g.file.name, () -> {
            a.showTab(MainActivity.PLAY);
            AppLinks.open(a, AppLinks.DROIDDECK, AppLinks.droidDeckPage("desktop"));
        });
        s.button(c, "\u25B6  Play it now in DroidDeck", playNow);
        s.button(c, "Play this next", v -> {
            s.saveSetting("GAME", g.file.name, () -> {
                s.toast(g.title() + " plays next");
                a.showTab(MainActivity.PLAY);
            });
        });
        s.button(c, "Done", v -> a.showTab(MainActivity.PLAY));
        ScrollView sv = s.scroll(c);
        a.setScreen(withHeader(g.title(), sv, playNow));
        keepPlace(sv, c, boxes, flash, bad);
    }

    /**
     * The game's settings under a bar that stays put while they scroll: back to the list of games on the left,
     * the game's name in the middle, play it now on the right.
     */
    private View withHeader(String title, ScrollView body, View.OnClickListener playNow) {
        LinearLayout bar = new LinearLayout(a);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setGravity(android.view.Gravity.CENTER_VERTICAL);
        bar.setBackgroundColor(Screens.PANEL);
        bar.setPadding(s.dp(10), s.dp(6), s.dp(10), s.dp(6));
        int size = s.dp(46);
        bar.addView(s.iconButton(R.drawable.ic_back, "Back to Games", v -> a.showTab(MainActivity.PLAY)),
            new LinearLayout.LayoutParams(size, size));
        TextView t = new TextView(a);
        t.setText(title);
        t.setTextSize(19);
        t.setTextColor(Screens.TEXT);
        t.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);
        t.setGravity(android.view.Gravity.CENTER);
        t.setMaxLines(2);
        t.setEllipsize(android.text.TextUtils.TruncateAt.END);
        t.setPadding(s.dp(8), 0, s.dp(8), 0);
        bar.addView(t, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        bar.addView(s.iconButton(android.R.drawable.ic_media_play, "Play it now in DroidDeck", playNow),
            new LinearLayout.LayoutParams(size, size));
        LinearLayout page = new LinearLayout(a);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setBackgroundColor(Screens.BG);
        page.addView(bar, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        page.addView(body, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        return page;
    }

    private LinearLayout section(LinearLayout c, Map<String, LinearLayout> boxes, String key) {
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        c.addView(box, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        boxes.put(key, box);
        return box;
    }

    /**
     * After something done in one step (a file picked, a pack downloaded), the screen is built again: shows what
     * happened in that step, and keeps the step where it was on the screen while the steps above it finish
     * looking (they change height), until the player scrolls.
     */
    private void keepPlace(ScrollView sv, LinearLayout c, Map<String, LinearLayout> boxes, String flash, boolean bad) {
        String key = anchor;
        anchor = null;
        LinearLayout box = key == null ? null : boxes.get(key);
        if (box == null) return;
        if (flash != null) {
            TextView t = new TextView(a);
            t.setText(flash);
            t.setTextSize(15);
            t.setTextColor(bad ? Screens.BAD : Screens.ACCENT);
            t.setPadding(0, s.dp(4), 0, s.dp(4));
            box.addView(t, Math.min(1, box.getChildCount()), new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        }
        boolean[] pin = {true};
        sv.setOnTouchListener((v, e) -> {
            pin[0] = false;
            return false;
        });
        c.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> {
            if (pin[0]) sv.post(() -> sv.scrollTo(0, Math.max(0, box.getTop() - s.dp(8))));
        });
        sv.post(() -> sv.scrollTo(0, Math.max(0, box.getTop() - s.dp(8))));
    }

    private void drawSummary(LinearLayout box, Game g, Map<String, Line> sum) {
        box.removeAllViews();
        for (Line l : sum.values()) {
            if (l == null) continue;
            String mark = l.mark > 0 ? "✓  " : l.mark == 0 ? "✗  " : "•  ";
            s.text(box, mark + l.text, 16, l.mark == 0 ? Screens.BAD : Screens.TEXT, false);
        }
    }

    /** Whether Droidipelago can play this game, from the patch file's game name. */
    private void fit(LinearLayout c, Game g, Map<String, Line> sum) {
        if (g.gameFile) return;
        String game = g.game;
        switch (Catalog.fit(game)) {
            case WORKS:
                s.note(c, game + " has been played with Droidipelago on a handheld.");
                break;
            case NOT_HERE:
                s.text(c, Catalog.whyNot(game), 15, Screens.BAD, false);
                sum.put("fit", new Line(0, game + " cannot be played with Droidipelago"));
                break;
            case CORE_UNTRIED:
                s.text(c, "Droidipelago does not play " + game + " yet: it is not one of the games that run on these"
                    + " handhelds so far (see the game list on Droidipelago's page).", 15, Screens.BAD, false);
                sum.put("fit", new Line(0, game + " does not run with Droidipelago yet"));
                break;
            case COMMUNITY:
                s.note(c, game + " is a community game, and requires an .apworld file (see below). Community games for"
                    + " emulated consoles generally work, but have not been tested.");
                sum.put("fit", new Line(-1, game + " has not been tried with Droidipelago"));
                break;
            default:
                s.text(c, "The patch file does not say which game it is for: it may be damaged. Download it from the room"
                    + " page again.", 15, Screens.BAD, false);
                sum.put("fit", new Line(0, "The patch file could not be read"));
        }
    }

    private void roomLine(Data d, Map<String, Line> sum) {
        Game g = d.g;
        String server = g.gameFile ? g.server : nz(d.own.get("SERVER"));
        if (server.isEmpty()) server = nz(d.settings.get("SERVER"));
        if (server.isEmpty() && !g.gameFile) server = g.server;
        sum.put("room", server.isEmpty() ? new Line(0, "Room address: not set (fill it in above)")
            : new Line(1, "Room: " + server + (g.slot.isEmpty() ? "" : ", slot " + g.slot)));
    }

    // ---------------------------------------------------------------- which RetroArch

    /**
     * The choice between Droidipelago's RetroArch and the RetroArch app (RETROARCH= in the game's .conf), shown only for a
     * game that runs in RetroArch, as launch.sh decides it (runtime/parts.txt), or when that cannot be told. Asked with
     * RETROARCH= left out, so a game set to the app is still recognised as a RetroArch game.
     */
    private void emulatorStep(LinearLayout box, Data d) {
        Game g = d.g;
        Folder f = a.folder;
        String patch = g.gameFile ? "" : Parts.ending(g.file.name), rom = g.gameFile ? Parts.ending(g.rom) : g.romEnding;
        bg(() -> {
            Parts.Needs n = Updates.partsHere(f).needs;
            return new String[] {
                nz(n.emulator(g.pcGame, patch, rom, setting(d, "SNES_EMULATOR"), "")),      // this game, as it is set now
                n.sni(patch, rom),                                                       // its SNES kind, or null
                n.emulator(g.pcGame, patch, rom, nz(d.settings.get("SNES_EMULATOR")), nz(d.settings.get("RETROARCH"))),
            };
        }, (r, err) -> {
            if (r == null || !box.isAttachedToWindow()) return;
            // Without runtime/parts.txt (an older Droidipelago folder), the launcher's own rule: a ROM ending .sfc or
            // .smc goes through SNI, so it is an SNES game.
            if (r[1] == null && r[0].isEmpty() && (rom.equalsIgnoreCase(".sfc") || rom.equalsIgnoreCase(".smc"))) r[1] = "snes";
            // RetroArch games (or ones the files do not tell) and SNES games; not BizHawk, PC games or other apps
            if (r[1] == null && !r[0].isEmpty() && !r[0].equals("retroarch")) return;
            s.heading(box, "Emulator");
            s.emulatorForm(box, g, r[1], r[2], d.own);
        });
    }

    // ---------------------------------------------------------------- the emulator or PC game

    private void partsStep(LinearLayout box, Data d, Map<String, Line> sum, Runnable redraw) {
        Game g = d.g;
        Folder f = a.folder;
        bg(() -> Updates.partsHere(f), (p, err) -> {
            if (p == null || p.all.isEmpty() || !box.isAttachedToWindow()) return;
            List<String> need = p.needs.of(g.pcGame, g.gameFile ? "" : Parts.ending(g.file.name),
                g.gameFile ? Parts.ending(g.rom) : g.romEnding, setting(d, "SNES_EMULATOR"), setting(d, "RETROARCH"));
            if (need == null) return;                          // not known from the file: the launcher sees to it
            List<String> missing = p.missing(need);
            if (missing.isEmpty()) return;
            String what = Parts.names(p.needs, missing), size = Release.mb(p.size(missing));
            s.heading(box, "To download");
            s.text(box, "This game needs " + what + " (" + size + "), which is not on this handheld yet. It is downloaded by"
                + " itself when you first start the game, or you can do it now.", 16, Screens.TEXT, false);
            s.button(box, "Download now", v -> a.updates.fetchParts(f, p, missing, () -> showSteps(g.file.name)));
            sum.put("parts", new Line(-1, what + ": downloaded at the first start (" + size + ")"));
            redraw.run();
        });
    }

    /** A setting as the launcher sees it for this game: its own .conf over settings.conf. */
    private static String setting(Data d, String key) {
        String v = nz(d.own.get(key));
        return v.isEmpty() ? nz(d.settings.get(key)) : v;
    }

    // ---------------------------------------------------------------- the .apworld

    private void worldStep(LinearLayout box, Game g, Map<String, Line> sum, Runnable redraw) {
        s.heading(box, "The .apworld file");
        TextView wait = s.note(box, "Looking in Droidipelago/apworlds...");
        Folder f = a.folder;
        String game = g.apName();      // the game's name in Archipelago (a game file's GAME= is "openttd")
        bg(() -> {
            String dir = f.dir("apworlds");
            if (dir == null || game.isEmpty()) return null;
            for (Folder.Entry e : f.list(dir)) {
                if (e.isDir() || !e.name.toLowerCase(Locale.ROOT).endsWith(".apworld")) continue;
                String w = worldGame(f, e);
                if (w != null && Catalog.key(w).equals(Catalog.key(game))) return e.name;
            }
            return null;
        }, (found, err) -> {
            if (!box.isAttachedToWindow()) return;
            box.removeView(wait);
            String name = g.file.name;
            if (found != null) {
                s.text(box, "Droidipelago/apworlds/" + found + " is for " + game + ".", 16, Screens.TEXT, false);
                sum.put("world", new Line(1, ".apworld: " + found));
                s.button(box, "Use another .apworld file", v -> a.pickFile((ng, uri) -> ng.worldPicked(name, uri)));
            } else if (Catalog.isCore(game) || game.isEmpty()) {
                s.note(box, game.isEmpty() ? "Only community games need one." : "Not needed: " + game
                    + " comes with Archipelago, which is part of Droidipelago.");
                sum.put("world", new Line(1, ".apworld: not needed"));
            } else {
                s.text(box, "Needed: " + game + " is a community game (not part of Archipelago itself), so Droidipelago"
                    + " needs its .apworld file, the file that teaches Archipelago the game. Get it from whoever made the"
                    + " multiworld (or from the game's own page), then choose it here. It is copied into"
                    + " Droidipelago/apworlds.", 15, Screens.BAD, false);
                sum.put("world", new Line(0, ".apworld: missing"));
                s.button(box, "Choose the .apworld file", v -> a.pickFile((ng, uri) -> ng.worldPicked(name, uri)));
            }
            redraw.run();
        });
    }

    void worldPicked(String gameFile, Uri uri) {
        act("The .apworld file", gameFile, g -> {
            String name = displayName(uri);
            if (name == null || !name.toLowerCase(Locale.ROOT).endsWith(".apworld")) {
                throw new IOException("that is not an .apworld file (its name ends in .apworld)");
            }
            String w;
            try (InputStream in = a.getContentResolver().openInputStream(uri)) {
                if (in == null) throw new IOException("the file could not be opened");
                w = worldGame(in);
            }
            String game = g.apName();
            if (w != null && !game.isEmpty() && !Catalog.key(w).equals(Catalog.key(game))) {
                throw new IOException(name + " is for " + w + ", not " + game + ". Choose the .apworld file for " + game);
            }
            Folder f = a.folder;
            String dir = f.mkdir(f.rootId, "apworlds");
            f.copyIn(uri, dir, name);
            return "Copied " + name + " into Droidipelago/apworlds.";
        });
    }

    /** The game an .apworld in the folder is for (cached), or null. */
    private String worldGame(Folder f, Folder.Entry e) {
        String key = e.id + "|" + e.size + "|" + e.modified;
        String hit = worlds.getString(key, null);
        if (hit != null) return hit.isEmpty() ? null : hit;
        String w = null;
        try (InputStream in = f.open(e)) {
            w = worldGame(in);
        } catch (IOException | RuntimeException ex) {
            return null;
        }
        worlds.edit().putString(key, w == null ? "" : w).apply();
        return w;
    }

    static String worldGame(InputStream raw) throws IOException {
        String manifest = null, init = null;
        ZipInputStream z = new ZipInputStream(raw);
        ZipEntry e;
        while ((e = z.getNextEntry()) != null) {
            if (Catalog.worldTopFile(e.getName(), "archipelago.json")) manifest = small(z);
            else if (init == null && Catalog.worldTopFile(e.getName(), "__init__.py")) init = small(z);
            if (manifest != null) break;
        }
        return Catalog.worldGame(manifest, init);
    }

    // ---------------------------------------------------------------- the ROM

    private void romStep(LinearLayout box, Game g, Map<String, Line> sum, Runnable redraw) {
        String name = g.file.name;
        String[] pc = g.gameFile ? Game.pc(g.pcGame) : null;
        if (pc != null && pc[2].isEmpty()) return;              // Meritous, APQuest, the Steam games: nothing to add
        s.heading(box, pc != null ? "The game's own files" : "The ROM");
        TextView wait = s.note(box, "Looking in Droidipelago/roms...");
        Folder f = a.folder;
        bg(() -> {
            if (pc != null) return hasInRoms(f, pc[2]) ? pc[2] : null;
            if (g.gameFile) return hasInRoms(f, g.rom) ? g.rom : null;
            if (g.baseMd5.isEmpty()) return String.join("\n", roms.withEnding(f, g.romEnding));
            return roms.inRoms(f, g);
        }, (found, err) -> {
            if (!box.isAttachedToWindow()) return;
            box.removeView(wait);
            if (pc != null) {
                String what = pc[2].endsWith("/") ? "the " + pc[2].replace("/", "") + " folder" : pc[2];
                if (found != null) {
                    s.text(box, "Droidipelago/roms has " + what + ".", 16, Screens.TEXT, false);
                    sum.put("rom", new Line(1, "Game files: " + what));
                } else {
                    s.text(box, g.game + " needs " + what + " in Droidipelago/roms. " + pc[3], 15, Screens.BAD, false);
                    sum.put("rom", new Line(0, "Game files: " + what + " missing"));
                }
                if (pc[2].endsWith("/")) {
                    s.note(box, "A folder cannot be picked here: copy it into Droidipelago/roms with a file manager.");
                } else {
                    s.button(box, found != null ? "Replace " + pc[2] : "Choose " + pc[2], v -> a.pickFile((ng, uri) -> ng.romPicked(name, uri)));
                }
            } else if (g.gameFile) {
                if (found != null) {
                    s.text(box, "Droidipelago/roms has " + found + ".", 16, Screens.TEXT, false);
                    sum.put("rom", new Line(1, "ROM: " + found));
                } else {
                    s.text(box, "The game file names " + (g.rom.isEmpty() ? "no ROM" : g.rom + ", which is not in Droidipelago/roms")
                        + ". For this game, the ROM is the one you made on the game's own website.", 15, Screens.BAD, false);
                    sum.put("rom", new Line(0, "ROM: missing"));
                }
                s.button(box, found != null ? "Use another ROM file" : "Choose the ROM file", v -> a.pickFile((ng, uri) -> ng.romPicked(name, uri)));
            } else if (g.baseMd5.isEmpty()) {
                // No checksum in the patch file: the launcher looks for the one file with the ROM's ending
                // (patch_any.py), unless the game's world names a checksum, which the app cannot read.
                String end = g.romEnding;
                java.util.List<String> alike = found == null || found.isEmpty()
                    ? java.util.Collections.emptyList() : java.util.Arrays.asList(found.split("\n"));
                if (end.isEmpty()) {
                    s.note(box, "This patch file does not say which ROM it needs. Put the game's ROM in Droidipelago/roms:"
                        + " Droidipelago checks it when the game starts.");
                    sum.put("rom", new Line(-1, "ROM: checked when the game starts"));
                } else if (alike.size() == 1) {
                    s.text(box, "Droidipelago/roms/" + alike.get(0) + " is the only " + end + " file there, so Droidipelago"
                        + " uses it.", 16, Screens.TEXT, false);
                    s.note(box, "This patch file does not name its ROM by a checksum: Droidipelago checks it when the game starts.");
                    sum.put("rom", new Line(1, "ROM: " + alike.get(0)));
                } else if (alike.isEmpty()) {
                    s.text(box, "Droidipelago/roms has no " + end + " file yet.", 16, Screens.BAD, false);
                    s.note(box, "This patch file does not name its ROM by a checksum, so Droidipelago looks for the game's "
                        + end + " file. Choose your copy of the game (a .zip is fine): the app copies it into"
                        + " Droidipelago/roms. It stays on this handheld.");
                    sum.put("rom", new Line(0, "ROM: missing"));
                } else {
                    s.text(box, "Droidipelago/roms has " + alike.size() + " " + end + " files: " + String.join(", ", alike)
                        + ".", 16, Screens.BAD, false);
                    s.note(box, "This patch file does not name its ROM by a checksum, so Droidipelago may not be able to tell"
                        + " which file is this game's ROM. If so, it says when the game starts which name to give the ROM;"
                        + " or move the other " + end + " files out of Droidipelago/roms for now.");
                    sum.put("rom", new Line(-1, "ROM: " + alike.size() + " " + end + " files, may need sorting out"));
                }
                s.button(box, alike.size() == 1 ? "Use another ROM file" : "Choose the ROM file",
                    v -> a.pickFile((ng, uri) -> ng.romPicked(name, uri)));
            } else if (found != null) {
                s.text(box, "Droidipelago/roms/" + found + " is the right ROM.", 16, Screens.TEXT, false);
                sum.put("rom", new Line(1, "ROM: " + found));
            } else {
                s.text(box, "Droidipelago/roms does not have it yet.", 16, Screens.BAD, false);
                s.note(box, "The patch file names the ROM by its checksum (MD5): " + String.join(" or ", g.baseMd5) + ". Choose"
                    + " your copy of the game (a .zip is fine): the app checks it and copies it into Droidipelago/roms. It"
                    + " stays on this handheld.");
                sum.put("rom", new Line(0, "ROM: missing"));
                s.button(box, "Choose the ROM file", v -> a.pickFile((ng, uri) -> ng.romPicked(name, uri)));
            }
            redraw.run();
        });
    }

    /** The player's own 3DS game, which Azahar plays: in Droidipelago/roms, or the folder N3DS_FOLDER names. */
    private void n3dsStep(LinearLayout box, Data d, Map<String, Line> sum, Runnable redraw) {
        Game g = d.g;
        s.heading(box, "The game");
        TextView wait = s.note(box, "Looking in Droidipelago/roms...");
        Folder f = a.folder;
        String elsewhere = setting(d, "N3DS_FOLDER");
        bg(() -> roms.n3ds(f), (found, err) -> {
            if (!box.isAttachedToWindow()) return;
            box.removeView(wait);
            String kind = "your own copy of the game, as a decrypted .3ds or .cci file";
            if (!elsewhere.isEmpty()) {
                s.text(box, "Droidipelago looks for " + kind + ", in " + elsewhere + " (Folder with your 3DS games, in"
                    + " Settings) when the game starts.", 16, Screens.TEXT, false);
                sum.put("rom", new Line(-1, "Game: looked for in " + elsewhere + " when it starts"));
            } else if (found != null && !found.isEmpty()) {
                s.text(box, "Droidipelago/roms has " + String.join(", ", found) + ". Droidipelago checks when the game starts"
                    + " whether it is the right one.", 16, Screens.TEXT, false);
                sum.put("rom", new Line(-1, "Game: checked when it starts"));
            } else {
                s.text(box, "Droidipelago/roms has no 3DS game yet.", 16, Screens.BAD, false);
                s.note(box, "Needed: " + kind + ". If it is in a folder Azahar already lists, leave it there and name that"
                    + " folder in Settings (Folder with your 3DS games). Or copy it into Droidipelago/roms with a file manager"
                    + " and choose that folder in Azahar.");
                sum.put("rom", new Line(0, "Game: missing"));
            }
            redraw.run();
        });
    }

    void romPicked(String gameFile, Uri uri) {
        act("The ROM", gameFile, g -> {
            Folder f = a.folder;
            String name = displayName(uri);
            if (name == null) throw new IOException("the file has no name");
            String[] pc = g.gameFile ? Game.pc(g.pcGame) : null;
            if (pc != null) {
                // Copied under the name the launcher looks for (any case), replacing an older copy.
                String want = pc[2];
                String there = inRomsName(f, want);
                Roms.copyIn(a, f, uri, there != null ? there : want, true);
                return "Copied " + name + " into Droidipelago/roms as " + (there != null ? there : want) + ".";
            }
            if (!g.gameFile && !g.baseMd5.isEmpty()) {
                Set<String> got;
                try (InputStream in = a.getContentResolver().openInputStream(uri)) {
                    if (in == null) throw new IOException("the file could not be opened");
                    got = Roms.digests(in, name);
                }
                if (got.isEmpty()) throw new IOException(name + " could not be read");
                if (!RomMatch.matches(got, g.baseMd5)) {
                    throw new IOException(name + " is not the ROM this game needs: its checksum (MD5) is "
                        + got.iterator().next() + ", and the patch file names " + String.join(" or ", g.baseMd5)
                        + ". It has to be the exact version the game's setup guide names");
                }
                return "Checked and copied: Droidipelago/roms/" + Roms.copyIn(a, f, uri, name, false) + ".";
            }
            String copied = Roms.copyIn(a, f, uri, name, false);
            if (g.gameFile) {
                Conf conf = new Conf(f.readText(g.dirId, g.file.name), true);
                conf.set("ROM", copied);
                f.writeText(g.dirId, g.file.name, conf.text());
                return "Copied into Droidipelago/roms as " + copied + "; the game file now names it.";
            }
            String end = g.romEnding;
            String low = name.toLowerCase(java.util.Locale.ROOT);
            if (!end.isEmpty() && !low.endsWith(end) && !low.endsWith(".zip")) {
                return "Copied into Droidipelago/roms as " + copied + ". This game's ROM is usually a " + end
                    + " file: check that it is the right one.";
            }
            return "Copied into Droidipelago/roms as " + copied + ".";
        });
    }

    private static boolean hasInRoms(Folder f, String want) {
        return !want.isEmpty() && inRomsName(f, want) != null;
    }

    /** The name a file (or "Folder/") has in Droidipelago/roms in any case, as the launcher finds it; null if none. */
    private static String inRomsName(Folder f, String want) {
        String dir = f.dir("roms");
        if (dir == null) return null;
        boolean folder = want.endsWith("/");
        String w = folder ? want.substring(0, want.length() - 1) : want;
        for (Folder.Entry e : f.list(dir)) {
            if (e.name.equalsIgnoreCase(w) && e.isDir() == folder) return e.name;
            // VVVVVV's data.zip may also be in roms/VVVVVV
            if (!folder && e.isDir() && e.name.equalsIgnoreCase("VVVVVV") && w.equalsIgnoreCase("data.zip")) {
                for (Folder.Entry x : f.list(e.id)) if (x.name.equalsIgnoreCase(w)) return e.name + "/" + x.name;
            }
        }
        return null;
    }

    // ---------------------------------------------------------------- the tracker

    private static final class Pack {
        final String file, uid, game;
        Pack(String file, String uid, String game) { this.file = file; this.uid = uid; this.game = game; }
    }

    private static final class TrackerData {
        List<JSONObject> known = new ArrayList<>();
        List<Pack> packs = new ArrayList<>();
        Conf settings, own;
    }

    private void trackerStep(LinearLayout box, Game g, Data d, Map<String, Line> sum, Runnable redraw) {
        s.heading(box, "The tracker");
        TextView wait = s.note(box, "Looking in Droidipelago/trackers...");
        Folder f = a.folder;
        String game = g.apName();
        bg(() -> {
            TrackerData t = new TrackerData();
            t.known = knownPacks(game);
            t.settings = d.settings;
            t.own = d.own;
            String dir = f.dir("trackers");
            if (dir != null) {
                for (Folder.Entry e : f.list(dir)) {
                    Pack p = readPack(f, e);
                    if (p != null) t.packs.add(p);
                }
            }
            return t;
        }, (t, err) -> {
            if (!box.isAttachedToWindow() || t == null) return;
            box.removeView(wait);
            buildTracker(box, g, game, t, sum);
            redraw.run();
        });
    }

    private void buildTracker(LinearLayout box, Game g, String game, TrackerData t, Map<String, Line> sum) {
        String name = g.file.name;
        if ("0".equals(t.settings.get("TRACKER"))) {
            s.note(box, "The tracker is turned off for every game (Settings, \"Tracker\").");
            sum.put("tracker", new Line(-1, "Tracker: off (Settings)"));
            return;
        }
        s.note(box, "A map and item tracker (PopTracker) for the Tracker button on the game's page, already connected to"
            + " your room and slot.");
        boolean off = "0".equals(t.own.get("TRACKER"));
        Switch sw = new Switch(a);
        sw.setText("Tracker for this game");
        sw.setTextColor(Screens.TEXT);
        sw.setTextSize(17);
        sw.setChecked(!off);
        sw.setOnCheckedChangeListener((b, on) -> {
            anchor = "tracker";
            gameConf(g, "TRACKER", on ? null : "0", () -> showSteps(name, on ? "The tracker is on for this game." : "The tracker is off for this game.", false));
        });
        box.addView(sw);
        if (off) {
            sum.put("tracker", new Line(-1, "Tracker: off for this game"));
            return;
        }
        java.util.Set<String> uids = new java.util.HashSet<>();
        for (JSONObject k : t.known) if (!k.optString("uid").isEmpty()) uids.add(k.optString("uid"));
        String chosen = nz(t.own.get("TRACKER_PACK"));
        Pack named = null;
        for (Pack p : t.packs) {
            if (!chosen.isEmpty() && (p.file.equalsIgnoreCase(chosen) || p.file.equalsIgnoreCase(chosen + ".zip"))) named = p;
        }
        Pack match = null;
        for (Pack p : t.packs) if (uids.contains(p.uid) || (!game.isEmpty() && Catalog.sameGame(p.game, game))) match = p;
        if (!chosen.isEmpty()) {
            if (named != null) {
                s.text(box, "Uses " + named.file + ", chosen for this game.", 16, Screens.TEXT, false);
                sum.put("tracker", new Line(1, "Tracker: " + named.file));
            } else {
                s.text(box, "This game is set to use " + chosen + ", which is not in Droidipelago/trackers.", 15, Screens.BAD, false);
                sum.put("tracker", new Line(0, "Tracker: " + chosen + " missing"));
            }
            s.button(box, "Let Droidipelago choose the pack", v -> {
                anchor = "tracker";
                gameConf(g, "TRACKER_PACK", null, () -> showSteps(name, "Droidipelago chooses the tracker pack by itself again.", false));
            });
        } else if (match != null) {
            s.text(box, "Droidipelago/trackers/" + match.file + " tracks this game.", 16, Screens.TEXT, false);
            sum.put("tracker", new Line(1, "Tracker: " + match.file));
        } else if (!t.known.isEmpty()) {
            JSONObject k = t.known.get(0);
            String repo = k.optString("repo");
            String mode = Net.downloadMode(t.settings.get("TRACKER_DOWNLOAD"));
            boolean auto = !mode.equals("never");
            s.note(box, "A pack is known for " + game + ": github.com/" + repo + ". " + (auto
                ? "Droidipelago downloads it the first time you open the tracker; or download it now."
                : "Downloading it by itself is turned off in settings.conf (TRACKER_DOWNLOAD=0): download it now, or add one of your own."));
            sum.put("tracker", auto ? new Line(1, "Tracker: github.com/" + repo + ", downloaded when first opened")
                : new Line(-1, "Tracker: none yet"));
            s.button(box, "Download it now", v -> downloadPack(name, k, mode.equals("latest")));
            s.button(box, "Open its page", v -> a.openOutside(Uri.parse("https://github.com/" + repo)));
        } else {
            s.note(box, game.isEmpty() ? "With exactly one pack in Droidipelago/trackers, Droidipelago uses that one."
                : "No PopTracker pack is known for " + game + ". If you have one, add it here.");
            sum.put("tracker", new Line(-1, "Tracker: none"));
        }
        s.button(box, "Use a pack file of my own", v -> a.pickFile((ng, uri) -> ng.trackerPicked(name, uri)));
    }

    void trackerPicked(String gameFile, Uri uri) {
        act("The tracker", gameFile, g -> {
            String name = displayName(uri);
            if (name == null || !name.toLowerCase(Locale.ROOT).endsWith(".zip")) {
                throw new IOException("that is not a PopTracker pack (a .zip file from the pack's download page)");
            }
            Pack p;
            try (InputStream in = a.getContentResolver().openInputStream(uri)) {
                if (in == null) throw new IOException("the file could not be opened");
                p = packOf(name, in);
            }
            if (p == null) throw new IOException(name + " is not a PopTracker pack (no manifest.json with a package_uid in it)");
            Folder f = a.folder;
            String dir = f.mkdir(f.rootId, "trackers");
            f.copyIn(uri, dir, name);
            writeGameConf(f, g, "TRACKER_PACK", name);
            return "Copied " + name + " into Droidipelago/trackers; this game uses it.";
        });
    }

    /**
     * As ap_tracker.download_pack: the exact file tracker_packs.json pins, which must match its sha256 (a pack is
     * code PopTracker runs); with TRACKER_DOWNLOAD=latest, the latest release's zip instead (the one the list
     * names, else the first). Either way it must be a pack with the listed package_uid.
     */
    private void downloadPack(String gameFile, JSONObject k, boolean latest) {
        String repo = k.optString("repo");
        act("The tracker", "Downloading the pack from github.com/" + repo + "...", gameFile, g -> {
            if (!repo.matches("[\\w.-]+/[\\w.-]+")) throw new IOException("the pack's address is not valid");
            String url = null, tag, sha = null;
            if (!latest) {
                url = Net.packUrl(repo, k.optString("tag"), k.optString("asset"), k.optString("commit"));
                sha = k.optString("sha256", "").toLowerCase(Locale.ROOT);
                tag = k.optString("tag", "latest");
                if (url == null || sha.isEmpty()) {
                    throw new IOException(repo + ": no checked version of this pack is known (TRACKER_DOWNLOAD=latest in"
                        + " settings.conf fetches its newest release)");
                }
            } else {
                JSONObject rel = new JSONObject(Net.get("https://api.github.com/repos/" + repo + "/releases/latest",
                    "application/vnd.github+json", 1 << 20));
                JSONArray assets = rel.optJSONArray("assets");
                if (assets != null) {
                    for (int i = 0; i < assets.length(); i++) {
                        JSONObject x = assets.getJSONObject(i);
                        String n = x.optString("name");
                        if (!n.toLowerCase(Locale.ROOT).endsWith(".zip")) continue;
                        if (url == null || n.equals(k.optString("asset"))) url = x.optString("browser_download_url");
                        if (n.equals(k.optString("asset"))) break;
                    }
                }
                if (url == null) url = rel.optString("zipball_url", null);
                if (url == null || !url.startsWith("https://")) throw new IOException(repo + ": its latest release has nothing to download");
                tag = rel.optString("tag_name", "latest");
            }
            String name = repo.replace('/', '_') + "-" + tag.replaceAll("[^\\w.-]", "_") + ".zip";
            File tmp = new File(a.getCacheDir(), "pack.zip");
            try (FileOutputStream out = new FileOutputStream(tmp)) {
                Net.download(url, out, 600L << 20);
            }
            try {
                if (sha != null && !sha.equals(Net.sha256(tmp))) {
                    throw new IOException(repo + ": the file at " + url + " is not the one that was checked (its sha256"
                        + " differs), so it was not used. TRACKER_DOWNLOAD=latest in settings.conf takes it anyway.");
                }
                Pack p;
                try (InputStream in = new FileInputStream(tmp)) {
                    p = packOf(name, in);
                }
                if (p == null) throw new IOException(repo + ": the download is not a PopTracker pack");
                String uid = k.optString("uid");
                if (!uid.isEmpty() && !uid.equals(p.uid)) {
                    throw new IOException(repo + ": the download is the pack " + p.uid + ", not " + uid + ", so it was not used");
                }
                Folder f = a.folder;
                String dir = f.mkdir(f.rootId, "trackers");
                try (InputStream in = new FileInputStream(tmp)) {
                    f.writeWhole(dir, name, in, new byte[1 << 16]);
                }
            } finally {
                //noinspection ResultOfMethodCallIgnored
                tmp.delete();
            }
            return "Downloaded " + name + " into Droidipelago/trackers.";
        });
    }

    /** Packs known for a game (tracker_packs.json, shipped in the app), the setup guides' first, as ap_tracker.py. */
    private List<JSONObject> knownPacks(String game) {
        List<JSONObject> out = new ArrayList<>();
        if (game.isEmpty()) return out;
        synchronized (NewGame.class) {
            if (known == null) {
                known = new ArrayList<>();
                try (InputStream in = a.getAssets().open("tracker_packs.json")) {
                    JSONArray p = new JSONObject(new String(RemoteZip.readAll(in, 4 << 20), StandardCharsets.UTF_8)).getJSONArray("packs");
                    for (int i = 0; i < p.length(); i++) known.add(p.getJSONObject(i));
                } catch (IOException | org.json.JSONException e) {
                    // no list: no known packs
                }
            }
        }
        for (JSONObject k : known) if (game.equals(k.optString("game"))) out.add(k);
        out.sort((x, y) -> {
            int gx = x.optString("source").contains("guide") ? 0 : 1, gy = y.optString("source").contains("guide") ? 0 : 1;
            if (gx != gy) return gx - gy;
            return (x.optString("source").contains("packlist") ? 0 : 1) - (y.optString("source").contains("packlist") ? 0 : 1);
        });
        return out;
    }

    /** A pack in Droidipelago/trackers: a .zip, or a folder with manifest.json at its top or one folder down. */
    private Pack readPack(Folder f, Folder.Entry e) {
        if (e.name.startsWith(".")) return null;
        try {
            if (e.isDir()) {
                for (Folder.Entry x : f.list(e.id)) {
                    String m = null;
                    if (!x.isDir() && x.name.equals("manifest.json")) m = f.readText(e.id, x.name);
                    else if (x.isDir()) m = f.readText(x.id, "manifest.json");
                    Pack p = m == null ? null : pack(e.name, m);
                    if (p != null) return p;
                }
                return null;
            }
            if (!e.name.toLowerCase(Locale.ROOT).endsWith(".zip")) return null;
            try (InputStream in = f.open(e)) {
                return packOf(e.name, in);
            }
        } catch (IOException | RuntimeException ex) {
            return null;
        }
    }

    /** A pack zip's manifest.json (at its top or one folder down, the shallowest). */
    private static Pack packOf(String file, InputStream raw) throws IOException {
        ZipInputStream z = new ZipInputStream(raw);
        ZipEntry e;
        String best = null;
        int depth = 9;
        while ((e = z.getNextEntry()) != null) {
            String n = e.getName();
            int d = n.length() - n.replace("/", "").length();
            if (n.endsWith("manifest.json") && (n.equals("manifest.json") || n.endsWith("/manifest.json")) && d <= 1 && d < depth) {
                best = small(z);
                depth = d;
                if (d == 0) break;
            }
        }
        return best == null ? null : pack(file, best);
    }

    /** Packs are read by a lenient parser: // comments and trailing commas are allowed (as ap_tracker.py). */
    private static Pack pack(String file, String manifest) {
        String text = manifest.replace("﻿", "").replaceAll("(?m)^\\s*//.*$", "").replaceAll(",(\\s*[}\\]])", "$1");
        try {
            JSONObject m = new JSONObject(text);
            String uid = m.optString("package_uid");
            return uid.isEmpty() ? null : new Pack(file, uid, m.optString("game_name"));
        } catch (org.json.JSONException ex) {
            return null;
        }
    }

    // ---------------------------------------------------------------- a save from elsewhere

    private void saveStep(LinearLayout box, Data d) {
        Game g = d.g;
        Folder f = a.folder;
        String folder = g.saveName();
        bg(() -> {
            // Droidipelago/saves has copies of the saves of the emulators in Droidipelago only (launch.sh, savesync):
            // a PC or Steam game and a game in another emulator app keep their own.
            Updates.PartsHere p = Updates.partsHere(f);
            String emu = p.needs.emulator(g.pcGame, g.gameFile ? "" : Parts.ending(g.file.name),
                g.gameFile ? Parts.ending(g.rom) : g.romEnding, setting(d, "SNES_EMULATOR"), setting(d, "RETROARCH"));
            if (emu != null && !emu.equals("bizhawk") && !emu.equals("retroarch") && !emu.equals("snes9x")) return emu;
            return "";
        }, (emu, err) -> {
            if (!box.isAttachedToWindow()) return;
            if (emu == null || emu.isEmpty()) {         // one of Droidipelago's emulators, or not known: as before
                saveStepHere(box, g, f, folder);
                return;
            }
            s.heading(box, "Saves");
            s.note(box, emu.equals("pcgame") ? "This game keeps its own saves (not in Droidipelago/saves), so there is"
                + " nothing to bring in here."
                : emu.equals("retroarch-app") ? "This game is played in the RetroArch app, which keeps its saves."
                : "This game is played in another emulator app, which keeps its saves.");
        });
    }

    private void saveStepHere(LinearLayout box, Game g, Folder f, String folder) {
        s.heading(box, "A save from elsewhere (optional)");
        s.note(box, "Only to carry on a game you started somewhere else: in an emulator on a PC, say.");
        TextView wait = s.note(box, "Looking in Droidipelago/saves...");
        bg(() -> {
            String saves = f.dir("saves");
            Folder.Entry mine = saves == null ? null : f.child(saves, folder);
            if (mine == null || !mine.isDir()) return null;
            List<String> names = new ArrayList<>();
            for (Folder.Entry e : f.list(mine.id)) if (!e.isDir()) names.add(e.name);
            return Catalog.batterySave(names);
        }, (save, err) -> {
            if (!box.isAttachedToWindow()) return;
            box.removeView(wait);
            if (save == null) {
                s.note(box, "This game has no save in Droidipelago/saves yet. Start it once and save in the game; then come"
                    + " back here to put your own save in its place.");
                return;
            }
            s.note(box, "This game's save is Droidipelago/saves/" + folder + "/" + save + ". Quit the game first, then choose"
                + " your save file: it takes that file's name and place, and the one there now is kept as " + save + ".bak."
                + " Droidipelago brings it into the game the next time it starts.");
            String name = g.file.name;
            s.button(box, "Replace it with my save file", v -> a.pickFile((ng, uri) -> ng.savePicked(name, uri)));
        });
    }

    void savePicked(String gameFile, Uri uri) {
        act("The save", gameFile, g -> {
            if (a.gameRunning()) throw new IOException("a game is running: quit it first, then bring the save in");
            Folder f = a.folder;
            String saves = f.dir("saves");
            Folder.Entry dir = saves == null ? null : f.child(saves, g.saveName());
            if (dir == null) throw new IOException("the game's save folder is gone");
            List<String> names = new ArrayList<>();
            for (Folder.Entry e : f.list(dir.id)) if (!e.isDir()) names.add(e.name);
            String save = Catalog.batterySave(names);
            if (save == null) throw new IOException("the game has no save to replace yet");
            if (f.isSame(uri, dir.id, save)) throw new IOException("that is the save already there; choose the save file you want to bring in");
            // The new save is copied in whole first (as .part, which the launcher's save copying skips); only then
            // does the old one move aside, to .bak, or with the time in its name if an earlier .bak is there, so
            // no save is ever lost.
            String part = save + ".part";
            try (InputStream in = a.getContentResolver().openInputStream(uri)) {
                if (in == null) throw new IOException("the file could not be opened");
                f.writePart(dir.id, part, in, new byte[1 << 16]);
            }
            String keep = save + ".bak";
            if (f.child(dir.id, keep) != null) {
                keep = save + "." + new java.text.SimpleDateFormat("yyyyMMdd-HHmmss", Locale.ROOT).format(new java.util.Date()) + ".bak";
            }
            f.replace(dir.id, save, keep);
            f.replace(dir.id, part, save);
            return "Your save is now Droidipelago/saves/" + g.saveName() + "/" + save + " (the old one is " + keep + ").";
        });
    }

    // ---------------------------------------------------------------- helpers

    /** Changes one line of the game's own .conf (read after settings.conf, for this game only). */
    private static void writeGameConf(Folder f, Game g, String key, String value) throws IOException {
        Conf c = new Conf(f.readText(f.rootId, g.confName()), false);
        c.set(key, value);
        f.writeText(f.rootId, g.confName(), c.text());
    }

    /** writeGameConf off the main thread; {@code saved} runs on the main thread once it is written. */
    private void gameConf(Game g, String key, String value, Runnable saved) {
        Folder f = a.folder;
        if (f == null) return;
        s.background(() -> {
            try {
                writeGameConf(f, g, key, value);
                a.ui(saved);
            } catch (IOException | RuntimeException e) {
                s.toast("Could not save " + g.confName() + ": " + e.getMessage());
            }
        });
    }

    private interface Work {
        String run(Game g) throws Exception;
    }

    private void act(String title, String gameFile, Work work) {
        act(title, "Working...", gameFile, work);
    }

    /** Does something for a game off the main thread, then shows its steps again with what happened. */
    private void act(String title, String doing, String gameFile, Work work) {
        token++;
        anchor = title.startsWith("The .apworld") ? "world" : title.equals("The ROM") ? "rom"
            : title.equals("The tracker") ? "tracker" : title.equals("The save") ? "save" : null;
        busy(title, doing);
        Folder f = a.folder;
        bg(() -> {
            Game g = null;
            for (Game x : Game.scan(f)) if (x.file.name.equals(gameFile)) g = x;
            if (g == null) throw new IOException(gameFile + " is no longer in Droidipelago/patches");
            return work.run(g);
        }, (msg, err) -> {
            if (err != null) showSteps(gameFile, "Could not do it: " + err + ".", true);
            else showSteps(gameFile, msg, false);
        });
    }

    private void busy(String title, String doing) {
        LinearLayout c = s.column();
        if (!title.isEmpty()) s.heading(c, title);
        s.note(c, doing);
        a.setScreen(s.scroll(c));
    }

    private interface Done<T> {
        void accept(T result, String error);
    }

    /** Runs {@code work} off the main thread; {@code done} gets its result, or the reason it failed. */
    private <T> void bg(Callable<T> work, Done<T> done) {
        new Thread(() -> {
            T r = null;
            String err = null;
            try {
                r = work.call();
            } catch (Exception e) {
                err = e.getMessage() != null ? e.getMessage() : e.toString();
            }
            T x = r;
            String m = err;
            a.ui(() -> done.accept(x, m));
        }, "droidipelago-newgame").start();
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
                new JSONObject(small(z));
                return true;
            }
        } catch (IOException | RuntimeException | org.json.JSONException e) {
            return false;
        }
        return false;
    }

    /** The rest of a zip member as text, up to 1 MB. */
    private static String small(InputStream z) throws IOException {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int n;
        while ((n = z.read(buf)) > 0 && b.size() < 1 << 20) b.write(buf, 0, n);
        return b.toString(StandardCharsets.UTF_8.name());
    }

    private static String nz(String v) {
        return v == null ? "" : v.trim();
    }
}
