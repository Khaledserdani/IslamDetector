# ISLAM 2 — TX over-current protection behavioural SPICE results (2026-12-13)

Status: CI model validation passed on the recorded source revision. This is not hardware qualification, not a vendor macro-model validation, and not approval of a component or circuit.

## Exact source and run

- Repository: `Khaledserdani/IslamDetector`
- Branch: `engineering/islam2-tx-spice-ci-validation`
- Tested commit: `a13f927c7265114912ea2f368ae000fee37521af`
- GitHub Actions run: [49109667601](https://github.com/Khaledserdani/IslamDetector/actions/runs/49109667601), run number 989
- Job: `analytical-references` — success
- The Elmer FEM job was skipped; it is not part of this validation.

## Completed CI checks

All steps in `analytical-references` passed:
1. PI pulse source and winding dimensional consistency.
2. DD32 analytical TX sweep.
3. ngspice installation and analytical RLC/TX RL references.
4. Current 1 mm Mono PI TX transient template.
5. 45-case TX clamp sensitivity sweep.
6. TX current-limit analytical comparison self-test.
7. 15-case behavioural ngspice TX protection cutoff sweep.

## Analytical current-limit comparison

The comparison generated 18 rows: the legacy STM32G474 DAC3/COMP1 direct-shunt baseline plus INA310A-Q1 A1–A5 candidates across 10, 15 and 20 mΩ shunts.

Under the script's stated assumptions (4.60 A nominal comparator setpoint, ±1% shunt, ±0.1% divider ratio, ±0.15% gain error, 580–620 mV comparator threshold, and 5 V supply with 0.2 V output headroom), five INA310A configurations passed the output-headroom screen:
- 10 mΩ: A1 and A2.
- 15 mΩ: A1 and A2.
- 20 mΩ: A1 only.

The other INA310A gain/shunt combinations were rejected by the 4.8 V output-headroom screen. This is a screening calculation, not a final selection. The legacy 13.03 mV DAC+COMP-only error budget remains too broad to claim a precise 5 A trip point.

## Behavioural ngspice cutoff results — earlier model

The five screened configurations were run at three assumed total delays (1.20, 1.35 and 1.50 µs), for 15 cases total.

| Configuration | Delay (µs) | Peak current (A) |
|---|---:|---:|
| INA310A1, 10 mΩ | 1.20 | 4.906880 |
| INA310A1, 10 mΩ | 1.35 | 4.914909 |
| INA310A1, 10 mΩ | 1.50 | 4.924081 |
| INA310A2, 10 mΩ | 1.20 | 4.899995 |
| INA310A2, 10 mΩ | 1.35 | 4.908027 |
| INA310A2, 10 mΩ | 1.50 | 4.917202 |
| INA310A1, 15 mΩ | 1.20 | 4.899246 |
| INA310A1, 15 mΩ | 1.35 | 4.907257 |
| INA310A1, 15 mΩ | 1.50 | 4.916410 |
| INA310A2, 15 mΩ | 1.20 | 4.894666 |
| INA310A2, 15 mΩ | 1.35 | 4.902680 |
| INA310A2, 15 mΩ | 1.50 | 4.911834 |
| INA310A1, 20 mΩ | 1.20 | 4.896198 |
| INA310A1, 20 mΩ | 1.35 | 4.904191 |
| INA310A1, 20 mΩ | 1.50 | 4.913322 |

This earlier model used an idealized inductor-current comparator. It has been superseded by the shunt-path model described below; retain these numbers only as historical baseline results.

## Critical interpretation boundary

The model is deliberately simplified:
- The shunt is represented as an ideal low-side resistor; there is no Kelvin routing, shunt inductance, parasitic coupling, common-mode transient, or PCB ground-return model.
- The amplifier and comparator are behavioural ideal blocks, not a TI INA310A-Q1 vendor macro-model. Amplifier bandwidth, input offset dynamics, output swing/recovery, comparator hysteresis/overdrive propagation, input bias, open-drain pull-up, and internal latch implementation are not modelled.
- The comparator threshold in the behavioural deck is mapped from the analytical worst-case late-trip current. The individual tolerance contributors are not independently randomized or swept inside ngspice; the analytical comparison supplies the selected bound.
- The RC delay is a surrogate for the downstream shutdown path. HRTIM fault logic, gate-driver propagation, MOSFET gate charge, Miller plateau, MOSFET turn-off, commutation, and real parasitics are not modelled.
- The model uses first-order coil RL values and idealized switch/clamp elements; no measured coil/cable data or bench correlation exists.

Consequently, “all model cases stayed below 5 A” is a result under stated model assumptions, not a guaranteed real-world 5 A ceiling.

## Required next engineering work

1. Add a non-ideal shunt/Kelvin model with parasitic inductance, TCR, tolerance and realistic return path.
2. Replace ideal amplifier/comparator blocks with vendor models where available, or bounded transfer models derived from datasheets and verified against limits.
3. Model comparator hysteresis, threshold, propagation vs overdrive, output topology/pull-up, and recovery.
4. Add the actual STM32G474 HRTIM fault routing/latch/re-arm state and a separately parameterized gate-driver/MOSFET shutdown stage.
5. Add tolerance sweeps for supply, gain, threshold, temperature, parasitics and coil variation.
6. Obtain and test a vendor electrothermal TVS model for ngspice compatibility; do not infer thermal life from the current generic TVS model.
7. Correlate the complete model against measurements after hardware is assembled.

## Project constraints

- No hardware components are currently in the project inventory.
- No MOSFET, TVS, current-sense amplifier, shunt, comparator, or other component is approved for purchase.
- No final schematic, PCB, or BOM has been released.
- KiCad has not yet been used to create a project schematic or PCB.
- PR #45 remains a draft and must not be merged without explicit user approval.

## Follow-up: measured threshold-to-gate delay (CI run 49110107082)

The behavioural runner was extended to measure the actual current-threshold crossing (`T_TRIP`) and gate-off threshold (`T_GATE`) independently, then assert that their difference is within 0.04 µs of the requested delay.

- Exact tested commit: `51b0a3d01e01d9f94ca47a0c2f14d198cecb2d6f`
- GitHub Actions: [49110107082](https://github.com/Khaledserdani/IslamDetector/actions/runs/49110107082)
- Result: all 15 cases passed; the analytical sweep and behavioural sweep both completed successfully.
- Requested delays: 1.20, 1.35 and 1.50 µs.
- Measured trip-to-gate delays across all 15 cases: approximately 1.193–1.509 µs.
- Maximum absolute delay error observed: approximately 0.0088 µs.
- Peak current range remained 4.894666–4.924081 A in that behavioural setup.

This closes the timing-measurement gap in the behavioural harness only. It does not qualify a physical HRTIM/driver/MOSFET chain.

## Follow-up: explicit shunt-sensing path (CI run 49110295691)

The source was then changed so the comparator no longer observes the inductor current directly. The behavioural netlist now routes current through a low-side shunt and forms the sense signal explicitly:

`I(L_COIL) → R_SHUNT → V(N_SW) → B_AMP (GAIN) → B_DIV (DIVIDER) → VCOMP → B_LATCH_DRV`

- Tested commit: `41a49be3a681c87ad7767966320e1b554f26c220`
- GitHub Actions: [49110295691](https://github.com/Khaledserdani/IslamDetector/actions/runs/49110295691)
- Job `analytical-references`: success; all 12 steps completed.
- Elmer FEM job: skipped.
- All 15 behavioural cases passed.
- Peak current range: 4.894666–4.924081 A.
- Measured trip-to-gate delay range: approximately 1.193–1.509 µs.
- Maximum absolute delay error: approximately 0.0088 µs.
- The model records `T_TRIP`, `T_LATCH`, and `T_GATE`; the trip-to-gate assertion limit is 0.04 µs.

Important limits of this improvement:
- The shunt is an ideal low-side element and the sense chain remains ideal behavioural gain/divider/comparator/latch blocks.
- The comparator trip voltage is mapped from the analytical `trip_high_A` bound using nominal shunt, gain and divider values. This is a conservative threshold mapping for the selected analytical row, not an independent SPICE sweep of each physical tolerance contributor.
- It does not prove a real INA310A-Q1 implementation, true differential Kelvin sensing, HRTIM routing, hardware latch/re-arm, or physical gate-driver/MOSFET turn-off.
- Therefore the 5 A ceiling remains unqualified in hardware.

Latest recorded source revision: `41a49be3a681c87ad7767966320e1b554f26c220`. No component is selected, no purchase is authorized, no KiCad schematic/PCB has been created, and PR #45 remains unmerged.


## Follow-up: longer-delay analytical margin check from TI datasheet

A further datasheet review identified that the INA310A-Q1 propagation figures must not be treated as guaranteed maximums:
- TI lists 1 µs as the typical small-signal comparator propagation delay at 20 mV overdrive.
- TI lists 1.6 µs as the typical slew-rate-limited propagation delay for the stated 0.5 V to 4.5 V output transition condition.
- The datasheet table does not provide a maximum propagation-delay limit for these rows. The 1.6 µs value is therefore a useful slower reference case, not a guaranteed upper bound.
- The device's amplifier bandwidth values are typical (900–1300 kHz depending on gain); they are not a substitute for modelling the complete pulse response.
- TI also specifies 8 mV typical comparator hysteresis at 25°C and open-drain comparator output. Pull-up and load effects must be represented in the next model.

Source: TI INA310x-Q1 datasheet SBOSAD3, electrical characteristics, page 6: https://www.ti.com/lit/ds/symlink/ina310a-q1.pdf

Using the same first-order RL reference (L=171.42 µH, R=0.3817 Ω, V=12 V) and each candidate's analytical worst-case late-trip current, the current was recalculated after longer assumed total delays. These are analytical RL calculations, not new ngspice runs:

| Candidate | 1.6 µs total (A) | 1.8 µs total (A) | 2.0 µs total (A) | 2.5 µs total (A) |
|---|---:|---:|---:|---:|
| INA310A1, 10 mΩ | 4.928191 | 4.939995 | 4.951793 | 4.981265 |
| INA310A2, 10 mΩ | 4.921146 | 4.932952 | 4.944754 | 4.974234 |
| INA310A1, 15 mΩ | 4.921481 | 4.933288 | 4.945089 | 4.974568 |
| INA310A2, 15 mΩ | 4.916784 | 4.928593 | 4.940396 | 4.969881 |
| INA310A1, 20 mΩ | 4.918126 | 4.929934 | 4.941737 | 4.971220 |

Interpretation:
- All five candidates remain below 5 A in this first-order RL calculation through an assumed 2.5 µs total delay, but the A1/10 mΩ case reaches 4.981265 A and leaves very little margin.
- This is not a guarantee: the RL values are estimates, the comparator delay lacks a guaranteed maximum in the cited datasheet rows, and downstream HRTIM/driver/MOSFET turn-off delay has not been bounded.
- A robust design must derive a defensible worst-case total shutdown delay and include coil inductance/resistance variation, supply tolerance, shunt tolerance/TCR/inductance, amplifier/comparator limits, output pull-up/load, driver delay, MOSFET turn-off and commutation.
- Do not select the 10 mΩ/A1 combination based only on this result. The current-limit architecture and shunt value remain open pending the expanded model and bench validation.


## Follow-up: expanded ngspice shutdown-delay sweep (CI run 49112252689)

The behavioural runner's requested total-delay set was expanded from three points to seven:
`1.20, 1.35, 1.50, 1.60, 1.80, 2.00, 2.50 µs`.
Five analytically screened amplifier/shunt rows were each evaluated at all seven delays (35 cases).

- Source commit: `346b1b0d1d003dd3067a5a7789e4d91ddd7ffd8b`
- GitHub Actions run: [49112252689](https://github.com/Khaledserdani/IslamDetector/actions/runs/49112252689), run number 1000
- Job `analytical-references`: success; all 12 steps completed.
- Elmer FEM job: skipped.
- All 35 behavioural cases passed the model's delay assertion (absolute error ≤0.04 µs) and reported `below_5A_ceiling=YES`.
- Peak-current range across all 35 cases: 4.894666–4.984753 A.
- At the 2.50 µs request, the largest observed peak was 4.984753 A (INA310A1-Q1, 10 mΩ); measured trip-to-gate delay was 2.5059 µs.
- Across all cases, measured trip-to-gate delay ranged approximately 1.193–2.5088 µs.

Interpretation:
- This is a successful expanded behavioural-model sweep, not proof of a real 5 A ceiling. The largest modeled current at 2.5 µs is only about 15.2 mA below 5 A, so the margin is extremely small even before unmodelled physical effects.
- The RC stage is tuned to the requested delay; it is not a characterized HRTIM/driver/MOSFET chain. The ideal amplifier/comparator/latch, ideal low-side shunt, and simplified coil/switch/clamp remain.
- The separate first-order analytical table above is a different calculation; its values should not be conflated with this ngspice output.
- Do not approve a candidate or set the real protection threshold based on this behavioural pass. The next design step is to bound actual worst-case sensing and shutdown delay, then include non-ideal shunt, amplifier/comparator, open-drain pull-up, HRTIM, gate driver, MOSFET and parasitic effects.


## Follow-up: HRTIM route and firmware fail-closed audit

A source audit was performed after the expanded delay sweep to prevent the external INA310A candidate route from being confused with the earlier on-chip comparator route.

### Two distinct candidate routes — do not conflate

1. **External INA310A-Q1 comparator → STM32G474 PA12 / HRTIM1_FLT1**  
   The pin-route audit records PA12 as HRTIM1_FLT1 (AF13, LQFP64 pin 46), with a candidate active-high fault polarity and open-drain pull-up. This is only a datasheet-level candidate. PA12 conflicts with other alternate functions (USB_DP/FDCAN1_TX) and requires a full package/board pin audit. Pull-up rise time, comparator output behavior during power sequencing, wire-break behavior, and latch/reset truth table are not yet verified.

2. **STM32G474 internal COMP1 → HRTIM Fault 4**  
   This is a separate internal comparator path from the earlier STM32 baseline. It does not use the INA310A external output or PA12. Do not combine FLT1 and FLT4 as if they were one configured route; select and validate one architecture before pinout/schematic release.

### Firmware status discovered

The current `firmware/stm32g474/Core/Src/pi_safety_core.c` is a host-testable state machine, not a released HRTIM peripheral implementation:
- It checks a boolean `hardware_fault_inactive` interlock before arming.
- It has explicit hardware-overcurrent and interlock fault bits, fault latching, flyback handling, and explicit re-arm conditions.
- It does not yet configure COMP1, PA12 GPIO/AF, HRTIM FLT1/FLT4 source/polarity/filter/fault action, comparator latch, or a physical gate output.
- `PI_SAFETY_TEST_ALLOW_TX_PROFILE` defaults to 0. In that production default, `profile_safe()` returns false, so the release state machine remains TX-locked until a deliberately reviewed hardware/profile integration change is made. The test-only macro must not be enabled in release firmware.

This is a useful fail-closed boundary, not a missing safety check to bypass. No macro change is made here.

### Route closure requirements

- Resolve FLT1 versus FLT4 architecture and record the exact MCU/package/pin.
- Audit PA12 use across USB, FDCAN, debug, boot and connectors before assigning it.
- Implement and review the actual HRTIM hardware fault configuration and verify output-off behavior at reset, startup, brownout, comparator power loss, open wire, and latched fault.
- Measure the complete comparator-output → MCU fault input → HRTIM output → driver → MOSFET gate/current chain.
- Keep the production TX profile locked until hardware configuration, independent max-on-time protection, and fault-injection tests are in place.

No firmware hardware configuration was changed by this audit. No physical components, final pinout, schematic, PCB, or BOM are approved.
