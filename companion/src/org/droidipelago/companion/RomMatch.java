package org.droidipelago.companion;

import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.LinkedHashSet;
import java.util.Set;

/**
 * The md5 checksums a ROM file can match, as build/files/rom_match.py works them out: the file as it is, without
 * an iNES header (NES), with a NES 2.0 header rewritten as a plain iNES one, and without a 512-byte copier
 * header (SNES). A patch file names the checksum of its base ROM (archipelago.json, "base_checksum"), so the
 * right ROM can be found among the player's own files whatever they are called. Read in one pass; no Android
 * classes (unit tests).
 */
final class RomMatch {
    private RomMatch() {}

    static Set<String> digests(InputStream in) throws IOException {
        MessageDigest asIs = md5(), noIne = md5(), plainIne = md5(), noCopier = md5();
        byte[] head = new byte[16];
        int h = 0;
        while (h < 16) {
            int r = in.read(head, h, 16 - h);
            if (r < 0) break;
            h += r;
        }
        boolean ines = h == 16 && head[0] == 'N' && head[1] == 'E' && head[2] == 'S' && head[3] == 0x1a;
        byte[] plain = ines ? plainInesHeader(head) : null;
        boolean plainDiffers = plain != null && !java.util.Arrays.equals(plain, head);
        asIs.update(head, 0, h);
        if (plainDiffers) plainIne.update(plain);
        long pos = h;
        if (h > 0) feedFrom(noCopier, head, 0, h, 0, 512);
        byte[] buf = new byte[1 << 16];
        int r;
        while ((r = in.read(buf)) > 0) {
            asIs.update(buf, 0, r);
            if (ines) noIne.update(buf, 0, r);         // everything after the 16 header bytes
            if (plainDiffers) plainIne.update(buf, 0, r);
            feedFrom(noCopier, buf, 0, r, pos, 512);
            pos += r;
        }
        Set<String> out = new LinkedHashSet<>();
        out.add(hex(asIs.digest()));
        if (ines && pos > 16) out.add(hex(noIne.digest()));
        if (plainDiffers) out.add(hex(plainIne.digest()));
        if (pos % 1024 == 512 && pos > 512) out.add(hex(noCopier.digest()));
        return out;
    }

    /** The bytes of buf[off, off+len) that lie at or beyond {@code skip} in the file, given buf starts at {@code at}. */
    private static void feedFrom(MessageDigest d, byte[] buf, int off, int len, long at, long skip) {
        long start = Math.max(at, skip);
        if (start >= at + len) return;
        int o = (int) (start - at);
        d.update(buf, off + o, len - o);
    }

    /** As rom_match.plain_ines_header: NES 2.0 flags dropped, bytes 8-15 zero. */
    static byte[] plainInesHeader(byte[] header) {
        byte[] out = new byte[16];
        System.arraycopy(header, 0, out, 0, 7);
        int flags7 = header[7] & 0xff;
        if ((flags7 & 0x0c) == 0x08) flags7 &= 0xf0;
        out[7] = (byte) flags7;
        return out;
    }

    /** The checksums a patch's archipelago.json names ("base_checksum": one, or a list), lower case. */
    static Set<String> accepted(Object baseChecksum) {
        Set<String> out = new LinkedHashSet<>();
        if (baseChecksum == null) return out;
        String s = baseChecksum.toString().toLowerCase(java.util.Locale.ROOT);
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("[0-9a-f]{32}").matcher(s);
        while (m.find()) out.add(m.group());
        return out;
    }

    /** A file ending as a patch's "result_file_ending" gives it (".nds"), lower case; "" if it is not one. */
    static String ending(String s) {
        String e = s == null ? "" : s.trim().toLowerCase(java.util.Locale.ROOT);
        return e.matches("\\.[a-z0-9]{1,8}") ? e : "";
    }

    /** The names of the files in a zip read from {@code in}. */
    static java.util.List<String> zipMembers(InputStream in) throws IOException {
        java.util.List<String> out = new java.util.ArrayList<>();
        java.util.zip.ZipInputStream z = new java.util.zip.ZipInputStream(in);
        java.util.zip.ZipEntry m;
        while ((m = z.getNextEntry()) != null) if (!m.isDirectory()) out.add(m.getName());
        return out;
    }

    static boolean matches(Set<String> digests, Set<String> accepted) {
        for (String d : digests) if (accepted.contains(d)) return true;
        return false;
    }

    private static MessageDigest md5() {
        try {
            return MessageDigest.getInstance("MD5");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    static String hex(byte[] b) {
        StringBuilder s = new StringBuilder();
        for (byte x : b) s.append(String.format("%02x", x & 0xff));
        return s.toString();
    }
}
