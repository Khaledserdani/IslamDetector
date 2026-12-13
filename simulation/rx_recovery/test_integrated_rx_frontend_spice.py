import unittest

from run_integrated_rx_frontend_spice import (
    ADC_SAMPLE_US,
    HALF_LSB_V,
    SAMPLE_DELAYS_US,
    SWITCH_CANDIDATES,
    build_deck,
    build_rx_appendix,
    parse_measure,
)


class IntegratedRxFrontendTests(unittest.TestCase):
    def test_144_scenario_combinations_and_10_sample_pairs(self):
        count = (
            len(SWITCH_CANDIDATES)
            * 3  # node capacitances
            * 4  # holdoff values
            * 3  # charge stress
            * 2  # charge polarity
        )
        self.assertEqual(count, 144)
        self.assertEqual(count * len(SAMPLE_DELAYS_US), 1440)
        self.assertEqual(len(SAMPLE_DELAYS_US), 10)
        self.assertAlmostEqual(ADC_SAMPLE_US, 12.5 / 52.0, places=9)

    def test_half_lsb_threshold(self):
        self.assertAlmostEqual(HALF_LSB_V * 1000, 0.40283203125, places=9)

    def test_rx_appendix_has_simultaneous_adc1_adc2_pulses(self):
        appendix, measurements = build_rx_appendix(
            "TS5A3166-Q1",
            SWITCH_CANDIDATES["TS5A3166-Q1"],
            "100p",
            2.0,
            2.0,
            1.0,
        )
        self.assertEqual(len(measurements), 10)
        for idx in range(10):
            self.assertIn(f"V_ADC1_CTRL_{idx}", appendix)
            self.assertIn(f"V_ADC2_CTRL_{idx}", appendix)
            self.assertIn(f".meas tran ADC1_SAMPLE_{idx}", appendix)
            self.assertIn(f".meas tran ADC2_SAMPLE_{idx}", appendix)
        self.assertIn("S_RX_ISOLATE", appendix)
        self.assertIn("D_RX_CLAMP_HI", appendix)
        self.assertIn("D_RX_CLAMP_LO", appendix)
        self.assertIn(".model D_RX_CLAMP D(Is=1p", appendix)
        self.assertIn(".meas tran COIL_DIFF_AT_0", appendix)
        self.assertIn(".meas tran RX_PROTECTED_AT_0", appendix)
        self.assertIn(".meas tran AFE_INPUT_AT_0", appendix)
        self.assertEqual(len(measurements[0]), 8)
        self.assertIn("I_RX_CHARGE", appendix)

    def test_negative_charge_injection_polarity_is_encoded(self):
        appendix, _ = build_rx_appendix(
            "TMUX1101",
            SWITCH_CANDIDATES["TMUX1101"],
            "1n",
            0.0,
            5.0,
            -1.0,
        )
        self.assertIn(".param Q_RX_INJECT_A=-0.000375", appendix)

    def test_tx_template_is_extended_and_rx_added_before_end(self):
        template = (
            ".param T_PULSE=77.8u\n"
            "V_GATE GATE 0 PULSE(0 10 10u 10n 10n {T_PULSE} 1m)\n"
            ".tran 20n 150u 0 20n\n"
            ".end\n"
        )
        deck, measures = build_deck(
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
        self.assertEqual(len(measures), 10)

    def test_parse_measure_supports_scientific_notation(self):
        self.assertAlmostEqual(parse_measure("adc1_sample_0 = 1.650402e+00\n", "adc1_sample_0"), 1.650402)

    def test_parse_measure_rejects_missing_and_nonfinite_values(self):
        with self.assertRaises(RuntimeError):
            parse_measure("no measurement here", "adc1_sample_0")
        with self.assertRaises(RuntimeError):
            parse_measure("adc1_sample_0 = nan\n", "adc1_sample_0")


if __name__ == "__main__":
    unittest.main()
