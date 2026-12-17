import csv
import tempfile
import unittest
from pathlib import Path

from rx_recovery_budget import (
    adc_timing_us,
    build_rows,
    flyback_decay_time_us,
    validate_rows,
    write_csv,
)


class RxRecoveryBudgetTests(unittest.TestCase):
    def test_adc_pair_period_uses_sample_plus_12_bit_sar_cycles(self):
        sample, sar, total = adc_timing_us(52e6)
        self.assertAlmostEqual(sample, 12.5 / 52.0, places=9)
        self.assertAlmostEqual(sar, 12.5 / 52.0, places=9)
        self.assertAlmostEqual(total, 25.0 / 52.0, places=9)

    def test_flyback_first_order_decay(self):
        # tau = 100 uH / 10 ohm = 10 us; 1% residual = ln(100)*tau.
        actual = flyback_decay_time_us(100e-6, 0.0, 10.0, 5.0, 0.01)
        self.assertAlmostEqual(actual, 46.05170186, places=6)

    def test_higher_decay_resistance_reduces_first_order_decay_time(self):
        slow = flyback_decay_time_us(171.42e-6, 0.3817, 22.0, 5.0, 0.001)
        fast = flyback_decay_time_us(171.42e-6, 0.3817, 100.0, 5.0, 0.001)
        self.assertGreater(slow, fast)

    def test_stricter_residual_current_threshold_takes_longer(self):
        one_percent = flyback_decay_time_us(171.42e-6, 0.3817, 47.0, 5.0, 0.01)
        one_tenth_percent = flyback_decay_time_us(171.42e-6, 0.3817, 47.0, 5.0, 0.001)
        self.assertGreater(one_tenth_percent, one_percent)

    def test_full_sweep_and_window_order(self):
        rows = build_rows()
        self.assertEqual(len(rows), 720)
        validate_rows(rows)
        for row in rows:
            self.assertLess(
                row["first_valid_pair_complete_us"],
                row["four_analysis_windows_complete_us"],
            )
            self.assertLess(
                row["four_analysis_windows_complete_us"],
                row["five_windows_including_user_confirmation_complete_us"],
            )

    def test_csv_output_is_readable(self):
        rows = build_rows()
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "rx_budget.csv"
            write_csv(output, rows)
            with output.open(newline="", encoding="utf-8") as handle:
                parsed = list(csv.DictReader(handle))
            self.assertEqual(len(parsed), 720)
            self.assertIn("flyback_decay_us", parsed[0])
            self.assertIn("model_status", parsed[0])

    def test_rejects_invalid_flyback_parameters(self):
        with self.assertRaises(ValueError):
            flyback_decay_time_us(0.0, 0.1, 10.0, 5.0, 0.01)
        with self.assertRaises(ValueError):
            flyback_decay_time_us(100e-6, 0.1, 10.0, 5.0, 1.0)


if __name__ == "__main__":
    unittest.main()
