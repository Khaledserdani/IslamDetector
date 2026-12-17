#!/usr/bin/env python3
"""Integrate TI's official OPA365 macromodel into the ISLAM 2 RX screen.

The model archive is downloaded in CI and is not committed or redistributed.
Gain values and reset timing are sensitivity probes only, not selected AFE
components or firmware delays.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import run_integrated_rx_frontend_spice as rx
import run_rx_active_reset_screen as active_reset

GAINS = (1.0, 5.0, 10.0)
NODE_CAP = "10n"
HOLDOFF_US = 10.0
RX_CHARGE_STRESS = 5.0
RESET_ON_OHM = 10.0
RESET_RELEASE_GUARD_US = 0.5
RESET_RELEASE_STRESS = 5.0


def replace_exactly_once(text: str, old: str, new: str) -> str:
    count = text.count(old)
    if count != 1:
        raise ValueError(f"expected exactly one occurrence of {old!r}, found {count}")
    return text.replace(old, new, 1)


def attach_opa365_frontend(deck: str, model_path: Path, gain: float) -> str:
    """Replace the RC AFE surrogate with the TI OPA365 macro-model."""
    if gain not in GAINS:
        raise ValueError(f"gain must be one of {GAINS}")
    if not str(model_path).strip():
        raise ValueError("OPA365 model path is required")

    replacements = (
        ("R_AFE_BW AFE_IN AFE_BW 1000.0\n", ""),
        ("C_AFE_BW AFE_BW RX_BIAS 100p\n", ""),
        ("E_AFE_BUFFER1 AFE_BUF1_RAW RX_BIAS AFE_BW RX_BIAS 1\n", ""),
        ("E_AFE_BUFFER2 AFE_BUF2_RAW RX_BIAS AFE_BW RX_BIAS 1\n", ""),
        (
            f"R_AFE_OUT1 AFE_BUF1_RAW ADC1_IN {rx.ADC_BUFFER_R_OHM}\n",
            f"R_AFE_OUT1 AFE_BW ADC1_IN {rx.ADC_BUFFER_R_OHM}\n",
        ),
        (
            f"R_AFE_OUT2 AFE_BUF2_RAW ADC2_IN {rx.ADC_BUFFER_R_OHM}\n",
            f"R_AFE_OUT2 AFE_BW ADC2_IN {rx.ADC_BUFFER_R_OHM}\n",
        ),
    )
    for old, new in replacements:
        deck = replace_exactly_once(deck, old, new)

    if gain == 1.0:
        feedback = "X_OPA365 AFE_IN AFE_BW OPA365_VCC 0 AFE_BW OPA365"
    else:
        rg = 100_000.0
        rf = (gain - 1.0) * rg
        feedback = "\n".join((
            f"R_OPA365_GAIN AFE_INV RX_BIAS {rg:.9g}",
            f"R_OPA365_FEEDBACK AFE_BW AFE_INV {rf:.9g}",
            "X_OPA365 AFE_IN AFE_INV OPA365_VCC 0 AFE_BW OPA365",
        ))

    model = str(model_path.resolve()).replace("\\", "/").replace('"', "")
    block = "\n".join((
        "* ---- TI OPA365 macro-model front end; model is CI-downloaded ----",
        f'.include "{model}"',
        "V_OPA365_VCC OPA365_VCC 0 3.3",
        "* Single-supply amplifier referenced to the detector's 1.65V bias.",
        feedback,
        "* ADC1/ADC2 load each share the same buffered OPA365 output in this screen.",
        "* ---- end OPA365 front end ----",
    ))
    end = deck.rfind(".end")
    if end < 0 or deck[end:].strip().lower() != ".end":
        raise ValueError("deck must contain one final .end directive")
    return deck[:end] + block + "\n" + deck[end:]


def iter_cases():
    for gain, mode, (switch_name, switch), polarity in itertools.product(
        GAINS,
        ("NO_RESET", "ACTIVE_INPUT_RESET"),
        rx.SWITCH_CANDIDATES.items(),
        (-1.0, 1.0),
    ):
        yield gain, mode, switch_name, switch, polarity


def run_screen(tx_template: str, model_path: Path):
    rows_out = []
    totals = {
        (gain, mode): {
            "groups": 0, "four_ready": 0, "five_ready": 0,
            "worst_four_mv": 0.0, "worst_five_mv": 0.0,
            "worst_four_drift_mv": 0.0, "worst_five_drift_mv": 0.0,
            "output_min_v": float("inf"), "output_max_v": float("-inf"),
        }
        for gain in GAINS for mode in ("NO_RESET", "ACTIVE_INPUT_RESET")
    }

    for case_index, (gain, mode, switch_name, switch, polarity) in enumerate(iter_cases(), 1):
        deck, diagnostics, windows = rx.build_deck(
            tx_template, switch_name, switch, NODE_CAP, HOLDOFF_US,
            RX_CHARGE_STRESS, polarity,
        )
        deck = attach_opa365_frontend(deck, model_path, gain)
        if mode == "ACTIVE_INPUT_RESET":
            appendix, release_after_tx = active_reset.build_reset_appendix(
                HOLDOFF_US, RESET_ON_OHM, RESET_RELEASE_GUARD_US,
                polarity, RESET_RELEASE_STRESS,
            )
            deck = active_reset.insert_reset(deck, appendix)
        else:
            release_after_tx = ""

        _, window_rows, metrics = rx.run_case(deck, diagnostics, windows)
        groups = active_reset.evaluate_groups(window_rows)
        summary = totals[(gain, mode)]
        summary["groups"] += len(groups)
        summary["four_ready"] += sum(int(g["four_analysis_windows_ready"]) for g in groups)
        summary["five_ready"] += sum(int(g["five_windows_including_confirmation_ready"]) for g in groups)
        summary["worst_four_mv"] = max(
            summary["worst_four_mv"],
            *(float(g["four_window_worst_abs_error_mv"]) for g in groups),
        )
        summary["worst_five_mv"] = max(
            summary["worst_five_mv"],
            *(float(g["five_window_worst_abs_error_mv"]) for g in groups),
        )
        summary["worst_four_drift_mv"] = max(summary["worst_four_drift_mv"], *(float(g["four_window_max_drift_from_first_mv"]) for g in groups))
        summary["worst_five_drift_mv"] = max(summary["worst_five_drift_mv"], *(float(g["five_window_max_drift_from_first_mv"]) for g in groups))
        summary["output_min_v"] = min(summary["output_min_v"], metrics["rx_afe_bw_min_v"])
        summary["output_max_v"] = max(summary["output_max_v"], metrics["rx_afe_bw_max_v"])

        for item in groups:
            rows_out.append({
                "case_index": case_index,
                "gain": gain,
                "mode": mode,
                "switch_candidate": switch_name,
                "afe_input_node_capacitance": NODE_CAP,
                "switch_enable_holdoff_after_tx_us": HOLDOFF_US,
                "rx_switch_charge_stress_multiplier": RX_CHARGE_STRESS,
                "charge_injection_polarity": polarity,
                "active_reset_on_resistance_ohm": RESET_ON_OHM if mode == "ACTIVE_INPUT_RESET" else "",
                "reset_release_guard_before_rx_enable_us": RESET_RELEASE_GUARD_US if mode == "ACTIVE_INPUT_RESET" else "",
                "reset_release_charge_stress_multiplier": RESET_RELEASE_STRESS if mode == "ACTIVE_INPUT_RESET" else "",
                "reset_release_after_tx_off_us": release_after_tx,
                **item,
                "afe_output_min_v": metrics["rx_afe_bw_min_v"],
                "afe_output_max_v": metrics["rx_afe_bw_max_v"],
                "rx_clamp_current_peak_a": metrics["rx_clamp_current_peak_a"],
                "tx_current_peak_a": metrics["tx_current_peak_a"],
                "half_lsb_threshold_mv": rx.HALF_LSB_V * 1000.0,
                "model_status": "TI OPA365 macromodel + behavioural TX/RX protection; not hardware qualification",
            })
        print(
            f"OPA365 case {case_index}/{len(GAINS)*2*len(rx.SWITCH_CANDIDATES)*2}: "
            f"gain={gain:g}, mode={mode}, switch={switch_name}, polarity={polarity:+g}",
            flush=True,
        )

    expected = len(GAINS) * 2 * len(rx.SWITCH_CANDIDATES) * 2 * len(rx.SAMPLE_DELAYS_US)
    if len(rows_out) != expected:
        raise AssertionError(f"expected {expected} rows, got {len(rows_out)}")
    return rows_out, totals


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tx-template", type=Path, required=True)
    parser.add_argument("--opa365-lib", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not args.opa365_lib.is_file():
        raise SystemExit(f"OPA365 model file not found: {args.opa365_lib}")
    tx_template = args.tx_template.read_text(encoding="utf-8")
    rows, totals = run_screen(tx_template, args.opa365_lib)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print("\n## TI OPA365 integrated recovery screen (behavioural TX/RX path)")
    for (gain, mode), item in totals.items():
        print(
            f"gain={gain:g} mode={mode}: groups={item['groups']}, "
            f"four-ready={item['four_ready']}, five-ready={item['five_ready']}, "
            f"worst-four-baseline-offset={item['worst_four_mv']:.6f}mV, "
            f"worst-five-baseline-offset={item['worst_five_mv']:.6f}mV, "
            f"worst-four-drift={item['worst_four_drift_mv']:.6f}mV, "
            f"worst-five-drift={item['worst_five_drift_mv']:.6f}mV, "
            f"output-range={item['output_min_v']:.6f}..{item['output_max_v']:.6f}V"
        )
    print(f"CSV: {args.out}")
    print("NOTE: gains/resistors/reset values are sensitivity assumptions, not selected hardware.")
    print("NOTE: TX switch, clamp, coil, RX switch and protection remain behavioural surrogates.")


if __name__ == "__main__":
    main()
