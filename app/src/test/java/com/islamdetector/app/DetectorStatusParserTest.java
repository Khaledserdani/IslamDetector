package com.islamdetector.app;

import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;

import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
public class DetectorStatusParserTest {
    @Test public void hardwareNotReadyClearsAllNumericReadings() throws Exception {
        JSONObject root = new JSONObject(
                "{\"ok\":true,\"device\":\"ISLAM2-ESP32S3\",\"hardware_ready\":false," +
                "\"data\":{\"surface_signal\":12.5,\"confidence_percent\":90," +
                "\"predicted_depth_cm\":22,\"calibrated\":true}}");
        DetectorStatusParser.Status status = DetectorStatusParser.parse(root);
        assertFalse(status.valid);
        assertTrue(status.apiOk);
        assertFalse(status.hardwareReady);
        assertFalse(status.calibrated);
        assertTrue(Double.isNaN(status.surfaceSignal));
        assertTrue(Double.isNaN(status.confidencePercent));
        assertTrue(Double.isNaN(status.predictedDepthCm));
        assertEquals("ISLAM2-ESP32S3", status.device);
    }

    @Test public void explicitlyInvalidEndpointCannotExposeStaleNumbers() throws Exception {
        JSONObject root = new JSONObject(
                "{\"ok\":true,\"valid\":false,\"data\":{\"surface_signal\":8," +
                "\"confidence_percent\":70,\"predicted_depth_cm\":15}}");
        DetectorStatusParser.Status status = DetectorStatusParser.parse(root);
        assertFalse(status.valid);
        assertTrue(Double.isNaN(status.surfaceSignal));
        assertTrue(Double.isNaN(status.confidencePercent));
        assertTrue(Double.isNaN(status.predictedDepthCm));
    }

    @Test public void failedApiResponseCannotBeTreatedAsValidMeasurement() throws Exception {
        JSONObject root = new JSONObject(
                "{\"ok\":false,\"data\":{\"surface_signal\":12.5,\"confidence_percent\":90}}");
        DetectorStatusParser.Status status = DetectorStatusParser.parse(root);
        assertFalse(status.valid);
        assertTrue(Double.isNaN(status.surfaceSignal));
        assertTrue(Double.isNaN(status.confidencePercent));
    }

    @Test public void nestedInvalidFlagAlsoInvalidatesTheMeasurement() throws Exception {
        JSONObject root = new JSONObject(
                "{\"ok\":true,\"hardware_ready\":true,\"data\":{\"valid\":false," +
                "\"surface_signal\":8,\"confidence_percent\":70}}");
        DetectorStatusParser.Status status = DetectorStatusParser.parse(root);
        assertFalse(status.valid);
        assertTrue(Double.isNaN(status.surfaceSignal));
        assertTrue(Double.isNaN(status.confidencePercent));
    }

    @Test public void validResponseParsesReadingsAndCalibration() throws Exception {
        JSONObject root = new JSONObject(
                "{\"ok\":true,\"valid\":true,\"hardware_ready\":true," +
                "\"device\":\"ISLAM2\",\"data\":{\"surface_signal\":12.5," +
                "\"confidence_percent\":88.5,\"predicted_depth_cm\":23.25," +
                "\"calibration_percent\":95,\"calibrated\":true}}");
        DetectorStatusParser.Status status = DetectorStatusParser.parse(root);
        assertTrue(status.valid);
        assertTrue(status.apiOk);
        assertTrue(status.hardwareReady);
        assertTrue(status.calibrated);
        assertEquals(12.5, status.surfaceSignal, 0.0);
        assertEquals(88.5, status.confidencePercent, 0.0);
        assertEquals(23.25, status.predictedDepthCm, 0.0);
        assertEquals(95.0, status.calibrationPercent, 0.0);
        assertEquals("ISLAM2", status.device);
    }

    @Test public void numericStringAliasesAreAccepted() throws Exception {
        JSONObject root = new JSONObject(
                "{\"ok\":true,\"valid\":true,\"hardware_ready\":true,\"data\":{\"signal\":\"7.25\",\"confidence\":\"65\",\"depth_cm\":\"11.5\"}}");
        DetectorStatusParser.Status status = DetectorStatusParser.parse(root);
        assertTrue(status.valid);
        assertEquals(7.25, status.surfaceSignal, 0.0);
        assertEquals(65.0, status.confidencePercent, 0.0);
        assertEquals(11.5, status.predictedDepthCm, 0.0);
    }

    @Test public void nonFiniteAndOutOfRangeValuesAreUnavailable() throws Exception {
        JSONObject root = new JSONObject(
                "{\"ok\":true,\"valid\":true,\"hardware_ready\":true," +
                "\"data\":{\"surface_signal\":\"Infinity\",\"confidence_percent\":140," +
                "\"predicted_depth_cm\":-2,\"calibration_percent\":-1}}");
        DetectorStatusParser.Status status = DetectorStatusParser.parse(root);
        assertFalse(status.valid);
        assertTrue(Double.isNaN(status.surfaceSignal));
        assertTrue(Double.isNaN(status.confidencePercent));
        assertTrue(Double.isNaN(status.predictedDepthCm));
        assertTrue(Double.isNaN(status.calibrationPercent));
    }

    @Test public void negativeFiniteSignalIsRetainedButRangesAreCheckedIndividually() throws Exception {
        JSONObject root = new JSONObject(
                "{\"ok\":true,\"valid\":true,\"hardware_ready\":true,\"data\":{\"signal\":-3.5," +
                "\"confidence\":75,\"depth\":\"NaN\",\"calibration\":100}}");
        DetectorStatusParser.Status status = DetectorStatusParser.parse(root);
        assertTrue(status.valid);
        assertEquals(-3.5, status.surfaceSignal, 0.0);
        assertEquals(75.0, status.confidencePercent, 0.0);
        assertTrue(Double.isNaN(status.predictedDepthCm));
        assertEquals(100.0, status.calibrationPercent, 0.0);
    }

    @Test public void nullResponseIsInvalid() {
        DetectorStatusParser.Status status = DetectorStatusParser.parse(null);
        assertFalse(status.valid);
        assertTrue(Double.isNaN(status.surfaceSignal));
        assertTrue(Double.isNaN(status.confidencePercent));
        assertTrue(Double.isNaN(status.predictedDepthCm));
    }

    @Test public void missingHardwareReadinessAndValidityFlagsAreRejected() throws Exception {
        DetectorStatusParser.Status status = DetectorStatusParser.parse(
                new JSONObject("{\"ok\":true,\"data\":{\"surface_signal\":4}}"));
        assertFalse(status.valid);
        assertTrue(Double.isNaN(status.surfaceSignal));
    }

    @Test public void missingOkFlagIsRejected() throws Exception {
        DetectorStatusParser.Status status = DetectorStatusParser.parse(
                new JSONObject("{\"valid\":true,\"hardware_ready\":true,\"data\":{\"surface_signal\":4}}"));
        assertFalse(status.valid);
        assertTrue(Double.isNaN(status.surfaceSignal));
    }

    @Test public void missingHardwareReadyFlagIsRejected() throws Exception {
        DetectorStatusParser.Status status = DetectorStatusParser.parse(
                new JSONObject("{\"ok\":true,\"valid\":true,\"data\":{\"surface_signal\":4}}"));
        assertFalse(status.valid);
        assertTrue(Double.isNaN(status.surfaceSignal));
    }

    @Test public void explicitRootInvalidFlagOverridesNestedValidFlag() throws Exception {
        DetectorStatusParser.Status status = DetectorStatusParser.parse(
                new JSONObject("{\"ok\":true,\"valid\":false,\"hardware_ready\":true," +
                        "\"data\":{\"valid\":true,\"surface_signal\":4}}"));
        assertFalse(status.valid);
        assertTrue(status.apiOk);
        assertTrue(status.hardwareReady);
        assertTrue(Double.isNaN(status.surfaceSignal));
    }

    @Test public void stringTrueFlagsAreNotAcceptedAsSafetyEvidence() throws Exception {
        DetectorStatusParser.Status status = DetectorStatusParser.parse(
                new JSONObject("{\"ok\":\"true\",\"valid\":\"true\",\"hardware_ready\":\"true\"," +
                        "\"data\":{\"surface_signal\":4}}"));
        assertFalse(status.valid);
        assertTrue(Double.isNaN(status.surfaceSignal));
    }

    @Test public void explicitValidFlagsWithoutARealSignalAreRejected() throws Exception {
        DetectorStatusParser.Status status = DetectorStatusParser.parse(
                new JSONObject("{\"ok\":true,\"valid\":true,\"hardware_ready\":true," +
                        "\"data\":{\"surface_signal\":null,\"confidence_percent\":90}}"));
        assertFalse(status.valid);
        assertTrue(status.apiOk);
        assertTrue(status.hardwareReady);
        assertTrue(Double.isNaN(status.surfaceSignal));
        assertTrue(Double.isNaN(status.confidencePercent));
    }

    @Test public void nestedValidFlagCanProvideMeasurementValidityWhenRootFlagIsAbsent() throws Exception {
        DetectorStatusParser.Status status = DetectorStatusParser.parse(
                new JSONObject("{\"ok\":true,\"hardware_ready\":true,\"data\":{\"valid\":true,\"surface_signal\":4}}"));
        assertTrue(status.valid);
        assertEquals(4.0, status.surfaceSignal, 0.0);
    }
}
