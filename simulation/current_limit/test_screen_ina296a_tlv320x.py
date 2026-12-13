import unittest

from screen_ina296a_tlv320x import Plant, ScreenInputs, calculate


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

    def test_unknown_terms_block_closure(self):
        result = calculate(ScreenInputs(), Plant())
        self.assertIn("hysteresis maximum is not specified", " ".join(result["static_error_sensitivity"]["excluded_unknowns"]))
        self.assertTrue(result["closure_result"].startswith("INCOMPLETE"))

    def test_invalid_shunt_rejected(self):
        with self.assertRaises(ValueError):
            calculate(ScreenInputs(shunt_ohm=0.0), Plant())


if __name__ == "__main__":
    unittest.main()
