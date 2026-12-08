package com.islamfreeagent.app;

import org.junit.Test;
import static org.junit.Assert.*;

public class MonoSpiralPiPulseEngineTest {
    private MonoSpiralPiPulseInput input(double mutual, double recovery,
                                         double sampleStart, double sampleStop) {
        return new MonoSpiralPiPulseInput(
                0.3831, 175.8e-6,
                0.08, 20e-6, mutual,
                1.0, 100e-6,
                20.0, null,
                0.1, recovery, sampleStart, sampleStop, 0.25e-6);
    }

    @Test public void uncoupledCoilMatchesAnalyticalRlPulseRise() {
        MonoSpiralPiPulseInput p = input(0.0, 0.0, 10e-6, 100e-6);
        MonoSpiralPiPulseEngine.Result r = MonoSpiralPiPulseEngine.simulate(p);
        double totalR = p.coilResistanceOhm + p.driverSeriesResistanceOhm;
        double expected = p.supplyVoltageV / totalR
                * (1.0 - Math.exp(-totalR * p.pulseWidthS / p.coilInductanceH));
        assertEquals(expected, r.coilCurrentAtTurnoffA, 2e-7);
        assertEquals(0.0, r.peakRxVoltageV, 0.0);
    }

    @Test public void coupledTargetProducesRxOnlyInsideConfiguredWindow() {
        MonoSpiralPiPulseInput p = input(5e-6, 10e-6, 15e-6, 60e-6);
        MonoSpiralPiPulseEngine.Result r = MonoSpiralPiPulseEngine.simulate(p);
        boolean foundActive = false;
        for (int i = 0; i < r.timeS.length; i++) {
            if (r.phase[i] == 1.5) assertFalse(r.rxSampleActive[i]);
            if (r.phase[i] == 2.0 && r.rxSampleActive[i]) {
                foundActive = true;
                assertTrue(Math.abs(r.rxVoltageV[i]) > 0.0);
            }
            if (!r.rxSampleActive[i]) assertEquals(0.0, r.rxVoltageV[i], 0.0);
        }
        assertTrue(foundActive);
        assertTrue(r.peakTargetCurrentA > 0.0);
        assertTrue(r.peakRxVoltageV > 0.0);
    }

    @Test public void afeRecoveryExtendsBlankingBeforeRxSampling() {
        MonoSpiralPiPulseInput without = input(5e-6, 0.0, 1e-6, 20e-6);
        MonoSpiralPiPulseInput with = input(5e-6, 40e-6, 1e-6, 20e-6);
        MonoSpiralPiPulseEngine.Result a = MonoSpiralPiPulseEngine.simulate(without);
        MonoSpiralPiPulseEngine.Result b = MonoSpiralPiPulseEngine.simulate(with);
        double firstA = firstActiveTime(a);
        double firstB = firstActiveTime(b);
        assertTrue(firstB > firstA);
        assertEquals(40e-6, firstB - firstA, 0.5e-6);
    }

    @Test public void invalidCouplingAndAmbiguousClampAreRejected() {
        try {
            new MonoSpiralPiPulseInput(0.3831, 175.8e-6, 0.08, 20e-6,
                    Math.sqrt(175.8e-6 * 20e-6), 1.0, 100e-6,
                    20.0, null, 0.1, 0.0, 1e-6, 20e-6, 0.25e-6);
            fail("unphysical coupling must be rejected");
        } catch (IllegalArgumentException expected) {
            assertTrue(expected.getMessage().contains("اقتران"));
        }
        try {
            new MonoSpiralPiPulseInput(0.3831, 175.8e-6, 0.08, 20e-6,
                    0.0, 1.0, 100e-6, 20.0, 5.0,
                    0.1, 0.0, 1e-6, 20e-6, 0.25e-6);
            fail("two clamp representations must be rejected");
        } catch (IllegalArgumentException expected) {
            assertTrue(expected.getMessage().contains("تمثيلاً واحداً"));
        }
    }

    @Test public void oneWayVoltageClampCannotDrivePrimaryCurrentBackwards() {
        MonoSpiralPiPulseInput p = new MonoSpiralPiPulseInput(
                0.3831, 175.8e-6, 0.08, 20e-6, 5e-6,
                1.0, 100e-6, null, 1000.0,
                0.1, 0.0, 1e-6, 20e-6, 0.25e-6);
        MonoSpiralPiPulseEngine.Result r = MonoSpiralPiPulseEngine.simulate(p);
        boolean extinguished = false;
        for (int i = 0; i < r.timeS.length; i++) {
            if (r.phase[i] == 1.0 && r.coilCurrentA[i] == 0.0) extinguished = true;
            if (extinguished && r.phase[i] == 1.0) {
                assertEquals(0.0, r.coilCurrentA[i], 0.0);
            }
        }
        assertTrue("voltage clamp should extinguish primary current", extinguished);
    }

    private static double firstActiveTime(MonoSpiralPiPulseEngine.Result r) {
        for (int i = 0; i < r.timeS.length; i++) {
            if (r.rxSampleActive[i]) return r.timeS[i];
        }
        return Double.NaN;
    }
}
