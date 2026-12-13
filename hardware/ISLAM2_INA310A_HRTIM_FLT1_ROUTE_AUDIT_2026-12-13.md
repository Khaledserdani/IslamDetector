# ISLAM 2 — INA310A candidate to STM32G474 HRTIM FLT1 route audit

Status: pin-route research only. Not a released schematic or firmware configuration.

## Finding

The STM32G474RE datasheet DS12288 Rev 6 pin-definition table lists PA12 as an alternate-function pin for HRTIM1_FLT1. For the LQFP64 package, PA12 is package pin 46. The alternate-function selection is AF13 (confirm against the current STM32CubeG4 device database before firmware generation).

Official source:
- https://www.st.com/resource/en/datasheet/stm32g474re.pdf
- Pin-definition table 12, PA12 row.
- DS12288 Rev 6 reports HRTIM output response to digital fault: 9 ns typical, 20 ns maximum, and minimum fault pulse width 7 ns (characterization-based values).

The HRTIM reference manual RM0440 Rev 9 describes FLTxSRC=00 as the corresponding external HRTIM_FLTx digital input, and FLTxSRC=01 as an internal comparator source. It also states that FLTxF=0000 disables the digital filter so the fault acts asynchronously, independently of the HRTIM clock.

Official source:
- https://www.st.com/resource/en/reference_manual/dm00355726-stm32g4-series-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf
- HRTIM fault-protection section and Figure 271 / Table 228.

## Candidate connection logic

The INA310x-Q1 comparator has an open-drain output. TI describes CMP_IN above the internal 0.6 V threshold as causing the comparator output to go high (open-drain transistor released); below the falling threshold, the output is pulled low.

For a candidate PA12/FLT1 connection:
- Pull up the comparator output to the STM32 3.3 V logic rail using a resistor selected from TI output sink/leakage limits and STM32 input constraints.
- Configure HRTIM FLT1 polarity as active-high (FLT1P=1), so a high level indicates overcurrent.
- Configure FLT1 source to the external digital input (FLT1SRC=00).
- Configure FLT1 digital filter disabled (FLT1F=0000) unless later noise analysis proves a filter is necessary; any filter adds latency.
- Verify comparator latch mode so an overcurrent event holds the output high until an explicit re-arm/reset.
- Verify HRTIM output fault state is gate-off, and that firmware cannot re-enable the output while the comparator remains latched.
- Consider the open-drain fail-safe state: if the comparator loses power and its output transistor releases, the external pull-up drives PA12 high and requests a fault. Confirm this behavior against the exact device's power-off output specifications and the actual supply sequencing.

This logic must be rechecked against the complete INA310A-Q1 datasheet, not inferred from the product-page summary alone. The comparator's output polarity, reset/latch truth table, startup state, and behavior during supply ramp must be explicitly tested.

## Timing estimate

The MCU's digital HRTIM fault response is much faster than the candidate comparator's headline 1 µs propagation delay. For first-order timing budgeting only:
- INA310A comparator: about 1 µs published propagation delay (conditions and overdrive matter).
- STM32 HRTIM digital fault path: 9 ns typical / 20 ns maximum characterization result.
- Total must additionally include open-drain rise/fall behavior, pull-up RC, PCB trace, gate-driver propagation, MOSFET turn-off, and current commutation.

The existing coil first-order model uses L=171.42 µH, R=0.3817 Ω, and 12 V. At 5 A, the ideal RL slope is:
dI/dt = (12 - 5 × 0.3817) / 171.42 µH ≈ 0.0589 A/µs.
Thus 1 µs of delay alone corresponds to roughly 59 mA additional current at that operating point, before accounting for the complete shutdown chain and model/coil tolerances. This is an analytical estimate, not a guaranteed overshoot bound.

## Pin-conflict and package audit still required

PA12 is LQFP64 pin 46 and also has other alternate functions (including USB_DP and FDCAN1_TX). The current project pin allocation must be audited end-to-end before assigning PA12 to FLT1. Do not assume it is free merely because the intended phone link is Wi-Fi.

The existing project pin notes include PA0/ADC1_IN1, PA1/ADC2_IN2, and PB1/COMP1_INP / ADC3_IN1 functions. PA12 must be checked against all current firmware, boot, debug, communication, and future expansion assignments.

## Required tests before design release

1. Confirm PA12 AF13 in the exact STM32G474RE LQFP64 package using the current official datasheet and STM32CubeG4 pin database.
2. Audit all PA12 use in firmware, boot configuration, USB/FDCAN, debug, and board connectors.
3. Verify the INA310A-Q1 comparator output truth table and latch/reset timing from the full datasheet.
4. Calculate pull-up value, output low level, leakage, and RC rise time across temperature and tolerance.
5. Check fault-active polarity during power-up, MCU reset, comparator brownout, broken signal wire, and open-drain fault conditions.
6. Verify HRTIM FLT1 source, polarity, filter, fault state, output enable, and latch/re-arm behavior in firmware.
7. Inject faults at multiple points in a current-limited test setup and measure comparator output, PA12, HRTIM gate output, VGS, VDS, and coil current with suitable probes.
8. Recalculate worst-case current overshoot using the complete measured propagation chain.

## Decision

PA12 / HRTIM1_FLT1 is a verified candidate digital fault route at the datasheet pin-function level. The INA310A-Q1 to PA12 route is not yet approved. No pin assignment, comparator, shunt, pull-up, firmware, schematic, PCB, or BOM is final. No hardware is in the project inventory.
