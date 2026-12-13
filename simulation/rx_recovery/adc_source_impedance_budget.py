#!/usr/bin/env python3
"""STM32G474 fast-channel ADC source-impedance budget.

The limits below are copied from DS12288 Rev 6, Table 67, 12-bit fast-channel
column. Table values are specified at an ADC clock of 60 MHz. The current RX
timing scenario uses 52 MHz, so comparing against the 60-MHz limits is a
conservative first screening, not a guarantee for the complete analog circuit.

R_AIN budgeting treats the total external Thevenin resistance seen by the ADC
as the source-impedance quantity to check. It subtracts only the analog-switch
RON maximum; amplifier closed-loop output impedance, any series resistor,
layout resistance and other source terms must fit in the remaining budget.
"""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

ADC_CLOCK_HZ = 52e6
ADC_RESOLUTION_BITS = 12

# DS12288 Rev 6, Table 67: 12-bit, fast channels, sampling cycles referenced
# to 60MHz. PA0/ADC1_IN1 and PA1/ADC2_IN2 are IN1/IN2 fast channels.
FAST_CHANNEL_RAIN_MAX_OHM_AT_60MHZ = {
    2.5: 100.0,
    6.5: 330.0,
    12.5: 680.0,
    24.5: 1500.0,
    47.5: 2200.0,
    92.5: 4700.0,
    247.5: 12000.0,
    640.5: 39000.0,
}

# Max RON at 3V/3.3V-class operation from respective vendor data-sheet tables.
# TS5A3166-Q1 max 1.5ohm under the cited operating conditions.
# TMUX1101 max 9.8ohm across -40 to +125C at VDD=3.3V.
SWITCH_RON_MAX_OHM = {
    "TS5A3166-Q1": 1.5,
    "TMUX1101": 9.8,
}
EXTERNAL_SERIES_RESISTOR_OHM = (0.0, 47.0, 100.0, 220.0, 330.0, 470.0, 680.0)


def sample_time_us(cycles: float, adc_clock_hz: float = ADC_CLOCK_HZ) -> float:
    if cycles not in FAST_CHANNEL_RAIN_MAX_OHM_AT_60MHZ:
        raise ValueError(f"unsupported sample-cycle value: {cycles}")
    if adc_clock_hz <= 0:
        raise ValueError("ADC clock must be positive")
    return cycles / adc_clock_hz * 1e6


def build_rows() -> list[dict[str, float | str]]:
    rows: list[dict[str, float | str]] = []
    for cycles, switch_name, series_r in (
        (cycles, switch_name, series_r)
        for cycles in FAST_CHANNEL_RAIN_MAX_OHM_AT_60MHZ
        for switch_name in SWITCH_RON_MAX_OHM
        for series_r in EXTERNAL_SERIES_RESISTOR_OHM
    ):
        rain_max = FAST_CHANNEL_RAIN_MAX_OHM_AT_60MHZ[cycles]
        switch_ron = SWITCH_RON_MAX_OHM[switch_name]
        remaining = rain_max - switch_ron - series_r
        rows.append({
            "adc_clock_mhz": ADC_CLOCK_HZ / 1e6,
            "datasheet_rain_reference_clock_mhz": 60.0,
            "resolution_bits": ADC_RESOLUTION_BITS,
            "sampling_cycles": cycles,
            "actual_sampling_time_at_52mhz_us": sample_time_us(cycles),
            "datasheet_fast_channel_rain_max_ohm_at_60mhz": rain_max,
            "switch_candidate": switch_name,
            "switch_ron_max_ohm": switch_ron,
            "external_series_resistor_ohm": series_r,
            "remaining_budget_for_amplifier_and_layout_ohm": remaining,
            "screen_pass": "YES" if remaining >= 0 else "NO",
            "model_status": "screening against DS12288 Table 67; not full analog settling proof",
        })
    return rows


def validate_rows(rows: list[dict[str, float | str]]) -> None:
    expected = len(FAST_CHANNEL_RAIN_MAX_OHM_AT_60MHZ) * len(SWITCH_RON_MAX_OHM) * len(EXTERNAL_SERIES_RESISTOR_OHM)
    if len(rows) != expected:
        raise AssertionError(f"expected {expected} cases, got {len(rows)}")
    for row in rows:
        sample = float(row["actual_sampling_time_at_52mhz_us"])
        limit = float(row["datasheet_fast_channel_rain_max_ohm_at_60mhz"])
        remaining = float(row["remaining_budget_for_amplifier_and_layout_ohm"])
        if not math.isfinite(sample) or sample <= 0 or limit <= 0:
            raise AssertionError(f"invalid ADC timing or source limit: {row}")
        expected_pass = "YES" if remaining >= 0 else "NO"
        if row["screen_pass"] != expected_pass:
            raise AssertionError(f"incorrect screening result: {row}")


def write_csv(path: Path, rows: list[dict[str, float | str]]) -> None:
    if not rows:
        raise ValueError("no rows to write")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = build_rows()
    validate_rows(rows)
    write_csv(args.out, rows)
    base = FAST_CHANNEL_RAIN_MAX_OHM_AT_60MHZ[12.5]
    print(f"PASS: {len(rows)} ADC source-impedance budget cases")
    print(f"12.5 cycles at 52MHz: {sample_time_us(12.5):.6f}us")
    print(f"12-bit fast-channel RAIN max at 12.5 cycles, 60MHz datasheet reference: {base:.1f}ohm")
    for name, ron in SWITCH_RON_MAX_OHM.items():
        print(f"{name}: max RON={ron:.1f}ohm; remaining source budget before amplifier/PCB={base-ron:.1f}ohm")
    print("NOTE: the remaining budget must include amplifier output impedance, series resistors and layout; ADC settling still requires circuit-level validation.")


if __name__ == "__main__":
    main()
