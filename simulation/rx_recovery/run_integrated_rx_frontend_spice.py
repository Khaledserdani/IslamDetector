#!/usr/bin/env python3
"""Integrated ISLAM 2 Mono-PI TX->RX->AFE->dual-ADC behavioural SPICE screen.

This deck extends the project TX template with a single-coil RX path.
Protection, switch, AFE and buffer elements are explicit behavioural
surrogates, not vendor macromodels or approved hardware.

For each of 144 sensitivity scenarios the run takes:
- nine diagnostic single ADC1/ADC2 sample pairs (0.5us..500us after RX enable);
- nine groups of five consecutive pairs, with four automatic analysis windows
  followed by a fifth confirmation observation.

Readiness is evaluated per group: all four analysis pairs must be within half
an ideal 12-bit LSB of the 1.65V baseline. The fifth confirmation is evaluated
separately and must also be within the same threshold to pass the five-window
condition. This is a behavioural timing screen only.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import math
import re
import subprocess
import tempfile
from pathlib import Path

ADC_CLOCK_HZ = 52e6
ADC_SAMPLE_CYCLES = 12.5
ADC_SAMPLE_US = ADC_SAMPLE_CYCLES / ADC_CLOCK_HZ * 1e6
ADC_PAIR_PERIOD_US = 25.0 / ADC_CLOCK_HZ * 1e6
ANALYSIS_WINDOW_COUNT = 4
CONFIRMATION_WINDOW_COUNT = 1
TOTAL_WINDOW_COUNT = ANALYSIS_WINDOW_COUNT + CONFIRMATION_WINDOW_COUNT
WINDOW_SEQUENCE_SPAN_US = (TOTAL_WINDOW_COUNT - 1) * ADC_PAIR_PERIOD_US + ADC_SAMPLE_US
VREF_V = 3.3
BIAS_V = 1.65
HALF_LSB_V = VREF_V / (2 ** 13)
SAMPLE_DELAYS_US = (0.5, 3.0, 6.0, 10.0, 20.0, 50.0, 100.0, 200.0, 500.0)
HOLDOFF_US = (0.0, 2.0, 5.0, 10.0)
NODE_CAPS = ("100p", "1n", "10n")
Q_STRESSES = (1.0, 2.0, 5.0)
Q_POLARITIES = (-1.0, 1.0)
Q_PULSE_US = 0.020
RX_SERIES_OHM = 10_000.0
RX_CLAMP_LEVEL_V = 0.35
RX_CLAMP_DYNAMIC_OHM = 1.0
AFE_BW_R_OHM = 1_000.0
AFE_BW_C = "100p"  # passive first-order placeholder, not an op-amp model
ADC_BUFFER_R_OHM = 10.0
ADC_SAMPLE_SWITCH_R_OHM = 100.0
ADC_SAMPLE_CAP_F = 5.0e-12

SWITCH_CANDIDATES = {
    "TS5A3166-Q1": {
        "ron_ohm": 1.5,
        "c_on": "36p",
        "c_off": "18p",
        "qinj_c": 1.0e-12,
    },
    "TMUX1101": {
        "ron_ohm": 9.8,
        "c_on": "17p",
        "c_off": "10p",
        "qinj_c": 1.5e-12,
    },
}


def spice_us(value: float) -> str:
    return f"{value:.9f}u"


def replace_exactly_once(text: str, old: str, new: str) -> str:
    count = text.count(old)
    if count != 1:
        raise ValueError(f"expected exactly one occurrence of {old!r}, found {count}")
    return text.replace(old, new, 1)



def extract_tx_off_us(tx_template: str) -> float:
    """Derive TX turn-off from the gate pulse in the same SPICE template."""
    lines = [line.strip() for line in tx_template.splitlines()]
    pulse_line = next((line for line in lines if line.startswith(".param T_PULSE=")), None)
    gate_line = next(
        (line for line in lines if line.startswith("V_GATE ") and "PULSE(" in line),
        None,
    )
    if pulse_line is None or gate_line is None:
        raise ValueError("TX template must define T_PULSE and a matching V_GATE PULSE delay")

    pulse_value = pulse_line.split("=", 1)[1].strip()
    pulse_fields = gate_line.split("PULSE(", 1)[1].split(")", 1)[0].split()
    if not pulse_value.endswith("u") or len(pulse_fields) < 6 or pulse_fields[5] != "{T_PULSE}":
        raise ValueError("TX template pulse must use microseconds and reference {T_PULSE}")

    try:
        pulse_us = float(pulse_value[:-1])
        gate_delay_token = pulse_fields[2]
        if not gate_delay_token.endswith("u"):
            raise ValueError("V_GATE delay must be specified in microseconds")
        gate_delay_us = float(gate_delay_token[:-1])
    except (ValueError, IndexError) as exc:
        raise ValueError("TX template contains an invalid gate delay or pulse width") from exc

    if pulse_us <= 0.0 or gate_delay_us < 0.0:
        raise ValueError("TX pulse width and gate delay must be positive/non-negative")
    return gate_delay_us + pulse_us


def build_rx_appendix(
    switch_name: str,
    switch: dict[str, float | str],
    node_cap: str,
    holdoff_us: float,
    q_stress: float,
    q_polarity: float,
    tx_off_us: float,
) -> tuple[
    str,
    list[tuple[float, str, str, str, str, str, str, str]],
    list[tuple[float, int, float, str, str]],
]:
    t_enable_us = tx_off_us + holdoff_us
    qinj_c = float(switch["qinj_c"]) * q_stress * q_polarity
    q_current_a = qinj_c / (Q_PULSE_US * 1e-6)
    lines = [
        "",
        "* ---- RX path: single PI coil, limiter, clamp, isolation switch, AFE, ADC1/ADC2 ----",
        "* Every RX protection/AFE element below is a behavioural placeholder.",
        ".param RX_SERIES=" + str(RX_SERIES_OHM),
        ".param RX_CLAMP=" + str(RX_CLAMP_LEVEL_V),
        ".param RX_CLAMP_NEG=" + str(-RX_CLAMP_LEVEL_V),
        ".param RX_CLAMP_R=" + str(RX_CLAMP_DYNAMIC_OHM),
        ".param T_RX_ENABLE=" + spice_us(t_enable_us),
        ".param C_RX_SWITCH_ON=" + str(switch["c_on"]),
        ".param C_RX_SWITCH_OFF=" + str(switch["c_off"]),
        ".param C_RX_EXT_CAP=" + node_cap,
        ".param RX_SWITCH_RON=" + str(switch["ron_ohm"]),
        ".param Q_RX_INJECT_A=" + f"{q_current_a:.12g}",
        "V_RX_BIAS RX_BIAS 0 1.65",
        "* Level-shift the actual TX coil differential voltage around AFE mid-bias.",
        "E_RX_RAW RX_RAW RX_BIAS DRAIN VCOIL 1",
        "V_RX_LIMIT_SENSE RX_RAW RX_RAW_SENSE 0",
        "R_RX_LIMIT RX_RAW_SENSE RX_PROTECTED {RX_SERIES}",
        "* Symmetric clamp references at 1.65V +/- 0.35V.",
        "V_RX_CLAMP_HI RX_CLAMP_HI RX_BIAS {RX_CLAMP}",
        "V_RX_CLAMP_LO RX_CLAMP_LO RX_BIAS {RX_CLAMP_NEG}",
        "V_RX_CLAMP_HI_SENSE RX_PROTECTED RX_CLAMP_HI_D 0",
        "D_RX_CLAMP_HI RX_CLAMP_HI_D RX_CLAMP_HI D_RX_CLAMP",
        "V_RX_CLAMP_LO_SENSE RX_CLAMP_LO_D RX_PROTECTED 0",
        "D_RX_CLAMP_LO RX_CLAMP_LO RX_CLAMP_LO_D D_RX_CLAMP",
        ".model D_RX_CLAMP D(Is=1p N=0.01 Rs={RX_CLAMP_R} Cjo=1p Tt=0)",
        "V_RX_SWITCH_CTRL RX_SWITCH_CTRL 0 PULSE(0 5 {T_RX_ENABLE} 1n 1n 550u 1m)",
        "S_RX_ISOLATE RX_PROTECTED AFE_IN RX_SWITCH_CTRL 0 SW_RX",
        ".model SW_RX SW(Ron={RX_SWITCH_RON} Roff=1G Vt=2.5 Vh=0.1)",
        "* Switch ON/OFF capacitance are explicit lumped surrogates.",
        "C_RX_SWITCH_OFF RX_PROTECTED AFE_IN {C_RX_SWITCH_OFF}",
        "C_RX_SWITCH_ON AFE_IN RX_BIAS {C_RX_SWITCH_ON}",
        "C_RX_NODE AFE_IN RX_BIAS {C_RX_EXT_CAP}",
        "R_AFE_INPUT_BIAS AFE_IN RX_BIAS 1Meg",
        "* Charge injection uses a 20ns current impulse at switch turn-on.",
        "I_RX_CHARGE RX_BIAS AFE_IN PULSE(0 {Q_RX_INJECT_A} {T_RX_ENABLE} 1n 1n 20n 1m)",
        "* First-order AFE bandwidth surrogate; this is not an OPA365 model.",
        f"R_AFE_BW AFE_IN AFE_BW {AFE_BW_R_OHM}",
        f"C_AFE_BW AFE_BW RX_BIAS {AFE_BW_C}",
        "* Both ADC paths intentionally share one ideal buffer node in this first topology screen.",
        "E_AFE_BUFFER1 AFE_BUF1_RAW RX_BIAS AFE_BW RX_BIAS 1",
        "E_AFE_BUFFER2 AFE_BUF2_RAW RX_BIAS AFE_BW RX_BIAS 1",
        f"R_AFE_OUT1 AFE_BUF1_RAW ADC1_IN {ADC_BUFFER_R_OHM}",
        f"R_AFE_OUT2 AFE_BUF2_RAW ADC2_IN {ADC_BUFFER_R_OHM}",
        "C_ADC_PIN1 ADC1_IN RX_BIAS 5p",
        "C_ADC_PIN2 ADC2_IN RX_BIAS 5p",
        f".model SW_ADC SW(Ron={ADC_SAMPLE_SWITCH_R_OHM} Roff=1G Vt=2.5 Vh=0.1)",
    ]

    diagnostic_measurements: list[tuple[float, str, str, str, str, str, str, str]] = []
    window_measurements: list[tuple[float, int, float, str, str]] = []
    sample_width = spice_us(ADC_SAMPLE_US)

    # Sparse diagnostic samples trace the coil/protected/AFE tail.
    for idx, delay in enumerate(SAMPLE_DELAYS_US):
        t_sample = t_enable_us + delay
        t_measure = t_sample + ADC_SAMPLE_US - 0.001
        for adc in (1, 2):
            ctrl = f"ADC{adc}_DIAG_CTRL_{idx}"
            hold = f"ADC{adc}_DIAG_HOLD_{idx}"
            lines.extend([
                f"V_{ctrl} {ctrl} 0 PULSE(0 5 {spice_us(t_sample)} 1n 1n {sample_width} 1m)",
                f"S_ADC{adc}_DIAG_{idx} ADC{adc}_IN {hold} {ctrl} 0 SW_ADC",
                f"C_{hold} {hold} RX_BIAS {ADC_SAMPLE_CAP_F:.12g} IC=0",
                f"R_{hold} {hold} RX_BIAS 1G",
                f".meas tran ADC{adc}_DIAG_{idx} FIND V({hold}) AT={spice_us(t_measure)}",
            ])
        lines.extend([
            f".meas tran TX_CURRENT_DIAG_{idx} FIND I(L_TX) AT={spice_us(t_measure)}",
            f".meas tran COIL_DIFF_DIAG_{idx} FIND V(COIL_DIFF) AT={spice_us(t_measure)}",
            f".meas tran RX_PROTECTED_DIAG_{idx} FIND V(RX_PROTECTED) AT={spice_us(t_measure)}",
            f".meas tran AFE_INPUT_DIAG_{idx} FIND V(AFE_IN) AT={spice_us(t_measure)}",
            f".meas tran AFE_BW_DIAG_{idx} FIND V(AFE_BW) AT={spice_us(t_measure)}",
        ])
        diagnostic_measurements.append((
            delay,
            f"adc1_diag_{idx}",
            f"adc2_diag_{idx}",
            f"tx_current_diag_{idx}",
            f"coil_diff_diag_{idx}",
            f"rx_protected_diag_{idx}",
            f"afe_input_diag_{idx}",
            f"afe_bw_diag_{idx}",
        ))

    # Reuse the diagnostic pair as window 1 at each candidate start. This
    # avoids putting two sample capacitors on each ADC pin at the same instant.
    # Windows 2..5 are then acquired at the 25-cycle ADC pair cadence.
    for start_idx, start_delay in enumerate(SAMPLE_DELAYS_US):
        diagnostic = diagnostic_measurements[start_idx]
        window_measurements.append((
            start_delay,
            1,
            start_delay,
            diagnostic[1],
            diagnostic[2],
        ))
        for window_idx in range(1, TOTAL_WINDOW_COUNT):
            actual_delay = start_delay + window_idx * ADC_PAIR_PERIOD_US
            t_sample = t_enable_us + actual_delay
            t_measure = t_sample + ADC_SAMPLE_US - 0.001
            for adc in (1, 2):
                ctrl = f"ADC{adc}_WIN_CTRL_{start_idx}_{window_idx}"
                hold = f"ADC{adc}_WIN_HOLD_{start_idx}_{window_idx}"
                lines.extend([
                    f"V_{ctrl} {ctrl} 0 PULSE(0 5 {spice_us(t_sample)} 1n 1n {sample_width} 1m)",
                    f"S_ADC{adc}_WIN_{start_idx}_{window_idx} ADC{adc}_IN {hold} {ctrl} 0 SW_ADC",
                    f"C_{hold} {hold} RX_BIAS {ADC_SAMPLE_CAP_F:.12g} IC=0",
                    f"R_{hold} {hold} RX_BIAS 1G",
                    f".meas tran ADC{adc}_WIN_{start_idx}_{window_idx} FIND V({hold}) AT={spice_us(t_measure)}",
                ])
            window_measurements.append((
                start_delay,
                window_idx + 1,
                actual_delay,
                f"adc1_win_{start_idx}_{window_idx}",
                f"adc2_win_{start_idx}_{window_idx}",
            ))

    lines.extend([
        ".meas tran RX_PROTECTED_MAX MAX V(RX_PROTECTED)",
        ".meas tran RX_PROTECTED_MIN MIN V(RX_PROTECTED)",
        ".meas tran AFE_INPUT_MAX MAX V(AFE_IN)",
        ".meas tran AFE_INPUT_MIN MIN V(AFE_IN)",
        ".meas tran RX_CLAMP_HI_CURRENT_PEAK MAX par('abs(I(V_RX_CLAMP_HI_SENSE))')",
        ".meas tran RX_CLAMP_LO_CURRENT_PEAK MAX par('abs(I(V_RX_CLAMP_LO_SENSE))')",
        ".meas tran RX_LIMIT_CURRENT_PEAK MAX par('abs(I(V_RX_LIMIT_SENSE))')",
        ".meas tran TX_CURRENT_PEAK MAX I(L_TX)",
        ".meas tran RX_AFE_BW_MAX MAX V(AFE_BW)",
        ".meas tran RX_AFE_BW_MIN MIN V(AFE_BW)",
        "* ---- end RX path ----",
        "",
    ])
    return "\n".join(lines), diagnostic_measurements, window_measurements


def parse_measure(log: str, measure_name: str) -> float:
    match = re.search(
        rf"^\s*{re.escape(measure_name)}\s*=\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)",
        log,
        re.IGNORECASE | re.MULTILINE,
    )
    if not match:
        raise RuntimeError(f"Missing ngspice measurement {measure_name}; log tail:\n{log[-2500:]}")
    value = float(match.group(1))
    if not math.isfinite(value):
        raise RuntimeError(f"Non-finite ngspice measurement {measure_name}")
    return value


def build_deck(
    tx_template: str,
    switch_name: str,
    switch: dict[str, float | str],
    node_cap: str,
    holdoff_us: float,
    q_stress: float,
    q_polarity: float,
) -> tuple[
    str,
    list[tuple[float, str, str, str, str, str, str, str]],
    list[tuple[float, int, float, str, str]],
]:
    deck = replace_exactly_once(
        tx_template,
        ".tran 20n 150u 0 20n",
        ".tran 10n 650u 0 10n",
    )
    appendix, diagnostic_measurements, window_measurements = build_rx_appendix(
        switch_name, switch, node_cap, holdoff_us, q_stress, q_polarity,
        extract_tx_off_us(tx_template),
    )
    end = deck.rfind(".end")
    if end < 0:
        raise ValueError("TX template has no .end directive")
    deck = deck[:end] + appendix + deck[end:]
    return deck, diagnostic_measurements, window_measurements


def run_case(
    deck: str,
    diagnostic_measurements: list[tuple[float, str, str, str, str, str, str, str]],
    window_measurements: list[tuple[float, int, float, str, str]],
) -> tuple[list[dict[str, float]], list[dict[str, float]], dict[str, float]]:
    with tempfile.TemporaryDirectory(prefix="islam2-rx-integrated-") as tmp:
        tmp_path = Path(tmp)
        cir = tmp_path / "integrated_rx.cir"
        log_path = tmp_path / "integrated_rx.log"
        cir.write_text(deck, encoding="utf-8")
        process = subprocess.run(
            ["ngspice", "-b", "-o", str(log_path), str(cir)],
            text=True,
            capture_output=True,
            check=False,
        )
        log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
        if process.returncode != 0 or re.search(r"(?im)^\s*(?:Error:|Warning from checkvalid:)", log):
            error_lines = [line for line in log.splitlines() if re.search(r"(?i)error:|warning from checkvalid:", line)]
            raise RuntimeError(
                f"ngspice failed with exit code {process.returncode}; "
                f"diagnostics={error_lines[-20:]!r}; "
                f"log head:\n{log[:3500]}\nlog tail:\n{log[-5000:]}\n"
                f"stderr:\n{process.stderr}"
            )

        diagnostic_rows: list[dict[str, float]] = []
        for idx, (delay, m1, m2, m_tx, m_coil, m_protected, m_afe_in, m_afe_bw) in enumerate(diagnostic_measurements):
            v1 = parse_measure(log, m1)
            v2 = parse_measure(log, m2)
            e1 = v1 - BIAS_V
            e2 = v2 - BIAS_V
            diagnostic_rows.append({
                "sample_index": float(idx + 1),
                "sample_delay_after_switch_us": delay,
                "adc1_voltage_v": v1,
                "adc2_voltage_v": v2,
                "adc1_baseline_error_mv": e1 * 1000.0,
                "adc2_baseline_error_mv": e2 * 1000.0,
                "adc_pair_difference_mv": abs(v1 - v2) * 1000.0,
                "tx_coil_current_at_sample_a": parse_measure(log, m_tx),
                "coil_differential_voltage_at_sample_v": parse_measure(log, m_coil),
                "rx_protected_voltage_at_sample_v": parse_measure(log, m_protected),
                "afe_input_voltage_at_sample_v": parse_measure(log, m_afe_in),
                "afe_buffer_input_voltage_at_sample_v": parse_measure(log, m_afe_bw),
                "within_half_lsb": 1.0 if max(abs(e1), abs(e2)) <= HALF_LSB_V else 0.0,
            })

        window_rows: list[dict[str, float]] = []
        for start_delay, window_index, actual_delay, m1, m2 in window_measurements:
            v1 = parse_measure(log, m1)
            v2 = parse_measure(log, m2)
            e1 = v1 - BIAS_V
            e2 = v2 - BIAS_V
            window_rows.append({
                "candidate_start_delay_us": start_delay,
                "window_index": float(window_index),
                "sample_delay_after_switch_us": actual_delay,
                "adc1_voltage_v": v1,
                "adc2_voltage_v": v2,
                "adc1_baseline_error_mv": e1 * 1000.0,
                "adc2_baseline_error_mv": e2 * 1000.0,
                "adc_pair_difference_mv": abs(v1 - v2) * 1000.0,
                "within_half_lsb": 1.0 if max(abs(e1), abs(e2)) <= HALF_LSB_V else 0.0,
            })

        metrics = {
            "rx_protected_max_v": parse_measure(log, "rx_protected_max"),
            "rx_protected_min_v": parse_measure(log, "rx_protected_min"),
            "afe_input_max_v": parse_measure(log, "afe_input_max"),
            "afe_input_min_v": parse_measure(log, "afe_input_min"),
            "rx_clamp_hi_current_peak_a": parse_measure(log, "rx_clamp_hi_current_peak"),
            "rx_clamp_lo_current_peak_a": parse_measure(log, "rx_clamp_lo_current_peak"),
            "rx_limit_current_peak_a": parse_measure(log, "rx_limit_current_peak"),
            "tx_current_peak_a": parse_measure(log, "tx_current_peak"),
            "rx_afe_bw_max_v": parse_measure(log, "rx_afe_bw_max"),
            "rx_afe_bw_min_v": parse_measure(log, "rx_afe_bw_min"),
        }
        metrics["rx_clamp_current_peak_a"] = max(
            metrics["rx_clamp_hi_current_peak_a"],
            metrics["rx_clamp_lo_current_peak_a"],
        )
        return diagnostic_rows, window_rows, metrics


def write_csv(path: Path, rows: list[dict[str, float | str]]) -> None:
    if not rows:
        raise ValueError("no integrated RX results were produced")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tx-template", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    tx_template = args.tx_template.read_text(encoding="utf-8")
    rows_out: list[dict[str, float | str]] = []
    if any(
        (right - left) <= WINDOW_SEQUENCE_SPAN_US
        for left, right in zip(SAMPLE_DELAYS_US, SAMPLE_DELAYS_US[1:])
    ):
        raise ValueError("candidate RX window groups overlap in time")
    case_count = 0
    diagnostic_count = 0
    window_count = 0
    worst_clamp_current = 0.0
    worst_tx_current = 0.0
    single_ready_scenarios = 0
    four_ready_scenario_starts = 0
    five_ready_scenario_starts = 0
    grouped_results: list[tuple[str, float, int, int, int, float, float, float, float]] = []

    combinations = itertools.product(
        SWITCH_CANDIDATES.items(),
        NODE_CAPS,
        HOLDOFF_US,
        Q_STRESSES,
        Q_POLARITIES,
    )
    for (switch_name, switch), node_cap, holdoff, stress, polarity in combinations:
        deck, diagnostic_measures, window_measures = build_deck(
            tx_template, switch_name, switch, node_cap, holdoff, stress, polarity
        )
        diagnostic_rows, window_rows, metrics = run_case(deck, diagnostic_measures, window_measures)
        case_count += 1
        worst_clamp_current = max(worst_clamp_current, metrics["rx_clamp_current_peak_a"])
        worst_tx_current = max(worst_tx_current, metrics["tx_current_peak_a"])

        single_ready_delays = [
            float(row["sample_delay_after_switch_us"])
            for row in diagnostic_rows
            if row["within_half_lsb"] > 0.5
        ]
        first_single_ready = min(single_ready_delays) if single_ready_delays else ""
        if first_single_ready != "":
            single_ready_scenarios += 1

        by_start: dict[float, list[dict[str, float]]] = {}
        for row in window_rows:
            by_start.setdefault(float(row["candidate_start_delay_us"]), []).append(row)

        four_ready_delays: list[float] = []
        five_ready_delays: list[float] = []
        for start_delay, grouped in by_start.items():
            grouped.sort(key=lambda item: int(item["window_index"]))
            ready = [item["within_half_lsb"] > 0.5 for item in grouped]
            if len(ready) != TOTAL_WINDOW_COUNT:
                raise AssertionError(f"incomplete 5-window group at {start_delay}us")
            if all(ready[:ANALYSIS_WINDOW_COUNT]):
                four_ready_delays.append(start_delay)
            if all(ready):
                five_ready_delays.append(start_delay)

        first_four_ready = min(four_ready_delays) if four_ready_delays else ""
        first_five_ready = min(five_ready_delays) if five_ready_delays else ""
        four_ready_scenario_starts += len(four_ready_delays)
        five_ready_scenario_starts += len(five_ready_delays)

        scenario_fields = {
            "switch_candidate": switch_name,
            "node_capacitance": node_cap,
            "switch_enable_holdoff_after_tx_us": holdoff,
            "charge_injection_stress_multiplier": stress,
            "charge_injection_polarity": polarity,
            "first_single_sample_ready_delay_us": first_single_ready,
            "first_four_analysis_windows_ready_start_us": first_four_ready,
            "first_five_windows_ready_start_us": first_five_ready,
            "four_analysis_windows_ready_at_this_start": "",
            "five_windows_ready_at_this_start": "",
            **metrics,
            "half_lsb_threshold_mv": HALF_LSB_V * 1000.0,
            "model_status": "integrated behavioral sensitivity; not vendor-model or hardware qualification",
        }

        for row in diagnostic_rows:
            rows_out.append({
                **scenario_fields,
                "sample_kind": "diagnostic_single_pair",
                "candidate_start_delay_us": row["sample_delay_after_switch_us"],
                "window_index": "",
                **row,
            })
            diagnostic_count += 1

        for row in window_rows:
            rows_out.append({
                **scenario_fields,
                "sample_kind": "consecutive_analysis_or_confirmation_window",
                **row,
                "four_analysis_windows_ready_at_this_start": (
                    "YES" if row["candidate_start_delay_us"] in four_ready_delays else "NO"
                ),
                "five_windows_ready_at_this_start": (
                    "YES" if row["candidate_start_delay_us"] in five_ready_delays else "NO"
                ),
            })
            window_count += 1

    expected_diagnostic = 144 * len(SAMPLE_DELAYS_US)
    expected_window = 144 * len(SAMPLE_DELAYS_US) * TOTAL_WINDOW_COUNT
    if case_count != 144 or diagnostic_count != expected_diagnostic or window_count != expected_window:
        raise AssertionError(
            f"unexpected sweep size: {case_count} scenarios, "
            f"{diagnostic_count} diagnostics, {window_count} consecutive windows"
        )
    if worst_tx_current > 5.05:
        raise AssertionError(f"TX model peak unexpectedly high: {worst_tx_current:.4f} A")

    write_csv(args.out, rows_out)
    print(
        f"PASS: {case_count} integrated behavioral cases; "
        f"{diagnostic_count} diagnostic sample pairs + {window_count} consecutive-window pairs"
    )
    print(f"TX model peak current across cases: {worst_tx_current:.4f} A (ideal switch/clamp template only)")
    print(f"RX clamp peak current: {worst_clamp_current*1e3:.3f} mA")
    print(f"Single-sample baseline-ready scenarios: {single_ready_scenarios}/144")
    print(f"Four consecutive analysis-window ready start points: {four_ready_scenario_starts}/{case_count * len(SAMPLE_DELAYS_US)}")
    print(f"Five consecutive windows incl. confirmation ready start points: {five_ready_scenario_starts}/{case_count * len(SAMPLE_DELAYS_US)}")
    print(f"Half-LSB threshold: {HALF_LSB_V*1e3:.6f} mV")
    print(f"ADC pair cadence: {ADC_PAIR_PERIOD_US:.6f} us (25 cycles at 52 MHz)")
    print("NOTE: dual ADCs share the same ideal signal source in this screen; zero channel mismatch is by construction.")
    print("NOTE: protection, AFE and switch are behavioural surrogates; no physical circuit is approved.")


if __name__ == "__main__":
    main()
