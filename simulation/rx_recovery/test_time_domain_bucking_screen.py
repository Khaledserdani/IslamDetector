import math
import unittest

from time_domain_bucking_screen import (
    BuckingFit, ScreenConfig, exp_signal, fit_no_target_reference,
    residual, screen_windows,
)


class TimeDomainBuckingTests(unittest.TestCase):
    def test_fit_recovers_exponential_reference(self):
        points = [(t, exp_signal(t, 2.4, 18.0)) for t in (2, 5, 9, 14, 20)]
        fit = fit_no_target_reference(points)
        self.assertAlmostEqual(fit.amplitude, 2.4, places=10)
        self.assertAlmostEqual(fit.tau_us, 18.0, places=10)

    def test_matched_reference_reduces_no_target_residual(self):
        cfg = ScreenConfig(output_headroom_v=4.0)
        rows = screen_windows((5, 15, 30, 60), cfg)
        for row in rows:
            self.assertAlmostEqual(row.no_target_output_v, 0.0, places=12)

    def test_amplitude_mismatch_leaves_residual(self):
        cfg = ScreenConfig(reference_gain=0.90, output_headroom_v=4.0)
        rows = screen_windows((5, 15, 30), cfg)
        self.assertTrue(any(abs(row.no_target_output_v) > 1e-4 for row in rows))

    def test_time_constant_mismatch_leaves_residual(self):
        cfg = ScreenConfig(reference_tau_us=28.0, output_headroom_v=4.0)
        rows = screen_windows((5, 15, 30), cfg)
        self.assertTrue(any(abs(row.no_target_output_v) > 1e-4 for row in rows))

    def test_headroom_clipping_reduces_target_retention(self):
        cfg = ScreenConfig(
            reference_gain=0.5, output_headroom_v=0.03,
            target_amplitude=0.08, target_tau_us=125.0,
        )
        rows = screen_windows((12, 24, 48), cfg)
        self.assertTrue(any(row.saturated for row in rows))
        self.assertTrue(any(row.retention_ratio < 0.99 for row in rows))

    def test_noise_and_drift_are_visible(self):
        cfg = ScreenConfig(
            output_headroom_v=4.0, offset_v=0.002,
            drift_v_per_us=0.0001, noise_v=(0.001, -0.001),
        )
        rows = screen_windows((10, 20, 30, 40), cfg)
        self.assertGreater(rows[0].no_target_output_v, 0.0)
        self.assertGreater(rows[1].no_target_output_v, rows[0].no_target_output_v)

    def test_target_delta_is_not_assumed_to_be_one(self):
        cfg = ScreenConfig(
            reference_gain=0.5, output_headroom_v=0.04,
            target_amplitude=0.08, target_tau_us=125.0,
        )
        rows = screen_windows((12, 24, 48, 96, 160), cfg)
        self.assertTrue(any(not math.isclose(r.retention_ratio, 1.0) for r in rows))

    def test_rejects_invalid_fit_and_screen_inputs(self):
        with self.assertRaises(ValueError):
            fit_no_target_reference([(0, 1.0)])
        with self.assertRaises(ValueError):
            fit_no_target_reference([(1, 1.0), (2, 0.0)])
        with self.assertRaises(ValueError):
            fit_no_target_reference([(2, 1.0), (2, 0.8)])
        with self.assertRaises(ValueError):
            screen_windows((), ScreenConfig())


if __name__ == "__main__":
    unittest.main()
