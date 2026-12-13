#!/usr/bin/env python3
"""Integrated ISLAM 2 single-coil TX -> RX protection -> AFE -> dual ADC screen.

The deck reuses the project TX first-order transient template and appends a
parameterized receive path. The analog clamp, switch, RC input and unity-gain
buffer are behavioral surrogates, not vendor macromodels or a selected circuit.

For each hardware-screening scenario, one ngspice run samples ADC1/ADC2
simultaneously at ten post-enable delays. A sample is "baseline-ready" only
when both ADC hold values are within half an ideal 12-bit LSB of 1.65 V.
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

TX_OFF_US = 10.0 + 77.8
ADC_CLOCK_HZ = 52e6
ADC_SAMPLE_CYCLES = 12.5
ADC_SAMPLE_US = ADC_SAMPLE_CYCLES / ADC_CLOCK_HZ * 1e6
VREF_V = 3.3
BIAS_V = 1.65
HALF_LSB_V = VREF_V / (2 ** 13)
SAMPLE_DELAYS_US = (0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 200.0, 500.0)
HOLDOFF_US = (0.0, 2.0, 5.0, 10.0)
NODE_CAPS = ("100p", "1n", "10n")
Q_STRESSES = (1.0, 2.0, 5.0)
Q_POLARITIES = (-1.0, 1.0)
Q_PULSE_US = 0.020
RX_SERIES_OHM = 10_000.0
RX_CLAMP_LEVEL_V = 0.35
RX_CLAMP_DYNAMIC_OHM = 1.0
AFE_BW_R_OHM = 1_000.0
AFE_BW_C = "100p"  # 0.1us first-order surrogate; not an op-amp model.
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


def build_rx_appendix(
    switch_name: str,
    switch: dict[str, float | str],
    node_cap: str,
    holdoff_us: float,
    q_stress: float,
    q_polarity: float,
) -> tuple[str, list[tuple[float, str, str, str, str, str, str, str]]]:
    t_enable_us = TX_OFF_US + holdoff_us
    qinj_c = float(switch["qinj_c"]) * q_stress * q_polarity
    q_current_a = qinj_c / (Q_PULSE_US * 1e-6)
    lines = [
        "",
        "* ---- RX path: single PI coil, series limiter, clamp, switch, AFE, ADC1/ADC2 ----",
        "* All RX protection/AFE parts below are explicit behavioral placeholders.",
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
        "* Symmetric behavioral clamp at 1.65V +/- 0.35V, dynamic resistance 1 ohm.",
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
        "* Off-state feedthrough and ON capacitance are explicit capacitive surrogates.",
        "C_RX_SWITCH_OFF RX_PROTECTED AFE_IN {C_RX_SWITCH_OFF}",
        "C_RX_SWITCH_ON AFE_IN RX_BIAS {C_RX_SWITCH_ON}",
        "C_RX_NODE AFE_IN RX_BIAS {C_RX_EXT_CAP}",
        "R_AFE_INPUT_BIAS AFE_IN RX_BIAS 1Meg",
        "* Typical charge injection represented by a 20ns current impulse at switch turn-on.",
        "I_RX_CHARGE RX_BIAS AFE_IN PULSE(0 {Q_RX_INJECT_A} {T_RX_ENABLE} 1n 1n 20n 1m)",
        "* First-order AFE bandwidth/settling surrogate; NOT an op-amp macromodel.",
        f"R_AFE_BW AFE_IN AFE_BW {AFE_BW_R_OHM}",
        f"C_AFE_BW AFE_BW RX_BIAS {AFE_BW_C}",
        "* Two unity-gain buffered ADC drive paths share the same protected AFE signal.",
        "E_AFE_BUFFER1 AFE_BUF1_RAW RX_BIAS AFE_BW RX_BIAS 1",
        "E_AFE_BUFFER2 AFE_BUF2_RAW RX_BIAS AFE_BW RX_BIAS 1",
        f"R_AFE_OUT1 AFE_BUF1_RAW ADC1_IN {ADC_BUFFER_R_OHM}",
        f"R_AFE_OUT2 AFE_BUF2_RAW ADC2_IN {ADC_BUFFER_R_OHM}",
        "C_ADC_PIN1 ADC1_IN RX_BIAS 5p",
        "C_ADC_PIN2 ADC2_IN RX_BIAS 5p",
        f".model SW_ADC SW(Ron={ADC_SAMPLE_SWITCH_R_OHM} Roff=1G Vt=2.5 Vh=0.1)",
    ]
    measurements: list[tuple[float, str, str, str, str, str, str, str]] = []
    sample_width = spice_us(ADC_SAMPLE_US)
    for idx, delay in enumerate(SAMPLE_DELAYS_US):
        t_sample = t_enable_us + delay
        t_measure = t_sample + ADC_SAMPLE_US - 0.001
        for adc in (1, 2):
            ctrl = f"ADC{adc}_CTRL_{idx}"
            hold = f"ADC{adc}_HOLD_{idx}"
            lines.extend([
                f"V_{ctrl} {ctrl} 0 PULSE(0 5 {spice_us(t_sample)} 1n 1n {sample_width} 1m)",
                f"S_ADC{adc}_{idx} ADC{adc}_IN {hold} {ctrl} 0 SW_ADC",
                f"C_{hold} {hold} RX_BIAS {ADC_SAMPLE_CAP_F:.12g} IC=0",
                f"R_{hold} {hold} RX_BIAS 1G",
                f".meas tran ADC{adc}_SAMPLE_{idx} FIND V({hold}) AT={spice_us(t_measure)}",
            ])
        lines.extend([
            f".meas tran TX_CURRENT_AT_{idx} FIND I(L_TX) AT={spice_us(t_measure)}",
            f".meas tran COIL_DIFF_AT_{idx} FIND V(COIL_DIFF) AT={spice_us(t_measure)}",
            f".meas tran RX_PROTECTED_AT_{idx} FIND V(RX_PROTECTED) AT={spice_us(t_measure)}",
            f".meas tran AFE_INPUT_AT_{idx} FIND V(AFE_IN) AT={spice_us(t_measure)}",
            f".meas tran AFE_BW_AT_{idx} FIND V(AFE_BW) AT={spice_us(t_measure)}",
        ])
        measurements.append((
            delay,
            f"adc1_sample_{idx}",
            f"adc2_sample_{idx}",
            f"tx_current_at_{idx}",
            f"coil_diff_at_{idx}",
            f"rx_protected_at_{idx}",
            f"afe_input_at_{idx}",
            f"afe_bw_at_{idx}",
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
    return "\n".join(lines), measurements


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
) -> tuple[str, list[tuple[float, str, str, str, str, str, str, str]]]:
    # The TX template has a 10us gate delay and a 77.8us pulse width.
    deck = replace_exactly_once(
        tx_template,
        ".tran 20n 150u 0 20n",
        ".tran 10n 650u 0 10n",
    )
    appendix, measurements = build_rx_appendix(
        switch_name, switch, node_cap, holdoff_us, q_stress, q_polarity
    )
    end = deck.rfind(".end")
    if end < 0:
        raise ValueError("TX template has no .end directive")
    deck = deck[:end] + appendix + deck[end:]
    return deck, measurements


def run_case(deck: str, measurements: list[tuple[float, str, str, str, str, str, str, str]]) -> tuple[list[dict[str, float]], dict[str, float]]:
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
            raise RuntimeError(f"ngspice failed; log tail:\n{log[-5000:]}\n{process.stderr}")
        rows = []
        for idx, (delay, m1, m2, m_tx, m_coil, m_protected, m_afe_in, m_afe_bw) in enumerate(measurements):
            v1 = parse_measure(log, m1)
            v2 = parse_measure(log, m2)
            e1 = v1 - BIAS_V
            e2 = v2 - BIAS_V
            tx_current = parse_measure(log, m_tx)
            coil_diff = parse_measure(log, m_coil)
            protected_v = parse_measure(log, m_protected)
            afe_input_v = parse_measure(log, m_afe_in)
            afe_bw_v = parse_measure(log, m_afe_bw)
            rows.append({
                "sample_index": float(idx + 1),
                "sample_delay_after_switch_us": delay,
                "adc1_voltage_v": v1,
                "adc2_voltage_v": v2,
                "adc1_baseline_error_mv": e1 * 1000.0,
                "adc2_baseline_error_mv": e2 * 1000.0,
                "adc_pair_difference_mv": abs(v1 - v2) * 1000.0,
                "tx_coil_current_at_sample_a": tx_current,
                "coil_differential_voltage_at_sample_v": coil_diff,
                "rx_protected_voltage_at_sample_v": protected_v,
                "afe_input_voltage_at_sample_v": afe_input_v,
                "afe_buffer_input_voltage_at_sample_v": afe_bw_v,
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
        return rows, metrics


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
    case_count = 0
    total_samples = 0
    worst_clamp_current = 0.0
    worst_tx_current = 0.0

    combinations = itertools.product(
        SWITCH_CANDIDATES.items(),
        NODE_CAPS,
        HOLDOFF_US,
        Q_STRESSES,
        Q_POLARITIES,
    )
    for (switch_name, switch), node_cap, holdoff, stress, polarity in combinations:
        deck, measures = build_deck(
            tx_template, switch_name, switch, node_cap, holdoff, stress, polarity
        )
        sample_rows, metrics = run_case(deck, measures)
        case_count += 1
        worst_clamp_current = max(worst_clamp_current, metrics["rx_clamp_current_peak_a"])
        worst_tx_current = max(worst_tx_current, metrics["tx_current_peak_a"])
        valid_delays = [
            row["sample_delay_after_switch_us"]
            for row in sample_rows
            if row["within_half_lsb"] > 0.5
        ]
        first_valid = min(valid_delays) if valid_delays else ""
        for row in sample_rows:
            rows_out.append({
                "switch_candidate": switch_name,
                "node_capacitance": node_cap,
                "switch_enable_holdoff_after_tx_us": holdoff,
                "charge_injection_stress_multiplier": stress,
                "charge_injection_polarity": polarity,
                "first_half_lsb_baseline_ready_delay_us": first_valid,
                **row,
                **metrics,
                "half_lsb_threshold_mv": HALF_LSB_V * 1000.0,
                "model_status": "integrated behavioral sensitivity model; not hardware or vendor-model qualification",
            })
            total_samples += 1

    if case_count != 144 or total_samples != 1440:
        raise AssertionError(f"unexpected sweep size: {case_count} cases, {total_samples} sample pairs")
    if worst_tx_current > 5.05:
        raise AssertionError(f"TX model peak unexpectedly high: {worst_tx_current:.4f} A")
    write_csv(args.out, rows_out)
    ready = [
        float(row["first_half_lsb_baseline_ready_delay_us"])
        for row in rows_out
        if row["first_half_lsb_baseline_ready_delay_us"] != ""
    ]
    print(f"PASS: {case_count} integrated behavioral cases; {total_samples} simultaneous ADC1/ADC2 sample pairs")
    print(f"TX model peak current across cases: {worst_tx_current:.4f} A (ideal switch/clamp template only)")
    print(f"RX clamp peak current: {worst_clamp_current*1e3:.3f} mA")
    if ready:
        print(f"First half-LSB baseline-ready sample delay: {min(ready):.3f}–{max(ready):.3f} us")
    else:
        print("WARNING: no tested sample delay reached half-LSB baseline")
    print(f"Half-LSB threshold: {HALF_LSB_V*1e3:.6f} mV")
    print("NOTE: switch/AFE/clamp are behavioral surrogates; no physical circuit is approved.")


if __name__ == "__main__":
    main()
