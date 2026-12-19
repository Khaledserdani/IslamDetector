import unittest

from run_integrated_rx_frontend_spice import (
    ADC_PAIR_PERIOD_US,
    ADC_SAMPLE_US,
    ANALYSIS_WINDOW_COUNT,
    CONFIRMATION_WINDOW_COUNT,
    HALF_LSB_V,
    SAMPLE_DELAYS_US,
    SWITCH_CANDIDATES,
    TOTAL_WINDOW_COUNT,
    WINDOW_SEQUENCE_SPAN_US,
    build_deck,
    build_rx_appendix,
    parse_measure,
    parse_optional_measurements,
)


class IntegratedRxFrontendTests(unittest.TestCase):
    def test_144_scenarios_with_diagnostics_and_five_window_groups(self):
        scenario_count = (
            len(SWITCH_CANDIDATES)
            * 3  # node capacitances
            * 4  # holdoff values
            * 3  # charge stress
            * 2  # charge polarity
        )
        self.assertEqual(scenario_count, 144)
        self.assertEqual(len(SAMPLE_DELAYS_US), 9)
        self.assertEqual(scenario_count * len(SAMPLE_DELAYS_US), 1296)
        self.assertTrue(all(
            (right - left) > WINDOW_SEQUENCE_SPAN_US
            for left, right in zip(SAMPLE_DELAYS_US, SAMPLE_DELAYS_US[1:])
        ))
        self.assertEqual(
            scenario_count * len(SAMPLE_DELAYS_US) * TOTAL_WINDOW_COUNT,
            6480,
        )
        self.assertEqual(ANALYSIS_WINDOW_COUNT, 4)
        self.assertEqual(CONFIRMATION_WINDOW_COUNT, 1)
        self.assertEqual(TOTAL_WINDOW_COUNT, 5)
        self.assertAlmostEqual(ADC_SAMPLE_US, 12.5 / 52.0, places=9)
        self.assertAlmostEqual(ADC_PAIR_PERIOD_US, 25.0 / 52.0, places=9)

    def test_half_lsb_threshold(self):
        self.assertAlmostEqual(HALF_LSB_V * 1000, 0.40283203125, places=9)

    def test_rx_appendix_generates_diagnostic_and_consecutive_window_pairs(self):
        appendix, diagnostics, windows = build_rx_appendix(
            "TS5A3166-Q1",
            SWITCH_CANDIDATES["TS5A3166-Q1"],
            "100p",
            2.0,
            2.0,
            1.0,
        )
        self.assertEqual(len(diagnostics), 9)
        self.assertEqual(len(diagnostics[0]), 8)
        self.assertEqual(len(windows), 45)
        self.assertEqual(windows[0][1], 1)
        self.assertEqual(windows[4][1], 5)
        self.assertAlmostEqual(
            windows[1][2] - windows[0][2],
            ADC_PAIR_PERIOD_US,
            places=8,
        )
        for idx in range(9):
            self.assertIn(f"V_ADC1_DIAG_CTRL_{idx}", appendix)
            self.assertIn(f"V_ADC2_DIAG_CTRL_{idx}", appendix)
            self.assertIn(f".meas tran ADC1_DIAG_{idx}", appendix)
            self.assertIn(f".meas tran ADC2_DIAG_{idx}", appendix)
        self.assertIn("V_ADC1_WIN_CTRL_0_1", appendix)
        self.assertIn("V_ADC2_WIN_CTRL_0_1", appendix)
        self.assertNotIn("ADC1_WIN_CTRL_0_0", appendix)
        self.assertIn(".meas tran ADC1_DIAG_0", appendix)
        self.assertIn(".meas tran ADC2_WIN_8_4", appendix)
        self.assertEqual(windows[0][3], diagnostics[0][1])
        self.assertEqual(windows[0][4], diagnostics[0][2])
        self.assertIn("S_RX_ISOLATE", appendix)
        self.assertIn("D_RX_CLAMP_HI", appendix)
        self.assertIn("D_RX_CLAMP_LO", appendix)
        self.assertIn(".model D_RX_CLAMP D(Is=1p", appendix)
        self.assertIn(".meas tran COIL_DIFF_DIAG_0", appendix)
        self.assertIn(".meas tran RX_PROTECTED_DIAG_0", appendix)
        self.assertIn(".meas tran AFE_INPUT_DIAG_0", appendix)
        self.assertIn("I_RX_CHARGE", appendix)

    def test_negative_charge_injection_polarity_is_encoded(self):
        appendix, _, _ = build_rx_appendix(
            "TMUX1101",
            SWITCH_CANDIDATES["TMUX1101"],
            "1n",
            0.0,
            5.0,
            -1.0,
        )
        self.assertIn(".param Q_RX_INJECT_A=-0.000375", appendix)

    def test_tx_template_is_extended_and_window_lists_are_returned(self):
        template = (
            ".param T_PULSE=77.8u\n"
            "V_GATE GATE 0 PULSE(0 10 10u 10n 10n {T_PULSE} 1m)\n"
            ".tran 20n 150u 0 20n\n"
            ".end\n"
        )
        deck, diagnostics, windows = build_deck(
            template,
            "TMUX1101",
            SWITCH_CANDIDATES["TMUX1101"],
            "10n",
            5.0,
            1.0,
            1.0,
        )
        self.assertIn(".tran 10n 650u 0 10n", deck)
        self.assertIn("D_RX_CLAMP_HI", deck)
        self.assertLess(deck.index("D_RX_CLAMP_HI"), deck.rindex(".end"))
        self.assertEqual(len(diagnostics), 9)
        self.assertEqual(len(windows), 45)

    def test_parse_measure_supports_scientific_notation(self):
        self.assertAlmostEqual(
            parse_measure("adc1_sample_0 = 1.650402e+00\n", "adc1_sample_0"),
            1.650402,
        )


    def test_parse_optional_bucking_measurements(self):
        log = (
            "buck_output_min_from_bias = 1.31\n"
            "buck_output_max_from_bias = 1.98\n"
            "buck_clamp_hi_current_peak = 2.5e-3\n"
            "buck_clamp_lo_current_peak = 1.0e-4\n"
        )
        parsed = parse_optional_measurements(log)
        self.assertAlmostEqual(parsed["bucking_output_min_from_bias_v"], 1.31)
        self.assertAlmostEqual(parsed["bucking_output_max_from_bias_v"], 1.98)
        self.assertAlmostEqual(parsed["bucking_clamp_hi_current_peak_a"], 2.5e-3)
        self.assertAlmostEqual(parsed["bucking_clamp_lo_current_peak_a"], 1.0e-4)

    def test_parse_optional_measurements_omits_absent_diagnostics(self):
        self.assertEqual(parse_optional_measurements("ordinary RX log\n"), {})

    def test_parse_measure_rejects_missing_and_nonfinite_values(self):
        with self.assertRaises(RuntimeError):
            parse_measure("no measurement here", "adc1_sample_0")
        with self.assertRaises(RuntimeError):
            parse_measure("adc1_sample_0 = nan\n", "adc1_sample_0")


if __name__ == "__main__":
    unittest.main()
