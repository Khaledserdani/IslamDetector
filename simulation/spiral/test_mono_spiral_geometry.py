import math
import unittest

from mono_spiral_geometry import MonoSpiral, square_loop_center_field_tesla


class MonoSpiralGeometryTests(unittest.TestCase):
    def setUp(self):
        self.coil = MonoSpiral()

    def test_reference_dimensions_and_new_wire_candidate(self):
        self.assertAlmostEqual(self.coil.pitch_m, 0.0015)
        self.assertEqual(self.coil.turns, 13)
        self.assertAlmostEqual(self.coil.outer_side_m, 0.350)
        self.assertAlmostEqual(self.coil.inner_side_m, 0.3140)
        self.assertAlmostEqual(self.coil.wire_diameter_m, 0.0010)
        self.assertAlmostEqual(self.coil.clear_gap_m, 0.0005)
        self.assertIsNone(self.coil.insulated_clear_gap_m)

    def test_reference_wire_length_and_resistance_for_1mm_copper(self):
        self.assertAlmostEqual(self.coil.copper_path_length_m, 17.2640, places=6)
        self.assertAlmostEqual(self.coil.copper_resistance_20c_ohm, 0.3790, delta=0.001)

    def test_resistance_comparison_for_same_path_and_pitch(self):
        expected = {
            0.0006: 1.0527,
            0.0008: 0.5921,
            0.0010: 0.3790,
        }
        for diameter_m, resistance_ohm in expected.items():
            with self.subTest(diameter_m=diameter_m):
                coil = MonoSpiral(wire_diameter_m=diameter_m)
                self.assertAlmostEqual(
                    coil.copper_resistance_20c_ohm, resistance_ohm, delta=0.001
                )

    def test_insulation_diameter_is_independent_and_must_fit_pitch(self):
        grade2_max_od = 0.001094
        grade2_gap = self.coil.pitch_m - grade2_max_od
        self.assertAlmostEqual(grade2_gap, 0.000406)
        coil = MonoSpiral(wire_diameter_m=0.0010,
                          wire_insulation_diameter_m=0.0011)
        self.assertAlmostEqual(coil.insulated_clear_gap_m, 0.0004)
        with self.assertRaises(ValueError):
            MonoSpiral(wire_diameter_m=0.0010,
                       wire_insulation_diameter_m=0.00155)

    def test_copper_resistance_temperature_correction(self):
        self.assertGreater(self.coil.copper_resistance_at_c_ohm(60),
                           self.coil.copper_resistance_20c_ohm)
        self.assertAlmostEqual(
            self.coil.copper_resistance_at_c_ohm(60),
            self.coil.copper_resistance_20c_ohm * (1 + 0.00393 * 40),
        )

    def test_terminal_lead_allowance_is_included_only_when_specified(self):
        # This field is the TOTAL allowance for both terminal tails, not
        # the length of each tail. Keep the assertion tied to that contract.
        allowance_m = 0.5
        with_leads = MonoSpiral(terminal_lead_allowance_m=allowance_m)
        self.assertAlmostEqual(
            with_leads.total_copper_length_m,
            self.coil.copper_path_length_m + allowance_m,
        )
        self.assertAlmostEqual(
            with_leads.total_copper_length_m - self.coil.copper_path_length_m,
            allowance_m,
        )
        self.assertGreater(with_leads.copper_resistance_20c_ohm,
                           self.coil.copper_resistance_20c_ohm)

    def test_mohan_planar_inductance_estimates_are_independent_methods(self):
        current_sheet = self.coil.mohan_current_sheet_inductance_h
        modified_wheeler = self.coil.mohan_modified_wheeler_inductance_h
        self.assertAlmostEqual(current_sheet, 163.53e-6, delta=0.5e-6)
        self.assertAlmostEqual(modified_wheeler, 143.58e-6, delta=0.5e-6)
        method_spread = abs(current_sheet - modified_wheeler) / current_sheet
        self.assertGreater(method_spread, 0.10)
        self.assertLess(method_spread, 0.15)

    def test_planar_inductance_estimates_reject_single_turn_fill_ratio(self):
        single_turn = MonoSpiral(turns=1)
        with self.assertRaises(ValueError):
            _ = single_turn.mohan_current_sheet_inductance_h
        with self.assertRaises(ValueError):
            _ = single_turn.mohan_modified_wheeler_inductance_h

    def test_continuous_spiral_has_all_turns_and_connectors(self):
        segments = self.coil.continuous_spiral_segments()
        self.assertEqual(len(segments), 4 * self.coil.turns + self.coil.turns - 1)
        for first, second in zip(segments, segments[1:]):
            self.assertEqual(first[1], second[0])

    def test_continuous_path_length_matches_copper_perimeter_sum(self):
        segments = self.coil.continuous_spiral_segments()
        length = sum(math.dist(start, end) for start, end in segments)
        self.assertAlmostEqual(length, self.coil.copper_path_length_m, places=12)

    def test_single_square_loop_centre_field_matches_analytic_solution(self):
        side = 0.35
        coil = MonoSpiral(outer_side_m=side, turns=1, pitch_m=0.0015)
        bx, by, bz = coil.magnetic_field_tesla(
            (0.0, 0.0, 0.0), segments_per_side=300
        )
        expected = square_loop_center_field_tesla(side)
        self.assertAlmostEqual(bx, 0.0, places=12)
        self.assertAlmostEqual(by, 0.0, places=12)
        self.assertLess(abs(bz - expected) / expected, 2e-4)

    def test_multi_turn_centre_field_is_finite_and_positive(self):
        bx, by, bz = self.coil.magnetic_field_tesla(
            (0.0, 0.0, 0.0), segments_per_side=100
        )
        self.assertAlmostEqual(bx, 0.0, places=12)
        self.assertAlmostEqual(by, 0.0, places=12)
        self.assertGreater(bz, 0.0)
        self.assertTrue(math.isfinite(bz))

    def test_rejects_pitch_smaller_than_wire(self):
        with self.assertRaises(ValueError):
            MonoSpiral(pitch_m=0.0005)


if __name__ == "__main__":
    unittest.main()
