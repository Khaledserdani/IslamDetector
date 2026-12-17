import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_opa365_recovery_screen import GAINS, attach_opa365_frontend


class OPA365RecoveryScreenTests(unittest.TestCase):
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

    def test_supported_gain_set_is_explicit(self):
        self.assertEqual(GAINS, (1.0, 5.0, 10.0))

    def test_unity_gain_uses_follower_connection(self):
        result = attach_opa365_frontend(self.deck, self.model, 1.0)
        self.assertIn(' .include', result.replace("\n", " "))
        self.assertIn("X_OPA365 AFE_IN AFE_BW OPA365_VCC 0 AFE_BW OPA365", result)
        self.assertIn("R_AFE_OUT1 AFE_BW ADC1_IN 10.0", result)
        self.assertNotIn("R_AFE_BW AFE_IN", result)
        self.assertNotIn("E_AFE_BUFFER1", result)

    def test_nonunity_gain_references_inverting_leg_to_mid_bias(self):
        result = attach_opa365_frontend(self.deck, self.model, 5.0)
        self.assertIn("R_OPA365_GAIN AFE_INV RX_BIAS 100000", result)
        self.assertIn("R_OPA365_FEEDBACK AFE_BW AFE_INV 400000", result)
        self.assertIn("X_OPA365 AFE_IN AFE_INV OPA365_VCC 0 AFE_BW OPA365", result)

    def test_unknown_gain_is_rejected(self):
        with self.assertRaises(ValueError):
            attach_opa365_frontend(self.deck, self.model, 2.0)

    def test_missing_or_duplicate_afe_block_is_rejected(self):
        with self.assertRaises(ValueError):
            attach_opa365_frontend(self.deck.replace("R_AFE_BW AFE_IN AFE_BW 1000.0\n", ""), self.model, 1.0)


if __name__ == "__main__":
    unittest.main()
