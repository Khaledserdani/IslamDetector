import math
import unittest

from current_trip_error_budget import (
    equivalent_current_error_a,
    shunt_pulse_energy_uj,
    shunt_voltage_mv,
)


class CurrentTripBudgetTests(unittest.TestCase):
    def test_five_amp_trip_voltage_for_candidate_shunts(self):
        self.assertAlmostEqual(shunt_voltage_mv(5.0, 10.0), 50.0)
        self.assertAlmostEqual(shunt_voltage_mv(5.0, 20.0), 100.0)
        self.assertAlmostEqual(shunt_voltage_mv(5.0, 30.0), 150.0)

    def test_stm32_internal_comparator_minus_nine_mv_equivalent_error(self):
        self.assertAlmostEqual(equivalent_current_error_a(9.0, 10.0), 0.9)
        self.assertAlmostEqual(equivalent_current_error_a(9.0, 20.0), 0.45)
        self.assertAlmostEqual(equivalent_current_error_a(9.0, 30.0), 0.3)

    def test_tlv3201_four_mv_reference_case(self):
        # Arithmetic only. The TI 4mV maximum is specified at VCM = VCC/2;
        # it must not be treated as guaranteed at the low-side shunt CM.
        self.assertAlmostEqual(equivalent_current_error_a(4.0, 20.0), 0.2)
        self.assertAlmostEqual(equivalent_current_error_a(4.0, 30.0), 0.1333333333, places=8)

    def test_shunt_pulse_energy_matches_existing_20_mohm_budget(self):
        self.assertAlmostEqual(shunt_pulse_energy_uj(5.0, 20.0, 77.8), 38.9)
        self.assertAlmostEqual(shunt_pulse_energy_uj(5.0, 10.0, 77.8), 19.45)

    def test_invalid_and_nonfinite_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            shunt_voltage_mv(0.0, 20.0)
        with self.assertRaises(ValueError):
            equivalent_current_error_a(1.0, 0.0)
        with self.assertRaises(ValueError):
            shunt_pulse_energy_uj(5.0, 20.0, math.inf)
        with self.assertRaises(ValueError):
            equivalent_current_error_a(math.nan, 20.0)


if __name__ == "__main__":
    unittest.main()
