package com.islamdetector.app;

import org.json.JSONObject;

/** Parses device status without allowing invalid or non-finite readings to remain visible. */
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
        boolean responsePresent = root != null;
        if (root == null) root = new JSONObject();
        JSONObject data = root.optJSONObject("data");
        if (data == null) data = root;

        // A reachable HTTP endpoint is not enough: the device must also report success
        // and readiness before any measurement can be treated as a field observation.
        boolean valid = responsePresent
                && root.optBoolean("ok", true)
                && root.optBoolean("valid", true)
                && root.optBoolean("hardware_ready", true)
                && data.optBoolean("valid", true);

        double signal = number(data, "surface_signal", "signal", "surface", "raw", "amplitude");
        double confidence = boundedNumber(data, 0.0, 100.0,
                "confidence_percent", "confidence");
        double depth = boundedNumber(data, 0.0, Double.MAX_VALUE,
                "predicted_depth_cm", "depth_cm", "depth");
        double calibration = boundedNumber(data, 0.0, 100.0,
                "calibration_percent", "calibration");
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

    private static double boundedNumber(JSONObject object, double min, double max, String... keys) {
        double value = number(object, keys);
        return !Double.isNaN(value) && value >= min && value <= max ? value : Double.NaN;
    }

    private static double number(JSONObject object, String... keys) {
        for (String key : keys) {
            if (!object.has(key) || object.isNull(key)) continue;
            Object value = object.opt(key);
            double parsed;
            if (value instanceof Number) {
                parsed = ((Number) value).doubleValue();
            } else {
                try {
                    parsed = Double.parseDouble(String.valueOf(value));
                } catch (RuntimeException ignored) {
                    // Try the next supported alias.
                    continue;
                }
            }
            if (!Double.isNaN(parsed) && !Double.isInfinite(parsed)) return parsed;
        }
        return Double.NaN;
    }
}
