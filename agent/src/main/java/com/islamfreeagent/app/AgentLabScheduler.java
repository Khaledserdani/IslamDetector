package com.islamfreeagent.app;

import android.content.Context;

import androidx.work.ExistingPeriodicWorkPolicy;
import androidx.work.ExistingWorkPolicy;
import androidx.work.OneTimeWorkRequest;
import androidx.work.PeriodicWorkRequest;
import androidx.work.WorkManager;

import java.util.concurrent.TimeUnit;

/** Best-effort recurring worker; Android may defer execution for power management. */
final class AgentLabScheduler {
    private static final String UNIQUE_WORK = "islam_free_agent_night_lab";
    private static final String UNIQUE_QUEUE_WORK = "islam_free_agent_lab_queue";
    private AgentLabScheduler() {}

    static void enable(Context context) {
        PeriodicWorkRequest request = new PeriodicWorkRequest.Builder(
                AgentLabWorker.class, 15, TimeUnit.MINUTES).build();
        WorkManager.getInstance(context.getApplicationContext())
                .enqueueUniquePeriodicWork(UNIQUE_WORK, ExistingPeriodicWorkPolicy.KEEP, request);
    }

    /** Start processing immediately; subsequent jobs append behind the active worker. */
    static void kick(Context context) {
        OneTimeWorkRequest request = new OneTimeWorkRequest.Builder(AgentLabWorker.class).build();
        WorkManager.getInstance(context.getApplicationContext())
                .enqueueUniqueWork(UNIQUE_QUEUE_WORK, ExistingWorkPolicy.APPEND_OR_REPLACE, request);
    }

    static void disable(Context context) {
        WorkManager.getInstance(context.getApplicationContext()).cancelUniqueWork(UNIQUE_WORK);
    }
}
