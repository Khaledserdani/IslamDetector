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

public class VipxModelImporterTest {
    @Rule public TemporaryFolder temporary = new TemporaryFolder();

    @Test public void copiesAndVerifiesExactModelBytes() throws Exception {
        byte[] payload = "qwen-model".getBytes(StandardCharsets.UTF_8);
        String sha = hex(MessageDigest.getInstance("SHA-256").digest(payload));
        File staging = new File(temporary.getRoot(), "model.part");
        VipxModelImporter.copyAndVerify(new ByteArrayInputStream(payload), staging,
                payload.length, sha, null);
        assertArrayEquals(payload, Files.readAllBytes(staging.toPath()));
    }

    @Test public void rejectsIncorrectModelDigest() throws Exception {
        byte[] payload = "not-the-model".getBytes(StandardCharsets.UTF_8);
        File staging = new File(temporary.getRoot(), "model.part");
        try {
            VipxModelImporter.copyAndVerify(new ByteArrayInputStream(payload), staging,
                    payload.length, "0".repeat(64), null);
            fail("incorrect model digest must be rejected");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("SHA-256"));
        }
    }

    @Test public void rejectsIncompleteAndOversizedModelStreams() throws Exception {
        File incomplete = new File(temporary.getRoot(), "incomplete.part");
        try {
            VipxModelImporter.copyAndVerify(new ByteArrayInputStream(new byte[]{1, 2}),
                    incomplete, 3L, "unused", null);
            fail("incomplete model must be rejected");
        } catch (java.io.IOException expected) {
            assertTrue(expected.getMessage().contains("غير مكتمل"));
        }
        File oversized = new File(temporary.getRoot(), "oversized.part");
        try {
            VipxModelImporter.copyAndVerify(new ByteArrayInputStream(new byte[]{1, 2, 3}),
                    oversized, 2L, "unused", null);
            fail("oversized model must be rejected");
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
