#!/usr/bin/env python3
"""Run behavioural ngspice fault-cutoff cases for feasible INA310A screen rows.

This is an explicit behavioural comparator/latch/RC delay approximation, not TI's
vendor macromodel and not a hardware qualification.
"""
from __future__ import annotations
import csv
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

if len(sys.argv) != 3:
    raise SystemExit("usage: run_tx_protection_spice.py comparison.csv output.csv")

source_csv, output_csv = map(Path, sys.argv[1:])
rows = list(csv.DictReader(source_csv.open(newline="", encoding="utf-8")))
candidates = [r for r in rows
              if r["architecture"].startswith("TI INA310A")
              and r["valid_5V_output_headroom"] == "YES"]
if not candidates:
    raise SystemExit("No feasible INA310A candidate rows in comparison CSV.")

L = 171.42e-6
RCOIL = 0.3817
VBAT = 12.0
RCLAMP = 47.0
RSW_ON = 0.05
RSHUNT = 0.015
R_LATCH = 100.0
C_LATCH = 1e-9
R_DELAY = 10_000.0
DELAYS_US = (1.20, 1.35, 1.50, 1.60, 1.80, 2.00, 2.50)
rows_out = []

def measure(log: str, name: str) -> float:
    m = re.search(rf"^\s*{name}\s*=\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)", log, re.I | re.M)
    if not m:
        raise RuntimeError(f"Missing ngspice measurement {name}. Log:\n{log[-2500:]}")
    value = float(m.group(1))
    if not math.isfinite(value):
        raise RuntimeError(f"Non-finite ngspice measurement {name}")
    return value

for row in candidates:
    # Use the worst-case late trip threshold from the analytical tolerance sweep.
    trip = float(row["trip_high_A"])
    shunt = float(row["shunt_ohm"])
    gain = float(row["gain_vv"])
    divider = float(row["divider_ratio"])
    comparator_trip_v = trip * shunt * gain * divider
    for delay_us in DELAYS_US:
        delay_rc = delay_us * 1e-6 / math.log(2)
        c_delay = delay_rc / R_DELAY
        deck = f"""ISLAM2 TX current-limit behavioural cutoff — NOT vendor model
.param VBAT={VBAT}
.param LCOIL={L}
.param RCOIL={RCOIL}
.param RSHUNT={shunt}
.param GAIN={gain}
.param DIVIDER={divider}
.param VCOMP_TRIP={comparator_trip_v}
.param RCLAMP={RCLAMP}
V_BAT VBAT 0 {{VBAT}}
R_COIL VBAT N_TX {{RCOIL}}
L_COIL N_TX DRAIN {{LCOIL}} IC=0
B_GATE GATE 0 V = 5 - V(DELAY)
S_TX DRAIN N_SW GATE 0 SW_TX
R_SHUNT N_SW 0 {{RSHUNT}}
D_FLY DRAIN N_FLY D_FAST
R_FLY N_FLY VBAT {{RCLAMP}}
.model D_FAST D(Is=1n Rs=0.1 N=1.5 Cjo=50p Tt=75n Bv=1200 Ibv=1m)
.model SW_TX SW(Ron={RSW_ON} Roff=1Meg Vt=2.5 Vh=0.1)
* Explicit idealized shunt-differential -> amplifier -> divider -> comparator path.
* Comparator threshold is mapped from the conservative analytical late-trip current.
B_AMP VAMP 0 V = V(N_SW) * {{GAIN}}
B_DIV VCOMP 0 V = V(VAMP) * {{DIVIDER}}
* Behavioural latch: once the sensed comparator input crosses VCOMP_TRIP, fault remains set.
B_LATCH_DRV LATCH_DRV 0 V = (V(VCOMP) > {{VCOMP_TRIP}} || V(LATCH) > 2.5) ? 5 : 0
R_LATCH LATCH_DRV LATCH {R_LATCH}
C_LATCH LATCH 0 {C_LATCH} IC=0
* RC is calibrated so the 50% gate threshold adds the requested total delay.
R_DELAY LATCH_DRV DELAY {R_DELAY}
C_DELAY DELAY 0 {c_delay} IC=0
.tran 20n 250u 0 20n UIC
.meas tran I_PEAK MAX I(L_COIL)
.meas tran T_TRIP WHEN V(VCOMP)={comparator_trip_v} RISE=1
.meas tran VCOMP_PEAK MAX V(VCOMP)
.meas tran T_LATCH WHEN V(LATCH)=2.5 RISE=1
.meas tran T_GATE WHEN V(DELAY)=2.5 RISE=1
.meas tran VSHUNT_PEAK MAX V(N_SW)
.end
"""
        with tempfile.TemporaryDirectory(prefix="islam2-tx-trip-") as td:
            td = Path(td)
            cir = td / "case.cir"
            log_path = td / "case.log"
            cir.write_text(deck)
            proc = subprocess.run(["ngspice", "-b", "-o", str(log_path), str(cir)],
                                  capture_output=True, text=True)
            log = log_path.read_text(errors="replace") if log_path.exists() else ""
            if proc.returncode != 0 or re.search(r"(?im)^\s*(?:Error:|Warning from checkvalid:)", log):
                raise SystemExit(f"ngspice failure for {row['variant']} / {shunt} ohm / {delay_us} us:\n{log}\n{proc.stderr}")
            i_peak = measure(log, "i_peak")
            t_trip = measure(log, "t_trip")
            t_gate = measure(log, "t_gate")
            t_latch = measure(log, "t_latch")
            measured_delay_us = (t_gate - t_trip) * 1e6
            delay_error_us = measured_delay_us - delay_us
            if abs(delay_error_us) > 0.04:
                raise SystemExit(f"Measured trip-to-gate delay {measured_delay_us:.4f} us differs from requested {delay_us:.4f} us for {row['variant']} / {shunt} ohm.")
            rows_out.append({
                "variant": row["variant"],
                "shunt_ohm": shunt,
                "trip_threshold_high_A": trip,
                "amplifier_gain_vv": gain,
                "divider_ratio": divider,
                "mapped_comparator_trip_v": comparator_trip_v,
                "requested_total_delay_us": delay_us,
                "ngspice_peak_current_A": i_peak,
                "ngspice_trip_time_us": t_trip * 1e6,
                "ngspice_latch_time_us": t_latch * 1e6,
                "ngspice_gate_off_time_us": t_gate * 1e6,
                "measured_trip_to_gate_delay_us": measured_delay_us,
                "delay_error_us": delay_error_us,
                "below_5A_ceiling": "YES" if i_peak <= 5.0 else "NO",
                "model_boundary": "ideal shunt-to-gain-to-divider comparator/latch + RC delay; not vendor macro-model"
            })

output_csv.parent.mkdir(parents=True, exist_ok=True)
with output_csv.open("w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows_out[0]))
    writer.writeheader()
    writer.writerows(rows_out)
if any(r["below_5A_ceiling"] != "YES" for r in rows_out):
    print("WARNING: at least one behavioural SPICE case exceeds 5 A.")
else:
    print("PASS: all behavioural SPICE fault-cutoff cases stayed at or below 5 A under stated assumptions.")
print(f"Generated {len(rows_out)} behavioural SPICE cases: {output_csv}")
for item in rows_out:
    print(item)
