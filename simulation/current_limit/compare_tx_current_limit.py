#!/usr/bin/env python3
"""Analytical screening lab for ISLAM 2 TX 5 A hardware over-current protection.

Not a transistor-level model, not a vendor macro-model, and not a safety sign-off.
All assumed passive tolerances and downstream delay budgets are explicitly labelled.
"""
from __future__ import annotations
import argparse
import csv
import math
from pathlib import Path

# TI INA310A-Q1 datasheet SBOSAD3, Table 6-5.
# Table 6-5 RTI offset limits at 25 C plus maximum drift to -40/+125 C.
# Max distance from 25 C is 100 C. These combined conservative limits are used.
INA310A = [
    ("INA310A1-Q1", 20, 150e-6 + 0.5e-6*100),
    ("INA310A2-Q1", 50, 80e-6 + 0.5e-6*100),
    ("INA310A3-Q1", 100, 50e-6 + 0.5e-6*100),
    ("INA310A4-Q1", 200, 30e-6 + 0.25e-6*100),
    ("INA310A5-Q1", 500, 20e-6 + 0.25e-6*100),
]
GAIN_ERROR = 0.0015
VCMP_MIN, VCMP_NOM, VCMP_MAX = 0.580, 0.600, 0.620
VOUT_HEADROOM, VSUPPLY = 0.200, 5.0
SHUNTS = (0.010, 0.015, 0.020)

# Explicit engineering placeholders, not vendor specifications or selected BOM values.
SHUNT_TOL = 0.010
DIVIDER_RATIO_TOL = 0.001
L_COIL, R_COIL, V_BAT, I_TARGET = 171.42e-6, 0.3817, 12.0, 5.0
NOMINAL_TRIP_SETPOINT = 4.60
INA_DELAY_REFERENCE_US = 1.0
MCU_THRESHOLD_ERROR_V = 13.03e-3


def rl_current(t_s: float) -> float:
    return V_BAT / R_COIL * (1.0 - math.exp(-R_COIL * t_s / L_COIL))


def rl_time_for_current(current_a: float) -> float:
    asymptote = V_BAT / R_COIL
    if current_a >= asymptote:
        return math.inf
    if current_a <= 0:
        return 0.0
    return -L_COIL / R_COIL * math.log(1.0 - current_a / asymptote)


def rl_current_after_delay(threshold_a: float, delay_s: float) -> float:
    t_cross = rl_time_for_current(threshold_a)
    return math.inf if not math.isfinite(t_cross) else rl_current(t_cross + delay_s)


def ina_trip_bounds(shunt_nom: float, gain: int, offset_max: float,
                    shunt_tol: float, divider_tol: float,
                    setpoint: float) -> tuple[float, float, float]:
    """Trip bounds for divider nominally set to 600 mV at the requested trip setpoint."""
    vout_at_ceiling = I_TARGET * shunt_nom * gain
    vout_at_setpoint = setpoint * shunt_nom * gain
    ratio_nom = VCMP_NOM / vout_at_setpoint
    if vout_at_ceiling > VSUPPLY - VOUT_HEADROOM:
        return ratio_nom, math.nan, math.nan

    def solve(vcmp: float, gain_factor: float, r_actual: float,
              vos: float, ratio_factor: float) -> float:
        return (vcmp / (ratio_nom * ratio_factor * gain * gain_factor) - vos) / r_actual

    low = solve(VCMP_MIN, 1 + GAIN_ERROR, shunt_nom * (1 + shunt_tol),
                +offset_max, 1 + divider_tol)
    high = solve(VCMP_MAX, 1 - GAIN_ERROR, shunt_nom * (1 - shunt_tol),
                 -offset_max, 1 - divider_tol)
    return ratio_nom, low, high


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="artifacts/islam2-current-limit-lab")
    ap.add_argument("--shunt-tol", type=float, default=SHUNT_TOL)
    ap.add_argument("--divider-ratio-tol", type=float, default=DIVIDER_RATIO_TOL)
    ap.add_argument("--trip-setpoint", type=float, default=NOMINAL_TRIP_SETPOINT, help="nominal comparator trip setpoint below the 5 A ceiling")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if not (0 < args.trip_setpoint < I_TARGET and 0 <= args.shunt_tol < 0.2 and 0 <= args.divider_ratio_tol < 0.1):
        raise SystemExit("Invalid tolerance: shunt must be 0..20%, divider ratio 0..10%.")

    rows = []
    for shunt in SHUNTS:
        legacy_delta = MCU_THRESHOLD_ERROR_V / shunt
        rows.append({
            "architecture": "STM32G474 DAC3/COMP1 direct (legacy baseline)",
            "variant": "internal DAC/COMP", "shunt_ohm": shunt, "gain_vv": 1,
            "divider_ratio": "", "trip_low_A": max(0.0, I_TARGET - legacy_delta),
            "trip_high_A": I_TARGET + legacy_delta, "trip_nominal_A": args.trip_setpoint,
            "peak_after_1p2us_A": "", "peak_after_1p35us_A": "",
            "peak_after_1p5us_A": "", "valid_5V_output_headroom": "not_applicable",
            "notes": "13.03mV DAC+COMP-only error budget; excludes other errors and comparator delay"
        })
        for part, gain, offset in INA310A:
            ratio, low, high = ina_trip_bounds(
                shunt, gain, offset, args.shunt_tol, args.divider_ratio_tol
            )
            feasible = math.isfinite(low) and math.isfinite(high)
            if not feasible:
                rows.append({
                    "architecture": "TI INA310A-Q1 integrated amplifier/comparator",
                    "variant": part, "shunt_ohm": shunt, "gain_vv": gain,
                    "divider_ratio": ratio, "trip_low_A": "", "trip_high_A": "",
                    "trip_nominal_A": I_TARGET, "peak_after_1p2us_A": "",
                    "peak_after_1p35us_A": "", "peak_after_1p5us_A": "",
                    "valid_5V_output_headroom": "NO",
                    "notes": f"VOUT at 5 A = {I_TARGET*shunt*gain:.3f} V; exceeds 5 V - 0.2 V output headroom"
                })
                continue
            rows.append({
                "architecture": "TI INA310A-Q1 integrated amplifier/comparator",
                "variant": part, "shunt_ohm": shunt, "gain_vv": gain,
                "divider_ratio": ratio, "trip_low_A": low, "trip_high_A": high,
                "trip_nominal_A": I_TARGET,
                "peak_after_1p2us_A": rl_current_after_delay(low, (INA_DELAY_REFERENCE_US + 0.20)*1e-6),
                "peak_after_1p35us_A": rl_current_after_delay(low, (INA_DELAY_REFERENCE_US + 0.35)*1e-6),
                "peak_after_1p5us_A": rl_current_after_delay(low, (INA_DELAY_REFERENCE_US + 0.50)*1e-6),
                "valid_5V_output_headroom": "YES",
                "notes": f"offset max {offset*1e6:.0f}uV RTI incl. temp drift; 0.15% max gain error; 580-620mV threshold; assumed shunt {args.shunt_tol*100:.2f}% and divider ratio {args.divider_ratio_tol*100:.3f}%"
            })

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / "tx_current_limit_comparison.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    for shunt in SHUNTS:
        for _, gain, offset in INA310A:
            ratio, lo, hi = ina_trip_bounds(shunt, gain, offset, 0.0, 0.0)
            nominal_vout = I_TARGET * shunt * gain
            if nominal_vout <= VSUPPLY - VOUT_HEADROOM:
                assert abs(ratio * nominal_vout - VCMP_NOM) < 1e-12
                assert lo < I_TARGET < hi
    assert rl_current_after_delay(5.0, 0.0) >= 5.0 - 1e-9
    if args.self_test:
        print("SELF-TEST PASS: nominal divider calibration, threshold bounds and RL delay model")

    lines = [
        "# ISLAM 2 TX current-limit comparison lab", "",
        "Status: analytical screening only; not a vendor SPICE model, hardware test, safety sign-off, or component selection.", "",
        "## Compared paths",
        "- STM32G474 internal DAC3/COMP1 direct shunt baseline using the previously documented conservative 13.03 mV DAC+COMP-only error budget.",
        "- TI INA310A-Q1 A1–A5 variants with their correct gain-specific RTI offset limits and A-family gain error.", "",
        "## Datasheet values applied",
        "- INA310A1/A2/A3/A4/A5 gains: 20/50/100/200/500 V/V.",
        "- RTI offset limits at 25°C: 150/80/50/30/20 µV; added maximum offset drift to -40°C/+125°C (50 µV for A1-A3; 25 µV for A4-A5) for conservative screening.",
        "- A-family maximum gain error: 0.15%.",
        "- Comparator threshold over -40°C to +125°C: 580–620 mV.",
        "- TI states 1 µs total propagation delay; used as a reference, not treated as a guaranteed worst-case maximum.", "",
        "## Assumptions",
        f"- Nominal comparator trip setpoint: {args.trip_setpoint:.3f} A, intentionally below the {I_TARGET:.1f} A ceiling.",\n        f"- Nominal comparator trip setpoint: {args.trip_setpoint:.3f} A, intentionally below the {I_TARGET:.1f} A ceiling.",\n        f"- Shunt tolerance: ±{args.shunt_tol*100:.3f}% (engineering placeholder, not a selected part).",
        f"- Divider-ratio tolerance: ±{args.divider_ratio_tol*100:.3f}% (engineering placeholder).",
        "- Comparator threshold is bounded by datasheet min/max; typical 8 mV hysteresis at 25°C is not treated as a guaranteed bound.",
        "- 5.0 V supply and 0.2 V output headroom screen amplifier-output feasibility.",
        f"- Coil RL reference: L={L_COIL*1e6:.2f} µH, R={R_COIL:.4f} Ω, V={V_BAT:.1f} V. Downstream delay cases are illustrative.", "",
        "## Interpretation",
        "- trip_low_A / trip_high_A are worst-case threshold bounds under listed assumptions, not statistical confidence intervals.",
        "- A configuration marked NO is screened out because nominal 5 A output exceeds the 5 V - 0.2 V output-headroom condition.",
        "- Peak-current columns use the HIGH trip-threshold bound (worst case for over-current) then apply first-order RL rise with total delays of 1.2/1.35/1.5 µs (1 µs TI reference plus assumed 0.2/0.35/0.5 µs downstream).",
        "- Legacy path bounds include only the earlier 13.03 mV DAC+COMP error; not a full STM32 protection budget.",
        "- Excludes switching-node coupling, comparator overdrive dependence, gate-driver/MOSFET nonlinearities, shunt inductance, ground bounce, actual coil parasitics, and thermal effects beyond the stated limits.", "",
        "## CSV", "tx_current_limit_comparison.csv contains all candidate combinations.", "",
        "## Gate before design release",
        "Obtain exact comparator and passive tolerances, compute the full divider and pull-up network, validate common-mode transients, model the complete gate-off chain, and run fault-injection/bench measurements before selecting any component.", ""
    ]
    (out / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated {len(rows)} comparison rows:")
    print(csv_path)
    print(out / "README.md")


if __name__ == "__main__":
    main()
