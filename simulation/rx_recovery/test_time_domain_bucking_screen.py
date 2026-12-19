import math
import unittest

from time_domain_bucking_screen import (
    BuckingFit,
    exp_signal,
    fit_no_target_reference,
    residual,
    retention_ratio,
)


class TimeDomainBuckingTests(unittest.TestCase):
    def test_fit_recovers_exponential_reference(self):
        points = [(t, exp_signal(t, 2.4, 18.0)) for t in (2, 5, 9, 14, 20)]
        fit = fit_no_target_reference(points)
        self.assertAlmostEqual(fit.amplitude, 2.4, places=10)
        self.assertAlmostEqual(fit.tau_us, 18.0, places=10)

    def test_bucking_reduces_no_target_residual_when_matched(self):
        a0, tau0 = 3.0, 22.0
        fit = BuckingFit(a0, tau0)
        for t in (5, 15, 30, 60):
            before = exp_signal(t, a0, tau0)
            after = residual(before, exp_signal(t, fit.amplitude, fit.tau_us))
            self.assertAlmostEqual(after, 0.0, places=12)

    def test_target_delta_is_preserved_in_matched_pair(self):
        fit = BuckingFit(3.0, 22.0)
        for t in (10, 25, 50, 100, 160):
            self.assertAlmostEqual(
                retention_ratio(t, 3.0, 22.0, 0.08, 125.0, fit),
                1.0,
                places=12,
            )

    def test_fast_medium_slow_target_windows(self):
        fit = BuckingFit(3.0, 22.0)
        windows = (12, 24, 48, 96, 160)
        for tau_target in (125.0, 250.0, 500.0):
            for t in windows:
                ratio = retention_ratio(t, 3.0, 22.0, 0.08, tau_target, fit)
                self.assertTrue(math.isclose(ratio, 1.0, abs_tol=1e-12))

    def test_rejects_invalid_fit_inputs(self):
        with self.assertRaises(ValueError):
            fit_no_target_reference([(0, 1.0)])
        with self.assertRaises(ValueError):
            fit_no_target_reference([(1, 1.0), (2, 0.0)])
        with self.assertRaises(ValueError):
            fit_no_target_reference([(2, 1.0), (2, 0.8)])


if __name__ == "__main__":
    unittest.main()
