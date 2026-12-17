#!/usr/bin/env python3
"""First-order screen for a larger shunt used directly with STM32G474 COMP1/DAC3.

DAC3_CH1 is the internal 15MSPS DAC source routed to COMP1_INM. The conservative
voltage threshold-error budget is derived from DS12288 Rev 6 Table 77
(DAC TUE ±5 LSB) plus Table 79 (COMP offset magnitude up to 9mV). This is a
calculation screen, not a released schematic or hardware qualification.
"""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

L_NOM_H = 171.42e-6
R_COIL_NOM_OHM = 0.3817
V_BAT_MAX_V = 13.2
L_TOL = 0.10
R_COIL_TOL = 0.10
SHUNT_TOL = 0.01
# DS12288 Rev 6 Table 77: DAC 15MSPS TUE ±5 LSB, CL<=50pF, no RL.
# RM0440 Rev 9 Table 200: COMP1_INM can select DAC3_CH1.
# DS12288 Rev 6 Table 79: COMP offset spans -9mV..+3mV; use 9mV magnitude.
VREF_PLUS_ASSUMED_V = 3.300
DAC3_TUE_LSB = 5.0
DAC3_LSB_V = VREF_PLUS_ASSUMED_V / 4096.0
DAC3_TUE_ERROR_V = DAC3_TUE_LSB * DAC3_LSB_V
COMP1_OFFSET_ABS_ERROR_V = 9.0e-3
THRESHOLD_ERROR_V = DAC3_TUE_ERROR_V + COMP1_OFFSET_ABS_ERROR_V

# Pre-arm timing data from DS12288 Rev 6 Table 76/79. These are not added to
# the current overshoot delay: DAC/COMP are configured and settled before TX.
DAC3_WAKEUP_MAX_US = 3.5
DAC3_1LSB_SETTLING_MAX_NS = 87.0
DAC3_DECREASING_CODE_SPIKE_MAX_LSB = 4.0
COMP1_STARTUP_MAX_US = 5.0
CURRENT_LIMIT_A = 5.0
PULSE_WIDTH_US = 77.8
PULSE_RATE_HZ = 100.0
SHUNTS_OHM = (0.047, 0.068, 0.082, 0.100)
SETPOINTS_A = (4.3, 4.4, 4.5, 4.6)
DELAYS_US = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5)


def rl_current_after_delay(
    start_current_a: float,
    delay_us: float,
    voltage_v: float,
    inductance_h: float,
    total_resistance_ohm: float,
) -> float:
    """Current during a constant-voltage RL ramp after a comparator crossing."""
    if start_current_a < 0 or delay_us < 0 or voltage_v <= 0:
        raise ValueError("current, delay, and voltage must be non-negative/positive")
    if inductance_h <= 0 or total_resistance_ohm <= 0:
        raise ValueError("inductance and resistance must be positive")
    steady_state_a = voltage_v / total_resistance_ohm
    return steady_state_a - (
        steady_state_a - start_current_a
    ) * math.exp(-total_resistance_ohm * delay_us * 1e-6 / inductance_h)


def current_threshold_bounds(
    nominal_shunt_ohm: float,
    nominal_setpoint_a: float,
) -> tuple[float, float, float]:
    """Return nominal DAC voltage, lower trip current, and upper trip current.

    The error term is a conservative symmetric sum of the current project
    threshold budget: DAC TUE (±5 LSB at 3.3V) plus COMP offset magnitude.
    Shunt tolerance is applied separately to the actual resistor value.
    """
    if nominal_shunt_ohm <= 0 or nominal_setpoint_a <= 0:
        raise ValueError("shunt and nominal current setpoint must be positive")
    threshold_v = nominal_setpoint_a * nominal_shunt_ohm
    shunt_min = nominal_shunt_ohm * (1.0 - SHUNT_TOL)
    shunt_max = nominal_shunt_ohm * (1.0 + SHUNT_TOL)
    low_a = max(0.0, (threshold_v - THRESHOLD_ERROR_V) / shunt_max)
    high_a = (threshold_v + THRESHOLD_ERROR_V) / shunt_min
    return threshold_v, low_a, high_a


def maximum_delay_before_limit_us(
    trip_current_a: float,
    limit_current_a: float,
    voltage_v: float,
    inductance_h: float,
    total_resistance_ohm: float,
) -> float:
    """Maximum comparator-crossing-to-gate-off delay budget before the RL model reaches limit."""
    if trip_current_a >= limit_current_a:
        return 0.0
    steady_state_a = voltage_v / total_resistance_ohm
    if steady_state_a <= limit_current_a:
        return math.inf
    return (
        -inductance_h
        / total_resistance_ohm
        * math.log((steady_state_a - limit_current_a) / (steady_state_a - trip_current_a))
        * 1e6
    )


def build_rows() -> list[dict[str, float | str]]:
    rows: list[dict[str, float | str]] = []
    l_min = L_NOM_H * (1.0 - L_TOL)
    r_coil_min = R_COIL_NOM_OHM * (1.0 - R_COIL_TOL)
    for shunt in SHUNTS_OHM:
        shunt_min = shunt * (1.0 - SHUNT_TOL)
        shunt_max = shunt * (1.0 + SHUNT_TOL)
        total_r_min = r_coil_min + shunt_min
        for setpoint in SETPOINTS_A:
            threshold_v, trip_low, trip_high = current_threshold_bounds(shunt, setpoint)
            delay_limit = maximum_delay_before_limit_us(
                trip_high, CURRENT_LIMIT_A, V_BAT_MAX_V, l_min, total_r_min
            )
            row: dict[str, float | str] = {
                "shunt_nominal_mohm": shunt * 1e3,
                "nominal_trip_setpoint_a": setpoint,
                "nominal_dac_threshold_mv": threshold_v * 1e3,
                "assumed_total_threshold_error_mv": THRESHOLD_ERROR_V * 1e3,
                "dac3_tue_lsb": DAC3_TUE_LSB,
                "dac3_tue_error_mv": DAC3_TUE_ERROR_V * 1e3,
                "comp1_offset_abs_bound_mv": COMP1_OFFSET_ABS_ERROR_V * 1e3,
                "dac3_wakeup_max_us_before_tx_arm": DAC3_WAKEUP_MAX_US,
                "dac3_settle_to_1lsb_max_ns_vdda_gt_2v7": DAC3_1LSB_SETTLING_MAX_NS,
                "dac3_code_decrease_spike_max_lsb": DAC3_DECREASING_CODE_SPIKE_MAX_LSB,
                "comp1_startup_max_us_before_tx_arm": COMP1_STARTUP_MAX_US,
                "dac_threshold_change_during_tx_allowed": "NO",
                "shunt_tolerance_percent": SHUNT_TOL * 100.0,
                "trip_low_a": trip_low,
                "trip_high_a": trip_high,
                "supply_max_v": V_BAT_MAX_V,
                "coil_inductance_min_uh": l_min * 1e6,
                "coil_resistance_min_ohm": r_coil_min,
                "shunt_resistance_min_ohm": shunt_min,
                "shunt_resistance_max_ohm": shunt_max,
                "total_resistance_min_ohm": total_r_min,
                "maximum_trip_to_gate_off_delay_us_before_5a": delay_limit,
                "shunt_drop_at_5a_max_v": CURRENT_LIMIT_A * shunt_max,
                "shunt_peak_power_at_5a_max_w": CURRENT_LIMIT_A**2 * shunt_max,
                "shunt_energy_per_77p8us_pulse_uj": (
                    CURRENT_LIMIT_A**2 * shunt_max * PULSE_WIDTH_US * 1e-6 * 1e6
                ),
                "shunt_average_power_at_100hz_mw": (
                    CURRENT_LIMIT_A**2 * shunt_max * PULSE_WIDTH_US * 1e-6 * PULSE_RATE_HZ * 1e3
                ),
                "post_gate_off_current_decay_and_flyback_modelled": "NO",
                "model_status": "first-order RL ramp to gate-off; assumed tolerances; not hardware qualification",
            }
            for delay in DELAYS_US:
                current = rl_current_after_delay(
                    trip_high, delay, V_BAT_MAX_V, l_min, total_r_min
                )
                row[f"current_after_{delay:g}us_a"] = current
                row[f"below_5a_after_{delay:g}us"] = "YES" if current <= CURRENT_LIMIT_A else "NO"
            rows.append(row)
    return rows


def validate_rows(rows: list[dict[str, float | str]]) -> None:
    expected = len(SHUNTS_OHM) * len(SETPOINTS_A)
    if len(rows) != expected:
        raise AssertionError(f"expected {expected} comparison rows, got {len(rows)}")
    for row in rows:
        numeric = [value for value in row.values() if isinstance(value, (float, int))]
        if not all(math.isfinite(float(value)) and float(value) >= 0 for value in numeric):
            raise AssertionError(f"non-finite or negative screening result: {row}")
        if float(row["trip_low_a"]) >= float(row["trip_high_a"]):
            raise AssertionError(f"invalid trip bounds: {row}")


def write_csv(path: Path, rows: list[dict[str, float | str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("/tmp/islam2-comp1-high-shunt.csv"))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    rows = build_rows()
    validate_rows(rows)
    write_csv(args.out, rows)
    if args.self_test:
        # A larger shunt reduces the current-equivalent error for the same
        # voltage-domain DAC+COMP budget.
        low_r = current_threshold_bounds(0.047, 4.5)[2]
        high_r = current_threshold_bounds(0.100, 4.5)[2]
        assert high_r < low_r
        # More nominal current leaves less shutdown-delay headroom.
        assert current_threshold_bounds(0.068, 4.6)[2] > current_threshold_bounds(0.068, 4.3)[2]
        print("SELF-TEST PASS: threshold direction and shunt scaling")
    print(f"Generated {len(rows)} COMP1/DAC3 high-shunt screening rows: {args.out}")
    print("NOTE: CI success validates the calculation harness, not the circuit or any part selection.")
    for row in rows:
        if float(row["nominal_trip_setpoint_a"]) == 4.5:
            print(
                f"{row['shunt_nominal_mohm']:.0f}mΩ / 4.5A: "
                f"trip-high={row['trip_high_a']:.3f}A, "
                f"max trip-to-gate-off budget before 5A={row['maximum_trip_to_gate_off_delay_us_before_5a']:.3f}µs, "
                f"shunt drop@5A={row['shunt_drop_at_5a_max_v']:.3f}V, "
                f"pulse power={row['shunt_peak_power_at_5a_max_w']:.3f}W"
            )


if __name__ == "__main__":
    main()
