#!/usr/bin/env python3
"""Screen a state-machine-aligned OPA365 low-to-high gain transition.

The OPA365 is held as a unity-gain low-gain monitor until a candidate enable
time. A switch then connects the gain-setting resistor. Each enable time is
tested in a separate transient run. All surrounding TX/RX protection remains
behavioural and no timing/gain value is approved for hardware.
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

GAINS = (5.0, 10.0)
GAIN_ENABLE_DELAYS_US = (50.0, 100.0, 200.0, 500.0, 1000.0, 2000.0)
NODE_CAP = "10n"
HOLDOFF_US = 10.0
RX_CHARGE_STRESS = 5.0
POST_ENABLE_SETTLE_US = 0.5
LOW_GAIN_PRE_ENABLE_GUARD_US = 0.1
LOW_GAIN_PREVIOUS_SAMPLE_GAP_US = 1.0
MAX_SIMULATION_US = 2300.0
GAIN_R_TO_BIAS_OHM = 100_000.0
GAIN_SWITCH_CHARGE_STRESS = 5.0


def replace_exactly_once(text: str, old: str, new: str) -> str:
    count = text.count(old)
    if count != 1:
        raise ValueError(f"expected exactly one occurrence of {old!r}, found {count}")
    return text.replace(old, new, 1)


def attach_sequenced_opa365_frontend(
    deck: str,
    model_path: Path,
    gain: float,
    switch: dict[str, float | str],
    gain_enable_time_us: float,
    charge_polarity: float,
) -> tuple[str, float]:
    if gain not in GAINS:
        raise ValueError(f"gain must be one of {GAINS}")
    if not model_path:
        raise ValueError("OPA365 model path is required")
    if gain_enable_time_us <= LOW_GAIN_PRE_ENABLE_GUARD_US:
        raise ValueError("gain enable time must leave room for the low-gain monitor sample")
    if charge_polarity not in (-1.0, 1.0):
        raise ValueError("charge polarity must be -1 or +1")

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

    rg = GAIN_R_TO_BIAS_OHM
    rf = (gain - 1.0) * rg
    q_injected = float(switch["qinj_c"]) * GAIN_SWITCH_CHARGE_STRESS * charge_polarity
    q_current = q_injected / (20.0e-9)
    t_enable = rx.spice_us(gain_enable_time_us)
    t_pre = rx.spice_us(gain_enable_time_us - LOW_GAIN_PRE_ENABLE_GUARD_US)
    t_previous = rx.spice_us(gain_enable_time_us - LOW_GAIN_PREVIOUS_SAMPLE_GAP_US)
    model = str(model_path.resolve()).replace("\\", "/").replace('"', "")
    block = "\n".join((
        "* ---- TI OPA365 sequenced gain: unity monitor first, gain switch second ----",
        f'.include "{model}"',
        "V_OPA365_VCC OPA365_VCC 0 3.3",
        f"R_OPA365_FEEDBACK AFE_BW AFE_INV {rf:.9g}",
        f"R_OPA365_GAIN_BIAS GAIN_BIAS RX_BIAS {rg:.9g}",
        f"V_GAIN_CTRL GAIN_CTRL 0 PULSE(0 5 {t_enable} 1n 1n 550u 1m)",
        f"S_OPA365_GAIN AFE_INV GAIN_BIAS GAIN_CTRL 0 SW_OPA365_GAIN",
        f".model SW_OPA365_GAIN SW(Ron={float(switch['ron_ohm']):.9g} Roff=1G Vt=2.5 Vh=0.1)",
        f"C_OPA365_GAIN_OFF AFE_INV GAIN_BIAS {switch['c_off']}",
        f"C_OPA365_GAIN_ON AFE_INV GAIN_BIAS {switch['c_on']}",
        f"I_OPA365_GAIN_CHARGE RX_BIAS AFE_INV PULSE(0 {q_current:.12g} {t_enable} 1n 1n 20n 1m)",
        "X_OPA365 AFE_IN AFE_INV OPA365_VCC 0 AFE_BW OPA365",
        f".meas tran AFE_LOW_GAIN_PREVIOUS FIND V(AFE_BW) AT={t_previous}",
        f".meas tran AFE_LOW_GAIN_PRE_ENABLE FIND V(AFE_BW) AT={t_pre}",
        "* Gain-switch charge and off/on capacitance are explicit behavioural surrogates.",
        "* ---- end TI OPA365 sequenced gain ----",
    ))
    end = deck.rfind(".end")
    if end < 0 or deck[end:].strip().lower() != ".end":
        raise ValueError("deck must contain exactly one final .end directive")
    return deck[:end] + block + "\n" + deck[end:], gain_enable_time_us


def run_screen(tx_template: str, model_path: Path):
    output_rows = []
    original_delays = rx.SAMPLE_DELAYS_US
    total_cases = len(GAINS) * len(GAIN_ENABLE_DELAYS_US) * len(rx.SWITCH_CANDIDATES) * 2
    case_index = 0
    try:
        for gain, enable_delay, (switch_name, switch), polarity in itertools.product(
            GAINS, GAIN_ENABLE_DELAYS_US, rx.SWITCH_CANDIDATES.items(), (-1.0, 1.0)
        ):
            case_index += 1
            # Only score the five-window group that begins 0.5us after this
            # candidate gain-enable event. This run has one activation time.
            sample_start = enable_delay + POST_ENABLE_SETTLE_US
            rx.SAMPLE_DELAYS_US = (sample_start,)
            deck, diagnostics, windows = rx.build_deck(
                tx_template, switch_name, switch, NODE_CAP, HOLDOFF_US,
                RX_CHARGE_STRESS, polarity,
            )
            gain_enable_absolute_us = rx.TX_OFF_US + HOLDOFF_US + enable_delay
            deck, _ = attach_sequenced_opa365_frontend(
                deck, model_path, gain, switch, gain_enable_absolute_us, polarity
            )
            # Refine the maximum timestep for the 50MHz macro-model.
            deck = replace_exactly_once(
                deck, ".tran 10n 650u 0 10n",
                f".tran 5n {MAX_SIMULATION_US:g}u 0 5n",
            )

            diagnostic_rows, window_rows, metrics = rx.run_case(deck, diagnostics, windows)
            groups = active_reset.evaluate_groups(window_rows)
            if len(groups) != 1:
                raise AssertionError(f"expected one scored five-window group, got {len(groups)}")
            group = groups[0]
            pre_enable_v = metrics["afe_low_gain_pre_enable_v"]
            previous_v = metrics["afe_low_gain_previous_v"]
            pre_enable_error_mv = (pre_enable_v - rx.BIAS_V) * 1000.0
            low_gain_change_mv = (pre_enable_v - previous_v) * 1000.0
            low_gain_stable = abs(low_gain_change_mv) <= rx.HALF_LSB_V * 1000.0
            output_rows.append({
                "case_index": case_index,
                "gain_after_enable": gain,
                "gain_enable_delay_after_rx_enable_us": enable_delay,
                "post_enable_settle_before_window_us": POST_ENABLE_SETTLE_US,
                "switch_candidate": switch_name,
                "afe_input_node_capacitance": NODE_CAP,
                "rx_switch_charge_stress_multiplier": RX_CHARGE_STRESS,
                "gain_switch_charge_stress_multiplier": GAIN_SWITCH_CHARGE_STRESS,
                "charge_injection_polarity": polarity,
                "low_gain_monitor_voltage_before_enable_v": pre_enable_v,
                "low_gain_output_offset_from_bias_before_enable_mv": pre_enable_error_mv,
                "low_gain_monitor_change_over_0_9us_before_enable_mv": low_gain_change_mv,
                "low_gain_monitor_stable_before_enable": 1.0 if low_gain_stable else 0.0,
                "low_gain_baseline_within_half_lsb_before_enable": (
                    1.0 if abs(pre_enable_error_mv) <= rx.HALF_LSB_V * 1000.0 else 0.0
                ),
                **group,
                "afe_output_min_v": metrics["rx_afe_bw_min_v"],
                "afe_output_max_v": metrics["rx_afe_bw_max_v"],
                "rx_clamp_current_peak_a": metrics["rx_clamp_current_peak_a"],
                "tx_current_peak_a": metrics["tx_current_peak_a"],
                "half_lsb_threshold_mv": rx.HALF_LSB_V * 1000.0,
                "model_status": "TI OPA365 macromodel with switched gain + behavioural TX/RX path",
            })
            print(
                f"gain-sequence case {case_index}/{total_cases}: gain={gain:g}, "
                f"enable={enable_delay:g}us, switch={switch_name}, "
                f"polarity={polarity:+g}, low-gain-offset={pre_enable_error_mv:.6f}mV, "
                f"low-gain-change={low_gain_change_mv:.6f}mV, "
                f"four-ready={int(group['four_analysis_windows_ready'])}, "
                f"five-ready={int(group['five_windows_including_confirmation_ready'])}",
                flush=True,
            )
    finally:
        rx.SAMPLE_DELAYS_US = original_delays

    if len(output_rows) != total_cases:
        raise AssertionError(f"expected {total_cases} cases, got {len(output_rows)}")

    summary = {}
    for gain in GAINS:
        for enable_delay in GAIN_ENABLE_DELAYS_US:
            subset = [
                row for row in output_rows
                if row["gain_after_enable"] == gain
                and row["gain_enable_delay_after_rx_enable_us"] == enable_delay
            ]
            summary[(gain, enable_delay)] = {
                "cases": len(subset),
                "low_gain_monitor_stable": sum(
                    int(row["low_gain_monitor_stable_before_enable"])
                    for row in subset
                ),
                "low_gain_baseline_close_to_bias": sum(
                    int(row["low_gain_baseline_within_half_lsb_before_enable"])
                    for row in subset
                ),
                "four_ready": sum(int(row["four_analysis_windows_ready"]) for row in subset),
                "five_ready": sum(int(row["five_windows_including_confirmation_ready"]) for row in subset),
                "worst_low_gain_offset_mv": max(
                    abs(float(row["low_gain_output_offset_from_bias_before_enable_mv"]))
                    for row in subset
                ),
                "worst_low_gain_change_mv": max(
                    abs(float(row["low_gain_monitor_change_over_0_9us_before_enable_mv"]))
                    for row in subset
                ),
                "worst_high_gain_baseline_offset_mv": max(
                    float(row["five_window_worst_abs_error_mv"])
                    for row in subset
                ),
                "worst_high_gain_drift_mv": max(
                    float(row["five_window_max_drift_from_first_mv"])
                    for row in subset
                ),
            }
    return output_rows, summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tx-template", type=Path, required=True)
    parser.add_argument("--opa365-lib", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not args.opa365_lib.is_file():
        raise SystemExit(f"OPA365 model file not found: {args.opa365_lib}")
    rows, summary = run_screen(
        args.tx_template.read_text(encoding="utf-8"), args.opa365_lib
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("\n## OPA365 low-to-high gain sequencing screen")
    for (gain, delay), item in summary.items():
        print(
            f"gain={gain:g}, enable={delay:g}us: cases={item['cases']}, "
            f"low-gain-stable={item['low_gain_monitor_stable']}/4, "
            f"low-gain-baseline-close={item['low_gain_baseline_close_to_bias']}/4, "
            f"four-ready={item['four_ready']}, five-ready={item['five_ready']}, "
            f"worst-low-gain-change={item['worst_low_gain_change_mv']:.6f}mV, "
            f"worst-low-gain-offset={item['worst_low_gain_offset_mv']:.6f}mV, "
            f"worst-high-gain-drift={item['worst_high_gain_drift_mv']:.6f}mV, "
            f"worst-high-gain-baseline-offset={item['worst_high_gain_baseline_offset_mv']:.6f}mV"
        )
    print(f"CSV: {args.out}")
    print("NOTE: low-gain stability is a two-point drift screen, not a validated firmware READY condition.")
    print("NOTE: high-gain transitions are characterization probes, not authorization to arm the high-gain path.")
    print("NOTE: candidate gains, enable delays, resistors and switch models are screening assumptions only.")


if __name__ == "__main__":
    main()
