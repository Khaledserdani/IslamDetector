#!/usr/bin/env python3
"""Paired no-target/target RL screen for ISLAM 2 RX signal preservation.

The target is a single shorted RL loop magnetically coupled to the Mono-PI coil.
It is a reduced-order eddy-current surrogate, not a material model, FEM result,
measured target, depth prediction, or hardware qualification.

For every declared corner the runner performs two matched ngspice simulations:
1) no target, to establish the baseline and AFE-recovery trace;
2) coupled RL target, to measure the target-induced ADC response.

The pair is repeated with and without the isolated AFE-input reset. This
separates baseline recovery from target-signal preservation instead of treating
a stable zero-target trace as proof that the receiver can see a target.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import run_integrated_rx_frontend_spice as rx
import run_rx_active_reset_screen as active_reset

# Reduced-order sensitivity points centred on the existing software model's
# target RL candidate (0.08 ohm, 20 uH, 5 uH mutual inductance).
# Resistance changes tau; mutual coupling is held fixed to isolate that effect.
TARGET_CASES = (
    ("fast_decay", 0.16, 20.0e-6, 5.0e-6),
    ("reference", 0.08, 20.0e-6, 5.0e-6),
    ("slow_decay", 0.04, 20.0e-6, 5.0e-6),
)
NODE_CAPACITANCE = "10n"
RX_HOLDOFF_US = 10.0
RX_SWITCH_CHARGE_STRESS = 5.0
RESET_ON_RESISTANCE_OHM = 10.0
RESET_RELEASE_GUARD_US = 0.5
RESET_RELEASE_CHARGE_STRESS = 5.0
CHARGE_POLARITIES = (-1.0, 1.0)
MODES = ("NO_RESET", "ACTIVE_INPUT_RESET")
SIGNAL_DENOMINATOR_EPSILON_MV = 1.0e-9


def parse_spice_value(value: str) -> float:
    """Parse a simple numeric SPICE value with an optional scale suffix."""
    match = re.fullmatch(
        r"\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*(meg|[tgkmunpf])?\s*",
        value,
        re.IGNORECASE,
    )
    if not match:
        raise ValueError(f"unsupported SPICE parameter value: {value!r}")
    scale = {
        None: 1.0, "t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3,
        "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15,
    }
    suffix = match.group(2).lower() if match.group(2) else None
    return float(match.group(1)) * scale[suffix]


def extract_spice_parameter(deck: str, name: str) -> float:
    match = re.search(
        rf"(?im)^\s*\.param\s+{re.escape(name)}\s*=\s*([^\s]+)\s*$",
        deck,
    )
    if not match:
        raise ValueError(f"missing .param {name} in TX template")
    return parse_spice_value(match.group(1))


def target_coupling_coefficient(
    coil_inductance_h: float,
    target_inductance_h: float,
    mutual_inductance_h: float,
) -> float:
    values = (coil_inductance_h, target_inductance_h, mutual_inductance_h)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("target coupling values must be finite")
    if coil_inductance_h <= 0.0 or target_inductance_h <= 0.0 or mutual_inductance_h <= 0.0:
        raise ValueError("target L and mutual M must be positive")
    coupling = mutual_inductance_h / math.sqrt(coil_inductance_h * target_inductance_h)
    if not 0.0 < coupling < 1.0:
        raise ValueError("mutual inductance is not physically admissible (0 < k < 1)")
    return coupling


def append_target_loop(
    deck: str,
    coil_inductance_h: float,
    target_resistance_ohm: float,
    target_inductance_h: float,
    mutual_inductance_h: float,
) -> tuple[str, float]:
    """Insert a floating, closed series-RL target loop before the sole .end."""
    if not math.isfinite(target_resistance_ohm) or target_resistance_ohm <= 0.0:
        raise ValueError("target resistance must be finite and positive")
    coupling = target_coupling_coefficient(
        coil_inductance_h, target_inductance_h, mutual_inductance_h
    )
    lines = deck.splitlines()
    end_indices = [i for i, line in enumerate(lines) if line.strip().lower() == ".end"]
    if len(end_indices) != 1:
        raise ValueError("expected exactly one final .end directive")
    appendix = [
        "",
        "* ---- reduced-order shorted RL target loop; sensitivity surrogate only ----",
        f".param ISLAM2_TARGET_R={target_resistance_ohm:.12g}",
        f".param ISLAM2_TARGET_L={target_inductance_h:.12g}",
        f".param ISLAM2_TARGET_M={mutual_inductance_h:.12g}",
        f".param ISLAM2_TARGET_K={coupling:.12g}",
        "* Series target resistance and inductance form one closed eddy-current loop.",
        "L_TARGET TARGET_A TARGET_B {ISLAM2_TARGET_L}",
        "R_TARGET TARGET_B TARGET_C {ISLAM2_TARGET_R}",
        "V_TARGET_LOOP TARGET_C TARGET_A 0",
        "* Large common-mode reference avoids an unreferenced floating-loop node.",
        "R_TARGET_GMIN TARGET_A 0 1G",
        "K_TARGET L_TX L_TARGET {ISLAM2_TARGET_K}",
        ".meas tran TARGET_CURRENT_PEAK MAX par('abs(I(L_TARGET))')",
        "* ---- end reduced-order target loop ----",
        "",
    ]
    lines[end_indices[0]:end_indices[0]] = appendix
    return "\n".join(lines) + "\n", coupling


def target_delta_millivolts(target_voltage_v: float, no_target_voltage_v: float) -> float:
    if not math.isfinite(target_voltage_v) or not math.isfinite(no_target_voltage_v):
        raise ValueError("ADC voltages must be finite")
    return (target_voltage_v - no_target_voltage_v) * 1000.0


def make_base_deck(
    tx_template: str,
    switch_name: str,
    switch: dict[str, float | str],
    polarity: float,
    mode: str,
) -> tuple[str, list, list]:
    deck, diagnostic_measures, window_measures = rx.build_deck(
        tx_template,
        switch_name,
        switch,
        NODE_CAPACITANCE,
        RX_HOLDOFF_US,
        RX_SWITCH_CHARGE_STRESS,
        polarity,
    )
    if mode == "ACTIVE_INPUT_RESET":
        reset_appendix, _ = active_reset.build_reset_appendix(
            RX_HOLDOFF_US,
            RESET_ON_RESISTANCE_OHM,
            RESET_RELEASE_GUARD_US,
            polarity,
            RESET_RELEASE_CHARGE_STRESS,
        )
        deck = active_reset.insert_reset(deck, reset_appendix)
    elif mode != "NO_RESET":
        raise ValueError(f"unknown RX mode: {mode}")
    return deck, diagnostic_measures, window_measures


def run_screen(tx_template: str) -> list[dict[str, float | str]]:
    coil_inductance_h = extract_spice_parameter(tx_template, "LCOIL")
    rows_out: list[dict[str, float | str]] = []
    case_index = 0

    combinations = itertools.product(
        TARGET_CASES,
        rx.SWITCH_CANDIDATES.items(),
        CHARGE_POLARITIES,
        MODES,
    )
    for (target_name, target_r, target_l, mutual), (switch_name, switch), polarity, mode in combinations:
        base_deck, diagnostic_measures, window_measures = make_base_deck(
            tx_template, switch_name, switch, polarity, mode
        )
        target_deck, coupling = append_target_loop(
            base_deck, coil_inductance_h, target_r, target_l, mutual
        )

        # A strict paired baseline: every switch, timing, polarity and reset
        # parameter is identical; only the coupled target loop is introduced.
        _, no_target_windows, no_target_metrics = rx.run_case(
            base_deck, diagnostic_measures, window_measures
        )
        _, target_windows, target_metrics = rx.run_case(
            target_deck, diagnostic_measures, window_measures
        )
        baseline_groups = {
            float(item["candidate_start_delay_us"]): item
            for item in active_reset.evaluate_groups(no_target_windows)
        }
        target_index = {
            (float(item["candidate_start_delay_us"]), int(item["window_index"])): item
            for item in target_windows
        }

        if len(baseline_groups) != len(rx.SAMPLE_DELAYS_US):
            raise AssertionError("no-target baseline did not produce every five-window group")
        if len(target_index) != len(rx.SAMPLE_DELAYS_US) * rx.TOTAL_WINDOW_COUNT:
            raise AssertionError("target simulation did not produce all ADC window pairs")

        case_index += 1
        target_tau_us = target_l / target_r * 1e6
        for start_delay in rx.SAMPLE_DELAYS_US:
            baseline_group = baseline_groups[float(start_delay)]
            for window_index in range(1, rx.TOTAL_WINDOW_COUNT + 1):
                baseline = next(
                    item for item in no_target_windows
                    if float(item["candidate_start_delay_us"]) == float(start_delay)
                    and int(item["window_index"]) == window_index
                )
                target = target_index[(float(start_delay), window_index)]
                delta1 = target_delta_millivolts(
                    float(target["adc1_voltage_v"]), float(baseline["adc1_voltage_v"])
                )
                delta2 = target_delta_millivolts(
                    float(target["adc2_voltage_v"]), float(baseline["adc2_voltage_v"])
                )
                signal_mv = max(abs(delta1), abs(delta2))
                rows_out.append({
                    "case_index": case_index,
                    "target_case": target_name,
                    "target_resistance_ohm": target_r,
                    "target_inductance_h": target_l,
                    "mutual_inductance_h": mutual,
                    "target_time_constant_us": target_tau_us,
                    "coil_inductance_h": coil_inductance_h,
                    "coupling_coefficient_k": coupling,
                    "switch_candidate": switch_name,
                    "node_capacitance": NODE_CAPACITANCE,
                    "switch_enable_holdoff_after_tx_us": RX_HOLDOFF_US,
                    "switch_charge_stress_multiplier": RX_SWITCH_CHARGE_STRESS,
                    "charge_injection_polarity": polarity,
                    "mode": mode,
                    "candidate_start_delay_us": float(start_delay),
                    "window_index": window_index,
                    "sample_delay_after_switch_us": float(target["sample_delay_after_switch_us"]),
                    "no_target_adc1_v": float(baseline["adc1_voltage_v"]),
                    "no_target_adc2_v": float(baseline["adc2_voltage_v"]),
                    "target_adc1_v": float(target["adc1_voltage_v"]),
                    "target_adc2_v": float(target["adc2_voltage_v"]),
                    "target_delta_adc1_mv": delta1,
                    "target_delta_adc2_mv": delta2,
                    "target_response_amplitude_mv": signal_mv,
                    "baseline_worst_abs_offset_mv": max(
                        abs(float(baseline["adc1_baseline_error_mv"])),
                        abs(float(baseline["adc2_baseline_error_mv"])),
                    ),
                    "baseline_five_window_max_drift_mv": baseline_group["five_window_max_drift_from_first_mv"],
                    "baseline_four_window_stable": baseline_group["four_analysis_windows_stable"],
                    "baseline_five_window_stable": baseline_group["five_windows_stable"],
                    "baseline_four_window_ready": baseline_group["four_analysis_windows_ready"],
                    "baseline_five_window_ready": baseline_group["five_windows_including_confirmation_ready"],
                    "no_target_tx_peak_current_a": no_target_metrics["tx_current_peak_a"],
                    "target_tx_peak_current_a": target_metrics["tx_current_peak_a"],
                    "target_current_peak_a": target_metrics["target_current_peak_a"],
                    "model_status": "paired shorted-RL target sensitivity; not a metal-material, FEM, depth or hardware model",
                })

    expected_cases = (
        len(TARGET_CASES) * len(rx.SWITCH_CANDIDATES)
        * len(CHARGE_POLARITIES) * len(MODES)
    )
    expected_rows = expected_cases * len(rx.SAMPLE_DELAYS_US) * rx.TOTAL_WINDOW_COUNT
    if case_index != expected_cases or len(rows_out) != expected_rows:
        raise AssertionError(
            f"unexpected screen size: {case_index} paired cases, {len(rows_out)} rows"
        )

    # Match the active-reset and no-reset target deltas at identical corners.
    by_key: dict[tuple, dict[str, dict[str, float | str]]] = {}
    for row in rows_out:
        key = (
            row["target_case"], row["switch_candidate"], row["charge_injection_polarity"],
            row["candidate_start_delay_us"], row["window_index"],
        )
        by_key.setdefault(key, {})[str(row["mode"])] = row
    for key, modes in by_key.items():
        if set(modes) != set(MODES):
            raise AssertionError(f"missing matched reset/no-reset mode for {key}")
        no_reset_signal = float(modes["NO_RESET"]["target_response_amplitude_mv"])
        active_signal = float(modes["ACTIVE_INPUT_RESET"]["target_response_amplitude_mv"])
        if no_reset_signal > SIGNAL_DENOMINATOR_EPSILON_MV:
            retention = 100.0 * active_signal / no_reset_signal
        else:
            retention = ""
        modes["NO_RESET"]["target_response_preservation_pct_vs_no_reset"] = (
            100.0 if retention != "" else ""
        )
        modes["ACTIVE_INPUT_RESET"]["target_response_preservation_pct_vs_no_reset"] = retention

    if not any(float(row["target_response_amplitude_mv"]) > SIGNAL_DENOMINATOR_EPSILON_MV for row in rows_out):
        raise AssertionError("target loop produced no resolvable ADC response in any declared case")
    return rows_out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tx-template", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    tx_template = args.tx_template.read_text(encoding="utf-8")
    rows = run_screen(tx_template)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print("## ISLAM 2 RX paired target-response preservation screen")
    print(f"Paired no-target/target observations: {len(rows)} rows")
    print("Target RL cases (R, L, M):")
    for name, resistance, inductance, mutual in TARGET_CASES:
        print(
            f"- {name}: R={resistance:g} ohm, L={inductance*1e6:g} uH, "
            f"M={mutual*1e6:g} uH, tau={inductance/resistance*1e6:g} us"
        )
    for mode in MODES:
        selected = [row for row in rows if row["mode"] == mode]
        peaks = [float(row["target_response_amplitude_mv"]) for row in selected]
        retentions = [
            float(row["target_response_preservation_pct_vs_no_reset"])
            for row in selected
            if row["target_response_preservation_pct_vs_no_reset"] != ""
        ]
        mean_retention = sum(retentions) / len(retentions) if retentions else float("nan")
        print(
            f"{mode}: max target delta={max(peaks):.6f}mV, "
            f"min={min(peaks):.6f}mV, mean active/no-reset retention={mean_retention:.2f}%"
        )
    print(f"CSV: {args.out}")
    print("NOTE: ADC1/ADC2 share the same ideal AFE source in the parent model; channel mismatch remains unqualified.")
    print("NOTE: target R/L/M values are reduced-order sensitivity assumptions, not a metal identification model.")
    print("NOTE: no target material, depth, RX delay, component, or hardware setting is approved by this screen.")


if __name__ == "__main__":
    main()
