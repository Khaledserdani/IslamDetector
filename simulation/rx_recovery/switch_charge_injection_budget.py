#!/usr/bin/env python3
"""Conditional switch charge-injection recovery budget.

This is a first-order RC sensitivity model. Charge injection values are typical
datasheet anchors, not guaranteed maxima. The external node capacitance and
Thevenin source resistance are engineering sweep assumptions until the actual
AFE schematic and switch placement are frozen.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import math
from pathlib import Path

VREF_V = 3.3
ADC_RESOLUTION_BITS = 12
HALF_LSB_V = VREF_V / (2 ** (ADC_RESOLUTION_BITS + 1))

# Typical vendor anchors at or near 3.3-V operation.
# Capacitances are switch ON capacitance; off-state feedthrough is screened
# separately in the hardware candidate report and is not modeled as a shunt C.
SWITCHES = {
    "TS5A3166-Q1": {"charge_injection_c": 1.0e-12, "on_capacitance_f": 36.0e-12},
    "TMUX1101": {"charge_injection_c": 1.5e-12, "on_capacitance_f": 17.0e-12},
}
CHARGE_STRESS_MULTIPLIERS = (1.0, 2.0, 5.0)
SOURCE_RESISTANCES_OHM = (100.0, 1_000.0, 10_000.0, 100_000.0)
EXTERNAL_NODE_CAPACITANCES_F = (100e-12, 1e-9, 10e-9)


def settling_after_charge_injection_us(
    charge_c: float,
    total_capacitance_f: float,
    source_resistance_ohm: float,
    threshold_v: float = HALF_LSB_V,
) -> tuple[float, float, float]:
    if charge_c < 0 or total_capacitance_f <= 0 or source_resistance_ohm < 0:
        raise ValueError("charge must be >=0, capacitance >0, resistance >=0")
    if threshold_v <= 0:
        raise ValueError("threshold voltage must be positive")
    delta_v = charge_c / total_capacitance_f
    tau_s = source_resistance_ohm * total_capacitance_f
    if delta_v <= threshold_v or tau_s == 0:
        settle_s = 0.0
    else:
        settle_s = tau_s * math.log(delta_v / threshold_v)
    return delta_v, tau_s * 1e6, settle_s * 1e6


def build_rows() -> list[dict[str, float | str]]:
    rows: list[dict[str, float | str]] = []
    for (name, part), source_r, external_c, stress in itertools.product(
        SWITCHES.items(),
        SOURCE_RESISTANCES_OHM,
        EXTERNAL_NODE_CAPACITANCES_F,
        CHARGE_STRESS_MULTIPLIERS,
    ):
        total_c = external_c + part["on_capacitance_f"]
        charge = part["charge_injection_c"] * stress
        delta_v, tau_us, settle_us = settling_after_charge_injection_us(
            charge, total_c, source_r
        )
        rows.append({
            "switch_candidate": name,
            "typical_charge_injection_pc": part["charge_injection_c"] * 1e12,
            "charge_stress_multiplier": stress,
            "external_node_capacitance_pf": external_c * 1e12,
            "switch_on_capacitance_pf": part["on_capacitance_f"] * 1e12,
            "total_node_capacitance_pf": total_c * 1e12,
            "source_resistance_ohm": source_r,
            "injected_charge_pc": charge * 1e12,
            "initial_step_mv": delta_v * 1e3,
            "source_node_tau_us": tau_us,
            "settle_to_half_lsb_us": settle_us,
            "half_lsb_threshold_mv": HALF_LSB_V * 1e3,
            "model_status": "typical-Q injection plus assumed RC node; not a guaranteed part limit",
        })
    return rows


def validate_rows(rows: list[dict[str, float | str]]) -> None:
    expected = len(SWITCHES) * len(SOURCE_RESISTANCES_OHM) * len(EXTERNAL_NODE_CAPACITANCES_F) * len(CHARGE_STRESS_MULTIPLIERS)
    if len(rows) != expected:
        raise AssertionError(f"expected {expected} cases, got {len(rows)}")
    for row in rows:
        values = (
            float(row["initial_step_mv"]),
            float(row["source_node_tau_us"]),
            float(row["settle_to_half_lsb_us"]),
        )
        if not all(math.isfinite(x) and x >= 0 for x in values):
            raise AssertionError(f"invalid result {row}")
        if float(row["settle_to_half_lsb_us"]) > 0 and float(row["initial_step_mv"]) <= HALF_LSB_V * 1e3:
            raise AssertionError(f"settling wait despite sub-half-LSB step: {row}")


def write_csv(path: Path, rows: list[dict[str, float | str]]) -> None:
    if not rows:
        raise ValueError("no cases generated")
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
    waits = [float(r["settle_to_half_lsb_us"]) for r in rows]
    steps = [float(r["initial_step_mv"]) for r in rows]
    print(f"PASS: {len(rows)} switch charge-injection sensitivity cases")
    print(f"Initial step: {min(steps):.6f}–{max(steps):.6f} mV")
    print(f"Settle to 0.5 LSB ({HALF_LSB_V*1e3:.6f}mV): {min(waits):.6f}–{max(waits):.6f} us")
    print("NOTE: typical charge-injection anchors and assumed RC network only; no switch selected.")


if __name__ == "__main__":
    main()
