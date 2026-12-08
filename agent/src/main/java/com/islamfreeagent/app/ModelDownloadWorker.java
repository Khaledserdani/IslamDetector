package com.islamfreeagent.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.Context;
import android.content.pm.ServiceInfo;
import android.os.Build;

import androidx.core.app.NotificationCompat;
import androidx.work.Data;
import androidx.work.ForegroundInfo;
import androidx.work.Worker;
import androidx.work.WorkerParameters;

import java.io.File;
import java.util.concurrent.ExecutionException;

/** Persistent, unique WorkManager job for the resumable on-device Qwen3 download. */
public final class ModelDownloadWorker extends Worker {
    static final String UNIQUE_WORK_NAME = "islam_qwen3_model_download";
    static final String KEY_PROGRESS = "progress";
    static final String KEY_ERROR = "error";
    private static final String CHANNEL_ID = "islam_local_model_download";
    private static final int NOTIFICATION_ID = 2604;
    private ResumableModelDownloader downloader;

    public ModelDownloadWorker(Context context, WorkerParameters params) {
        super(context, params);
    }

    @Override public Result doWork() {
        try {
            setForegroundAsync(foregroundInfo(0)).get();
            downloader = new ResumableModelDownloader(getApplicationContext());
            final boolean[] completed = {false};
            final String[] failure = {null};
            downloader.download(new ResumableModelDownloader.Listener() {
                private int lastPercent = -1;
                @Override public void onProgress(long downloaded, long total, String message) {
                    int percent = total <= 0 ? 0 : (int) Math.min(99, downloaded * 100L / total);
                    if (percent != lastPercent) {
                        lastPercent = percent;
                        setProgressAsync(new Data.Builder().putInt(KEY_PROGRESS, percent)
                                .putLong("downloaded", downloaded).putLong("total", total).build());
                        try { setForegroundAsync(foregroundInfo(percent)); } catch (Exception ignored) {}
                    }
                }
                @Override public void onComplete(File modelFile) { completed[0] = true; }
                @Override public void onFailure(String message, long preservedBytes) {
                    failure[0] = message + "\nالمحفوظ للاستكمال: " + preservedBytes + " بايت.";
                }
            });
            if (isStopped()) return Result.failure();
            if (completed[0]) return Result.success(new Data.Builder().putInt(KEY_PROGRESS, 100).build());
            // A transient network failure keeps the partial file and retries with WorkManager's
            // exponential backoff. Stop after a bounded number of worker attempts.
            if (failure[0] != null && getRunAttemptCount() < 5) return Result.retry();
            return Result.failure(new Data.Builder().putString(KEY_ERROR,
                    failure[0] == null ? "توقف التنزيل قبل اكتمال الملف؛ الجزء المحفوظ باقٍ للاستكمال." : failure[0]).build());
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            return Result.retry();
        } catch (ExecutionException | RuntimeException error) {
            return Result.failure(new Data.Builder().putString(KEY_ERROR,
                    error.getMessage() == null ? "تعذر تشغيل مهمة تنزيل النموذج." : error.getMessage()).build());
        }
    }

    @Override public void onStopped() {
        if (downloader != null) downloader.cancel();
        super.onStopped();
    }

    private ForegroundInfo foregroundInfo(int progress) {
        createChannel();
        Notification notification = new NotificationCompat.Builder(getApplicationContext(), CHANNEL_ID)
                .setSmallIcon(android.R.drawable.stat_sys_download)
                .setContentTitle("إسلام • تنزيل الذكاء المحلي")
                .setContentText("تنزيل Qwen3-0.6B: " + progress + "%")
                .setProgress(100, progress, false)
                .setOngoing(true)
                .setOnlyAlertOnce(true)
                .setPriority(NotificationCompat.PRIORITY_LOW)
                .build();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            return new ForegroundInfo(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        }
        return new ForegroundInfo(NOTIFICATION_ID, notification);
    }

    private void createChannel() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return;
        NotificationManager manager = (NotificationManager) getApplicationContext()
                .getSystemService(Context.NOTIFICATION_SERVICE);
        if (manager != null) manager.createNotificationChannel(new NotificationChannel(
                CHANNEL_ID, "تنزيل نموذج الذكاء المحلي", NotificationManager.IMPORTANCE_LOW));
    }
}
