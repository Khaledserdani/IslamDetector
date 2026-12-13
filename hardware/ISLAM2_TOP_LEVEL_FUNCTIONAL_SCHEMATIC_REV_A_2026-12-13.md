# ISLAM 2 — Top-Level Functional Schematic Rev A

Date: 2026-12-13  
Branch: `hardware/islam-nextgen-final-platform`  
Status: Functional architecture baseline only. **Not an electrical schematic, not a netlist, not a PCB release, and not authorization to energize TX.**

## 1. Purpose and scope

This file establishes the functional block boundaries and interface contracts before component selection. It deliberately contains no resistor/capacitor values, no trip-current setpoint, no pulse-width setpoint, no MOSFET/driver selection, no connector pin numbers, and no PCB footprints. Those require worst-case calculations and datasheet verification.

The design remains:
- PI metal detector;
- 35 × 35 cm Mono Spiral coil as the active coil geometry candidate, 13 turns, estimated L ≈ 171 µH and R ≈ 0.382 Ω (analytical estimates only; not measured);
- STM32G474 as pulse-timing / acquisition controller;
- ESP32-S3 as Wi-Fi bridge only;
- Android phone as UI, storage, visualization and learning interface;
- no OLED/LCD, no standalone speaker, no GPS/photo/location logging;
- physical inventory is zero.

## 2. Top-level functional diagram

```mermaid
flowchart TB
  BAT[External DC input] --> PWR[Input protection and power tree]
  PWR --> PG[Power-good and brownout supervisor]
  PWR --> AFE[RX analog supply]
  PWR --> MCU[STM32G474 timing and acquisition]
  PWR --> WIFI[ESP32-S3 Wi-Fi bridge]
  PWR --> TXP[TX power stage supply]

  MCU -->|HRTIM pulse request| PERM[Hardware TX permission gate]
  SENSE[Kelvin shunt] --> CSA[Current-sense front end]
  CSA --> CMP[External fast comparator]
  CMP --> LATCH[Dominant-off fault latch]
  LATCH -->|OVERCURRENT_FAULT| PERM
  ONESHOT[Independent maximum-pulse limiter] -->|PULSE_WINDOW| PERM
  PG -->|POWER_GOOD| PERM
  ARM[Explicit arm and interlock] -->|ARMED| PERM
  PERM -->|GATE_ENABLE AND PWM| DRIVER[Gate driver]
  DRIVER --> MOSFET[TX switch]
  MOSFET --> COIL[PI search coil]
  COIL --> CLAMP[Turn-off energy clamp]
  CLAMP --> TXP

  COIL --> RXPROT[RX blanking / input protection]
  RXPROT --> AFE
  AFE --> ADC[STM32 ADC / DMA]
  ADC --> MCU
  CMP -->|fault telemetry only| MCU
  MCU <-->|UART or SPI contract TBD| WIFI
  WIFI <-->|Wi-Fi| PHONE[Android application]
```

The diagram is functional: it does not imply that the comparator, latch, pulse limiter, driver, clamp or power tree have been selected or implemented.

## 3. TX dominant-off contract

The hardware gate permission is logically defined as:

```
GATE_ENABLE = POWER_GOOD
           AND ARMED
           AND PULSE_WINDOW
           AND NOT_OVERCURRENT_FAULT

MOSFET_GATE_COMMAND = GATE_ENABLE AND HRTIM_PWM
```

Required properties:
1. Any over-current event forces the gate command inactive without waiting for MCU firmware, interrupt service, Wi-Fi, or Android.
2. The fault remains latched after the comparator output returns to normal. Clear requires an explicit re-arm sequence and healthy self-checks.
3. Loss of control power, reset, disconnected fault wire, invalid sensor supply, or failed self-test must not create an enabled gate state.
4. The gate driver's hardware default with MCU absent or unpowered must be OFF.
5. An independent maximum-pulse limiter must terminate a pulse if PWM remains asserted or firmware stalls.
6. Failure of the pulse limiter itself (open/short timing element, loss of bias, stuck output) must be analyzed. A one-shot block symbol alone is not proof of independent protection.
7. The physical turn-off endpoint is MOSFET VGS below its guaranteed-off region, not merely a logic-low signal at the comparator or MCU.
8. The fault path must be tested with injected faults and measured from current threshold crossing to actual VGS turn-off.

No values or part numbers are assigned until the energy, current, SOA, thermal, and worst-case delay budgets are complete.

## 4. Functional blocks and interface contracts

| Block | Inputs | Outputs | Contract / unresolved design work |
|---|---|---|---|
| DC input and power tree | External DC, reverse polarity/transients | TX rail, logic rails, analog rails, POWER_GOOD | Define input range, protection, inrush, rail sequencing, grounding, UVLO and thermal limits |
| Power-good supervisor | Critical rails, reset | POWER_GOOD, reset state | Default OFF during ramp, brownout, missing rail and reset; threshold tolerances and delay need bounds |
| TX pulse controller (STM32G474) | Clock, reset, ADC, arm request, fault telemetry | HRTIM_PWM, acquisition timing, status | HRTIM produces timing only; errata-aware configuration; PWM must default inactive |
| Current-sense front end | Kelvin shunt differential signal, analog supply | Scaled current signal | Establish common-mode/transient range, bandwidth, offset, recovery, input filtering and saturation behaviour |
| External comparator | Current signal, threshold reference | Fast fault request | Need guaranteed max propagation delay at actual overdrive/common-mode/temp/load, offset and fail-safe output |
| Fault latch | Comparator output, explicit clear, power-good | OVERCURRENT_FAULT | Dominant OFF, sticky across comparator recovery, no automatic restart, defined power-up state |
| Maximum-pulse limiter | HRTIM pulse request / trigger, independent timing reference | PULSE_WINDOW | Must be independent of MCU firmware; define timeout tolerance and open/short/stuck failure response |
| Hardware permission gate | POWER_GOOD, ARMED, PULSE_WINDOW, fault latch, HRTIM_PWM | Gate enable | All inhibits dominate; no single MCU pin can override a latched fault |
| Gate driver | Gate enable, PWM, driver supply | MOSFET gate current | Default disabled, UVLO, Miller immunity, defined pull-down/discharge, propagation limits |
| TX switch and clamp | Gate drive, TX supply, coil current | Coil pulse, controlled turn-off | MOSFET SOA, VDS clamp, avalanche/TVS/snubber energy, thermal and parasitic limits must close |
| Coil | TX pulse, ground/soil coupling | Magnetic field and receive decay | 35 × 35 cm 13-turn candidate; measure L/R/Q and temperature before final tuning |
| RX protection / blanking | Coil transient, TX timing | Protected receive signal | Protect AFE during TX; controlled recovery; blanking must not hide fault or compromise receive window |
| RX analog front end | Coil receive signal, analog rail, timing | ADC-compatible signal | Define input noise, dynamic range, gain, bandwidth, overload recovery, offset and anti-aliasing |
| ADC / DMA | AFE output, timer trigger | Sample buffers | Deterministic trigger and sampling windows; calibration and saturation detection |
| ESP32-S3 bridge | MCU telemetry/control protocol | Wi-Fi packets | No direct TX gate authority; malformed/disconnected network must not affect safety |
| Android app | Wi-Fi data | UI, logs, user confirmations, learning records | Phone is non-safety UI; no GPS/photo/location collection; loss of phone cannot enable TX |

## 5. Interface signal dictionary

| Signal | Source → destination | Required semantic | Electrical implementation |
|---|---|---|---|
| HRTIM_PWM | STM32 → permission gate | Pulse request only | Logic level and polarity TBD after driver/gate logic selection |
| POWER_GOOD | Supervisor → permission gate | High only when all required rails are valid | Fail-low / hardware default-off |
| ARMED | Explicit arm circuit → permission gate | High only after deliberate arm and self-check | Must not be driven solely by Wi-Fi or app |
| PULSE_WINDOW | Independent limiter → permission gate | Valid only for bounded pulse duration | Default inactive; fail-safe on timer/bias fault |
| OVERCURRENT_FAULT | Fault latch → permission gate | Active fault dominates OFF | Latched; exact active polarity TBD |
| FAULT_TELEMETRY | Fault comparator/latch → STM32 | Observation only | MCU cannot mask or clear primary hardware trip |
| RX_BLANK | STM32 → RX AFE | Defines TX recovery/receive blanking | Must not couple into TX safety chain |
| ADC_TRIGGER | STM32 timer → ADC | Deterministic receive sampling instant | Timer-triggered; DMA buffer validity checked |
| MCU_LINK | STM32 ↔ ESP32-S3 | Telemetry and user commands | UART/SPI TBD; command whitelist; no raw gate enable |
| WIFI_LINK | ESP32-S3 ↔ Android | UI, configuration, records | Disconnect is safe and cannot re-arm TX |

## 6. Grounding and physical partition requirements

- Keep the TX high-current loop physically compact: DC decoupling → switch → coil/clamp return.
- Route shunt Kelvin sense as a dedicated differential pair from the shunt terminals; do not share high-current copper as the measurement reference.
- Keep comparator/reference and RX AFE away from switch-node and gate-drive loops.
- Define power-ground, analog-ground and chassis/shield strategy before PCB placement; do not join grounds arbitrarily at multiple points.
- Clamp and MOSFET thermal paths must be designed from calculated energy and measured worst-case losses.
- RX input protection and recovery must be checked against the actual coil ring-down and clamp waveform.
- Keep ESP32 RF and its supply-return noise away from the RX input stage.

These are placement constraints, not completed PCB routing.

## 7. Decisions intentionally left open

The following are explicitly NOT selected:
- DC input voltage/range and battery/power source;
- current threshold and pulse duration;
- shunt resistance, package, TCR and power rating;
- current-sense amplifier or comparator;
- comparator reference, hysteresis and latch topology;
- independent one-shot/timer implementation;
- gate driver and MOSFET;
- clamp topology and voltage;
- RX amplifier, analog switch, ADC range and sampling schedule;
- connector pinout, board stack-up and dimensions.

No component is considered purchased or owned.

## 8. Verification gates

| Gate | Required evidence | Current state |
|---|---|---|
| G1 Functional partition | This block diagram and interface table reviewed | Documented; engineering review still required |
| G2 Electrical contracts | Voltage/current/common-mode/logic/timing ranges for every interface | Open |
| G3 Worst-case protection budget | Comparator + latch + permission + driver + MOSFET VGS-off maximum | Open; no guaranteed complete chain |
| G4 Pulse energy and clamp | Coil/supply/parasitic corners, MOSFET SOA, clamp energy and thermal | Open |
| G5 RX recovery | AFE survives TX and settles before first receive sample | Open |
| G6 Target firmware | STM32G474 target build, HRTIM/ADC/DMA, fault-injection tests | Open |
| G7 EDA schematic and ERC | Native EasyEDA project with ERC report | Not created yet |
| G8 PCB and DRC | Native PCB and DRC report | Not started |
| G9 Bench safety | Limited-energy fault injection and VGS/current measurements | Not possible yet; no hardware inventory |
| G10 Field validation | Confirmed target tests and learning logs | Not started |

## 9. Immediate next work

1. Close the electrical interface contracts, starting with DC rails, shunt/common-mode, comparator threshold and gate-driver default-off.
2. Compare comparator/front-end candidates only against guaranteed worst-case specifications at the actual common-mode and overdrive.
3. Build the first native EDA schematic from these blocks after the interface ranges are known. Do not place unverified footprints or invented values.
4. Create the STM32G474 target project with outputs disabled by reset/default configuration; validate errata-aware HRTIM settings.
5. Add fault-injection and timing tests before any PCB fabrication.
6. Keep TX hardware-disabled until all safety gates close.

## 10. References

- ST ES0430 Rev 10: https://www.st.com.cn/resource/en/errata_sheet/es0430-stm32g471xx473xx474xx483xx484xx-device-errata-stmicroelectronics.pdf
- ST RM0440 Rev 9: https://www.st.com/resource/en/reference_manual/dm00355726-stm32g4-series-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf
- TI INA310A-Q1: https://www.ti.com/lit/ds/symlink/ina310a-q1.pdf
- TI INA300: https://www.ti.com/lit/ds/symlink/ina300.pdf
- TI TLV3201: https://www.ti.com/lit/ds/symlink/tlv3201.pdf
- ADI LTC6752: https://www.analog.com/media/en/technical-documentation/data-sheets/6752fc.pdf

---
**Release status: NOT FOR FABRICATION / NOT FOR ENERGIZING TX.**
