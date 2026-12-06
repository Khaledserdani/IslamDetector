package com.islamfreeagent.app;

import java.util.ArrayList;
import java.util.List;

/**
 * Reduced-order transient for the single shared Mono Spiral TX/RX winding.
 * The target is an equivalent shorted RL loop. RX is observed only after the
 * primary winding has been clamped/isolated and the configured AFE blanking.
 *
 * This is a numerical engineering model, not FEM, a MOSFET/TVS SOA model,
 * an analog AFE model, or proof of field depth/performance.
 */
public final class MonoSpiralPiPulseEngine {
    private MonoSpiralPiPulseEngine() {}

    public static final class Result {
        public final double[] timeS;
        public final double[] coilCurrentA;
        public final double[] targetCurrentA;
        public final double[] rxVoltageV;
        public final double[] phase;
        public final boolean[] rxSampleActive;
        public final double peakCoilCurrentA;
        public final double peakTargetCurrentA;
        public final double peakRxVoltageV;
        public final double coilCurrentAtTurnoffA;
        public final double targetCurrentAtTurnoffA;

        private Result(List<Sample> samples) {
            int n = samples.size();
            timeS = new double[n];
            coilCurrentA = new double[n];
            targetCurrentA = new double[n];
            rxVoltageV = new double[n];
            phase = new double[n];
            rxSampleActive = new boolean[n];
            double peakCoil = 0.0, peakTarget = 0.0, peakRx = 0.0;
            double coilOff = 0.0, targetOff = 0.0;
            for (int i = 0; i < n; i++) {
                Sample s = samples.get(i);
                timeS[i] = s.time;
                coilCurrentA[i] = s.coil;
                targetCurrentA[i] = s.target;
                rxVoltageV[i] = s.rx;
                phase[i] = s.phase;
                rxSampleActive[i] = s.sampleActive;
                peakCoil = Math.max(peakCoil, Math.abs(s.coil));
                peakTarget = Math.max(peakTarget, Math.abs(s.target));
                peakRx = Math.max(peakRx, Math.abs(s.rx));
                if (Math.abs(s.time - s.turnoffTime) <= 1e-12) {
                    coilOff = s.coil;
                    targetOff = s.target;
                }
            }
            peakCoilCurrentA = peakCoil;
            peakTargetCurrentA = peakTarget;
            peakRxVoltageV = peakRx;
            coilCurrentAtTurnoffA = coilOff;
            targetCurrentAtTurnoffA = targetOff;
        }
    }

    private static final class Sample {
        final double time, coil, target, rx, phase, turnoffTime;
        final boolean sampleActive;
        Sample(double time, double coil, double target, double rx,
               double phase, boolean sampleActive, double turnoffTime) {
            this.time = time;
            this.coil = coil;
            this.target = target;
            this.rx = rx;
            this.phase = phase;
            this.sampleActive = sampleActive;
            this.turnoffTime = turnoffTime;
        }
    }

    private static final class State {
        final double coil, target;
        State(double coil, double target) { this.coil = coil; this.target = target; }
    }

    private static State derivative(double i1, double i2, MonoSpiralPiPulseInput p,
                                     double sourceV, double seriesR, double clampDropV) {
        // A one-way voltage clamp conducts only while primary current is positive.
        double activeClampDrop = i1 > 0.0 ? clampDropV : 0.0;
        double a = sourceV - seriesR * i1 - activeClampDrop;
        double b = -p.targetResistanceOhm * i2;
        double determinant = p.coilInductanceH * p.targetInductanceH
                - p.mutualInductanceH * p.mutualInductanceH;
        double di1 = (p.targetInductanceH * a - p.mutualInductanceH * b) / determinant;
        double di2 = (p.coilInductanceH * b - p.mutualInductanceH * a) / determinant;
        return new State(di1, di2);
    }

    private static State rk4(double i1, double i2, double h, MonoSpiralPiPulseInput p,
                             double sourceV, double seriesR, double clampDropV) {
        State k1 = derivative(i1, i2, p, sourceV, seriesR, clampDropV);
        State k2 = derivative(i1 + 0.5*h*k1.coil, i2 + 0.5*h*k1.target,
                p, sourceV, seriesR, clampDropV);
        State k3 = derivative(i1 + 0.5*h*k2.coil, i2 + 0.5*h*k2.target,
                p, sourceV, seriesR, clampDropV);
        State k4 = derivative(i1 + h*k3.coil, i2 + h*k3.target,
                p, sourceV, seriesR, clampDropV);
        return new State(
                i1 + h*(k1.coil + 2.0*k2.coil + 2.0*k3.coil + k4.coil)/6.0,
                i2 + h*(k1.target + 2.0*k2.target + 2.0*k3.target + k4.target)/6.0);
    }

    private static void add(List<Sample> out, double time, double coil, double target,
                            double rx, double phase, boolean active, double turnoff) {
        out.add(new Sample(time, coil, target, rx, phase, active, turnoff));
    }

    public static Result simulate(MonoSpiralPiPulseInput p) {
        if (p == null) throw new IllegalArgumentException("إعداد المحاكاة مطلوب");
        p.validate();
        List<Sample> rows = new ArrayList<>();
        double i1 = 0.0, i2 = 0.0, elapsed = 0.0;
        add(rows, 0.0, i1, i2, 0.0, 0.0, false, p.pulseWidthS);

        // Exact pulse boundary, even when pulse width is not a multiple of dt.
        int driveSteps = (int)Math.ceil(p.pulseWidthS / p.timeStepS);
        for (int n = 0; n < driveSteps; n++) {
            double h = Math.min(p.timeStepS, p.pulseWidthS - elapsed);
            State next = rk4(i1, i2, h, p, p.supplyVoltageV,
                    p.coilResistanceOhm + p.driverSeriesResistanceOhm, 0.0);
            i1 = next.coil;
            i2 = next.target;
            elapsed += h;
            add(rows, elapsed, i1, i2, 0.0, 0.0, false, p.pulseWidthS);
        }

        // Primary clamp interval. A voltage clamp is only a constant-drop
        // surrogate; it does not predict real TVS dynamics or MOSFET stress.
        double clampR = p.clampResistanceOhm == null ? 0.0 : p.clampResistanceOhm;
        double clampDuration = Math.max(
                10.0 * p.coilInductanceH / (p.coilResistanceOhm + clampR), 20e-6);
        int clampSteps = (int)Math.ceil(clampDuration / p.timeStepS);
        double clampElapsed = 0.0;
        boolean primaryIsolated = false;
        double targetTauForClamp = p.targetInductanceH / p.targetResistanceOhm;
        for (int n = 0; n < clampSteps; n++) {
            double h = Math.min(p.timeStepS, clampDuration - clampElapsed);
            if (primaryIsolated) {
                // Once a one-way clamp extinguishes primary current, isolate
                // the shared winding; only target eddy current continues.
                i1 = 0.0;
                i2 *= Math.exp(-h / targetTauForClamp);
            } else {
                double drop = p.clampVoltageV == null ? 0.0 : p.clampVoltageV;
                State next = rk4(i1, i2, h, p, 0.0,
                        p.coilResistanceOhm + clampR, drop);
                i2 = next.target;
                if (next.coil <= 0.0) {
                    i1 = 0.0;
                    primaryIsolated = true;
                } else {
                    i1 = next.coil;
                }
            }
            clampElapsed += h;
            elapsed = p.pulseWidthS + clampElapsed;
            add(rows, elapsed, i1, i2, 0.0, 1.0, false, p.pulseWidthS);
        }

        // After primary isolation, only the equivalent target current decays.
        // The receiver remains blanked during the AFE recovery interval.
        double targetTau = p.targetInductanceH / p.targetResistanceOhm;
        double targetAtClampEnd = i2;
        int recoverySteps = (int)Math.ceil(p.afeRecoveryS / p.timeStepS);
        for (int n = 1; n <= recoverySteps; n++) {
            double t = Math.min(n * p.timeStepS, p.afeRecoveryS);
            i2 = targetAtClampEnd * Math.exp(-t / targetTau);
            elapsed = p.pulseWidthS + clampDuration + t;
            add(rows, elapsed, 0.0, i2, 0.0, 1.5, false, p.pulseWidthS);
        }

        // RX voltage is the mutual emf of the same physical search winding.
        // sampleStart/sampleStop are relative to the end of AFE recovery.
        double targetAtRecoveryEnd = i2;
        int sampleSteps = (int)Math.ceil(p.sampleStopS / p.timeStepS);
        for (int n = 1; n <= sampleSteps; n++) {
            double t = Math.min(n * p.timeStepS, p.sampleStopS);
            i2 = targetAtRecoveryEnd * Math.exp(-t / targetTau);
            double rx = -p.mutualInductanceH * i2 / targetTau;
            boolean active = t >= p.sampleStartS && t <= p.sampleStopS;
            elapsed = p.pulseWidthS + clampDuration + p.afeRecoveryS + t;
            add(rows, elapsed, 0.0, i2, active ? rx : 0.0, 2.0, active, p.pulseWidthS);
        }
        return new Result(rows);
    }
}
