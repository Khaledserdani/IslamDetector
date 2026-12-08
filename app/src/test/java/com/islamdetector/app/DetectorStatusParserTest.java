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

    @Test public void validResponseParsesReadingsAndCalibration() throws Exception {
        JSONObject root = new JSONObject(
                "{\"ok\":true,\"valid\":true,\"hardware_ready\":true," +
                "\"device\":\"ISLAM2\",\"data\":{\"surface_signal\":12.5," +
                "\"confidence_percent\":88.5,\"predicted_depth_cm\":23.25," +
                "\"calibration_percent\":95,\"calibrated\":true}}");
        DetectorStatusParser.Status status = DetectorStatusParser.parse(root);
        assertTrue(status.valid);
        assertTrue(status.calibrated);
        assertEquals(12.5, status.surfaceSignal, 0.0);
        assertEquals(88.5, status.confidencePercent, 0.0);
        assertEquals(23.25, status.predictedDepthCm, 0.0);
        assertEquals(95.0, status.calibrationPercent, 0.0);
        assertEquals("ISLAM2", status.device);
    }

    @Test public void numericStringAliasesAreAccepted() throws Exception {
        JSONObject root = new JSONObject(
                "{\"valid\":true,\"data\":{\"signal\":\"7.25\",\"confidence\":\"65\",\"depth_cm\":\"11.5\"}}");
        DetectorStatusParser.Status status = DetectorStatusParser.parse(root);
        assertTrue(status.valid);
        assertEquals(7.25, status.surfaceSignal, 0.0);
        assertEquals(65.0, status.confidencePercent, 0.0);
        assertEquals(11.5, status.predictedDepthCm, 0.0);
    }

    @Test public void missingOptionalReadingsRemainUnavailable() throws Exception {
        DetectorStatusParser.Status status = DetectorStatusParser.parse(new JSONObject("{\"ok\":true}"));
        assertTrue(status.valid);
        assertTrue(Double.isNaN(status.surfaceSignal));
        assertTrue(Double.isNaN(status.confidencePercent));
        assertTrue(Double.isNaN(status.predictedDepthCm));
    }
}
