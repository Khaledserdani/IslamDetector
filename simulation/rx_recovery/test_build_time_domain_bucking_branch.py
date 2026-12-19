import unittest

from build_time_domain_bucking_branch import (
    BUCKING_MARKER,
    DEFAULT_OUTPUT_CAPACITANCE_PF,
    DEFAULT_OUTPUT_RESISTANCE_OHM,
    DEFAULT_OUTPUT_SWING_LIMIT_V,
    SWITCH_LINE,
    attach_bucking_branch,
)


class BuckingBranchBuilderTests(unittest.TestCase):
    def setUp(self):
        self.deck = (
            "V_RX_BIAS RX_BIAS 0 1.65\n"
            + SWITCH_LINE
            + "\n.tran 10n 650u 0 10n\n.end\n"
        )

    def test_inserts_finite_output_stage_and_reference_before_final_end(self):
        result = attach_bucking_branch(self.deck, 0.8, 22.0, 87.82)
        self.assertIn("B_BUCK_REFERENCE BUCK_REF RX_BIAS", result)
        self.assertIn("B_BUCK_OUTPUT_RAW BUCK_RAW RX_BIAS", result)
        self.assertIn("R_BUCK_OUT BUCK_RAW BUCKED_RX {R_BUCK_OUT}", result)
        self.assertIn("C_BUCK_LOAD BUCKED_RX RX_BIAS {C_BUCK_LOAD}", result)
        self.assertIn("V_BUCK_CLAMP_HI_SENSE BUCKED_RX BUCKED_HI_SENSE 0", result)
        self.assertIn("D_BUCK_CLAMP_HI BUCKED_HI_SENSE RX_BUCK_CLAMP_HI", result)
        self.assertIn("V_BUCK_CLAMP_LO_SENSE RX_BUCK_CLAMP_LO BUCKED_LO 0", result)
        self.assertIn("D_BUCK_CLAMP_LO BUCKED_LO BUCKED_RX", result)
        self.assertIn(".meas tran BUCK_OUTPUT_MAX_FROM_BIAS MAX V(BUCKED_RX,RX_BIAS)", result)
        self.assertIn(".meas tran BUCK_OUTPUT_MIN_FROM_BIAS MIN V(BUCKED_RX,RX_BIAS)", result)
        self.assertIn("BUCK_CLAMP_HI_CURRENT_PEAK", result)
        self.assertIn("BUCK_CLAMP_LO_CURRENT_PEAK", result)
        self.assertNotIn("E_BUCK_SUBTRACT", result)
        self.assertIn("S_RX_ISOLATE BUCKED_RX AFE_IN", result)
        self.assertIn("C_RX_SWITCH_OFF BUCKED_RX AFE_IN {C_RX_SWITCH_OFF}", result)
        self.assertNotIn("C_RX_SWITCH_OFF RX_PROTECTED AFE_IN", result)
        self.assertEqual(result.lower().count(".end"), 1)
        self.assertLess(result.index(BUCKING_MARKER), result.lower().rindex(".end"))

    def test_initial_output_defaults_are_explicit_unselected_placeholders(self):
        result = attach_bucking_branch(self.deck, 0.8, 22.0, 87.82)
        self.assertIn(f".param R_BUCK_OUT={DEFAULT_OUTPUT_RESISTANCE_OHM:g}", result)
        self.assertIn(f".param C_BUCK_LOAD={DEFAULT_OUTPUT_CAPACITANCE_PF:g}p", result)
        self.assertIn(f".param V_BUCK_SWING_LIMIT={DEFAULT_OUTPUT_SWING_LIMIT_V:g}", result)

    def test_reference_polarity_is_explicit_and_reversible(self):
        positive = attach_bucking_branch(self.deck, 0.8, 22.0, 87.82)
        negative = attach_bucking_branch(
            self.deck, 0.8, 22.0, 87.82, reference_polarity=-1.0
        )
        self.assertIn(".param V_BUCK_REF0=0.8", positive)
        self.assertIn(".param V_BUCK_REF0=-0.8", negative)
        with self.assertRaises(ValueError):
            attach_bucking_branch(
                self.deck, 0.8, 22.0, 87.82, reference_polarity=0.0
            )

    def test_custom_gain_and_offset_are_rendered(self):
        result = attach_bucking_branch(
            self.deck, 0.8, 22.0, 87.82,
            output_gain=0.97, output_offset_v=0.004,
        )
        self.assertIn(".param G_BUCK_OUTPUT=0.97", result)
        self.assertIn(".param V_BUCK_OFFSET=0.004", result)

    def test_rejects_duplicate_attachment(self):
        once = attach_bucking_branch(self.deck, 0.8, 22.0, 87.82)
        with self.assertRaises(ValueError):
            attach_bucking_branch(once, 0.8, 22.0, 87.82)

    def test_rejects_missing_or_duplicate_switch_line(self):
        with self.assertRaises(ValueError):
            attach_bucking_branch(self.deck.replace(SWITCH_LINE, ""), 0.8, 22.0, 87.82)
        with self.assertRaises(ValueError):
            attach_bucking_branch(
                self.deck.replace("C_RX_SWITCH_OFF", "C_RX_SWITCH_OFF_MISSING"),
                0.8, 22.0, 87.82,
            )
        with self.assertRaises(ValueError):
            attach_bucking_branch(self.deck + SWITCH_LINE + "\n", 0.8, 22.0, 87.82)

    def test_rejects_invalid_reference_and_output_parameters(self):
        invalid = (
            (-1.0, 22.0, 87.82, {}),
            (0.8, 0.0, 87.82, {}),
            (0.8, 22.0, 0.0, {}),
            (0.8, 22.0, 87.82, {"output_resistance_ohm": 0.0}),
            (0.8, 22.0, 87.82, {"output_capacitance_pf": -1.0}),
            (0.8, 22.0, 87.82, {"output_swing_limit_v": 0.0}),
            (0.8, 22.0, 87.82, {"output_gain": -0.1}),
        )
        for amplitude, tau, turnoff, kwargs in invalid:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                attach_bucking_branch(self.deck, amplitude, tau, turnoff, **kwargs)


if __name__ == "__main__":
    unittest.main()
