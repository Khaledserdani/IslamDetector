import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from compare_comp1_large_shunt import (
    THRESHOLD_ERROR_V,
    build_rows,
    current_threshold_bounds,
    maximum_delay_before_limit_us,
    rl_current_after_delay,
    validate_rows,
)


class Comp1HighShuntScreenTests(unittest.TestCase):
    def test_threshold_bounds_include_dac_comp_and_shunt_error(self):
        nominal_mv, low, high = current_threshold_bounds(0.068, 4.5)
        self.assertAlmostEqual(nominal_mv * 1000.0, 306.0, places=6)
        self.assertLess(low, 4.5)
        self.assertGreater(high, 4.5)
        self.assertAlmostEqual(THRESHOLD_ERROR_V, 0.01303, places=9)

    def test_larger_shunt_reduces_current_equivalent_threshold_error(self):
        self.assertLess(
            current_threshold_bounds(0.100, 4.5)[2] - 4.5,
            current_threshold_bounds(0.047, 4.5)[2] - 4.5,
        )

    def test_rl_ramp_increases_after_trip(self):
        a = rl_current_after_delay(4.7, 1.0, 13.2, 154.278e-6, 0.41085)
        b = rl_current_after_delay(4.7, 2.0, 13.2, 154.278e-6, 0.41085)
        self.assertGreater(b, a)
        self.assertGreater(a, 4.7)

    def test_delay_headroom_is_finite_and_decreases_with_later_trip(self):
        early = maximum_delay_before_limit_us(4.5, 5.0, 13.2, 154.278e-6, 0.41085)
        late = maximum_delay_before_limit_us(4.8, 5.0, 13.2, 154.278e-6, 0.41085)
        self.assertGreater(early, late)
        self.assertTrue(0 < late < early)

    def test_all_screen_rows_are_valid(self):
        rows = build_rows()
        validate_rows(rows)
        self.assertEqual(len(rows), 16)
        row = next(r for r in rows if r["shunt_nominal_mohm"] == 68.0 and r["nominal_trip_setpoint_a"] == 4.5)
        self.assertLess(row["current_after_2.5us_a"], 5.0)
        self.assertGreater(row["current_after_4us_a"], 5.0)


if __name__ == "__main__":
    unittest.main()
