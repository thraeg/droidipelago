package org.droidipelago.companion;

import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.UriPermission;
import android.database.Cursor;
import android.net.Uri;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;

import java.io.ByteArrayOutputStream;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/**
 * The player's Droidipelago folder, reached through the Storage Access Framework: the player picks the folder
 * once in Android's own folder picker, and the app keeps that permission (for this folder only). No storage
 * permission is needed, and it works wherever the folder is: internal storage, Download or an SD card.
 */
final class Folder {
    static final String PREFS = "folder", KEY = "tree", DOC = "doc", PENDING = "pending", PENDING_DOC = "pendingDoc";

    /** One file or folder in it. */
    static final class Entry {
        final String id, name, mime;
        final long modified, size;

        Entry(String id, String name, String mime, long modified, long size) {
            this.id = id; this.name = name; this.mime = mime; this.modified = modified; this.size = size;
        }

        boolean isDir() { return Document.MIME_TYPE_DIR.equals(mime); }
    }

    final Uri tree;
    final String rootId;
    private final ContentResolver cr;

    /** {@code doc}: a folder inside the picked one (the app made Droidipelago in it), or null for the picked one. */
    Folder(Context ctx, Uri tree, String doc) {
        this.tree = tree;
        this.rootId = doc != null ? doc : DocumentsContract.getTreeDocumentId(tree);
        this.cr = ctx.getContentResolver();
    }

    /** The folder chosen earlier, if the app still has permission for it. */
    static Folder load(Context ctx) {
        SharedPreferences prefs = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        String s = prefs.getString(KEY, null);
        if (s == null) return null;
        Uri uri = Uri.parse(s);
        for (UriPermission p : ctx.getContentResolver().getPersistedUriPermissions()) {
            if (p.getUri().equals(uri) && p.isReadPermission() && p.isWritePermission()) {
                return new Folder(ctx, uri, prefs.getString(DOC, null));
            }
        }
        return null;
    }

    /** Keeps the permission for a picked folder, whatever is in it (a place to download into). */
    static Folder take(Context ctx, Uri uri, boolean write) {
        int flags = Intent.FLAG_GRANT_READ_URI_PERMISSION | (write ? Intent.FLAG_GRANT_WRITE_URI_PERMISSION : 0);
        ctx.getContentResolver().takePersistableUriPermission(uri, flags);
        return new Folder(ctx, uri, null);
    }

    /** Lets go of a folder permission no longer used for anything. */
    private static void release(Context ctx, SharedPreferences prefs, String uri) {
        if (uri.equals(prefs.getString(KEY, null))) return;
        try {
            ctx.getContentResolver().releasePersistableUriPermission(Uri.parse(uri),
                Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
        } catch (SecurityException e) {
            try {
                ctx.getContentResolver().releasePersistableUriPermission(Uri.parse(uri), Intent.FLAG_GRANT_READ_URI_PERMISSION);
            } catch (SecurityException e2) {
                // already gone
            }
        }
    }

    /** Remembers the folder a first download is going into (null: none), until it is whole. */
    static void setPending(Context ctx, Folder f) {
        SharedPreferences.Editor e = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit();
        if (f == null) e.remove(PENDING).remove(PENDING_DOC);
        else e.putString(PENDING, f.tree.toString()).putString(PENDING_DOC, f.rootId);
        e.apply();
    }

    /** A first download that did not finish, if the app can still reach its folder; else null. */
    static Folder pending(Context ctx) {
        SharedPreferences prefs = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        String s = prefs.getString(PENDING, null);
        if (s == null) return null;
        Uri uri = Uri.parse(s);
        for (UriPermission p : ctx.getContentResolver().getPersistedUriPermissions()) {
            if (p.getUri().equals(uri) && p.isReadPermission() && p.isWritePermission()) {
                return new Folder(ctx, uri, prefs.getString(PENDING_DOC, null));
            }
        }
        return null;
    }

    /** Makes a folder the app downloaded Droidipelago into the one it works with. */
    static Folder adoptDownloaded(Context ctx, Folder f) {
        SharedPreferences prefs = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        String old = prefs.getString(KEY, null);
        String doc = f.rootId.equals(DocumentsContract.getTreeDocumentId(f.tree)) ? null : f.rootId;
        prefs.edit().putString(KEY, f.tree.toString()).putString(DOC, doc).apply();
        if (old != null && !old.equals(f.tree.toString())) release(ctx, prefs, old);
        return new Folder(ctx, f.tree, doc);
    }

    /** Keeps the folder the player picked. Returns null (and lets go of it) if it is not a Droidipelago folder. */
    static Folder adopt(Context ctx, Uri uri) {
        int flags = Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
        ctx.getContentResolver().takePersistableUriPermission(uri, flags);
        Folder f = new Folder(ctx, uri, null);
        if (!f.looksRight()) {
            ctx.getContentResolver().releasePersistableUriPermission(uri, flags);
            return null;
        }
        SharedPreferences prefs = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        String old = prefs.getString(KEY, null);
        prefs.edit().putString(KEY, uri.toString()).remove(DOC).apply();
        if (old != null && !old.equals(uri.toString())) release(ctx, prefs, old);
        return f;
    }

    /**
     * A Droidipelago folder, or one the app's own download got part of the way into: Droidipelago.sh is written
     * last, so a download that stopped leaves runtime/ without it, and the app can still update that folder.
     */
    boolean looksRight() {
        try {
            return child(rootId, "Droidipelago.sh") != null || child(rootId, "runtime") != null
                || (child(rootId, "patches") != null && child(rootId, "roms") != null);
        } catch (RuntimeException e) {
            return false;
        }
    }

    /** Where the folder is, for people: "Internal storage / Download / Droidipelago". */
    String describe() {
        return Places.describe(rootId);
    }

    /**
     * Whether the launcher's folder (its path in DroidDeck: /root/Storage/Droidipelago) is this one: TRUE, FALSE, or
     * null when it cannot tell (a folder from another documents provider, or no path).
     */
    Boolean isPath(String path) {
        if (!"com.android.externalstorage.documents".equals(tree.getAuthority())) return null;
        return Places.same(rootId, path);
    }

    List<Entry> list(String dirId) {
        List<Entry> out = new ArrayList<>();
        Uri uri = DocumentsContract.buildChildDocumentsUriUsingTree(tree, dirId);
        String[] cols = {Document.COLUMN_DOCUMENT_ID, Document.COLUMN_DISPLAY_NAME, Document.COLUMN_MIME_TYPE,
            Document.COLUMN_LAST_MODIFIED, Document.COLUMN_SIZE};
        try (Cursor c = cr.query(uri, cols, null, null, null)) {
            while (c != null && c.moveToNext()) {
                out.add(new Entry(c.getString(0), c.getString(1), c.getString(2),
                    c.isNull(3) ? 0 : c.getLong(3), c.isNull(4) ? 0 : c.getLong(4)));
            }
        }
        return out;
    }

    Entry child(String dirId, String name) {
        for (Entry e : list(dirId)) if (e.name.equals(name)) return e;
        return null;
    }

    /** A sub-folder's id, or null. */
    String dir(String name) {
        Entry e = child(rootId, name);
        return e != null && e.isDir() ? e.id : null;
    }

    Uri uri(Entry e) {
        return DocumentsContract.buildDocumentUriUsingTree(tree, e.id);
    }

    InputStream open(Entry e) throws FileNotFoundException {
        return cr.openInputStream(uri(e));
    }

    /**
     * A text file's content, or null if there is no such file. A file that is there but cannot be read is an
     * error, not "no file": a settings file read as empty would be written back with only the changed line in it.
     */
    String readText(String dirId, String name) throws IOException {
        Entry e = child(dirId, name);
        if (e == null) return null;
        try (InputStream in = open(e)) {
            if (in == null) throw new IOException(name + " could not be opened");
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0 && b.size() < 1 << 20) b.write(buf, 0, n);
            return b.toString(StandardCharsets.UTF_8.name());
        } catch (IOException ex) {
            throw new IOException(name + " could not be read: " + ex.getMessage(), ex);
        }
    }

    /** readText for a file only shown, never written back: unreadable counts as missing. */
    String readTextOrNull(String dirId, String name) {
        try {
            return readText(dirId, name);
        } catch (IOException | RuntimeException ex) {
            return null;
        }
    }

    /**
     * Writes a text file (LF line endings), making it if needed. A .conf file is made as "octet-stream" so that
     * Android does not add ".txt" to its name.
     */
    void writeText(String dirId, String name, String text) throws IOException {
        Entry e = child(dirId, name);
        Uri uri;
        if (e != null) {
            uri = uri(e);
        } else {
            String mime = name.endsWith(".txt") ? "text/plain" : "application/octet-stream";
            uri = DocumentsContract.createDocument(cr, DocumentsContract.buildDocumentUriUsingTree(tree, dirId), mime, name);
            if (uri == null) throw new IOException("could not create " + name);
        }
        // "wt": truncate. Plain "w" leaves the end of a longer old file in place on some Android versions.
        try (OutputStream out = cr.openOutputStream(uri, "wt")) {
            if (out == null) throw new IOException("could not write " + name);
            out.write(text.replace("\r", "").getBytes(StandardCharsets.UTF_8));
        }
    }

    /** The folder's own name ("Droidipelago"). */
    String name() {
        int slash = rootId.lastIndexOf('/');
        int colon = rootId.lastIndexOf(':');
        return rootId.substring(Math.max(slash, colon) + 1);
    }

    /** A sub-folder of {@code dirId}, made if missing. */
    String mkdir(String dirId, String name) throws IOException {
        Entry e = child(dirId, name);
        if (e != null) {
            if (!e.isDir()) throw new IOException(name + " is a file, not a folder");
            return e.id;
        }
        Uri u = DocumentsContract.createDocument(cr, DocumentsContract.buildDocumentUriUsingTree(tree, dirId), Document.MIME_TYPE_DIR, name);
        if (u == null) throw new IOException("could not make the folder " + name);
        return DocumentsContract.getDocumentId(u);
    }

    /** A file's entry by its path from the top ("runtime/layers.txt"), or null. */
    Entry find(String path) {
        String dir = rootId;
        String[] parts = path.split("/");
        for (int i = 0; i < parts.length; i++) {
            Entry e = child(dir, parts[i]);
            if (e == null) return null;
            if (i == parts.length - 1) return e;
            if (!e.isDir()) return null;
            dir = e.id;
        }
        return null;
    }

    /**
     * Writes a file from a stream, making it if needed ({@code name}: in {@code dirId}). Truncates an existing file.
     * Made as "octet-stream" so that Android keeps the name as it is.
     */
    void write(String dirId, String name, InputStream in, byte[] buf, Runnable perChunk) throws IOException {
        write(dirId, name, in, buf, perChunk, false);
    }

    /** {@code append}: add to the end of an existing file instead of replacing it. */
    void write(String dirId, String name, InputStream in, byte[] buf, Runnable perChunk, boolean append) throws IOException {
        Entry e = child(dirId, name);
        Uri uri = e != null ? uri(e)
            : DocumentsContract.createDocument(cr, DocumentsContract.buildDocumentUriUsingTree(tree, dirId), "application/octet-stream", name);
        if (uri == null) throw new IOException("could not create " + name);
        try (OutputStream out = cr.openOutputStream(uri, append && e != null ? "wa" : "wt")) {
            if (out == null) throw new IOException("could not write " + name);
            int n;
            while ((n = in.read(buf)) > 0) {
                out.write(buf, 0, n);
                if (perChunk != null) perChunk.run();
            }
        }
    }

    /**
     * Writes a whole file from a stream: first as {@code name}.part, then put in place of {@code name}. A copy that
     * fails half way, or whose source is the very file it replaces, never leaves {@code name} cut short; a .part
     * left behind is removed. (Droidipelago's save copying and Catalog.batterySave skip .part files.)
     */
    void writeWhole(String dirId, String name, InputStream in, byte[] buf) throws IOException {
        String part = name + ".part";
        writePart(dirId, part, in, buf);
        replace(dirId, part, name);
    }

    /** Writes {@code part} from a stream; if that fails, removes what was written and rethrows. */
    void writePart(String dirId, String part, InputStream in, byte[] buf) throws IOException {
        try {
            write(dirId, part, in, buf, null);
        } catch (IOException | RuntimeException ex) {
            try {
                Entry p = child(dirId, part);
                if (p != null) delete(p);
            } catch (IOException | RuntimeException ignored) {
                // the copy's own error is the one to report
            }
            throw ex;
        }
    }

    /** Whether a picked document is the file {@code name} in {@code dirId} itself (picked from this very folder). */
    boolean isSame(Uri picked, String dirId, String name) {
        try {
            Entry e = child(dirId, name);
            return e != null && tree.getAuthority().equals(picked.getAuthority())
                && e.id.equals(DocumentsContract.getDocumentId(picked));
        } catch (RuntimeException ex) {
            return false;
        }
    }

    /**
     * Copies a picked document into {@code dirId} as {@code name} (writeWhole). Returns false, and copies nothing,
     * when the picked document already is that file.
     */
    boolean copyIn(Uri picked, String dirId, String name) throws IOException {
        if (isSame(picked, dirId, name)) return false;
        try (InputStream in = cr.openInputStream(picked)) {
            if (in == null) throw new IOException("the file could not be opened");
            writeWhole(dirId, name, in, new byte[1 << 16]);
        }
        return true;
    }

    /** Renames {@code from} to {@code to} in {@code dirId}, replacing a file of that name. */
    void replace(String dirId, String from, String to) throws IOException {
        Entry src = child(dirId, from);
        if (src == null) throw new IOException(from + " is gone");
        // The file being replaced is moved aside first and deleted only once the new one has its name, so a
        // rename that fails leaves the old file where it was. (".part": skipped by the launcher's save copying.)
        Entry old = child(dirId, to);
        String aside = to + ".old.part";
        if (old != null) {
            Entry stale = child(dirId, aside);
            if (stale != null) delete(stale);
            if (DocumentsContract.renameDocument(cr, uri(old), aside) == null) throw new IOException("could not move " + to + " aside");
        }
        Uri u;
        try {
            u = DocumentsContract.renameDocument(cr, uri(src), to);
        } catch (FileNotFoundException | RuntimeException ex) {
            u = null;
        }
        if (u == null) {
            Entry back = old == null ? null : child(dirId, aside);
            if (back != null) DocumentsContract.renameDocument(cr, uri(back), to);
            throw new IOException("could not rename " + from + " to " + to);
        }
        if (old != null) {
            try {
                Entry gone = child(dirId, aside);
                if (gone != null) delete(gone);
            } catch (IOException | RuntimeException ignored) {
                // a leftover .old.part harms nothing and goes the next time
            }
        }
    }

    void delete(Entry e) throws IOException {
        DocumentsContract.deleteDocument(cr, uri(e));
    }

    /** Free space where the folder is, or -1 if Android does not say. */
    long freeBytes() {
        String volume = rootId.contains(":") ? rootId.substring(0, rootId.indexOf(':')) : rootId;
        Uri roots = DocumentsContract.buildRootsUri(tree.getAuthority());
        String[] cols = {DocumentsContract.Root.COLUMN_DOCUMENT_ID, DocumentsContract.Root.COLUMN_AVAILABLE_BYTES};
        try (Cursor c = cr.query(roots, cols, null, null, null)) {
            while (c != null && c.moveToNext()) {
                String id = c.getString(0);
                if (id == null || c.isNull(1)) continue;
                String v = id.contains(":") ? id.substring(0, id.indexOf(':')) : id;
                if (v.equals(volume)) return c.getLong(1);
            }
        } catch (RuntimeException e) {
            // apps may not list the storage roots; ask the file system instead
        }
        try {
            java.io.File dir = "primary".equals(volume) ? android.os.Environment.getExternalStorageDirectory()
                : new java.io.File("/storage/" + volume);
            return new android.os.StatFs(dir.getPath()).getAvailableBytes();
        } catch (RuntimeException e) {
            return -1;
        }
    }
}
