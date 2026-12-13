# ISLAM 2 — Electrical Interface Contract Register Rev A

Date: 2026-12-13  
Branch: `hardware/islam-nextgen-final-platform`  
Parent architecture: `hardware/ISLAM2_TOP_LEVEL_FUNCTIONAL_SCHEMATIC_REV_A_2026-12-13.md`  
Status: Open engineering register. No component values or operating setpoints are approved.

## 1. Rule for closing an interface

An interface is closed only when all of the following are documented:
- source and destination part numbers/revisions;
- absolute minimum/maximum voltage and current, including power-up/down and fault states;
- logic threshold, polarity, pull-up/pull-down and leakage;
- propagation/settling maximum across temperature, supply, loading and overdrive;
- transient/common-mode range and recovery;
- startup/reset/open-wire/short-wire behaviour;
- tolerance stack-up and explicit margin;
- simulation evidence and, where required, bench evidence.

A typical value is not a worst-case guarantee. A graph or product-page headline is not a substitute for a guaranteed maximum. Unknown values remain marked UNKNOWN and block release.

## 2. Interface register

| ID | Interface | Must establish before schematic values | Required fail-safe state | Status |
|---|---|---|---|---|
| PWR-01 | External input → protection | Input source type, min/max voltage, polarity, surge, reverse energy, connector current, inrush | TX disabled during invalid input | UNKNOWN |
| PWR-02 | Power tree → logic rails | Rail nominal/range, sequencing, ripple, UVLO, load steps, brownout | POWER_GOOD inactive until all critical rails valid | UNKNOWN |
| PWR-03 | Power tree → TX stage | Maximum bus voltage, source impedance, pulse current, decoupling, return path | Gate driver disabled when rail invalid | UNKNOWN |
| PWR-04 | Power tree → analog/RX | Analog rail range/noise, PSRR, ground coupling, sequencing | AFE input protected; no invalid ADC data accepted | UNKNOWN |
| TX-01 | STM32 HRTIM → permission gate | VIH/VIL, polarity, edge rate, reset pin state, maximum pulse request | No PWM request at reset/unpowered state | UNKNOWN |
| TX-02 | Shunt → current-sense front end | Shunt Kelvin voltage range, common-mode, differential transient, ESL, TCR, self-heating, power | Open/short/invalid sense must inhibit TX | UNKNOWN |
| TX-03 | Sense front end → comparator | Gain min/max, offset/drift, bandwidth, overload recovery, output range, delay | Invalid/overrange signal must not silently permit TX | UNKNOWN |
| TX-04 | Comparator → fault latch | Guaranteed max delay at actual overdrive/VCM/temp/load, output type, startup, open-drain pull-up, loss-of-supply state | Fault asserted or gate permission removed on invalid condition | UNKNOWN |
| TX-05 | Fault latch → permission gate | Active polarity, set/reset dominance, propagation max, power-up state, clear conditions | Sticky OFF until explicit re-arm | UNKNOWN |
| TX-06 | Independent pulse limiter → permission gate | Trigger semantics, timeout range/tolerance, retrigger behaviour, reset state, open/short timing faults | No unlimited pulse after timing fault | UNKNOWN |
| TX-07 | Permission gate → gate driver | Logic thresholds, default bias, propagation max, output state during brownout | Driver disabled by default | UNKNOWN |
| TX-08 | Gate driver → MOSFET | VGS on/off limits, source/sink peak, Miller immunity, UVLO, propagation, gate discharge | VGS reaches guaranteed OFF region after fault | UNKNOWN |
| TX-09 | MOSFET → coil/clamp | VDS stress, current, energy, SOA, avalanche, clamp voltage, parasitic L/C, thermal | Energy dissipated without exceeding SOA | UNKNOWN |
| RX-01 | Coil → RX protection | TX transient peak, ring-down, coupling, clamp waveform, input current | AFE inputs remain within absolute maximum | UNKNOWN |
| RX-02 | RX protection → AFE | Clamp leakage/capacitance, blanking, overload recovery, settling | AFE recovers before valid sample window | UNKNOWN |
| RX-03 | AFE → ADC | Output range, ADC common-mode, source impedance, bandwidth, noise, anti-alias | Saturated/invalid samples flagged | UNKNOWN |
| RX-04 | HRTIM trigger → ADC/DMA | Trigger route, latency, jitter, sample window, buffer ownership | Invalid timing/buffer state rejected | UNKNOWN |
| MCU-01 | STM32 ↔ ESP32-S3 | UART/SPI voltage, framing, isolation/ground, reset sequencing, watchdog | Link loss cannot arm or sustain TX | UNKNOWN |
| APP-01 | ESP32-S3 ↔ Android | Wi-Fi protocol, authentication, command whitelist, timeout, reconnect | Disconnect cannot enable TX | UNKNOWN |

## 3. Hard constraints that are already fixed

- TX safety decision is hardware-dominant and independent of Android, Wi-Fi, ESP32-S3 and firmware interrupt response.
- STM32G474 HRTIM is the pulse timing source, not the only over-current cutoff.
- ESP32-S3 has no direct gate-enable authority.
- Android commands may request configuration or an arm workflow, but cannot bypass physical interlocks or sticky hardware fault.
- Comparator output recovery cannot automatically clear the hardware fault latch.
- Gate driver must be default-off without MCU power, during reset, and during invalid power rails.
- An independent maximum-pulse limiter is required; its own failure modes must be analyzed.
- RX blanking is separate from TX protection and cannot suppress the over-current trip.
- No GPS/photo/location logging.
- No component is owned; physical inventory remains zero.

## 4. Required evidence by critical interface

### TX-02 to TX-08: complete protection timing budget

The timing budget must be expressed as guaranteed maxima or qualified measured maxima:

```
T_SHUNT_TO_VGS_OFF =
  T_SENSE_FRONT_END_MAX
+ T_COMPARATOR_MAX
+ T_LATCH_MAX
+ T_PERMISSION_GATE_MAX
+ T_DRIVER_OFF_MAX
+ T_MOSFET_GATE_DISCHARGE_MAX
+ T_BOARD_INTERCONNECT_MAX
```

If any term is unknown, the total is unknown and TX remains blocked. Measure both comparator/fault logic and physical VGS; a logic pin going low does not prove the MOSFET is off.

### TX-02 to TX-05: threshold error budget

```
I_TRIP_ERROR =
  shunt tolerance + shunt TCR/self-heating
+ front-end gain/offset/drift
+ comparator offset/bias/hysteresis
+ reference tolerance/drift
+ resistor ratio tolerance/tracking
+ noise/ground bounce/transient coupling
```

The final calculation must use signed worst-case corners and polarity, not an RSS typical estimate unless the reliability method explicitly justifies it.

### TX-06: independent pulse duration

- Define the allowed pulse-energy envelope from coil, bus voltage, current, switch SOA and clamp energy first.
- Derive maximum pulse duration from worst-case current rise and energy, not from a convenient timer value.
- Analyze timing element open, short, disconnected, rail loss, stuck trigger, repeated trigger and stuck output.
- If the limiter fails, the independent over-current trip must still cut the pulse; if the over-current sensor fails, the maximum-pulse limiter must still bound it.

### RX-01 to RX-04: receive recovery

- Determine actual coil ring-down and clamp waveform at the receive input.
- Establish AFE absolute maximum and input clamp current.
- Measure overload recovery and settling after TX.
- Only accept ADC samples after the AFE has returned to its specified linear range and the sampling aperture is valid.

## 5. Candidate-screening policy

The following are not selected parts:
- INA310A-Q1: current-sense/comparator candidate only; no guaranteed maximum comparator delay has been established for the required conditions.
- INA300: not suitable for the fast primary trip path because its minimum selectable response window is too slow for the current pulse-protection objective.
- TLV3201: its ±4mV maximum offset condition is VCM=VCC/2. INA296A2 output-reference shifting can theoretically center the trip crossing at VCC/2 (candidate example: 0.660V REF1/REF2), but TLV3201 hysteresis is 1.2mV typical only and has no maximum in the cited table.
- TLV3211/TLV3221 Rev C: at VS=5V and VCM=VS/2, table maximum offset is ±6mV (±1mV is typical), and maximum hysteresis is 4mV over −40..125°C. POR holds output LOW during startup, but tPD maximum50ns is specified only at100mV overdrive; this means the slow-ramp time to build overdrive must be budgeted separately.
- LTC6752: speed alone does not close offset-to-current error.
- INA293A1 plus discrete comparator: front-end delay, overload recovery and end-to-end worst-case delay remain open.
- LTC6993-1: pulse limiter research candidate only; timing network and failure behaviour remain open.

A candidate can advance only with datasheet table/page references for all relevant min/max parameters and a complete worst-case calculation.

## 6. Work order

1. Close PWR-01/PWR-02/PWR-03 as a coherent power tree. Do not choose input voltage before the TX energy/current architecture is bounded.
2. Close TX-02 through TX-08 as one safety chain, not independent part selections.
3. Close TX-09 clamp/SOA with a realistic coil and parasitic model.
4. Close RX-01 through RX-04 using the same coil and measured or conservatively bounded TX ring-down.
5. Close MCU-01/APP-01 protocol after hardware safety is independent of the communication path.
6. Only then populate native EasyEDA schematic symbols/values and run ERC.

## 7. Release gate

This register is not an electrical design. It intentionally has UNKNOWN values. It must not be used to fabricate a board, select a battery, set current or pulse duration, or enable TX.

**Release status: NOT FOR FABRICATION / NOT FOR ENERGIZING TX.**


## 8. Updated current-trip front-end candidate — INA296A2 + external comparator

A new preliminary screen is recorded in:
hardware/ISLAM2_INA296A2_TLV320X_CURRENT_TRIP_SCREEN_REV_B_2026-12-13.md

Leading front-end candidate for further analysis:
- INA296A2, gain20, reference-shifted output.
- TLV3201 and TLV3511 remain comparator alternatives; neither is selected.
- Illustrative 20mΩ shunt and 4.60A trip point are calculation inputs only, not approved values.

The reference-shifted INA296 output can place the ideal trip crossing at the comparator half-supply common-mode test point. This improves the ideal DC bias condition but does not solve dynamic response or reference networks.

### Evidence and unresolved interface terms

- INA296A2 maximum input offset ±15µV; offset drift max ±150nV/°C; gain error max ±0.01%; gain error drift max ±1ppm/°C; A-version input-referred CMRR minimum 150dB over the stated common-mode and temperature range.
- INA296A2 1.5µs output settling to 0.5% is in the TYP column for a 4V output step and 48V common-mode. It is not a guaranteed maximum at the low-side PI waveform.
- INA296A2 reference rejection for A2/A3/A4/A5 has a specified maximum ±1.5µV/V over 0.5V to4.5V references. Proposed 0.660V is inside this range, but external reference tolerance, drift, noise, tracking and power-up remain unresolved.
- TLV3201 maximum offset ±4mV applies at VCM=VCC/2 and temperature −40°C to125°C. The 1.2mV hysteresis entry is typical only, not a maximum.
- TLV3201 maximum propagation 55ns is listed for a 20mV overdrive step and 15pF load over operating temperature. It is not guaranteed delay for a slowly ramping input before that overdrive is reached.
- TLV3511 provides maximum offset ±6mV and maximum hysteresis 3.5mV over −40°C to125°C, and POR forces a known low output during power-up/down. Its listed 7ns maximum delay uses 50mV overdrive at 25°C only; the table does not give full-temperature maximum delay at that condition.

### Mandatory next calculations

1. Complete absolute and ratio tolerance of the 0.660V INA reference and 2.500V comparator reference, including tracking, startup and noise.
2. Include INA296A2 output reference-divider accuracy/rejection, output swing and zero/negative transient conditions.
3. Bound amplifier response and recovery at low common-mode and actual current-ramp waveform; typical settling must remain a typical reference.
4. Decide whether comparator hysteresis can be externally defined with guaranteed tolerance or select a device with a complete guaranteed threshold window.
5. Bound overdrive-dependent propagation for the real ramp, including filtering and output load.
6. Add latch, dominant-off permission logic, gate-driver and MOSFET discharge maximums.
7. Calculate shunt pulse energy, TCR, self-heating, ESR/ESL and Kelvin geometry; then update the threshold model.
8. Keep TX blocked if any required term remains unknown.

This candidate advances research but does not close TX-03, TX-04, TX-05, TX-06, TX-07 or TX-08.


### TLV3211 candidate timing/threshold gate — 2026-12-13

For the illustrative20mΩ × gain20 scaling:
- TLV3211 ±6mV offset → ±15mA equivalent.
- TLV3211 maximum4mV hysteresis window → 10mA full-window equivalent.
- Existing INA296A2 partial maximum terms≈2.542mA.
- Sum of these listed terms≈27.542mA before references and shunt errors.
- To reach the100mV overdrive at which TI specifies tPD max50ns across −40..125°C, the ideal model needs≈4.183µs after the nominal crossing. The simplified RL model then reaches≈4.852A; applying only the partial late-side static threshold terms gives≈4.879A.

This is not a bound because INA296A2 maximum dynamic delay on the real ramp, the references, shunt and remaining gate chain are unresolved. The value demonstrates that comparator tPD alone is not the safety chain delay.

TLV3211 POR low state can support fail-safe startup only when mapped to an active inhibit/latch state and verified for supply loss; it does not replace a sticky hardware fault latch, external pull bias or independent pulse limiter.


## 9. INA296A1–A5 gain/shunt trade study update

The official INA296x SBOSA04D Rev D Table 6.5 places the ±0.001% nonlinearity value in the **TYP** column. It is not a published maximum and is excluded from any guaranteed worst-case threshold sum in the updated model.

A normalized comparison sets REF1=REF2=0.500V, comparator midpoint=2.500V and nominal trip=4.60A. This fixes output sensitivity to0.434783V/A and yields analytical shunt candidates:

| Variant | Gain | Calculated Rshunt | 5A instantaneous shunt loss | Partial listed-max threshold error |
|---|---:|---:|---:|---:|
| INA296A1 | 10 | 43.478mΩ | 1.087W | 25.036mA |
| INA296A2 | 20 | 21.739mΩ | 0.543W | 25.416mA |
| INA296A3 | 50 | 8.696mΩ | 0.217W | 26.441mA |
| INA296A4 | 100 | 4.348mΩ | 0.109W | 29.605mA |
| INA296A5 | 200 | 2.174mΩ | 0.054W | 33.634mA |

The partial maximum error includes listed INA offset/drift and gain error/drift, the assumed 48V-to-low-CM DC CMRR conversion, TLV3211 max offset and maximum hysteresis window. It excludes reference source tolerance/noise/tracking, shunt tolerance/TCR/self-heating, dynamic recovery, and downstream shutdown delay.

A3 reduces calculated shunt dissipation by about60% versus A2, while raising the partial error by about1.025mA. The equal-output-sensitivity method means the comparator input slope is the same across these five alternatives; hence the time to reach100mV overdrive remains about3.849µs in the reference RL model. More amplifier gain does not remove comparator ramp-to-overdrive latency.

The INA296 reference-rejection maximum for A2–A5 is specified for REF1=REF2=0.5V to4.5V. The separate reference-divider accuracy rows are only tested with one REF pin at VS and the other at GND, so they do not bound an equal external0.5V reference network. Reference source accuracy, tracking, noise and startup are still open.

No variant or shunt is selected; all interfaces remain open pending complete worst-case timing/error, pulse rating, Kelvin/ESL, transient and bench validation.
