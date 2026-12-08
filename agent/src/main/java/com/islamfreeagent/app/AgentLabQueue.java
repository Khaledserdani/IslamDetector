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
        if (!Double.isFinite(volts) || Math.abs(volts) > 10000.0) {
            throw new IllegalArgumentException("جهد المصدر خارج الحد الآمن للمحاكاة");
        }
        if (resistors == null || resistors.isEmpty() || resistors.size() > 100) {
            throw new IllegalArgumentException("يسمح من مقاومة واحدة إلى 100 مقاومة");
        }
        AgentDcLab.solve("0", "vcc", volts, resistors);
        SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        JSONArray jobs = read(prefs);
        pruneTerminalJobs(jobs);
        if (jobs.length() >= MAX_JOBS) throw new IllegalStateException("قائمة المختبر ممتلئة بتجارب لم تنتهِ؛ لم نحذف أي تجربة معلقة");
        JSONObject job = new JSONObject();
        String id = UUID.randomUUID().toString();
        try {
            job.put("id", id);
            job.put("job_type", "dc_resistive");
            job.put("volts", volts);
            job.put("status", "pending");
            job.put("attempts", 0);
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

    /** Persist a validated shared-coil Mono Spiral calculation for automatic, non-actuating lab work. */
    static synchronized String enqueueMonoSpiral(Context context, MonoSpiralPiPulseInput input) {
        if (input == null) throw new IllegalArgumentException("إعداد محاكاة Mono Spiral مطلوب");
        input.validate();
        SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        JSONArray jobs = read(prefs);
        pruneTerminalJobs(jobs);
        if (jobs.length() >= MAX_JOBS) throw new IllegalStateException("قائمة المختبر ممتلئة بتجارب لم تنتهِ؛ لم نحذف أي تجربة معلقة");
        String id = UUID.randomUUID().toString();
        JSONObject job = new JSONObject();
        try {
            job.put("id", id);
            job.put("job_type", "mono_spiral_pi");
            job.put("model_version", "shared_mono_spiral_rl_v1");
            job.put("status", "pending");
            job.put("attempts", 0);
            job.put("coil_resistance_ohm", input.coilResistanceOhm);
            job.put("coil_inductance_h", input.coilInductanceH);
            job.put("target_resistance_ohm", input.targetResistanceOhm);
            job.put("target_inductance_h", input.targetInductanceH);
            job.put("mutual_inductance_h", input.mutualInductanceH);
            job.put("supply_voltage_v", input.supplyVoltageV);
            job.put("pulse_width_s", input.pulseWidthS);
            job.put("clamp_resistance_ohm", input.clampResistanceOhm == null
                    ? JSONObject.NULL : input.clampResistanceOhm);
            job.put("clamp_voltage_v", input.clampVoltageV == null
                    ? JSONObject.NULL : input.clampVoltageV);
            job.put("driver_series_resistance_ohm", input.driverSeriesResistanceOhm);
            job.put("afe_recovery_s", input.afeRecoveryS);
            job.put("sample_start_s", input.sampleStartS);
            job.put("sample_stop_s", input.sampleStopS);
            job.put("time_step_s", input.timeStepS);
            jobs.put(job);
        } catch (JSONException impossible) {
            throw new IllegalStateException(impossible);
        }
        save(prefs, jobs);
        return id;
    }

    static MonoSpiralPiPulseInput monoSpiralInputFromJob(JSONObject job) throws JSONException {
        Object clampRValue = job.opt("clamp_resistance_ohm");
        Object clampVValue = job.opt("clamp_voltage_v");
        Double clampR = clampRValue == null || clampRValue == JSONObject.NULL
                ? null : ((Number) clampRValue).doubleValue();
        Double clampV = clampVValue == null || clampVValue == JSONObject.NULL
                ? null : ((Number) clampVValue).doubleValue();
        return new MonoSpiralPiPulseInput(
                job.getDouble("coil_resistance_ohm"),
                job.getDouble("coil_inductance_h"),
                job.getDouble("target_resistance_ohm"),
                job.getDouble("target_inductance_h"),
                job.getDouble("mutual_inductance_h"),
                job.getDouble("supply_voltage_v"),
                job.getDouble("pulse_width_s"),
                clampR, clampV,
                job.getDouble("driver_series_resistance_ohm"),
                job.getDouble("afe_recovery_s"),
                job.getDouble("sample_start_s"),
                job.getDouble("sample_stop_s"),
                job.getDouble("time_step_s"));
    }

    /** Remove oldest terminal jobs only when capacity is needed; pending/running work is never discarded. */
    private static void pruneTerminalJobs(JSONArray jobs) {
        for (int i = 0; jobs.length() >= MAX_JOBS && i < jobs.length();) {
            JSONObject job = jobs.optJSONObject(i);
            String status = job == null ? "" : job.optString("status");
            if ("completed".equals(status) || "failed".equals(status)) {
                jobs.remove(i);
            } else {
                i++;
            }
        }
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
     * Claims one pending job with a unique fencing token. Expired claims can be
     * recovered after worker interruption; a stale worker cannot finish a newer claim.
     */
    static synchronized JSONObject claimNext(Context context, long nowMillis) {
        SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        JSONArray jobs = read(prefs);
        boolean changed = false;
        for (int i = 0; i < jobs.length(); i++) {
            JSONObject job = jobs.optJSONObject(i);
            if (job == null || !"running".equals(job.optString("status"))) continue;
            long claimedAt = job.optLong("claimed_at_ms", 0L);
            // A future timestamp may mean the device clock moved backwards; do not steal it.
            if (claimedAt <= 0L || (nowMillis >= claimedAt
                    && nowMillis - claimedAt >= CLAIM_TIMEOUT_MS)) {
                try {
                    job.put("status", "pending");
                    job.remove("claimed_at_ms");
                    job.remove("claim_token");
                    changed = true;
                } catch (JSONException impossible) {
                    throw new IllegalStateException(impossible);
                }
            }
        }
        for (int i = 0; i < jobs.length(); i++) {
            JSONObject job = jobs.optJSONObject(i);
            if (job == null || !"pending".equals(job.optString("status"))) continue;
            try {
                job.put("status", "running");
                job.put("claimed_at_ms", nowMillis);
                job.put("attempts", Math.max(0, job.optInt("attempts", 0)) + 1);
                job.put("claim_token", UUID.randomUUID().toString());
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

    /** Returns false when a stale worker presents an obsolete claim token. */
    static synchronized boolean finish(Context context, String id, String claimToken,
                                        JSONObject result, String error) {
        if (id == null || claimToken == null || claimToken.isEmpty()) return false;
        SharedPreferences prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        JSONArray jobs = read(prefs);
        for (int i = 0; i < jobs.length(); i++) {
            JSONObject job = jobs.optJSONObject(i);
            if (job == null || !id.equals(job.optString("id"))) continue;
            if (!"running".equals(job.optString("status"))
                    || !claimToken.equals(job.optString("claim_token"))) return false;
            try {
                job.remove("claimed_at_ms");
                job.remove("claim_token");
                if (error == null) {
                    job.put("status", "completed");
                    job.put("result", result == null ? new JSONObject() : result);
                    job.remove("error");
                } else {
                    job.put("status", "failed");
                    job.put("error", error.substring(0, Math.min(300, error.length())));
                }
            } catch (JSONException impossible) {
                throw new IllegalStateException(impossible);
            }
            save(prefs, jobs);
            return true;
        }
        return false;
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
        String stored = prefs.getString(KEY_QUEUE, "[]");
        try {
            return new JSONArray(stored);
        } catch (JSONException error) {
            // Never silently replace an unreadable queue with an empty one: that would lose work.
            throw new IllegalStateException("بيانات قائمة المختبر تالفة؛ أوقفنا التعديل لحماية التجارب المحفوظة", error);
        }
    }

    private static void save(SharedPreferences prefs, JSONArray jobs) {
        if (!prefs.edit().putString(KEY_QUEUE, jobs.toString()).commit()) {
            throw new IllegalStateException("تعذر حفظ قائمة المختبر");
        }
    }
}
