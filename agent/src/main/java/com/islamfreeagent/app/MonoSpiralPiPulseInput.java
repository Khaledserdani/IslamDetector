package com.islamfreeagent.app;

/**
 * Explicit parameters for the shared Mono Spiral PI reduced-order model.
 * The search coil is one physical winding used for both TX and RX; the target
 * is represented by one equivalent shorted RL loop coupled to that winding.
 * No voltage, pulse width, clamp, or coil values are silently assumed.
 */
public final class MonoSpiralPiPulseInput {
    public final double coilResistanceOhm;
    public final double coilInductanceH;
    public final double targetResistanceOhm;
    public final double targetInductanceH;
    public final double mutualInductanceH;
    public final double supplyVoltageV;
    public final double pulseWidthS;
    public final Double clampResistanceOhm;
    public final Double clampVoltageV;
    public final double driverSeriesResistanceOhm;
    public final double afeRecoveryS;
    public final double sampleStartS;
    public final double sampleStopS;
    public final double timeStepS;

    public MonoSpiralPiPulseInput(
            double coilResistanceOhm,
            double coilInductanceH,
            double targetResistanceOhm,
            double targetInductanceH,
            double mutualInductanceH,
            double supplyVoltageV,
            double pulseWidthS,
            Double clampResistanceOhm,
            Double clampVoltageV,
            double driverSeriesResistanceOhm,
            double afeRecoveryS,
            double sampleStartS,
            double sampleStopS,
            double timeStepS) {
        this.coilResistanceOhm = coilResistanceOhm;
        this.coilInductanceH = coilInductanceH;
        this.targetResistanceOhm = targetResistanceOhm;
        this.targetInductanceH = targetInductanceH;
        this.mutualInductanceH = mutualInductanceH;
        this.supplyVoltageV = supplyVoltageV;
        this.pulseWidthS = pulseWidthS;
        this.clampResistanceOhm = clampResistanceOhm;
        this.clampVoltageV = clampVoltageV;
        this.driverSeriesResistanceOhm = driverSeriesResistanceOhm;
        this.afeRecoveryS = afeRecoveryS;
        this.sampleStartS = sampleStartS;
        this.sampleStopS = sampleStopS;
        this.timeStepS = timeStepS;
        validate();
    }

    private static boolean finite(double value) {
        return !Double.isNaN(value) && !Double.isInfinite(value);
    }

    public void validate() {
        if (!finite(coilResistanceOhm) || coilResistanceOhm <= 0.0
                || !finite(coilInductanceH) || coilInductanceH <= 0.0
                || !finite(targetResistanceOhm) || targetResistanceOhm <= 0.0
                || !finite(targetInductanceH) || targetInductanceH <= 0.0) {
            throw new IllegalArgumentException("R وL للملف والهدف يجب أن تكون موجبة ومحدودة");
        }
        if (!finite(mutualInductanceH) || mutualInductanceH < 0.0) {
            throw new IllegalArgumentException("المحاثة المتبادلة يجب أن تكون غير سالبة ومحدودة");
        }
        double determinant = coilInductanceH * targetInductanceH
                - mutualInductanceH * mutualInductanceH;
        if (determinant <= Math.max(coilInductanceH * targetInductanceH * 1e-12, 1e-30)) {
            throw new IllegalArgumentException("اقتران الملف والهدف غير فيزيائي أو غير مستقر");
        }
        if (!finite(supplyVoltageV) || supplyVoltageV < 0.0
                || !finite(pulseWidthS) || pulseWidthS <= 0.0) {
            throw new IllegalArgumentException("جهد التغذية وعرض النبضة يجب أن يكونا صريحين وصالحين");
        }
        boolean resistorClamp = clampResistanceOhm != null;
        boolean voltageClamp = clampVoltageV != null;
        if (resistorClamp == voltageClamp) {
            throw new IllegalArgumentException("اختر تمثيلاً واحداً فقط للتثبيت: مقاومة أو جهد");
        }
        if (resistorClamp && (!finite(clampResistanceOhm) || clampResistanceOhm <= 0.0)) {
            throw new IllegalArgumentException("مقاومة التثبيت يجب أن تكون موجبة");
        }
        if (voltageClamp && (!finite(clampVoltageV) || clampVoltageV <= 0.0)) {
            throw new IllegalArgumentException("جهد التثبيت يجب أن يكون موجباً");
        }
        if (!finite(driverSeriesResistanceOhm) || driverSeriesResistanceOhm < 0.0
                || !finite(afeRecoveryS) || afeRecoveryS < 0.0
                || !finite(sampleStartS) || sampleStartS < 0.0
                || !finite(sampleStopS) || sampleStopS <= sampleStartS
                || !finite(timeStepS) || timeStepS <= 0.0) {
            throw new IllegalArgumentException("إعدادات السائق أو التعافي أو نافذة العينة غير صالحة");
        }
        double clampR = resistorClamp ? clampResistanceOhm : 0.0;
        double decayR = coilResistanceOhm + clampR;
        double clampDuration = Math.max(10.0 * coilInductanceH / decayR, 20e-6);
        double steps = Math.ceil(pulseWidthS / timeStepS)
                + Math.ceil(clampDuration / timeStepS)
                + Math.ceil(afeRecoveryS / timeStepS)
                + Math.ceil(sampleStopS / timeStepS);
        if (!finite(clampDuration) || !finite(steps) || steps > 200000.0) {
            throw new IllegalArgumentException("المحاكاة تتجاوز حد 200 ألف خطوة زمنية");
        }
    }
}
