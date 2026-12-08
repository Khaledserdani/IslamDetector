package com.islamdetector.app;

import org.json.JSONObject;

/** Parses device status without allowing invalid or unavailable readings to remain visible. */
final class DetectorStatusParser {
    static final class Status {
        final boolean valid;
        final boolean calibrated;
        final double surfaceSignal;
        final double confidencePercent;
        final double predictedDepthCm;
        final double calibrationPercent;
        final String device;

        Status(boolean valid, boolean calibrated, double surfaceSignal,
               double confidencePercent, double predictedDepthCm,
               double calibrationPercent, String device) {
            this.valid = valid;
            this.calibrated = calibrated;
            this.surfaceSignal = surfaceSignal;
            this.confidencePercent = confidencePercent;
            this.predictedDepthCm = predictedDepthCm;
            this.calibrationPercent = calibrationPercent;
            this.device = device;
        }
    }

    private DetectorStatusParser() {}

    static Status parse(JSONObject root) {
        if (root == null) root = new JSONObject();
        JSONObject data = root.optJSONObject("data");
        if (data == null) data = root;
        boolean valid = root.optBoolean("valid", true)
                && root.optBoolean("hardware_ready", true);
        double signal = number(data, "surface_signal", "signal", "surface", "raw", "amplitude");
        double confidence = number(data, "confidence_percent", "confidence");
        double depth = number(data, "predicted_depth_cm", "depth_cm", "depth");
        double calibration = number(data, "calibration_percent", "calibration");
        boolean calibrated = valid && data.optBoolean("calibrated", false);
        String device = root.optString("device", data.optString("device", ""));
        if (!valid) {
            signal = Double.NaN;
            confidence = Double.NaN;
            depth = Double.NaN;
            calibration = Double.NaN;
            calibrated = false;
        }
        return new Status(valid, calibrated, signal, confidence, depth, calibration, device);
    }

    private static double number(JSONObject object, String... keys) {
        for (String key : keys) {
            if (!object.has(key) || object.isNull(key)) continue;
            Object value = object.opt(key);
            if (value instanceof Number) return ((Number) value).doubleValue();
            try {
                return Double.parseDouble(String.valueOf(value));
            } catch (RuntimeException ignored) {
                // Try the next supported alias.
            }
        }
        return Double.NaN;
    }
}
