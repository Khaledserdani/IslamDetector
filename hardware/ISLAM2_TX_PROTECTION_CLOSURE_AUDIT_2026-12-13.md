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


## Addendum — ES0430 Rev 10 and HRTIM fault-path closure review

Reviewed the official ST ES0430 Rev 10 (November 2026) and RM0440 Rev 9 on 2026-12-13. The official revision table includes STM32G474RE and identifies silicon revisions through DBGMCU_IDCODE.REV_ID: Rev Z = 0x2001, Rev Y = 0x2002, Rev X = 0x2003.

### COMP silicon erratum — material impact on the internal current-trip candidate

ES0430 section 2.9.1 states that the comparator is not fully tested in production for Rev Z and Rev Y. For these revisions, the substitute comparator offset specification is -20 mV minimum, -15 mV / +2 mV typical, and +3 mV maximum over the full VDDA and temperature range. The erratum has no workaround. The ES0430 summary marks this limitation N for Rev Z and Rev Y, and not applicable for Rev X.

The PR description's 2026-12-12 baseline candidate is:
- 20 mΩ Kelvin shunt;
- INA293A1 gain 20;
- Rtop 10.0 kΩ / Rbottom 12.1 kΩ divider;
- PB1 / COMP1_INP with DAC3_CH1 / COMP1_INM;
- COMP1 → HRTIM Fault 4.

For that provisional gain/divider/shunt combination, the small-signal slope at the COMP input is approximately:
0.020 Ω × 20 V/V × (12.1 kΩ / 22.1 kΩ) = 0.2190 V/A.
Thus the 20 mV erratum endpoint corresponds to approximately 91 mA of equivalent current-input error; the +3 mV endpoint corresponds to approximately 13.7 mA. These are sensitivity conversions only. The actual trip-direction effect depends on comparator polarity, signal routing, DAC error, common-mode behaviour, and all other error terms. They are not a new trip threshold or a complete error budget.

**Disposition:** the existing 13.03 mV legacy COMP/DAC threshold assumption in `compare_tx_current_limit.py` must not be reused as a valid Rev Z/Y internal-COMP error bound. The internal COMP1 → FLT4 route is blocked until the actual MCU revision is known and the full asymmetric erratum, DAC/reference limits, threshold polarity, and dynamic behaviour are recalculated. No assumption is made that the eventual MCU will be Rev X.

### Distinguish the two current-sense architectures

The repository currently contains two different candidate architectures which must not be conflated:
1. PR #10 description: INA293A1 + internal STM32 COMP1 → HRTIM FLT4.
2. Current-sense screening document: TI INA310A-Q1 integrated amplifier/comparator → external HRTIM digital fault input.

The external INA310A comparator decision does not use the STM32 internal COMP comparator for its current threshold and therefore avoids this particular internal-COMP offset erratum in the trip-decision element. It does **not** remove the need to close INA310A threshold/offset/overdrive limits, external fault-pin electrical levels, HRTIM input filter/polarity, propagation delay, gate-driver/MOSFET turn-off, and independent timeout. Neither architecture is selected.

### HRTIM silicon limitations to encode in the target firmware review

ES0430 Rev 10 lists these HRTIM limitations for Rev Z, Rev Y, and Rev X:
- **2.11.1 — partial workaround:** in up-down counting with ROM[1:0] = 2, an unwanted update event can also occur at counter reset when TxREPU, TxRSTU, or RSYNCU settings propagate the event. This can create an unintended output set/reset on update. The documented workarounds are to temporarily disable updates around the expected reset using MUDIS/TxUDIS, or avoid the affected update-enable combinations and use software update through MSWU/TxSWU.
- **2.11.2 — workaround available:** in burst mode plus up-down counting, starting burst idle at the crest or during down-counting can cause the timer to resume down-counting from the crest. The documented workaround is to arrange the burst trigger so burst idle starts during the up-counting phase.
- **2.11.3 — workaround available:** with GTCMP1 or GTCMP3 enabled, a compare-register update exactly two HRTIM clocks before a compare match and within the specified comparison window can produce an incorrect PWM output level when CKPSC < 6. The documented workarounds include the compare-flag clear/write/read/read/check sequence, avoiding the critical two-cycle update window, constraining new compare values, or setting CKPSC above five.

The exact HRTIM counter mode, ROM, burst mode, GTCMP bits, CKPSC, update sources, and compare-write sequence must be fixed and reviewed in the actual STM32G474 target firmware before any PWM/one-pulse implementation is accepted. Portable host C tests do not exercise these silicon-specific timing cases.

### HRTIM fault-input configuration rules from RM0440

RM0440 Rev 9 confirms:
- FLTxSRC selects either the digital input or the corresponding internal built-in comparator source; FLTxP sets active-low or active-high polarity.
- FLTxF = 0000 bypasses the digital filter and makes the fault path asynchronous to fHRTIM. Any non-zero filter setting uses a sample counter and adds latency; short transitions can be rejected before N valid samples. At fHRTIM = 170 MHz, documented filter settings span from tens of nanoseconds to several microseconds (up to 3.01 µs for one of the slowest settings). This added time must be included in shutdown timing if filtering is enabled.
- FLTSD[1:0] in HRTIM_FLTINR2 selects the fault-filter sampling-clock divisor and **must be written before any FLTxE enable bit**.
- The global FLTLCK write-once bit locks FLT1EN..FLT6EN until system reset. Each FLTxE must be enabled deliberately; a disabled channel is ignored.
- Each channel's FLTxLCK is write-once and locks that channel's enable, polarity, source, filter, and blanking configuration until reset.
- Each timer output's FAULTx[1:0] defines the fault level: 00 means no fault response; 01 active level; 10 inactive level; 11 tri-state, requiring an external pull. POLx and the external gate-driver input polarity must be considered together so the physical MOSFET gate is driven off in the fault state.
- A fault places the output in the configured FAULT state; software OEN/ODIS transitions participate in leaving/re-entering states. The firmware must preserve a sticky software lockout and require an explicit re-arm after the source is inactive and all self-checks pass. It must not auto-restart TX simply because the comparator signal disappears.

For the fast over-current path, a filtered FLTxF setting must not be used by default without a proven noise reason and an explicit worst-case filter-delay budget. The unfiltered asynchronous path is the faster candidate, but still requires fault-pulse/noise immunity, polarity, pull-up, reset-state and hardware bench validation. Do not enable blanking on the over-current channel unless a separate analysis proves that no unsafe current interval can be hidden.

### Fail-closed firmware initialization requirements

Before any timer output can be enabled:
1. Keep TX output disabled and the external gate-driver disable asserted by hardware-default bias.
2. Configure FLTSD before any FLTxE enable, select the intended source/polarity/filter, and verify register read-back.
3. Configure the timer output FAULT state to the electrically inactive gate state; verify the output polarity and external driver polarity as a complete chain.
4. Enable the selected fault channel and timer-unit fault routing; read back all relevant enable and lock state.
5. Perform a fault-injection self-test which confirms that a fault forces the physical gate command inactive and that the latch/lockout prevents automatic restart.
6. Only then may a separately authorized arm sequence release TX. Loss of power, reset, open sensor connection, invalid read-back, or failed self-test must leave TX disabled.

Do not set any write-once lock bit until the configuration has been read back and checked. Once locked, a configuration error may require system reset and cannot be corrected by ordinary register writes.

### Primary ST references for this addendum

- ST ES0430 Rev 10, November 2026: https://www.st.com.cn/resource/en/errata_sheet/es0430-stm32g471xx473xx474xx483xx484xx-device-errata-stmicroelectronics.pdf — Table 2 (device/revision codes), Table 3 (revision applicability), sections 2.9.1 and 2.11.1–2.11.3.
- ST RM0440 Rev 9: https://www.st.com/resource/en/reference_manual/dm00355726-stm32g4-series-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf — section 28.3.17 (fault input selection, polarity, filtering, fault states), HRTIM_FLTINR2 (FLTSD ordering), HRTIM_FLTINR1/R2 channel locks, and HRTIM_FLTR register (global enable lock).
- ST DS12288 Rev 6: https://www.st.com/resource/en/datasheet/stm32g474re.pdf — Table 60 (HRTIM fault response timing limits; characterization, not production-tested).

### Current engineering disposition

- Internal COMP1 → FLT4 is **not accepted** on an unknown silicon revision; Rev Z/Y carry the no-workaround comparator offset erratum.
- External INA310A comparator → external HRTIM FLT input is not approved as the sole primary cutoff: its electrical-characteristics table does not provide a guaranteed maximum comparator delay for our required conditions. It remains a sensing/threshold candidate only; external pin allocation, threshold, latch, timing and electrical closure remain open.
- No HRTIM output/fault firmware has yet been qualified on STM32G474RE silicon. The target HAL/CMSIS/HRTIM/COMP/DAC/ADC/DMA firmware project is still absent.
- No schematic/PCB/KiCad/Gerbers, selected safety BOM, physical inventory, or bench measurements exist.
- TX remains disabled by default. No component, current setpoint, pulse width, fault route, or hardware safety pass is approved.
- PR #10 remains Draft, open, and unmerged.


## Professional simplification decision — 2026-12-13

The single-source engineering workflow and revised TX safety architecture are documented in:
`hardware/ISLAM2_PROFESSIONAL_WORKFLOW_AND_PROTECTION_SIMPLIFICATION_AR_2026-12-13.md`.

Key decisions:
- EasyEDA Pro Online is the sole planned EDA route for schematic/PCB/DRC/BOM/Gerber; do not start a parallel KiCad design. The EDA project must be exported and versioned in GitHub.
- HRTIM is a pulse timing source, not the only over-current cutoff.
- TX gate permission is to be dominated by an external hardware over-current latch, an independent maximum-pulse window, and default-off power/driver logic. This is a functional requirement, not yet a schematic.
- INA310A-Q1 is not approved as the sole primary cutoff because no guaranteed maximum comparator propagation delay was identified in its electrical-characteristics limits for this application.
- INA300 is excluded from the fast cutoff path because its selectable alert response begins at 10 µs.
- TLV3201 / LTC6752 and INA293A1-front-end combinations remain candidates only; common-mode and offset limits, amplifier delay, and output fail-safe behaviour are not closed.
- LTC6993-1 is a one-shot research candidate only; timing-element open/short failure must be analyzed and it cannot be assumed fail-safe by itself.
- NUCLEO-G474RE AT3/AT4 are the future Rev X development-board identifiers in the ST table; AT2 maps to Rev Y. No procurement is approved and silicon revision must be verified by DBGMCU_IDCODE on receipt.
- HRTIM errata 2.11.1–2.11.3 remain applicable even on Rev X; the selected timer mode and register update strategy must still avoid or implement documented workarounds.
- Mobile-browser suitability of complex EasyEDA PCB editing is unverified. No claim is made that the ST desktop tools run natively on Android.
- No comparator, timer, shunt, current threshold, pulse width, MOSFET, or PCB is selected. TX remains disabled by default.

### Immediate next design gate

Create only the top-level functional schematic blocks in EasyEDA Pro (no package footprints or purchase values yet), then close each interface contract:
- power rails and power-good;
- shunt/Kelvin pair and amplifier common-mode;
- comparator threshold, latch, output polarity and open-wire behaviour;
- independent maximum-pulse window and its timer-component fault modes;
- gate-driver enable, pull-down and MOSFET VGS discharge;
- STM32 HRTIM PWM/fault telemetry;
- ESP32-S3 Wi-Fi interface (outside the TX safety path).

Do not release PCB/Gerber or permit TX until the worst-case timing/threshold budget, target firmware, fault-injection and bench gates are closed.
