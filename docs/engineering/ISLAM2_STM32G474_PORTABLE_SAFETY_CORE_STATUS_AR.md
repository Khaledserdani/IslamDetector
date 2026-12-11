# ISLAM 2 — STM32G474 portable safety-state core

**Status: software-only state-machine scaffold; not production firmware or a hardware safety implementation.**

## Role separation

- STM32G474RE is the selected candidate for deterministic PI timing, ADC/DMA, comparator and HRTIM fault handling.
- ESP32-S3 remains the Wi-Fi / HTTP bridge to Android.
- Android remains the user interface and local record store.

## Included software behavior

The portable C module models LOCKED → SELF_TEST → READY → TX_ARMED → TX_ACTIVE → FLYBACK → RX_RECOVERY → SAMPLING. It rechecks head, coil, supply, temperature, AFE and interlock status before recovery and before accepting a completed sample. A watchdog reset while TX_ACTIVE is recorded as FAULT_FLYBACK and must pass the flyback-complete transition before reaching FAULT_LATCHED.

Host tests compile with strict C99 warnings and exercise the normal sequence, invalid profiles, over-current handling, changing input conditions, watchdog behavior and manual reset gates.

## Critical limits — not TX-ready

This module does not configure or drive GPIO, HRTIM, COMP1/DAC3, ADC/DMA, timer triggers, gate driver, MOSFET, current sensor, coil clamp, flyback path, power rails, head-ID, NTC, battery/rail monitors or physical interlocks. The input flags are software values, not sensor drivers; they must never be hard-coded true in production. The profile approval flag does not replace a hardware current-trip comparator or independently bounded HRTIM pulse output.

**TX must remain physically disabled** until the complete schematic, current-limit error budget, flyback/clamp transient and SOA/thermal checks are closed, and the hardware path is verified with fault injection on a real board. Host tests prove only this C state machine. No physical components are assumed to be owned or present.

## Host test

Run from repository root with strict C99 flags: `gcc -std=c99 -Wall -Wextra -Werror -pedantic firmware/stm32g474/Core/Src/pi_safety_core.c firmware/stm32g474/tests/host/test_pi_safety_core.c -Ifirmware/stm32g474/Core/Inc -o /tmp/pi_safety_core_test && /tmp/pi_safety_core_test`.
