#!/usr/bin/env python3
"""Screen an active AFE-input reset/discharge path against no-reset controls.

This is a behavioural ngspice topology screen, not an op-amp/macromodel,
component selection, hardware qualification, or proof that an AFE output may
be shorted. The reset switch only shunts the isolated AFE input node to bias.
A bounded charge-injection pulse is included at reset release.
"""
from __future__ import annotations

import argparse
import csv
import itertools
from pathlib import Path

import run_integrated_rx_frontend_spice as rx

RESET_START_AFTER_TX_US = 0.01
RESET_RELEASE_GUARDS_US = (0.1, 0.5)
RESET_ON_RESISTANCES_OHM = (10.0, 100.0)
RESET_RELEASE_CHARGE_C = 0.5e-12
RESET_RELEASE_STRESS = (1.0, 5.0)
RESET_RELEASE_PULSE_US = 0.020
BASELINE_HOLDOFF_US = (5.0, 10.0)
BASELINE_NODE_CAPS = ("1n", "10n")
SCREEN_Q_STRESS = 5.0


def build_reset_appendix(
    holdoff_us: float,
    reset_on_ohm: float,
    release_guard_us: float,
    release_polarity: float,
    release_charge_stress: float,
) -> tuple[str, float]:
    """Return reset subcircuit text and its release time relative to RX enable."""
    values = (holdoff_us, reset_on_ohm, release_guard_us, release_polarity, release_charge_stress)
    if not all(map(lambda value: isinstance(value, (int, float)), values)):
        raise TypeError("reset parameters must be numeric")
    if holdoff_us <= 0 or reset_on_ohm <= 0 or release_guard_us <= 0:
        raise ValueError("holdoff, reset resistance and release guard must be positive")
    if release_polarity not in (-1.0, 1.0):
        raise ValueError("release polarity must be -1 or +1")
    if release_charge_stress <= 0:
        raise ValueError("release charge stress must be positive")

    t_enable = rx.TX_OFF_US + holdoff_us
    t_reset_start = rx.TX_OFF_US + RESET_START_AFTER_TX_US
    t_reset_release = t_enable - release_guard_us
    pulse_width = t_reset_release - t_reset_start - 0.001
    if pulse_width <= 0:
        raise ValueError("holdoff is too short for reset dwell and release guard")

    reset_injection_a = (
        RESET_RELEASE_CHARGE_C * release_charge_stress * release_polarity
        / (RESET_RELEASE_PULSE_US * 1e-6)
    )
    appendix = "\n".join([
        "",
        "* ---- active AFE-input reset/discharge candidate (behavioural only) ----",
        f".param R_AFE_RESET_ON={reset_on_ohm:.9g}",
        f".param T_AFE_RESET_START={rx.spice_us(t_reset_start)}",
        f".param T_AFE_RESET_RELEASE={rx.spice_us(t_reset_release)}",
        f".param Q_AFE_RESET_RELEASE_A={reset_injection_a:.12g}",
        "* Reset only the isolated AFE input node; do not short an op-amp output.",
        "V_AFE_RESET_CTRL AFE_RESET_CTRL 0 PULSE(0 5 {T_AFE_RESET_START} 1n 1n "
        + rx.spice_us(pulse_width) + " 1m)",
        "S_AFE_INPUT_RESET AFE_IN RX_BIAS AFE_RESET_CTRL 0 SW_AFE_RESET",
        ".model SW_AFE_RESET SW(Ron={R_AFE_RESET_ON} Roff=1G Vt=2.5 Vh=0.1)",
        "* Include a bounded worst-polarity release-injection pulse at reset opening.",
        "I_AFE_RESET_RELEASE RX_BIAS AFE_IN PULSE(0 {Q_AFE_RESET_RELEASE_A} "
        "{T_AFE_RESET_RELEASE} 1n 1n "
        + rx.spice_us(RESET_RELEASE_PULSE_US) + " 1m)",
        "* ---- end active AFE-input reset/discharge candidate ----",
        "",
    ])
    return appendix, t_reset_release - rx.TX_OFF_US


def insert_reset(deck: str, appendix: str) -> str:
    lines = deck.splitlines()
    end_indices = [index for index, line in enumerate(lines) if line.strip().lower() == ".end"]
    if len(end_indices) != 1:
        raise ValueError("expected exactly one final .end directive")
    lines[end_indices[0]:end_indices[0]] = appendix.strip("\n").splitlines()
    return "\n".join(lines) + "\n"


def evaluate_groups(window_rows: list[dict[str, float]]) -> list[dict[str, float]]:
    """Check stability relative to the first pair; baseline offset is diagnostic."""
    groups: dict[float, list[dict[str, float]]] = {}
    for row in window_rows:
        groups.setdefault(float(row["candidate_start_delay_us"]), []).append(row)
    results: list[dict[str, float]] = []
    threshold_mv = rx.HALF_LSB_V * 1000.0
    lower_v = rx.AFE_OUTPUT_RAIL_GUARD_V
    upper_v = rx.VREF_V - rx.AFE_OUTPUT_RAIL_GUARD_V
    for start_delay, group in sorted(groups.items()):
        group.sort(key=lambda row: int(row["window_index"]))
        if len(group) != rx.TOTAL_WINDOW_COUNT:
            raise AssertionError(f"incomplete five-window group at {start_delay} us")
        first_adc1 = float(group[0]["adc1_voltage_v"])
        first_adc2 = float(group[0]["adc2_voltage_v"])
        def max_drift_mv(rows: list[dict[str, float]]) -> float:
            return max(
                max(abs(float(row["adc1_voltage_v"]) - first_adc1),
                    abs(float(row["adc2_voltage_v"]) - first_adc2)) * 1000.0
                for row in rows
            )
        def headroom_ok(rows: list[dict[str, float]]) -> bool:
            return all(lower_v <= float(row[channel]) <= upper_v
                       for row in rows
                       for channel in ("adc1_voltage_v", "adc2_voltage_v"))
        four_rows = group[:rx.ANALYSIS_WINDOW_COUNT]
        five_rows = group
        four_drift = max_drift_mv(four_rows)
        five_drift = max_drift_mv(five_rows)
        four_offset = max(max(abs(float(row["adc1_baseline_error_mv"])),
                              abs(float(row["adc2_baseline_error_mv"]))) for row in four_rows)
        five_offset = max(max(abs(float(row["adc1_baseline_error_mv"])),
                              abs(float(row["adc2_baseline_error_mv"]))) for row in five_rows)
        four_headroom = headroom_ok(four_rows)
        five_headroom = headroom_ok(five_rows)
        four_stable = four_drift <= threshold_mv
        five_stable = five_drift <= threshold_mv
        results.append({
            "candidate_start_delay_us": start_delay,
            "four_analysis_windows_stable": 1.0 if four_stable else 0.0,
            "five_windows_stable": 1.0 if five_stable else 0.0,
            "four_analysis_windows_headroom_ok": 1.0 if four_headroom else 0.0,
            "five_windows_headroom_ok": 1.0 if five_headroom else 0.0,
            "four_analysis_windows_ready": 1.0 if four_stable and four_headroom else 0.0,
            "five_windows_including_confirmation_ready": 1.0 if five_stable and five_headroom else 0.0,
            "four_window_max_drift_from_first_mv": four_drift,
            "five_window_max_drift_from_first_mv": five_drift,
            "four_window_worst_abs_error_mv": four_offset,
            "five_window_worst_abs_error_mv": five_offset,
            "output_headroom_min_v": lower_v,
            "output_headroom_max_v": upper_v,
            "half_lsb_threshold_mv": threshold_mv,
        })
    return results

def iter_cases():
    # Controls preserve the same RX-switch charge stress but have no active reset.
    for switch_name, switch in rx.SWITCH_CANDIDATES.items():
        for node_cap, holdoff, polarity in itertools.product(
            BASELINE_NODE_CAPS, BASELINE_HOLDOFF_US, (-1.0, 1.0)
        ):
            yield {
                "mode": "NO_RESET_CONTROL",
                "switch_name": switch_name,
                "switch": switch,
                "node_cap": node_cap,
                "holdoff": holdoff,
                "reset_on_ohm": "",
                "release_guard": "",
                "reset_polarity": polarity,
                "reset_release_charge_stress": "",
            }

    # 128 active-reset cases: the above dimensions plus two release-charge stresses.
    for switch_name, switch in rx.SWITCH_CANDIDATES.items():
        for node_cap, holdoff, reset_on, guard, polarity, release_stress in itertools.product(
            BASELINE_NODE_CAPS,
            BASELINE_HOLDOFF_US,
            RESET_ON_RESISTANCES_OHM,
            RESET_RELEASE_GUARDS_US,
            (-1.0, 1.0),
            RESET_RELEASE_STRESS,
        ):
            yield {
                "mode": "ACTIVE_RESET",
                "switch_name": switch_name,
                "switch": switch,
                "node_cap": node_cap,
                "holdoff": holdoff,
                "reset_on_ohm": reset_on,
                "release_guard": guard,
                "reset_polarity": polarity,
                "reset_release_charge_stress": release_stress,
            }


def run_screen(tx_template: str) -> tuple[list[dict[str, float | str]], dict[str, float]]:
    out: list[dict[str, float | str]] = []
    case_count = 0
    four_ready_total = 0
    five_ready_total = 0
    control_four = control_five = 0
    reset_four = reset_five = 0
    for case in iter_cases():
        deck, diagnostics, windows = rx.build_deck(
            tx_template,
            case["switch_name"],
            case["switch"],
            case["node_cap"],
            case["holdoff"],
            SCREEN_Q_STRESS,
            case["reset_polarity"],
        )
        reset_release_after_tx = ""
        if case["mode"] == "ACTIVE_RESET":
            appendix, reset_release_after_tx = build_reset_appendix(
                case["holdoff"],
                case["reset_on_ohm"],
                case["release_guard"],
                case["reset_polarity"],
                case["reset_release_charge_stress"],
            )
            deck = insert_reset(deck, appendix)

        _, window_rows, metrics = rx.run_case(deck, diagnostics, windows)
        grouped = evaluate_groups(window_rows)
        four_count = sum(int(row["four_analysis_windows_ready"]) for row in grouped)
        five_count = sum(int(row["five_windows_including_confirmation_ready"]) for row in grouped)
        four_ready_total += four_count
        five_ready_total += five_count
        if case["mode"] == "NO_RESET_CONTROL":
            control_four += four_count
            control_five += five_count
        else:
            reset_four += four_count
            reset_five += five_count

        case_count += 1
        for row in grouped:
            out.append({
                "case_index": case_count,
                "mode": case["mode"],
                "switch_candidate": case["switch_name"],
                "afe_input_node_capacitance": case["node_cap"],
                "switch_enable_holdoff_after_tx_us": case["holdoff"],
                "active_reset_on_resistance_ohm": case["reset_on_ohm"],
                "reset_release_guard_before_rx_enable_us": case["release_guard"],
                "reset_release_after_tx_off_us": reset_release_after_tx,
                "reset_release_charge_polarity": case["reset_polarity"],
                "reset_release_charge_stress_multiplier": case["reset_release_charge_stress"],
                "rx_switch_charge_stress_multiplier": SCREEN_Q_STRESS,
                **row,
                **metrics,
                "half_lsb_threshold_mv": rx.HALF_LSB_V * 1000.0,
                "model_status": "behavioural topology sensitivity only; not vendor or hardware qualification",
            })

    if case_count != 144 or len(out) != 144 * len(rx.SAMPLE_DELAYS_US):
        raise AssertionError(f"unexpected screen size: {case_count} cases / {len(out)} grouped rows")
    summary = {
        "case_count": float(case_count),
        "group_count": float(len(out)),
        "four_analysis_window_ready_groups": float(four_ready_total),
        "five_window_ready_groups": float(five_ready_total),
        "control_four_ready_groups": float(control_four),
        "control_five_ready_groups": float(control_five),
        "active_reset_four_ready_groups": float(reset_four),
        "active_reset_five_ready_groups": float(reset_five),
    }
    return out, summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tx-template", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows, summary = run_screen(args.tx_template.read_text(encoding="utf-8"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for key, value in summary.items():
        print(f"{key}={value:.0f}")
    print(f"CSV: {args.out}")
    print("NOTE: all reset parts are hypothetical behavioural values, not selected components.")
    print("NOTE: active reset shunts AFE_IN only while RX is isolated; no op-amp output is shorted.")


if __name__ == "__main__":
    main()
