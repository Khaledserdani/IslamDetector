import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_target_response_preservation_screen import (
    analytical_target_current_peak,
    estimate_single_branch_primary_tau_s,
    target_current_from_exponential_primary,
    append_target_loop,
    extract_spice_parameter,
    extract_tx_turnoff_time_s,
    parse_spice_value,
    target_coupling_coefficient,
    target_delta_millivolts,
)


class TargetResponsePreservationTests(unittest.TestCase):
    def test_spice_scale_suffixes_are_parsed(self):
        self.assertAlmostEqual(parse_spice_value("171.42u"), 171.42e-6)
        self.assertAlmostEqual(parse_spice_value("2.5meg"), 2.5e6)
        self.assertAlmostEqual(parse_spice_value("47k"), 47e3)

    def test_coil_inductance_is_read_from_the_actual_tx_template(self):
        template = ".param VBAT=12\n.param LCOIL=171.42u\n.end\n"
        self.assertAlmostEqual(extract_spice_parameter(template, "LCOIL"), 171.42e-6)


    def test_tx_turnoff_is_derived_from_gate_pulse_and_falling_edge(self):
        tx = (
            ".param T_PULSE=77.8u\\n"
            "V_GATE GATE 0 PULSE(0 10 10u 10n 10n {T_PULSE} 1m)\\n"
        )
        self.assertAlmostEqual(extract_tx_turnoff_time_s(tx), 87.82e-6, places=12)

    def test_tx_turnoff_parser_rejects_missing_gate_pulse(self):
        with self.assertRaises(ValueError):
            extract_tx_turnoff_time_s(".param T_PULSE=77.8u\\n")

    def test_mutual_coupling_is_bounded_and_finite(self):
        k = target_coupling_coefficient(171.42e-6, 20e-6, 5e-6)
        self.assertGreater(k, 0.0)
        self.assertLess(k, 1.0)
        with self.assertRaises(ValueError):
            target_coupling_coefficient(171.42e-6, 20e-6, 100e-6)
        with self.assertRaises(ValueError):
            target_coupling_coefficient(float("nan"), 20e-6, 5e-6)

    def test_target_loop_is_a_closed_series_rl_circuit_before_final_end(self):
        source = ".param LCOIL=171.42u\nL_TX N_TX DRAIN {LCOIL}\n.end\n"
        deck, k = append_target_loop(source, 171.42e-6, 0.08, 20e-6, 5e-6, 87.82e-6)
        self.assertEqual(deck.lower().count(".end"), 1)
        self.assertTrue(deck.rstrip().lower().endswith(".end"))
        self.assertIn("L_TARGET TARGET_A TARGET_B {ISLAM2_TARGET_L}", deck)
        self.assertIn("R_TARGET TARGET_B TARGET_C {ISLAM2_TARGET_R}", deck)
        self.assertIn("V_TARGET_LOOP TARGET_C TARGET_A 0", deck)
        self.assertIn("K_TARGET L_TX L_TARGET {ISLAM2_TARGET_K}", deck)
        self.assertIn(".meas tran TARGET_POST_TURNOFF_CURRENT_PEAK MAX par('abs(I(L_TARGET))') FROM=8.782e-05", deck)
        self.assertIn("R_TARGET_GMIN TARGET_A 0 1G", deck)
        self.assertGreater(k, 0.0)

    def test_invalid_target_values_are_rejected(self):
        source = ".param LCOIL=171.42u\n.end\n"
        for resistance, inductance, mutual in (
            (0.0, 20e-6, 5e-6),
            (0.08, 0.0, 5e-6),
            (0.08, 20e-6, 0.0),
        ):
            with self.subTest(resistance=resistance, inductance=inductance, mutual=mutual):
                with self.assertRaises(ValueError):
                    append_target_loop(source, 171.42e-6, resistance, inductance, mutual, 87.82e-6)


    def test_first_order_primary_flyback_tau_uses_declared_template_values(self):
        tx = (
            ".param LCOIL=171.42u\n"
            ".param RCOIL=0.3817\n"
            ".param RCLAMP=47\n"
        )
        expected = 171.42e-6 / (0.3817 + 47.0 + 0.1)
        self.assertAlmostEqual(estimate_single_branch_primary_tau_s(tx), expected, places=12)

    def test_analytical_target_rl_response_starts_at_zero_and_has_positive_peak(self):
        current_at_zero = target_current_from_exponential_primary(
            0.0, 4.9, 3.62e-6, 0.08, 20e-6, 5e-6
        )
        peak_time, peak_current = analytical_target_current_peak(
            4.9, 3.62e-6, 0.08, 20e-6, 5e-6
        )
        self.assertAlmostEqual(current_at_zero, 0.0, places=12)
        self.assertGreater(peak_time, 0.0)
        self.assertGreater(peak_current, 0.0)
        self.assertGreater(
            peak_current,
            target_current_from_exponential_primary(
                10e-6, 4.9, 3.62e-6, 0.08, 20e-6, 5e-6
            ),
        )

    def test_equal_primary_and_target_time_constants_have_finite_limit(self):
        peak_time, peak_current = analytical_target_current_peak(
            4.9, 250e-6, 0.08, 20e-6, 5e-6
        )
        expected_current = 5e-6 * 4.9 / (20e-6 * math.e)
        self.assertAlmostEqual(peak_time, 250e-6, places=12)
        self.assertAlmostEqual(peak_current, expected_current, places=12)

    def test_analytical_target_model_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            target_current_from_exponential_primary(
                -1e-6, 4.9, 3.62e-6, 0.08, 20e-6, 5e-6
            )
        with self.assertRaises(ValueError):
            analytical_target_current_peak(4.9, -1.0, 0.08, 20e-6, 5e-6)
        with self.assertRaises(ValueError):
            analytical_target_current_peak(4.9, 3.62e-6, 0.0, 20e-6, 5e-6)
        with self.assertRaises(ValueError):
            analytical_target_current_peak(4.9, 3.62e-6, 0.08, 0.0, 5e-6)

    def test_target_delta_is_paired_against_the_no_target_baseline(self):
        self.assertAlmostEqual(target_delta_millivolts(1.652, 1.650), 2.0)
        self.assertAlmostEqual(target_delta_millivolts(1.648, 1.650), -2.0)
        with self.assertRaises(ValueError):
            target_delta_millivolts(math.inf, 1.65)


if __name__ == "__main__":
    unittest.main()
