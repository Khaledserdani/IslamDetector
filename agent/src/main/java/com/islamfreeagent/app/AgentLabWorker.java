package com.islamfreeagent.app;

import android.content.Context;

import androidx.annotation.NonNull;
import androidx.work.Worker;
import androidx.work.WorkerParameters;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;

public final class AgentLabWorker extends Worker {
    public AgentLabWorker(@NonNull Context context, @NonNull WorkerParameters params) {
        super(context, params);
    }

    @NonNull @Override public Result doWork() {
        // No hard-coded night cutoff: process queued work whenever Android schedules this worker.
        JSONObject job = AgentLabQueue.claimNext(getApplicationContext(), System.currentTimeMillis());
        if (job == null) return Result.success();
        String id = job.optString("id", "");
        String claimToken = job.optString("claim_token", "");
        try {
            JSONArray rows = job.getJSONArray("resistors");
            ArrayList<AgentDcLab.Resistor> resistors = new ArrayList<>();
            for (int i = 0; i < rows.length(); i++) {
                JSONObject row = rows.getJSONObject(i);
                resistors.add(new AgentDcLab.Resistor(
                        row.getString("a"), row.getString("b"), row.getDouble("ohms")));
            }
            AgentDcLab.Result solved = AgentDcLab.solve(
                    "0", "vcc", job.getDouble("volts"), resistors);
            JSONObject output = new JSONObject();
            JSONObject voltages = new JSONObject();
            for (java.util.Map.Entry<String, Double> entry : solved.nodeVoltages.entrySet()) {
                voltages.put(entry.getKey(), entry.getValue());
            }
            output.put("node_voltages_v", voltages);
            output.put("source_current_a", solved.sourceCurrentAmps);
            output.put("max_kcl_residual_a", solved.maximumKclResidualAmps);
            AgentLabQueue.finish(getApplicationContext(), id, claimToken, output, null);
            return Result.success();
        } catch (Exception error) {
            AgentLabQueue.finish(getApplicationContext(), id, claimToken, null,
                    error.getMessage() == null ? error.getClass().getSimpleName() : error.getMessage());
            return Result.success();
        }
    }
}
