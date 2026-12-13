#!/usr/bin/env python3
"""Analytical screening lab for ISLAM 2 TX 5 A hardware over-current protection.

Not a transistor-level model, vendor macro-model, hardware test, or safety sign-off.
"""
from __future__ import annotations
import argparse
import csv
import math
from pathlib import Path

# TI INA310A-Q1 SBOSAD3 Table 6-5: 25 C RTI offset plus max drift
# over the maximum 100 C distance from 25 C to the -40/+125 C endpoints.
INA310A = [
    ("INA310A1-Q1", 20, 150e-6 + 0.5e-6 * 100),
    ("INA310A2-Q1", 50, 80e-6 + 0.5e-6 * 100),
    ("INA310A3-Q1", 100, 50e-6 + 0.5e-6 * 100),
    ("INA310A4-Q1", 200, 30e-6 + 0.25e-6 * 100),
    ("INA310A5-Q1", 500, 20e-6 + 0.25e-6 * 100),
]
GAIN_ERROR = 0.0015
VCMP_MIN, VCMP_NOM, VCMP_MAX = 0.580, 0.600, 0.620
VSUPPLY, VOUT_HEADROOM = 5.0, 0.200
SHUNTS = (0.010, 0.015, 0.020)
L_COIL, R_COIL, V_BAT, I_CEILING = 171.42e-6, 0.3817, 12.0, 5.0
MCU_THRESHOLD_ERROR_V = 13.03e-3
TI_DELAY_REFERENCE_US = 1.0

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
    crossing = rl_time_for_current(threshold_a)
    return math.inf if not math.isfinite(crossing) else rl_current(crossing + delay_s)

def ina_trip_bounds(shunt_nom: float, gain: int, offset_max: float,
                    shunt_tol: float, divider_tol: float,
                    setpoint: float) -> tuple[float, float, float]:
    """Trip-current bounds; divider is nominally calibrated to 600 mV at setpoint."""
    vout_at_ceiling = I_CEILING * shunt_nom * gain
    ratio_nom = VCMP_NOM / (setpoint * shunt_nom * gain)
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
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default="artifacts/islam2-current-limit-lab")
    parser.add_argument("--shunt-tol", type=float, default=0.01,
                        help="assumed shunt tolerance as fraction; default 1%%")
    parser.add_argument("--divider-ratio-tol", type=float, default=0.001,
                        help="assumed divider ratio tolerance as fraction; default 0.1%%")
    parser.add_argument("--trip-setpoint", type=float, default=4.60,
                        help="nominal comparator trip setpoint below the 5 A ceiling")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if not (0 < args.trip_setpoint < I_CEILING and
            0 <= args.shunt_tol < 0.2 and 0 <= args.divider_ratio_tol < 0.1):
        raise SystemExit("Invalid setpoint/tolerance input.")

    rows = []
    for shunt in SHUNTS:
        legacy_delta = MCU_THRESHOLD_ERROR_V / shunt
        rows.append({
            "architecture": "STM32G474 DAC3/COMP1 direct (legacy baseline)",
            "variant": "internal DAC/COMP", "shunt_ohm": shunt, "gain_vv": 1,
            "divider_ratio": "", "nominal_trip_setpoint_A": I_CEILING,
            "trip_low_A": max(0.0, I_CEILING - legacy_delta),
            "trip_high_A": I_CEILING + legacy_delta,
            "peak_after_1p2us_A": "", "peak_after_1p35us_A": "",
            "peak_after_1p5us_A": "", "valid_5V_output_headroom": "not_applicable",
            "notes": "13.03mV DAC+COMP-only threshold error; excludes other errors and full shutdown delay"
        })
        for part, gain, offset in INA310A:
            ratio, low, high = ina_trip_bounds(
                shunt, gain, offset, args.shunt_tol, args.divider_ratio_tol,
                args.trip_setpoint
            )
            feasible = math.isfinite(low) and math.isfinite(high)
            if not feasible:
                rows.append({
                    "architecture": "TI INA310A-Q1 integrated amplifier/comparator",
                    "variant": part, "shunt_ohm": shunt, "gain_vv": gain,
                    "divider_ratio": ratio, "nominal_trip_setpoint_A": args.trip_setpoint,
                    "trip_low_A": "", "trip_high_A": "",
                    "peak_after_1p2us_A": "", "peak_after_1p35us_A": "",
                    "peak_after_1p5us_A": "", "valid_5V_output_headroom": "NO",
                    "notes": f"5 A output = {I_CEILING*shunt*gain:.3f} V; exceeds 4.8 V screened headroom"
                })
                continue
            # Worst late trip uses HIGH threshold bound, then current rises during delay.
            rows.append({
                "architecture": "TI INA310A-Q1 integrated amplifier/comparator",
                "variant": part, "shunt_ohm": shunt, "gain_vv": gain,
                "divider_ratio": ratio, "nominal_trip_setpoint_A": args.trip_setpoint,
                "trip_low_A": low, "trip_high_A": high,
                "peak_after_1p2us_A": rl_current_after_delay(high, 1.20e-6),
                "peak_after_1p35us_A": rl_current_after_delay(high, 1.35e-6),
                "peak_after_1p5us_A": rl_current_after_delay(high, 1.50e-6),
                "valid_5V_output_headroom": "YES",
                "notes": f"RTI offset bound incl. temp drift {offset*1e6:.0f}uV; gain error 0.15%; comparator threshold 580-620mV; assumed shunt ±{args.shunt_tol*100:.2f}%, divider ratio ±{args.divider_ratio_tol*100:.3f}%"
            })

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / "tx_current_limit_comparison.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    for shunt in SHUNTS:
        for _, gain, offset in INA310A:
            ratio, lo, hi = ina_trip_bounds(shunt, gain, offset, 0.0, 0.0, args.trip_setpoint)
            if I_CEILING * shunt * gain <= VSUPPLY - VOUT_HEADROOM:
                assert abs(ratio * (args.trip_setpoint * shunt * gain) - VCMP_NOM) < 1e-12
                assert lo < args.trip_setpoint < hi
    assert rl_current_after_delay(5.0, 0.0) >= 5.0 - 1e-9
    if args.self_test:
        print("SELF-TEST PASS: nominal divider calibration, threshold bounds and RL delay model")

    lines = [
        "# ISLAM 2 TX current-limit comparison lab", "",
        "Analytical screening only; not a vendor macro-model, hardware test, safety sign-off, or component selection.", "",
        "## Compared paths",
        "- STM32G474 internal DAC3/COMP1 direct shunt baseline using the previously documented 13.03 mV DAC+COMP-only error budget.",
        "- TI INA310A-Q1 A1–A5 variants with correct gain-specific RTI offset limits plus maximum temperature drift.", "",
        "## Datasheet values",
        "- INA310A1/A2/A3/A4/A5 gains: 20/50/100/200/500 V/V.",
        "- RTI offset limits at 25°C: 150/80/50/30/20 µV; added maximum drift to -40°C/+125°C: 50 µV for A1–A3 and 25 µV for A4–A5.",
        "- A-family maximum gain error: 0.15%; comparator threshold across -40°C to +125°C: 580–620 mV.",
        "- TI states 1 µs total propagation delay; treated as a reference, not a guaranteed maximum for the full detector switching waveform.", "",
        "## Explicit assumptions",
        f"- Nominal INA310A comparator setpoint: {args.trip_setpoint:.3f} A, below the 5 A ceiling.",
        f"- Shunt tolerance ±{args.shunt_tol*100:.3f}% and divider-ratio tolerance ±{args.divider_ratio_tol*100:.3f}% are engineering placeholders, not selected parts.",
        "- 5.0 V supply and 0.2 V output headroom are used for output feasibility screening.",
        f"- RL reference: L={L_COIL*1e6:.2f} µH, R={R_COIL:.4f} Ω, V={V_BAT:.1f} V. Delay cases are 1.2/1.35/1.5 µs (TI 1 µs reference plus assumed 0.2/0.35/0.5 µs downstream).", "",
        "## Interpretation",
        "- trip_low_A / trip_high_A are worst-case threshold bounds under stated assumptions, not statistical confidence intervals.",
        "- Peak columns use the HIGH trip threshold (worst late-trip case), then calculate first-order RL current rise during the assumed delay.",
        "- Legacy STM32 bounds include only the 13.03 mV DAC+COMP error; its full delay is blank because that path is not fully characterized.",
        "- Configurations marked NO exceed the 4.8 V output-headroom screen at 5 A.",
        "- Excludes switching-node coupling, comparator overdrive dependence, gate-driver/MOSFET nonlinearities, shunt inductance, ground bounce, measured coil parasitics, and bench correlation.", "",
        "## Output", "CSV: tx_current_limit_comparison.csv", "",
        "No component is selected. Complete tolerance, timing, pin, and bench validation remain mandatory.", ""
    ]
    (out / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated {len(rows)} comparison rows:")
    print(csv_path)
    print(out / "README.md")

if __name__ == "__main__":
    main()
