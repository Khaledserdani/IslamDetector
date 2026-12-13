# ISLAM 2 — TX 5 A current-sense interface screening

Status: engineering screening only. No part, shunt, threshold network, or purchase is approved.

## Objective

Resolve the weak point in the previous STM32G474 internal DAC3/COMP1 proposal: the conservative DAC + COMP offset budget was about 13.03 mV before shunt, reference, routing, temperature, and noise errors. That is too large relative to a 25–100 mV shunt signal.

The protection path must remain hardware asynchronous. ADC, firmware polling, Wi-Fi, and Android are for telemetry/control only and must not be in the primary over-current shutdown path. A fault must remain latched until an explicit re-arm sequence.

## Candidate A — TI INA310A-Q1 (screening lead, not selected)

Official TI product page and datasheet:
- https://www.ti.com/product/INA310A-Q1
- https://www.ti.com/lit/ds/symlink/ina310a-q1.pdf

Published product-level characteristics:
- Operational common-mode range: -4 V to +110 V; survival range -20 V to +120 V.
- INA310A offset is gain-variant-specific: A1 (gain 20) ±150 µV; A2 (gain 50) ±80 µV; A3 (gain 100) ±50 µV; A4 (gain 200) ±30 µV; A5 (gain 500) ±20 µV at the datasheet's stated electrical-characteristic condition. Maximum offset drift over temperature must also be added for worst-case screening (0.5 µV/°C for A1–A3; 0.25 µV/°C for A4–A5). The ±20 µV figure is only A5, not the gain-20 A1 device.
- Gain choices include 20, 50, 100, 200, and 500 V/V.
- Integrated comparator with 0.6 V reference, typical 8 mV comparator hysteresis, open-drain output, and latching capability.
- TI describes 1 µs total propagation delay; the datasheet's small-signal comparator delay is conditioned on 20 mV overdrive. Treat 1 µs as a reference, not a guaranteed worst-case bound for this exact waveform.
- Supply range: 2.7 V to 20 V; VSSOP-8 package.

Important implementation detail: the comparator does not simply compare the raw shunt voltage. The INA310 output is attenuated by an external resistor divider into CMP_IN and compared with the internal 0.6 V reference. The divider loading, resistor tolerance, comparator input bias, gain error, and output swing must be included in the threshold error budget. The datasheet recommends a high total divider resistance (greater than 10 kΩ) to reduce loading, while noting that high values increase sensitivity to comparator input bias current.

### Illustrative 5 A scaling at gain = 20

These are ideal arithmetic examples only; they are not selected values or a completed threshold design.

| Rshunt | Vshunt at 5 A | Amplifier output at gain 20 | Ideal divider ratio CMP_IN/VOUT for 0.6 V |
|---:|---:|---:|---:|
| 10 mΩ | 50 mV | 1.00 V | 0.600 |
| 15 mΩ | 75 mV | 1.50 V | 0.400 |
| 20 mΩ | 100 mV | 2.00 V | 0.300 |

For a simple divider with R1 from VOUT to CMP_IN and R2 from CMP_IN to ground, the ideal ratio is R2/(R1+R2). Actual resistor values must be calculated with tolerances, loading, bias current, comparator threshold limits, and required trip-current window.

At 5 A, shunt instantaneous power is 0.25 W (10 mΩ), 0.375 W (15 mΩ), and 0.50 W (20 mΩ). A conservative constant-5-A upper-bound energy over 77.8 µs is 19.45 µJ, 29.18 µJ, and 38.90 µJ respectively. The actual pulse current is a ramp, so the true integral must use the simulated/measured current waveform.

The INA310A input-offset contribution alone, using ±20 µV, corresponds to ±2 mA at 10 mΩ, ±1.33 mA at 15 mΩ, or ±1 mA at 20 mΩ. This is not the total current-limit accuracy; gain error, reference threshold tolerance, divider tolerance, shunt tolerance/TCR, Kelvin routing, ground bounce, temperature, and delay overshoot remain.

## Candidate B — TI INA301-Q1 (secondary comparison)

Official page: https://www.ti.com/product/INA301-Q1

Published characteristics include 0–36 V common-mode range, low-side capability, 35 µV maximum offset for the A1 version, gain options 20/50/100, integrated comparator, open-drain output, latching mode, and total alert response time around 1 µs. Its narrower common-mode range and lower bandwidth than INA310A make it a secondary comparator for this application, not an automatic fallback.

## Candidate C — SG Micro SGM8191 (reference only; topology mismatch risk)

Official datasheet: https://www.sg-micro.com/rect/assets/490f96ff-cd24-414f-a5c7-4c64035a9d39/SGM8191.pdf

The datasheet describes a high-side current-sense amplifier with an internal 400 mV reference and comparator, latching output, 2 MHz bandwidth, and typical overall propagation delay around 1 µs. It is not promoted as a direct low-side replacement: its high-side topology, input operating conditions, and the separate comparator input must be checked carefully before any further use.

## Protection-path architecture to evaluate

1. Kelvin-connected low-inductance shunt in the MOSFET return path.
2. INA310A-Q1 amplifier/comparator powered from a clean regulated rail.
3. Comparator open-drain output routed to a verified STM32G474 HRTIM external fault/break input, with a hardware pull-up and polarity chosen so loss of power/wire fault is safe where practical.
4. HRTIM hardware fault action disables the TX gate immediately and latches the fault for the remainder of the pulse / until explicit re-arm.
5. Independent maximum-on-time hardware limit remains as a second protection.
6. ADC measures the shunt/amplifier output for logging only; it does not decide whether to turn the MOSFET off.
7. Verify comparator latch reset timing and power-up state before allowing any TX pulse.

This external-comparator-to-HRTIM route is a candidate architecture only. It must not be assumed to map to a particular STM32G474RE LQFP64 pin until the datasheet alternate-function table, HRTIM fault routing, board pin allocation, and reset behavior are audited together.

## Required closure work

- Extract the full INA310A-Q1 electrical-characteristics limits for offset, gain error, comparator threshold, comparator input bias, delay conditions, output sink current, and reset/latch timing over temperature.
- Build a worst-case trip-current interval for 10/15/20 mΩ and gain 20; include shunt tolerance and TCR, resistor tolerance, reference limits, input offset, gain error, comparator hysteresis, and PCB/Kelvin error.
- Calculate dynamic overshoot using the measured/simulated dI/dt and worst-case comparator + HRTIM + gate-driver + MOSFET turn-off delay. Do not treat the headline 1 µs as the entire shutdown path.
- Check INA310A common-mode behavior during the actual switching waveform, including negative source bounce and positive transients at the shunt.
- Verify HRTIM external fault pin routing and fault latch configuration for the exact STM32G474RE package.
- Add an INA310A behavioral/threshold-delay model to the TX SPICE deck, clearly marked as a behavioral approximation unless a vendor model is obtained.
- Run threshold tolerance and fault-injection sweeps before any schematic/BOM decision.
- Bench-validate with a current-limited supply, appropriate differential probes, and oscilloscope before connecting the real PI coil.

## Current decision

INA310A-Q1 is the leading datasheet candidate for the next engineering comparison, not a final selection. No shunt value, resistor network, comparator, MOSFET, TVS, PCB, or BOM is approved. Project physical inventory remains zero. The existing PR #45 remains draft and unmerged.


## Datasheet correction and automated comparison lab — 2026-12-13

A review of TI datasheet SBOSAD3 Table 6-5 found that the maximum RTI offset depends on the gain variant. The earlier shorthand “±20 µV” must not be applied to the gain-20 A1 part. The automated lab now uses the correct A1–A5 values and adds the maximum published offset drift to bound the -40°C to +125°C range.

The lab script is:
`simulation/current_limit/compare_tx_current_limit.py`

It compares the legacy STM32G474 DAC3/COMP1 direct-shunt error baseline with all INA310A A1–A5 gain variants for 10/15/20 mΩ candidate shunts, screens output headroom at a 5 V supply, computes worst-case threshold bounds using the published 580–620 mV comparator threshold, and estimates first-order RL current rise during a 1 µs comparator reference plus illustrative downstream delays. Shunt tolerance ±1% and divider-ratio tolerance ±0.1% are explicit placeholders, not selected components.

The automated workflow writes CSV and Markdown outputs to the GitHub Actions summary. The script is analytical screening only; it is not a vendor macro-model or hardware safety qualification.
