package org.droidipelago.companion;

import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.Inflater;
import java.util.zip.InflaterInputStream;

/**
 * A zip file read in pieces, without downloading all of it: the index at its end first, then only the files
 * wanted. GitHub's release downloads answer HTTP range requests, so an update fetches only the parts of
 * Droidipelago.zip that changed, and a download that stopped half way starts again where it was.
 *
 * No Android classes here, so the unit tests run on a PC (companion/test).
 */
final class RemoteZip {
    /** Where the bytes come from: a web address, or a file in the tests. */
    interface Source {
        /** The last {@code n} bytes, and the whole file's length in {@code total[0]}. */
        byte[] tail(int n, long[] total) throws IOException;

        /** {@code length} bytes from {@code offset} (fewer if the file ends first). */
        InputStream open(long offset, long length) throws IOException;
    }

    static final class Entry {
        final String name;
        final int method;              // 0 stored, 8 deflated
        final long crc, csize, size, local;
        final int mode;                // Unix permission bits, when the zip has them
        final int nameLen, extraLen;

        Entry(String name, int method, long crc, long csize, long size, long local, int mode, int nameLen, int extraLen) {
            this.name = name; this.method = method; this.crc = crc; this.csize = csize; this.size = size;
            this.local = local; this.mode = mode; this.nameLen = nameLen; this.extraLen = extraLen;
        }

        boolean isDir() { return name.endsWith("/"); }
    }

    final Source src;
    final long length;
    final List<Entry> entries;

    private RemoteZip(Source src, long length, List<Entry> entries) {
        this.src = src; this.length = length; this.entries = Collections.unmodifiableList(entries);
    }

    static RemoteZip read(Source src) throws IOException {
        long[] total = new long[1];
        byte[] tail = src.tail(65536 + 22 + 20, total);
        long len = total[0];
        int eocd = -1;
        for (int i = tail.length - 22; i >= 0; i--) {
            if (u32(tail, i) == 0x06054b50L) { eocd = i; break; }
        }
        if (eocd < 0) throw new IOException("not a zip file");
        long count = u16(tail, eocd + 10), cdSize = u32(tail, eocd + 12), cdOffset = u32(tail, eocd + 16);
        if (count == 0xffff || cdSize == 0xffffffffL || cdOffset == 0xffffffffL) {
            // zip64: the locator just before the end record points to the zip64 end record
            int loc = eocd - 20;
            if (loc < 0 || u32(tail, loc) != 0x07064b50L) throw new IOException("damaged zip64 file");
            long rec = u64(tail, loc + 8);
            byte[] r;
            try (InputStream in = src.open(rec, 56)) { r = readFully(in, 56); }
            if (u32(r, 0) != 0x06064b50L) throw new IOException("damaged zip64 file");
            count = u64(r, 32); cdSize = u64(r, 40); cdOffset = u64(r, 48);
        }
        if (cdOffset + cdSize > len || cdSize > 64 << 20) throw new IOException("damaged zip file");
        byte[] cd;
        long tailStart = len - tail.length;
        if (cdOffset >= tailStart) {
            cd = new byte[(int) cdSize];
            System.arraycopy(tail, (int) (cdOffset - tailStart), cd, 0, (int) cdSize);
        } else {
            try (InputStream in = src.open(cdOffset, cdSize)) { cd = readFully(in, (int) cdSize); }
        }
        List<Entry> out = new ArrayList<>();
        int p = 0;
        for (long k = 0; k < count; k++) {
            if (p + 46 > cd.length || u32(cd, p) != 0x02014b50L) throw new IOException("damaged zip index");
            int method = u16(cd, p + 10);
            long crc = u32(cd, p + 16), csize = u32(cd, p + 20), size = u32(cd, p + 24);
            int n = u16(cd, p + 28), m = u16(cd, p + 30), c = u16(cd, p + 32);
            long ext = u32(cd, p + 38), local = u32(cd, p + 42);
            String name = new String(cd, p + 46, n, StandardCharsets.UTF_8);
            // zip64 sizes and offset, in that order, for the fields that are all ones
            int x = p + 46 + n, xEnd = x + m;
            while (x + 4 <= xEnd) {
                int id = u16(cd, x), sz = u16(cd, x + 2), q = x + 4;
                if (id == 1) {
                    if (size == 0xffffffffL) { size = u64(cd, q); q += 8; }
                    if (csize == 0xffffffffL) { csize = u64(cd, q); q += 8; }
                    if (local == 0xffffffffL) { local = u64(cd, q); }
                }
                x += 4 + sz;
            }
            out.add(new Entry(name, method, crc, csize, size, local, (int) (ext >>> 16) & 0777, n, m));
            p += 46 + n + m + c;
        }
        return new RemoteZip(src, len, out);
    }

    /** The entry's content, uncompressed, checked against its CRC at the end (see {@link Checked}). */
    InputStream open(Entry e) throws IOException {
        return open(e, 0, null);
    }

    /**
     * The rest of a stored (uncompressed) entry after its first {@code skip} bytes, for carrying on with a file
     * that stopped half way; {@code crcSoFar} is the CRC of those first bytes, so the whole is still checked.
     */
    InputStream open(Entry e, long skip, java.util.zip.CRC32 crcSoFar) throws IOException {
        if (skip > 0 && (e.method != 0 || skip > e.size)) throw new IOException(e.name + ": cannot carry on with this file");
        if (e.method != 0 && e.method != 8) throw new IOException(e.name + ": unsupported compression");
        // One request for the local header and the data: the local header's extra field is usually the
        // central one's length; some slack covers small differences.
        if (skip > 0) {
            // where the data starts depends on the local header; ask for the header alone, then the rest
            byte[] h;
            try (InputStream in = src.open(e.local, 30)) { h = readFully(in, 30); }
            if (u32(h, 0) != 0x04034b50L) throw new IOException(e.name + ": damaged zip entry");
            long data = e.local + 30 + u16(h, 26) + u16(h, 28);
            InputStream rest = new Bounded(src.open(data + skip, e.csize - skip), e.csize - skip);
            return new Checked(rest, e, crcSoFar, skip);
        }
        long want = Math.min(length - e.local, 30L + e.nameLen + e.extraLen + 1024 + e.csize);
        InputStream in = src.open(e.local, want);
        byte[] h;
        try {
            h = readFully(in, 30);
        } catch (IOException ex) {
            in.close();
            throw ex;
        }
        if (u32(h, 0) != 0x04034b50L) { in.close(); throw new IOException(e.name + ": damaged zip entry"); }
        int header = u16(h, 26) + u16(h, 28);
        if (30L + header + e.csize > want) {               // a much longer local extra field: ask again
            in.close();
            in = src.open(e.local + 30 + header, e.csize);
        } else {
            skipFully(in, header);
        }
        InputStream data = new Bounded(in, e.csize);
        if (e.method == 8) data = new InflaterInputStream(data, new Inflater(true), 65536) {
            @Override public void close() throws IOException { super.close(); inf.end(); }
        };
        return new Checked(data, e, null, 0);
    }

    /** Fails at the end if the content's CRC is not the one the zip's index gives. */
    static final class Checked extends FilterInputStream {
        private final java.util.zip.CRC32 crc;
        private final Entry e;
        private long n;

        Checked(InputStream in, Entry e, java.util.zip.CRC32 soFar, long n) {
            super(in);
            this.e = e;
            this.crc = soFar != null ? soFar : new java.util.zip.CRC32();
            this.n = n;
        }

        @Override public int read() throws IOException {
            byte[] b = new byte[1];
            int r = read(b, 0, 1);
            return r < 0 ? -1 : b[0] & 0xff;
        }

        @Override public int read(byte[] b, int off, int len) throws IOException {
            int r = in.read(b, off, len);
            if (r > 0) { crc.update(b, off, r); n += r; }
            if (r < 0 && (n != e.size || crc.getValue() != e.crc)) {
                throw new IOException(e.name + ": the downloaded copy is damaged (checksum)");
            }
            return r;
        }
    }

    /** At most n bytes of a stream; fails if it ends early. */
    static final class Bounded extends FilterInputStream {
        private long left;

        Bounded(InputStream in, long n) { super(in); left = n; }

        @Override public int read() throws IOException {
            byte[] b = new byte[1];
            int r = read(b, 0, 1);
            return r < 0 ? -1 : b[0] & 0xff;
        }

        @Override public int read(byte[] b, int off, int len) throws IOException {
            if (left <= 0) return -1;
            int r = in.read(b, off, (int) Math.min(len, left));
            if (r < 0) throw new EOFException("the download ended early");
            left -= r;
            return r;
        }
    }

    // ---------------------------------------------------------------- sources

    private static final Pattern RANGE_TOTAL = Pattern.compile("/(\\d+)\\s*$");

    /** A file on the web whose server answers range requests (GitHub's release downloads do). */
    static final class Http implements Source {
        final String url;

        Http(String url) { this.url = url; }

        private HttpURLConnection get(String range) throws IOException {
            HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
            c.setConnectTimeout(15000);
            c.setReadTimeout(30000);
            c.setRequestProperty("User-Agent", Net.UA);
            c.setRequestProperty("Range", "bytes=" + range);
            int code = c.getResponseCode();
            if (code == 200) {
                c.disconnect();
                throw new IOException("the server sends only whole files");
            }
            if (code != 206) {
                c.disconnect();
                throw new IOException("HTTP " + code);
            }
            return c;
        }

        /** The size from a one-byte request ("bytes=-n", the end of a file, is refused by GitHub's file store). */
        @Override public byte[] tail(int n, long[] total) throws IOException {
            HttpURLConnection c = get("0-0");
            try {
                Matcher m = RANGE_TOTAL.matcher(String.valueOf(c.getHeaderField("Content-Range")));
                if (!m.find()) throw new IOException("the server did not give the file's size");
                total[0] = Long.parseLong(m.group(1));
            } finally {
                c.disconnect();
            }
            long k = Math.min(n, total[0]);
            try (InputStream in = open(total[0] - k, k)) {
                return readFully(in, (int) k);
            }
        }

        @Override public InputStream open(long offset, long length) throws IOException {
            if (length <= 0) return new java.io.ByteArrayInputStream(new byte[0]);
            HttpURLConnection c = get(offset + "-" + (offset + length - 1));
            return new FilterInputStream(c.getInputStream()) {
                @Override public void close() throws IOException { try { super.close(); } finally { c.disconnect(); } }
            };
        }
    }

    /** A zip file on this computer (the unit tests). */
    static final class LocalFile implements Source {
        final String path;

        LocalFile(String path) { this.path = path; }

        @Override public byte[] tail(int n, long[] total) throws IOException {
            try (RandomAccessFile f = new RandomAccessFile(path, "r")) {
                total[0] = f.length();
                int k = (int) Math.min(n, f.length());
                byte[] b = new byte[k];
                f.seek(f.length() - k);
                f.readFully(b);
                return b;
            }
        }

        @Override public InputStream open(long offset, long length) throws IOException {
            RandomAccessFile f = new RandomAccessFile(path, "r");
            f.seek(offset);
            long[] left = {Math.min(length, f.length() - offset)};
            return new InputStream() {
                @Override public int read() throws IOException {
                    if (left[0] <= 0) return -1;
                    left[0]--;
                    return f.read();
                }

                @Override public int read(byte[] b, int off, int len) throws IOException {
                    if (left[0] <= 0) return -1;
                    int r = f.read(b, off, (int) Math.min(len, left[0]));
                    if (r > 0) left[0] -= r;
                    return r;
                }

                @Override public void close() throws IOException { f.close(); }
            };
        }
    }

    // ---------------------------------------------------------------- bytes

    static byte[] readAll(InputStream in, int max) throws IOException {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        int n;
        while ((n = in.read(buf)) > 0) {
            b.write(buf, 0, n);
            if (b.size() > max) throw new IOException("answer too long");
        }
        return b.toByteArray();
    }

    static byte[] readFully(InputStream in, int n) throws IOException {
        byte[] b = new byte[n];
        int got = 0;
        while (got < n) {
            int r = in.read(b, got, n - got);
            if (r < 0) throw new EOFException("the download ended early");
            got += r;
        }
        return b;
    }

    private static void skipFully(InputStream in, long n) throws IOException {
        byte[] buf = new byte[4096];
        while (n > 0) {
            int r = in.read(buf, 0, (int) Math.min(buf.length, n));
            if (r < 0) throw new EOFException("the download ended early");
            n -= r;
        }
    }

    static int u16(byte[] b, int i) { return (b[i] & 0xff) | (b[i + 1] & 0xff) << 8; }

    static long u32(byte[] b, int i) { return (u16(b, i) | (long) u16(b, i + 2) << 16) & 0xffffffffL; }

    static long u64(byte[] b, int i) { return u32(b, i) | u32(b, i + 4) << 32; }
}
