#!/usr/bin/env python3
"""Run a bounded ngspice sensitivity sweep for the ISLAM2 first-order TX deck.

This is a model sensitivity study, not a component qualification or hardware safety test.
"""
import csv
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

if len(sys.argv) != 3:
    raise SystemExit("usage: sweep_islam2_tx_clamp.py TEMPLATE.cir OUTPUT.csv")

template_path, output_path = map(Path, sys.argv[1:])
template = template_path.read_text()

def replace_param(deck, name, value):
    pattern = rf"(?m)^(\.param\s+{re.escape(name)}\s*=)[^\n]+$"
    updated, count = re.subn(pattern, rf"\g<1>{value}", deck, count=1, flags=re.I)
    if count != 1:
        raise SystemExit(f"FAIL: could not replace .param {name}")
    return updated

def measured(log, name):
    match = re.search(
        rf"^\s*{name}\s*=\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)",
        log, re.I | re.M
    )
    if not match:
        raise SystemExit(f"FAIL: missing {name} in ngspice output")
    value = float(match.group(1))
    if not math.isfinite(value):
        raise SystemExit(f"FAIL: non-finite {name}")
    return value

rows = []
for loop_inductance in ("10n", "25n", "50n", "100n", "200n"):
    for clamp_resistance in ("22", "47", "100"):
        for pulse_width in ("60u", "77.8u", "90u"):
            deck = replace_param(template, "L_LOOP", loop_inductance)
            deck = replace_param(deck, "RCLAMP", clamp_resistance)
            deck = replace_param(deck, "T_PULSE", pulse_width)
            with tempfile.TemporaryDirectory(prefix="islam2-spice-") as tmp:
                tmp = Path(tmp)
                netlist = tmp / "case.cir"
                log_path = tmp / "case.log"
                netlist.write_text(deck)
                result = subprocess.run(
                    ["ngspice", "-b", "-o", str(log_path), str(netlist)],
                    text=True, capture_output=True
                )
                log = log_path.read_text(errors="replace") if log_path.exists() else ""
                if result.returncode != 0 or re.search(r"(?im)^\s*(?:Error:|Warning from checkvalid:)", log):
                    raise SystemExit(
                        f"FAIL: ngspice case L_LOOP={loop_inductance}, "
                        f"RCLAMP={clamp_resistance}, T_PULSE={pulse_width}\n{log}\n{result.stderr}"
                    )
                rows.append({
                    "L_LOOP": loop_inductance,
                    "RCLAMP_OHM": clamp_resistance,
                    "T_PULSE": pulse_width,
                    "I_TX_PEAK_A": measured(log, "i_tx_peak"),
                    "VDS_PEAK_V": measured(log, "vds_peak"),
                    "V_COIL_PEAK_V": measured(log, "v_coil_peak"),
                    "V_COIL_MIN_V": measured(log, "v_coil_min"),
                    "E_TVS_STACK_J": measured(log, "e_tvs_stack"),
                    "P_TVS_STACK_PEAK_W": measured(log, "p_tvs_stack_peak"),
                    "E_RCLAMP_J": measured(log, "e_rclamp"),
                    "P_RCLAMP_PEAK_W": measured(log, "p_rclamp_peak"),
                    "V_TVS1_PEAK_V": measured(log, "v_tvs1_peak"),
                    "V_TVS2_PEAK_V": measured(log, "v_tvs2_peak"),
                    "V_TVS3_PEAK_V": measured(log, "v_tvs3_peak"),
                })

output_path.parent.mkdir(parents=True, exist_ok=True)
with output_path.open("w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

print(f"PASS: completed {len(rows)} ngspice sensitivity cases")
print("L_LOOP  RCLAMP  T_PULSE  I_PEAK_A  VDS_PEAK_V  E_TVS_uJ  E_RCLAMP_uJ")
for row in rows:
    print(
        f"{row['L_LOOP']:>6}  {row['RCLAMP_OHM']:>6}  {row['T_PULSE']:>7}  "
        f"{row['I_TX_PEAK_A']:>8.4f}  {row['VDS_PEAK_V']:>10.3f}  "
        f"{row['E_TVS_STACK_J']*1e6:>9.3f}  {row['E_RCLAMP_J']*1e6:>12.3f}"
    )
print("NOTE: all results are conditional on the idealized switch and generic clamp models.")
