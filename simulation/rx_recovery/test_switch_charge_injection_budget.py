import csv
import tempfile
import unittest
from pathlib import Path

from switch_charge_injection_budget import (
    HALF_LSB_V,
    build_rows,
    settling_after_charge_injection_us,
    validate_rows,
    write_csv,
)


class SwitchChargeInjectionBudgetTests(unittest.TestCase):
    def test_charge_injection_step_is_q_over_c(self):
        delta_v, tau_us, settle_us = settling_after_charge_injection_us(
            1e-12, 100e-12, 1_000.0
        )
        self.assertAlmostEqual(delta_v, 0.01, places=12)
        self.assertAlmostEqual(tau_us, 0.1, places=12)
        self.assertGreater(settle_us, 0.0)

    def test_no_wait_if_injected_step_is_below_half_lsb(self):
        delta_v, tau_us, settle_us = settling_after_charge_injection_us(
            1e-12, 10e-9, 100_000.0
        )
        self.assertLessEqual(delta_v, HALF_LSB_V)
        self.assertGreater(tau_us, 0.0)
        self.assertEqual(settle_us, 0.0)

    def test_zero_source_resistance_has_no_rc_wait(self):
        _, _, settle_us = settling_after_charge_injection_us(
            1e-12, 100e-12, 0.0
        )
        self.assertEqual(settle_us, 0.0)

    def test_higher_source_resistance_increases_recovery_time(self):
        low_r = settling_after_charge_injection_us(1e-12, 100e-12, 100.0)[2]
        high_r = settling_after_charge_injection_us(1e-12, 100e-12, 10_000.0)[2]
        self.assertGreater(high_r, low_r)

    def test_larger_capacitance_reduces_step_and_can_reduce_wait(self):
        small_c = settling_after_charge_injection_us(1e-12, 100e-12, 10_000.0)
        large_c = settling_after_charge_injection_us(1e-12, 10e-9, 10_000.0)
        self.assertGreater(small_c[0], large_c[0])
        self.assertGreater(small_c[2], large_c[2])

    def test_full_candidate_sweep_and_csv(self):
        rows = build_rows()
        self.assertEqual(len(rows), 72)
        validate_rows(rows)
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "switch_budget.csv"
            write_csv(output, rows)
            with output.open(newline="", encoding="utf-8") as handle:
                parsed = list(csv.DictReader(handle))
            self.assertEqual(len(parsed), 72)
            self.assertIn("switch_candidate", parsed[0])

    def test_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            settling_after_charge_injection_us(-1e-12, 100e-12, 100.0)
        with self.assertRaises(ValueError):
            settling_after_charge_injection_us(1e-12, 0.0, 100.0)
        with self.assertRaises(ValueError):
            settling_after_charge_injection_us(1e-12, 100e-12, 100.0, 0.0)


if __name__ == "__main__":
    unittest.main()
