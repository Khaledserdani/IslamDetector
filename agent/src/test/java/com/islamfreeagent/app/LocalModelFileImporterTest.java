package com.islamfreeagent.app;

import static org.junit.Assert.*;

import java.io.ByteArrayInputStream;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;

import org.junit.Rule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;

public class LocalModelFileImporterTest {
    @Rule public TemporaryFolder temporary = new TemporaryFolder();

    @Test public void copiesAndVerifiesExactModelBytes() throws Exception {
        byte[] payload = "qwen-model".getBytes(StandardCharsets.UTF_8);
        String sha = hex(MessageDigest.getInstance("SHA-256").digest(payload));
        File staging = new File(temporary.getRoot(), "model.part");
        LocalModelFileImporter.copyAndVerify(new ByteArrayInputStream(payload), staging,
                payload.length, sha, null);
        assertArrayEquals(payload, Files.readAllBytes(staging.toPath()));
    }

    @Test public void rejectsIncorrectDigest() throws Exception {
        byte[] payload = "not-the-model".getBytes(StandardCharsets.UTF_8);
        try {
            LocalModelFileImporter.copyAndVerify(new ByteArrayInputStream(payload),
                    new File(temporary.getRoot(), "bad.part"), payload.length, "0".repeat(64), null);
            fail("incorrect digest must be rejected");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("SHA-256"));
        }
    }

    @Test public void rejectsIncompleteAndOversizedFiles() throws Exception {
        try {
            LocalModelFileImporter.copyAndVerify(new ByteArrayInputStream(new byte[]{1, 2}),
                    new File(temporary.getRoot(), "short.part"), 3L, "unused", null);
            fail("incomplete file must be rejected");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("غير مكتمل"));
        }
        try {
            LocalModelFileImporter.copyAndVerify(new ByteArrayInputStream(new byte[]{1, 2, 3}),
                    new File(temporary.getRoot(), "large.part"), 2L, "unused", null);
            fail("oversized file must be rejected");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("أكبر"));
        }
    }

    private static String hex(byte[] bytes) {
        StringBuilder result = new StringBuilder();
        for (byte value : bytes) result.append(String.format(java.util.Locale.US, "%02x", value & 0xff));
        return result.toString();
    }
}
