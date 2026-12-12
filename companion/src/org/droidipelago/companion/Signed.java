package org.droidipelago.companion;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.util.Base64;
import java.util.HashMap;
import java.util.Map;

/**
 * Who made a release, not only whether it arrived whole. Each release has Droidipelago-files.txt (every file in
 * Droidipelago.zip with its sha256 and size, and the release's tag), and the maintainer signs that list on their own
 * computer with the project's release key (tools/sign-release.sh), which never goes to GitHub. This app carries
 * the key's public half (Updates.RELEASE_KEY) and, once that is set, puts in the player's folder only files that
 * are in a list the key signed, with that exact checksum. A release changed by someone else (on GitHub, or on the
 * way) is then refused, even with checksums that match its own zip. The app itself is protected by Android: an
 * update must be signed with the same key as the app already installed.
 *
 * ECDSA P-256 with SHA-256 (what `openssl dgst -sha256 -sign` makes from an EC key; Android has it from its
 * first versions). No Android in this class: companion/test/UnitTests.java tests it on a PC, with an openssl
 * signature too.
 */
final class Signed {
    static final String FILES = "Droidipelago-files.txt", SIG = ".sig";

    private Signed() {}

    /** The signed list: the release's tag, and each file's sha256 (lower-case hex) and size by its path in the zip. */
    static final class Manifest {
        String tag = "";
        final Map<String, String> sha = new HashMap<>();
        final Map<String, Long> size = new HashMap<>();
    }

    /** Whether {@code sig} is the release key's signature of {@code data}. {@code key}: base64 of the DER public key. */
    static boolean verify(byte[] data, byte[] sig, String key) {
        try {
            PublicKey pk = KeyFactory.getInstance("EC").generatePublic(new X509EncodedKeySpec(Base64.getDecoder().decode(key.trim())));
            Signature s = Signature.getInstance("SHA256withECDSA");
            s.initVerify(pk);
            s.update(data);
            return s.verify(sig);
        } catch (GeneralSecurityException | IllegalArgumentException e) {
            return false;
        }
    }

    /**
     * Reads the list: "# tag <tag>" names the release, every other line is "sha256 size path" (the path may hold
     * spaces), anything else is refused as a list that is not this format.
     */
    static Manifest parse(byte[] data) throws java.io.IOException {
        Manifest m = new Manifest();
        for (String line : new String(data, StandardCharsets.UTF_8).split("\n")) {
            if (line.isEmpty()) continue;
            if (line.startsWith("#")) {
                if (line.startsWith("# tag ")) m.tag = line.substring(6).trim();
                continue;
            }
            String[] p = line.split(" ", 3);
            if (p.length != 3 || !p[0].matches("[0-9a-f]{64}") || !p[1].matches("[0-9]{1,15}") || p[2].isEmpty()) {
                throw new java.io.IOException("the release's file list could not be read");
            }
            m.sha.put(p[2], p[0]);
            m.size.put(p[2], Long.parseLong(p[1]));
        }
        if (m.tag.isEmpty() || m.sha.isEmpty()) throw new java.io.IOException("the release's file list is incomplete");
        return m;
    }
}
