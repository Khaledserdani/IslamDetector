#!/usr/bin/env python3
"""First-order ISLAM PI current-trip error-budget helpers.

These calculations are analytical bookkeeping only. They do not model analog
transient response, parasitics, current-ramp overshoot, comparator overdrive,
PCB Kelvin/ground errors, shunt pulse heating, or hardware shutdown latency.
"""
from __future__ import annotations

import math


def _positive_finite(name: str, value: float) -> float:
    value = float(value)
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError(f"{name} must be finite and positive")
    return value


def _nonnegative_finite(name: str, value: float) -> float:
    value = float(value)
    if not math.isfinite(value) or value < 0.0:
        raise ValueError(f"{name} must be finite and non-negative")
    return value


def shunt_voltage_mv(current_a: float, shunt_milliohm: float) -> float:
    """Return ideal shunt voltage in mV."""
    current_a = _positive_finite("current_a", current_a)
    shunt_milliohm = _positive_finite("shunt_milliohm", shunt_milliohm)
    return current_a * shunt_milliohm


def equivalent_current_error_a(offset_mv: float, shunt_milliohm: float) -> float:
    """Return |comparator offset| / shunt resistance in equivalent amperes."""
    offset_mv = abs(float(offset_mv))
    if not math.isfinite(offset_mv):
        raise ValueError("offset_mv must be finite")
    shunt_milliohm = _positive_finite("shunt_milliohm", shunt_milliohm)
    # mV / mΩ = A.
    return offset_mv / shunt_milliohm


def shunt_pulse_energy_uj(
    current_a: float, shunt_milliohm: float, pulse_us: float
) -> float:
    """Return ideal I²R shunt energy in microjoules for a rectangular pulse."""
    current_a = _positive_finite("current_a", current_a)
    shunt_milliohm = _positive_finite("shunt_milliohm", shunt_milliohm)
    pulse_us = _positive_finite("pulse_us", pulse_us)
    # I² * (mΩ) * (µs) / 1000 = µJ.
    return current_a * current_a * shunt_milliohm * pulse_us / 1000.0


def resistor_divider_ratio(r_top_ohm: float, r_bottom_ohm: float) -> float:
    """Return the unloaded divider ratio Vout/Vin."""
    r_top_ohm = _positive_finite("r_top_ohm", r_top_ohm)
    r_bottom_ohm = _positive_finite("r_bottom_ohm", r_bottom_ohm)
    return r_bottom_ohm / (r_top_ohm + r_bottom_ohm)


def divider_ratio_tolerance_pct(
    r_top_ohm: float, r_bottom_ohm: float, resistor_tolerance_pct: float
) -> float:
    """Return the worst-case absolute divider-ratio error in percent."""
    r_top_ohm = _positive_finite("r_top_ohm", r_top_ohm)
    r_bottom_ohm = _positive_finite("r_bottom_ohm", r_bottom_ohm)
    resistor_tolerance_pct = _nonnegative_finite(
        "resistor_tolerance_pct", resistor_tolerance_pct
    )
    if resistor_tolerance_pct >= 100.0:
        raise ValueError("resistor_tolerance_pct must be below 100")
    nominal = resistor_divider_ratio(r_top_ohm, r_bottom_ohm)
    tol = resistor_tolerance_pct / 100.0
    ratio_min = (r_bottom_ohm * (1.0 - tol)) / (
        r_top_ohm * (1.0 + tol) + r_bottom_ohm * (1.0 - tol)
    )
    ratio_max = (r_bottom_ohm * (1.0 + tol)) / (
        r_top_ohm * (1.0 - tol) + r_bottom_ohm * (1.0 + tol)
    )
    return max(
        abs(ratio_min / nominal - 1.0),
        abs(ratio_max / nominal - 1.0),
    ) * 100.0


def amplifier_output_voltage_v(
    current_a: float, shunt_milliohm: float, gain_v_per_v: float
) -> float:
    """Return ideal current-sense amplifier output voltage in volts."""
    current_a = _positive_finite("current_a", current_a)
    shunt_milliohm = _positive_finite("shunt_milliohm", shunt_milliohm)
    gain_v_per_v = _positive_finite("gain_v_per_v", gain_v_per_v)
    return current_a * shunt_milliohm * gain_v_per_v / 1000.0


def comp_input_range_current_a(
    comp_vdda_v: float,
    shunt_milliohm: float,
    gain_v_per_v: float,
    divider_ratio: float = 1.0,
) -> float:
    """Return current at which the divider-scaled amplifier output reaches COMP VDDA."""
    comp_vdda_v = _positive_finite("comp_vdda_v", comp_vdda_v)
    shunt_milliohm = _positive_finite("shunt_milliohm", shunt_milliohm)
    gain_v_per_v = _positive_finite("gain_v_per_v", gain_v_per_v)
    divider_ratio = _positive_finite("divider_ratio", divider_ratio)
    if divider_ratio > 1.0:
        raise ValueError("divider_ratio must not exceed 1.0")
    return comp_vdda_v * 1000.0 / (
        shunt_milliohm * gain_v_per_v * divider_ratio
    )


def ramp_overshoot_ma(current_ramp_a_per_us: float, shutdown_latency_us: float) -> float:
    """Return linear-ramp current overshoot in mA for a specified delay."""
    current_ramp_a_per_us = _positive_finite(
        "current_ramp_a_per_us", current_ramp_a_per_us
    )
    shutdown_latency_us = _nonnegative_finite(
        "shutdown_latency_us", shutdown_latency_us
    )
    return current_ramp_a_per_us * shutdown_latency_us * 1000.0


def amplified_shunt_trip_budget_ma(
    *,
    target_current_a: float = 5.0,
    shunt_milliohm: float = 20.0,
    amplifier_gain: float = 20.0,
    amplifier_offset_25c_uv: float = 150.0,
    amplifier_offset_drift_uv_per_c: float = 0.5,
    amplifier_temp_delta_c: float = 100.0,
    amplifier_gain_error_pct: float = 0.15,
    amplifier_gain_drift_ppm_per_c: float = 10.0,
    comparator_offset_mv: float = 9.0,
    dac_tue_lsb: float = 5.0,
    dac_reference_v: float = 3.3,
    shunt_tolerance_pct: float = 1.0,
    shunt_tcr_ppm_per_c: float = 50.0,
    shunt_temp_delta_c: float = 100.0,
    comp_input_divider_ratio: float = 1.0,
    divider_ratio_error_pct: float = 0.0,
) -> dict[str, float]:
    """Return a conditional additive sensitivity budget in equivalent mA.

    Reference case: INA293A1 (20 V/V) -> STM32G474 COMP1 -> HRTIM Fault4,
    with a low-side shunt. Datasheet-derived values are defaults for analysis,
    not component approval. DAC TUE is in output-domain LSB at VREF+.
    Shunt tolerance and TCR are explicit assumptions to replace with the
    selected resistor's guaranteed part data.

    The result is conditional on the datasheet test-point assumptions listed
    above. It is not a guaranteed worst-case value at arbitrary common-mode,
    supply, or sense voltage. Dynamic overshoot and shutdown latency must be
    added separately and verified on hardware.
    """
    target_current_a = _positive_finite("target_current_a", target_current_a)
    shunt_milliohm = _positive_finite("shunt_milliohm", shunt_milliohm)
    amplifier_gain = _positive_finite("amplifier_gain", amplifier_gain)
    amplifier_offset_25c_uv = _nonnegative_finite(
        "amplifier_offset_25c_uv", amplifier_offset_25c_uv
    )
    amplifier_offset_drift_uv_per_c = _nonnegative_finite(
        "amplifier_offset_drift_uv_per_c", amplifier_offset_drift_uv_per_c
    )
    amplifier_temp_delta_c = _nonnegative_finite(
        "amplifier_temp_delta_c", amplifier_temp_delta_c
    )
    amplifier_gain_error_pct = _nonnegative_finite(
        "amplifier_gain_error_pct", amplifier_gain_error_pct
    )
    amplifier_gain_drift_ppm_per_c = _nonnegative_finite(
        "amplifier_gain_drift_ppm_per_c", amplifier_gain_drift_ppm_per_c
    )
    comparator_offset_mv = _nonnegative_finite(
        "comparator_offset_mv", comparator_offset_mv
    )
    dac_tue_lsb = _nonnegative_finite("dac_tue_lsb", dac_tue_lsb)
    dac_reference_v = _positive_finite("dac_reference_v", dac_reference_v)
    shunt_tolerance_pct = _nonnegative_finite(
        "shunt_tolerance_pct", shunt_tolerance_pct
    )
    shunt_tcr_ppm_per_c = _nonnegative_finite(
        "shunt_tcr_ppm_per_c", shunt_tcr_ppm_per_c
    )
    shunt_temp_delta_c = _nonnegative_finite(
        "shunt_temp_delta_c", shunt_temp_delta_c
    )
    comp_input_divider_ratio = _positive_finite(
        "comp_input_divider_ratio", comp_input_divider_ratio
    )
    if comp_input_divider_ratio > 1.0:
        raise ValueError("comp_input_divider_ratio must not exceed 1.0")
    divider_ratio_error_pct = _nonnegative_finite(
        "divider_ratio_error_pct", divider_ratio_error_pct
    )

    target_ma = target_current_a * 1000.0
    # uV / mΩ = mA.
    amp_offset_ma = (
        amplifier_offset_25c_uv
        + amplifier_offset_drift_uv_per_c * amplifier_temp_delta_c
    ) / shunt_milliohm

    gain_drift_pct = (
        amplifier_gain_drift_ppm_per_c * amplifier_temp_delta_c / 10000.0
    )
    total_gain_error_pct = amplifier_gain_error_pct + gain_drift_pct
    amp_gain_ma = target_ma * total_gain_error_pct / 100.0

    # Comparator output offset is referred back through current-sense gain.
    comparator_ma = (
        comparator_offset_mv
        / (amplifier_gain * shunt_milliohm * comp_input_divider_ratio)
        * 1000.0
    )

    # DAC TUE is in output-domain LSB; refer it through gain and shunt.
    dac_lsb_mv = dac_reference_v * 1000.0 / 4096.0
    dac_error_mv = dac_tue_lsb * dac_lsb_mv
    dac_ma = (
        dac_error_mv
        / (amplifier_gain * shunt_milliohm * comp_input_divider_ratio)
        * 1000.0
    )

    shunt_tolerance_ma = target_ma * shunt_tolerance_pct / 100.0
    shunt_tcr_pct = shunt_tcr_ppm_per_c * shunt_temp_delta_c / 10000.0
    shunt_tcr_ma = target_ma * shunt_tcr_pct / 100.0

    divider_gain_error_ma = target_ma * divider_ratio_error_pct / 100.0
    electronics_ma = (
        amp_offset_ma
        + amp_gain_ma
        + comparator_ma
        + dac_ma
        + divider_gain_error_ma
    )
    total_ma = electronics_ma + shunt_tolerance_ma + shunt_tcr_ma
    direct_comp_ma = comparator_offset_mv / shunt_milliohm * 1000.0

    return {
        "target_current_ma": target_ma,
        "shunt_signal_mv": shunt_voltage_mv(target_current_a, shunt_milliohm),
        "amplifier_output_v": (
            shunt_voltage_mv(target_current_a, shunt_milliohm)
            * amplifier_gain / 1000.0
        ),
        "comp_input_divider_ratio": comp_input_divider_ratio,
        "comp_input_voltage_v": (
            shunt_voltage_mv(target_current_a, shunt_milliohm)
            * amplifier_gain / 1000.0
            * comp_input_divider_ratio
        ),
        "divider_ratio_error_pct": divider_ratio_error_pct,
        "divider_ratio_error_ma": divider_gain_error_ma,
        "amplifier_offset_error_ma": amp_offset_ma,
        "amplifier_gain_error_pct": total_gain_error_pct,
        "amplifier_gain_error_ma": amp_gain_ma,
        "comparator_offset_error_ma": comparator_ma,
        "dac_tue_error_ma": dac_ma,
        "shunt_tolerance_error_ma": shunt_tolerance_ma,
        "shunt_tcr_error_ma": shunt_tcr_ma,
        "electronics_error_ma": electronics_ma,
        "total_conditional_sensitivity_budget_ma": total_ma,
        "nominal_trip_estimate_before_dynamic_overshoot_ma": target_ma - total_ma,
        "direct_shunt_comp_offset_error_ma": direct_comp_ma,
        "comparator_offset_improvement_factor": (
            direct_comp_ma / comparator_ma if comparator_ma > 0.0 else math.inf
        ),
    }


def main() -> None:
    print("shunt_mohm,direct_COMP_9mV_error_A,amplified_COMP_9mV_error_mA")
    for shunt in (10.0, 15.0, 20.0, 30.0, 50.0):
        direct_a = equivalent_current_error_a(9.0, shunt)
        amplified_ma = 9.0 / (20.0 * shunt) * 1000.0
        print(f"{shunt:.1f},{direct_a:.3f},{amplified_ma:.2f}")

    print("\nReference amplified-shunt budget (sensitivity case only):")
    for key, value in amplified_shunt_trip_budget_ma().items():
        print(f"{key}={value:.6f}")


if __name__ == "__main__":
    main()
