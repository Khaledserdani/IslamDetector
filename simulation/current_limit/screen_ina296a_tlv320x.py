#!/usr/bin/env python3
"""First-order current-trip candidate screen for ISLAM 2 (Rev B, 2026-12-13).

This is a sensitivity calculator, not a circuit simulation, vendor macro-model,
maximum timing proof, hardware test, or TX safety approval.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class Plant:
    voltage_v: float = 12.0
    inductance_h: float = 171.42e-6
    coil_resistance_ohm: float = 0.3817

    def current_a(self, time_s: float) -> float:
        if time_s < 0:
            raise ValueError("time_s must be non-negative")
        asymptote = self.voltage_v / self.coil_resistance_ohm
        return asymptote * (1.0 - math.exp(-self.coil_resistance_ohm * time_s / self.inductance_h))

    def time_to_current_s(self, current_a: float) -> float:
        asymptote = self.voltage_v / self.coil_resistance_ohm
        if current_a < 0 or current_a >= asymptote:
            raise ValueError("current_a must be in [0, V/R)")
        return -self.inductance_h / self.coil_resistance_ohm * math.log(1.0 - current_a / asymptote)

    def slope_a_per_us(self, current_a: float) -> float:
        return (self.voltage_v - self.coil_resistance_ohm * current_a) / self.inductance_h / 1e6


@dataclass(frozen=True)
class ScreenInputs:
    shunt_ohm: float = 0.020
    gain_vv: float = 20.0
    trip_current_a: float = 4.60
    ceiling_current_a: float = 5.00
    comparator_supply_v: float = 5.0
    comparator_midpoint_v: float = 2.5
    comparator_offset_max_v: float = 4e-3
    comparator_hysteresis_typ_v: float = 1.2e-3
    comparator_delay_max_s: float = 55e-9
    comparator_overdrive_test_v: float = 20e-3
    comparator_load_test_f: float = 15e-12
    amp_offset_max_v: float = 15e-6
    amp_offset_drift_max_v_per_c: float = 150e-9
    amp_gain_error_max: float = 0.0001
    amp_gain_drift_max_per_c: float = 1e-6
    amp_nonlinearity_typical: float = 0.00001
    amp_reference_vcm_test_v: float = 48.0
    amp_cmrr_min_db: float = 150.0
    amp_settling_0p5_typ_s: float = 1.5e-6
    temp_reference_c: float = 25.0
    temp_min_c: float = -40.0
    temp_max_c: float = 125.0


def normalized_gain_shunt_sweep(inputs: ScreenInputs, plant: Plant) -> list[dict[str, float | str]]:
    """Compare INA296A1-A5 at equal output sensitivity and comparator midpoint.

    The minimum 0.5V INA reference is used because the published A2-A5
    reference-rejection maximum is specified for both references from
    0.5V to 4.5V. This is a design-space comparison, not a selected shunt.
    """
    profiles = (
        ("INA296A1", 10.0, 20e-6, 250e-9, 0.0001, 1e-6),
        ("INA296A2", 20.0, 15e-6, 150e-9, 0.0001, 1e-6),
        ("INA296A3", 50.0, 10e-6, 100e-9, 0.0001, 1e-6),
        ("INA296A4", 100.0, 10e-6, 100e-9, 0.00015, 2e-6),
        ("INA296A5", 200.0, 8e-6, 100e-9, 0.00015, 2e-6),
    )
    ref_min_for_published_rejection_v = 0.5
    sensitivity_v_per_a = (
        inputs.comparator_midpoint_v - ref_min_for_published_rejection_v
    ) / inputs.trip_current_a
    slope_a_per_us = plant.slope_a_per_us(inputs.trip_current_a)
    overdrive_time_us = 0.100 / (sensitivity_v_per_a * slope_a_per_us)
    max_temp_delta_c = max(
        abs(inputs.temp_min_c - inputs.temp_reference_c),
        abs(inputs.temp_max_c - inputs.temp_reference_c),
    )
    cmrr_error_v = inputs.amp_reference_vcm_test_v / (
        10.0 ** (inputs.amp_cmrr_min_db / 20.0)
    )
    comparator_offset_a = 6e-3 / sensitivity_v_per_a
    comparator_hysteresis_window_a = 4e-3 / sensitivity_v_per_a
    rows: list[dict[str, float | str]] = []
    for name, gain, vos_max, vos_drift, gain_error, gain_drift in profiles:
        shunt = sensitivity_v_per_a / gain
        amplifier_offset_a = (
            vos_max + vos_drift * max_temp_delta_c + cmrr_error_v
        ) / shunt
        amplifier_gain_error_a = inputs.trip_current_a * (
            gain_error + gain_drift * max_temp_delta_c
        )
        partial_max_error_a = (
            amplifier_offset_a
            + amplifier_gain_error_a
            + comparator_offset_a
            + comparator_hysteresis_window_a
        )
        late_threshold = inputs.trip_current_a + partial_max_error_a
        late_threshold_time_s = plant.time_to_current_s(late_threshold)
        current_after_overdrive_a = plant.current_a(
            late_threshold_time_s + (overdrive_time_us + 0.050) * 1e-6
        )
        output_at_ceiling = ref_min_for_published_rejection_v + (
            sensitivity_v_per_a * inputs.ceiling_current_a
        )
        shunt_power_w = inputs.ceiling_current_a**2 * shunt
        rows.append({
            "variant": name,
            "gain_vv": gain,
            "shunt_ohm_analytical": shunt,
            "output_sensitivity_v_per_a": sensitivity_v_per_a,
            "ina_reference_each_v": ref_min_for_published_rejection_v,
            "output_at_trip_v": inputs.comparator_midpoint_v,
            "output_at_ceiling_v": output_at_ceiling,
            "shunt_drop_at_ceiling_v": inputs.ceiling_current_a * shunt,
            "shunt_power_at_ceiling_w": shunt_power_w,
            "shunt_constant_ceiling_energy_100us_j": shunt_power_w * 100e-6,
            "amplifier_offset_current_error_a": amplifier_offset_a,
            "amplifier_gain_current_error_a": amplifier_gain_error_a,
            "comparator_offset_current_error_a": comparator_offset_a,
            "comparator_hysteresis_full_window_current_a": comparator_hysteresis_window_a,
            "partial_max_threshold_error_a_excludes_reference_shunt_dynamic_and_typical_nonlin": partial_max_error_a,
            "time_to_100mV_comparator_overdrive_us": overdrive_time_us,
            "rl_current_after_100mV_overdrive_plus_50ns_at_partial_late_threshold_a": current_after_overdrive_a,
        })
    return rows


def calculate(inputs: ScreenInputs, plant: Plant) -> dict[str, object]:
    if inputs.shunt_ohm <= 0 or inputs.gain_vv <= 0:
        raise ValueError("shunt_ohm and gain_vv must be positive")
    if not 0 < inputs.trip_current_a < inputs.ceiling_current_a:
        raise ValueError("trip_current_a must be positive and below ceiling_current_a")
    if inputs.comparator_supply_v <= 0:
        raise ValueError("comparator_supply_v must be positive")

    volts_per_amp = inputs.shunt_ohm * inputs.gain_vv
    reference_v = inputs.comparator_midpoint_v - volts_per_amp * inputs.trip_current_a
    output_at_ceiling_v = reference_v + volts_per_amp * inputs.ceiling_current_a
    shunt_voltage_at_ceiling_v = inputs.shunt_ohm * inputs.ceiling_current_a
    shunt_power_at_ceiling_w = inputs.shunt_ohm * inputs.ceiling_current_a**2

    max_temp_delta_c = max(
        abs(inputs.temp_min_c - inputs.temp_reference_c),
        abs(inputs.temp_max_c - inputs.temp_reference_c),
    )
    amp_offset_bound_v = (
        inputs.amp_offset_max_v
        + inputs.amp_offset_drift_max_v_per_c * max_temp_delta_c
    )
    # First-order CMRR conversion from the datasheet's 48 V characterization
    # common-mode to a near-ground low-side node; switching transients excluded.
    cmrr_ratio = 10.0 ** (inputs.amp_cmrr_min_db / 20.0)
    cm_offset_increment_v = inputs.amp_reference_vcm_test_v / cmrr_ratio
    amp_total_offset_bound_v = amp_offset_bound_v + cm_offset_increment_v
    amp_offset_current_error_a = amp_total_offset_bound_v / inputs.shunt_ohm

    total_gain_error = (
        inputs.amp_gain_error_max
        + inputs.amp_gain_drift_max_per_c * max_temp_delta_c
    )
    amp_gain_current_error_a = inputs.trip_current_a * total_gain_error
    amp_nonlinearity_typical_error_a = inputs.trip_current_a * inputs.amp_nonlinearity_typical
    comparator_offset_current_error_a = inputs.comparator_offset_max_v / volts_per_amp
    comparator_hysteresis_typ_current_a = inputs.comparator_hysteresis_typ_v / volts_per_amp
    known_static_error_a = (
        amp_offset_current_error_a
        + amp_gain_current_error_a
        + comparator_offset_current_error_a
    )
    # TLV3211 Rev C: VIO max +/-6mV and VHYS max 4mV at VS=5V,
    # VCM=VS/2 across -40..125C. Use the full hysteresis window as a
    # conservative threshold-window contribution; not a final trip bound.
    tlv3211_offset_current_error_a = 6e-3 / volts_per_amp
    tlv3211_hysteresis_window_current_a = 4e-3 / volts_per_amp
    tlv3211_static_partial_error_a = (
        amp_offset_current_error_a
        + amp_gain_current_error_a
        + tlv3211_offset_current_error_a
        + tlv3211_hysteresis_window_current_a
    )

    trip_time_s = plant.time_to_current_s(inputs.trip_current_a)
    slope_at_trip_a_per_us = plant.slope_a_per_us(inputs.trip_current_a)
    comparator_input_slope_v_per_us = volts_per_amp * slope_at_trip_a_per_us
    ramp_time_to_test_overdrive_us = (
        inputs.comparator_overdrive_test_v / comparator_input_slope_v_per_us
    )
    # TLV3211 full-temperature tPD max is 50ns only after 100mV overdrive.
    tlv3211_ramp_to_100mV_overdrive_us = 0.100 / comparator_input_slope_v_per_us
    comparator_test_delay_us = inputs.comparator_delay_max_s * 1e6
    detector_reference_delay_us = ramp_time_to_test_overdrive_us + comparator_test_delay_us
    combined_reference_delay_us = inputs.amp_settling_0p5_typ_s * 1e6 + detector_reference_delay_us

    def current_after(delay_us: float) -> float:
        return plant.current_a(trip_time_s + delay_us * 1e-6)

    tlv3211_50ns_after_overdrive_current_a = current_after(
        tlv3211_ramp_to_100mV_overdrive_us + 0.050
    )
    # Illustrative late-side threshold corner: add only listed maximum terms,
    # then model the 100mV overdrive ramp and 50ns comparator tPD.
    # References, shunt errors, INA dynamics and downstream delays are excluded.
    tlv3211_late_threshold_current_a = inputs.trip_current_a + tlv3211_static_partial_error_a
    tlv3211_late_threshold_time_s = plant.time_to_current_s(tlv3211_late_threshold_current_a)
    tlv3211_partial_corner_current_a = plant.current_a(
        tlv3211_late_threshold_time_s
        + (tlv3211_ramp_to_100mV_overdrive_us + 0.050) * 1e-6
    )
    gain_shunt_options = normalized_gain_shunt_sweep(inputs, plant)
    scenarios = {
        "comparator_overdrive_ramp_plus_55ns_test_delay_only": {
            "delay_us": detector_reference_delay_us,
            "current_a": current_after(detector_reference_delay_us),
            "classification": "sensitivity_only; comparator 55ns applies to 20mV step test; ramp behaviour not guaranteed",
        },
        "INA296A2_1p5us_typical_settling_plus_comparator_reference": {
            "delay_us": combined_reference_delay_us,
            "current_a": current_after(combined_reference_delay_us),
            "classification": "typical_reference_only; 1.5us is typical at 48V common-mode and 4V output step, not maximum",
        },
        "5us_total_delay_sensitivity": {
            "delay_us": 5.0,
            "current_a": current_after(5.0),
            "classification": "assumed_total_delay_sensitivity; not a specification",
        },
        "INA240_9p6us_typical_settling_reference_plus_comparator": {
            "delay_us": 9.6 + detector_reference_delay_us,
            "current_a": current_after(9.6 + detector_reference_delay_us),
            "classification": "comparison_marker_only; INA240 9.6us is typical at 0.5% settling, different test step/conditions",
        },
    }

    return {
        "candidate": "INA296A2 gain 20 + external comparator alternatives (TLV3201, TLV3511, TLV3211)",
        "status": "CANDIDATE ONLY — NOT SELECTED / NOT FOR TX",
        "plant": asdict(plant),
        "inputs": asdict(inputs),
        "scaling": {
            "output_sensitivity_v_per_a": volts_per_amp,
            "INA296_reference_voltage_for_midpoint_trip_v": reference_v,
            "output_voltage_at_trip_v": inputs.comparator_midpoint_v,
            "output_voltage_at_ceiling_v": output_at_ceiling_v,
            "shunt_voltage_at_ceiling_v": shunt_voltage_at_ceiling_v,
            "shunt_instantaneous_power_at_ceiling_w": shunt_power_at_ceiling_w,
            "shunt_energy_100us_constant_ceiling_upper_bound_j": shunt_power_at_ceiling_w * 100e-6,
        },
        "static_error_sensitivity": {
            "INA296A2_offset_including_temp_drift_and_48V_to_low_CM_CMRR_increment_v": amp_total_offset_bound_v,
            "INA296A2_offset_equivalent_current_a": amp_offset_current_error_a,
            "INA296A2_gain_error_plus_temp_drift_fraction": total_gain_error,
            "INA296A2_gain_error_equivalent_current_a": amp_gain_current_error_a,
            "INA296A2_nonlinearity_typical_equivalent_current_a_NOT_A_MAX": amp_nonlinearity_typical_error_a,
            "TLV3201_offset_equivalent_current_a": comparator_offset_current_error_a,
            "TLV3201_hysteresis_typical_equivalent_current_a_NOT_A_MAX": comparator_hysteresis_typ_current_a,
            "sum_of_published_max_terms_excluding_unknowns_a": known_static_error_a,
            "TLV3211_offset_max_equivalent_current_a": tlv3211_offset_current_error_a,
            "TLV3211_hysteresis_max_window_equivalent_current_a": tlv3211_hysteresis_window_current_a,
            "TLV3211_partial_max_error_including_full_hysteresis_window_a": tlv3211_static_partial_error_a,
            "excluded_unknowns": [
                "TLV3201 hysteresis maximum is not specified in the electrical-characteristics table",
                "external 0.66V amplifier reference and 2.5V comparator threshold tolerance/drift/noise",
                "shunt tolerance, TCR, self-heating, pulse rating and Kelvin parasitics",
                "INA296A2 dynamic settling maximum at this low-side waveform is not published by the cited settling row",
                "comparator delay at a slowly rising ramp below the 20mV overdrive test condition",
                "latch, permission logic, gate driver, MOSFET gate discharge and board propagation maxima",
                "switch-node coupling, shunt ESL, ground bounce and fault-sense recovery",
            ],
        },
        "normalized_gain_shunt_trade_study": gain_shunt_options,
        "dynamic_sensitivity": {
            "time_to_ideal_trip_current_us": trip_time_s * 1e6,
            "coil_current_slope_at_trip_a_per_us": slope_at_trip_a_per_us,
            "comparator_input_slope_v_per_us": comparator_input_slope_v_per_us,
            "time_to_20mV_overdrive_on_ideal_ramp_us": ramp_time_to_test_overdrive_us,
            "TLV3211_time_to_100mV_overdrive_us": tlv3211_ramp_to_100mV_overdrive_us,
            "TLV3211_comparator_50ns_max_after_100mV_overdrive_sensitivity_current_a": tlv3211_50ns_after_overdrive_current_a,
            "TLV3211_partial_late_threshold_corner_current_a": tlv3211_partial_corner_current_a,
            "scenarios": scenarios,
        },
        "closure_result": "INCOMPLETE — NO SAFETY PASS. The result is a first-order sensitivity screen only.",
    }


def render_markdown(result: dict[str, object]) -> str:
    scaling = result["scaling"]
    errors = result["static_error_sensitivity"]
    dynamics = result["dynamic_sensitivity"]
    scenarios = dynamics["scenarios"]
    lines = [
        "# INA296 current-trip candidate screen — A1–A5 gain/shunt and external comparator alternatives",
        "",
        "**Candidate only — not selected, not qualified, and not permission to energize TX.**",
        "",
        "## Proposed signal scaling (illustrative only)",
        f"- Output sensitivity: {scaling['output_sensitivity_v_per_a']:.3f} V/A.",
        f"- INA296A2 common output reference needed to place the ideal {result['inputs']['trip_current_a']:.2f} A crossing at comparator midpoint: {scaling['INA296_reference_voltage_for_midpoint_trip_v']:.3f} V.",
        f"- Ideal output at trip: {scaling['output_voltage_at_trip_v']:.3f} V; at the {result['inputs']['ceiling_current_a']:.2f} A ceiling: {scaling['output_voltage_at_ceiling_v']:.3f} V.",
        f"- Shunt drop at ceiling: {scaling['shunt_voltage_at_ceiling_v']*1e3:.1f} mV; instantaneous loss: {scaling['shunt_instantaneous_power_at_ceiling_w']:.3f} W.",
        f"- Constant-ceiling 100 µs pulse-energy upper bound: {scaling['shunt_energy_100us_constant_ceiling_upper_bound_j']*1e6:.1f} µJ (resistor pulse rating and thermal corners still unknown).",
        "",
        "## Partial static error sensitivity",
        f"- INA296A2 offset plus temperature-drift and first-order CMRR shift: ±{errors['INA296A2_offset_equivalent_current_a']*1e3:.3f} mA equivalent.",
        f"- INA296A2 gain error plus temperature drift: ±{errors['INA296A2_gain_error_equivalent_current_a']*1e3:.3f} mA equivalent.",
        f"- INA296A2 nonlinearity typical-only reference: {errors['INA296A2_nonlinearity_typical_equivalent_current_a_NOT_A_MAX']*1e3:.3f} mA; excluded from the guaranteed maximum error sum.",
        f"- TLV3201 offset at VCM = VCC/2: ±{errors['TLV3201_offset_equivalent_current_a']*1e3:.3f} mA equivalent.",
        f"- Sum of the listed published maximum terms only: ±{errors['sum_of_published_max_terms_excluding_unknowns_a']*1e3:.3f} mA.",
        f"- TLV3201 hysteresis typical-only sensitivity: {errors['TLV3201_hysteresis_typical_equivalent_current_a_NOT_A_MAX']*1e3:.3f} mA; no maximum is specified in the cited table, so it is excluded from a worst-case pass.",
        f"- TLV3211 maximum offset contribution: {errors['TLV3211_offset_max_equivalent_current_a']*1e3:.3f} mA; maximum 4mV hysteresis-window contribution: {errors['TLV3211_hysteresis_max_window_equivalent_current_a']*1e3:.3f} mA; partial sum of available maximum terms (nonlinearity TYP excluded): {errors['TLV3211_partial_max_error_including_full_hysteresis_window_a']*1e3:.3f} mA.",
        f"- TLV3211 needs 100mV overdrive for its 50ns full-temperature maximum propagation row; ideal ramp takes {dynamics['TLV3211_time_to_100mV_overdrive_us']:.3f} µs. At nominal threshold the simplified RL current is {dynamics['TLV3211_comparator_50ns_max_after_100mV_overdrive_sensitivity_current_a']:.4f} A after 50ns tPD; applying only partial late-side static errors raises this illustrative corner to {dynamics['TLV3211_partial_late_threshold_corner_current_a']:.4f} A, before unbounded reference/shunt/INA/latch/driver/MOSFET effects.",
        "- This is not a complete current threshold bound: external references, shunt tolerance/TCR, dynamic recovery and remaining shutdown stages are unknown.",
        "",
        "## Normalized INA296 gain/shunt trade study",
        "| Variant | Gain | Analytical shunt (mΩ) | 5A shunt loss (W) | Partial maximum threshold error (mA) | 100mV OD + 50ns RL current (A) |",
        "|---|---:|---:|---:|---:|---:|",
        *[f"| {row['variant']} | {row['gain_vv']:.0f} | {row['shunt_ohm_analytical']*1e3:.3f} | {row['shunt_power_at_ceiling_w']:.3f} | {row['partial_max_threshold_error_a_excludes_reference_shunt_dynamic_and_typical_nonlin']*1e3:.3f} | {row['rl_current_after_100mV_overdrive_plus_50ns_at_partial_late_threshold_a']:.4f} |" for row in result["normalized_gain_shunt_trade_study"]],
        "All rows hold output sensitivity constant by using REF1=REF2=0.5V and an analytical shunt derived for each gain. The 0.5V reference is the lower limit of the INA296A2-A5 published reference-rejection range; actual external reference accuracy remains unknown.",
        "The ±0.001% nonlinearity value is TYP in TI's table and is excluded from partial maximum errors.",
        "",
        "## RL timing sensitivity",
        f"- Ideal 12 V / 171.42 µH / 0.3817 Ω plant reaches 4.60 A at {dynamics['time_to_ideal_trip_current_us']:.3f} µs.",
        f"- Current slope at this point: {dynamics['coil_current_slope_at_trip_a_per_us']*1e3:.3f} mA/µs.",
        f"- Comparator input slope: {dynamics['comparator_input_slope_v_per_us']*1e3:.3f} mV/µs.",
        f"- Ideal ramp needs {dynamics['time_to_20mV_overdrive_on_ideal_ramp_us']:.3f} µs to develop 20 mV overdrive; the TLV3201 55 ns maximum is specified for a 20 mV step and 15 pF load, not for this slow-ramp waveform.",
        "",
        "| Scenario | Delay sensitivity (µs) | Ideal RL current (A) | Status |",
        "|---|---:|---:|---|",
    ]
    for name, item in scenarios.items():
        lines.append(f"| {name} | {item['delay_us']:.3f} | {item['current_a']:.4f} | {item['classification']} |")
    lines.extend([
        "",
        "The 1.5 µs INA296A2 settling number is typical and was measured for a 4 V output step at 48 V common-mode. It is not a guaranteed maximum for the low-side PI waveform. These scenarios are not safety calculations.",
        "",
        "## Remaining blockers",
        "1. Establish maximum INA296A2 response / recovery on the actual low-side shunt waveform, including common-mode transients.",
        "2. Compare TLV3201 with TLV3211: TLV3211 Rev C provides a maximum 4mV hysteresis window and POR-low startup, but its guaranteed 50ns full-temperature delay requires 100mV overdrive. Model the slow-ramp requirement.",
        "3. Specify the 0.66 V amplifier reference and 2.5 V comparator threshold with tracking/tolerance/noise.",
        "4. Select and bound shunt TCR, pulse energy, self-heating, Kelvin layout and parasitic inductance.",
        "5. Close comparator/latch/permission/driver/MOSFET VGS-off timing maximum.",
        "6. Inject sensor open/short, comparator rail loss, latch reset, limiter faults and brownout; verify dominant-off behaviour.",
        "",
        "**Conclusion: INA296A2 + TLV3201 is the strongest new two-stage candidate identified in this screen, but remains unselected and unqualified. TX remains disabled.**",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default="artifacts/islam2-ina296-screen")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    result = calculate(ScreenInputs(), Plant())
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "screen.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (out_dir / "README.md").write_text(render_markdown(result), encoding="utf-8")
    if args.self_test:
        assert abs(result["scaling"]["INA296_reference_voltage_for_midpoint_trip_v"] - 0.66) < 1e-12
        assert abs(result["scaling"]["output_voltage_at_ceiling_v"] - 2.66) < 1e-12
        assert abs(result["dynamic_sensitivity"]["time_to_ideal_trip_current_us"] - 71.045623) < 1e-5
        assert 4.73 < result["dynamic_sensitivity"]["scenarios"]["INA296A2_1p5us_typical_settling_plus_comparator_reference"]["current_a"] < 4.75
        partial_error = result["static_error_sensitivity"]["sum_of_published_max_terms_excluding_unknowns_a"]
        assert 0.0124 < partial_error < 0.0127
        assert result["static_error_sensitivity"]["TLV3201_hysteresis_typical_equivalent_current_a_NOT_A_MAX"] > 0
        assert result["closure_result"].startswith("INCOMPLETE — NO SAFETY PASS")
        trade = result["normalized_gain_shunt_trade_study"]
        assert len(trade) == 5
        a3 = next(row for row in trade if row["variant"] == "INA296A3")
        assert abs(a3["shunt_ohm_analytical"] - 8.6956521739e-3) < 1e-10
        assert abs(a3["shunt_power_at_ceiling_w"] - 0.2173913043) < 1e-9
        assert abs(a3["time_to_100mV_comparator_overdrive_us"] - 3.8486828619) < 1e-8
        print("SELF-TEST PASS: scaling, RL timing, A1-A5 gain/shunt sweep, typical-vs-max classification and fail-closed state")
    print(f"Wrote {out_dir / 'screen.json'}")
    print(f"Wrote {out_dir / 'README.md'}")


if __name__ == "__main__":
    main()
