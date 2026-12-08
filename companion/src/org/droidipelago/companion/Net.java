package org.droidipelago.companion;

import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

/** Plain HTTPS requests. Nothing about the player or the device is added: no identifier, no cookie. */
final class Net {
    /** The same for everyone, so it says nothing about who asks. */
    static final String UA = "Droidipelago-Companion";

    private Net() {}

    /** A small answer (up to {@code max} bytes) as text; fails on anything but 200. */
    static String get(String url, String accept, int max) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        try {
            c.setConnectTimeout(15000);
            c.setReadTimeout(20000);
            c.setRequestProperty("User-Agent", UA);
            if (accept != null) c.setRequestProperty("Accept", accept);
            int code = c.getResponseCode();
            if (code == 403 || code == 429) throw new IOException("GitHub is busy; try again in an hour");
            if (code != 200) throw new IOException("HTTP " + code);
            try (InputStream in = c.getInputStream()) {
                return new String(RemoteZip.readAll(in, max), StandardCharsets.UTF_8);
            }
        } finally {
            c.disconnect();
        }
    }

    /** Copies a whole download into {@code out}, up to {@code max} bytes. */
    static void download(String url, java.io.OutputStream out, long max) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        try {
            c.setConnectTimeout(15000);
            c.setReadTimeout(30000);
            c.setRequestProperty("User-Agent", UA);
            int code = c.getResponseCode();
            if (code != 200) throw new IOException("HTTP " + code);
            try (InputStream in = c.getInputStream()) {
                byte[] buf = new byte[65536];
                long n = 0;
                int r;
                while ((r = in.read(buf)) > 0) {
                    n += r;
                    if (n > max) throw new IOException("the download is larger than expected");
                    out.write(buf, 0, r);
                }
            }
        } finally {
            c.disconnect();
        }
    }

    /** TRACKER_DOWNLOAD as ap_tracker.download_mode: "never", "latest", else "pinned". */
    static String downloadMode(String v) {
        v = v == null ? "" : v.trim().toLowerCase(Locale.ROOT);
        return v.equals("0") || v.equals("no") || v.equals("off") ? "never" : v.equals("latest") ? "latest" : "pinned";
    }

    /**
     * Where a tracker pack may be downloaded from (as ap_tracker.download_pack): a release file or a source zip
     * of its own repository on GitHub, over https. Null for anything else.
     */
    static String packUrl(String repo, String url) {
        if (repo == null || url == null || !repo.matches("[\\w.-]+/[\\w.-]+")) return null;
        if (url.startsWith("https://github.com/" + repo + "/releases/download/")) return url;
        if (url.startsWith("https://codeload.github.com/" + repo + "/zip/")) return url;
        return null;
    }

    /** A file's sha256, in lowercase hex. */
    static String sha256(java.io.File f) throws IOException {
        try (InputStream in = new java.io.FileInputStream(f)) {
            java.security.MessageDigest d = java.security.MessageDigest.getInstance("SHA-256");
            byte[] buf = new byte[65536];
            int r;
            while ((r = in.read(buf)) > 0) d.update(buf, 0, r);
            StringBuilder b = new StringBuilder();
            for (byte x : d.digest()) b.append(String.format("%02x", x));
            return b.toString();
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IOException(e);
        }
    }
}
