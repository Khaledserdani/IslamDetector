import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_opa365_gain_sequence_screen import (
    GAINS,
    GAIN_ENABLE_DELAYS_US,
    attach_sequenced_opa365_frontend,
)


class OPA365GainSequenceTests(unittest.TestCase):
    def setUp(self):
        self.deck = "\n".join((
            "R_AFE_BW AFE_IN AFE_BW 1000.0",
            "C_AFE_BW AFE_BW RX_BIAS 100p",
            "E_AFE_BUFFER1 AFE_BUF1_RAW RX_BIAS AFE_BW RX_BIAS 1",
            "E_AFE_BUFFER2 AFE_BUF2_RAW RX_BIAS AFE_BW RX_BIAS 1",
            "R_AFE_OUT1 AFE_BUF1_RAW ADC1_IN 10.0",
            "R_AFE_OUT2 AFE_BUF2_RAW ADC2_IN 10.0",
            ".end",
        )) + "\n"
        self.model = Path("/tmp/OPA365.lib")
        self.switch = {
            "ron_ohm": 1.5,
            "c_on": "36p",
            "c_off": "18p",
            "qinj_c": 1.0e-12,
        }

    def test_gain_choices_are_explicit(self):
        self.assertEqual(GAINS, (5.0, 10.0))
        self.assertEqual(GAIN_ENABLE_DELAYS_US, (50.0, 100.0, 200.0, 500.0, 1000.0, 2000.0))

    def test_unity_gain_feedback_is_kept_until_switch_event(self):
        result, enabled = attach_sequenced_opa365_frontend(
            self.deck, self.model, 5.0, self.switch, 100.0, 1.0
        )
        self.assertEqual(enabled, 100.0)
        self.assertIn("R_OPA365_FEEDBACK AFE_BW AFE_INV 400000", result)
        self.assertIn("V_GAIN_CTRL GAIN_CTRL 0 PULSE(0 5 100.000000000u", result)
        self.assertIn("S_OPA365_GAIN AFE_INV GAIN_BIAS GAIN_CTRL 0 SW_OPA365_GAIN", result)
        self.assertIn("I_OPA365_GAIN_CHARGE", result)
        self.assertIn(".meas tran AFE_LOW_GAIN_PREVIOUS FIND V(AFE_BW) AT=99.000000000u", result)
        self.assertIn(".meas tran AFE_LOW_GAIN_PRE_ENABLE", result)
        self.assertIn("X_OPA365 AFE_IN AFE_INV OPA365_VCC 0 AFE_BW OPA365", result)

    def test_negative_charge_polarity_is_encoded(self):
        result, _ = attach_sequenced_opa365_frontend(
            self.deck, self.model, 10.0, self.switch, 200.0, -1.0
        )
        self.assertIn("I_OPA365_GAIN_CHARGE RX_BIAS AFE_INV PULSE(0 -0.00025", result)
        self.assertIn("R_OPA365_FEEDBACK AFE_BW AFE_INV 900000", result)

    def test_invalid_gain_or_guard_is_rejected(self):
        with self.assertRaises(ValueError):
            attach_sequenced_opa365_frontend(
                self.deck, self.model, 2.0, self.switch, 100.0, 1.0
            )
        with self.assertRaises(ValueError):
            attach_sequenced_opa365_frontend(
                self.deck, self.model, 5.0, self.switch, 0.05, 1.0
            )

    def test_missing_afe_placeholder_is_rejected(self):
        with self.assertRaises(ValueError):
            attach_sequenced_opa365_frontend(
                self.deck.replace("R_AFE_BW AFE_IN AFE_BW 1000.0\n", ""),
                self.model, 5.0, self.switch, 100.0, 1.0
            )


if __name__ == "__main__":
    unittest.main()
