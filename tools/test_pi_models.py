#!/usr/bin/env python3
"""Regression checks for the first-order PI sanity models.

Run from repository root:
    python -m unittest discover -s tools -p 'test_*.py'
"""

import unittest

from pi_frontend_sanity import bucking_decay, bucking_gyrator, coil_current, coil_copper_ramp_energy, time_to_current
from pi_tx_clamp_model import simulate


class FrontendSanityTests(unittest.TestCase):
    def test_legacy_06mm_coil_ramp_profile(self):
        # Legacy 0.6 mm comparison only; not the active 1.0 mm candidate.
        t5, e5 = coil_copper_ramp_energy(12.0, 1.064, 175.8e-6, 5.0)
        t6, e6 = coil_copper_ramp_energy(12.0, 1.064, 175.8e-6, 6.0)
        self.assertAlmostEqual(t5 * 1e6, 96.78, delta=0.1)
        self.assertAlmostEqual(t6 * 1e6, 125.45, delta=0.1)
        self.assertAlmostEqual(e5 * 1e3, 0.988, delta=0.01)
        self.assertAlmostEqual(e6 * 1e3, 1.918, delta=0.01)


    def test_active_10mm_coil_candidate_ramp_and_energy(self):
        # 13-turn square coil candidate, 1.30 mm pitch; analytical values only.
        t5, e5 = coil_copper_ramp_energy(12.0, 0.3817, 171.42e-6, 5.0)
        self.assertAlmostEqual(t5 * 1e6, 77.79, delta=0.1)
        self.assertAlmostEqual(e5 * 1e3, 0.2583, delta=0.002)
        self.assertGreater(coil_current(12.0, 0.3817, 171.42e-6, 100e-6), 6.2)

    def test_active_10mm_pitch_sweep_values(self):
        expected = (
            (171.42, 0.3817, 6.276, 77.79, 2.14275),
            (167.35, 0.38035, 6.414, 75.92, 2.091875),
            (163.53, 0.37898, 6.550, 74.16, 2.044125),
        )
        for inductance, resistance, i100, t5, energy in expected:
            self.assertAlmostEqual(coil_current(12.0, resistance, inductance * 1e-6, 100e-6), i100, delta=0.01)
            self.assertAlmostEqual(time_to_current(12.0, resistance, inductance * 1e-6, 5.0) * 1e6, t5, delta=0.1)
            self.assertAlmostEqual(0.5 * inductance * 1e-6 * 25.0 * 1e3, energy, delta=0.001)

    def test_300us_pulse_exceeds_5a_for_shorter_coils(self):
        self.assertGreater(coil_current(12.0, 1.5, 180e-6, 300e-6), 7.3)
        self.assertGreater(coil_current(12.0, 1.5, 400e-6, 300e-6), 5.3)

    def test_time_to_5a_scales_with_inductance(self):
        t180 = time_to_current(12.0, 1.5, 180e-6, 5.0)
        t400 = time_to_current(12.0, 1.5, 400e-6, 5.0)
        self.assertAlmostEqual(t180 * 1e6, 117.7, delta=0.5)
        self.assertAlmostEqual(t400 * 1e6, 261.6, delta=0.5)


    def test_9v_bucking_baseline_includes_switch_resistance(self):
        l_var, i0, tau, energy = bucking_decay(
            vdc_b=9.0,
            r_ohm=100.0,
            switch_ron_ohm=2.1,
            r_var_ohm=255e3,
            c_f=100e-12,
        )
        self.assertAlmostEqual(l_var * 1e3, 2.55, places=6)
        self.assertAlmostEqual(i0 * 1e3, 88.15, delta=0.1)
        self.assertAlmostEqual(tau * 1e6, 24.98, delta=0.1)
        self.assertAlmostEqual(energy * 1e6, 9.9, delta=0.1)

    def test_published_gyrator_reference_values(self):
        lvar, tau = bucking_gyrator(250e3, 100.0, 100e-12)
        self.assertAlmostEqual(lvar * 1e3, 2.5, places=6)
        self.assertAlmostEqual(tau * 1e6, 25.0, places=6)


class ClampModelTests(unittest.TestCase):
    def test_legacy_06mm_6a_clamp_energy_balance(self):
        result = simulate(inductance_uH=175.8, current_A=6.0, coil_resistance_ohm=1.064)
        self.assertAlmostEqual(result.initial_energy_mJ, 3.1644, delta=0.001)
        self.assertLess(abs(result.energy_error_percent), 0.2)

    def test_legacy_06mm_5a_clamp_energy_balance(self):
        # Legacy 0.6 mm comparison values; active candidate has separate tests.
        result = simulate(
            inductance_uH=175.8,
            current_A=5.0,
            coil_resistance_ohm=1.064,
        )
        self.assertAlmostEqual(result.initial_energy_mJ, 2.1975, delta=0.001)
        self.assertLess(abs(result.energy_error_percent), 0.2)


    def test_active_10mm_default_clamp_model_energy_balance(self):
        result = simulate()
        self.assertAlmostEqual(result.inductance_uH, 171.42, places=2)
        self.assertAlmostEqual(result.current_A, 5.0, places=3)
        self.assertAlmostEqual(result.initial_energy_mJ, 2.14275, delta=0.001)
        self.assertAlmostEqual(result.peak_mosfet_vds_V, 138.22, delta=0.1)
        self.assertLess(abs(result.energy_error_percent), 0.2)

    def test_conservative_vbrmax_clamp_estimate(self):
        r5 = simulate(inductance_uH=300.0, current_A=5.0)
        r6 = simulate(inductance_uH=300.0, current_A=6.0)
        self.assertAlmostEqual(r5.peak_mosfet_vds_V, 138.2, delta=1.0)
        self.assertAlmostEqual(r6.peak_mosfet_vds_V, 139.6, delta=1.0)
        self.assertLess(abs(r5.energy_error_percent), 0.2)
        self.assertLess(abs(r6.energy_error_percent), 0.2)

    def test_flyback_decay_increases_with_inductance(self):
        short = simulate(inductance_uH=180.0, current_A=5.0)
        long = simulate(inductance_uH=400.0, current_A=5.0)
        self.assertLess(short.decay_us, long.decay_us)
        self.assertGreater(long.initial_energy_mJ, short.initial_energy_mJ)


if __name__ == "__main__":
    unittest.main()
