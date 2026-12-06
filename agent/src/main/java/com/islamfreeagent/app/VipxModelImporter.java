package com.islamfreeagent.app;

import android.content.Context;
import android.net.Uri;
import android.system.ErrnoException;
import android.system.Os;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;

/** Imports the exact Qwen3 file already held in VIP X without a second network download. */
final class VipxModelImporter {
    static final Uri VIPX_MODEL_URI =
            Uri.parse("content://com.vipx.ultimate.qwenmodel/qwen3");

    interface ProgressListener {
        void onProgress(long copiedBytes, long totalBytes);
    }

    private VipxModelImporter() {}

    static File importModel(Context context, File destination, ProgressListener listener) throws Exception {
        if (context == null || destination == null || destination.getParentFile() == null) {
            throw new IOException("مسار حفظ النموذج غير متاح");
        }
        File directory = destination.getParentFile();
        if (!directory.exists() && !directory.mkdirs()) {
            throw new IOException("تعذر إنشاء مجلد النموذج");
        }
        File staging = new File(directory, OnDeviceModelSpec.FILE_NAME + ".vipx-import.part");
        try (InputStream input = context.getContentResolver().openInputStream(VIPX_MODEL_URI)) {
            if (input == null) throw new IOException("لم يوفّر VIP X ملف النموذج المحلي");
            copyAndVerify(input, staging, OnDeviceModelSpec.EXPECTED_BYTES,
                    OnDeviceModelSpec.EXPECTED_SHA256, listener);
            try {
                // POSIX rename atomically replaces the old file on the same filesystem.
                // If it fails, the previous destination remains intact.
                Os.rename(staging.getAbsolutePath(), destination.getAbsolutePath());
            } catch (ErrnoException error) {
                throw new IOException("تعذر اعتماد نسخة النموذج المستوردة؛ بقي الملف السابق دون تغيير", error);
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
                if (copied > expectedBytes) {
                    throw new IOException("ملف VIP X أكبر من الحجم المعتمد للنموذج");
                }
                output.write(buffer, 0, count);
                if (listener != null) listener.onProgress(copied, expectedBytes);
            }
            output.flush();
            output.getFD().sync();
        }
        if (copied != expectedBytes || !staging.isFile() || staging.length() != expectedBytes) {
            throw new IOException("ملف VIP X غير مكتمل؛ لم نعتمده داخل إسلام");
        }
        try (InputStream check = new FileInputStream(staging)) {
            String actual = OnDeviceModelSpec.sha256(check);
            if (!MessageDigest.isEqual(
                    actual.getBytes(java.nio.charset.StandardCharsets.US_ASCII),
                    expectedSha256.getBytes(java.nio.charset.StandardCharsets.US_ASCII))) {
                throw new IOException("فشل SHA-256 لنسخة VIP X؛ لم نعتمد الملف");
            }
        }
    }
}
