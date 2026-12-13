# ISLAM 2 — TX protection closure audit (round 2)
Date: 2026-12-13
Branch: hardware/islam-nextgen-final-platform
Status: engineering audit only — no component selection, no hardware approval.

## Scope reviewed
Reviewed:
- `simulation/current_limit/compare_tx_current_limit.py`
- `simulation/current_limit/run_tx_protection_spice.py`
- `hardware/ISLAM2_TX_CURRENT_SENSE_CANDIDATE_SCREENING_2026-12-13.md`
- `hardware/ISLAM2_TX_FAST_CLOSURE_ACTION_PLAN_2026-12-13_AR.md`

## Confirmed useful work
1. The comparison script applies gain-specific INA310A-Q1 RTI offset values and adds the published maximum offset drift to the temperature endpoints.
2. It screens output headroom at the 5 A ceiling and exposes shunt/divider tolerances as assumptions rather than pretending they are selected components.
3. The ngspice runner sweeps seven requested trip-to-gate delays and records peak current, trip time, latch time, and gate-off time.
4. Both scripts explicitly identify themselves as analytical/behavioural screening, not hardware qualification.

## Closure blockers found in the present models

### A. The current-limit bound is not yet a complete worst-case bound
The analytical trip interval includes comparator threshold range, amplifier offset/drift, gain error, and placeholder shunt/divider tolerances. It does not yet bound all of:
- shunt TCR and pulse self-heating / resistance change;
- divider resistor absolute tolerance, ratio tracking, temperature coefficient, and comparator input-bias loading as separate terms;
- comparator hysteresis maximum (the screening note gives a typical value, which is not a worst-case limit);
- comparator propagation delay maximum under the actual overdrive and common-mode transient waveform;
- amplifier recovery/saturation behaviour during the switching transient;
- PCB Kelvin pickup, shunt ESL, common-source inductance, and ground bounce.

Consequently, the reported trip_low/trip_high values are partial screening intervals, not certified worst-case current thresholds. A field named "trip_high_A" must not be described as a guaranteed maximum trip current.

### B. The delay sweep is a sensitivity study, not a guaranteed shutdown-time bound
The ngspice runner chooses requested total delays from 1.20 to 2.50 µs and tunes an RC element to reproduce them. This proves only that the behavioural deck can exercise those delay points. It does not establish that the actual INA310A + MCU HRTIM + pull-up + driver + MOSFET chain has a maximum delay at or below 2.50 µs.

The next model must represent each delay stage separately and classify each value as:
- guaranteed maximum from the applicable datasheet condition;
- measured maximum from a defined bench test;
- engineering assumption;
- unknown/unbounded.

Any unknown stage blocks a safety pass. Do not replace an unknown maximum with a typical value.

### C. The RL reference is not the final coil/switching plant
The simplified reference uses L=171.42 µH, Rcoil=0.3817 Ω and V=12 V. The SPICE deck adds idealized switch/shunt/clamp elements, but it does not yet sweep:
- coil L/R tolerance and temperature;
- supply minimum/maximum and wiring resistance;
- MOSFET RDS(on), gate charge, Miller plateau, and driver source/sink limits;
- clamp voltage/current/energy and parasitic inductance;
- shunt ESL and actual Kelvin geometry;
- switching-node/common-mode coupling into the sense amplifier.

The simulated peak current is therefore conditional on a simplified plant.

### D. Hardware fault route remains unverified
No evidence in the reviewed files closes the exact STM32G474RE package pin/alternate-function mapping, polarity, reset state, asynchronous HRTIM fault action, latch, explicit re-arm, or independent maximum-on-time implementation. PA12/HRTIM1_FLT1 and internal COMP routing must remain separate candidate architectures until the exact package and board pin allocation are audited from the ST datasheet/reference manual.

## Required next implementation sequence
1. Add machine-readable parameter classes and fail-closed reporting: any required safety parameter marked unknown must force result status to `INCOMPLETE — NO SAFETY PASS`.
2. Extend the analytical sweep with shunt TCR, divider absolute/ratio tracking, comparator bias loading, and only datasheet-guaranteed hysteresis limits. If no maximum is published, retain an explicit unknown.
3. Replace the single RC delay with a stage-by-stage timing budget. Do not assign a maximum to stages lacking a guaranteed datasheet bound.
4. Add coil, supply, switch, clamp, shunt ESL, and Kelvin/ground-return corners to the plant model.
5. Audit the exact STM32G474RE package pin and HRTIM fault routing from official ST documentation; produce a pin-level table with source page/table references.
6. Only after items 1–5, evaluate whether any candidate has enough margin below 5 A. No setpoint change is authorized by this audit.

## Current decision
- No INA310A variant or shunt value is selected.
- No MOSFET, gate driver, clamp, divider network, PCB, or BOM is approved.
- TX remains disabled by default; no real coil or bench test is available.
- Physical inventory remains zero.
- KiCad source schematic/PCB and manufacturing outputs remain absent.
- PR #10 remains Draft and unmerged; do not merge to main or publish an APK on the basis of this audit.

## Acceptance rule
A model-only result can prioritize engineering work but cannot qualify TX protection. A safety pass requires bounded worst-case current and shutdown time, verified fail-safe hardware fault behaviour, explicit latch/re-arm and independent pulse timeout, followed by limited-energy bench validation with appropriate instrumentation.
