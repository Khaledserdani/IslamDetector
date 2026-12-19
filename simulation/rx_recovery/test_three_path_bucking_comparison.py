import unittest
from run_three_path_bucking_comparison import response_delta_mv, retention_pct, polarity_matches

class ThreePathComparisonTests(unittest.TestCase):
    def test_delta_uses_paired_target_minus_baseline(self):
        self.assertAlmostEqual(response_delta_mv(1.651, 1.650), 1.0)

    def test_retention_is_not_forced_to_one_hundred_percent(self):
        self.assertAlmostEqual(retention_pct(0.4, 0.8), 50.0)
        self.assertAlmostEqual(retention_pct(1.2, 0.8), 150.0)

    def test_zero_reference_is_reported_as_undefined(self):
        self.assertEqual(retention_pct(0.2, 0.0), "")

    def test_polarity_reversal_is_not_mistaken_for_preserved_response(self):
        self.assertEqual(retention_pct(-1.0, 1.0), 100.0)
        self.assertFalse(polarity_matches(-1.0, 1.0))
        self.assertTrue(polarity_matches(-1.0, -0.5))
        self.assertEqual(polarity_matches(0.0, 1.0), "")

if __name__ == "__main__":
    unittest.main()
