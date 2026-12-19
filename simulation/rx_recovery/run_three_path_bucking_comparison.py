#!/usr/bin/env python3
"""Three-path paired RX comparison: conventional, active reset, and behavioral bucking.

This is a reduced-order ngspice sensitivity screen only. The exponential
bucking reference is a placeholder sweep, not a fitted coil waveform.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_target_response_preservation_screen as paired
import run_integrated_rx_frontend_spice as rx
import run_rx_active_reset_screen as active_reset
from build_time_domain_bucking_branch import (
    attach_bucking_branch,
    DEFAULT_OUTPUT_RESISTANCE_OHM,
    DEFAULT_OUTPUT_CAPACITANCE_PF,
    DEFAULT_OUTPUT_SWING_LIMIT_V,
    DEFAULT_OUTPUT_GAIN,
    DEFAULT_OUTPUT_OFFSET_V,
)

# Deliberately broad, unselected reference placeholders for mismatch screening.
REFERENCE_AMPLITUDES_V = (0.5, 1.0, 2.0)
REFERENCE_TAUS_US = (10.0, 22.0, 44.0)
REFERENCE_POLARITIES = (-1.0, 1.0)
PATHS = ("CONVENTIONAL", "ACTIVE_RESET", "BUCKING")
DENOM_EPS_MV = 1e-9


def response_delta_mv(target_v: float, baseline_v: float) -> float:
    return (target_v - baseline_v) * 1000.0


def retention_pct(candidate_mv: float, conventional_mv: float) -> float | str:
    """Magnitude retention; polarity is reported independently."""
    if abs(conventional_mv) <= DENOM_EPS_MV:
        return ""
    return 100.0 * abs(candidate_mv) / abs(conventional_mv)


def polarity_matches(candidate_mv: float, conventional_mv: float) -> bool | str:
    """Return whether paired target-response polarity is preserved."""
    if abs(candidate_mv) <= DENOM_EPS_MV or abs(conventional_mv) <= DENOM_EPS_MV:
        return ""
    return candidate_mv * conventional_mv > 0.0


def build_path_deck(tx_template, switch_name, switch, polarity, path,
                    ref_amp=0.0, ref_tau=22.0, ref_polarity=1.0):
    deck, diagnostics, windows = paired.make_base_deck(
        tx_template, switch_name, switch, polarity,
        "ACTIVE_INPUT_RESET" if path == "ACTIVE_RESET" else "NO_RESET",
    )
    if path == "BUCKING":
        turnoff_us = paired.extract_tx_turnoff_time_s(tx_template) * 1e6
        deck = attach_bucking_branch(
            deck, ref_amp, ref_tau, turnoff_us, reference_polarity=ref_polarity
        )
    return deck, diagnostics, windows


def run_comparison(tx_template: str):
    rows = []
    coil_l = paired.extract_spice_parameter(tx_template, "LCOIL")
    turnoff_s = paired.extract_tx_turnoff_time_s(tx_template)
    case_id = 0
    path_cache = {}
    # Conventional and active-reset paths do not depend on bucking-reference
    # amplitude/tau; cache their paired runs rather than repeating 9 identical
    # ngspice pairs for every reference corner.
    for (target_name, target_r, target_l, mutual), (sw_name, switch), polarity in itertools.product(
        paired.TARGET_CASES, rx.SWITCH_CANDIDATES.items(), paired.CHARGE_POLARITIES
    ):
        for amp, tau, ref_polarity in itertools.product(
            REFERENCE_AMPLITUDES_V, REFERENCE_TAUS_US, REFERENCE_POLARITIES
        ):
            case_id += 1
            path_pairs = {}
            for path in PATHS:
                selected_amp = amp if path == "BUCKING" else 0.0
                cache_key = (
                    target_name, target_r, target_l, mutual, sw_name, polarity,
                    path, selected_amp if path == "BUCKING" else None,
                    tau if path == "BUCKING" else None,
                    ref_polarity if path == "BUCKING" else None,
                )
                if cache_key not in path_cache:
                    base, diag, win = build_path_deck(
                        tx_template, sw_name, switch, polarity, path,
                        selected_amp, tau, ref_polarity,
                    )
                    target, coupling = paired.append_target_loop(
                        base, coil_l, target_r, target_l, mutual, turnoff_s
                    )
                    _, base_windows, base_metrics = rx.run_case(base, diag, win)
                    _, target_windows, target_metrics = rx.run_case(target, diag, win)
                    base_idx = {(float(x["candidate_start_delay_us"]), int(x["window_index"])): x for x in base_windows}
                    target_idx = {(float(x["candidate_start_delay_us"]), int(x["window_index"])): x for x in target_windows}
                    expected_window_count = len(rx.SAMPLE_DELAYS_US) * rx.TOTAL_WINDOW_COUNT
                    if len(base_idx) != expected_window_count or len(target_idx) != expected_window_count:
                        raise AssertionError("paired run did not produce all five ADC windows")
                    if base_idx.keys() != target_idx.keys():
                        raise AssertionError("no-target and target runs produced mismatched ADC window keys")
                    path_cache[cache_key] = (base_idx, target_idx, base_metrics, target_metrics, coupling, selected_amp)
                path_pairs[path] = path_cache[cache_key]
            reference_keys = path_pairs["CONVENTIONAL"][0].keys()
            for path in PATHS[1:]:
                if path_pairs[path][0].keys() != reference_keys or path_pairs[path][1].keys() != reference_keys:
                    raise AssertionError(f"{path} path does not share the conventional path's ADC window schedule")
            for delay in rx.SAMPLE_DELAYS_US:
                for window in range(1, rx.TOTAL_WINDOW_COUNT + 1):
                    key = (float(delay), window)
                    conventional = path_pairs["CONVENTIONAL"][0][key]
                    for path in PATHS:
                        base_idx, target_idx, base_metrics, target_metrics, coupling, selected_amp = path_pairs[path]
                        baseline = base_idx[key]
                        observed = target_idx[key]
                        d1 = response_delta_mv(float(observed["adc1_voltage_v"]), float(baseline["adc1_voltage_v"]))
                        d2 = response_delta_mv(float(observed["adc2_voltage_v"]), float(baseline["adc2_voltage_v"]))
                        signal = max(abs(d1), abs(d2))
                        conv_target = path_pairs["CONVENTIONAL"][1][key]
                        conv_d1 = response_delta_mv(
                            float(conv_target["adc1_voltage_v"]), float(conventional["adc1_voltage_v"])
                        )
                        conv_d2 = response_delta_mv(
                            float(conv_target["adc2_voltage_v"]), float(conventional["adc2_voltage_v"])
                        )
                        conv_d = max(abs(conv_d1), abs(conv_d2))
                        rows.append({
                            "case_id": case_id, "target_case": target_name,
                            "target_r_ohm": target_r, "target_l_h": target_l,
                            "target_m_h": mutual, "target_tau_us": target_l/target_r*1e6,
                            "switch": sw_name, "charge_polarity": polarity,
                            "path": path, "reference_amplitude_v": selected_amp,
                            "reference_tau_us": tau if path == "BUCKING" else "",
                            "reference_polarity": ref_polarity if path == "BUCKING" else "",
                            "bucking_output_resistance_ohm": DEFAULT_OUTPUT_RESISTANCE_OHM if path == "BUCKING" else "",
                            "bucking_output_capacitance_pf": DEFAULT_OUTPUT_CAPACITANCE_PF if path == "BUCKING" else "",
                            "bucking_output_swing_limit_v": DEFAULT_OUTPUT_SWING_LIMIT_V if path == "BUCKING" else "",
                            "bucking_output_gain": DEFAULT_OUTPUT_GAIN if path == "BUCKING" else "",
                            "bucking_output_offset_v": DEFAULT_OUTPUT_OFFSET_V if path == "BUCKING" else "",
                            "bucking_output_min_from_bias_v": base_metrics.get("bucking_output_min_from_bias_v", ""),
                            "bucking_output_max_from_bias_v": base_metrics.get("bucking_output_max_from_bias_v", ""),
                            "bucking_clamp_hi_current_peak_a": base_metrics.get("bucking_clamp_hi_current_peak_a", ""),
                            "bucking_clamp_lo_current_peak_a": base_metrics.get("bucking_clamp_lo_current_peak_a", ""),
                            "target_bucking_output_min_from_bias_v": target_metrics.get("bucking_output_min_from_bias_v", ""),
                            "target_bucking_output_max_from_bias_v": target_metrics.get("bucking_output_max_from_bias_v", ""),
                            "target_bucking_clamp_hi_current_peak_a": target_metrics.get("bucking_clamp_hi_current_peak_a", ""),
                            "target_bucking_clamp_lo_current_peak_a": target_metrics.get("bucking_clamp_lo_current_peak_a", ""),
                            "start_delay_us": delay, "window_index": window,
                            "baseline_adc1_v": baseline["adc1_voltage_v"],
                            "baseline_adc2_v": baseline["adc2_voltage_v"],
                            "baseline_worst_offset_mv": max(abs(float(baseline["adc1_baseline_error_mv"])), abs(float(baseline["adc2_baseline_error_mv"]))),
                            "target_delta_adc1_mv": d1, "target_delta_adc2_mv": d2,
                            "target_response_mv": signal,
                            "adc1_magnitude_retention_vs_conventional_pct": retention_pct(d1, conv_d1),
                            "adc2_magnitude_retention_vs_conventional_pct": retention_pct(d2, conv_d2),
                            "adc1_response_polarity_matches_conventional": polarity_matches(d1, conv_d1),
                            "adc2_response_polarity_matches_conventional": polarity_matches(d2, conv_d2),
                            "retention_vs_conventional_pct": retention_pct(signal, conv_d),
                            "afe_buffer_min_v": base_metrics["rx_afe_bw_min_v"],
                            "afe_buffer_max_v": base_metrics["rx_afe_bw_max_v"],
                            "target_afe_buffer_min_v": target_metrics["rx_afe_bw_min_v"],
                            "target_afe_buffer_max_v": target_metrics["rx_afe_bw_max_v"],
                            "coupling_k": coupling,
                            "model_scope": "synthetic reference + finite-RC/diode-clamped subtractor and shorted-RL surrogate; not hardware, vendor AFE, material, FEM or depth evidence",
                        })
    if not rows:
        raise AssertionError("comparison produced no rows")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tx-template", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = run_comparison(args.tx_template.read_text(encoding="utf-8"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Three-path paired RX comparison: {len(rows)} rows")
    print(f"Paths: {', '.join(PATHS)}")
    print(f"Bucking reference sweep: amplitude={REFERENCE_AMPLITUDES_V} V; tau={REFERENCE_TAUS_US} us; polarity={REFERENCE_POLARITIES}")
    print("All reference values are sensitivity inputs, not selected component or calibration values.")
    print(f"CSV: {args.out}")
    print("No TX enablement, BOM, or hardware qualification is implied.")

if __name__ == "__main__":
    main()
