# ISLAM 2 — Time-Domain Bucking RX experiment

Status: isolated engineering experiment; not a circuit approval, hardware qualification, or change to the existing RX path.

## Objective

Evaluate whether a calibrated reference decay can cancel the no-target Mono-PI coil response before high-gain amplification while preserving the incremental target response. The reference design is based on Kim et al., *Pulse-induction metal detector with time-domain bucking circuit for landmine detection*, Electronics Letters 51(2), 2015, DOI: 10.1049/el.2014.3895.

The paper models the coil response as a no-target exponential plus a target-dependent exponential. Its bucking path uses a switched DC source, series R-L response implemented with a gyrator, variable gain, and differential subtraction. Calibration is performed with no target by adjusting the reference to null the coil response. Their hardware used a 35×35 cm, approximately 180 uH, 1.5 ohm coil and 300 us TX pulses. ISLAM 2 differs materially (candidate coil approximately 171.42 uH / 0.3817 ohm and a 77.8 us model pulse), so the paper's component values and timing are NOT transferable.

## Experiment boundaries

- Preserve the existing protection/recovery RX design and PR #45 draft unchanged.
- Work only on this branch and keep production TX fail-closed.
- Do not approve a gyrator op-amp, switch, reference source, resistor, capacitor, gain, or pulse timing.
- No raw TX/flyback voltage may be applied to a low-voltage bucking or AFE input. The physical protection network must be designed and independently qualified first.
- Use a no-target calibration capture to estimate reference amplitude and time constant; then freeze those parameters during each target capture. Recalibration is required when coil temperature, soil/ground response, supply, or mechanical geometry changes materially.
- Do not let the adaptive reference learn away a real target: never update calibration while a target may be present.

## Required comparison

Compare three paths against identical synthetic/recorded inputs:
1. Conventional receive path (no cancellation).
2. Existing isolate/reset/recovery path.
3. Time-domain bucking before high gain.

For each case report:
- no-target residual and saturation margin;
- target incremental response relative to matched no-target data;
- target-response retention ratio, separately for each of four analysis windows and the fifth confirmation window;
- baseline drift and noise sensitivity;
- calibration mismatch sweep (amplitude and time-constant error);
- behavior for both target polarities and fast/medium/slow decay constants;
- sensitivity to coil resistance/inductance, temperature drift, clamp tail, and switch charge injection.

Acceptance is not "output returns to zero". A non-zero target response must be preserved. Each window must be compared with its matched no-target reference; the fifth observation confirms the target response rather than forcing it to the bias voltage.

## Mathematical screening model

Use the reduced-order signal:
  v_coil(t) = A0 exp(-t/tau0) + At exp(-t/taut) + noise(t)
  v_buck(t) = Ab exp(-t/taub)
  v_residual(t) = v_coil(t) - v_buck(t)

No-target calibration chooses Ab and taub from no-target data only. The target signal is evaluated as the difference between target-present and matched no-target residuals. This simple exponential model is a screening aid only; it omits nonlinear TVS/clamp behavior, coupled coil/target electromagnetic fields, soil response, AFE overload recovery, switch parasitics, noise spectra, and ADC silicon behavior.

## Gates before any schematic or parts decision

1. Reproduce the paper's qualitative cancellation in a standalone mathematical test.
2. Sweep calibration amplitude/time-constant mismatch and show where cancellation becomes unstable or target retention degrades.
3. Connect a calibrated bucking branch to the existing TX-to-RX ngspice deck using qualified vendor models where available; keep all protection placeholders clearly marked.
4. Test four analysis windows plus confirmation using matched target/no-target deltas, not absolute bias return.
5. Compare against the current recovery/reset candidate on identical waveforms.
6. Review the analog stability, noise, offset, drift, headroom, fault behavior, and calibration strategy.
7. Only after the above: prepare a KiCad candidate schematic for review. No purchase or production enablement before hardware fault-path qualification and bench testing.

## Primary reference

Kim, B.; Yoon, J.W.; Lee, S.; Han, S.; Kim, K. (2015). "Pulse-induction metal detector with time-domain bucking circuit for landmine detection." Electronics Letters, 51(2), 159–161. DOI: 10.1049/el.2014.3895.
https://ietresearch.onlinelibrary.wiley.com/doi/full/10.1049/el.2014.3895
