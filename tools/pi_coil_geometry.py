#!/usr/bin/env python3
"""First-order square planar spiral geometry and copper estimates.

Mohan square-spiral inductance expression. Analytical aid only; not an
EM solver, measurement, or manufacturing approval.
"""
from __future__ import annotations
from dataclasses import dataclass
import argparse
import math

COPPER_RESISTIVITY_OHM_MM2_PER_M_20C = 0.017241
MU0_H_PER_M = 4.0 * math.pi * 1e-7

@dataclass(frozen=True)
class CoilEstimate:
    turns: int
    outer_side_mm: float
    pitch_mm: float
    copper_diameter_mm: float
    wire_outer_diameter_mm: float
    inner_centerline_side_mm: float
    copper_length_m: float
    copper_resistance_ohm_20c: float
    inductance_uH_mohan: float
    bare_gap_mm: float
    enamel_gap_mm: float
    clearance_pass: bool


def estimate_square_spiral(*, turns: int, outer_side_mm: float, pitch_mm: float,
                            copper_diameter_mm: float, wire_outer_diameter_mm: float,
                            min_clearance_mm: float = 0.25,
                            lead_length_m: float = 0.0,
                            copper_temp_c: float = 20.0) -> CoilEstimate:
    vals = (outer_side_mm, pitch_mm, copper_diameter_mm, wire_outer_diameter_mm,
            min_clearance_mm, lead_length_m, copper_temp_c)
    if turns < 2 or any(not math.isfinite(v) for v in vals):
        raise ValueError("invalid turns or non-finite geometry input")
    if min(vals[:4]) <= 0 or min_clearance_mm < 0 or lead_length_m < 0:
        raise ValueError("dimensions must be positive; clearance/lead length non-negative")
    if wire_outer_diameter_mm < copper_diameter_mm:
        raise ValueError("enamelled wire outer diameter cannot be smaller than bare copper")
    inner = outer_side_mm - 2.0 * (turns - 1) * pitch_mm
    if inner <= 0:
        raise ValueError("turn count and pitch leave no positive inner opening")
    bare_gap = pitch_mm - copper_diameter_mm
    enamel_gap = pitch_mm - wire_outer_diameter_mm
    dout, din = outer_side_mm / 1000.0, inner / 1000.0
    davg = (dout + din) / 2.0
    rho = (dout - din) / (dout + din)
    c1, c2, c3, c4 = 1.27, 2.07, 0.18, 0.13
    inductance_h = (MU0_H_PER_M * turns * turns * davg * c1 / 2.0) * (
        math.log(c2 / rho) + c3 * rho + c4 * rho * rho
    )
    copper_length_m = sum(4.0 * (outer_side_mm - 2.0 * i * pitch_mm)
                          for i in range(turns)) / 1000.0
    copper_length_m += 2.0 * lead_length_m
    area_mm2 = math.pi * copper_diameter_mm ** 2 / 4.0
    alpha_cu = 0.00393
    rho_cu = COPPER_RESISTIVITY_OHM_MM2_PER_M_20C * (
        1.0 + alpha_cu * (copper_temp_c - 20.0)
    )
    resistance = rho_cu * copper_length_m / area_mm2
    return CoilEstimate(
        turns, outer_side_mm, pitch_mm, copper_diameter_mm, wire_outer_diameter_mm,
        inner, copper_length_m, resistance, inductance_h * 1e6,
        bare_gap, enamel_gap, enamel_gap >= min_clearance_mm,
    )


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--turns', type=int, default=13)
    p.add_argument('--outer-side-mm', type=float, default=350.0)
    p.add_argument('--pitch-mm', type=float, required=True)
    p.add_argument('--copper-diameter-mm', type=float, default=1.0)
    p.add_argument('--wire-outer-diameter-mm', type=float, required=True,
                   help='Manufacturer maximum enamelled diameter; do not assume copper diameter.')
    p.add_argument('--min-clearance-mm', type=float, default=0.25)
    p.add_argument('--lead-length-m', type=float, default=0.0,
                   help='One lead length; model adds two leads.')
    p.add_argument('--temperature-c', type=float, default=20.0)
    a = p.parse_args()
    r = estimate_square_spiral(
        turns=a.turns, outer_side_mm=a.outer_side_mm, pitch_mm=a.pitch_mm,
        copper_diameter_mm=a.copper_diameter_mm,
        wire_outer_diameter_mm=a.wire_outer_diameter_mm,
        min_clearance_mm=a.min_clearance_mm, lead_length_m=a.lead_length_m,
        copper_temp_c=a.temperature_c,
    )
    for key, value in r.__dict__.items():
        print(f'{key}={value}')
    if not r.clearance_pass:
        raise SystemExit('REJECTED: enamelled-wire clearance is below the required minimum')

if __name__ == '__main__':
    main()
