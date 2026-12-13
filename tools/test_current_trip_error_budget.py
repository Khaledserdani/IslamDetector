import math
import unittest

from current_trip_error_budget import (
    amplifier_output_voltage_v,
    comp_input_range_current_a,
    amplified_shunt_trip_budget_ma,
    equivalent_current_error_a,
    ramp_overshoot_ma,
    resistor_divider_ratio,
    divider_ratio_tolerance_pct,
    shunt_pulse_energy_uj,
    shunt_voltage_mv,
)


class CurrentTripBudgetTests(unittest.TestCase):
    def test_five_amp_trip_voltage_for_candidate_shunts(self):
        self.assertAlmostEqual(shunt_voltage_mv(5.0, 10.0), 50.0)
        self.assertAlmostEqual(shunt_voltage_mv(5.0, 20.0), 100.0)
        self.assertAlmostEqual(shunt_voltage_mv(5.0, 30.0), 150.0)

    def test_stm32_internal_comparator_minus_nine_mv_direct_shunt_error(self):
        self.assertAlmostEqual(equivalent_current_error_a(9.0, 10.0), 0.9)
        self.assertAlmostEqual(equivalent_current_error_a(9.0, 20.0), 0.45)
        self.assertAlmostEqual(equivalent_current_error_a(9.0, 30.0), 0.3)

    def test_tlv3201_four_mv_reference_case(self):
        # Arithmetic only. The TI 4mV maximum is specified at VCM = VCC/2;
        # it must not be treated as guaranteed at the low-side shunt CM.
        self.assertAlmostEqual(equivalent_current_error_a(4.0, 20.0), 0.2)
        self.assertAlmostEqual(
            equivalent_current_error_a(4.0, 30.0), 0.1333333333, places=8
        )

    def test_ina293a1_gain20_reference_signal_level(self):
        b = amplified_shunt_trip_budget_ma()
        self.assertAlmostEqual(b["shunt_signal_mv"], 100.0)
        self.assertAlmostEqual(b["amplifier_output_v"], 2.0)

    def test_ina293_output_headroom_to_comp1_range(self):
        self.assertAlmostEqual(
            amplifier_output_voltage_v(5.0, 20.0, 20.0), 2.0
        )
        # COMP1 input is limited to VDDA=3.3V. The nominal ideal signal
        # reaches that boundary at 8.25A; output clamp/interface is still
        # required for fault cases above that current.
        self.assertAlmostEqual(comp_input_range_current_a(3.3, 20.0, 20.0), 8.25)
        self.assertAlmostEqual(comp_input_range_current_a(3.0, 20.0, 20.0), 7.5)

    def test_resistor_divider_for_comp1_overrange_interface(self):
        ratio = resistor_divider_ratio(10000.0, 12100.0)
        self.assertAlmostEqual(ratio, 0.5475113122171946, places=12)
        self.assertAlmostEqual(2.0 * ratio, 1.0950226244343892, places=12)
        # For a 5.25V maximum INA supply/output envelope, this DC divider
        # predicts a 2.877V PB1 maximum, leaving ~0.423V to a 3.3V COMP rail.
        self.assertAlmostEqual(5.25 * ratio, 2.874434389140272, places=9)
        self.assertAlmostEqual(
            divider_ratio_tolerance_pct(10000.0, 12100.0, 0.1),
            0.09050633770629316,
            places=10,
        )

    def test_divider_scaled_comp_threshold_and_budget(self):
        ratio = resistor_divider_ratio(10000.0, 12100.0)
        ratio_error = divider_ratio_tolerance_pct(10000.0, 12100.0, 0.1)
        b = amplified_shunt_trip_budget_ma(
            comp_input_divider_ratio=ratio,
            divider_ratio_error_pct=ratio_error,
        )
        self.assertAlmostEqual(b["comp_input_voltage_v"], 1.0950226244343892)
        self.assertAlmostEqual(b["comparator_offset_error_ma"], 41.095041322314046)
        self.assertAlmostEqual(b["dac_tue_error_ma"], 18.393776633522723)
        self.assertAlmostEqual(b["divider_ratio_error_ma"], 4.5253168853)
        self.assertGreater(b["total_conditional_sensitivity_budget_ma"], 160.0)
        self.assertLess(b["nominal_trip_estimate_before_dynamic_overshoot_ma"], 4840.0)
        self.assertLess(
            comp_input_range_current_a(3.3, 20.0, 20.0, ratio),
            15.1,
        )

    def test_amplified_comp_offset_is_referred_back_through_gain(self):
        b = amplified_shunt_trip_budget_ma()
        self.assertAlmostEqual(b["direct_shunt_comp_offset_error_ma"], 450.0)
        self.assertAlmostEqual(b["comparator_offset_error_ma"], 22.5)
        self.assertAlmostEqual(b["comparator_offset_improvement_factor"], 20.0)

    def test_reference_conditional_budget_is_additive_and_reproducible(self):
        b = amplified_shunt_trip_budget_ma()
        self.assertAlmostEqual(b["amplifier_offset_error_ma"], 10.0)
        self.assertAlmostEqual(b["amplifier_gain_error_pct"], 0.25)
        self.assertAlmostEqual(b["amplifier_gain_error_ma"], 12.5)
        self.assertAlmostEqual(b["dac_tue_error_ma"], 10.07080078125)
        self.assertAlmostEqual(b["shunt_tolerance_error_ma"], 50.0)
        self.assertAlmostEqual(b["shunt_tcr_error_ma"], 25.0)
        self.assertAlmostEqual(b["total_conditional_sensitivity_budget_ma"], 130.07080078125)
        self.assertAlmostEqual(
            b["nominal_trip_estimate_before_dynamic_overshoot_ma"],
            4869.92919921875,
        )

    def test_precision_shunt_sensitivity_reduces_budget(self):
        b = amplified_shunt_trip_budget_ma(shunt_tolerance_pct=0.5)
        self.assertAlmostEqual(b["shunt_tolerance_error_ma"], 25.0)
        self.assertAlmostEqual(
            b["total_conditional_sensitivity_budget_ma"], 105.07080078125
        )

    def test_invalid_and_nonfinite_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            shunt_voltage_mv(0.0, 20.0)
        with self.assertRaises(ValueError):
            equivalent_current_error_a(1.0, 0.0)
        with self.assertRaises(ValueError):
            shunt_pulse_energy_uj(5.0, 20.0, math.inf)
        with self.assertRaises(ValueError):
            equivalent_current_error_a(math.nan, 20.0)
        with self.assertRaises(ValueError):
            amplified_shunt_trip_budget_ma(amplifier_gain=0.0)
        with self.assertRaises(ValueError):
            amplified_shunt_trip_budget_ma(shunt_tcr_ppm_per_c=-1.0)
        with self.assertRaises(ValueError):
            amplifier_output_voltage_v(5.0, 0.0, 20.0)
        with self.assertRaises(ValueError):
            comp_input_range_current_a(3.3, 20.0, 0.0)
        with self.assertRaises(ValueError):
            comp_input_range_current_a(3.3, 20.0, 20.0, 1.1)
        with self.assertRaises(ValueError):
            resistor_divider_ratio(0.0, 10000.0)
        with self.assertRaises(ValueError):
            divider_ratio_tolerance_pct(10000.0, 12000.0, 100.0)

    def test_ramp_overshoot_latency_sensitivity(self):
        # First-order coil ramp at 5A for the 1.00mm/1.50mm candidate.
        ramp_a_per_us = 0.061794197
        self.assertAlmostEqual(ramp_overshoot_ma(ramp_a_per_us, 0.25), 15.44854925)
        self.assertAlmostEqual(ramp_overshoot_ma(ramp_a_per_us, 0.5), 30.8970985)
        self.assertAlmostEqual(ramp_overshoot_ma(ramp_a_per_us, 1.0), 61.794197)
        self.assertEqual(ramp_overshoot_ma(ramp_a_per_us, 0.0), 0.0)
        with self.assertRaises(ValueError):
            ramp_overshoot_ma(0.0, 1.0)

    def test_shunt_pulse_energy_matches_existing_20_mohm_budget(self):
        self.assertAlmostEqual(shunt_pulse_energy_uj(5.0, 20.0, 77.8), 38.9)
        self.assertAlmostEqual(shunt_pulse_energy_uj(5.0, 10.0, 77.8), 19.45)


if __name__ == "__main__":
    unittest.main()
