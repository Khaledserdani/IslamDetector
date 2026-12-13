#!/usr/bin/env python3
"""Conditional timing-budget sweep for the ISLAM 2 Mono-PI RX recovery path.

This is a sensitivity model, not a hardware model or a fixed acquisition-delay
recommendation. All equivalent flyback and analog recovery terms are exposed
as assumptions in the output CSV.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import math
from pathlib import Path

# Current Mono-PI winding estimate retained from the project calculations.
COIL_L_H = 171.42e-6
COIL_R_OHM = 0.3817
INITIAL_CURRENT_A = 5.0

# These values are equivalent decay resistances swept by the TX clamp study.
# They are NOT selected components or a finalized physical clamp topology.
EQUIVALENT_DECAY_RESISTANCES_OHM = (22.0, 47.0, 100.0)

# Residual coil current fractions are proxies for the end of flyback.
# No measured AFE overload threshold has been established yet.
RESIDUAL_CURRENT_FRACTIONS = (1e-2, 1e-3, 1e-4)

# Conditional analog timing sweeps (microseconds), not guaranteed device limits.
# OPA365 datasheet reports <0.1 us TYP overload recovery under its stated
# 5-V condition; 0.1 us is only a reference point, not a worst-case guarantee.
AMP_OVERLOAD_RECOVERY_US = (0.1, 0.5, 1.0, 5.0, 10.0)
RX_PATH_SETTLING_US = (0.1, 0.5, 1.0, 2.0)
HIGH_GAIN_SETTLING_US = (0.1, 0.5, 1.0, 2.0)

# Conservative candidate ADC timing scenario for STM32G474: all active ADCs
# single-ended, VDDA >= 2.7 V, ADC clock 52 MHz, 12.5-cycle sample time,
# 12-bit SAR conversion 12.5 cycles. Device-specific analog input settling
# and source impedance must still be verified from the final AFE topology.
ADC_CLOCK_HZ = 52e6
ADC_SAMPLE_CYCLES = 12.5
ADC_SAR_CYCLES_12BIT = 12.5
RX_ANALYSIS_WINDOWS = 4
TOTAL_WINDOWS_WITH_USER_CONFIRMATION = 5


def adc_timing_us(adc_clock_hz: float = ADC_CLOCK_HZ) -> tuple[float, float, float]:
    if adc_clock_hz <= 0:
        raise ValueError("ADC clock must be positive")
    sample_us = ADC_SAMPLE_CYCLES / adc_clock_hz * 1e6
    sar_us = ADC_SAR_CYCLES_12BIT / adc_clock_hz * 1e6
    return sample_us, sar_us, sample_us + sar_us


def flyback_decay_time_us(
    inductance_h: float,
    coil_resistance_ohm: float,
    equivalent_decay_resistance_ohm: float,
    initial_current_a: float,
    residual_fraction: float,
) -> float:
    """Time for ideal first-order current decay to a fraction of initial current.

    Assumes a constant equivalent resistive decay path. Real TVS/clamp behavior
    is nonlinear and must replace this surrogate before component selection.
    """
    if inductance_h <= 0 or coil_resistance_ohm < 0:
        raise ValueError("inductance must be >0 and coil resistance >=0")
    if equivalent_decay_resistance_ohm <= 0 or initial_current_a <= 0:
        raise ValueError("decay resistance and initial current must be >0")
    if not 0 < residual_fraction < 1:
        raise ValueError("residual fraction must be between 0 and 1")
    tau_s = inductance_h / (coil_resistance_ohm + equivalent_decay_resistance_ohm)
    return tau_s * math.log(1.0 / residual_fraction) * 1e6


def build_rows() -> list[dict[str, float | int | str]]:
    sample_us, sar_us, pair_us = adc_timing_us()
    rows: list[dict[str, float | int | str]] = []
    combinations = itertools.product(
        EQUIVALENT_DECAY_RESISTANCES_OHM,
        RESIDUAL_CURRENT_FRACTIONS,
        AMP_OVERLOAD_RECOVERY_US,
        RX_PATH_SETTLING_US,
        HIGH_GAIN_SETTLING_US,
    )
    for decay_r, residual_fraction, amp_us, path_us, gain_us in combinations:
        flyback_us = flyback_decay_time_us(
            COIL_L_H, COIL_R_OHM, decay_r, INITIAL_CURRENT_A, residual_fraction
        )
        analog_ready_us = flyback_us + amp_us + path_us + gain_us
        first_pair_complete_us = analog_ready_us + pair_us
        rows.append({
            "equivalent_decay_resistance_ohm": decay_r,
            "residual_current_fraction": residual_fraction,
            "residual_current_ma": INITIAL_CURRENT_A * residual_fraction * 1000.0,
            "flyback_decay_us": flyback_us,
            "amp_overload_recovery_assumption_us": amp_us,
            "rx_path_settling_assumption_us": path_us,
            "high_gain_settling_assumption_us": gain_us,
            "adc_clock_mhz": ADC_CLOCK_HZ / 1e6,
            "adc_sample_cycles": ADC_SAMPLE_CYCLES,
            "adc_sar_cycles_12bit": ADC_SAR_CYCLES_12BIT,
            "adc_sample_phase_us": sample_us,
            "adc_sar_phase_us": sar_us,
            "adc_pair_period_us": pair_us,
            "first_valid_pair_complete_us": first_pair_complete_us,
            "four_analysis_windows_complete_us": analog_ready_us + RX_ANALYSIS_WINDOWS * pair_us,
            "five_windows_including_user_confirmation_complete_us":
                analog_ready_us + TOTAL_WINDOWS_WITH_USER_CONFIRMATION * pair_us,
            "model_status": "conditional sensitivity case; not an approved delay",
        })
    return rows


def write_csv(path: Path, rows: list[dict[str, float | int | str]]) -> None:
    if not rows:
        raise ValueError("no model rows generated")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def validate_rows(rows: list[dict[str, float | int | str]]) -> None:
    expected = (
        len(EQUIVALENT_DECAY_RESISTANCES_OHM)
        * len(RESIDUAL_CURRENT_FRACTIONS)
        * len(AMP_OVERLOAD_RECOVERY_US)
        * len(RX_PATH_SETTLING_US)
        * len(HIGH_GAIN_SETTLING_US)
    )
    if len(rows) != expected:
        raise AssertionError(f"expected {expected} cases, got {len(rows)}")
    pair_periods = {round(float(row["adc_pair_period_us"]), 12) for row in rows}
    if pair_periods != {round(adc_timing_us()[2], 12)}:
        raise AssertionError(f"unexpected ADC pair periods: {pair_periods}")
    for row in rows:
        flyback = float(row["flyback_decay_us"])
        pair = float(row["adc_pair_period_us"])
        first = float(row["first_valid_pair_complete_us"])
        four = float(row["four_analysis_windows_complete_us"])
        five = float(row["five_windows_including_user_confirmation_complete_us"])
        if not all(math.isfinite(x) and x > 0 for x in (flyback, pair, first, four, five)):
            raise AssertionError(f"non-positive or non-finite timing: {row}")
        if not (first < four < five):
            raise AssertionError(f"window completion order invalid: {row}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True, help="output CSV path")
    args = parser.parse_args()
    rows = build_rows()
    validate_rows(rows)
    write_csv(args.out, rows)
    first = [float(row["first_valid_pair_complete_us"]) for row in rows]
    four = [float(row["four_analysis_windows_complete_us"]) for row in rows]
    five = [float(row["five_windows_including_user_confirmation_complete_us"]) for row in rows]
    print(f"PASS: {len(rows)} conditional RX timing cases generated")
    print(f"First valid ADC1/ADC2 pair complete: {min(first):.3f}–{max(first):.3f} us")
    print(f"Four analysis windows complete: {min(four):.3f}–{max(four):.3f} us")
    print(f"Five windows incl. confirmation: {min(five):.3f}–{max(five):.3f} us")
    print(f"ADC1/ADC2 pair timing at 52 MHz, 12.5+12.5 cycles: {adc_timing_us()[2]:.6f} us")
    print("NOTE: conditional first-order decay and analog timing assumptions only; no fixed delay is approved.")


if __name__ == "__main__":
    main()
