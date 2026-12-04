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
    static final String PREFS = "folder", KEY = "tree";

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

    private Folder(Context ctx, Uri tree) {
        this.tree = tree;
        this.rootId = DocumentsContract.getTreeDocumentId(tree);
        this.cr = ctx.getContentResolver();
    }

    /** The folder chosen earlier, if the app still has permission for it. */
    static Folder load(Context ctx) {
        String s = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY, null);
        if (s == null) return null;
        Uri uri = Uri.parse(s);
        for (UriPermission p : ctx.getContentResolver().getPersistedUriPermissions()) {
            if (p.getUri().equals(uri) && p.isReadPermission() && p.isWritePermission()) return new Folder(ctx, uri);
        }
        return null;
    }

    /** Keeps the folder the player picked. Returns null (and lets go of it) if it is not a Droidipelago folder. */
    static Folder adopt(Context ctx, Uri uri) {
        int flags = Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
        ctx.getContentResolver().takePersistableUriPermission(uri, flags);
        Folder f = new Folder(ctx, uri);
        if (!f.looksRight()) {
            ctx.getContentResolver().releasePersistableUriPermission(uri, flags);
            return null;
        }
        SharedPreferences prefs = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        String old = prefs.getString(KEY, null);
        if (old != null && !old.equals(uri.toString())) {
            try {
                ctx.getContentResolver().releasePersistableUriPermission(Uri.parse(old), flags);
            } catch (SecurityException e) {
                // already gone
            }
        }
        prefs.edit().putString(KEY, uri.toString()).apply();
        return f;
    }

    boolean looksRight() {
        try {
            return child(rootId, "Droidipelago.sh") != null
                || (child(rootId, "patches") != null && child(rootId, "roms") != null);
        } catch (RuntimeException e) {
            return false;
        }
    }

    /** Where the folder is, for people: "Internal storage / Download / Droidipelago". */
    String describe() {
        String id = rootId;
        int colon = id.indexOf(':');
        String volume = colon < 0 ? id : id.substring(0, colon);
        String path = colon < 0 ? "" : id.substring(colon + 1);
        String where = "primary".equals(volume) ? "Internal storage" : "SD card";
        return path.isEmpty() ? where : where + " / " + path.replace("/", " / ");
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

    /** A text file's content, or null if there is no such file. */
    String readText(String dirId, String name) {
        Entry e = child(dirId, name);
        if (e == null) return null;
        try (InputStream in = open(e)) {
            ByteArrayOutputStream b = new ByteArrayOutputStream();
            byte[] buf = new byte[8192];
            int n;
            while ((n = in.read(buf)) > 0 && b.size() < 1 << 20) b.write(buf, 0, n);
            return b.toString(StandardCharsets.UTF_8.name());
        } catch (IOException ex) {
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
}
