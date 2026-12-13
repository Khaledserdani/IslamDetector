import unittest

from screen_ina296a_tlv320x import Plant, ScreenInputs, calculate, normalized_gain_shunt_sweep


class ScreenTest(unittest.TestCase):
    def test_reference_centres_trip_at_comparator_midpoint(self):
        result = calculate(ScreenInputs(), Plant())
        self.assertAlmostEqual(result["scaling"]["INA296_reference_voltage_for_midpoint_trip_v"], 0.66, places=12)
        self.assertAlmostEqual(result["scaling"]["output_voltage_at_trip_v"], 2.5, places=12)

    def test_ceiling_output_and_shunt_energy(self):
        result = calculate(ScreenInputs(), Plant())
        self.assertAlmostEqual(result["scaling"]["output_voltage_at_ceiling_v"], 2.66, places=12)
        self.assertAlmostEqual(result["scaling"]["shunt_instantaneous_power_at_ceiling_w"], 0.5, places=12)
        self.assertAlmostEqual(result["scaling"]["shunt_energy_100us_constant_ceiling_upper_bound_j"], 50e-6, places=15)

    def test_rl_trip_and_current_rise(self):
        plant = Plant()
        t_trip = plant.time_to_current_s(4.6)
        self.assertAlmostEqual(t_trip * 1e6, 71.045623, places=5)
        self.assertGreater(plant.current_a(t_trip + 2.4e-6), 4.6)

    def test_ina296_gain_shunt_trade_study_keeps_equal_comparator_sensitivity(self):
        rows = normalized_gain_shunt_sweep(ScreenInputs(), Plant())
        self.assertEqual(len(rows), 5)
        sensitivities = [row["output_sensitivity_v_per_a"] for row in rows]
        self.assertTrue(all(abs(value - sensitivities[0]) < 1e-12 for value in sensitivities))
        for row in rows:
            self.assertAlmostEqual(row["output_at_trip_v"], 2.5, places=12)
            self.assertAlmostEqual(row["output_at_ceiling_v"], 2.6739130434782608, places=12)
            self.assertAlmostEqual(row["time_to_100mV_comparator_overdrive_us"], 3.8486828618786473, places=8)

    def test_ina296a3_reduces_shunt_loss_vs_a2_with_modest_error_penalty(self):
        rows = {row["variant"]: row for row in normalized_gain_shunt_sweep(ScreenInputs(), Plant())}
        a2 = rows["INA296A2"]
        a3 = rows["INA296A3"]
        self.assertAlmostEqual(a3["shunt_ohm_analytical"], 8.695652173913043e-3, places=12)
        self.assertAlmostEqual(a3["shunt_power_at_ceiling_w"], 0.21739130434782608, places=12)
        self.assertAlmostEqual(a2["shunt_power_at_ceiling_w"], 0.5434782608695653, places=12)
        self.assertLess(a3["shunt_power_at_ceiling_w"], a2["shunt_power_at_ceiling_w"] / 2)

    def test_ina296_nonlinearity_typical_term_is_not_in_partial_max_error(self):
        result = calculate(ScreenInputs(), Plant())
        typical = result["static_error_sensitivity"]["INA296A2_nonlinearity_typical_equivalent_current_a_NOT_A_MAX"]
        self.assertAlmostEqual(typical, 4.6 * 0.00001, places=12)
        self.assertTrue(result["closure_result"].startswith("INCOMPLETE"))

    def test_tlv3211_maximum_offset_and_hysteresis_are_in_budget(self):
        result = calculate(ScreenInputs(), Plant())
        errors = result["static_error_sensitivity"]
        self.assertAlmostEqual(errors["TLV3211_offset_max_equivalent_current_a"], 0.015, places=12)
        self.assertAlmostEqual(errors["TLV3211_hysteresis_max_window_equivalent_current_a"], 0.010, places=12)
        self.assertGreater(errors["TLV3211_partial_max_error_including_full_hysteresis_window_a"], 0.027)
        self.assertLess(errors["TLV3211_partial_max_error_including_full_hysteresis_window_a"], 0.028)

    def test_tlv3211_100mV_overdrive_requires_real_ramp_time(self):
        result = calculate(ScreenInputs(), Plant())
        dynamics = result["dynamic_sensitivity"]
        self.assertGreater(dynamics["TLV3211_time_to_100mV_overdrive_us"], 4.0)
        self.assertLess(dynamics["TLV3211_time_to_100mV_overdrive_us"], 4.3)
        current = dynamics["TLV3211_comparator_50ns_max_after_100mV_overdrive_sensitivity_current_a"]
        self.assertGreater(current, 4.84)
        self.assertLess(current, 4.87)
        partial_corner = dynamics["TLV3211_partial_late_threshold_corner_current_a"]
        self.assertGreater(partial_corner, 4.87)
        self.assertLess(partial_corner, 4.90)

    def test_unknown_terms_block_closure(self):
        result = calculate(ScreenInputs(), Plant())
        self.assertIn("hysteresis maximum is not specified", " ".join(result["static_error_sensitivity"]["excluded_unknowns"]))
        self.assertTrue(result["closure_result"].startswith("INCOMPLETE"))

    def test_invalid_shunt_rejected(self):
        with self.assertRaises(ValueError):
            calculate(ScreenInputs(shunt_ohm=0.0), Plant())


if __name__ == "__main__":
    unittest.main()
