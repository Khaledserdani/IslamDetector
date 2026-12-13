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


## Addendum — STM32G474RE HRTIM fault routing audit (ST official documents)

Reviewed ST STM32G474 datasheet DS12288 Rev 6 and reference manual RM0440 Rev 9 on 2026-12-13.

### Exact routing correction
The internal comparator mapping is channel-specific; it is not a generic COMP1-to-FLT1 connection:

| HRTIM fault channel | External fault pin (RM0440 Table 228) | Internal comparator source | STM32G474RE LQFP64 package pin |
|---|---|---|---|
| FLT1 | PA12 | COMP2 | PA12 = pin 46 |
| FLT2 | PA15 | COMP4 | PA15 = pin 50 (pinout figure) |
| FLT3 | PB10 | COMP6 | PB10 = pin 31 |
| FLT4 | PB11 | COMP1 | PB11 = pin 33 |
| FLT5 | PB0 or PC7 | COMP3 | package/pin choice requires board-level selection |
| FLT6 | PC10 | COMP5 | PC10 = pin 52 |

Important correction to earlier shorthand: **COMP1 is the internal source for FLT4, not FLT1. COMP2 is the internal source for FLT1.** The external PA12 input can still be used as FLT1 when FLT1 source selection is external. Do not conflate external pin routing with internal comparator routing.

### Pin-level implications for LQFP64
- External PA12 → HRTIM FLT1 is available on LQFP64 pin 46. Datasheet lists PA12 alternate functions including HRTIM1_FLT1 and COMP2_OUT; additional function USB_DP. This creates a board-level conflict if USB_DP is needed.
- Internal COMP1 → HRTIM FLT4 is available through RM0440's on-chip fault source selection; the corresponding external FLT4 pin is PB11, LQFP64 pin 33. Internal routing does not require using PB11 as an external signal pin, but PB11 is the external FLT4 pad if FLT4 is configured for external source.
- Internal COMP2 → HRTIM FLT1 is also available through RM0440's on-chip source selection. It is distinct from routing an external INA310 output through PA12.
- PA12/PA15 have debug/USB/peripheral multiplexing implications; final pin allocation must be checked against the complete board interface list before a route is frozen.

### HRTIM response figures — scope carefully
ST DS12288 Rev 6 Table 60 reports:
- Digital fault response latency from HRTIM1_FLTx digital input to HRTIM output: typical 9 ns, maximum 20 ns.
- Minimum fault pulse width: 7 ns.
- Analog fault response latency from COMPx_INP input pin to HRTIM output: typical 16 ns, maximum 31 ns.
- The datasheet footnote says these values are based on characterization results and are not production tested.

These figures describe the HRTIM portion under the datasheet's stated conditions. They do **not** include external current-sense amplifier/comparator delay, external open-drain pull-up rise time, board propagation, gate-driver delay, MOSFET gate discharge/Miller behaviour, or actual power-stage turn-off. They must not be added as if they were the complete shutdown-chain maximum.

### Fault configuration safety mechanisms
RM0440 Rev 9 states that each HRTIM fault channel has write-once lock bits for fault conditioning configuration (enable, polarity, source, filter) and for the timer-unit fault enable selection. These locks can freeze configuration until HRTIM or system reset. RM0440 also specifies that the output state during a fault is configured per timer output through the fault action fields.

This establishes available hardware mechanisms, not a completed safe configuration. Firmware must still define and verify:
- active polarity and electrical bias such that disconnected sensing/power is fail-safe;
- asynchronous filter/bypass selection and minimum pulse width compatibility;
- fault action on the exact TX output(s), with inactive gate state;
- lock timing only after read-back/self-check of the intended configuration;
- sticky fault handling and explicit re-arm interlock;
- independent maximum-on-time protection not dependent on the same comparator path.

### Engineering disposition
This audit narrows the MCU routing candidates but does not select the current-sense architecture:
1. External INA310A comparator output → PA12 / FLT1 (LQFP64 pin 46), subject to USB_DP conflict, polarity, pull-up, and input conditioning review.
2. Internal COMP1 → FLT4 (PB11 external pad pin 33 if used externally), with COMP1 input routing and threshold configuration reviewed separately.
3. Internal COMP2 → FLT1, also separate from the external PA12 path.

No route is approved until exact COMP input pin/channel configuration, fault polarity/filter, reset state, HRTIM output fault action, gate driver disable polarity, and independent timeout are verified in target firmware and hardware.

### Official source references
- ST DS12288 Rev 6, Table 12 / LQFP64 pinout: PA12 pin 46, PB11 pin 33, PA12 alternate functions.
- ST DS12288 Rev 6, Table 60: HRTIM fault response latency and minimum pulse width.
- ST RM0440 Rev 9, Table 228: HRTIM fault channel source mapping (PA12/COMP2 for FLT1; PB11/COMP1 for FLT4).
- ST RM0440 Rev 9, HRTIM fault section: fault configuration locks, timer fault enables, and output fault-state configuration.
- Official documents: https://www.st.com/resource/en/datasheet/stm32g474re.pdf and https://www.st.com/resource/en/reference_manual/dm00355726-stm32g4-series-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf
