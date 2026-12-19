import unittest

from build_time_domain_bucking_branch import (
    BUCKING_MARKER, SWITCH_LINE, attach_bucking_branch,
)


class BuckingBranchBuilderTests(unittest.TestCase):
    def setUp(self):
        self.deck = (
            "V_RX_BIAS RX_BIAS 0 1.65\n"
            + SWITCH_LINE
            + "\n.tran 10n 650u 0 10n\n.end\n"
        )

    def test_inserts_reference_and_subtraction_before_final_end(self):
        result = attach_bucking_branch(self.deck, 0.8, 22.0, 87.82)
        self.assertIn("B_BUCK_REFERENCE BUCK_REF RX_BIAS", result)
        self.assertIn("E_BUCK_SUBTRACT BUCKED_RX RX_BIAS RX_PROTECTED BUCK_REF 1", result)
        self.assertIn("S_RX_ISOLATE BUCKED_RX AFE_IN", result)
        self.assertIn("C_RX_SWITCH_OFF BUCKED_RX AFE_IN {C_RX_SWITCH_OFF}", result)
        self.assertNotIn("C_RX_SWITCH_OFF RX_PROTECTED AFE_IN", result)
        self.assertEqual(result.lower().count(".end"), 1)
        self.assertLess(result.index(BUCKING_MARKER), result.lower().rindex(".end"))

    def test_rejects_duplicate_attachment(self):
        once = attach_bucking_branch(self.deck, 0.8, 22.0, 87.82)
        with self.assertRaises(ValueError):
            attach_bucking_branch(once, 0.8, 22.0, 87.82)

    def test_rejects_missing_or_duplicate_switch_line(self):
        with self.assertRaises(ValueError):
            attach_bucking_branch(self.deck.replace(SWITCH_LINE, ""), 0.8, 22.0, 87.82)
        with self.assertRaises(ValueError):
            attach_bucking_branch(self.deck.replace("C_RX_SWITCH_OFF", "C_RX_SWITCH_OFF_MISSING"), 0.8, 22.0, 87.82)
        with self.assertRaises(ValueError):
            attach_bucking_branch(self.deck + SWITCH_LINE + "\n", 0.8, 22.0, 87.82)

    def test_rejects_invalid_parameters(self):
        for values in ((-1.0, 22.0, 87.82), (0.8, 0.0, 87.82), (0.8, 22.0, 0.0)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                attach_bucking_branch(self.deck, *values)


if __name__ == "__main__":
    unittest.main()
