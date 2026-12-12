#!/usr/bin/env python3
"""Small-signal current-trip error budget helpers.

These functions convert comparator input offset into an equivalent current
error and estimate shunt dissipation for a rectangular current pulse. They
are bookkeeping tools only: they do not model comparator common-mode error,
DAC/reference error, noise, parasitics, slew rate, thermal transients, or
hardware propagation delay.
"""
from __future__ import annotations

import math


def _positive_finite(name: str, value: float) -> float:
    value = float(value)
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError(f"{name} must be finite and positive")
    return value


def shunt_voltage_mv(current_a: float, shunt_milliohm: float) -> float:
    """Return the ideal shunt voltage in mV."""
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


def main() -> None:
    print(
        "shunt_mohm,trip_voltage_at_5A_mV,"
        "internal_COMP_minus_9mV_error_A,"
        "TLV3201_4mV_reference_error_A,"
        "rectangular_5A_77p8us_energy_uJ"
    )
    for shunt in (10.0, 15.0, 20.0, 30.0, 50.0):
        print(
            f"{shunt:.1f},{shunt_voltage_mv(5.0, shunt):.2f},"
            f"{equivalent_current_error_a(9.0, shunt):.3f},"
            f"{equivalent_current_error_a(4.0, shunt):.3f},"
            f"{shunt_pulse_energy_uj(5.0, shunt, 77.8):.2f}"
        )


if __name__ == "__main__":
    main()
