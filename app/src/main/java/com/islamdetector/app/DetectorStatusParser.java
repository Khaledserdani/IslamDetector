package com.islamdetector.app;

import org.json.JSONObject;

/** Parses device status without allowing invalid or non-finite readings to remain visible. */
final class DetectorStatusParser {
    static final class Status {
        final boolean valid;
        final boolean calibrated;
        final boolean apiOk;
        final boolean hardwareReady;
        final double surfaceSignal;
        final double confidencePercent;
        final double predictedDepthCm;
        final double calibrationPercent;
        final String device;

        Status(boolean valid, boolean calibrated, boolean apiOk, boolean hardwareReady,
               double surfaceSignal, double confidencePercent, double predictedDepthCm,
               double calibrationPercent, String device) {
            this.valid = valid;
            this.calibrated = calibrated;
            this.apiOk = apiOk;
            this.hardwareReady = hardwareReady;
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

        // Fail closed: readiness and success must be explicit JSON booleans.
        // A missing flag is not evidence that the hardware or measurement is valid.
        boolean ok = isExplicitTrue(root, "ok");
        boolean hardwareReady = isExplicitTrue(root, "hardware_ready");
        boolean rootValidityPresent = root.has("valid");
        boolean dataValidityPresent = data.has("valid");
        boolean rootValidity = !rootValidityPresent || isExplicitTrue(root, "valid");
        boolean dataValidity = !dataValidityPresent || isExplicitTrue(data, "valid");
        boolean hasValidMeasurementFlag =
                (rootValidityPresent && isExplicitTrue(root, "valid"))
                || (dataValidityPresent && isExplicitTrue(data, "valid"));

        double signal = number(data, "surface_signal", "signal", "surface", "raw", "amplitude");
        double confidence = boundedNumber(data, 0.0, 100.0,
                "confidence_percent", "confidence");
        double depth = boundedNumber(data, 0.0, Double.MAX_VALUE,
                "predicted_depth_cm", "depth_cm", "depth");
        double calibration = boundedNumber(data, 0.0, 100.0,
                "calibration_percent", "calibration");

        // A valid measurement must contain an actual finite surface-signal sample.
        boolean valid = responsePresent && ok && hardwareReady
                && rootValidity && dataValidity && hasValidMeasurementFlag
                && !Double.isNaN(signal);
        boolean calibrated = valid && data.optBoolean("calibrated", false);
        String device = root.optString("device", data.optString("device", ""));

        if (!valid) {
            signal = Double.NaN;
            confidence = Double.NaN;
            depth = Double.NaN;
            calibration = Double.NaN;
            calibrated = false;
        }
        return new Status(valid, calibrated, ok, hardwareReady,
                signal, confidence, depth, calibration, device);
    }

    private static boolean isExplicitTrue(JSONObject object, String key) {
        if (object == null || !object.has(key) || object.isNull(key)) return false;
        return object.opt(key) instanceof Boolean && object.optBoolean(key, false);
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
