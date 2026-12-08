import unittest
from pi_coil_geometry import estimate_square_spiral

class SquareSpiralTests(unittest.TestCase):
    def test_known_1mm_pitch_sweep(self):
        expected = ((1.30, 171.4227, 0.38172, 318.8),
                    (1.40, 167.3486, 0.38035, 316.4),
                    (1.50, 163.5283, 0.37898, 314.0))
        for pitch, inductance, resistance, inner in expected:
            result = estimate_square_spiral(
                turns=13, outer_side_mm=350, pitch_mm=pitch,
                copper_diameter_mm=1.0, wire_outer_diameter_mm=1.1,
                min_clearance_mm=0.2,
            )
            self.assertAlmostEqual(result.inductance_uH_mohan, inductance, places=3)
            self.assertAlmostEqual(result.copper_resistance_ohm_20c, resistance, places=5)
            self.assertAlmostEqual(result.inner_centerline_side_mm, inner, places=6)

    def test_clearance_uses_enamelled_od_not_copper_diameter(self):
        result = estimate_square_spiral(
            turns=13, outer_side_mm=350, pitch_mm=1.3,
            copper_diameter_mm=1.0, wire_outer_diameter_mm=1.12,
            min_clearance_mm=0.25,
        )
        self.assertAlmostEqual(result.bare_gap_mm, 0.3)
        self.assertAlmostEqual(result.enamel_gap_mm, 0.18)
        self.assertFalse(result.clearance_pass)

    def test_lead_length_increases_resistance(self):
        args = dict(turns=13, outer_side_mm=350, pitch_mm=1.4,
                    copper_diameter_mm=1.0, wire_outer_diameter_mm=1.1)
        base = estimate_square_spiral(**args)
        with_leads = estimate_square_spiral(**args, lead_length_m=0.5)
        self.assertGreater(with_leads.copper_resistance_ohm_20c,
                           base.copper_resistance_ohm_20c)

    def test_rejects_wire_od_smaller_than_copper(self):
        with self.assertRaises(ValueError):
            estimate_square_spiral(turns=13, outer_side_mm=350,
                pitch_mm=1.4, copper_diameter_mm=1.0, wire_outer_diameter_mm=0.9)

    def test_rejects_impossible_geometry(self):
        with self.assertRaises(ValueError):
            estimate_square_spiral(
                turns=13, outer_side_mm=20, pitch_mm=2,
                copper_diameter_mm=1, wire_outer_diameter_mm=1.1,
            )

if __name__ == '__main__':
    unittest.main()
