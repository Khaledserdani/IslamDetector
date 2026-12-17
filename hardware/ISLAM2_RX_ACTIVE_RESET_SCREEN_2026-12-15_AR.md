# ISLAM 2 — RX active input reset/discharge screen (2026-12-15)

## Purpose
The previous integrated RX sweep did not produce a sustained group of four analysis windows, or four windows plus the fifth confirmation. The current behavioural topology leaves the AFE input node to recover passively after the T/R switch opens. This study adds a candidate active reset path and compares it against no-reset controls under matching RX switch charge stress.

## Candidate topology
- A controlled switch shunts only AFE_IN to the 1.65 V bias node while the T/R receive switch remains isolated.
- Reset begins 10 ns after the modelled TX-off point.
- Reset opens before RX is enabled. The release guard is independently swept.
- A finite reset on-resistance is swept; no ideal zero-ohm short is used.
- A bounded charge-injection pulse is injected at reset release with both polarities and multiple stress multipliers.
- The existing RX switch charge injection remains enabled in every case.
- The AFE bandwidth block remains the existing passive first-order surrogate. This does not model OPA365 or another real amplifier.

The reset switch is deliberately not connected to an amplifier output. A real AFE may require an input reset switch, amplifier shutdown/reset pin, output isolation, or another topology based on the selected amplifier datasheet; this screen does not select that implementation.

## Matrix
The workflow runs 144 cases:
- 16 no-reset control cases across two RX switch surrogates, 1 nF / 10 nF AFE-input capacitance, 5 / 10 us holdoff, and both RX-switch charge polarities.
- 128 active-reset cases using the same base dimensions, plus:
  - reset switch on-resistance: 10 ohm / 100 ohm;
  - reset release guard before RX enable: 0.1 us / 0.5 us;
  - reset-release charge polarity: positive / negative;
  - reset-release charge stress multiplier: 1 / 5.

The RX-switch charge-injection stress multiplier is fixed at 5 for both controls and active-reset cases, so the comparison does not obtain an apparent improvement by reducing the original disturbance.

## Acceptance evaluation
For each case and each of nine candidate sample-start delays, all four automatic analysis windows must be within half an ideal 12-bit LSB of the 1.65 V baseline. The fifth confirmation window is evaluated as a separate additional requirement. The limit is approximately 0.402832 mV per ADC channel. Results are written to a CSV with separate four-window and five-window flags and worst absolute error for each group.

The experiment must be considered unsuccessful for closure if the four-window or fifth-window condition fails across any required worst-case scenario. A result with isolated ready starts is not enough to approve a fixed delay. Compare active-reset counts with matched controls, and inspect worst-case residual error and clamp/coil metrics before proposing another iteration.

## Limitations and safety
- All switch models, capacitances, reset resistances and injected charge are behavioural sensitivity assumptions.
- No manufacturer macromodel, real dual-ADC acquisition chain, op-amp recovery model or measured coil/AFE waveform is present.
- This model does not qualify switch pulse current, op-amp input protection, bias-generator impedance, PCB parasitics, noise, temperature, or analog stability.
- No component is selected or authorized for purchase by this screen.
- Production TX remains locked. No hardware readiness, final schematic, PCB, BOM, or field validation is claimed.

## Workflow evidence
Workflow run: pending at the time this note was committed. Record the completed run ID, outcome and summary here only after the run has finished and its logs/CSV have been inspected.
