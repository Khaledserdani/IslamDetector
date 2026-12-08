package com.islamfreeagent.app;

import android.system.ErrnoException;
import android.system.Os;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;

/** Imports a user-selected local Qwen model file; it has no dependency on any other app. */
final class LocalModelFileImporter {
    interface ProgressListener {
        void onProgress(long copiedBytes, long totalBytes);
    }

    private LocalModelFileImporter() {}

    static File importModel(InputStream input, File destination, ProgressListener listener) throws Exception {
        if (input == null || destination == null || destination.getParentFile() == null) {
            throw new IOException("ملف النموذج أو مسار الحفظ غير متاح");
        }
        File directory = destination.getParentFile();
        if (!directory.exists() && !directory.mkdirs()) {
            throw new IOException("تعذر إنشاء مجلد النموذج");
        }
        File staging = new File(directory, OnDeviceModelSpec.FILE_NAME + ".import.part");
        try {
            copyAndVerify(input, staging, OnDeviceModelSpec.EXPECTED_BYTES,
                    OnDeviceModelSpec.EXPECTED_SHA256, listener);
            try {
                Os.rename(staging.getAbsolutePath(), destination.getAbsolutePath());
            } catch (ErrnoException error) {
                throw new IOException("تعذر اعتماد الملف الجديد؛ بقيت النسخة السابقة دون تغيير", error);
            }
            return destination;
        } catch (Exception error) {
            if (staging.exists()) staging.delete();
            throw error;
        }
    }

    static void copyAndVerify(
            InputStream input,
            File staging,
            long expectedBytes,
            String expectedSha256,
            ProgressListener listener
    ) throws Exception {
        long copied = 0L;
        try (FileOutputStream output = new FileOutputStream(staging, false)) {
            byte[] buffer = new byte[1024 * 1024];
            int count;
            while ((count = input.read(buffer)) != -1) {
                copied += count;
                if (copied > expectedBytes) throw new IOException("الملف أكبر من الحجم المعتمد للنموذج");
                output.write(buffer, 0, count);
                if (listener != null) listener.onProgress(copied, expectedBytes);
            }
            output.flush();
            output.getFD().sync();
        }
        if (copied != expectedBytes || !staging.isFile() || staging.length() != expectedBytes) {
            throw new IOException("ملف النموذج غير مكتمل؛ لم نعتمده داخل إسلام");
        }
        try (InputStream check = new FileInputStream(staging)) {
            String actual = OnDeviceModelSpec.sha256(check);
            if (!MessageDigest.isEqual(
                    actual.getBytes(java.nio.charset.StandardCharsets.US_ASCII),
                    expectedSha256.getBytes(java.nio.charset.StandardCharsets.US_ASCII))) {
                throw new IOException("فشل SHA-256؛ الملف المختار ليس نسخة النموذج المعتمدة");
            }
        }
    }
}
