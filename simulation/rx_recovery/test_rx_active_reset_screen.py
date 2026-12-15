import unittest

import run_integrated_rx_frontend_spice as rx
from run_rx_active_reset_screen import (
    RESET_RELEASE_CHARGE_C,
    RESET_RELEASE_STRESS,
    RESET_RELEASE_GUARDS_US,
    RESET_ON_RESISTANCES_OHM,
    build_reset_appendix,
    evaluate_groups,
    insert_reset,
    iter_cases,
)


class ActiveResetScreenTests(unittest.TestCase):
    def test_screen_has_16_controls_and_128_active_reset_cases(self):
        cases = list(iter_cases())
        self.assertEqual(len(cases), 144)
        self.assertEqual(sum(c["mode"] == "NO_RESET_CONTROL" for c in cases), 16)
        self.assertEqual(sum(c["mode"] == "ACTIVE_RESET" for c in cases), 128)

    def test_reset_parameter_sweep_is_explicit(self):
        self.assertEqual(RESET_ON_RESISTANCES_OHM, (10.0, 100.0))
        self.assertEqual(RESET_RELEASE_GUARDS_US, (0.1, 0.5))
        self.assertEqual(RESET_RELEASE_STRESS, (1.0, 5.0))
        self.assertGreater(RESET_RELEASE_CHARGE_C, 0.0)

    def test_reset_releases_before_rx_enable_with_defined_guard(self):
        holdoff = 5.0
        guard = 0.5
        appendix, relative_release = build_reset_appendix(
            holdoff, 10.0, guard, 1.0, 5.0
        )
        self.assertAlmostEqual(relative_release, holdoff - guard, places=8)
        self.assertIn("S_AFE_INPUT_RESET AFE_IN RX_BIAS", appendix)
        self.assertIn("I_AFE_RESET_RELEASE", appendix)
        self.assertIn(".param R_AFE_RESET_ON=10", appendix)

    def test_reset_polarity_and_charge_injection_are_encoded(self):
        positive, _ = build_reset_appendix(5.0, 100.0, 0.1, 1.0, 5.0)
        negative, _ = build_reset_appendix(5.0, 100.0, 0.1, -1.0, 5.0)
        self.assertIn(".param Q_AFE_RESET_RELEASE_A=0.000125", positive)
        self.assertIn(".param Q_AFE_RESET_RELEASE_A=-0.000125", negative)

    def test_short_holdoff_and_invalid_polarity_are_rejected(self):
        with self.assertRaises(ValueError):
            build_reset_appendix(0.5, 10.0, 0.5, 1.0, 1.0)
        with self.assertRaises(ValueError):
            build_reset_appendix(5.0, 10.0, 0.5, 0.0, 1.0)

    def test_insertion_requires_one_final_end_directive(self):
        deck = "V1 a 0 1\n.end\n"
        self.assertIn("S_AFE_INPUT_RESET", insert_reset(
            deck, "\nS_AFE_INPUT_RESET AFE_IN RX_BIAS CTRL 0 SW_AFE_RESET"
        ))
        with self.assertRaises(ValueError):
            insert_reset(".end\n.end\n.end\n", "RESET")

    def test_group_evaluation_requires_five_samples_and_checks_all_windows(self):
        rows = []
        for index in range(1, rx.TOTAL_WINDOW_COUNT + 1):
            rows.append({
                "candidate_start_delay_us": 3.0,
                "window_index": float(index),
                "within_half_lsb": 1.0,
                "adc1_baseline_error_mv": 0.1,
                "adc2_baseline_error_mv": 0.2,
            })
        result = evaluate_groups(rows)[0]
        self.assertEqual(result["four_analysis_windows_ready"], 1.0)
        self.assertEqual(result["five_windows_including_confirmation_ready"], 1.0)
        rows[-1]["within_half_lsb"] = 0.0
        result = evaluate_groups(rows)[0]
        self.assertEqual(result["four_analysis_windows_ready"], 1.0)
        self.assertEqual(result["five_windows_including_confirmation_ready"], 0.0)
        with self.assertRaises(AssertionError):
            evaluate_groups(rows[:-1])


if __name__ == "__main__":
    unittest.main()
