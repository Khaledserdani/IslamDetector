# ISLAM 2 — RX paired target-response preservation screen (2026-12-19)

## Purpose

The RX recovery study must distinguish two separate outcomes: (1) the receive chain's zero-target baseline becomes stable across four analysis windows and a fifth confirmation; and (2) an actual target-like response survives the AFE reset/discharge operation. A stable zero-target trace does not prove signal preservation.

The screen runs matched ngspice pairs under identical switch, charge-injection, timing, and reset conditions: a no-target baseline and a coupled shorted-RL target. Both pairs are repeated with no active reset and with the candidate isolated AFE-input reset. The target response is the ADC delta between the target run and its paired no-target baseline.

## Reduced-order target corners

| Case | Target R | Target L | Mutual M | Target time constant |
|---|---:|---:|---:|---:|
| Fast decay | 0.16 ohm | 20 uH | 5 uH | 125 us |
| Reference | 0.08 ohm | 20 uH | 5 uH | 250 us |
| Slow decay | 0.04 ohm | 20 uH | 5 uH | 500 us |

For each target corner the screen uses both RX switch candidates, both charge-injection polarities, both reset modes, nine candidate window-start delays, and five ADC windows. Expected output: 1,080 CSV rows in 216 complete five-window groups.

The coupling coefficient is checked as k = M / sqrt(Lcoil * Ltarget). Non-finite or non-physical coupling (k >= 1) is rejected.

## Independent first-order RL reference

For an assumed exponential primary flyback current Ip(t) = I0 * exp(-t/tau_p), and a shorted RL target with tau_s = Ls/Rs:

    Ls * dIs/dt + Rs * Is = -M * dIp/dt, with Is(0) = 0

The exact closed-form secondary current is implemented in run_target_response_preservation_screen.py, including the equal-time-constant limit. Its predicted peak time and peak current are emitted alongside the ngspice post-turn-off post-turn-off target-loop peak current. Their ratio is diagnostic only; no acceptance threshold is derived from it.

### Reference point (analytical calculation only)

Using Lcoil = 171.42 uH, Rcoil = 0.3817 ohm, Rclamp = 47 ohm, the generic diode Rs = 0.1 ohm, and the previously logged TX peak I0 = 4.8916 A:

| Target R | Target tau | Analytical target-current peak | Peak time after TX off |
|---:|---:|---:|---:|
| 0.16 ohm | 125 us | about 1.10 A | about 13.18 us |
| 0.08 ohm | 250 us | about 1.15 A | about 15.52 us |
| 0.04 ohm | 500 us | about 1.18 A | about 17.93 us |

These are closed-form reference values under a single-exponential primary-decay assumption. They are not ngspice results or measurements. The estimate omits current sharing into the parallel generic TVS stack, nonlinear clamp/diode behaviour, coil parasitics, target geometry, conductivity distribution, soil, and the AFE transfer function.

## Outputs and interpretation

The CSV includes paired no-target and target ADC1/ADC2 voltages, signed target-induced ADC deltas, response amplitude, no-target baseline offset and drift, four-window/five-window readiness, target-response retention with active reset versus no reset, ngspice post-turn-off post-turn-off target-loop peak current, and the independent analytical RL peak estimate.

Interpret zero-target baseline readiness and target-response preservation separately. ADC1 and ADC2 share the parent model's ideal buffered source; this screen therefore does not qualify channel mismatch, ADC noise, quantization, or dual-ADC DMA behaviour.

## Evidence boundary

This is a reduced-order, single shorted-RL target surrogate coupled to the behavioural Mono-PI TX/RX deck. It is not a metal-material model, FEM field solution, 3-D target model, soil model, depth predictor, physical AFE model, or hardware qualification. The reset topology, target R/L/M, switches, protection network, and timings remain unapproved. No components are selected or approved, inventory remains empty, and production TX remains locked.
