package com.islamfreeagent.app;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.List;
import java.util.UUID;

/** Durable, bounded queue for local, non-actuating DC lab calculations. */
final class AgentLabQueue {
    private static final String PREFS = "islam_free_agent_lab";
    private static final String KEY_QUEUE = "dc_queue";
    private static final int MAX_JOBS = 100;
    static final long CLAIM_TIMEOUT_MS = 30L * 60L * 1000L;

    private AgentLabQueue() {}

    static synchronized String enqueue(Context context, double volts,
                                       List<AgentDcLab.Resistor> resistors) {
        AgentDcLab.solve("0", "vcc", volts, resistors);
        SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        JSONArray jobs = read(prefs);
        if (jobs.length() >= MAX_JOBS) throw new IllegalStateException("قائمة المختبر ممتلئة (100 تجربة)");
        JSONObject job = new JSONObject();
        String id = UUID.randomUUID().toString();
        try {
            job.put("id", id);
            job.put("volts", volts);
            job.put("status", "pending");
            JSONArray rs = new JSONArray();
            for (AgentDcLab.Resistor resistor : resistors) {
                JSONObject item = new JSONObject();
                item.put("a", resistor.a);
                item.put("b", resistor.b);
                item.put("ohms", resistor.ohms);
                rs.put(item);
            }
            job.put("resistors", rs);
            jobs.put(job);
        } catch (JSONException impossible) {
            throw new IllegalStateException(impossible);
        }
        save(prefs, jobs);
        return id;
    }

    static synchronized JSONObject nextPending(Context context) {
        JSONArray jobs = read(context.getSharedPreferences(PREFS, Context.MODE_PRIVATE));
        for (int i = 0; i < jobs.length(); i++) {
            JSONObject job = jobs.optJSONObject(i);
            if (job != null && "pending".equals(job.optString("status"))) return job;
        }
        return null;
    }

    /**
     * Atomically claims one pending job. A worker killed by Android may leave a
     * claim behind; claims older than the bounded timeout are made pending again.
     */
    static synchronized JSONObject claimNext(Context context, long nowMillis) {
        SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        JSONArray jobs = read(prefs);
        boolean changed = false;
        for (int i = 0; i < jobs.length(); i++) {
            JSONObject job = jobs.optJSONObject(i);
            if (job == null) continue;
            if ("running".equals(job.optString("status"))) {
                long claimedAt = job.optLong("claimed_at_ms", 0L);
                if (claimedAt <= 0L || nowMillis - claimedAt >= CLAIM_TIMEOUT_MS) {
                    try {
                        job.put("status", "pending");
                        job.remove("claimed_at_ms");
                        changed = true;
                    } catch (JSONException impossible) {
                        throw new IllegalStateException(impossible);
                    }
                }
            }
        }
        for (int i = 0; i < jobs.length(); i++) {
            JSONObject job = jobs.optJSONObject(i);
            if (job == null || !"pending".equals(job.optString("status"))) continue;
            try {
                job.put("status", "running");
                job.put("claimed_at_ms", nowMillis);
            } catch (JSONException impossible) {
                throw new IllegalStateException(impossible);
            }
            save(prefs, jobs);
            try {
                return new JSONObject(job.toString());
            } catch (JSONException impossible) {
                throw new IllegalStateException(impossible);
            }
        }
        if (changed) save(prefs, jobs);
        return null;
    }

    static synchronized void finish(Context context, String id, JSONObject result, String error) {
        SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        JSONArray jobs = read(prefs);
        for (int i = 0; i < jobs.length(); i++) {
            JSONObject job = jobs.optJSONObject(i);
            if (job == null || !id.equals(job.optString("id"))) continue;
            try {
                job.remove("claimed_at_ms");
                if (error == null) {
                    job.put("status", "completed");
                    job.put("result", result == null ? new JSONObject() : result);
                } else {
                    job.put("status", "failed");
                    job.put("error", error.substring(0, Math.min(300, error.length())));
                }
            } catch (JSONException impossible) {
                throw new IllegalStateException(impossible);
            }
            save(prefs, jobs);
            return;
        }
    }

    static synchronized String summary(Context context) {
        JSONArray jobs = read(context.getSharedPreferences(PREFS, Context.MODE_PRIVATE));
        int pending = 0, running = 0, completed = 0, failed = 0;
        for (int i = 0; i < jobs.length(); i++) {
            JSONObject job = jobs.optJSONObject(i);
            if (job == null) continue;
            switch (job.optString("status")) {
                case "pending": pending++; break;
                case "running": running++; break;
                case "completed": completed++; break;
                case "failed": failed++; break;
                default: break;
            }
        }
        return "تجارب المختبر: " + jobs.length() + " • انتظار: " + pending
                + " • قيد التنفيذ: " + running + " • مكتملة: " + completed + " • فاشلة: " + failed;
    }

    private static JSONArray read(SharedPreferences prefs) {
        try {
            return new JSONArray(prefs.getString(KEY_QUEUE, "[]"));
        } catch (JSONException error) {
            return new JSONArray();
        }
    }

    private static void save(SharedPreferences prefs, JSONArray jobs) {
        if (!prefs.edit().putString(KEY_QUEUE, jobs.toString()).commit()) {
            throw new IllegalStateException("تعذر حفظ قائمة المختبر");
        }
    }
}
