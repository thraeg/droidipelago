package org.droidipelago.companion;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.zip.CRC32;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/**
 * Tests of the companion's parts that need no Android: reading a zip in pieces, planning an update, and ROM
 * checksums, plus rules about the app's manifest and sources that keep it safe. Run by tools/test-companion.sh on
 * a PC, from the repository's top folder. Arguments: [zip64 test file] [--net].
 */
public class UnitTests {
    static int failed, passed;

    static void check(boolean ok, String what) {
        if (ok) passed++;
        else { failed++; System.out.println("FAIL: " + what); }
    }

    public static void main(String[] args) throws Exception {
        File dir = new File(System.getProperty("java.io.tmpdir"), "companion-tests-" + System.nanoTime());
        dir.mkdirs();
        remoteZip(dir);
        damaged(dir);
        resume(dir);
        for (String a : args) if (!a.startsWith("--")) zip64(a);
        plan();
        parts();
        romMatch();
        catalog();
        conf();
        places();
        trackerPacks(dir);
        manifest();
        arrival();
        signed();
        worker();
        screenGone();
        if (Arrays.asList(args).contains("--net")) net();
        System.out.println(passed + " passed, " + failed + " failed");
        System.exit(failed == 0 ? 0 : 1);
    }

    // ---------------------------------------------------------------- RemoteZip

    static Map<String, byte[]> sample() {
        Map<String, byte[]> m = new HashMap<>();
        Random r = new Random(1);
        byte[] big = new byte[3 << 20];
        r.nextBytes(big);
        m.put("Droidipelago/runtime/python-0123456789abcdef.tar.gz", big);
        m.put("Droidipelago/Droidipelago.sh", "#!/bin/bash\necho hi\n".getBytes(StandardCharsets.UTF_8));
        byte[] text = new byte[200000];
        Arrays.fill(text, (byte) 'a');
        m.put("Droidipelago/README.txt", text);
        m.put("Droidipelago/empty.txt", new byte[0]);
        return m;
    }

    static File writeZip(File dir, Map<String, byte[]> files) throws IOException {
        File f = new File(dir, "t.zip");
        try (ZipOutputStream z = new ZipOutputStream(new FileOutputStream(f))) {
            z.putNextEntry(new ZipEntry("Droidipelago/"));
            z.closeEntry();
            for (Map.Entry<String, byte[]> e : files.entrySet()) {
                ZipEntry ze = new ZipEntry(e.getKey());
                if (e.getKey().endsWith(".tar.gz")) {           // stored, like the layer archives
                    ze.setMethod(ZipEntry.STORED);
                    ze.setSize(e.getValue().length);
                    CRC32 c = new CRC32();
                    c.update(e.getValue());
                    ze.setCrc(c.getValue());
                }
                z.putNextEntry(ze);
                z.write(e.getValue());
                z.closeEntry();
            }
        }
        return f;
    }

    static void remoteZip(File dir) throws IOException {
        Map<String, byte[]> files = sample();
        File f = writeZip(dir, files);
        RemoteZip z = RemoteZip.read(new RemoteZip.LocalFile(f.getPath()));
        check(z.entries.size() == files.size() + 1, "entry count " + z.entries.size());
        for (RemoteZip.Entry e : z.entries) {
            if (e.isDir()) continue;
            byte[] got;
            try (InputStream in = z.open(e)) {
                got = RemoteZip.readAll(in, 64 << 20);
            }
            check(Arrays.equals(got, files.get(e.name)), "content of " + e.name);
        }
    }

    static void damaged(File dir) throws IOException {
        Map<String, byte[]> files = sample();
        File f = writeZip(dir, files);
        RemoteZip z = RemoteZip.read(new RemoteZip.LocalFile(f.getPath()));
        RemoteZip.Entry big = null;
        for (RemoteZip.Entry e : z.entries) if (e.name.endsWith(".tar.gz")) big = e;
        try (RandomAccessFile raf = new RandomAccessFile(f, "rw")) {
            raf.seek(big.local + 30 + big.nameLen + 1000);         // flip a byte of the stored data
            int b = raf.read();
            raf.seek(big.local + 30 + big.nameLen + 1000);
            raf.write(b ^ 0xff);
        }
        boolean threw = false;
        try (InputStream in = z.open(big)) {
            RemoteZip.readAll(in, 64 << 20);
        } catch (IOException e) {
            threw = e.getMessage().contains("damaged");
        }
        check(threw, "a damaged entry is refused");
    }

    /** Carrying on with a stored file from part way, with the CRC of the part already there. */
    static void resume(File dir) throws IOException {
        Map<String, byte[]> files = sample();
        File f = writeZip(dir, files);
        RemoteZip z = RemoteZip.read(new RemoteZip.LocalFile(f.getPath()));
        RemoteZip.Entry big = null;
        for (RemoteZip.Entry e : z.entries) if (e.name.endsWith(".tar.gz")) big = e;
        byte[] all = files.get(big.name);
        int have = 1234567;
        CRC32 crc = new CRC32();
        crc.update(all, 0, have);
        byte[] rest;
        try (InputStream in = z.open(big, have, crc)) {
            rest = RemoteZip.readAll(in, 64 << 20);
        }
        check(Arrays.equals(rest, Arrays.copyOfRange(all, have, all.length)), "resumed rest");
        CRC32 wrong = new CRC32();
        wrong.update(new byte[have]);
        boolean threw = false;
        try (InputStream in = z.open(big, have, wrong)) {
            RemoteZip.readAll(in, 64 << 20);
        } catch (IOException e) {
            threw = true;
        }
        check(threw, "a damaged part is caught when carrying on");
    }

    /** A zip written by Python with zip64 records (tools/test-companion.sh makes it). */
    static void zip64(String path) throws IOException {
        RemoteZip z = RemoteZip.read(new RemoteZip.LocalFile(path));
        int seen = 0;
        for (RemoteZip.Entry e : z.entries) {
            try (InputStream in = z.open(e)) {
                byte[] got = RemoteZip.readAll(in, 64 << 20);
                check(got.length == e.size, "zip64 entry size " + e.name);
                seen++;
            }
        }
        check(seen >= 2, "zip64 entries read: " + seen);
    }

    // ---------------------------------------------------------------- Release

    static RemoteZip.Entry entry(String name, long size) {
        return new RemoteZip.Entry(name, 0, 0, size, size, 0, 0644, name.length(), 0);
    }

    static void plan() {
        String have = "# comment\npython aaaa python-aaaaaaaaaaaaaaaa.tar.gz 100\nlauncher bbbb launcher-bbbb.tar.gz 50\n";
        String want = "python aaaa python-aaaaaaaaaaaaaaaa.tar.gz 100\nlauncher cccc launcher-cccccccccccccccc.tar.gz 60\nhelpers dddd helpers-dddddddddddddddd.tar.gz 70\n";
        List<String> ch = Release.changed(Release.layers(have), Release.layers(want));
        check(ch.equals(Arrays.asList("launcher", "helpers")), "changed layers " + ch);
        check(Release.size(Release.layers(want), ch) == 130, "changed size");
        check(Release.changed(Release.layers(null), Release.layers(want)).size() == 3, "no layers.txt: all changed");

        List<RemoteZip.Entry> es = new ArrayList<>();
        es.add(entry("Droidipelago/", 0));
        es.add(entry("Droidipelago/Droidipelago.sh", 7000));
        es.add(entry("Droidipelago/runtime/layers.txt", 400));
        es.add(entry("Droidipelago/README.txt", 20000));
        es.add(entry("Droidipelago/runtime/python-aaaaaaaaaaaaaaaa.tar.gz", 80 << 20));
        es.add(entry("Droidipelago/runtime/helpers-dddddddddddddddd.tar.gz", 40 << 20));
        es.add(entry("Droidipelago/runtime/launcher-cccccccccccccccc.tar.gz", 90000));      // a small layer
        es.add(entry("Droidipelago/runtime/retroarch-eeeeeeeeeeeeeeee.tar.gz", 90000));     // a small layer already there
        es.add(entry("Droidipelago/../evil", 10));
        Map<String, Long> existing = new HashMap<>();
        existing.put("runtime/python-aaaaaaaaaaaaaaaa.tar.gz", 80L << 20);   // already there: skipped
        existing.put("runtime/helpers-dddddddddddddddd.tar.gz", 1L << 20);   // a download that stopped: fetched again
        existing.put("README.txt", 20000L);
        existing.put("runtime/retroarch-eeeeeeeeeeeeeeee.tar.gz", 90000L);                      // small files are always written
        List<RemoteZip.Entry> p = Release.plan(es, path -> existing.getOrDefault(path, -1L));
        List<String> names = new ArrayList<>();
        for (RemoteZip.Entry e : p) names.add(Release.rel(e.name));
        check(names.equals(Arrays.asList("runtime/helpers-dddddddddddddddd.tar.gz", "runtime/launcher-cccccccccccccccc.tar.gz", "README.txt",
            "Droidipelago.sh", "runtime/layers.txt")), "plan order " + names);
        check("0123456789abcdef".equals(Release.layerId("python-0123456789abcdef.tar.gz")), "layer id");
        check(Release.layerId("payload.tar.gz") == null, "not a layer");
    }

    // ---------------------------------------------------------------- Parts

    static void parts() throws IOException {
        String sha = new String(new char[64]).replace('\0', 'a');
        String layers = "# comment\npython aaaaaaaaaaaaaaaa python-aaaaaaaaaaaaaaaa.tar.gz 100\n"
            + "bizhawk bbbbbbbbbbbbbbbb bizhawk-bbbbbbbbbbbbbbbb.tar.gz 60 emulator " + sha + "\n"
            + "pcgames cccccccccccccccc pcgames-cccccccccccccccc.tar.gz 5 game " + sha + "\n"
            + "apdoom dddddddddddddddd apdoom-dddddddddddddddd.tar.gz 3 game " + sha + "\n"
            + "meritous eeeeeeeeeeeeeeee meritous-eeeeeeeeeeeeeeee.tar.gz 2 game " + sha + "\n";
        // an older app reads only the four-field lines: the parts are then neither "changed" nor missing
        check(Release.layers(layers).keySet().equals(Set.of("python")), "optional layers are not among the plain ones");
        Map<String, Parts.Part> p = Parts.optional(layers);
        check(new ArrayList<>(p.keySet()).equals(Arrays.asList("bizhawk", "pcgames", "apdoom", "meritous")), "optional parts " + p.keySet());
        check(Parts.ofKinds(p, Parts.EMULATOR).equals(Set.of("bizhawk")), "emulators");
        check(Parts.size(p, p.keySet()) == 70, "size of all parts");
        check(Parts.before("python a b 1\n") && !Parts.before(layers) && !Parts.before(null), "a folder from before the parts");
        check(Parts.inFolder(Arrays.asList("bizhawk-0123456789abcdef.tar.gz", "layers.txt", "payload.tar.gz")).equals(Set.of("bizhawk")), "parts in a folder");
        check(Parts.removeWith("apdoom", p, Set.of("pcgames", "apdoom", "meritous")).equals(Arrays.asList("apdoom")), "shared files stay");
        check(Parts.removeWith("apdoom", p, Set.of("pcgames", "apdoom", "bizhawk")).equals(Arrays.asList("apdoom", "pcgames")), "shared files go with the last PC game");

        List<RemoteZip.Entry> es = new ArrayList<>();
        es.add(entry("Droidipelago/runtime/layers.txt", 400));
        es.add(entry("Droidipelago/runtime/bizhawk-bbbbbbbbbbbbbbbb.tar.gz", 60 << 20));
        es.add(entry("Droidipelago/runtime/python-aaaaaaaaaaaaaaaa.tar.gz", 40 << 20));
        List<String> names = new ArrayList<>();
        for (RemoteZip.Entry e : Release.plan(es, path -> -1L, Set.of("bizhawk-bbbbbbbbbbbbbbbb.tar.gz"))) names.add(Release.rel(e.name));
        check(names.equals(Arrays.asList("runtime/python-aaaaaaaaaaaaaaaa.tar.gz", "runtime/layers.txt")), "a plan without a part " + names);

        // the table the download ships (written by game_routes.py; tools/test-companion.sh passes it)
        String file = System.getProperty("parts.txt");
        if (file == null) return;
        Parts.Needs n = new Parts.Needs(new String(java.nio.file.Files.readAllBytes(new File(file).toPath()), StandardCharsets.UTF_8));
        String[][] want = {   // GAME=, patch ending, ROM ending, SNES_EMULATOR, RETROARCH, the parts
            {"", ".apemerald", ".gba", "", "", "bizhawk"}, {"", ".aptloz", "", "", "", "bizhawk"},
            {"", ".apsm", ".sfc", "", "", "retroarch"}, {"", ".apsm", ".sfc", "snes9x", "", "snes9x"},
            {"", ".apsm", ".sfc", "", "android", ""}, {"", ".apkdl3", "", "", "", "snes9x"},
            {"", ".aplttp", "", "retroarch", "", "retroarch"}, {"", ".aplttp", "", "", "android", "snes9x"},
            {"", ".apsoe", "", "", "", "retroarch soeclient"}, {"", ".apzl", "", "", "", "retroarch"},
            {"", ".apsomething", ".iso", "", "", ""}, {"", "", ".chd", "", "", "retroarch"},
            {"", ".apgl", ".z64", "", "", "retroarch"}, {"doom", "", "", "", "", "pcgames apdoom"},
            {"vvvvvv", "", "", "", "", "pcgames v6ap"}, {"hollowknight", "", "", "", "", ""},
            {"", ".apunknown", "", "", "", null},
        };
        for (String[] w : want) {
            List<String> got = n.of(w[0], w[1], w[2], w[3], w[4]);
            check(w[5] == null ? got == null : got != null && String.join(" ", got).equals(w[5]), "parts for " + Arrays.toString(w) + ": " + got);
        }
        check(Parts.names(n, Arrays.asList("pcgames", "apdoom")).equals("APDOOM"), "name of a PC game's parts");
        check(Parts.names(n, Arrays.asList("retroarch", "soeclient")).equals("RetroArch and the Secret of Evermore client"), "two parts by name");
        check(n.what("bizhawk").startsWith("Game Boy Advance"), "what BizHawk is for");
    }

    // ---------------------------------------------------------------- RomMatch

    static String md5(byte[] b, int from) throws Exception {
        MessageDigest d = MessageDigest.getInstance("MD5");
        d.update(b, from, b.length - from);
        return RomMatch.hex(d.digest());
    }

    static void romMatch() throws Exception {
        Random r = new Random(2);
        // NES 2.0 dump: as is, without its header, and with a plain iNES header
        byte[] nes = new byte[16 + 40960];
        r.nextBytes(nes);
        nes[0] = 'N'; nes[1] = 'E'; nes[2] = 'S'; nes[3] = 0x1a; nes[7] = 0x08 | 0x10;
        Set<String> d = RomMatch.digests(new ByteArrayInputStream(nes));
        byte[] plain = nes.clone();
        plain[7] = 0x10;
        Arrays.fill(plain, 8, 16, (byte) 0);
        check(d.contains(md5(nes, 0)), "nes as is");
        check(d.contains(md5(nes, 16)), "nes without header");
        check(d.contains(md5(plain, 0)), "nes with a plain header");
        check(d.size() == 3, "nes forms " + d.size());
        // SNES dump with a copier header; read in odd-sized pieces
        byte[] snes = new byte[512 + (1 << 20)];
        r.nextBytes(snes);
        Set<String> s = RomMatch.digests(new ByteArrayInputStream(snes) {
            @Override public synchronized int read(byte[] b, int off, int len) { return super.read(b, off, Math.min(len, 777)); }
        });
        check(s.contains(md5(snes, 512)) && s.contains(md5(snes, 0)) && s.size() == 2, "snes copier header");
        // a plain file
        byte[] gba = new byte[1 << 16];
        r.nextBytes(gba);
        check(RomMatch.digests(new ByteArrayInputStream(gba)).equals(java.util.Collections.singleton(md5(gba, 0))), "plain rom");
        check(RomMatch.digests(new ByteArrayInputStream(new byte[5])).size() == 1, "tiny file");
        // what a patch names
        Set<String> acc = RomMatch.accepted("ABCDEF0123456789abcdef0123456789");
        check(acc.contains("abcdef0123456789abcdef0123456789"), "base_checksum lower-cased");
        check(RomMatch.accepted("[\"" + md5(gba, 0) + "\", \"" + md5(nes, 0) + "\"]").size() == 2, "base_checksum list");
        check(RomMatch.accepted(null).isEmpty(), "no base_checksum");
        check(RomMatch.matches(RomMatch.digests(new ByteArrayInputStream(nes)), RomMatch.accepted(md5(nes, 16))), "match");
        // a patch that names no checksum: the ROM's ending, and the files in a zip
        check(RomMatch.ending(".NDS").equals(".nds"), "result_file_ending lower-cased");
        check(RomMatch.ending("").isEmpty() && RomMatch.ending(null).isEmpty(), "no result_file_ending");
        check(RomMatch.ending("nds").isEmpty() && RomMatch.ending("../x.nds").isEmpty(), "not an ending");
        java.io.ByteArrayOutputStream zb = new java.io.ByteArrayOutputStream();
        try (java.util.zip.ZipOutputStream z = new java.util.zip.ZipOutputStream(zb)) {
            z.putNextEntry(new java.util.zip.ZipEntry("one.nds")); z.write(gba); z.closeEntry();
            z.putNextEntry(new java.util.zip.ZipEntry("sub/")); z.closeEntry();
            z.putNextEntry(new java.util.zip.ZipEntry("readme.txt")); z.write(1); z.closeEntry();
        }
        check(RomMatch.zipMembers(new ByteArrayInputStream(zb.toByteArray())).equals(Arrays.asList("one.nds", "readme.txt")), "zip members");
    }

    // ---------------------------------------------------------------- the real release, over the network

    static void net() throws Exception {
        // The newest release with layers.txt, as the app's update check picks it (the test releases are
        // pre-releases, which GitHub's "latest" link skips).
        String json = Net.get("https://api.github.com/repos/" + Updates_REPO + "/releases?per_page=15",
            "application/vnd.github+json", 4 << 20);
        java.util.regex.Matcher tags = java.util.regex.Pattern.compile("\"tag_name\"\\s*:\\s*\"([^\"]+)\"").matcher(json);
        String base = null, layersTxt = null;
        while (layersTxt == null && tags.find()) {
            base = "https://github.com/" + Updates_REPO + "/releases/download/" + tags.group(1) + "/";
            try {
                layersTxt = Net.get(base + "layers.txt", null, 1 << 16);
            } catch (java.io.IOException e) {
                if (!e.getMessage().startsWith("HTTP 404")) throw e;  // a release from before the layers
            }
        }
        check(layersTxt != null, "a release with layers.txt");
        System.out.println("net: " + base);
        RemoteZip z = RemoteZip.read(new RemoteZip.Http(base + "Droidipelago.zip"));
        Map<String, String[]> want = Release.layers(layersTxt);
        check(want.size() >= 5, "release layers " + want.size());
        RemoteZip.Entry inZip = null, launcher = null;
        for (RemoteZip.Entry e : z.entries) {
            if (Release.rel(e.name).equals("runtime/layers.txt")) inZip = e;
            if (Release.rel(e.name).equals("runtime/" + want.get("launcher")[1])) launcher = e;
        }
        check(inZip != null && launcher != null, "release zip has layers.txt and the launcher layer");
        try (InputStream in = z.open(inZip)) {
            check(new String(RemoteZip.readAll(in, 1 << 16), StandardCharsets.UTF_8).equals(layersTxt), "layers.txt in the zip = the asset");
        }
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        try (InputStream in = z.open(launcher)) {
            sha.update(RemoteZip.readAll(in, 8 << 20));
        }
        check(RomMatch.hex(sha.digest()).startsWith(want.get("launcher")[0]), "launcher layer checksum");
        List<RemoteZip.Entry> p = Release.plan(z.entries, path -> -1);
        System.out.println("net: " + z.entries.size() + " entries, full download " + Release.mb(Release.bytes(p)));
    }

    static final String Updates_REPO = "thraeg/droidipelago";
    // ---------------------------------------------------------------- Catalog

    static void catalog() {
        check(Catalog.key("Yu-Gi-Oh! 2006").equals("yugioh2006"), "key");
        check(Catalog.key("Pok\u00e9mon Emerald").equals("pokemonemerald"), "key drops accents");
        check(Catalog.fit("Pokemon Emerald") == Catalog.Fit.WORKS, "fit: works");
        check(Catalog.fit("Ocarina of Time") == Catalog.Fit.NOT_HERE && Catalog.whyNot("Ocarina of Time") != null, "fit: not here");
        check(Catalog.fit("Hollow Knight") == Catalog.Fit.CORE_UNTRIED, "fit: core, untried");
        check(Catalog.fit("Pokemon Crystal") == Catalog.Fit.COMMUNITY, "fit: community");
        check(Catalog.fit("A Link Between Worlds") == Catalog.Fit.WORKS && Catalog.inAzahar("A Link Between Worlds")
            && !Catalog.inAzahar("A Link to the Past") && !Catalog.isCore("A Link Between Worlds"), "played in Azahar");
        check(Catalog.fit("") == Catalog.Fit.UNKNOWN, "fit: unknown");
        check(Catalog.isCore("super metroid") && !Catalog.isCore("Pokemon Crystal"), "isCore");
        check(Catalog.gameKey("The Minish Cap Randomizer").equals("minishcap"), "gameKey");
        check(Catalog.sameGame("Minish Cap AP Tracker", "The Minish Cap"), "sameGame");
        check(!Catalog.sameGame("", "Super Metroid") && !Catalog.sameGame("Zelda", "Super Metroid"), "not sameGame");
        check("Pokemon Crystal".equals(Catalog.worldGame("{\"game\": \"Pokemon Crystal\", \"version\": 7}", null)), "worldGame: manifest");
        String init = "from worlds.AutoWorld import World\nclass CrystalWorld(World):\n    \"\"\"doc\"\"\"\n"
            + "    game: ClassVar[str] = \"Pokemon Crystal\"\n    topology_present = True\n";
        check("Pokemon Crystal".equals(Catalog.worldGame(null, init)), "worldGame: __init__.py");
        check("A".equals(Catalog.worldGame(null, "class W(World):\n    game = 'A'\n")), "worldGame: plain");
        check(Catalog.worldGame(null, "game = 'top level'\n") == null, "worldGame: not module level");
        check(Catalog.worldTopFile("pokemon_crystal/__init__.py", "__init__.py")
            && !Catalog.worldTopFile("pokemon_crystal/data/__init__.py", "__init__.py")
            && Catalog.worldTopFile("archipelago.json", "archipelago.json"), "worldTopFile");
        check("Game.SaveRAM".equals(Catalog.batterySave(Arrays.asList("Game.AutoSaveRAM.SaveRAM", "Game.SaveRAM", "Game.SaveRAM.bak"))), "batterySave: BizHawk");
        check("Game.AutoSaveRAM.SaveRAM".equals(Catalog.batterySave(Arrays.asList("Game.AutoSaveRAM.SaveRAM"))), "batterySave: auto only");
        check("game.srm".equals(Catalog.batterySave(Arrays.asList("game.srm", "game.srm.bak", ".hidden"))), "batterySave: srm");
        check(Catalog.batterySave(Arrays.asList("a.bak", "b.tmp")) == null, "batterySave: none");
    }

    // ---------------------------------------------------------------- Conf (the player's settings files)

    static void conf() {
        String[] values = {"plain", "a b", "it's", "pa$$word", "back\\slash", "x;y&z", "`cmd`", "\"q\"", "trail ", "#hash"};
        for (String v : values) {
            Conf c = new Conf("", false);
            c.set("PASSWORD", v);
            check(v.equals(new Conf(c.text(), false).get("PASSWORD")), "bash round trip " + v + " -> " + c.text().trim());
            Conf r = new Conf("", true);
            r.set("PASSWORD", v);
            check(v.equals(new Conf(r.text(), true).get("PASSWORD")), "raw round trip " + v);
        }
        check("a\\b".equals(Conf.unquote("\"a\\b\"")), "in double quotes a backslash before a letter is kept");
        check("a\"b$".equals(Conf.unquote("\"a\\\"b\\$\"")), "in double quotes \\\" and \\$ are escapes");
        check("ab".equals(Conf.unquote("a\\b")), "a backslash outside quotes");
        check("x".equals(Conf.unquote("x # comment")), "a trailing comment");
        Conf c = new Conf("# my settings\r\nSERVER=a:1\nSERVER=b:2\nexport NOTIFY_ITEMS=0\n", false);
        check("b:2".equals(c.get("SERVER")), "bash: the last line wins");
        check("0".equals(c.get("NOTIFY_ITEMS")), "an export line is read");
        c.set("SERVER", "c:3");
        check(c.text().equals("# my settings\nSERVER=c:3\nexport NOTIFY_ITEMS=0\n"), "set keeps comments and replaces the line used: " + c.text());
        c.set("SERVER", "");
        check(c.get("SERVER") == null && c.text().startsWith("# my settings\n"), "an empty value removes the key");
        Conf r = new Conf("SLOT=One\nSLOT=Two\n", true);
        check("One".equals(r.get("SLOT")), "raw: the first line wins");
        r.set("SLOT", "Three");
        check(r.text().equals("SLOT=Three\n"), "raw set: " + r.text());
    }

    // ---------------------------------------------------------------- tracker pack downloads (as ap_tracker.py)

    // ---------------------------------------------------------------- Places: the game's folder against the app's

    static void places() {
        String[][] ids = {   // the launcher's path, its document id (null: not one on the handheld's storage)
            {"/root/Storage/Droidipelago", "primary:Droidipelago"},
            {"/root/Storage/Download/Droidipelago/", "primary:Download/Droidipelago"},
            {"/sdcard/Droidipelago", "primary:Droidipelago"},
            {"/storage/emulated/0/Droidipelago", "primary:Droidipelago"},
            {"/storage/B036-384B/Dpgtest", "B036-384B:Dpgtest"},
            {"/storage/B036-384B", "B036-384B:"},
            {"/root/.local/share/archipelago-android", null},
            {"/storage/emulated", null},
            {"", null},
            {null, null},
        };
        for (String[] t : ids) check(java.util.Objects.equals(Places.docId(t[0]), t[1]), "Places.docId(" + t[0] + ") = " + Places.docId(t[0]));
        // The case on the Thor: the app edits the SD card's folder, the game started from internal storage.
        check(Boolean.FALSE.equals(Places.same("B036-384B:Dpgtest", "/root/Storage/Droidipelago")), "another folder is seen");
        check(Boolean.TRUE.equals(Places.same("primary:Droidipelago", "/root/Storage/Droidipelago")), "the same folder");
        check(Boolean.TRUE.equals(Places.same("primary:droidipelago", "/sdcard/Droidipelago/")), "case and a last / do not count");
        check(Boolean.TRUE.equals(Places.same("B036-384B:Droidipelago", "/storage/B036-384B/Droidipelago")), "the same folder on an SD card");
        check(Boolean.FALSE.equals(Places.same("B036-384B:Droidipelago", "/storage/B036-384B/Droidipelago2")), "a longer name is another folder");
        check(Places.same("primary:Droidipelago", null) == null, "no path: cannot tell");
        check(Places.same("primary:Droidipelago", "/opt/elsewhere") == null, "a path off the handheld's storage: cannot tell");
        check(Places.describe("B036-384B:Dpgtest").equals("SD card / Dpgtest"), "describe an SD card folder");
        check(Places.describe("primary:Download/Droidipelago").equals("Internal storage / Download / Droidipelago"), "describe a folder in Download");
    }

    static void trackerPacks(File dir) throws IOException {
        check("pinned".equals(Net.downloadMode(null)) && "pinned".equals(Net.downloadMode("1")), "TRACKER_DOWNLOAD unset or 1: pinned");
        check("never".equals(Net.downloadMode("0")) && "never".equals(Net.downloadMode(" Off ")), "TRACKER_DOWNLOAD=0 or off: never");
        check("latest".equals(Net.downloadMode("Latest")), "TRACKER_DOWNLOAD=latest");
        String commit = "0123456789abcdef0123456789abcdef01234567";
        check("https://github.com/someone/pack/releases/download/v1.0/pack.zip".equals(Net.packUrl("someone/pack", "v1.0", "pack.zip", "")),
            "a release file of the pack's repository");
        check(("https://github.com/someone/pack/archive/" + commit + ".zip").equals(Net.packUrl("someone/pack", "v1.0", "source", commit)),
            "a source pack: the archive of its commit");
        check("https://github.com/someone/pack/releases/download/a%2Fb/My%20pack%2B1.zip".equals(Net.packUrl("someone/pack", "a/b", "My pack+1.zip", "")),
            "a tag and a file name are percent-encoded");
        check(Net.packUrl("someone/pack", "v1.0", "source", "main") == null, "a source pack without a full commit is refused");
        check(Net.packUrl("../x/y", "v1", "p.zip", "") == null && Net.packUrl(null, "v1", "p.zip", "") == null, "not a repository name");
        check(Net.packUrl("someone/pack", "", "p.zip", "") == null && Net.packUrl("someone/pack", "v1", "", "") == null, "nothing pinned");
        File f = new File(dir, "abc.bin");
        try (FileOutputStream o = new FileOutputStream(f)) {
            o.write("abc".getBytes(StandardCharsets.UTF_8));
        }
        check("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad".equals(Net.sha256(f)), "sha256 of abc");
    }

    // ---------------------------------------------------------------- the manifest and the sources

    static String read(String path) throws IOException {
        return new String(java.nio.file.Files.readAllBytes(new File(path).toPath()), StandardCharsets.UTF_8);
    }

    /**
     * Rules that keep the app robust and closed to other apps. The installer's report and the floating window's
     * buttons go to receivers no other app can send to, on every Android version (a receiver registered at run time
     * is exported below Android 13);
     * changing the theme, language or text size does not re-create the screen; and the folder download is not
     * owned by one screen.
     */
    static void manifest() throws IOException {
        String m = read("companion/AndroidManifest.xml");
        java.util.regex.Matcher r = java.util.regex.Pattern.compile("<receiver[^>]*>").matcher(m);
        int receivers = 0;
        while (r.find()) {
            receivers++;
            check(r.group().contains("android:exported=\"false\""), "receiver not exported: " + r.group());
        }
        check(receivers == 2 && m.contains("org.droidipelago.companion.InstallStatus")
            && m.contains("org.droidipelago.companion.PipAction"), "InstallStatus and PipAction are the only receivers");
        java.util.regex.Matcher cc = java.util.regex.Pattern.compile("android:configChanges=\"([^\"]*)\"").matcher(m);
        check(cc.find(), "configChanges");
        List<String> kept = Arrays.asList(cc.group(1).split("\\|"));
        for (String k : new String[] {"orientation", "screenSize", "uiMode", "locale", "fontScale", "density"}) {
            check(kept.contains(k), "configChanges has " + k);
        }
        // One launcher entry per icon, only the first of them on, each opening the one screen.
        java.util.regex.Matcher al = java.util.regex.Pattern.compile("<activity-alias[^>]*>").matcher(m);
        List<String> entries = new ArrayList<>();
        String icons = read("companion/src/org/droidipelago/companion/AppIcon.java");
        while (al.find()) {
            String e = al.group(), name = e.replaceAll("(?s).*android:name=\"org\\.droidipelago\\.companion\\.([^\"]*)\".*", "$1");
            check(e.contains("android:enabled=\"" + entries.isEmpty() + "\""), "only the first launcher entry is on: " + name);
            check(e.contains("android:targetActivity=\"org.droidipelago.companion.MainActivity\""), name + " opens the app");
            check(icons.contains("\"" + name + "\""), "AppIcon knows " + name);
            entries.add(name);
        }
        check(entries.equals(Arrays.asList("SunsetIcon", "IslandsIcon")), "launcher entries: " + entries);
        File src = new File("companion/src/org/droidipelago/companion");
        for (File f : src.listFiles()) {
            String t = read(f.getPath());
            check(!t.contains("registerReceiver("), f.getName() + ": no receiver registered at run time");
        }
        String u = read("companion/src/org/droidipelago/companion/Updates.java");
        check(u.contains("static volatile Job job") && u.contains("static final class Job"), "the download belongs to the process");
        check(u.contains("isSystemActivity(ctx, confirm)"), "only the system installer's screen is opened");
        check(u.contains("id != installSession"), "reports about other install sessions are ignored");
    }

    // ---------------------------------------------------------------- the newest game (Arrival)

    static List<String> L(String... a) { return Arrays.asList(a); }

    /** The same cases as tools/test-arrival.sh, which runs the launcher's own copy of the rule. */
    static void arrival() {
        List<String> t1 = L("patches/Ann - x.txt", "patches/AP_2.apsmz3", "patches/AP_1.apsm");
        check(Arrival.order(t1, null).equals(t1), "no record: file time");
        String r1 = Arrival.record(t1, null, null);
        check(r1.equals("patches/AP_1.apsm\npatches/AP_2.apsmz3\npatches/Ann - x.txt\n"), "first record, oldest first: " + r1);
        // an old-dated copy arrives: it is listed last by file time, but comes first
        List<String> t2 = L("patches/Ann - x.txt", "patches/AP_2.apsmz3", "patches/AP_1.apsm", "patches/AP_3.apsoe");
        check(Arrival.order(t2, r1).equals(L("patches/AP_3.apsoe", "patches/Ann - x.txt", "patches/AP_2.apsmz3", "patches/AP_1.apsm")),
            "an old-dated file that arrived last: " + Arrival.order(t2, r1));
        String r2 = Arrival.record(t2, r1, null);
        check(r2.endsWith("patches/Ann - x.txt\npatches/AP_3.apsoe\n"), "it goes last in the record");
        // a touched recorded file does not move
        List<String> t3 = L("patches/AP_1.apsm", "patches/Ann - x.txt", "patches/AP_2.apsmz3", "patches/AP_3.apsoe");
        check(Arrival.order(t3, r2).get(0).equals("patches/AP_3.apsoe"), "a newer file time changes nothing");
        // the app adds a file: it is last, after files not yet recorded (by file time)
        List<String> t4 = L("patches/NEW.apz5", "AP_5.apl2ac", "patches/AP_1.apsm", "patches/Ann - x.txt", "patches/AP_2.apsmz3", "patches/AP_3.apsoe");
        String r4 = Arrival.record(t4, r2, "patches/NEW.apz5");
        check(r4.endsWith("patches/AP_3.apsoe\nAP_5.apl2ac\npatches/NEW.apz5\n"), "added by the app: last of all: " + r4);
        check(Arrival.order(t4, r4).get(0).equals("patches/NEW.apz5"), "added by the app: newest");
        // CR, doubled, empty and unknown lines; deleted files leave
        String messy = "patches/AP_2.apsmz3\r\npatches/gone.apsm\r\n\r\npatches/AP_1.apsm\r\npatches/AP_2.apsmz3\r\n";
        List<String> t5 = L("patches/Ann - x.txt", "patches/AP_2.apsmz3", "patches/AP_1.apsm", "patches/AP_3.apsoe");
        check(Arrival.order(t5, messy).equals(L("patches/Ann - x.txt", "patches/AP_3.apsoe", "patches/AP_1.apsm", "patches/AP_2.apsmz3")),
            "messy record: " + Arrival.order(t5, messy));
        check(Arrival.record(t5, messy, null).equals("patches/AP_2.apsmz3\npatches/AP_1.apsm\npatches/AP_3.apsoe\npatches/Ann - x.txt\n"),
            "messy record tidied: " + Arrival.record(t5, messy, null));
        check(Arrival.order(L(), "patches/x.apsm\n").isEmpty(), "no games");
        // a file added again under a name already recorded counts as new
        check(Arrival.record(t5, r1, "patches/AP_1.apsm").endsWith("patches/AP_1.apsm\n"), "re-added: last");
    }

    // ---------------------------------------------------------------- the release's signed file list (Signed)

    static byte[] utf8(String s) { return s.getBytes(StandardCharsets.UTF_8); }

    static void signed() throws Exception {
        java.security.KeyPairGenerator g = java.security.KeyPairGenerator.getInstance("EC");
        g.initialize(new java.security.spec.ECGenParameterSpec("secp256r1"));
        java.security.KeyPair kp = g.generateKeyPair(), other = g.generateKeyPair();
        String key = java.util.Base64.getEncoder().encodeToString(kp.getPublic().getEncoded());
        String sha = "ab".repeat(32);
        byte[] list = utf8("# Droidipelago v1.0: every file\n# tag v1.0\n" + sha + " 12 Droidipelago/runtime/a b.txt\n"
            + "cd".repeat(32) + " 0 Droidipelago/empty.txt\n");
        java.security.Signature s = java.security.Signature.getInstance("SHA256withECDSA");
        s.initSign(kp.getPrivate());
        s.update(list);
        byte[] sig = s.sign();
        check(Signed.verify(list, sig, key), "signed list accepted");
        byte[] changed = list.clone();
        changed[changed.length - 2] ^= 1;
        check(!Signed.verify(changed, sig, key), "a changed list is refused");
        s.initSign(other.getPrivate());
        s.update(list);
        check(!Signed.verify(list, s.sign(), key), "another key's signature is refused");
        check(!Signed.verify(list, new byte[0], key), "an empty signature is refused");
        check(!Signed.verify(list, sig, "not base64!"), "a broken key is refused, not thrown");
        Signed.Manifest m = Signed.parse(list);
        check(m.tag.equals("v1.0"), "tag");
        check(sha.equals(m.sha.get("Droidipelago/runtime/a b.txt")) && m.size.get("Droidipelago/runtime/a b.txt") == 12, "a path with a space");
        check(m.size.get("Droidipelago/empty.txt") == 0, "an empty file");
        for (String bad : new String[] {"# tag v1\nxyz 1 a\n", "# tag v1\n" + sha + " -1 a\n", "# tag v1\n" + sha + " 1\n",
                                        sha + " 1 a\n", "# tag v1\n", "# tag v1\n" + sha.toUpperCase() + " 1 a\n"}) {
            boolean threw = false;
            try {
                Signed.parse(utf8(bad));
            } catch (IOException e) {
                threw = true;
            }
            check(threw, "a malformed list is refused: " + bad.replace("\n", "|"));
        }
        // what tools/release-files.py writes and openssl signs (tools/test-companion.sh), as the maintainer's would be
        String lp = System.getProperty("signed.list");
        if (lp != null) {
            byte[] l = java.nio.file.Files.readAllBytes(new File(lp).toPath());
            byte[] g2 = java.nio.file.Files.readAllBytes(new File(System.getProperty("signed.sig")).toPath());
            String k = System.getProperty("signed.key");
            check(Signed.verify(l, g2, k), "openssl's signature of release-files.py's list is accepted");
            byte[] l2 = l.clone();
            l2[l2.length - 3] ^= 1;
            check(!Signed.verify(l2, g2, k), "openssl's signature of a changed list is refused");
            Signed.Manifest pm = Signed.parse(l);
            check(pm.tag.equals("v9.9-test") && pm.sha.size() == 2, "release-files.py's list reads: " + pm.sha.keySet());
            check(pm.size.get("Droidipelago/README.txt") == 6, "release-files.py's sizes");
        }
    }

    // ---- background work that outlives its screen (Worker)

    static void worker() throws Exception {
        Worker w = new Worker();
        java.util.concurrent.CountDownLatch started = new java.util.concurrent.CountDownLatch(1),
            closed = new java.util.concurrent.CountDownLatch(1), ended = new java.util.concurrent.CountDownLatch(1);
        Object[] late = {null};
        boolean[] ran = {false};
        check(w.run(() -> {
            started.countDown();
            // Like a page check, which close() cannot cut short: it ends after the screen is gone, then asks for another.
            while (closed.getCount() > 0) {
                try {
                    closed.await();
                } catch (InterruptedException e) {
                    // carry on
                }
            }
            try {
                late[0] = w.run(() -> ran[0] = true);
            } catch (RuntimeException e) {
                late[0] = e;
            }
            ended.countDown();
        }), "an open worker takes work");
        check(started.await(5, java.util.concurrent.TimeUnit.SECONDS), "the work starts");
        check(w.run(() -> ran[0] = true), "more work waits its turn");
        w.close();
        closed.countDown();
        check(ended.await(5, java.util.concurrent.TimeUnit.SECONDS), "the work ends");
        check(Boolean.FALSE.equals(late[0]), "work asked for after close is dropped, not thrown: " + late[0]);
        check(!w.run(() -> ran[0] = true), "a closed worker takes no work");
        Thread.sleep(100);
        check(!ran[0], "nothing runs after close");
        w.close();
    }

    /** The one test for "this screen is gone" is MainActivity.gone(): isFinishing() alone misses Android's own destroys. */
    static void screenGone() throws IOException {
        for (File f : new File("companion/src/org/droidipelago/companion").listFiles()) {
            String t = read(f.getPath());
            if (f.getName().equals("MainActivity.java")) {
                check(t.contains("return isFinishing() || isDestroyed();"), "gone() asks both");
                t = t.replace("return isFinishing() || isDestroyed();", "").replace("isFinishing() alone", "");
            }
            check(!t.contains("isFinishing()"), f.getName() + ": gone(), not isFinishing()");
            check(f.getName().equals("Worker.java") || !t.contains("Executors."), f.getName() + ": a Worker, not a plain executor");
        }
    }
}
